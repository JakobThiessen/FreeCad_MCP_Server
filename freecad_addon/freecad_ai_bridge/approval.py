"""Optional human approval for risky operations (C7d, docs/archive/CI_PLAN.md).

Off by default. FREECAD_MCP_CONFIRM selects the mode when FreeCAD starts (read on every call):
  off          no dialog (default)
  destructive  ask before deleting objects, discarding unsaved changes, overwriting existing files and running raw code
  all          ask before every call that changes a document, plus everything in "destructive"
An unknown value behaves like "destructive" (fail safe). The dialog runs on the GUI thread, so the GUI executor is blocked
until the user answers or the timeout (FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS, default 20, always at least 5 s below the GUI
timeout) expires. Declining raises approval_denied, an unanswered dialog approval_timeout; both leave the model unchanged.
Not a sandbox and not an access control: it is a safety net for a user who watches FreeCAD.
"""

import os
from pathlib import Path

from freecad_ai_bridge.contracts import BridgeError

MODE_ENVIRONMENT = "FREECAD_MCP_CONFIRM"
TIMEOUT_ENVIRONMENT = "FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS"
TEST_DECISION_ENVIRONMENT = "FREECAD_TEST_CONFIRM"  # allow|deny without a dialog, for automated gates only
MODES = ("off", "destructive", "all")
DESTRUCTIVE_OPERATIONS = [
    "delete_object / delete_objects",
    "close_document / close_document_safe with discard_changes=true",
    "save_document / save_document_safe with overwrite=true onto an existing file",
    "export_* / export_model / export_page / export_ifc / export_gcode / export_bom onto an existing file",
    "execute_python (developer mode)",
]

_decider = None  # native tests install a callable(description, timeout) -> "allow" | "deny" | "timeout"


def set_decider(decider):
    """Replace the dialog (native tests); None restores it."""
    global _decider
    _decider = decider


def mode() -> str:
    value = os.environ.get(MODE_ENVIRONMENT, "").strip().lower() or "off"
    return value if value in MODES else "destructive"


def timeout_seconds() -> float:
    from freecad_ai_bridge.gui_executor import default_gui_timeout

    try:
        wanted = float(os.environ.get(TIMEOUT_ENVIRONMENT, "").strip() or 20.0)
    except ValueError:
        wanted = 20.0
    if not 1 <= wanted <= 3600 or wanted != wanted:
        wanted = 20.0
    return max(1.0, min(wanted, default_gui_timeout() - 5.0))


def describe() -> dict:
    """Capability block: mode, timeout and the operations treated as destructive."""
    return {"mode": mode(), "modes": list(MODES), "timeout_seconds": timeout_seconds(),
            "destructive_operations": DESTRUCTIVE_OPERATIONS,
            "denial": "approval_denied / approval_timeout, model unchanged",
            "enable": f"{MODE_ENVIRONMENT}=destructive|all before FreeCAD starts"}


def _existing(path) -> bool:
    try:
        return bool(path) and Path(str(path)).exists()
    except (OSError, ValueError):
        return False


def destructive_reason(module: str, function: str, arguments: dict, document=None):
    """Return a human-readable reason when this call is destructive, else None."""
    if function in {"delete_object", "delete_objects"}:
        names = arguments.get("obj_names") or [arguments.get("obj_name")]
        return f"Delete object(s) {', '.join(str(name) for name in names)}"
    if function in {"close_document", "close_document_safe"} and arguments.get("discard_changes") is True:
        return f"Close '{arguments.get('doc_name') or arguments.get('name')}' and discard unsaved changes"
    if function in {"save_document", "save_document_safe"} and arguments.get("overwrite") is True:
        target = arguments.get("path") or (document.FileName if document is not None else None)
        if _existing(target):
            return f"Overwrite existing file {target}"
    if function.startswith("export_") or function == "export_model":
        target = arguments.get("path")
        if arguments.get("overwrite") is True or module == "freecad_ai_bridge.view_ops":
            if _existing(target):
                return f"Overwrite existing file {target}"
    return None


def _dialog(description: str, timeout: float) -> str:
    try:
        from PySide6 import QtCore, QtWidgets
    except ImportError:
        from PySide2 import QtCore, QtWidgets
    import FreeCAD
    import FreeCADGui

    if not FreeCAD.GuiUp:
        return "deny"  # without a window nobody can be asked

    box = QtWidgets.QMessageBox(FreeCADGui.getMainWindow())
    box.setIcon(QtWidgets.QMessageBox.Warning)
    box.setWindowTitle("FreeCAD MCP: approval required")
    box.setText(f"An AI assistant wants to:\n\n{description}\n\nAllow? (No after {int(timeout)} s)")
    box.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
    box.setDefaultButton(QtWidgets.QMessageBox.No)
    box.setEscapeButton(QtWidgets.QMessageBox.No)
    expired = []

    def expire():
        expired.append(True)
        box.done(QtWidgets.QMessageBox.No)

    QtCore.QTimer.singleShot(int(timeout * 1000), expire)
    answer = box.exec()
    if expired:
        return "timeout"
    return "allow" if answer == QtWidgets.QMessageBox.Yes else "deny"


def require(description: str) -> None:
    """Ask for approval (GUI thread) or raise approval_denied / approval_timeout."""
    timeout = timeout_seconds()
    forced = os.environ.get(TEST_DECISION_ENVIRONMENT, "").strip().lower()
    if _decider is not None:
        decision = _decider(description, timeout)
    elif forced in {"allow", "deny"}:
        decision = forced
    else:
        decision = _dialog(description, timeout)
    if decision == "allow":
        return
    if decision == "timeout":
        raise BridgeError("approval_timeout", f"No answer within {timeout:g} s; nothing was changed: {description}")
    raise BridgeError("approval_denied", f"The user declined; nothing was changed: {description}")


def check(module: str, function: str, arguments: dict, mutates: bool, document=None) -> None:
    """Hook for the GUI executor: ask when the current mode requires it for this call."""
    current = mode()
    if current == "off":
        return
    reason = destructive_reason(module, function, arguments, document)
    if reason is None and current == "all" and mutates:
        reason = f"Run '{function}' (changes the document)"
    if reason is not None:
        require(reason)
