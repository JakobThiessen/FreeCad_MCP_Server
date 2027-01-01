#!/bin/bash
# Start FreeCAD with the AI Bridge on a virtual display (Xvfb) so the MCP server can be used without a desktop.
# FreeCAD stays a GUI process (the bridge needs its event loop); only the display is virtual. See docs/archive/CI_PLAN.md (C7c).
#
# usage: scripts/run_headless_linux.sh <path to FreeCAD AppRun or freecad binary> [port] [--smoke]
#   port     bridge port (default 9875, the port the MCP server connects to by default)
#   --smoke  after the bridge is up, run `mcp_smoke.py --contracts-only` against it and stop FreeCAD
# environment: PYTHON (interpreter with the freecad-mcp-server dependencies, default python3),
#              HEADLESS_DISPLAY (default :99), FREECAD_MCP_TIMEOUT_SECONDS / FREECAD_MCP_GUI_TIMEOUT_SECONDS
set -u
FREECAD="${1:?usage: $0 <FreeCAD AppRun|freecad> [port] [--smoke]}"
PORT="${2:-9875}"
SMOKE="${3:-}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DISPLAY_NUM="${HEADLESS_DISPLAY:-:99}"
RUN="$(mktemp -d /tmp/freecad-headless-XXXXXX)"
PIDS=()
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null; done; sleep 1; for p in "${PIDS[@]}"; do pkill -P "$p" 2>/dev/null; done; }
trap cleanup EXIT

command -v Xvfb >/dev/null || { echo "Xvfb not found (apt install xvfb)"; exit 2; }
Xvfb "$DISPLAY_NUM" -screen 0 1280x1024x24 >"$RUN/xvfb.log" 2>&1 &
PIDS+=($!)
sleep 1
export DISPLAY="$DISPLAY_NUM"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
# the bridge reads these inside the FreeCAD process
export FREECAD_TEST_PORT="$PORT" FREECAD_MCP_ALLOW_RAW_PYTHON="${FREECAD_MCP_ALLOW_RAW_PYTHON:-0}"
export FREECAD_MCP_GUI_TIMEOUT_SECONDS="${FREECAD_MCP_GUI_TIMEOUT_SECONDS:-180}"
"$FREECAD" --user-cfg "$RUN/user.cfg" --system-cfg "$RUN/system.cfg" "$REPO/tests/start_bridge.FCMacro" >"$RUN/freecad.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 120); do
  (echo > "/dev/tcp/127.0.0.1/$PORT") 2>/dev/null && READY=1 && break
  sleep 2
done
if [ -z "${READY:-}" ]; then echo "FreeCAD bridge did not come up on port $PORT"; tail -20 "$RUN/freecad.log"; exit 3; fi
echo "Bridge ready on 127.0.0.1:$PORT (display $DISPLAY_NUM, logs in $RUN)"

if [ "$SMOKE" = "--smoke" ]; then
  export FREECAD_MCP_TIMEOUT_SECONDS="${FREECAD_MCP_TIMEOUT_SECONDS:-180}" PYTHONPATH="$REPO/src"
  "${PYTHON:-python3}" -B "$REPO/tests/mcp_smoke.py" --contracts-only
  exit $?
fi
echo "Connect the MCP server with the connect tool (port $PORT). Press Ctrl+C to stop FreeCAD and Xvfb."
wait "${PIDS[1]}"
