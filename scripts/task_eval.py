"""Let an AI do typical user jobs with the MCP tools and check the resulting models.

Each task gets its own FreeCAD instance (workspace addon, hidden) and its own ``claude -p`` session that has
no other tools than this server's. **Every task costs model usage.**

    python scripts/task_eval.py --freecad <freecad.exe> [--tasks plate,flange] [--model sonnet] [--out <folder>]

Results: ``report.json`` and ``report.md`` in the output folder (default: a new temp folder), one folder per task with
the saved model, the transcript (``stream.jsonl``) and the checks.
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import freecad_process  # noqa: E402
from run_stage12_parallel import QUIET_USER_CFG  # noqa: E402
from task_defs import TASKS  # noqa: E402

SYSTEM_PROMPT = ("You are a CAD assistant working in the user's FreeCAD through the freecad MCP tools. Complete the job "
                 "yourself without asking questions, check your result, and finish with a short answer in German.")


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def freecad_script(freecadcmd, mode, task, folder, answer_file=None):
    out = folder / f"{mode}.json"
    env = dict(os.environ, TASK_SCRIPTS=str(ROOT / "scripts"), TASK_MODE=mode, TASK_ID=task["id"], TASK_DIR=str(folder),
               TASK_OUT=str(out), TASK_ANSWER_FILE=str(answer_file or ""))
    done = subprocess.run([str(freecadcmd), str(ROOT / "scripts" / "task_check.py")], env=env, capture_output=True,
                          text=True, errors="replace", timeout=300, stdin=subprocess.DEVNULL)
    if not out.is_file():
        raise RuntimeError(f"{mode} failed: {(done.stdout + done.stderr)[-800:]}")
    return json.loads(out.read_text(encoding="utf-8"))


def start_freecad(freecad, folder, port):
    work = folder / "freecad"
    work.mkdir()
    (work / "user.cfg").write_text(QUIET_USER_CFG, encoding="utf-8")
    ready = Path(tempfile.mkdtemp(prefix="task-ready-")) / "ready.json"
    env = dict(os.environ, FREECAD_TEST_PORT=str(port), FREECAD_TEST_READY=str(ready), FREECAD_MCP_ALLOW_RAW_PYTHON="0")
    process = freecad_process.start([str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"),
                                     str(ROOT / "tests" / "start_bridge.FCMacro")], env=env, cwd=str(work))
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline and not ready.exists() and process.poll() is None:
        time.sleep(0.5)
    if not ready.exists():
        freecad_process.stop(process)
        raise RuntimeError("FreeCAD did not become ready")
    shutil.rmtree(ready.parent, ignore_errors=True)
    return process


def read_stream(path):
    """Tool calls, tool errors and the final result of a stream-json transcript."""
    calls, errors, names, result = [], [], {}, {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            result = event
        content = event.get("message", {}).get("content") if isinstance(event.get("message"), dict) else None
        for part in content if isinstance(content, list) else []:
            if part.get("type") == "tool_use":
                names[part["id"]] = part["name"].removeprefix("mcp__freecad__")
                calls.append(names[part["id"]])
            elif part.get("type") == "tool_result":
                body = part.get("content")
                text = " ".join(c.get("text", "") for c in body if isinstance(c, dict)) if isinstance(body, list) else str(body)
                if part.get("is_error") or '"status":"error"' in text.replace(" ", ""):
                    errors.append({"tool": names.get(part.get("tool_use_id"), "?"), "message": text[:400]})
    return calls, errors, result


def run_task(task, args, out):
    folder = out / task["id"]
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    freecad = Path(args.freecad)
    freecadcmd = freecad.with_name("freecadcmd" + freecad.suffix)
    freecad_script(freecadcmd, "setup", task, folder)
    port = free_port()
    config = folder / "mcp.json"
    config.write_text(json.dumps({"mcpServers": {"freecad": {
        "command": sys.executable, "args": ["-B", "-m", "freecad_mcp.server"],
        "env": {"PYTHONPATH": str(ROOT / "src"), "FREECAD_MCP_HOST": "127.0.0.1", "FREECAD_MCP_PORT": str(port),
                "FREECAD_MCP_TOOLSETS": args.toolsets}}}}), encoding="utf-8")
    command = [args.claude, "-p", task["prompt"].format(out=folder.as_posix()), "--model", args.model,
               "--system-prompt", SYSTEM_PROMPT, "--mcp-config", str(config), "--strict-mcp-config",
               "--tools", "ToolSearch", "--allowedTools", "mcp__freecad,ToolSearch", "--setting-sources", "", "--disable-slash-commands",
               "--no-session-persistence", "--max-budget-usd", str(args.budget), "--output-format", "stream-json", "--verbose"]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    process = start_freecad(freecad, folder, port)
    started, note = time.monotonic(), ""
    try:
        with open(folder / "stream.jsonl", "wb") as stream, open(folder / "claude.err", "wb") as errors_file:
            try:
                subprocess.run(command, cwd=str(folder), env=env, stdin=subprocess.DEVNULL, stdout=stream,
                               stderr=errors_file, timeout=args.timeout)
            except subprocess.TimeoutExpired:
                note = f"timeout after {args.timeout} s"
    finally:
        freecad_process.stop(process)
    seconds = round(time.monotonic() - started)
    calls, errors, result = read_stream(folder / "stream.jsonl")
    if not result:
        note = note or "no result: " + (folder / "claude.err").read_text(errors="replace")[-300:]
    elif result.get("is_error"):
        note = str(result.get("subtype"))
    answer_file = folder / "answer.txt"
    answer_file.write_text(str(result.get("result", "")), encoding="utf-8")
    checks = freecad_script(freecadcmd, "check", task, folder, answer_file)
    return {"id": task["id"], "title": task["title"], "passed": all(c["ok"] for c in checks), "checks": checks,
            "seconds": seconds, "turns": result.get("num_turns"), "cost_usd": result.get("total_cost_usd"),
            "tool_calls": len(calls), "tools": calls, "tool_errors": errors, "note": note}


def write_report(out, args, rows):
    (out / "report.json").write_text(json.dumps({"model": args.model, "toolsets": args.toolsets, "tasks": rows}, indent=1),
                                     encoding="utf-8")
    cost = sum(row["cost_usd"] or 0 for row in rows)
    lines = [f"# Task evaluation: {sum(r['passed'] for r in rows)}/{len(rows)} passed (model {args.model}, {cost:.2f} USD)", "",
             "| Task | Result | Tool calls | Tool errors | Seconds | USD |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {'PASS' if r['passed'] else 'FAIL'} | {r['tool_calls']} | {len(r['tool_errors'])} | "
                     f"{r['seconds']} | {r['cost_usd'] or 0:.2f} |")
    for r in rows:
        failed = [c["detail"] for c in r["checks"] if not c["ok"]]
        if failed or r["note"] or r["tool_errors"]:
            lines += ["", f"## {r['id']}"] + [f"- check: {d}" for d in failed] + ([f"- {r['note']}"] if r["note"] else [])
            lines += [f"- {e['tool']}: {e['message'][:200]}" for e in r["tool_errors"][:8]]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--freecad", required=True, help="FreeCAD GUI executable; freecadcmd is expected next to it")
    parser.add_argument("--claude", default=os.environ.get("CLAUDE_CODE_EXECPATH") or shutil.which("claude"))
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--toolsets", default="all")
    parser.add_argument("--tasks", default="", help="comma separated ids; default all")
    parser.add_argument("--budget", type=float, default=2.0, help="USD limit per task")
    parser.add_argument("--timeout", type=int, default=900, help="seconds per task")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    if not args.claude:
        parser.error("claude CLI not found; use --claude")
    wanted = [name for name in args.tasks.split(",") if name]
    unknown = set(wanted) - {task["id"] for task in TASKS}
    if unknown:
        parser.error(f"unknown tasks: {', '.join(sorted(unknown))}")
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="freecad-tasks-"))
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for task in TASKS:
        if wanted and task["id"] not in wanted:
            continue
        print(f"{task['id']} ...", flush=True)
        try:
            row = run_task(task, args, out)
        except Exception as error:
            row = {"id": task["id"], "title": task["title"], "passed": False, "checks": [], "seconds": 0, "turns": None,
                   "cost_usd": None, "tool_calls": 0, "tools": [], "tool_errors": [], "note": f"runner: {error}"}
        rows.append(row)
        write_report(out, args, rows)
        print(f"{task['id']}: {'PASS' if row['passed'] else 'FAIL'} ({row['tool_calls']} calls, "
              f"{row['seconds']} s, {row['cost_usd'] or 0:.2f} USD) {row['note']}", flush=True)
    print(f"{sum(r['passed'] for r in rows)}/{len(rows)} passed; report: {out / 'report.md'}")
    return 0 if all(row["passed"] for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
