"""Run the bridge inside freecadcmd, without any window.

``freecad-mcp headless`` starts freecadcmd with this module. Modelling, documents, analysis, exports and solvers work;
pictures, the 3D view, colors and TechDraw export need the FreeCAD GUI and are refused with ``gui_required``.

freecadcmd has a FreeCADGui module without most of its content. ``install`` adds the few calls that modelling operations use;
they are only installed when no GUI is running.
"""

import os
import signal

import FreeCAD

# (module, function) pairs that need a window; transparency and colors exist only on view objects.
GUI_ONLY = {
    "view_ops": {"set_view", "fit_all", "screenshot", "set_color", "set_transparency", "get_console_log"},
    "geometry_ops": {"capture_view", "get_view_state", "highlight_subelements"},
    "techdraw_ops": {"export_page"},
    "fem_ops": {"show_results"},
}


def needs_gui(module: str, function: str) -> bool:
    return not getattr(FreeCAD, "GuiUp", True) and function in GUI_ONLY.get(module.rsplit(".", 1)[-1], ())


class _ModifiedTracker:
    """The "has unsaved changes" flag that the GUI document normally keeps; closing without saving must still be refused."""

    def __init__(self):
        self.modified = set()

    def slotCreatedObject(self, obj):
        self.modified.add(obj.Document.Name)

    def slotDeletedObject(self, obj):
        self.modified.add(obj.Document.Name)

    def slotChangedObject(self, obj, _property):
        self.modified.add(obj.Document.Name)

    def slotFinishSaveDocument(self, document, _file_name):
        self.modified.discard(document.Name)

    def slotDeletedDocument(self, document):
        self.modified.discard(document.Name)


class _GuiDocument:
    def __init__(self, tracker, name):
        self._tracker, self._name = tracker, name

    @property
    def Modified(self):
        return self._name in self._tracker.modified

    @Modified.setter
    def Modified(self, value):
        (self._tracker.modified.add if value else self._tracker.modified.discard)(self._name)

    def getObject(self, _name):
        return None  # FreeCAD asks this for obj.ViewObject; there are no view objects

    def activeView(self):
        from freecad_ai_bridge.contracts import BridgeError

        raise BridgeError("gui_required", "This needs the FreeCAD GUI; the bridge is running without one")


class _NoSelection:
    def getSelectionEx(self, *_arguments):
        return []

    def getSelection(self, *_arguments):
        return []

    def clearSelection(self, *_arguments):
        return None

    def addSelection(self, *_arguments):
        return None


_tracker = None


def install() -> None:
    """Add the missing FreeCADGui calls (only without a GUI; safe to call twice)."""
    global _tracker
    if FreeCAD.GuiUp or _tracker is not None:
        return
    import FreeCADGui

    _tracker = _ModifiedTracker()
    FreeCAD.addDocumentObserver(_tracker)
    FreeCADGui.updateGui = lambda: None
    FreeCADGui.Selection = _NoSelection()
    FreeCADGui.setActiveDocument = lambda name: FreeCAD.setActiveDocument(name) if name else None
    FreeCADGui.getDocument = lambda name: _GuiDocument(_tracker, name if isinstance(name, str) else name.Name)


def mark_clean(doc_name: str) -> None:
    """A file that was just opened has no unsaved changes, although loading it changed every object."""
    if _tracker is not None:
        _tracker.modified.discard(doc_name)


def run(host: str = None, port: int = None) -> None:
    """Start the bridge and serve until the process is stopped."""
    try:
        from PySide6 import QtCore
    except ImportError:
        from PySide2 import QtCore

    install()
    application = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
    from freecad_ai_bridge import rpc_server
    from freecad_ai_bridge.endpoint import resolve_endpoint

    default_host, default_port = resolve_endpoint("127.0.0.1", 9875)
    rpc_server.start_server(host or default_host, port or default_port)
    if rpc_server._server is None:
        os._exit(1)
    print(f"FreeCAD AI Bridge running without GUI on {host or default_host}:{port or default_port}; stop with Ctrl+C", flush=True)
    for name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: application.quit())
    application.exec()  # the executor's 50 ms polling timer lets Python run the signal handlers
    rpc_server.stop_server()
