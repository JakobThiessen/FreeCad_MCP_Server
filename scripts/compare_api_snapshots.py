"""Compare two FreeCAD API snapshots: ``python scripts/compare_api_snapshots.py OLD.json NEW.json``.

Exit 0 when nothing got lost from OLD to NEW, 1 otherwise. Use it after running
``freecadcmd scripts/freecad_api_snapshot.py`` on a new FreeCAD version (see docs/archive/CI_PLAN.md, stage C3).
"""

import json
import sys
from pathlib import Path

from api_surface_lib import compare


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    old, new = (json.loads(Path(p).read_text(encoding="utf-8")) for p in argv[1:])
    report = compare(old, new)
    print(f"FreeCAD {old['freecad_version']} -> {new['freecad_version']}")
    lost = 0
    for key, items in report.items():
        if items:
            lost += len(items)
            print(f"{key} ({len(items)}):")
            for item in items:
                print("  " + item)
    print("nothing lost" if not lost else f"{lost} item(s) lost")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
