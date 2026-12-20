"""A4: bounded in-memory log of who changed what through the bridge (agent ID from the transport header).

No FreeCAD import (host-testable). Only changing calls are logged, reads are not. The log lives in the memory of the FreeCAD
process (lost on restart) and holds at most MAX_ENTRIES entries. The agent ID is a label sent by the MCP server, not proof of
identity (see docs/CONTRACTS.md, "Aktivitaetsprotokoll").
"""

import threading
import time
from collections import deque
from datetime import datetime, timezone

from freecad_ai_bridge import locks

MAX_ENTRIES = 500
DEFAULT_LIMIT = 50
_lock = threading.Lock()
_entries = deque(maxlen=MAX_ENTRIES)
_counter = 0


def record(agent, module, function, args_json, status, job_id=None, now=None):
    """Log one structured call if it can change a document; status is "ok", "queued" or the error code."""
    global _counter
    if not locks.is_write(module, function):
        return None
    import json
    try:
        documents = locks.write_targets(module, function, json.loads(args_json))
    except (TypeError, ValueError):
        documents = []
    now = time.time() if now is None else now
    with _lock:
        _counter += 1
        entry = {"seq": _counter, "time": datetime.fromtimestamp(now, timezone.utc).isoformat(), "agent": agent,
                 "operation": f"{module.rsplit('.', 1)[-1]}.{function}", "documents": documents, "status": status}
        if job_id is not None:
            entry["job_id"] = job_id
        _entries.append(entry)
        return entry


def get(limit=DEFAULT_LIMIT, agent=None):
    """Newest entries last; filter by agent ID; total counts everything still held, dropped what the ring discarded."""
    if type(limit) is not int or not 1 <= limit <= MAX_ENTRIES:
        raise ValueError(f"limit must be an integer between 1 and {MAX_ENTRIES}")
    with _lock:
        held = [entry for entry in _entries if agent is None or entry["agent"] == agent]
        return {"entries": held[-limit:], "held": len(_entries), "matching": len(held), "max_entries": MAX_ENTRIES,
                "dropped": _counter - len(_entries)}


def _reset_for_tests():
    global _counter
    with _lock:
        _entries.clear()
        _counter = 0
