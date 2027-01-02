"""Security filter for commands executed via RPC.

Provides RPC allowlisting and a best-effort raw-code filter, not a sandbox.
"""

import importlib
import inspect
import os

from freecad_ai_bridge.contracts import BridgeError

BLOCKED_PATTERNS = [
    "os.system",
    "os.popen",
    "os.exec",
    "os.spawn",
    "os.remove",
    "os.unlink",
    "os.rmdir",
    "shutil.rmtree",
    "subprocess",
    "__import__('os')",
    "__import__('subprocess')",
    "importlib.import_module('os')",
    "importlib.import_module('subprocess')",
    "eval(",
    "compile(",
    "open(",  # Block file operations except through FreeCAD API
]

# Modules that are allowed for execute_function calls
ALLOWED_MODULES = [
    "freecad_ai_bridge.operations",
    "freecad_ai_bridge.document_ops",
    "freecad_ai_bridge.geometry_ops",
    "freecad_ai_bridge.sketcher_ops",
    "freecad_ai_bridge.partdesign_ops",
    "freecad_ai_bridge.assist_ops",
    "freecad_ai_bridge.part_ops",
    "freecad_ai_bridge.assembly_ops",
    "freecad_ai_bridge.techdraw_ops",
    "freecad_ai_bridge.draft_ops",
    "freecad_ai_bridge.bim_ops",
    "freecad_ai_bridge.fem_ops",
    "freecad_ai_bridge.cam_ops",
    "freecad_ai_bridge.sheetmetal_ops",
    "freecad_ai_bridge.frame_ops",
    "freecad_ai_bridge.recipes",
    "freecad_ai_bridge.standard_ops",
    "freecad_ai_bridge.gear_ops",
    "freecad_ai_bridge.drivetrain_ops",
    "freecad_ai_bridge.laser_ops",
    "freecad_ai_bridge.print_ops",
    "freecad_ai_bridge.steel_ops",
    "freecad_ai_bridge.carpentry_ops",
    "freecad_ai_bridge.roof_ops",
    "freecad_ai_bridge.wood_ops",
    "freecad_ai_bridge.mill_ops",
    "freecad_ai_bridge.engine_ops",
    "freecad_ai_bridge.emotor_ops",
    "freecad_ai_bridge.valve_ops",
    "freecad_ai_bridge.spring_ops",
    "freecad_ai_bridge.weld_ops",
    "freecad_ai_bridge.mesh_ops",
    "freecad_ai_bridge.exchange_ops",
    "freecad_ai_bridge.view_ops",
    "freecad_ai_bridge.lint_ops",
    "freecad_ai_bridge.parameter_ops",
]


def raw_python_enabled() -> bool:
    """Enable unrestricted developer execution only through an explicit opt-in."""
    return os.environ.get("FREECAD_MCP_ALLOW_RAW_PYTHON") == "1"


def check_command(command: str) -> bool:
    """Return True if the command is allowed, False if blocked."""
    command_lower = command.lower()
    for pattern in BLOCKED_PATTERNS:
        if pattern.lower() in command_lower:
            return False
    return True


def check_module(module: str) -> bool:
    """Return True if the module is in the allowed list."""
    return module in ALLOWED_MODULES


def resolve_function(module: str, function: str):
    """Resolve only public Python functions defined in an allowed bridge module."""
    if not check_module(module) or not function.isidentifier() or function.startswith("_"):
        raise BridgeError("rpc_not_allowed", "RPC function is not allowed")
    target = getattr(importlib.import_module(module), function, None)
    if not inspect.isfunction(target) or target.__module__ != module:
        raise BridgeError("rpc_not_allowed", "RPC target must be a public bridge operation")
    return target
