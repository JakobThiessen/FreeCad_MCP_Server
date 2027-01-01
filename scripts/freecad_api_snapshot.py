"""Record the FreeCAD API surface this project depends on (CI plan stage C3, docs/archive/CI_PLAN.md).

Run inside FreeCAD, no GUI needed:

    freecadcmd scripts/freecad_api_snapshot.py            (output path from FREECAD_API_SNAPSHOT_OUT)

What is recorded, derived from the addon source so the list cannot go stale:
  * every document object type id the addon names (``"Part::Box"`` and so on): does it exist, which
    properties it has with their property type, and the choices of enumeration properties;
  * every ``Module.attribute`` the addon uses for the FreeCAD modules listed in MODULES: does it exist.

The snapshot is JSON. ``scripts/compare_api_snapshots.py`` and ``tests/test_api_surface.py`` compare snapshots, so
a FreeCAD update shows up as a diff before any long gate run. Nothing is written into the source tree except the
output file you name; the temporary document is closed again.
"""

import json
import os
import sys
from pathlib import Path

import FreeCAD

sys.path.insert(0, str(Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd() / "scripts"))
from api_surface_lib import scan_source  # noqa: E402  (FreeCAD-free helper, also used by the host tests)


def _root() -> Path:
    env = os.environ.get("FREECAD_MCP_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1] if "__file__" in globals() else Path.cwd()


def snapshot_types(type_ids):
    doc = FreeCAD.newDocument("api_snapshot")
    result = {}
    try:
        for type_id in type_ids:
            entry = {}
            try:
                obj = doc.addObject(type_id, "Probe")
            except Exception as exc:  # unknown type or needs a GUI/body
                entry["exists"] = False
                entry["error"] = type(exc).__name__ + ": " + str(exc)[:120]
                result[type_id] = entry
                continue
            entry["exists"] = True
            props, enums = {}, {}
            for name in sorted(obj.PropertiesList):
                try:
                    props[name] = obj.getTypeIdOfProperty(name)
                    if props[name] == "App::PropertyEnumeration":
                        enums[name] = list(obj.getEnumerationsOfProperty(name))
                except Exception as exc:
                    props[name] = "error:" + type(exc).__name__
            entry["properties"] = props
            if enums:
                entry["enumerations"] = enums
            result[type_id] = entry
            try:
                doc.removeObject(obj.Name)
            except Exception:
                pass
    finally:
        FreeCAD.closeDocument(doc.Name)
    return result


def snapshot_modules(attrs):
    result = {}
    for module, names in attrs.items():
        entry = {"importable": True, "missing": []}
        if module in ("FreeCAD", "App"):
            mod = FreeCAD
        else:
            try:
                mod = __import__(module)
            except Exception as exc:
                entry["importable"] = False
                entry["error"] = type(exc).__name__ + ": " + str(exc)[:120]
                entry["used"] = names
                result[module] = entry
                continue
        entry["missing"] = [n for n in names if not hasattr(mod, n)]
        entry["used"] = names
        result[module] = entry
    return result


def main():
    out = os.environ.get("FREECAD_API_SNAPSHOT_OUT")
    if not out:
        raise SystemExit("set FREECAD_API_SNAPSHOT_OUT to the JSON file to write")
    root = _root()
    type_ids, attrs = scan_source(root)
    version = FreeCAD.Version()
    data = {
        "freecad_version": ".".join(version[:3]),
        "freecad_build": version[3] if len(version) > 3 else "",
        "python": sys.version.split()[0],
        "types": snapshot_types(type_ids),
        "modules": snapshot_modules(attrs),
    }
    Path(out).write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
    print(f"api snapshot {data['freecad_version']}: {len(data['types'])} types, {len(data['modules'])} modules -> {out}")


main()
