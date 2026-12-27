#!/bin/bash
# Run scripts/release_check.py under WSL on a copy of this checkout in the WSL home (the Windows drives are slow or read-only).
# Usage, from the repository root in Windows:  wsl -- bash scripts/release_check_wsl.sh <options of release_check.py>
# Example:  wsl -- bash scripts/release_check_wsl.sh --freecad /home/me/fc/squashfs-root/AppRun --old-python /home/me/venv-old/bin/python
# Needs: git, a venv with the package dependencies (RELEASE_CHECK_PYTHON, default ~/venv/bin/python) and a display (WSLg).
# The copy is a new directory every time; nothing is deleted.
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"
PY="${RELEASE_CHECK_PYTHON:-$HOME/venv/bin/python}"
[ -x "$PY" ] || { echo "python not found: $PY (set RELEASE_CHECK_PYTHON)" >&2; exit 9; }
COPY="$(mktemp -d "$HOME/release-check-XXXXXX")"
# clone for the git history (stage12c exports an older version), then lay the working tree over it
git -c safe.directory='*' clone -q --no-hardlinks "$SRC" "$COPY/repo"
tar -C "$SRC" --exclude=./.git --exclude=./.venv --exclude=./.claude --exclude=__pycache__ -cf - . | tar -C "$COPY/repo" -xf -
export DISPLAY="${DISPLAY:-:0}"
echo "copy: $COPY/repo"
exec "$PY" -B "$COPY/repo/scripts/release_check.py" --out "$COPY/logs" "$@"
