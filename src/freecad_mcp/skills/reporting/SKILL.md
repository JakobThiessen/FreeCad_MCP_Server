---
name: freecad-reporting
description: Turn a problem with this FreeCAD MCP server into a minimal reproduction and a bug report draft. Use when a tool fails or gives a wrong result and the user wants it reported or analysed.
---

# Reporting a problem

Privacy rule: the report never contains the user's files, models, object or document names, paths, user name, company, tokens or
drawing texts. File nothing and send nothing without the user's explicit approval of the final text.

## Steps

1. Save the facts right away: tool name, arguments, `error.code`, `error` message, state (`unchanged`, `rolled_back`, `unknown`),
   warnings. `get_console_log(level="error")` for tracebacks. The log covers the whole session: take only entries that belong to
   the failure (`since_cursor` = the `next_cursor` of a call made just before reproducing).
2. Rule out the usual causes first: stale selection (`stale_selection`), missing recompute (`geometry_not_ready`), toolset not
   loaded, missing workbench or solver (`unsupported_feature`), timeout (the call may still finish), wrong plane or direction.
3. `get_capabilities`: FreeCAD version and build (`freecad_version`), `bridge_api_version`, `mcp_server_version`,
   `host_toolsets.enabled`. Add the operating system.
4. Reproduce in a new document (`create_document` with a neutral name such as `Repro`) using invented simple geometry
   (boxes, round numbers). Do not copy the user's model.
5. Shrink it: remove one step or argument at a time and keep only what is needed for the failure. Run it twice from a new
   document; say if it happens only sometimes.
6. Close only your own repro document (`close_document_safe`, `discard_changes=true`).
7. Redact the log: remove paths, names and anything not needed for the fault.
8. Draft the report in English, show it to the user, and ask whether and how to file it
   (issues: https://github.com/JakobThiessen/FreeCad_MCP_Server/issues). Search for an existing issue first. If it looks like
   a security problem (code execution, token, file access), do not draft a public issue; tell the user to contact the maintainer
   privately.

## Template

```text
Title: <tool>: <what goes wrong in one line>
Environment: FreeCAD <version/build>, server <host/bridge version>, <OS>, toolsets <list>
Steps:
  1. create_document {"name": "Repro"}
  2. <tool> <arguments>
Expected: <result with numbers>
Actual: <result, error.code, message, state>
Log (redacted): <few lines>
Frequency: always / sometimes (n of m)
Workaround: <if one was verified>
```

## Known traps

- A wrong result without an error is worth reporting: give expected and measured numbers (`get_mass_properties`,
  `measure_distance`).
- If the fault needs the user's geometry and cannot be reproduced with invented shapes, say that; do not attach their file.
- State guesses about the cause as guesses.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| A path, name or title-block text in the draft | Private data leaks | Remove it |
| Reproduction not run again | Unproven report | Run it |
| About to post without a clear yes | Not authorised | Ask first |
| Workaround via `execute_python` | Outside the normal mode | Do not suggest it |
