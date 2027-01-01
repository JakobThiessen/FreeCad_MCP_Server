"""FreeCAD-free helpers for the API surface snapshots (CI plan stage C3, docs/archive/CI_PLAN.md).

``scan_source`` lists what the addon source depends on; ``compare`` diffs two snapshots written by
``scripts/freecad_api_snapshot.py``. Both run in plain Python so host tests and CI need no FreeCAD.
"""

import re
from pathlib import Path

MODULES = ("FreeCAD", "App", "Part", "Sketcher", "Mesh", "MeshPart", "Import", "TechDraw", "Draft", "Arch",
           "ArchComponent", "Path", "CAM", "Fem", "ObjectsFem", "Spreadsheet", "Materials", "Measure", "Points",
           "Surface")
TYPE_PREFIXES = ("App", "Part", "PartDesign", "Sketcher", "Spreadsheet", "TechDraw", "Assembly", "Mesh", "Fem",
                 "Path", "CAM", "Draft", "Arch", "Measure", "Points", "Surface")
# Names that look like object types but are property types or the document class; they are not created as objects.
NOT_OBJECT_TYPES = re.compile(r"^App::(Property|Document$)")


def scan_source(root: Path):
    """Return (sorted object type ids, {module: sorted attribute names}) named in the addon source."""
    types, attrs = set(), {}
    attr_re = re.compile(r"\b(" + "|".join(MODULES) + r")\.([A-Za-z_][A-Za-z_0-9]*)")
    type_re = re.compile(r"[\"'](" + "|".join(TYPE_PREFIXES) + r")::([A-Za-z0-9_]+)[\"']")
    for path in sorted((Path(root) / "freecad_addon").rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        types.update(f"{a}::{b}" for a, b in type_re.findall(text))
        for module, name in attr_re.findall(text):
            attrs.setdefault(module, set()).add(name)
    types = sorted(t for t in types if not NOT_OBJECT_TYPES.match(t))
    return types, {m: sorted(v) for m, v in sorted(attrs.items())}


def compare(old: dict, new: dict) -> dict:
    """Return what got worse from ``old`` to ``new`` as sorted lists of short strings (empty = nothing lost).

    Added types/properties are not a problem and not reported. Items that were already missing in ``old``
    (not created in either version) are baseline noise and not reported either.
    """
    report = {"type_lost": [], "property_removed": [], "property_type_changed": [], "enum_choice_removed": [],
              "module_attr_lost": [], "module_not_importable": []}
    for type_id, before in old.get("types", {}).items():
        after = new.get("types", {}).get(type_id)
        if not before.get("exists"):
            continue
        if not after or not after.get("exists"):
            report["type_lost"].append(type_id)
            continue
        for prop, kind in before.get("properties", {}).items():
            now = after.get("properties", {}).get(prop)
            if now is None:
                report["property_removed"].append(f"{type_id}.{prop}")
            elif now != kind:
                report["property_type_changed"].append(f"{type_id}.{prop}: {kind} -> {now}")
        for prop, choices in before.get("enumerations", {}).items():
            gone = sorted(set(choices) - set(after.get("enumerations", {}).get(prop, [])))
            if gone:
                report["enum_choice_removed"].append(f"{type_id}.{prop}: {', '.join(gone)}")
    for module, before in old.get("modules", {}).items():
        after = new.get("modules", {}).get(module)
        if not before.get("importable", True):
            continue
        if after is None or not after.get("importable", True):
            report["module_not_importable"].append(module)
            continue
        report["module_attr_lost"] += [f"{module}.{n}" for n in after.get("missing", [])
                                       if n not in before.get("missing", [])]
    return {key: sorted(set(value)) for key, value in report.items()}
