"""CAM operations for the bridge (stage 13).

13a only provides the runtime probe (``get_capabilities.cam_runtime``): no operation is registered yet.
``import Path``/``CAM`` stays lazy so a FreeCAD without the CAM workbench still loads the bridge.
G-code and toolpaths are observations about the modelled job, never machine-checked programs.
"""

from __future__ import annotations

import os

STAGE = "13a"
STATUS = "runtime_probe_only"

# Operation modules the contract may later wrap. The probe reports which of them exist in the running FreeCAD
# (the set differs between 1.1.x and 26.x), it does not import or execute them.
KNOWN_OPERATION_MODULES = (
    "Profile", "Pocket", "PocketShape", "MillFace", "MillFacing", "PlanarSurface", "Drilling", "Tapping", "Engrave",
    "Vcarve", "Helix", "Slot", "Deburr", "Adaptive", "ThreadMilling", "Flute", "Surface", "Waterline", "RotarySurface",
    "Custom", "Probe",
)
TARGET_POST = "grbl"   # user decision C2 (2026-12-10); other shipped posts are only listed

_CACHE: dict | None = None


def _module_dir(module_name: str) -> str | None:
    try:
        import importlib

        module = importlib.import_module(module_name)
    except Exception:   # noqa: BLE001 - the probe must never raise
        return None
    paths = list(getattr(module, "__path__", []) or [])
    if paths:
        return paths[0]
    file = getattr(module, "__file__", None)
    return os.path.dirname(file) if file else None


def _shipped_postprocessors() -> list[str]:
    """Names of postprocessors that ship with FreeCAD (``*_post.py``); user macro directories are not scanned."""
    directory = _module_dir("Path.Post.scripts")
    if not directory or not os.path.isdir(directory):
        return []
    names = {name[: -len("_post.py")] for name in os.listdir(directory) if name.endswith("_post.py")}
    return sorted(names)


def _present_operation_modules() -> list[str]:
    directory = _module_dir("Path.Op")
    if not directory or not os.path.isdir(directory):
        return []
    files = {name[:-3] for name in os.listdir(directory) if name.endswith(".py")}
    return [name for name in KNOWN_OPERATION_MODULES if name in files]


def _toolbit_shapes() -> list[str]:
    try:
        import Path.Tool.toolbit as toolbit
    except Exception:   # noqa: BLE001
        return []
    return sorted(name[len("ToolBit"):].lower() for name in dir(toolbit) if name.startswith("ToolBit") and name != "ToolBit")


def _probe_runtime(refresh: bool = False) -> dict:
    """Structured availability report; missing parts are reported, never raised."""
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    problems: list[str] = []
    cam_module = path_module = False
    try:
        import Path  # noqa: F401

        path_module = True
    except ImportError as exc:
        problems.append(f"Path module not importable: {exc}")
    try:
        import CAM  # noqa: F401

        cam_module = True
    except ImportError as exc:
        problems.append(f"CAM module not importable: {exc}")
    importable = {}
    for module_name in ("Path.Main.Job", "Path.Op.Profile", "Path.Tool.toolbit", "Path.Post.Processor"):
        try:
            __import__(module_name)
            importable[module_name] = True
        except Exception as exc:   # noqa: BLE001
            importable[module_name] = False
            problems.append(f"{module_name} not importable: {type(exc).__name__}: {exc}")
    posts = _shipped_postprocessors()
    if TARGET_POST not in posts:
        problems.append(f"Postprocessor '{TARGET_POST}' not shipped with this FreeCAD")
    operations = _present_operation_modules()
    usable = cam_module and path_module and all(importable.values()) and TARGET_POST in posts and "Profile" in operations
    _CACHE = {
        "stage": STAGE,
        "status": STATUS,
        "host_toolset": "cam (opt-in: FREECAD_MCP_TOOLSETS=all,cam; no cam_ tool registered in 13a)",
        "usable": usable,
        "cam_module": cam_module,
        "path_module": path_module,
        "modules": importable,
        "operation_modules": operations,
        "toolbit_shapes": _toolbit_shapes(),
        "postprocessors": posts,
        "target_postprocessor": TARGET_POST,
        "target_postprocessor_available": TARGET_POST in posts,
        "problems": problems,
        "notice": "Toolpaths and G-code are observations about the modelled job, not machine-checked.",
    }
    return _CACHE
