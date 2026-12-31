"""Stage 12 total run spread over several isolated FreeCAD instances (docs/CI_PLAN.md, S12-Laufzeit / F).

    python tests/run_stage12_parallel.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" [--workers 3] [--passes 2]
                                         [--gates a,b] [--base-port 9960] [--weights report.json]

The 25 gates x 2 passes of `mcp_smoke.py --stage12-only` run serially in one GUI. Gates share no files and no documents (each works in
its own run directory), so every (pass, gate) pair is an independent task. The pairs are distributed greedily by measured duration
(longest first) over N isolated FreeCAD GUI processes (own profile, own port, own ready file, raw Python off); each worker runs
`mcp_smoke.py --stage12-only --stage12-tasks=...` against its instance. Exit 0 only if every task of every worker passed and the number
of passed tasks equals passes x gates. Only the processes started here are stopped. A merged report (gates, seconds, tool seconds)
is written to the temp directory. `--passes 1` is for interim checks; the release check keeps both passes.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import freecad_process  # noqa: E402 - sys.path must be set before this import

# Gate IDs of `mcp_smoke.py --stage12-only` with their typical duration in seconds (FreeCAD 1.1.4 / 26.3.0, one pass, 2026-12-20);
# a host test keeps this list identical to the checks of mcp_smoke.py. `--weights <report.json>` replaces the estimates by a real run.
GATE_SECONDS = {
    "normal_mode": 10, "contracts": 9, "document_parameters": 14, "geometry": 17, "sketcher": 7, "partdesign": 5, "part": 4,
    "A1": 20, "A2": 20, "A3": 57, "A4": 39, "techdraw_pages": 10, "A5": 30, "draft": 18, "mesh_exchange": 16,
    "stage12b_sketcher": 97, "stage12b_partdesign_a": 395, "stage12b_partdesign_b": 90, "stage12b_partdesign_b_patterns": 105, "stage12b_partdesign_b_edits": 155, "stage12b_part": 435,
    "stage12b_assembly": 202, "stage12b_draft": 430, "stage12b_draft_arrays": 240, "stage12b_mesh": 126, "stage12b_legacy": 44, "stage12b_techdraw": 159,
    "stage12b_core": 49, "tool_additions": 25, "part_additions": 40, "sketch_profiles": 20, "batch_modeling": 20, "edge_filter": 10,
}


QUIET_USER_CFG = """<?xml version="1.0" encoding="utf-8"?>
<FCParameters>
  <FCParamGroup Name="Root">
    <FCParamGroup Name="BaseApp">
      <FCParamGroup Name="Preferences">
        <FCParamGroup Name="NotificationArea">
          <FCBool Name="NonIntrusiveNotificationsEnabled" Value="0"/>
          <FCBool Name="NotificationAreaEnabled" Value="0"/>
        </FCParamGroup>
        <FCParamGroup Name="OutputWindow">
          <FCBool Name="checkShowReportViewOnError" Value="0"/>
          <FCBool Name="checkShowReportViewOnWarning" Value="0"/>
          <FCBool Name="checkShowReportViewOnCritical" Value="0"/>
        </FCParamGroup>
      </FCParamGroup>
    </FCParamGroup>
  </FCParamGroup>
</FCParameters>
"""


def start_freecad(freecad, port, work):
    work.mkdir(parents=True, exist_ok=True)
    (work / "user.cfg").write_text(QUIET_USER_CFG, encoding="utf-8")  # no pop-up notifications for expected test errors
    ready = work / "ready.json"
    ready.unlink(missing_ok=True)
    env = {**os.environ, "FREECAD_TEST_PORT": str(port), "FREECAD_MCP_ALLOW_RAW_PYTHON": "0", "FREECAD_TEST_READY": str(ready),
           "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "600"}
    env.pop("FREECAD_MCP_LOCKS", None)
    (work / "home").mkdir(exist_ok=True)
    env["FREECAD_USER_HOME"] = str(work / "home")  # a shared profile makes further instances hand over and exit
    command = [str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"), str(ROOT / "tests" / "start_bridge.FCMacro")]
    process = freecad_process.start(command, env=env, cwd=str(work))
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline and not ready.exists():
        if process.poll() is not None:
            raise RuntimeError(f"FreeCAD on port {port} exited early with {process.returncode}")
        time.sleep(1)
    if not ready.exists():
        freecad_process.stop(process)
        raise RuntimeError(f"FreeCAD on port {port} did not become ready")
    time.sleep(0.5)
    return process, json.loads(ready.read_text(encoding="utf-8"))


def distribute(tasks, weights, workers):
    """Longest-processing-time-first: every task goes to the currently least loaded worker. tasks: [(pass, gate)]."""
    buckets = [{"load": 0.0, "tasks": []} for _ in range(workers)]
    for task in sorted(tasks, key=lambda item: (-weights[item[1]], item[0], item[1])):
        bucket = min(buckets, key=lambda item: item["load"])
        bucket["tasks"].append(task)
        bucket["load"] += weights[task[1]]
    return buckets


def load_weights(path):
    weights = dict(GATE_SECONDS)
    if path:
        for gate in json.loads(Path(path).read_text(encoding="utf-8"))["gates"]:
            if gate.get("success") and gate.get("seconds"):
                weights[gate["id"]] = gate["seconds"]
    return weights


def pump(prefix, process, log):
    for line in process.stdout:
        text = line.rstrip()
        log.write(text + "\n")
        log.flush()
        if " PASS " in text or " START " in text or "FAIL" in text or "Error" in text:
            print(f"[{prefix}] {text}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--freecad", required=True, help="path to the freecad (GUI) executable or AppRun")
    parser.add_argument("--workers", type=int, default=3, help="parallel FreeCAD instances (default 3; the reference laptop has 4 cores)")
    parser.add_argument("--passes", type=int, choices=(1, 2), default=2)
    parser.add_argument("--gates", default="", help="comma-separated subset of gate IDs (default: all)")
    parser.add_argument("--base-port", type=int, default=9960)
    parser.add_argument("--weights", default="", help="report.json of an earlier run to refine the distribution")
    args = parser.parse_args(argv)
    weights = load_weights(args.weights)
    gates = [item for item in args.gates.split(",") if item] or list(GATE_SECONDS)
    unknown = [gate for gate in gates if gate not in GATE_SECONDS]
    assert not unknown, f"unknown gates {unknown}"
    assert 1 <= args.workers <= 8
    tasks = [(number, gate) for number in range(1, args.passes + 1) for gate in gates]
    buckets = [bucket for bucket in distribute(tasks, weights, args.workers) if bucket["tasks"]]
    estimate = max(bucket["load"] for bucket in buckets)
    print(f"{len(tasks)} tasks on {len(buckets)} instances; estimated critical path {estimate:.0f}s "
          f"(serial estimate {sum(weights[g] for _, g in tasks):.0f}s)", flush=True)

    work = Path(tempfile.mkdtemp(prefix="freecad-s12par-"))
    started = time.monotonic()
    freecads, runners, threads, logs = [], [], [], []
    try:
        for index, bucket in enumerate(buckets):
            port = args.base_port + index
            process, _ = start_freecad(args.freecad, port, work / f"fc{index + 1}")
            freecads.append(process)
            bucket["port"] = port
        for index, bucket in enumerate(buckets):
            spec = ",".join(f"{number}:{gate}" for number, gate in bucket["tasks"])
            env = {**os.environ, "FREECAD_TEST_PORT": str(bucket["port"]), "FREECAD_MCP_TIMEOUT_SECONDS": "600",
                   "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "600", "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                   "FREECAD_MCP_ALLOW_RAW_PYTHON": "0"}
            env.pop("FREECAD_MCP_LOCKS", None)
            log = open(work / f"worker{index + 1}.log", "w", encoding="utf-8")
            logs.append(log)
            runner = subprocess.Popen([sys.executable, "-B", str(ROOT / "tests" / "mcp_smoke.py"), "--stage12-only",
                                       f"--stage12-tasks={spec}"], env=env, cwd=str(ROOT), stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            runners.append(runner)
            thread = threading.Thread(target=pump, args=(f"w{index + 1}", runner, log), daemon=True)
            thread.start()
            threads.append(thread)
        codes = [runner.wait() for runner in runners]
        for thread in threads:
            thread.join(10)
    finally:
        for log in logs:
            log.close()
        for runner in runners:
            if runner.poll() is None:
                runner.kill()
        for process in freecads:
            freecad_process.stop(process)

    merged = {"success": False, "workers": len(buckets), "passes": args.passes, "wall_seconds": round(time.monotonic() - started, 1),
              "worker_exit_codes": codes, "gates": [], "logs": str(work)}
    for index in range(len(buckets)):
        text = (work / f"worker{index + 1}.log").read_text(encoding="utf-8")
        match = re.search(r"Stage12 report: (.+report\.json)", text)
        if match and Path(match.group(1)).exists():
            report = json.loads(Path(match.group(1)).read_text(encoding="utf-8"))
            merged["gates"] += [{**gate, "worker": index + 1} for gate in report["gates"]]
            merged.setdefault("capabilities", report.get("capabilities"))
    passed = [gate for gate in merged["gates"] if gate.get("success")]
    merged["passed"], merged["expected"] = len(passed), len(tasks)
    merged["success"] = not any(codes) and len(passed) == len(tasks) and {(g["run"], g["id"]) for g in passed} == set(tasks)
    report_path = work / "merged-report.json"
    report_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    busiest = sorted(merged["gates"], key=lambda gate: -gate.get("seconds", 0))[:5]
    slowest = ", ".join("%s %ss" % (gate["id"], gate.get("seconds")) for gate in busiest)
    print(f"Stage12 parallel: {len(passed)}/{len(tasks)} passed in {merged['wall_seconds']}s on {len(buckets)} instances "
          f"(slowest: {slowest}); report {report_path}", flush=True)
    return 0 if merged["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
