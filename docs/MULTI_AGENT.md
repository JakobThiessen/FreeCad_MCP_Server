# Several agents

**English** | [Deutsch](MULTI_AGENT.de.md)


## Several agents at once (one FreeCAD instance per agent)

All agents share the state of the FreeCAD instance they talk to: active document, undo history, selection and jobs, and the
bridge runs requests one after another. Two agents on one instance can therefore switch documents or undo each other's work.
The safe setup is **one FreeCAD instance per agent, each on its own port**:

1. Start each FreeCAD instance with its own port: `FREECAD_MCP_PORT=9875` for the first, `FREECAD_MCP_PORT=9876` for the second
   (set the variable before starting FreeCAD; it overrides the stored Port preference; `FREECAD_MCP_HOST` likewise, loopback only).
   Give each instance a separate profile if the instances are started from the command line (`freecad -u user2.cfg -s system2.cfg`).
2. Start each agent's MCP server with the same variable, e.g. in the `env` block of that agent's MCP configuration
   (`"env": {"FREECAD_MCP_PORT": "9876"}`), then call `connect` without arguments; untouched defaults follow the variable.
3. Documents may even carry the same name in different instances; nothing is shared. An invalid `FREECAD_MCP_PORT` is an error
   rather than a silent fallback. If a port is taken, FreeCAD's console says so and names the variable.

Checked by `tests/live_agents_instances.py` (two instances, two MCP servers, concurrent edits, undo/delete in one instance
leaves the other untouched): FreeCAD 1.1.4 and 26.3.0 on Windows and Linux/WSL2. Sharing one instance between agents remains
possible but is not isolated unless the opt-in document locks below are used.

## Several agents on one FreeCAD instance (opt-in document locks)

If two agents must share one instance (for example one builds while another inspects), start FreeCAD with `FREECAD_MCP_LOCKS=1` and
the MCP servers with `FREECAD_MCP_TOOLSETS=all,coordination` (4 more tools: `claim_document`, `release_document`,
`get_document_locks`, `get_activity_log`; 237 in total). Each MCP server identifies itself with `FREECAD_MCP_AGENT_ID` (1..64 characters of letters, digits,
`.`, `_`, `-`; default: a random `agent-...` ID per server process).

- An agent **claims** a document (`claim_document`, default 15 minutes, at most 4 hours; repeating the call extends it). Everyone may
  still **read** it; every **change** by another agent (single tool, `execute_batch`, `start_batch_job`, undo/redo, save, close, delete)
  fails with `document_locked`. The error carries the owner, `since` and `expires_at` in `diagnostics`, and the model stays unchanged.
- Documents nobody claimed stay writable for everyone, so existing workflows do not start blocking. `create_document`, `open_document`,
  `activate_document` and view changes are always allowed; every modelling tool names its document with `doc_name`, so activating a
  document does not redirect another agent's writes.
- There is no heartbeat: an agent that disappears holds its claim until `expires_at`. Restarting FreeCAD clears all claims. Release
  early with `release_document`.
- Since 2.0.0 every write names its document, so it can always be checked against the claims; a call without one is refused with `document_required`.
- Granularity is the **document**, not objects or bodies (undo, recompute and transactions are per document in FreeCAD). To let two
  agents build one product at the same time, give each part its own document and join them in an Assembly.
- Locks are **advisory protection against accidents, not security**: the agent ID is a label, the bridge has no authentication
  (see Security), and the developer-only `execute` path is not covered. Without `FREECAD_MCP_LOCKS=1`, `claim_document` reports
  `locks_disabled` and nothing is blocked; `get_capabilities` shows `document_locks.enabled`.

**Who changed what (`get_activity_log`):** the bridge keeps the last 500 changing calls in memory (time, agent ID, operation such as `part_ops.make_box`, documents, status `ok`, an error code such as `document_locked`, or `queued` with `job_id` for batch jobs). Reads are not logged, arguments are not stored. Filter with `agent`. Job records (`get_job`) carry `submitted_by`. A refused write shows the requester in `diagnostics.requested_by`. The log is lost on restart; agent IDs are labels, not proof.

Checked by `tests/live_agents_locks.py` (one locked and one plain instance, two MCP servers with different agent IDs: claim, foreign
write/batch/job refused, owner and unclaimed documents writable, release, expiry, `locks_disabled`) and `tests/test_locks.py`
(host: rules, expiry, classification of every bridge operation as read, session or write with `doc_name`).
