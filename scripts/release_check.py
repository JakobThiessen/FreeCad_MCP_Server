"""Run the release checks of this checkout against one or more FreeCAD runtimes (Windows or Linux).

    python scripts/release_check.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" --freecad C:/FreeCAD_26.3/bin/freecad.exe \
        --old-python <venv with mcp==1.30.0>/Scripts/python.exe

Steps: host (unit tests, Ruff), then per runtime native (integration suite), stage12 (parallel, both passes), gates (opt-in and
multi-agent MCP gates) and smoke (scripts/ci_freecad_smoke.py). Every FreeCAD instance is started by these tools with its own
profile and port; a FreeCAD session of the user is not touched. Logs and report.json go to a new temporary directory.

A step that cannot run (no Ruff, no --old-python for stage12c) is reported as SKIP and the run is not green unless
--allow-skips is given. Not part of this check: the mouse gate tests/live_agents_mouse.py.
On Linux the AppImage's AppRun is the executable; a display (WSLg, Xvfb) is required. Under WSL use release_check_wsl.sh.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import freecad_process  # noqa: E402 - sys.path must be set before this import
from run_stage12_parallel import QUIET_USER_CFG  # noqa: E402

STEPS = ("host", "native", "stage12", "gates", "smoke")
GATES = ("live_headless", "live_bom", "live_bom_drawing", "live_cam_runtime", "live_cam_job", "live_cam_reference",
         "live_cam_posts", "live_bim", "live_fem_runtime", "live_fem_setup", "live_fem_mesh",
         "live_fem_solve", "live_agents_instances", "live_agents_locks", "live_agents_token", "live_agents_approval",
         "live_addon_operations", "live_fem_thermal", "live_fem_advanced", "live_sheetmetal", "live_batch_check", "live_assembly_motion", "live_bugfixes",
         "live_drawing_exchange", "live_modeling_options",
         "live_drawing_check", "live_cam_simulation", "live_fem_contact",
         "live_parameters_configurations", "live_parameters_expressions", "live_surface_freeform", "live_surface_tools", "live_surface_shaping", "live_sheetmetal_press", "live_text_freeform", "live_text", "live_modeling_gaps",
         "live_colour_cancel", "live_drawing_review", "live_assembly_linkage", "live_gears", "live_drivetrain", "live_machine_parts")
USER_HOME = tempfile.mkdtemp(prefix="freecad-release-home-")
NATIVE_TIMEOUT, STAGE12_TIMEOUT, GATE_TIMEOUT = 3000, 3 * 3600, 1200


def environment(**extra):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join([str(ROOT / "src"), str(ROOT / "tests")]))
    for name in ("FREECAD_MCP_PORT", "FREECAD_MCP_HOST", "FREECAD_MCP_TOOLSETS", "FREECAD_MCP_TOKEN", "FREECAD_MCP_CONFIRM"):
        env.pop(name, None)
    # an add-on installed in the user's FreeCAD profile would otherwise be loaded instead of the checkout
    env.setdefault("FREECAD_USER_HOME", USER_HOME)
    env.update(extra)
    return env


class Report:
    def __init__(self, out):
        self.out, self.results = out, []

    def add(self, runtime, step, status, seconds, detail=""):
        self.results.append({"runtime": runtime, "step": step, "status": status, "seconds": round(seconds), "detail": detail})
        print(f"{status:4} {runtime:6} {step:32} {seconds:5.0f} s  {detail}", flush=True)
        (self.out / "report.json").write_text(json.dumps(self.results, indent=2), encoding="utf-8")


def run(command, log, timeout, env=None):
    """Run one command with its output in ``log``; returns (exit code or None on timeout, seconds, last output line)."""
    started = time.monotonic()
    with open(log, "w", encoding="utf-8", errors="replace") as stream:
        process = freecad_process.start(command, cwd=ROOT, env=env or environment(), stdout=stream, stderr=subprocess.STDOUT)
        try:
            code = process.wait(timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            freecad_process.stop(process)
    lines = [line.strip() for line in Path(log).read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    return code, time.monotonic() - started, (lines[-1][:120] if lines else "")


def host_step(report):
    code, seconds, last = run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
                              report.out / "host_tests.log", 1800)
    report.add("host", "unittest", "PASS" if code == 0 else "FAIL", seconds, last)
    ruff = shutil.which("ruff")
    command = [ruff] if ruff else [sys.executable, "-m", "ruff"]
    if not ruff and subprocess.run(command + ["--version"], capture_output=True).returncode:
        report.add("host", "ruff", "SKIP", 0, "Ruff is not installed (CI uses ruff==0.17.8)")
        return
    code, seconds, last = run(command + ["check", "--no-cache", "src", "freecad_addon", "tests", "scripts"],
                              report.out / "ruff.log", 600)
    report.add("host", "ruff", "PASS" if code == 0 else "FAIL", seconds, last)


def native_step(report, exe, tag, port, pattern="test_*"):
    """The integration suite runs inside a GUI started with tests/start_bridge.FCMacro (workspace addon)."""
    work = Path(tempfile.mkdtemp(prefix=f"native-{tag}-", dir=report.out))
    (work / "user.cfg").write_text(QUIET_USER_CFG, encoding="utf-8")
    result = work / "result.json"
    env = environment(FREECAD_INTEGRATION_REPORT=str(result), FREECAD_TEST_PORT=str(port), FREECAD_INTEGRATION_PATTERN=pattern)
    started = time.monotonic()
    with open(report.out / f"{tag}_native.log", "w", encoding="utf-8", errors="replace") as stream:
        process = freecad_process.start([exe, "--user-cfg", str(work / "user.cfg"), "--system-cfg", str(work / "system.cfg"),
                                         str(ROOT / "tests" / "start_bridge.FCMacro")],
                                        cwd=work, env=env, stdout=stream, stderr=subprocess.STDOUT)
        try:
            while not result.exists() and process.poll() is None and time.monotonic() - started < NATIVE_TIMEOUT:
                time.sleep(1)
            time.sleep(1)  # let the writer finish
        finally:
            freecad_process.stop(process)
    seconds = time.monotonic() - started
    if not result.exists():
        report.add(tag, "native", "FAIL", seconds, "no report (FreeCAD ended or timed out)")
        return
    data = json.loads(result.read_text(encoding="utf-8"))
    (report.out / f"{tag}_native_output.log").write_text(data.get("output", ""), encoding="utf-8")
    modules = data.get("runtime", {}).get("loaded_modules", {})
    foreign = [name for name, module in modules.items() if not Path(module["path"]).is_relative_to(ROOT)]
    status = "PASS" if data["success"] and data["tests"] and modules and not foreign else "FAIL"
    detail = f"{data['tests']} tests" + (f"; loaded from outside the checkout: {foreign[0]}" if foreign else "")
    report.add(tag, "native", status, seconds, detail)


def stage12_step(report, exe, tag, port, passes, workers):
    code, seconds, last = run([sys.executable, "-B", "tests/run_stage12_parallel.py", "--freecad", exe, "--workers", str(workers),
                               "--passes", str(passes), "--base-port", str(port)],
                              report.out / f"{tag}_stage12.log", STAGE12_TIMEOUT)
    report.add(tag, "stage12", "PASS" if code == 0 else "FAIL", seconds, last)


def gates_step(report, exe, tag, port, old_python):
    for index, gate in enumerate(GATES):
        command = [sys.executable, "-B", f"tests/{gate}.py"]
        extra = {"FREECAD_TEST_EXE": exe}
        if gate in ("live_agents_instances", "live_agents_locks", "live_agents_token"):
            command += ["--freecad", exe, "--ports", f"{port + 40},{port + 41}"]
        elif gate == "live_addon_operations":
            if not old_python:
                report.add(tag, gate, "SKIP", 0, "needs --old-python (a venv with mcp==1.30.0)")
                continue
            extra["FREECAD_12C_OLD_PYTHON"] = old_python
        else:
            command += ["--port", str(port + index)]
        code, seconds, last = run(command, report.out / f"{tag}_{gate}.log",
                                  GATE_TIMEOUT * (3 if gate == "live_sheetmetal" else 1), environment(**extra))
        note = "" if code == 0 else last
        if code == 0 and gate == "live_sheetmetal" and not os.environ.get("SHEETMETAL_DIR"):
            note = "only the missing-add-on path; set SHEETMETAL_DIR to the SheetMetal add-on for the real test"
        report.add(tag, gate, "PASS" if code == 0 else "FAIL", seconds, note)


def smoke_step(report, exe, tag, port):
    code, seconds, last = run([sys.executable, "-B", "scripts/ci_freecad_smoke.py", "--freecad", exe, "--port", str(port)],
                              report.out / f"{tag}_smoke.log", 1200)
    report.add(tag, "smoke", "PASS" if code == 0 else "FAIL", seconds, last)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--freecad", action="append", default=[], help="FreeCAD GUI executable or AppRun; repeat per runtime")
    parser.add_argument("--steps", default=",".join(STEPS), help=f"comma-separated subset of {','.join(STEPS)}")
    parser.add_argument("--old-python", default=os.environ.get("FREECAD_12C_OLD_PYTHON", ""), help="Python with mcp<2 for stage12c")
    parser.add_argument("--passes", type=int, choices=(1, 2), default=2, help="stage12 passes; a release needs 2")
    parser.add_argument("--workers", type=int, default=3, help="parallel stage12 instances")
    parser.add_argument("--base-port", type=int, default=9950)
    parser.add_argument("--pattern", default="test_*", help="native tests to run (comma-separated globs)")
    parser.add_argument("--out", default="", help="directory for logs (default: new temporary directory)")
    parser.add_argument("--allow-skips", action="store_true", help="exit 0 although steps were skipped")
    args = parser.parse_args(argv)
    steps = [step for step in args.steps.split(",") if step]
    unknown = sorted(set(steps) - set(STEPS))
    if unknown:
        parser.error(f"unknown steps: {', '.join(unknown)}")
    if set(steps) - {"host"} and not args.freecad:
        parser.error("--freecad is required for these steps")
    for exe in args.freecad:
        if not Path(exe).is_file():
            parser.error(f"not found: {exe}")
    out = Path(args.out).resolve() if args.out else Path(tempfile.mkdtemp(prefix="freecad-release-check-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"logs: {out}", flush=True)
    report = Report(out)
    if "host" in steps:
        host_step(report)
    for number, exe in enumerate(args.freecad):
        tag, port = f"fc{number + 1}", args.base_port + number * 100
        print(f"{tag} = {exe}", flush=True)
        if "native" in steps:
            native_step(report, exe, tag, port + 60, args.pattern)
        # stage12 and the gates use separate ports and instances, so they run side by side
        with ThreadPoolExecutor(2) as pool:
            jobs = []
            if "stage12" in steps:
                jobs.append(pool.submit(stage12_step, report, exe, tag, port, args.passes, args.workers))
            if "gates" in steps:
                jobs.append(pool.submit(gates_step, report, exe, tag, port + 10, args.old_python))
            for job in jobs:
                job.result()
        if "smoke" in steps:
            smoke_step(report, exe, tag, port + 70)
    failed = [r for r in report.results if r["status"] == "FAIL"]
    skipped = [r for r in report.results if r["status"] == "SKIP"]
    print(f"{len(report.results) - len(failed) - len(skipped)} passed, {len(failed)} failed, {len(skipped)} skipped; "
          f"report: {out / 'report.json'}")
    return 1 if failed or (skipped and not args.allow_skips) or not report.results else 0


if __name__ == "__main__":
    sys.exit(main())
