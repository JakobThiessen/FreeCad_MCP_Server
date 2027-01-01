# MCP server: stage 12a checked, overall acceptance open

**English** | [Deutsch](Notice.de.md)

## Stage 12a (as of 2026-10-10)

**194 tools**, bridge 0.11.0/package 0.1.0 unchanged. Checked on FreeCAD **1.1.1**
build 20260414 (native Python 3.11.14), host Python 3.10.11/MCP 1.27.1:
55 host tests, 59 native regressions and 30 MCP gates (15 per pass, A1-A5,
normal mode with 113 negative checks per run). Raw Python disabled.

Production fixes: `capture_view` saves and restores camera/activation of other
documents; `assembly_create_joint` creates the native ViewProvider (otherwise error
`redrawJointPlacements` after reopen). Joints already saved wrongly
are not migrated yet. The wheel contains only the host package, not the addon.

**Open:** 12b single-variant audit, 12c addon install/update/restart and
process loss, 12d overall approval. List: [README](README.md),
details and evidence: [memory.md](memory.md). No default installation changed;
FEM excluded, CAM/BIM not activated.

## Partial stages 11b/11c

As of 2026-10-09: **194 tools**, bridge 0.11.0/package 0.1.0 unchanged.
Five mesh tools for diagnosis, limited repair and static
shape/mesh/solid conversion; two structured exchange tools for
STEP AP214/AP242, ASCII/binary STL, OBJ and planar DXF/SVG.
54 host tests (3.051 s), 59 native regressions (27.033 s), a fresh clean
GUI 1.1.1 build 20260414 and twice 142 real MCP calls plus eleven
cleanup calls each passed, exit code 0 and raw Python off. Repair/normals,
a whole missing wall, limits/rollback, absolute triangulation, STEP colours/
labels/link structure, global position and FCStd reopen/second edit/re-export checked.
No schema downgrade. Static results and explicit loss warnings;
uniform inherited RGB/simple hierarchy proven, no general
healing, per-face/link colour palettes or other patch versions promised.
Own last native PID 16980 ended only after an empty inventory; afterwards no
FreeCAD processes and no listener 9945. Default installation/user files
unchanged, no commit/push/tag, no start of 12/CAM/BIM/FEM.
Evidence `%TEMP%/freecad-stage11bc-mcp-iyc0kc7w/report.json` and exact
handover in [memory.md](memory.md).

## Historical: partial stage 11a

As of 2026-10-09: **187 tools**, bridge 0.11.0/package 0.1.0 unchanged.
Five structured native Draft tools for eight element variants and
parametric XYZ/polar arrays with editing/inspection. Checked on an own
FreeCAD **1.1.1 build 20260414**: 52 host tests (2.977 s), 55 native tests
(22.974 s), a fresh clean GUI and twice 182 real MCP workflow calls.
Raw Python disabled; analytic measures/placement, undo/redo, error rollback,
source propagation/loss, isolation and FCStd reopen/second change passed.
Source visibility kept, native optimal bounding box for rotated circles.

**No full acceptance of stage 11:** 11b mesh and 11c extended exchange remain
open, including all agreed repairs, AP214/AP242, colours/
structure, ASCII/binary STL, OBJ import and planar DXF/SVG. Draft capability
only on GUI 1.1.1; 1.1.4 unchecked for 11a. Names instead of UUIDs, no free
code/command substitute. No installation, commit/push/tag or stage 12/CAM/BIM/FEM.
Own last GUI PID 30616 ended only after a confirmed empty document inventory;
afterwards no FreeCAD processes and no listener 9944. TEMP artefacts kept:
`%TEMP%/freecad-stage11a-mcp-qwdw1ihe/report.json`.
Contracts, exact tests and next entry point: [memory.md](memory.md).

## Historical: stage 10b accepted on 1.1.1

As of 2026-10-09: **182 tools**, bridge 0.11.0/package 0.1.0 unchanged.
Fresh acceptance on the installed FreeCAD **1.1.1 build 20260414** with an own
TEMP configuration: 51 host tests (3.255 s), 52 native tests (23.476 s), then a
new GUI without a test run before and twice 125 A5 MCP calls with raw Python false.
Full A2/A5 workflow with native dimensions, section/detail, editing, undo/redo,
FCStd reopen, reference/rollback/foreign-ownership/overwrite protection passed.
PDF/SVG checked numerically and all four final PNGs inspected visually.
10a MCP export regression twice 46 calls with renderers passed.
`techdraw_drawings=true` now exactly for 1.1.1 and 1.1.4 with GUI; no promise
for other patch versions. No geometry change needed for 1.1.1.
New evidence: `%TEMP%/freecad-stage10b-mcp-ymvmje2o/`,
`%TEMP%/freecad-stage10a-mcp-saoppng1/` and
`%TEMP%/freecad-stage10b-111-native-937416af052f44ea848312f8307d92ad/full.json`.
Own documents closed, own processes ended; 0 listeners on 9943.
No default installation, user files or existing changes
overwritten; no commit/push/tag. Stages 11/12 still open.
Limits/contracts and exact runtime data: [handover](memory.md).

## Historical: stage 10 accepted on 1.1.4

As of 2026-10-09: **182 tools**, bridge 0.11.0/package 0.1.0 unchanged,
unreleased working tree. N19/10b and the full A5 drawing on A2 are accepted on
FreeCAD **1.1.4 build 20260928**: 51 host tests, 52 native tests
(66.479 s), a fresh normal-mode GUI with twice 125 MCP calls incl. fixed
PDF/SVG render gates; 10a regression double run 46 calls each. Projection group,
axial section, detail, six native dimensions, radius/angle, annotation/leader,
48->58 with undo/redo, FCStd reopen and then 9/59 passed. Reference loss/
reordering, negative rollback, foreign ownership and file overwrite protection checked.
Both exports: one A4 page, correct contour sizes, visually readable required
information with no clipping/text overlap found on the acceptance sheet.
`techdraw_drawings=true` only on the checked GUI patch version 1.1.4, raw Python
false. No new 1.1.1 10b acceptance, no universal topology/sheet quality or
manufacturing promise. Artefacts `%TEMP%/freecad-stage10b-native-full.json`,
`%TEMP%/freecad-stage10b-mcp-27zfa7ex/{report.json,1/,2/}` and
`%TEMP%/freecad-stage10a-mcp-mz6fqlyb/`; TEMP is no permanent release archive.
No commit/push/tag, installation update or intervention in user files.
Stages 11/12 **not started**. [Contract](docs/CONTRACTS.md),
[matrix](docs/archive/COVERAGE.md), [acceptance](docs/archive/ACCEPTANCE.md), [handover](memory.md).

## Historical partial state of stage 10a

As of 2026-10-09: **175 tools**, bridge API still **0.11.0**, unreleased
working tree. Seven structured tools for native TechDraw pages/templates,
single views, inspection, update, layout/title block and PDF/SVG output.
`techdraw_pages` reports the checked partial scope 10a on 1.1.4, `techdraw_drawings=false`.
No stage 10/A5 acceptance, no start of stage 11/12.

Fresh evidence: 50 local tests passed (2.657 s); all 48 native
regressions passed (19.651 s) on an own FreeCAD 1.1.4 build 20260928,
Python 3.11.14. Host .venv: Python 3.10.11/MCP 1.27.1. The native report
records the loaded workspace module paths/SHA256 before the final pure
capability/warning text correction. The final MCP run starts fresh afterwards.
No `execute_python` as CAD fallback; normal mode reports raw Python disabled.

**10a gates passed:** two complete independent MCP runs with 46 calls each,
including source/layout undo/redo, FCStd save/reopen,
a second source edit, reference loss/undo, negative rollback and overwrite protection.
Both PDF/SVG outputs rendered and inspected visually: one A4 landscape
PDF page, title block and three separate views; paper, contour scale and
position checked numerically with raster/rounding tolerance. PyMuPDF 1.28.2 is only a
local optional test prerequisite for `--stage10a-render`, not a server dependency.
The fix closes exactly the own global ID after empty updates; foreign
transactions stay untouched. Positions are set after `addView`.

Artefacts: `%TEMP%/freecad-stage10a-native-bf2a55bbe7fd49efa1652bf2cbb52227.json`
and `%TEMP%/freecad-stage10a-mcp-eqzyan01/{report.json,1/,2/}` with FCStd,
PDF/SVG, PNG renderings, numeric export checks and MCP transcripts.
The default installation stayed untouched; no user FreeCAD session
restarted and no user files changed. No commit, push or tag.

Next entry point: 10b section/detail/projection groups/model-bound
dimensions/annotations and the complete A5. Contracts and matrix:
[docs/CONTRACTS.md](docs/CONTRACTS.md), [docs/archive/COVERAGE.md](docs/archive/COVERAGE.md),
[docs/archive/ACCEPTANCE.md](docs/archive/ACCEPTANCE.md), exact handover [memory.md](memory.md).

## Historical version audit

Audit state before stage 10a: 2026-10-09. Workspace bridge **0.11.0**, MCP contract **1.0**,
**168 registered tools**. Task: check the server inventory, implement limited
improvements, document version compatibility and open work.

## Result and limits

The existing structured operations have MCP wrappers; AST, schema,
argument forwarding and registration tests pass. Native regressions
and real MCP workflows pass on FreeCAD 1.1.4. The final native tests
and the normal-mode audit also pass on 1.1.1.

**Not all FreeCAD functions are implemented.** Complete TechDraw
drawings, Draft modelling and extended mesh editing are still missing.
This audit is no overall acceptance of the roadmap and no proof of every possible
geometry/parameter combination of all 168 tools. The previous stage acceptances
and their limits remain, see [docs/archive/COVERAGE.md](docs/archive/COVERAGE.md).
FEM stays excluded; CAM and BIM are not activated.

## Implemented improvements

### Complete patch version

[rpc_server.py](freecad_addon/freecad_ai_bridge/rpc_server.py) now reports
`major.minor.patch` through `get_version`, for example `1.1.4`, instead of only `1.1`.
`get_capabilities` keeps all existing build fields. Regression test for
1.1.1 and 1.1.4 and real RPC comparisons with the capabilities pass.

### Normal mode instead of free code execution

- XML-RPC `execute` and MCP `execute_python` are blocked by default.
  Rejection: `raw_python_disabled`, before submission to the GUI queue.
- Only `FREECAD_MCP_ALLOW_RAW_PYTHON=1` in the FreeCAD process environment
  activates the developer mode. A missing variable, `0`, `true` and `yes`
  do not activate it. The MCP tool stays registered for API compatibility.
- Capabilities report the actual state; normal mode and developer
  opt-in are described explicitly. The developer mode is **not a sandbox**.
- Indirect RPC calls stay restricted to public, locally defined operations
  of allowed modules. Private, imported and foreign targets are blocked.
  `resolve_function` now returns a stable `rpc_not_allowed` for imported targets too
  instead of the unspecific `invalid_arguments`.
- Loopback without authentication stays the trust boundary. Local clients,
  file paths, FCStd files and explicitly activated developer code must
  be trustworthy; no promise of a secure multi-user service.

Implementation in [security.py](freecad_addon/freecad_ai_bridge/security.py)
and [rpc_server.py](freecad_addon/freecad_ai_bridge/rpc_server.py).
Unit tests also check the developer opt-in and the preserved text filter.
Live audits check direct RPC code execution, private/imported RPC targets
and MCP code execution in normal mode on both runtimes.

### Job capacity before execution

`start_job` now checks free registry capacity under the job lock before
a future is submitted. Before, an already started job could be rejected on
full capacity without its ID remaining in the registry.
Rejected jobs with `job_capacity` are now not queued. The targeted
test checks that `submit_function` is not called and the queue length is unchanged.
The limit of 256, idempotency and queued-only cancellation are unchanged.
The registry is still process-local; running CAD computations cannot be
cancelled reliably. No new crash/load test with 256 native jobs was run.

### Native TechDraw face outline cleanup

The new structured tool `techdraw_scrub_edges` uses the Python API
`TechDraw.scrubEdges` exposed in 1.1.4 directly, without substitute geometry or
`execute_python` fallback. Implementation in
[part_ops.py](freecad_addon/freecad_ai_bridge/part_ops.py) and
[server.py](src/freecad_mcp/server.py).

- Explicit document, 1..256 revision-checked edges from the same document;
  stale or foreign selections are rejected.
- Document-global transformation through the existing selection path.
- Every edge is copied before the native call: FreeCAD's implementation
  may change internal shapes/tolerances. Sources stay unchanged.
- Result: an independent static Part compound with reference, input/output
  edge count and SourceNames. No parametric dependency and no
  automatic hiding of the sources. Undo/redo and own rollback apply.
- Without the native API: `unsupported_feature`, without an empty result object.
  A native empty result gives `operation_failed`.
- **Important native limit:** the function prepares face outlines and
  removes open/loose ends. It is not a geometric union.
  The MCP schema and successful answers with `warnings` say so explicitly.

Proven live: a closed rectangle outline with one duplicated edge gives
four edges; two open lines 0..10 and 5..15 mm give only the common
5 mm segment. A duplicated closed circle line stays once.
The initially assumed output of three segments/15 mm was wrong. This
assumption was disproved by native tests and not documented as success.
The official Python docstring alone does not describe the end-piece pruning limit;
the C++ implementation `pruneUnconnected` and the runtime do.

This was **no TechDraw drawing workflow**. At the end of the audit, pages,
templates, views, sections, details, dimensions and PDF/SVG were TODO; the current
experimental 10a partial state above does not replace the still open A5 acceptance.

### Truthful capabilities and test harness

- `techdraw_scrub_edges` is detected from the existing native API.
  `techdraw_drawings`, `draft_modeling`, `mesh_editing` are explicitly `false`.
- [tests/start_bridge.FCMacro](tests/start_bridge.FCMacro) stops the bridge
  inside the own test instance and removes its loaded Python modules
  before it imports the workspace package again. So an installed
  old `contracts.py` can no longer report bridge version 0.10.0.
  No change of the installed addon files or foreign processes.
- [tests/mcp_smoke.py](tests/mcp_smoke.py) adds `--audit-only` and checks
  in the existing smoke test the rejection in normal mode instead of free code execution.
  The internal native harness needs no public Python opt-in.
- README, contract document and coverage matrix are updated to this migration and
  the limits. Bridge version 0.11.0 is not the package version 0.1.0.

## FreeCAD 1.1.4

Official release of **2026-09-28**, the last planned 1.1.x maintenance release.
According to the release blog no new product features, but more than 30 fixes.
The additional Python API `scrubEdges` is still a usable API gain;
existing MCP functions are not presented as new FreeCAD features.

The release notes name two file processing security fixes
(FEM ZipSlip and VRML textures) that affect earlier versions. So
an upgrade from 1.1.1 to 1.1.4 is recommended, even though FEM is excluded here.
The MCP normal mode does not make untrusted FCStd files safe.

Sources:

- [Official release 1.1.4](https://github.com/FreeCAD/FreeCAD/releases/tag/1.1.4)
- [Release blog](https://blog.freecad.org/2026/09/28/freecad-1-1-4-released/)
- [API change PR 32013](https://github.com/FreeCAD/FreeCAD/pull/32013)
- [Native Python API](https://github.com/FreeCAD/FreeCAD/blob/1.1.4/src/Mod/TechDraw/App/AppTechDrawPy.cpp)
- [Native face outline cleanup](https://github.com/FreeCAD/FreeCAD/blob/1.1.4/src/Mod/TechDraw/App/DrawProjectSplit.cpp)

The official Windows x86_64 py311 portable archive was used, separate
from the installed version. SHA256 checked successfully before unpacking:

```text
4828741fc91ee37fafcdb97a1abacb18b04ba451ac4372d9ff7a7349b36f4d6d
```

A first incomplete download had another checksum and was
not executed. A new download with curl gave the official value.
Tested runtime: **1.1.4, build 20260928**, commit
`4fd3bf320d9566a27e60069fc8387448aaa3a094`. Comparison: **1.1.1, build 20260414**.
Host: Python 3.10.11, MCP SDK 1.27.1. Checked is the Windows GUI, not Linux,
macOS, headless, older versions or a future FreeCAD 2.x runtime.

## Verified results

| Check | Result |
| --- | --- |
| Final local suite `python -m unittest discover -s tests -p 'test_*.py' -v` | 44/44, 2.897 s |
| Final native suite 1.1.4, own test macro, port 9936 | 47/47, 47.484 s |
| Final native suite 1.1.1, own test macro, port 9937 | 47/47, 17.747 s |
| MCP `--audit-only`, 1.1.4 | passed, 168 tools, normal mode, native API contract, undo/redo, FCStd reopen |
| MCP `--audit-only`, 1.1.1 | passed, 168 tools, normal mode, `unsupported_feature` |
| MCP `--contracts-only`, 1.1.4 | passed |
| MCP existing smoke test, 1.1.4 | passed, including STEP/STL/OBJ, image and Python rejection |
| MCP `--stage8-only`, 1.1.4 | A1/A2/A3 passed twice each: 64/65/104 structured calls per run |
| MCP `--stage9-only`, 1.1.4 | passed twice: 97 structured assembly calls each |
| Editor diagnostics of changed Python files | no reported errors |

Existing README markdownlint notes remain; no new Python error is
hidden by them. Local tests use mocks, native tests an internal harness,
MCP runs the real stdio/XML-RPC transport without free modelling code execution.
The process loss check and every single earlier stage 3 to 7 MCP run
were not repeated separately in this audit; the native full suite and
A1-A4 cover essential paths of them, not every variant.

Final reports in the temporary user directory:

```text
%TEMP%/freecad-audit114-final-9936.json
%TEMP%/freecad-audit111-final-9937.json
%TEMP%/freecad-audit-mcp-v4iawbt_/report.json                 (final 1.1.4 audit)
%TEMP%/freecad-audit-mcp-io51wr_9/report.json                 (1.1.1 audit)
%TEMP%/freecad-stage8-mcp-f5k2_1c0/                          (A1/A2/A3)
%TEMP%/freecad-stage9-mcp-qpmda9ei/                         (A4 assembly)
```

The earlier 1.1.4 report `freecad-audit-mcp-lnhih2zp` has an outdated
label for 15 mm/3 edges and is **not** the final evidence.
Failed intermediate runs were fixed and checked again.
TEMP reports are not permanently archived release artefacts.

## TODO and larger restructurings

| Priority | Open item | Entry and acceptance |
| --- | --- | --- |
| High | N19/stage 10: real TechDraw drawing workflow | pages/templates, projection/section/detail views, dimensions, layout, PDF/SVG; A5, reference edit, FCStd reopen and image/export check per AGENTS.md |
| Then | N20/stage 11: Draft | structured elements, texts and arrays with placement/units and native round trips |
| Then | N21: mesh and extended exchange | inspection, repair, conversion, further agreed formats; no claim of universal mesh healing |
| High for release | N22/stage 12: installation/overall acceptance | version/installation contract, deliberate addon and MCP update, complete final acceptance matrix; normal mode only brought forward here |
| Medium | Repeatable version matrix/crash evidence | CI/portable harness for 1.1.1/1.1.4, check process loss and load limits natively again, archive release reports permanently |
| Optional | Split large files by domain | modularise MCP registration and test workflows by domain, public tool names/schemas unchanged; before an own refactoring get the order and define regression gates |

**No rough restructuring carried out.** Existing operation modules,
selection resolver, transaction ownership and ContractResponse were reused.
A larger modularisation is separate follow-up work, not a necessary
part of these fixes. This decision is also in [memory.md](memory.md).

## Migration and handover

Update addon and MCP workspace/package to this state together.
The installed addon was not replaced automatically. Restart FreeCAD and the
MCP client only deliberately after saving open documents; do not end a
user session for an update unasked. The default port stays 9875.
The developer opt-in must be set in the FreeCAD process, not only on the MCP server.

Own old test processes were ended after a confirmed empty document state.
The final 1.1.4 instance PID 6104 no longer existed at completion;
cause not determined, no restart and no assumption of success afterwards.
The final 1.1.1 instance PID 12032 was ended deliberately after an empty state.
No user files, example models or installed addon files changed in the audit step.
Portable runtime, test configurations and reports remain in TEMP.

Next entry point: first read [AGENTS.md](AGENTS.md), [memory.md](memory.md)
and [docs/archive/COVERAGE.md](docs/archive/COVERAGE.md).
For new live checks determine processes, interpreter and loaded workspace code
anew. Implement stage 10 only on an explicit follow-up order.

## Subsequent folder cleanup

On 2026-10-09, after a separate order and explicit approval, all
examples and model scripts were also removed: examples/ and models/ with CAD files,
exports, images, backups, FEM debug scripts and simulation results.
Also CAD test files and the model checker that only related to the examples
removed. Together 104 artefact files (18.51 MiB), three cache folders;
duplicate plan file and model checker removed additionally.

Working rules and the complete 14-stage plan are together in
[AGENTS.md](AGENTS.md). References and README cleaned up, ignore rules for
backups and accidental CAD test artefacts added. Server, regular tests,
configuration and project documentation are kept. Historical evidence
partly refers to examples removed meanwhile.

Local suite again after deletion: **44/44 passed, 3.016 s**; local
Markdown links checked. No new native FreeCAD runs for this
file cleanup. .git, .venv, default installation and external TEMP reports
not cleaned. At the end of this cleanup no commit,
push or tag had been made.

## Git publication order

Separate approval on 2026-10-09: commit, push and tag the audit improvements and cleanup.
Target branch `origin/main`, annotated tag `bridge-v0.11.0`
for the bridge API; the package version stays `0.1.0`. Pre-commit run again:
**44/44 local tests passed, 2.329 s**. Publication evidence: remote branch
and resolved tag point at the same commit, working tree clean.
