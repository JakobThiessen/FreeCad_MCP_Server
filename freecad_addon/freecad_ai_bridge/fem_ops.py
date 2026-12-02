"""FEM runtime probe (stage 15a). Read-only: no document access, no tool, no solver run.

Reports whether the FEM workbench, CalculiX (ccx) and Gmsh are usable. Everything is imported lazily so FreeCAD
without FEM keeps loading the bridge unchanged. Results are cached for the process lifetime (binaries do not
change while FreeCAD runs).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

import FreeCAD

_CACHE: dict | None = None
_PROBE_TIMEOUT_S = 10
_GMSH_PREF = "User parameter:BaseApp/Preferences/Mod/Fem/Gmsh"


def _run_version(path: str, args: list[str], pattern: str) -> str | None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        done = subprocess.run([path, *args], input="", capture_output=True, text=True, timeout=_PROBE_TIMEOUT_S,
                              creationflags=flags, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(pattern, (done.stdout or "") + (done.stderr or ""))
    return match.group(1) if match else None


def _bin_dir() -> str:
    home = getattr(FreeCAD, "getHomePath", lambda: "")()
    return os.path.join(home, "bin") if home else ""


def _find_ccx() -> str | None:
    try:
        import femsolver.settings as settings
        configured = settings.get_binary("Calculix")
    except Exception:  # noqa: BLE001 - probe must never raise
        configured = None
    candidates = [configured] if configured else []
    candidates += [os.path.join(_bin_dir(), "ccx.exe"), os.path.join(_bin_dir(), "ccx"), shutil.which("ccx")]
    for candidate in candidates:
        if not candidate:
            continue
        resolved = candidate if os.path.isabs(candidate) else os.path.join(_bin_dir(), candidate)
        if os.path.isfile(resolved):
            return os.path.abspath(resolved)
    return None


def _find_gmsh() -> str | None:
    try:
        configured = FreeCAD.ParamGet(_GMSH_PREF).GetString("gmshBinaryPath", "")
    except Exception:  # noqa: BLE001 - probe must never raise
        configured = ""
    candidates = [configured, os.path.join(_bin_dir(), "gmsh.exe"), os.path.join(_bin_dir(), "gmsh"), shutil.which("gmsh")]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def _probe_runtime(refresh: bool = False) -> dict:
    """Structured availability report; missing parts are reported, never raised."""
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    problems: list[str] = []
    try:
        import Fem  # noqa: F401
        import ObjectsFem  # noqa: F401
        fem_module = True
    except ImportError as exc:
        fem_module = False
        problems.append(f"FEM workbench modules not importable: {exc}")
    ccx_path, gmsh_path = _find_ccx(), _find_gmsh()
    ccx_version = _run_version(ccx_path, ["-v"], r"Version\s+([\d.]+)") if ccx_path else None
    gmsh_version = _run_version(gmsh_path, ["--version"], r"(\d+\.\d+\.\d+)") if gmsh_path else None
    if not ccx_path:
        problems.append("CalculiX (ccx) not found")
    if not gmsh_path:
        problems.append("Gmsh not found")
    _CACHE = {
        "stage": "15a",
        "status": "runtime_probe_only",
        "usable": fem_module and bool(ccx_path) and bool(gmsh_path),
        "fem_module": fem_module,
        "ccx": {"path": ccx_path, "version": ccx_version},
        "gmsh": {"path": gmsh_path, "version": gmsh_version},
        "problems": problems,
    }
    return _CACHE
