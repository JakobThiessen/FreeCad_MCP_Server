"""Run a small native FreeCAD smoke subset in a real FreeCAD GUI process (CI plan stage C4, docs/CI_PLAN.md).

    python scripts/ci_freecad_smoke.py --freecad "C:/path/FreeCAD/bin/freecad.exe" [--pattern a,b] [--timeout 900]

The addon needs the GUI event loop (QTimer executor), so freecadcmd is not enough; GitHub's Windows runners have an
interactive desktop, so freecad.exe works there. The script starts FreeCAD with tests/start_bridge.FCMacro and a
private profile in a temp directory, waits for the report written by the macro, prints it and stops only the process
it started. Exit 0 only if every selected test ran and passed. This does not replace `--stage12-only`.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATTERN = ",".join((
    "test_symmetric_pad",
    "test_stage5_reference_profiles_are_fully_constrained_and_editable",
    "test_stage6a_datums_and_pad_end_conditions",
    "test_stage7a_part_and_surface_construction",
    "test_linear_pattern",
    "test_stage3_document_properties_and_files",
    "test_rpc_undo_redo_and_rollback",
    "test_export_step_roundtrip",
    "test_stage4a_geometry_variants_and_invalid_inputs",
))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--freecad", required=True, help="path to the freecad (GUI) executable")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help="comma separated test name globs")
    parser.add_argument("--timeout", type=float, default=900, help="seconds to wait for the report")
    parser.add_argument("--port", type=int, default=9899)
    args = parser.parse_args(argv)

    freecad = Path(args.freecad)
    if not freecad.is_file():
        print(f"FreeCAD executable not found: {freecad}")
        return 2
    work = Path(tempfile.mkdtemp(prefix="freecad-ci-smoke-"))
    report = work / "report.json"
    env = {**os.environ, "FREECAD_TEST_PORT": str(args.port), "FREECAD_INTEGRATION_REPORT": str(report),
           "FREECAD_INTEGRATION_PATTERN": args.pattern}
    command = [str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"),
               str(ROOT / "tests" / "start_bridge.FCMacro")]
    print("starting", " ".join(command))
    process = subprocess.Popen(command, env=env, cwd=str(work))
    try:
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline and not report.exists():
            if process.poll() is not None and not report.exists():
                print(f"FreeCAD exited with code {process.returncode} before writing a report")
                return 3
            time.sleep(2)
        if not report.exists():
            print(f"no report after {args.timeout:.0f} s")
            return 4
        time.sleep(1)  # let the macro finish writing
        result = json.loads(report.read_text(encoding="utf-8"))
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(30)
            except subprocess.TimeoutExpired:
                process.kill()
    print(result.get("output", ""))
    selected = [name for name in args.pattern.split(",") if name]
    ran = result.get("tests", 0)
    print(f"FreeCAD {'.'.join(map(str, result['runtime']['freecad_version'][:3]))}: {ran} test(s) ran, "
          f"success={result.get('success')}")
    if ran < len(selected):
        print(f"expected {len(selected)} tests but only {ran} ran (renamed test?)")
        return 5
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
