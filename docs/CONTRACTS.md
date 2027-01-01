# MCP contract 2.0

**English** | [Deutsch](CONTRACTS.de.md)


Since release 2.0.0 the sections "Responses and errors" apply to **all** tools. Older dated sections describe stages and tools; where they name another result format
or an omittable document, that is outdated.

## Stages 2 to 11

As of 2026-10-10. Implemented stages 2 to 11 and partial evidence 12a from
[AGENTS.md](../AGENTS.md); overall acceptance of stage 12 was open then.
Test state and open gates: [memory.md](../memory.md).
This additive contract covers schemas, references, transaction ownership,
preview and limited batch execution. The old API stays documented.

## Stage 12: partial evidence 2026-10-10

Normal mode: `execute`/`execute_python` reject with `raw_python_disabled`;
private, foreign or imported RPC targets with `rpc_not_allowed`, forbidden
job targets with `job_operation_not_allowed`. Only exactly the process opt-in
`FREECAD_MCP_ALLOW_RAW_PYTHON=1` enables free developer code. No sandbox.
113 negative checks per run test direct RPC, MCP, job/batch and
expression/spreadsheet paths. Native spreadsheet cells can store `=import os`
as masked literal text; this is no execution. Executable
function expressions are rejected. Permitted texts are not forbidden in general.

`capture_view` now receives the orientation of the previously active foreign document
explicitly and pauses its camera animation during the GUI switch.
Native Assembly joints get their `ViewProviderJoint` at creation, so that
FCStd restore/second edit/recompute calls no numeric proxy placeholder.
API/schemas and versions stay 0.11.0/0.1.0; check loaded code by hash.
New files benefit from the fix; a migration of joint view providers already saved wrongly
is not implemented and stays open.

30 existing MCP gates passed on GUI 1.1.1; no full V coverage follows from that.
The exact remaining scope and the isolated installation part are in
[COVERAGE.md](archive/COVERAGE.md). Overall acceptance and user release stayed open then.

## Tools and references

### Mesh and exchange: 11b/11c tested on FreeCAD 1.1.1 and 1.1.4

Seven additive tools, 194 registered tools in total; Bridge 0.11.0 and
package 0.1.0 unchanged. ContractResponse, explicit document/object names,
GUI executor, no free code execution or new batch operations.
mesh_editing/structured_exchange apply only to the tested GUI patches
1.1.1 and 1.1.4 (1.1.4 since W2); other patches are untested.

| Tool | Inputs and result |
| --- | --- |
| mesh_create | 1..100000 triangles of three finite XYZ mm points each; native Mesh::Feature and diagnosis. |
| mesh_inspect | Facets/points/components, global BBox, area/volume, closedness/orientation, duplicate/degenerate facets, boundary/non-manifold edges, normals, self-intersections and invalid points. |
| mesh_from_shape | Absolute linear deflection in mm, angle in rad up to pi, Relative=False; global static triangulation with applied options. |
| mesh_repair | Remove duplicates/degenerate facets, native normal correction; max_hole_edges 0..10000, 0 disables hole filling; area tolerance in mm2, require_closed; diagnosis before/after, removed facets and limits. |
| mesh_to_shape | target shape/solid, positive mm tolerance; valid static faceted BRep. Solid only for a closed component consistently oriented outwards without the diagnosed defects. |
| exchange_export | Explicit unambiguous selection of 1..100 names; absolute path with matching ending, discriminated option objects, overwrite=False. |
| exchange_import | Explicit target document, absolute path, format and mm assumption; new references, targeted geometry/metadata and loss warnings. |

Mesh repair replaces the original only after a successful target check and
runs in its own undo transaction. Non-manifold, invalid points and
self-intersections are outside the repair contract. No general healing or
reverse engineering promise. Conversions are static, without a
parametric source dependency. Parent/mesh placement enters global
measurement, conversion and export exactly once. Native Mesh.Volume is unsigned on the
tested version; orientation uses signed facet volume.
Structured errors may additionally contain error.diagnostics.

STEP requires step_schema AP214/AP242; AP214IS/AP242DIS and mm are set
internally and existing native settings are restored even on errors.
The real FILE_SCHEMA header is checked, no silent downgrade.
Tested: two links of different colour, labels, global placements,
8000 mm3 per solid and one container with two children per schema. App::Part and
simple document groups are exported as static native assembly nodes.
Uniform inherited object RGB is shown; per-face palettes and own
link colour overrides are untested. Feature tree, external link identity,
expressions, constraints and joints are lost and not promised.

STL requires encoding ascii/binary; OBJ imports/exports triangle meshes.
Both allow absolute linear_deflection/angular_deflection in mm/rad,
defaults 0.1/0.5. Units are explicitly mm, since mesh files carry no reliable
unit. No materials, textures, colours or assemblies promised.
DXF/SVG: lines, open/closed polylines, circle/arc in global XY,
Z=0. DXF uses native edge sorting for static wire reconstruction;
source segmentation/labels are lost. SVG normalises the native XML
envelope to mm and CAD coordinates; circular native ellipses are recognised as a circle
only with equal semi-axes within 1e-7 mm. No real
ellipse/spline/3D/text/CSS/image/layout round trip promise.

Import at most 64 MiB and 1000 created objects; mesh at most 100000 facets.
Faulty imports roll back their own document transaction. Export
refuses foreign open document/application transactions, works in an
own temporary copy and does not change the source objects. App/GUI
active document and selection are restored. Staged file in the target directory,
atomic no-clobber publication or explicit replace; errors leave
no new target file. Files cannot be undone by document undo.
Legacy export_step/export_stl/export_obj stay compatible; explicit new
format options go through exchange_export, not through their native defaults.

### Draft: sub-stage 11a tested on FreeCAD 1.1.1 and 1.1.4

Five additive tools use `ContractResponse`, explicit documents,
the GUI executor and own document transactions. `draft_modeling=true` applies
only with a GUI on the tested patch versions 1.1.1 and 1.1.4 (since W2);
`options.draft` describes
variants and limits. No new release: 194 tools in total, Bridge 0.11.0/package 0.1.0.

| Tool | Contract |
| --- | --- |
| `draft_create_element(doc_name, spec, name="DraftElement")` | Native line, open/closed wire, rectangle, circle, arc, text or custom label; discriminated `kind`, no free methods or code fields. `name` sets the label; use the native internal name from the answer for follow-up calls. |
| `draft_edit_element(doc_name, obj_name, spec)` | Complete specification of the same kind; identity and parametrics stay. Omitted optional values are set to defaults, no partial patch. Dependent structured arrays are validated after recompute. |
| `draft_create_array(doc_name, base_name, spec, name="DraftArray")` | Native non-fused ortho/polar arrays of a valid, recomputed shape of the same document; source visibility stays. Sources without a shape (for example text) not allowed. |
| `draft_edit_array(doc_name, obj_name, spec)` | Complete specification of the same array kind, without changing the source. |
| `draft_inspect(doc_name, obj_name)` | Targeted native reference/kind, placement, geometry figures or text as well as source reference/instance count; no recompute. Global analytic BBox through `optimalBoundingBox(False, False)`. |

Coordinates/units: all lengths and text sizes in mm; element-local
XYZ points are transformed by `placement.position` (document-global, default zero)
and a normalised quaternion XYZW (default identity). Label
`target_point`, array centre and array axis are document-global. Only finite
real numbers, no booleans. A line needs two different points; wire
2..256 (closed at least 3), without duplicate neighbouring points or an explicitly
repeated closure. Rectangle sides/radius/text size strictly positive.
Arc: degrees, `0 <= start_angle < end_angle <= 360`, sweep less than 360.
Text/custom label: 1..32 non-empty lines of up to 4096 characters each, default size
3.5 mm; a label needs a target point. Native ViewObject.FontSize for both.

Ortho: three integer XYZ counts of 1..1000 each, product at most 1000;
signed axis spacings, not zero for repeated directions. Polar: count
1..1000, angle `(0,360]` degrees, non-zero arbitrary XYZ axis vector. Both
stay native parametric arrays with `Fuse=false` and without link mode;
source changes propagate. Draft mutations activate only their target document
temporarily and restore App/GUI active document and GUI selection after
transaction and GUI update. Foreign document/application transactions are
rejected, not taken over.

Native Draft wires/lines write the first/last point from global
`Start`/`End` in `onChanged` with the placement valid at that moment. Undo/redo/abort
restore properties in no fixed order; on FreeCAD
1.1.4 this reproducibly shifted an end point by the placement delta. `undo`,
`redo` and the transaction rollback correct only this exact
signature before the recompute (placement and end point changed by the restore,
the point matches the old placement); `undo`/`redo` report affected objects
additionally in `draft_wire_endpoint_repairs`. Manually changed placements without
recompute stay untouched.

Editing/inspection are limited to the native objects created with these tools
(`MCPDraftKind`, for arrays `MCPDraftSource`, read only).
A missing/changed source gives `draft_reference_lost`; no silent
remapping. References are internal names, not UUIDs: a replacement with the
same name is not detectable. Deletion uses `delete_object`
or `preview_delete`/`delete_objects` unchanged; do not cascade-delete dependent
sources implicitly. These older tools can return MCP `isError=true`;
Draft domain errors are structured `ContractResponse` errors. No new
batch operations. No complete Draft command catalogue or dynamic label
expression contract. Evidence: native geometry, XYZ/polar axes X/Y/Z, GUI
isolation, twice real MCP normal mode; artefacts in [memory.md](../memory.md).
The historical 11a evidence checks FCStd; the separate 11b/11c acceptance is in ACCEPTANCE and memory.md.

### TechDraw: A5 accepted on FreeCAD 1.1.1 and 1.1.4

Fourteen additive tools use `ContractResponse` and the GUI executor:

| Tool | Contract |
| --- | --- |
| `techdraw_list_templates()` | Shipped SVG names relative to the native templates directory, including subfolders. |
| `techdraw_create_page(doc_name, template, name="Page")` | Explicit document; named template or trusted absolute SVG path. Relative paths stay in the templates directory; SVG requires positive explicit mm width/height up to 2000 mm. Native DrawPage/DrawSVGTemplate, scale 1. |
| `techdraw_create_view(doc_name, page_name, source_names, direction, x, y, scale=1, name="View")` | Native DrawViewPart; 1..32 unique shape sources of the same document; non-zero document-global direction vector. Paper centre x/y in mm from the lower left corner; positive paper/model scale. |
| `techdraw_inspect_page(doc_name, page_name, check=false)` | Targeted references, paper, template texts, views, source/projection bounding boxes, edge count and warnings; no recompute. `check=true` adds `completeness`: `findings` (`kind`, `severity`, `object`, `why`, `heuristic`) and `coverage` (checked, not checked, skipped on this page). Lost/outdated references are then reported (`current=false`, `validation_error`, no view data) instead of rejecting. Kinds: page_without_views, page_without_template, view_source_lost, view_not_current, view_without_geometry, dimension_reference_broken, dimension_text_overridden, view_off_paper, text_off_paper, views_overlap, view_overlaps_title_block, circle_without_dimension, arc_without_dimension, overall_extent_missing, view_without_dimension, title_block_empty, title_block_sample_text. Partly heuristics; an empty result is no promise that the drawing is complete. |
| `techdraw_update_page(doc_name, page_name)` | Explicit recompute and native projection completion, then inspection. |
| `techdraw_set_layout(doc_name, page_name, view_name=null, x=null, y=null, scale=null, rotation=null, texts=null, hidden_lines=null, center_marks=null)` | The view must belong to the page; paper centre inside the sheet, rotation in degrees, positive scale. Without a view only page scale or known template title block keys; 1..100 texts of up to 4096 characters each. User-defined view scales stay independent of the page scale. `hidden_lines` shows hidden edges (set before dimensioning), `center_marks` draws or removes dash-dot centre crosses on all visible full circles; both need `view_name` of a model view. `set_color`/`set_transparency` act on `App::Link` (assembly components) as a material override of the link. |
| `techdraw_export_page(doc_name, page_name, path, format, overwrite=false)` | Native PDF/SVG output only of a validated non-empty page; absolute path matching the format, existing parent folder. Output staged in the target directory and validated, then no-clobber hard link or explicit `os.replace`. |
| `techdraw_create_projection_group(doc_name, page_name, source_names, direction, x, y, scale=1, name="ProjectionGroup")` | Native first-angle group Front/Top/Right; children give absolute paper positions. Source contract as single views. |
| `techdraw_create_section(doc_name, page_name, base_view, origin, normal, x, y, scale=1, name="Section")` | Base view on the same page; origin document-global in mm, non-zero normal vector perpendicular to the base view direction; native orthogonal section. |
| `techdraw_create_detail(doc_name, page_name, base_view, anchor, radius, x, y, scale=2, name="Detail")` | Native detail view; anchor XY in unscaled base view mm with Y downwards, positive clip radius in model mm. The native clip contour has 1 percent extra in the fixtures. |
| `techdraw_list_geometry(doc_name, page_name, view_name)` | Emitted native Edge0/Vertex0 indices including hidden geometry and circle centres, revision, length/radius/centre/points; unscaled view mm, Y downwards. Unlike the 1-based model subelements. |
| `techdraw_create_dimension(doc_name, page_name, kind, selections, x, y, name="Dimension")` | length/distance/distance_x/distance_y/diameter/radius/angle; 1..2 emitted DrawingSelections of the same view with current revision. Circle for diameter/radius, two straight lines for angle. Native projected References2D, Arbitrary=false; value in mm or degrees. |
| `techdraw_create_annotation(doc_name, page_name, text, x, y, size=3.5, name="Annotation")` | 1..32 non-empty lines of up to 4096 characters each; paper position/text size in mm. Edit typed through set_properties: Text and TextSize. |
| `techdraw_create_leader(doc_name, page_name, view_name, points, name="Leader")` | 2..32 XY waypoints in view-local paper mm, Y upwards (the native WayPoints count Y downwards); explicit LeaderParent on the same page. Edit typed through WayPoints as a list of XYZ vectors. |
| `techdraw_create_bom_table(doc_name, page_name, bom_name, x, y, cell_range=null, row_height=7, text_size=null, line_width=0.35, refresh=true, name="BOMTable")` | Native `TechDraw::DrawViewSpreadsheet` of an `Assembly::BomObject` or a spreadsheet, bound to the source (marker `MCPTableSource`; source removed -> `drawing_reference_lost`). x/y = table centre in paper mm (measured in the GUI SVG export). Scale such that the first row is `row_height` mm high (2..30); column widths in the sheet's proportion (BOM: equal width, FreeCAD resets widths at refresh). TechDraw prints table units as 96 dpi pixels (1 unit = 25.4/96 mm x Scale). `text_size` 0.1 mm to 90 % of the row height (null = half the row height), `line_width` 0.05..5 mm. `cell_range` `A1:D12`, default used range, at most 200 x 26 (`limit_exceeded`); empty sheet `empty_bom`; table outside the paper `layout_out_of_paper` (title block/views are not checked). `refresh=true` refreshes a BOM first outside the undo history (as `assembly_get_bom`), without effect for plain spreadsheets (warning). Own transaction, one undo step; foreign open transaction: `transaction_conflict`. `techdraw_inspect_page` returns `tables` (source, range, header, size/position in mm), `techdraw_set_layout` moves tables and allows `scale`. |
| `techdraw_create_balloons(doc_name, page_name, view_name, bom_name, items=null, assembly_name=null, level="top", positions=null, anchors=null, shape="Circular", end_type="Dot", shape_scale=1, refresh=true, name="Balloon")` | Native `TechDraw::DrawViewBalloon` per BOM row (text = index; `level="detail"` also rows of subassemblies such as `3.1`, otherwise top level only) on the first component, on a view of the assembly (otherwise `not_in_view`); anchor = projected bounding box centre, bubbles automatically on a frame around the view or per index in `positions` (paper mm); one transaction after the BOM refresh. Answer `balloons`, `unmatched`, `unplaced`, `skipped_nested`; errors `balloon_exists`, `not_in_view`, `empty_bom`, `column_missing`, `limit_exceeded`, `transaction_conflict`, `invalid_arguments`. No hidden-line check. |
| `techdraw_update_bom_annotations(doc_name, page_name, bom_name, refresh=true, relayout=false)` | Refreshes BOM, tables and the MCP balloons of the BOM (anchor and index text by BOM name); bubbles stay except with `relayout`. Answer `updated` (`moved`, `renumbered`), `orphaned` (stay), `rows_without_balloon`. |

The contract reports `techdraw_pages` and, only on the tested GUI patch versions
1.1.1 and 1.1.4, `techdraw_drawings=true`; `tested_versions` names exactly these
two versions. The fresh 1.1.1 10b/A5 acceptance is documented separately;
other patch versions and operation without GUI get no 10b promise.
Bridge API 0.11.0 and package version stay unchanged; this
working tree was no new release and no update of the standard installation.

Mutations use existing document transactions. An already active foreign
application transaction is rejected even for another target document.
After commit/rollback only the global transaction ID captured at the own
`openTransaction` and still unchanged is closed. Even empty updates
must not leave an own global ID behind for later GUI recompute/redraw
calls. Foreign IDs are neither taken over nor closed.
A missing template and
invalid inputs give structured errors and an own rollback.
`MCPSourceNames` keeps the expected source names in the FCStd; changed/removed
source links give `drawing_reference_lost`. Reused names
are no UUID identity; manually created views without this provenance
and view types other than those above give `unsupported_feature`.
Sources/views not updated give `geometry_not_ready` or
`drawing_not_ready`; there is no remapping of lost model references.
Exact native HLR runs asynchronously in the GUI. The internal completion uses two
waits on FreeCAD's global Qt thread pool, each at most 10 seconds, with
GUI event processing without user input. Source mutations are followed up before
the own commit. This may also wait for other native pool jobs;
it is neither isolated job control nor a hard total time/cancel guarantee.
Kernel work and a possible rollback cannot be cancelled safely.

The earlier transaction leftovers after source undo or PDF are no longer reproducible in the complete
MCP double run. The native trace showed a reopened old `MCP: update_page` ID
after undo; the own global close
fixes the rest without bypassing the foreign transaction protection. Existing files
stay protected without `overwrite=true`; file publication and
document rollback are separate, already published files are not
removed automatically. On file systems without hard link support the
no-clobber publication can fail with `file_write_failed`.

Dimensions persist expected References2D, native type and an ordered
geometry rank signature of edges/points/circle centres/radii. Lost references,
Arbitrary, type/measure mode and changed LeaderParent: drawing_reference_lost;
changed projection neighbourhood: drawing_reference_stale. No remapping;
the conservative rejection can also hit sensible changes. Create again
only after explicit selection. 48->58->59 and FCStd reopen are shown, no
universal topology identity. projected_bbox_mm is unscaled; printed
size is bounding box times Scale. Manual child positions through set_layout
disable AutoDistribute so that recompute does not overwrite the layout.
Text/leader/FormatSpec edits use typed properties; fixed numbers
must not replace a model binding. Export also rejects foreign global
transactions in other documents and keeps their ID/files.

No automatic sheet occupation/overlap check;
only the view centre is checked against the sheet limits. A5 consists, on both
tested versions twice each, of 125 fresh MCP calls, single-page A4 PDF/SVG, five measured contours, six
native dimensions and a visual mandatory text check. The fixed renderer in
`tests/mcp_smoke.py --stage10b-only` needs PyMuPDF locally in the host, not in the
server/FreeCAD. Contours: 0.5 mm stroke tolerance; paper: 0.15 mm PDF rounding.
No pixel identity or identical font family of the two native exporters promised.
`tests/mcp_smoke.py --stage10a-only --stage10a-render` needs PyMuPDF in the host test environment for the
optional render gate, not in the server or
FreeCAD. Raster contours are checked with 0.8 mm stroke width/raster tolerance,
paper dimensions with 0.15 mm PDF rounding tolerance. See
[ACCEPTANCE.md](archive/ACCEPTANCE.md) and [memory.md](../memory.md).

### Approval dialogs (C7d, opt-in, contract extension without version raise)

- `FREECAD_MCP_CONFIRM=off|destructive|all` (process environment of FreeCAD, default `off`; an unknown value acts like
  `destructive`). `destructive` asks before `delete_object(s)`, `close_document*` with `discard_changes=true`,
  `save_document*` with `overwrite=true` onto an existing file, `export_*` onto an existing file and code in
  developer mode; `all` additionally before every call that changes a document. The dialog runs on the GUI thread and
  blocks the GUI executor until the answer; atomic batches roll back completely when a step is rejected.
- Errors `approval_denied` / `approval_timeout` (state `unchanged` or `rolled_back`). Time limit
  `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` (default 20 s, 1..3600), always at least 5 s smaller than the GUI timeout so that
  the dialog ends before the client timeout. `get_capabilities.approval` reports mode, time limit and the list.
- `FREECAD_TEST_CONFIRM=allow|deny` decides without a dialog and is meant for automatic gates only. No
  access protection: whoever controls the FreeCAD process can switch the mode off.

### Version audit: Bridge 0.11.0

- `execute`/`execute_python` are blocked by default, code
  `raw_python_disabled`. Only `FREECAD_MCP_ALLOW_RAW_PYTHON=1` in the
  FreeCAD process environment enables the non-sandboxed developer mode.
  The registration stays; clients must check errors.
  `get_capabilities` reports this state truthfully. Local clients
  stay a trust boundary; there is no authentication.
- RPC targets not defined locally or private give `rpc_not_allowed`.
  Job capacity is checked before queueing: `job_capacity` starts
  no untracked job. Jobs already running stay uncancellable.
- RPC `get_version` keeps the patch version; `get_capabilities` still
  has all existing build fields.
- `techdraw_scrub_edges(doc_name, edges, name="ScrubbedEdges")` requires
  1..256 `SubelementSelection` edges from the same explicit document.
  Revisions and document-global transformation are checked before
  execution. The native API `TechDraw.scrubEdges` must exist, otherwise
  `unsupported_feature`; no Python or geometric replacement path.
  Sources stay unchanged. The result is an independent Part compound
  with `reference`, `input_edges`, `output_edges`, `source_names` and
  `parametric=false`. Undo/redo and own transaction rollback apply.
  The native API cleans face borders and may remove open/loose end pieces;
  this is named in the MCP schema and in `warnings`. Input geometry
  is copied explicitly because the native API may change internal shapes.
  No promise of a geometric union or particular segment counts.
  The output is no page, projection or parametric drawing.
- `techdraw_scrub_edges` is a runtime-checked feature flag.
  `draft_modeling` and `mesh_editing` stayed `false` then (since W2 `true` on 1.1.4);
  TechDraw see above.
  No acceptance of stages 11/12; details in [Notice.md](../Notice.md).

- `get_capabilities()` reads the FreeCAD version including existing build fields,
  Bridge API version, installed MCP server/SDK version, GUI availability,
  registered workbenches and explicit feature flags. Unknown package versions
  read `unknown`. Workbench presence guarantees no single API/enum option.
- `resolve_reference(doc_name, obj_name=null)` requires a non-empty internal
  document name. The optional object name is also a non-empty internal name.
  No search by label/file path, no active document as a substitute, no
  activation, no recompute and no mutation. Type and label are output
  in a targeted way; no unbounded property or geometry list.
- Reference data: `{"document": "Doc", "object": "Box"}` or
  `{"document": "Doc"}`. In the typed answer field `references` a
  missing object may be serialised as `null`. Two documents may contain the same
  object name; the document name makes the resolution unambiguous.
- References are current name queries, not persistent identities.
  After closing/deleting and reusing a name a new
  resolution is necessary. No detection of reused names is promised;
  revision-checked subelement selection is available additively in stage 4 (below).

## Responses and errors

Every tool has a compact MCP `outputSchema` and returns `structuredContent` plus the same JSON text as the first content block; images follow after it:

```json
{
  "contract_version": "2.0",
  "status": "success",
  "data": {"name": "Box", "volume": 1000.0},
  "references": [{"document": "Part", "object": "Box"}],
  "warnings": [],
  "error": null
}
```

- **Document:** every tool working on a document requires `doc_name` (also `save_document` and `close_document`). There is no fallback to the active document.
  Exceptions without an own `doc_name`: calls without a document reference or with the document in the arguments (for example `execute_batch` per step, `get_job`, `get_capabilities`).
- **Errors:** always `isError=true` with `status="error"` and `error={code,message,cause,references,retryable,state,rollback_error}`. `data=null` for a rejection before
  execution; batch runtime errors additionally give the step states in `data`. `status` describes the call: a failed job that was read is `success`.
- **Schema errors** (missing required fields, wrong type) are rejected by the MCP SDK before the RPC call with `isError=true`; they have no envelope.
- **Non-finite numbers** become `null`, `warnings` names it. `get_status` without a connection is `success` with `connected=false`; a failed `connect` is `transport_error`.
- Field lists per tool and differences to 1.x: [V2_CONTRACT.md](archive/V2_CONTRACT.md).

| Code | Meaning |
| --- | --- |
| `document_required` | Call without a document (also directly over RPC); model unchanged |
| `invalid_arguments` | Invalid arguments in the bridge; the MCP schema check may reject earlier |
| `document_not_found` | The explicit internal document name is not open |
| `object_not_found` | The object is missing in the explicit document |
| `rpc_not_allowed` | RPC module/function name rejected by the entry guard |
| `execution_timeout` | GUI job discarded while waiting or already running; result state unknown |
| `operation_failed` | Other bridge error; no blanket rollback promise |
| `transaction_conflict` | Foreign pending document or application transaction; rejected before mutation |
| `approval_denied` | Approval dialog (opt-in `FREECAD_MCP_CONFIRM`) rejected by the user; model unchanged, rolled back in an atomic batch |
| `approval_timeout` | Approval dialog not answered in time (`FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS`, default 20 s, always at least 5 s below the GUI timeout); model unchanged |
| `invalid_batch` | Batch structure, types, limits, operation or result references invalid |
| `dependency_conflict` | A batch deletion target is referenced; no implicit recursive deletion |
| `transport_error` | Connection/XML-RPC error; no automatic repetition |
| `legacy_error` | An old bridge only returns text; find the cause or necessary update from the message |

`retryable` is conservatively `false`. `state="unchanged"` for explicit
pre-validation errors, `rolled_back` after a successful own abort, otherwise
`unknown`. A rollback error is in `rollback_error`. In particular,
a timeout means neither a safe cancel nor a safe rollback. `warnings=[]` for the
two reading tools. Error references are also repeated in the answer field.

XML-RPC keeps `{"result": ...}` or `{"error": "text"}`; structured
function errors add `error_details`. Old clients can still read the
text. The new client raises `FreeCADRemoteError`, a subclass of
`RuntimeError`, with `.code` and `.details`; old bridges are still read.
GUI futures get the original exception instead of a text wrapper.
Unclassified old operations only get general codes, no invented
dedicated geometry/solver diagnosis. Raw Python/status old paths keep their
previous error format.

## Units and coordinates

Target contract: length mm, area mm^2, volume mm^3, angle degrees;
model coordinates document-global, sketch geometry in the local XY system of the
sketch. New geometric tools must name their reference system and units
in the respective schema. The two new queries contain no
geometric input parameters and convert no units.

Existing parameters are not converted silently. In particular
`sketch_add_arc.start_angle/end_angle` and `sketch_add_ellipse.angle` stay in rad;
sketch angle constraints stay degrees. Mesh angular deflection is internally rad.
Placement/move/rotate work in the parent system (for objects on document level
document-global), sketch geometry local XY. Registration gives every
old parameter a description and geometric sizes an `x-unit` and
`x-coordinate-system`; screenshot dimensions are px. JSON schemas keep
required fields, types and defaults; optional null is explicit.
Geometric variants are still accepted in their subject stages.

## Transactions and batch

`execute_batch(steps, atomic=true, preview=false)` accepts 1..100 steps,
at most 65536 UTF-8 bytes for the JSON of the steps. Only these operations:
`part_box`, `part_cylinder`, `part_sphere`, `part_cone`, `part_torus`,
`move_object`, `set_placement`, `boolean_cut`, `part_fillet`, `part_chamfer`,
`delete_object`, `sketch_add_profile`, `partdesign_body`, `create_sketch`, `partdesign_pad`,
`partdesign_pocket`, `partdesign_revolution`, `partdesign_groove`, `partdesign_hole`, `create_varset`, `partdesign_datum`,
`partdesign_linear_pattern`, `partdesign_polar_pattern`, `partdesign_mirrored`,
`partdesign_multi_transform`, `partdesign_loft`, `partdesign_subtractive_loft`.
The limited list is output in the capabilities;
no arbitrary RPC functions or Python script language.

```json
{
  "steps": [
    {"id": "box", "operation": "part_box", "doc_name": "Doc",
     "arguments": {"length": 20, "width": 10, "height": 5}},
    {"id": "move", "operation": "move_object", "doc_name": "Doc",
     "arguments": {"obj_name": {"$ref": "box"}, "dx": 5}}
  ],
  "atomic": true,
  "preview": false
}
```

Every step has exactly `id`, `operation`, `doc_name`, `arguments`.
IDs are unique ASCII identifiers with a leading letter, at most 64
characters. Arguments are the parameters of the respective tool without doc_name;
no silent string/bool to number conversions. Non-finite numbers,
negative/zero required dimensions and invalid edge selectors are rejected.
Object name arguments accept `{"$ref":"earlier_id"}` and get its
result field `name`. Only backwards, only the same document, no reference to
deletion results; no path language, forward/cycle references or code evaluation.

The whole job is validated structurally before any mutation, including
all documents and foreign pending transactions. Runtime errors such as
missing objects, unsuitable topology and kernel failure may only occur
at execution. Empty/invalid Part shapes count as errors.

- `atomic=true`: exactly one existing document, one own transaction and
  one undo entry. An error takes back all steps; earlier results
  are not reusable. Visibility is restored within the own
  transaction boundary, not by new changes after abort.
- `atomic=false`: several explicit documents allowed, one transaction per step;
  stop at the first error. Earlier successes stay and can be
  undone per document. No distributed rollback promise.
- Result `data.status`: `preview`, `succeeded`, `rolled_back`, `partial` or
  `error`; per step `planned`, `succeeded`, `failed`, `rolled_back`, `unknown`
  or `not_executed`. Affected references and errors are output.
  After rollback earlier `data` and result references are removed.
- `preview=true`: same structure/document/transaction check, planned
  effects and explicit targets, no CAD operation, no temporary geometry.
  No geometric simulation, success guarantee or stored confirmation.
  Execution validates again; the full dependency-based deletion preview follows
  in stage 3. Batch deletion rejects referenced targets.
- File I/O, creating/closing/switching documents, undo/redo, nested
  batches and free code paths are excluded in all batches.

Single structured modelling mutations also use own transactions.
A foreign pending document transaction is not taken over, committed
or aborted; undo/redo/save/close are then rejected too. FreeCAD's
`HasPendingTransaction` denotes a transaction with pending changes;
a merely empty `openTransaction` does not reserve such a state there.
Internal batch sub-calls share only the explicitly own transaction.
Results are checked for JSON serialisability before commit. After a
deletion rollback FreeCAD may order the internal object enumeration differently;
object identities and content are kept, a list order is not
promised. References must not be defined by list positions.

Files are a separate boundary: old save/export keep their previous
behaviour and can overwrite existing targets; they are not protected by
document undo. For existing files explicit consent is required
beforehand outside this old API. The safe file workflows in the
following subject stages must implement this migration; no atomic batch can
call these old paths. Import reads files within a document mutation
but never rolls back the source file. Raw Python remains an own old path.

## Installation, update and operation (12c, 2026-11-18)

Bridge API stays **0.11.0**, package 0.1.0, 194 tools; all changes are additive, **no previously accepted input is rejected**.

- `get_capabilities` additionally returns `bridge_install` (`package_path` of the loaded addon package, `file_count`, `sha256` over the
  sorted `*.py` names and bytes) and `compatibility` (`status` `match`|`mismatch`, `host_expects_bridge_api_version`,
  `bridge_api_version`). On `mismatch` the answer contains a warning: update host and addon together and restart FreeCAD and
  the MCP client. The host package carries the expected bridge version as `EXPECTED_BRIDGE_API_VERSION` (host test: equal to
  `BRIDGE_API_VERSION`; raise both together at every bridge version jump).
- A new host against an old addon (0.10.0) shows `mismatch`; a tool existing only in the new pair returns a structured
  error of the old addon (`rpc_not_allowed`, "Command blocked by security filter") that is **not** labelled as a version error.
  The warning in `get_capabilities` is decisive. An old host against a new addon checks nothing (no `compatibility`).
- `FREECAD_MCP_TOOLSETS` (environment of the MCP process, W5): empty/`all` = all default tools (194 at the time of W5, since BOM M1/M2 on 2026-12-08 200, since M4a on 2026-12-15 201, since M4b 203; standard, no contract break); otherwise
  a comma-separated list of `core, sketch, part, partdesign, assembly, techdraw, draft, mesh` (`core` always included; `boolean_*` counts
  towards `part`, `create_sketch` towards `sketch`); unknown names abort the start with `ValueError`. Tools not offered are missing in the
  tool list (a call = unknown tool); schemas of the offered tools unchanged.
- `FREECAD_MCP_TIMEOUT_SECONDS` (environment of the MCP process) sets the transport timeout per request (default 30 s unchanged;
  finite, 0.1..3600). An invalid value ends the MCP start with `ValueError`. A timeout means unknown outcome: no
  automatic retry by the MCP server (the gate counts exactly one call at the bridge); check the state with `get_job`/
  `inspect_document`. The Python `xmlrpc` transport does not repeat on timeout (shown by the gate) and has no own retry on timeout.
- `Init.py`/`InitGui.py` determine the addon folder from `sys.path` (FreeCAD enters the module folder before the start, also with
  `--module-path`) and otherwise fall back to `<UserAppData>/Mod/FreecadAIBridge`. Before, the user Mod path was always
  put in front, so a second copy could displace the loaded one. Note: an **old** addon lying in a user folder
  with its own path code is still loaded by FreeCAD in addition; with several copies the first imported one wins, after which
  FreeCAD reports "AI Bridge RPC server already running". Overall check: look at `bridge_install.package_path`.
- Process loss: jobs and selection revisions are process-local. After a GUI restart every old job ID gives `unknown` with a warning,
  unsaved documents are gone (`document_not_found`), saved files stay unchanged. Tools without a contract envelope
  (legacy) report the lost connection as an MCP error, contract tools as `transport_error`. The MCP process reconnects after a GUI
  restart with `connect`.
- The old state 0.10.0 (before normal mode) has raw Python **active**; an update to the new pair switches it off (developer mode only with
  `FREECAD_MCP_ALLOW_RAW_PYTHON=1`).

## Migration and limits

### Stage 9: native Assembly

Bridge API **0.10.0**, **167 tools**. The eight additive tools
`assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
`assembly_create_joint`, `assembly_set_joint`, `assembly_set_component_pose`,
`assembly_inspect` and `assembly_check_collisions` return `ContractResponse`.
Document, assembly, component and joint names are explicit. External
components require saved source and assembly documents; `App::Link`
keeps the source placement with `LinkTransform=true`. The source file must
be saved separately and stay available.

Supported native joints are Fixed, Revolute, Slider, Cylindrical, Ball, Distance, Parallel and Angle with
relative DoF 0/1/1/2/3/-/4/5; Distance between two planar faces has 3, otherwise the number is undetermined.

`distance` (mm) and `angle` (degrees, 0 < angle < 180) are required when creating the matching joint and can be changed with
`assembly_set_joint`. Between two planar faces `distance` is the gap along the outward normal of the
face of `component1` (negative = overlap; for `set_joint`/`inspect` relative to `reference1`) and `angle` the
angle between the outward normals (180 = face on face); whether the faces look at each other or are flush
is decided by the nearer starting position. The server aligns the moving part before solving, because the native solver
does not leave some starting positions (parallel at exactly 90 degrees) and still reports success, and re-measures planar faces
(`assembly_unsolved` if not met). For edges and points the native FreeCAD values apply without re-measuring. References are component-rooted native
`PropertyXLinkSub` values. Revolute/Cylindrical accept angle limits in degrees,
Slider/Cylindrical length limits in mm. Fields not sent with a
partial joint change stay unchanged. XYZ Euler inputs are mapped to
FreeCAD's Yaw(Z)-Pitch(Y)-Roll(X) constructor.

`assembly_inspect` reports exact total DoF only for a completely
connected, acyclic tree under exactly one GroundedJoint. Loops,
unconnected components, several groundings and unknown joint types give
no invented number. A further grounding in an already grounded active
joint tree is rejected transactionally as `assembly_unsolved`. Discrete poses
can be solved natively with `solve=true` or set exactly with `solve=false`;
the latter reports explicitly that nothing was solved afterwards and
is no basis for a dynamic simulation.

Collisions are checked pairwise at the current discrete state from BRep distance
and positive intersection volume. There is no continuous
motion, manufacturing or safety promise. FCStd keeps links, joints,
limits and placements if the sources are available. STEP exports selected
component solids and reports the loss of feature history,
constraints and assembly joints explicitly.

### Assembly joint view provider migration (12d preparation, 2026-11-18)

**Cause (reproduced on FreeCAD 1.1.4 with the addon before commit f1ca258):** `assembly_create_joint`/`assembly_set_grounded`
created the FeaturePython joints without a native view provider proxy. After reopening the FCStd in a fresh GUI
`recompute_document` failed with `J1: 'int' object has no attribute 'redrawJointPlacements'` (ViewObject proxy = integer 0);
in the same GUI process it did not occur. Since f1ca258 new joints get the proxy (and it is saved in the FCStd).

**Migration (additive, no input rejected):** `assembly_ops._migrate_joint_viewproviders(document)` sets in the GUI, for
objects with proxy `Joint`/`GroundedJoint` without a matching view provider proxy, `ViewProviderJoint`/`ViewProviderGroundedJoint` and calls
`attach` (FreeCAD does not hook up a proxy set after loading by itself; without `attach` a `switch_JCS1` error follows). Only
the missing proxy is added; joint data and placements stay unchanged. Called by `open_document` (the answer then
additionally contains `migrated_joint_viewproviders: [names]`, otherwise the field is missing), `recompute_document` and every assembly operation
(`_assembly`). `assembly_set_grounded` additionally creates the GroundedJoint view provider. Without GUI (headless) no change.
After the next save the proxy is persisted; later opening migrates nothing. Limits: documents the user
opens directly in the GUI and recomputes without a bridge call are only migrated at the first bridge access.

### Stage 8a: jobs and bounded overviews

Bridge API **0.9.0**, **159 tools**. `start_batch_job` queues exclusively
the existing structured `execute_batch` contract and returns a
process-local UUID at once. `get_job` distinguishes `queued`, `running`,
`succeeded`, `failed`, `cancelled` and `unknown`; reading the result is idempotent
and does not run the batch again. Progress is `null` while FreeCAD
delivers no reliable value. Up to 256 jobs are stored; when full,
only finished entries are displaced.

`cancel_job` prevents the execution of a GUI future still waiting.
**Changed (migration):** running work with checkpoints (`execute_batch` between steps, collision/motion check,
parameter study, configuration export, range check) answers `cancel_requested` and ends before the next step
as `cancelled` (atomic batch: rollback; non-atomic and already written export files stay). Without `job_id`
`cancel_job` applies to the GUI call currently running (`nothing_running` if none runs). A single kernel call (boolean,
recompute, meshing, export) cannot be interrupted: `cancel_not_supported` or it runs to the end. The RPC server
handles every request in an own thread for this; FreeCAD work stays in the GUI queue. After reconnecting to the same FreeCAD process
the UUID stays queryable. An unknown UUID, in particular after process loss,
gives `unknown` with the request to inspect the document state before a new
mutation attempt. There is no job persistence across process restarts.

`list_objects_page` returns for an explicit document `offset`, `limit`,
`total`, `has_more` and at most 256 brief object entries. The order
is no persistent identity. `capture_view` stays limited to 64..2048 pixels per
axis and at most 100 highlights. The old `get_status` and
`list_objects` return contract stays for compatibility.

8a is implemented and tested locally and over the real MCP transport. The
complete stage 8 gate stayed open because of the A1-A3 overall workflows and further
controlled process loss/timeout acceptance cases.

### Stage 7: Part and surfaces

Bridge API **0.8.0**, **155 tools**. N14 adds `part_wire`, `part_face`,
`part_shell`, `part_solid`, `part_extrude`, `part_revolve`, `part_loft` and
`part_sweep`. Wire edges can be revision-checked stage-4 selections;
their order is binding. Solid extrusion/revolution requires a
closed planar profile. Face normalises hole orientations but accepts
only closed, coplanar holes lying inside the outer wire.
A shell becomes exactly one solid only if it is actually closed.

N15 adds `part_validate`, `part_section`, `part_split`, `part_offset_2d`,
`part_offset_shape`, `part_refine`, `part_sew` and `part_repair`. Split requires
exactly one cutting body or a plane from a global point/normal vector and
at least two result solids. Offset join is arc/tangent/intersection.
Validation is read only; refine, sewing and shape fix create new features with
a before/after report. Sewing/repair tolerance is positive and at most
1 mm; shapes that cannot be repaired fail in a controlled way. FreeCAD 1.1
`Shape.sewShape` joins exactly coincident faces but in the verified
probe did not close a 0.005 mm gap even at 0.01 mm input tolerance.
As a narrow deterministic fallback `part_sew` may reconstruct exactly six planar,
nearly rectangular and axis-parallel faces into a box:
every face must correspond to one of two support planes per axis and every
corner must lie within the input tolerance on the determined box limits.
The answer names `healing_mode=axis_aligned_planar_hexahedron`; otherwise it stays
`native_sewing`. There is no universal repair, manufacturing or
strength promise.

The new Part forming, offset and repair features are deliberately
static shape derivations, traceably marked with `SourceNames`; they
do not recompute parametrically on a later source change. Existing native
Part booleans and Part dress-ups stay parametric and additionally deliver
input/output quality diagnosis. All mutations keep running within the
GUI executor transaction frame; empty, invalid or wrongly typed results
are rejected before commit.

#### 12b-3 contract tightening Part (2026-11-13, migration)

No tools added (194), signatures additive (result fields, schema limits). User
decisions of 2026-11-13 (ask_user, all recommendations accepted). All rejections happen
before the mutation or roll back object list, visibility and dimensions through the GUI executor.
`volume` is meaningful only for solids (open shells/faces may report 0 or negative).

- **Migration (rejection of previously accepted inputs, effect instead of a silent substitute shape):**
  - Primitives: `length/width/height/radius/radius1/radius2 > 0` (cone: one radius may be 0, not
    both), cylinder `0 < angle <= 360`, torus `radius2 <= radius1`. Cause: a failed
    recompute of `Part::Cylinder`/`Part::Cone` (Height <= 0, Angle <= 0) is marked "Invalid" but keeps
    the previous default shape; `part_*` reported success with the default height 10 mm. `Angle = 361` is silently
    clipped to 360 by FreeCAD. `_shape_result` now checks the object status ("native recompute failed").
  - Booleans: at least two different operands (schema `min_length=2`), `cut` with base == tool
    rejected; an empty result (cut consumes the base, common without common volume or only
    touching) is rejected with rollback instead of being reported as an empty compound.
  - `part_fillet`/`part_chamfer` (MCP tool): `edges` only revision-checked selections (schema; bare
    `EdgeN`/integers rejected), no duplicates, `radius`/`size > 0`; a result without volume effect
    or a too large value is rejected with a cause ("radius 10 mm may be too large ..."). Batch steps
    keep EdgeN/integers (batch unchanged, see capabilities `legacy_selectors`).
  - `rotate_object`: zero axis rejected (FreeCAD silently rotated around Z); `mirror_object`: only XY/XZ/YZ
    (case-insensitive, an unknown plane silently mirrored on XY); `scale_object`: `0 < factor <= 1e6`
    (factor -1 was a point mirroring, 1e9 an unusable model). All values finite.
  - `part_shell`: the result must be exactly one connected shell (disjoint faces delivered
    a compound as success); `part_loft` `closed=True` needs >= 3 sections (two delivered a
    valid solid with volume 0); solids/faces without volume or area from extrusion (vector in
    the profile plane, line along its direction), revolution (axis in the profile normal) and
    sweep are rejected as degenerate; native errors without a cause ("BRep_API: command not done")
    now name the cause (wire connection, revolution through the profile face, sweep profile).
  - `part_sweep` `transition`: **mapping corrected (results swapped)**: `right_corner` is now
    the flat mitre (OCC mode 1, volume `pi r^2 (L1+L2)`, at r=1/L=10+10 exactly 20 pi), `round` the
    round corner (OCC mode 2, `20 pi - (4-pi)/3`); before, `round` delivered the mitre and `right_corner` the
    round corner. `transformed` only for tangent continuous paths (at a kink FreeCAD swept only the first
    segment, volume 10 pi instead of 20 pi), like D8 for `partdesign_sweep`; default stays `transformed`.
  - `part_offset_shape` `join="tangent"`: natively never executable for box, sphere, cylinder, cone, torus, face, shell
    and solid ("BRepOffsetAPI_MakeOffsetShape not done"); rejected with `unsupported_feature`
    and a hint to `arc`/`intersection`, the schema stays (decision: do not remove).
    2D `tangent` works (like `intersection` for polygons, natively empty for acute angles).
- **Fixed (without migration):** `part_split` with an oblique plane (for example normal 1,1,1) failed because
  `Part.makePlane` chooses own in-plane axes and the cutting sheet did not lie around `plane_origin`; it is
  now centred. Split requires a solid. `part_repair` reported `changed=true` even for unchanged
  valid shapes (`Shape.fix` always returns True); `changed` now compares validity, topology, area
  and volume, the kernel flag is in `native_fix_reported`.
- **New (additive):** `set_placement`/`rotate_object` report `position`/`quaternion`; `part_split` reports
  `part_volumes` (ascending); `part_repair` `native_fix_reported`; schema limits with unit
  (`gt=0`, `le=360`, `le=1e6`); capabilities `part_modeling` (primitives, booleans, dress-ups, transform,
  loft/sweep options, offset joins).
- **FreeCAD semantics (unchanged, documented):** `rotate_object` rotates around the object origin
  (Placement.Base stays) with the parent axis; `scale_object` scales around the global origin and creates
  a static copy; `mirror_object` mirrors on planes through the origin; the BBox of curved faces
  comes from the tessellation and is inaccurate up to about 0.06 mm; `part_wire` still accepts bare
  edge names; Frenet and standard differ only on twisted 3D paths (checked natively,
  there is no non-planar curve source over MCP); sewing heals gaps only in the documented
  axis-parallel box case.

#### 12b-4a contract tightening Assembly joints (2026-11-16)

No tools added (194); one additive option. User decision 2026-11-16 (ask_user):
limit removal through `clear_limits`. Rejections happen before the mutation or roll back
object list, joints and placements through the GUI executor.

- **New (additive):** `assembly_set_joint.clear_limits` (list of unique entries out of `length_min`,
  `length_max`, `angle_min`, `angle_max`). Before, `null` meant "unchanged", a set limit could
  never be removed. A limit must not be set and removed in the same call; removing a limit that is not
  set is an allowed no-op. Existing calls stay valid unchanged.
- **Migration (rejection of previously accepted inputs):**
  - `subelement1/2` and `vertex1/2` must be empty or `FaceN`/`EdgeN`/`VertexN` with `N >= 1` (without
    leading zeros/spaces). Cause: a name such as `Foo` was accepted as a connector and delivered
    a joint with a junk reference; an existing format with a non-existent index (`Face99`) stays
    `invalid_joint_reference`.
  - Positions (`position`, `offset1_position`, `offset2_position`) with an amount per component > 1e6 mm are
    rejected (1e300 was reported as success before).
- **FreeCAD semantics (checked natively, unchanged, documented):**
  - Connector offsets act in the connector frame (Z = face normal): face/face with normals +X/-X
    `offset1_position=[0,0,d]` moves component 2 by `+d` and `offset2_position=[0,0,d]` by `-d` in X;
    lateral offsets `[a,b,0]` move component 2 by `(0, -b, a)` (offset 1) or `(0, b, -a)` (offset 2).
    `offset*_rotation` rotates around the connector (component 2 around X by `-w` or `+w`).
  - The native solve keeps the orientation branch of the current pose (connector Z equal or mirrored,
    see `Joint.matchJCS`). After large rotation changes a reset of the offsets may therefore end on the mirrored
    valid solution (connector centres still coincide); `assembly_set_component_pose`
    sets the wanted position again.
  - Limits are stored and persisted, the static solve does not enforce them: a discrete pose
    outside `length_min..length_max` is taken over with `solver_code=0`.
  - Fixed/Ball carry no limits (rejected), Slider only length limits, Revolute only angle limits, Cylindrical both;
    one-sided limits are allowed, `min == max` is allowed.

#### 12b-4b contract tightening Draft (2026-11-17, migration)

No tools added (194), no new options. Rejections happen before the mutation or roll back through the
GUI executor.

- **Migration (rejection of previously accepted inputs):** sizes (radius, length, width, spacing amount) 1e-6..1e8 mm,
  text size 1e-6..1e6 mm, coordinates, spacing, centre and label target per component amount <= 1e9 mm.
  Cause: radius 1e300 failed only after creation at JSON output, position 1e300 reported success,
  a circle with r=1e9 reported `closed=false`. Arcs with sweep < 0.001 degrees are rejected (delivered
  zero length or a full circle); the arc length is checked against `radius * sweep`.
  The mesh tools keep their previous schema types.
- **Fixed (result changes):** `draft_create_element` `kind=wire` ignored `position`/`quaternion` in the
  geometry (`Draft.make_wire` expects global points and applies the inverse placement); now the shape is
  created locally and placed afterwards, identical to `draft_edit_element`. Inspect reports the arc end angle 360
  instead of the native 0.
- **FreeCAD semantics (checked natively, unchanged):** polar angle < 360 divides into `count-1` steps (last instance
  at `angle`), 360 into `count` steps; the axis need not be normalised, the zero axis is rejected; spacing of axes
  with count 1 is ignored, count > 1 requires a non-zero spacing; sources may be Draft elements, arrays and
  Part solids (text/label: `invalid_geometry`); closed collinear and self-intersecting wires are
  accepted without a face.

#### 12b-4c contract tightening mesh/exchange (2026-11-17, migration)

No tools added (194), no new options. Rejections happen before the mutation or roll back through the
GUI executor; files are only published atomically.

- **Migration (rejection of previously accepted inputs), causes verified natively on FreeCAD 1.1.4:**
  - Mesh coordinates (`mesh_create`, STL/OBJ import, result meshes) only up to +-1e6 mm: from 1e8 mm the
    native mesh core reported an access violation (import: `mesh_limit`, schema/input: `invalid_arguments`).
  - `linear_deflection` 1e-3..1e6 mm and at least 1e-4 of the bounding box diagonal of the source shape,
    `angular_deflection` 0.05..pi rad (also applies to STL/OBJ export): 1e-6 mm blocked the GUI beyond the
    executor timeout, 0.02 rad took 10 s and failed only at the facet limit.
  - `mesh_to_shape.tolerance` 1e-6..100 mm (1e300 misleadingly delivered `mesh_not_solid`);
    `area_tolerance` 0..1e12 mm2.
  - SVG import requires a root width in mm/cm/in, a `viewBox` and no Inkscape metadata: otherwise the native
    importer opens a modal DPI dialog (GUI blocked, executor timeout) or creates splines.
    Error: `invalid_arguments` or `unsupported_feature` (Inkscape), empty SVG `empty_import`.
- **Fixed:** `mesh_from_shape` reported success at very coarse tolerances with an open, non-manifold
  mesh (sphere with 1000 mm/3.14 rad: 10 facets, 3 components); now `triangulation_failed` (rollback)
  for sources with solids if the mesh is not closed/outward oriented/defect free.
  STEP import failed with `undefined curve type` for shapes with degenerate edges (sphere poles); edges without
  a curve are now reported as type `degenerated`.
- **FreeCAD semantics (checked natively, unchanged):** mesh points are float32 (volume/area accordingly
  inaccurate); boundary/duplicate/degeneracy defects are only removed through `mesh_repair`, an open mesh
  fails at `mesh_to_shape` with `mesh_not_solid`, an inconsistent one with `invalid_mesh`; STEP with several
  objects creates an `App::Part` container named `MCP_Exchange` (product name of the export copy); cone tips
  appear as a tiny circle instead of `degenerated`; OBJ quads become two triangles; SVG/DXF import
  reconstructs connected edges as wires, SVG `rect` delivers faces and is rolled back with
  `unsupported_geometry`.

#### 12b-4d contract tightening old paths (2026-11-17, migration)

No tools added (194). User decision 2026-11-17 (ask_user): old paths are secured like the `*_safe`
variants. The old tools still return JSON text, errors come as tool errors (`isError`).

- **Migration (rejection of previously accepted inputs):**
  - `save_document`: only an absolute `.FCStd` path in an existing folder (old behaviour: relative paths landed in
    FreeCAD's working directory, wrong endings got `.FCStd` appended, missing folders and folder paths were
    accepted). New argument `overwrite=false`: another existing target is no longer overwritten silently
    (`file_exists`); saving into the own file needs no `overwrite`; the target of another open file
    `dependency_conflict`. Result additionally `bytes`, `file_name` is the resolved path.
  - `close_document`: new argument `discard_changes=false`; documents with unsaved changes
    (`unsaved_changes`) or links from other documents (`dependency_conflict`) are no longer
    closed silently. Callers who want to discard set `discard_changes=true`.
  - `screenshot`: width/height as integers 1..4096 (a 20000x20000 image ended FreeCAD; 4096x4096 takes about 4 s),
    `view` only the seven lower case presets, `doc_name` not empty.
  - `set_view`: `direction` as an enum (lower case; `TOP` is rejected by the schema).
- **New (additive):** `set_view(doc_name)` and `fit_view(doc_name)` act on the document instead of blindly on the active
  one (missing document or missing 3D view: tool error instead of `AttributeError`); the result names `document`.
- **Fixed:** `set_view`/`screenshot(view)` returned while FreeCAD's navigation animation was still turning the camera
  (`get_view_state` directly afterwards delivered intermediate orientations); the animation is now switched off during
  the change and restored afterwards.
- **Checked contracts without change:** `cancel_job` (queued -> `cancelled`, idempotent when repeated, running ->
  `cancel_not_supported` and the job ends normally, finished -> `already_finished`, unknown -> `unknown`) and
  `techdraw_scrub_edges` (circle, square and mixed edge sets, duplicates, name collision, face
  `invalid_reference`, stale selection `stale_selection`, foreign document, undo/redo, static independent result,
  reopen).

#### 12b-5 contract tightening TechDraw (N19) and measurement (2026-11-17, migration)

No tools added (194), Bridge 0.11.0 unchanged. User decisions 2026-11-17 (ask_user): reject zero
dimensions, reject empty sections, introduce number limits. All rejections happen with the stable code
`invalid_arguments` (schema limits as schema errors) with exactly unchanged document and page state.

- **Migration (rejection of previously accepted inputs):**
  - `techdraw_create_dimension`: `length` requires exactly one edge; `distance`/`distance_x`/`distance_y` one edge or
    two **different** subelements (a single vertex is invalid); identical references and every zero value
    (for example `distance_x` of a vertical edge) are rejected (before: success with value 0.0). Angle requires two
    different straight edges, diameter/radius exactly one circular edge (unchanged).
  - `techdraw_create_section`: a cutting plane that does not cut through the model body (all BBox corners on one side
    or on the plane, tolerance 1e-6 mm) is rejected (before: success with an uncut view, 6 instead of 4 edges).
  - Scale `0.001..1000` for `techdraw_create_view`, `_projection_group`, `_section`, `_detail` and `_set_layout`
    (page and view; before: arbitrary, page scale 1e9 was accepted). Text height of `techdraw_create_annotation`
    `0.1..100` mm (before 1e-9 and 1e6). Leader points `+-1000` mm (before 1e9). The view size itself stays
    source dependent: a too large scale still fails with `drawing_not_ready` and rollback.
- **Fixed:**
  - A projection group with front direction +-X was natively undefined (`drawing_not_ready`) because the default `XDirection`
    is parallel to the view direction; only in this case the global Y axis is now set as `XDirection`, all
    other directions keep their previous layout.
  - Direction vectors (view, group, section normal) are normalised before use: a vector with amount < 1e-12
    (for example `[1e-11,1e-11,1e-11]`) was silently replaced by FreeCAD with the default direction, an amount around 1e300 delivered
    `drawing_not_ready`. Only the exact zero vector is rejected.
  - `techdraw_set_layout(rotation)` silently clamped values outside +-360 (370 -> 360); now remainder modulo 360 (370 -> 10).
  - `direction` of a detail reported the native default value instead of the direction of the base view.
  - `measure.bounding_box` (old tool, no new field): with an existing GUI triangulation `Shape.BoundBox` followed the
    coarse mesh and understated curved bodies (flange radius 30: z extent 59.88 instead of 60; rotated cylinder radius 4:
    7.94 instead of 8). Now `optimalBoundingBox(False, False)` (BRep exact), values rounded to 1e-9 mm; `x/y/z_length`
    from the rounded limits.
- **Limits/notes:** legacy `export_stl` tessellates with the default deflection (about 0.1 mm); with small radii
  (spindle r=4) the mesh misses the G criterion 0.5 % volume (about 1 %). For the G tolerances
  use `exchange_export` with `linear_deflection`/`angular_deflection`. A3: since 2026-11-18 the spindle lies at x=0..85 and passes
  completely through both jaw holes (before x=15..85, only the moving hole; test geometry, no server contract).

#### 12b-5 remainder: contract tightening documents, expressions, selection (2026-11-17, migration)

No tools added (194), Bridge 0.11.0 unchanged. User decisions 2026-11-17 (ask_user): reject formula syntax,
reject expression unit/finiteness, limit filter coordinates. The limit of the placement/vector position to 1e9 mm is
the same rule for `set_properties` (decided by the user for filters, applied here in the same way).

- **Migration (rejection of previously accepted inputs):**
  - `set_spreadsheet_cells`: a formula (`=...`) that FreeCAD would only store as text (for example `=A1 +`, `=(`) is rejected with
    `invalid_expression`; text with a leading apostrophe (`'=text`) stays possible.
  - `set_expression`: the result must be finite and, if it carries a unit, fit the unit of the target property
    (Length/Distance mm, Angle deg, Area mm^2, Volume mm^3, Speed, Acceleration, Pressure, Force; `Placement.Base.*` mm,
    `Placement.Rotation.Angle` deg; Float/Integer without unit). Unitless numbers and unitless quotients
    (`1 m / 1 mm`) stay allowed for quantity properties. Before, `Length = 5 deg`, `5 mm*3 mm`, `1/0 mm` and an mm^2 cell were accepted.
  - `list_subelements`, `select_subelement` and the filters of the selection consumers: `position`, `normal`, `axis` and `bbox` with
    an amount per component <= 1e9 (schema); before, 1e300 delivered `operation_failed (Result too large)`.
  - `set_properties` for placement and vector: `|coordinate| <= 1e9 mm` (`invalid_arguments`); before, 1e308 was accepted.
  - `set_container_members`: an object already member of another group gives `dependency_conflict`
    (before `operation_failed`), state unchanged.
- **Fixed:** a rejected expression with a wrong unit left a property with the wrong unit after rollback
  (for example Box `Length` afterwards `10 deg`) because FreeCAD does not reset the unit. The check now runs **before** binding.
- **Checked contracts without change:** capabilities/error envelope, batches (100 steps, one undo entry), save/save as/open,
  type round trips, aliases, range limits (256 cells), labels, copy/link/deletion preview, measurement/highlight/capture.

### Stage 6: PartDesign

Bridge API **0.7.0**, **139 tools**. New are `partdesign_datum`,
`partdesign_multi_transform` and `partdesign_edit_feature`; existing
PartDesign tools get the variants agreed in COVERAGE N10-N13.
Datum supports, up-to-face targets and pull directions use revision-checked
stage-4 selections and are resolved before any mutation.

Pad/Pocket support length, up to first/up to face, Pocket through all as well as
reversed, symmetric and two lengths. Revolution/Groove accept origin
or datum axes and two angles. Pipe stays a constant profile, offers
selected EdgeN paths, standard/Frenet and transformed/right/round. Hole,
Chamfer, Thickness, Draft and Pattern cover the options listed in N12/N13.
MultiTransform is an ordered chain of linear, polar and
mirrored; input lists and unknown step fields are rejected before RPC.

Feature editing is deliberately limited to released profiles and parameters,
validates the result shape and keeps the body tip. Threads stay
native Hole metadata without a modelled helix; variable multi-profile pipes and
arbitrary property editing are not part of this contract. Exact
run data and artefacts are in [memory.md](../memory.md).

#### 12b-2a contract tightening PartDesign datum/extrusion/rotation/loft/pipe (2026-11-11, migration)

No signature changed, 194 tools. User decisions of 2026-11-11 (D1-D10).
All rejections happen **before** the mutation; errors after mutation roll back through the
GUI executor (object list, tip and feature properties unchanged).

- **Fixed (datum supports):** axis on a cylindrical face/line and point on a vertex
  reported success but were natively `Invalid` (`Concentric`/`Translate` do not exist for
  line/point attachers). Now: plane/planar face `FlatFace`; axis/line
  `TwoPointLine`; axis/cylindrical face `AxisOfCurvature` on a circular rim edge of the
  face (exact cylinder axis also for partial cylinders; direction parallel, sign not
  promised; without a circular rim edge rejected); point/vertex `Vertex`. Offset in the attached
  frame. A datum that cannot be computed is rejected. Additive: `attachment`
  (`map_mode`, attached `subelements`). Support from another document: own message.
- **Migration (rejection of previously accepted inputs):**
  - D1 Pocket, Groove, Subtractive Loft (and Subtractive Pipe) require an existing
    solid in the body; FreeCAD 1.1 created material without a base.
  - D3 `angle + second_angle > 360` (before: silently wrong partial volume).
  - D4 `axis_name` must be a datum axis of the same body.
  - D5 `closed=True` requires >= 3 profiles (before silently ignored); `closed` + `ruled`
    rejected (FreeCAD 1.1 creates an invalid BRep; failed unclearly before).
  - D6 Pocket `through_all=True` with a deviating `end_condition` (before silently overridden).
  - D7 `second_length` only with `two_lengths` (Pad/Pocket; before silently ignored).
  - D8 `transition="transformed"` only for tangent continuous paths; at a kink FreeCAD
    silently swept only the first segment. Hint to `right`/`round`. Default stays `transformed`.
  - D9 duplicate `path_edges` (before volume ~0 as success).
  - D10 profiles (Pad/Pocket/Revolution/Groove/Loft/Pipe) must be Sketcher sketches in a
    PartDesign Body (before: loose PartDesign features outside any body).
- **D2 axis `N`** stays formally in the contract; it is perpendicular to the sketch plane and is
  rejected by the new tool volume check (Revolution before: success with volume 0).
- New for all eight feature types: `AddSubShape` with |V| <= 1e-6 mm^3 is rejected
  ("degenerate tool shape"); clear messages "produced no shape"/"produced invalid BRep
  geometry" instead of "failed: Valid"; an `up_to_face` target must be a face (own message).
- `path_edges` additionally accepts revision-checked edge selections of the spine; names
  must exist; spine != profile; `orientation`/`transition` pre-validated.
- Unchanged (deliberate): `up_to_face` target outside the body; Pad/Pocket without
  material change (FreeCAD semantics); datum axis on a cylindrical face only with a
  circular rim edge.
- `measure` now also returns `center_of_mass` for generic shapes (for example Pocket
  results) as the volume-weighted centroid of the solids (before the field was missing).

#### 12b-2b contract tightening PartDesign hole/dress-ups/patterns/MultiTransform/edit_feature (2026-11-12, migration)

No tools added (194), signatures additive (`plane_selection`, result fields, schema
limits). User decisions of 2026-11-12. All rejections happen **before** the mutation
or roll back object list, tip and feature properties through the GUI executor.

- **Migration (result changes):** `partdesign_thickness` `direction` was inverted
  (FreeCAD `Reversed=False` grows outwards). Now `inside` = wall inwards
  (outer size unchanged), `outside` = outwards; calls with the default `inside`
  give another result than before.
- **Migration (rejection of previously accepted inputs):**
  - Fillet/Chamfer/Thickness/Draft: `edges`/`faces` only revision-checked selections
    (schema typed, bare `EdgeN`/`FaceN` strings rejected), no duplicates, the base must
    be the tip of the body (before, a non-tip base failed natively or delivered a
    result without the later feature). A feature without volume change (for example Thickness with
    all faces open, Hole outside the body) is rejected.
  - Draft: `angle` not 0 and |angle| < 90 (0 was a silent no-op, >= 90 failed with an empty
    message); pull direction only a straight edge (FreeCAD rejects faces, before a late error);
    the neutral plane must be a planar face (`Object.FaceN` or new `plane_selection`) or a datum plane
    and no drafted face.
  - Hole: the body needs a solid; `thread_type` only `ISO`/`UTS`; `thread_pitch` only ISO
    (chooses coarse or fine thread, `M6x0.75` or `thread_size="M6x0.75"`); size/pitch
    must exist and be consistent; `diameter` and `depth` > 0 (schema).
  - Patterns: `occurrences` 2..100 (`occurrences=1000` crashed the GUI, 200 overlapping
    copies blocked it > 30 s); MultiTransform: total instances (product of the `occurrences`,
    Mirrored counts 2) <= 100, at most 16 steps.
  - MultiTransform steps: required fields per type (linear: `length`, `occurrences`; polar:
    `angle`, `occurrences`; mirrored: none) and foreign fields are rejected already in the
    schema; `direction`/`direction_name` (likewise `axis`/`plane`) exclude each other.
  - `edit_feature`: parameters foreign to the mode are rejected (`second_length` only Pad/Pocket with
    two lengths, `second_angle` only two-angle rotation, `second_size` only two-distance chamfer,
    `length` only with end condition length, `depth` only for Hole with depth); `angle`+`second_angle`
    <= 360; draft angle as above; `occurrences` integer 2..100; profiles must be distinct
    sketches of the same body.
- **Fixed:** a threaded hole silently overwrote `diameter` with the core hole of the thread size
  (M6 -> 5.0 mm); the requested bore diameter now applies. The result reports `diameter`,
  `depth`, `depth_type`, `cut_type` and for threads `thread` (`type`, `freecad_type`, `size`,
  `pitch`, `thread_diameter`).
- **Fixed:** `partdesign_draft` with `pull_selection` always failed with "Document changed"
  (the selection was only resolved after the mutation).
- **Fixed:** `edit_feature` reported success when the change made a following feature or the tip
  invalid; now rejected with rollback ("invalidated '<Feature>'"). Changing the profile
  of a Revolution/Groove kept the axis `V/H/N_Axis` of the old sketch (feature invalid);
  the axis now moves with the profile.
- **New (additive):** `partdesign_draft` `plane_selection`; `edit_feature` parameter `value`
  (Thickness wall thickness); pattern results `originals` and `occurrences`; capabilities
  `partdesign_patterns.max_occurrences/multi_transform_max_instances`, `partdesign_dressup`
  (`selections`, `base`, `draft_angle_deg`), `partdesign_hole.thread_pitch/requires_base_solid`.
  Messages name a cause when the native status is empty ("radius 25 mm may be too large ...").
- **Schema:** inputs with limits (`gt=0`, `ge=2`) keep unit and description; the
  schema decorator now adds default metadata for annotated parameters too.
- **FreeCAD semantics (unchanged, documented):** drill tip 118 degrees, `depth` is the
  cylindrical depth without the tip; threads are metadata without a helix. A positive draft angle
  narrows the cross-section of horizontal neutral planes towards +Z. Pattern copies outside the
  material are silently dropped (Pad/Pocket without material change stays accepted); a fillet with
  a radius up to the face width is valid.

### Stage 5: Sketcher

Bridge API **0.6.0**, **136 tools**, 19 new tools in
[sketcher_ops.py](../freecad_addon/freecad_ai_bridge/sketcher_ops.py).

`sketch_info` returns geometries, constraints, construction, driving/reference,
active/inactive, degrees of freedom as well as conflict, redundancy and partial redundancy IDs.
Mutations check the solver within the same GUI thread transaction frame; errors
roll back to the exact previous state and name known constraint IDs.

New are moving geometry/setting construction/deleting; setting and deleting constraint value and
mode; line length, point-point X/Y, diameter,
point on object and line angle to axis. Lengths are mm, angle constraints
degrees; existing arc/ellipse angles stay radians. Geometry points and
drawing operations use sketch-local XY.

External geometry accepts exactly one revision-checked edge from the same
document; after every mutation the selection must be queried again. Attachment
supports `PartDesign::Plane` (`ObjectXY`) or revision-checked planar
faces (`FlatFace`) with XYZ offset and X/Y/Z rotation as well as explicit detaching.
Trim and extend are limited to lines/circular arcs; FreeCAD 1.1 does not allow
`include_axes=true` for trim. Fillet applies to lines/circular arcs. Copy/clone
and mirror accept at most 100 unique local geometry indices; no
arbitrary spline edit suite or automatic repair of lost supports.

Acceptance and exact run data: [memory.md](../memory.md).

#### 12b-1 contract tightening Sketcher (2026-11-11, migration)

No signature changed, 194 tools. Changed runtime contracts:

- **Migration:** `conflicting/redundant/partially_redundant_constraint_indices` (all
  Sketcher results, `sketch_info`, solver error texts) are now **0-based** like
  `constraint_index`; until 2026-11-11 they delivered FreeCAD's 1-based numbers.
- `create_sketch` XZ/YZ deliberately stay unchanged (no migration): XZ local x=+X,
  y=-Z, normal +Y; YZ local x=-Z, y=+Y, normal +X. XY local = global. Offset along
  the respective plane normal (+Z/+Y/+X). Deviation from FreeCAD's origin planes.
- Pre-validation **before** any mutation (error without transaction, clear cause):
  finite numbers; circle/arc r>0; arc ccw with `0 < end_angle-start_angle < 2*pi`
  (before, for example 0..7 rad was silently shortened and reversed angles reinterpreted);
  ellipse `major > minor > 0`; B-spline/polygon valid [x,y] pairs, different
  successive points; line/rectangle not degenerate. Point positions per type (point 1, line
  1/2, circle/ellipse 3, arc 1/2/3, B-spline 1/2; origin = geometry -1 point 1).
  Types: horizontal/vertical/length/angle_to_axis only a local line; parallel/angle two
  lines; perpendicular line-line or line-circle/arc; equal two lines or two
  circles/arcs (ellipse pairs rejected); radius/diameter circle/arc >0; point-point
  distance >0 (0 through Coincident); tangent only curves, both or neither point_idx
  (end points 1/2), before a single point_idx was silently ignored; point_on_object
  curve or axis, not the own geometry; symmetric line or point; block/lock
  only local geometry. `set_constraint_value` only driving dimension constraints (Distance/
  Radius/Diameter >0, DistanceX/Y signed, Angle degrees); `driving` only for
  dimension constraints.
- `sketch_set_constraint_value` (since 2026-12-25, after 1.10.0): if the new value would make the sketch or a dependent object invalid,
  the call aborts with `recompute_failed`, names the affected objects and keeps the old value. Before, it reported success. Objects already invalid
  before do not block the change. Other sketch changes (geometry, new constraints, `sketch_set_constraint_mode`) do not check this.
- `sketch_trim`: the pick point must lie on the line/circle/arc (<=0.001 mm); before,
  a distant point led to "Unknown C++ exception" or a native crash. Without
  intersections FreeCAD deletes the chosen element (native, documented).
- `sketch_extend`: the increment is arc length in mm for arcs too (natively rad, now
  converted). extend/trim/fillet are now correctly undo/redo capable (native in-place
  changes of arcs were not captured in the transaction before).
- `sketch_set_attachment(support_name=datum)` now works (ObjectXY); before, FreeCAD silently
  discarded the support without a sub-element. Output `subelements` stays `[]`.
- `sketch_add_external`/`sketch_delete_external`: the external index counts all projected
  edges (before grouped by source object -> wrong index, deletion rejected).
- `sketch_info` additive: `point`, `parameter_range` (arcs, rad), `major_radius`/
  `minor_radius`/`major_axis` (ellipse), `degree`/`poles`/`periodic` (B-spline),
  `external_geometries` (index -3.., type, coordinates), `attachment.placement`.
  Constraint `value` of angles stays internally rad. Reading through `sketch_info` no longer
  invalidates emitted subelement revisions (solver flag `FullyConstrained`
  does not count as a geometry change).

### Stage 4: selection, measurement and image

Bridge API **0.5.0**, **116 tools**, nine new tools in
[geometry_ops.py](../freecad_addon/freecad_ai_bridge/geometry_ops.py).
Test evidence and acceptance state: [memory.md](../memory.md).

| Part | Tools |
| --- | --- |
| 4a | `list_subelements`, `select_subelement`, `resolve_subelement` |
| 4b | `measure_distance`, `measure_angle`, `check_interference`, `highlight_subelements`, `get_view_state`, `capture_view` |

`list_subelements(doc_name,obj_name,kind,filters,...)`: `kind` face/edge/vertex,
AND-combined filters geometry_type, position, bbox, normal, axis, radius,
area, length. Position is the geometric centroid, for a vertex the point;
bbox requires complete inclusion in min/max. Radius/area/length are
intervals with min and/or max. Global document coordinates in mm, area
mm^2, angle degrees; nested placements and App::Links considered.
Normals are oriented and defined only for planar faces; axes are
unoriented analytic axes or tangents of straight edges. Missing
features are null and match no corresponding filter.
Types: plane/cylinder/cone/sphere/torus/bspline_surface, line/circle/ellipse/
bspline_curve/bezier_curve, vertex/other. No universal radius for free
curves or ellipses, no single constant normal for curved faces.

Default tolerance 0.001 in mm or mm^2 for area intervals, angle tolerance
0.001 degrees. Non-finite values, zero direction vectors, invalid intervals
and unknown filters are rejected. `limit` 1..256, `offset` >=0;
at most 10000 subelements per query, total counts all hits. Pagination
is valid only within the same revision. `select_subelement` requires exactly
one hit: `selection_empty` or `selection_ambiguous`, no ranking heuristic.
Missing/broken shape: `invalid_geometry`; Touched/Invalid: `geometry_not_ready`.
Queries do not recompute secretly.

Every hit contains `selection={document,object,revision,subelement}`.
The revision is an opaque token with counter, created per session/document.
Native object creation/deletion/change, recompute, undo/redo conservatively
invalidate the selections of the whole document, even with equal topology
or after undo to the same geometric state. Close/reopen and reuse
of the same document/object name give old tokens no new
validity. No persistent topological naming contract and no automatic
remapping: after `stale_selection` query geometrically again. A missing
document stays `document_not_found`. Camera and GUI highlighting do not recompute.

The six existing dress-up tools Part fillet/chamfer and PartDesign
fillet/chamfer/thickness/draft additionally accept these selection objects
in edges/faces. All tokens, owners and subelement types are validated before a
following feature is created, in the same GUI call. Errors leave no
partial features behind. **Old strings/Part integers stay without revision protection**;
draft plane_name and generic property LinkSubs are still old paths too.
The eleven batch operations keep their previous selectors and allowlist.

`measure_distance` accepts whole objects `{document,object}` in the current
state or complete subelement selections. Both targets must use the same
document, otherwise `coordinate_system_mismatch`; no silent
equating of different document coordinate systems. Kernel minimum distance
between finite BReps, up to 32 nearest point pairs, total count and
truncation flag. `measure_angle` requires straight edges/planar faces:
line-line, plane-plane and line-plane; smallest unoriented angle
0..90 degrees, no rotation direction or reflex angle. Other types are rejected with
`unsupported_geometry`.

`check_interference` requires whole objects with closed solids, no
face/edge selection or mixed solid/face shapes. It returns distance
and intersection volume, not just a boolean. Default: V > 1e-6 mm^3 is interference;
otherwise distance <= 0.001 mm contact, otherwise separate. Both tolerances can be changed explicitly
and are contained in the result; `within_contact_tolerance` independently
of the interference flag. Static discrete state only, no continuous
collision, manufacturing or strength promise. Old `measure` is kept.

`highlight_subelements` validates 0..100 unique tokens before replacing
the target selection; an empty list only deletes the selection of this document. No
implicit visibility change, no document undo. An invalid selection keeps
previous highlights. `get_view_state` reads camera quaternion, selection and
up to 256 explicit objects with Visibility/ShapeColor/Transparency. Native
ShapeColor may deliver RGBA; for set_color use the first three channels.
Restore display with the existing setters. RGB requires finite
values 0..1; transparency stays clipped to 0..100 and now returns the value
actually set. This corrects the old answer at limits.

`capture_view` addresses a document independently of the active document,
64..2048 pixels per axis and seven presets isometric/front/back/top/bottom/
left/right. Fit of all visible objects, no recompute; run
`recompute_document` first if needed. selections=null keeps the highlighting, [] empties it,
otherwise validated new highlighting. Native camera presets can empty the selection;
the bridge restores it across documents before rendering.
For reliable rendering the target document is activated temporarily; afterwards
the previous active document and selection are restored. The answer
additionally contains `active_document_before` and `active_document` (active document at
call start or return); both are equal. The active document is GUI-owned
state: if the FreeCAD main window was briefly inactive (for example progress dialog when
opening/saving), Qt blocks MDI switches and later reactivates the last
remembered tab; FreeCAD then sets the active document asynchronously to its document.
A later `inspect_document(...).active` is therefore not guaranteed; tools
with an explicit `doc_name` are not affected (W2, shown on FreeCAD 1.1.4).
Camera animation
is disabled for the capture and reset afterwards, so that PNG and
the returned camera quaternion show the nominal angle instead of an intermediate state.
The camera of the other document is kept. Native saveImage outputs may hide
GUI selection highlights; check the highlight state separately with
get_view_state, no coloured PNG highlighting is promised.
Answer: ContractResponse as **JSON text plus native MCP PNG content**, no
automatic outputSchema for the mixed content list. Errors deliver only
the JSON contract text. Old screenshot/set_view/fit_view signatures unchanged;
their recompute/active document behaviour does not apply to capture_view.

Further options of `capture_view` (additive):
- `direction=[x,y,z]`: free view direction of the camera, replaces `view`; the answer says `view="custom"`.
- `section={"axis": "x"|"y"|"z", "offset": mm|null, "keep": "below"|"above"|null}`: cut at an axis plane, cut faces orange. `offset=null`
  cuts in the middle, `keep=null` keeps the side on which the cut face points to the camera. Answer `section` with `offset`, `keep`, `cut_faces`,
  `cut_area_mm2`.
- `objects=[Name, ...]`: draw only these objects (hidden ones too).
- `section`/`objects` draw shape copies in a temporary document: visibility and camera of the user stay unchanged. Only
  BRep geometry is drawn (no meshes, no FEM colours, no highlighting; `selections` therefore cannot be combined).
- `page_name`: image of a TechDraw page with frame and title block from the native SVG export; `width` applies, the height follows the paper. The
  page view is briefly opened for this. Problems of the page are warnings in the answer. No substitute check for the PDF output.

### Stage 3: documents and parameters

Bridge API **0.4.0**, **107 tools** in total. The 22 new tools use
`ContractResponse`, explicit `doc_name`/internal object names and the GUI executor.
They do not extend the eleven batch operations. New model mutations get
an own transaction, recompute and check for `Invalid` object states
before commit. Errors roll back own changes; an already broken
document structure may conservatively prevent further changes.

| Area | New tools |
| --- | --- |
| Document | `inspect_document`, `lint_document` (read only model lint, see CHANGELOG 2026-12-19), `activate_document`, `recompute_document`, `save_document_safe`, `close_document_safe` |
| Container | `create_container`, `set_container_members`, `set_body_tip` |
| Properties | `get_properties`, `set_properties` |
| Parameters | `get_expressions`, `set_expression`, `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias` |
| Structure | `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`, `delete_objects` |

`inspect_document` reads file, GUI modified, active state, pending transaction,
object states, members and tips without recompute. Activating cannot be undone.
Group/body members are replaced as a complete ordered name list
(max. 100, no duplicates/cycles); an empty list ungroups. Bodies accept
Sketcher sketches and PartDesign features; no implicit takeover from another
body. Before removing the tip move it or empty it with null. A new
tip must be a PartDesign feature of the same body. `rename_object` changes only
Label, never Name (max. 256 characters).

`get_properties` reads at most 256 selected properties with type, native
status names, writability, unit, enum choices and value. Unknown types
give `supported=false`, `writable=false`, `value=null`, no string substitute.
Released native type names are in the capabilities: Bool/Integer/Float/String,
Enumeration, Integer/FloatConstraint, Quantity and length/distance/angle/
area/volume/speed/acceleration/pressure/force, Vector, Placement,
Link/LinkSub as well as native Bool/Integer/Float/String/Vector/Placement/
Link/LinkSub lists. No arbitrary dynamic properties or methods.

`set_properties` accepts 1..100 values, lists at most 256 entries each:

- Scalars keep their JSON types; bool is no number, NaN/Infinity not allowed.
- Quantity: `{"value":2,"unit":"cm"}`; native unit conversion, output
  `{"value":20,"unit":"mm"}`. Compound base units for example `mm*s^-2`.
- Vector: `[x,y,z]` in mm; Placement: `{"position":[x,y,z],"quaternion":[x,y,z,w]}`
  in the parent system, normalised quaternion. Lists contain the same structures.
- Link: `{"document":"Doc","object":"Box"}` or null. LinkSub:
  `{"reference":{"document":"Doc","object":"Box"},"subelements":["Face1"]}`
  or null. Property links are same-document, existing and cycle free.
  Subelements are resolved currently, they are not yet revision-proof references.
- Read-only/Immutable, native constraint clamping, invalid enums/units,
  invalid references and expression-driven direct assignments are
  rejected. Group/Tip/Origin/ExpressionEngine/Label/LinkedObject are managed;
  use the dedicated tools for them. Writability metadata refers
  to property status/type; query existing expressions separately.

Expressions use native arithmetic formulas, units and same-document
object/cell/alias references, `+ - * / ^` and parentheses. No function calls,
macros, Python or cross-document formulas. Property paths support
components and indices, for example `Placement.Base.x`, `Constraints[0]`; native
target compatibility is checked when setting. null removes the expression.
Invalid references, cycles and recompute errors lead to rollback.

Spreadsheet: cells A1..ZZ99999, ranges at most 256 cells, contents at most 4096
characters. `read_spreadsheet` delivers content, evaluated scalar/quantity and
alias. `set_spreadsheet_cells` sets a map from cell to raw text; a leading
`=` is a formula, null empties. Aliases are native unique identifiers; null
removes them. Native reserved names such as `W` are rejected. The user
confirmed on 2026-09-16 for A1 `LengthParam/WidthParam/HeightParam/WallParam`
instead of `L/W/H/t`; geometry and nominal values unchanged.

Copies use recursive native copying in the same document, including
referenced parameter tables. Remaining source references cause
rollback, no supposedly independent copy. An App::Link itself is not accepted as
an independent copy; copy its source. Links are local or
external; for external links **both documents must be saved beforehand**.
Save/keep source files separately, recompute affected external documents explicitly.
No distributed undo/rollback contract. Assembly joints follow later.

`get_dependencies` delivers OutList/InList and transitive following objects.
`preview_delete` extends root objects by dependents and container ownership
(members/Origin/OriginFeatures). The preview changes nothing and simulates
no geometry. `delete_objects` requires exactly this current complete
set as `confirmed_objects`; a changed set or external dependents lead
to rejection. Native side deletions are checked against the set before commit.
**Migration:** the old `delete_object` keeps signature/result but now
rejects referenced targets or targets with own sub-objects. For these
cases use preview plus confirmed set deletion.

Safe files: `save_document_safe` requires an absolute .FCStd path or
an already saved document. Every existing file, also with a normal
save, requires `overwrite=true`. Directory targets, missing parent directories
and paths used by another open document are rejected. After success
GUI modified is reset. On a write error: `file_write_failed`,
`state=unknown`, possible artefact path in the message; **no file rollback**.
`close_document_safe` refuses unsaved changes without
`discard_changes=true` and refuses open external dependents even with discard.
Foreign pending transactions stay protected. Old save/close keep their
signatures and their unprotected old behaviour; new workflows migrate to
the `_safe` tools. Structured export protection is implemented in stage 11 through exchange_export; legacy exports stay unchanged.

New error codes: `recompute_failed`, `file_exists`, `file_write_failed`,
`unsaved_changes`, `property_not_found`, `property_read_only`,
`unsupported_property`, `invalid_enum`, `invalid_unit`, `invalid_reference`,
`expression_driven`, `invalid_expression`, `invalid_alias`, `dependency_cycle`,
`confirmation_required`; existing reference/transaction errors stay.

Installation: update the new `document_ops.py` together with all bridge files
and restart the MCP server; no automatic change of the
user session. Workspace acceptance: `tests/mcp_smoke.py --stage3-only`, two
independent runs with JSON transcripts/FCStd/STEP/STL in the printed TEMP path.
The parameter part of A1 uses Part box/cut here; the fully determined
Sketcher/PartDesign reference task stays reserved for stages 5/6/8.

### Historical migration stage 2

82 old tools keep names, signatures, optional document defaults and
result shapes; three tools are added (85 in total). Existing callers
need not switch at the same time for the migration. New workflows
pass explicit document names and use the returned internal names.
New contract answers apply to the three new tools; old tools keep
their text/image answers. Additive bridge errors are classified the same in both paths,
the old MCP text path stays deliberately compatible.

Bridge API `0.3.0` denotes this protocol, not the distribution version
of the MCP server (then `0.1.0`). Host package version and Bridge API are reported
separately. MCP SDK `mcp[cli]>=2.3.0,<3` (W3, tested with 2.3.0; SDK 1.x is no longer supported:
`MCPServer` from `mcp.server.mcpserver`; tool handlers run in worker threads in SDK 2.x, the host serialises them as with 1.x;
exception texts are passed on as `ToolError`); after an update refresh the dependencies
with `pip install -e .`.
Addon files including `contracts.py`, `batch.py`, `transactions.py` must be updated
and loaded together; then restart the MCP server so that the tool list is renewed.
An old bridge stays usable for old tools but does not offer the new
operations. No automatic installing/reloading/restarting of the
user session. Workspace test instance: [start_bridge.FCMacro](../tests/start_bridge.FCMacro).

Capabilities report `atomic_batch`, `multi_document_batch`,
`mutation_preview` and `consistent_transactions` as `true` for the described
scope. The variant list denotes implemented bridge options,
no blanket native API guarantee for other FreeCAD versions.
`raw_python_enabled=true` honestly described the old path still present then;
the switch to normal mode was stage 12. CAM is not enabled; BIM and FEM only as opt-in toolsets.

BIM (stage 14, opt-in): the `bim_*` tools appear only with `FREECAD_MCP_TOOLSETS=all,bim`
(default then 194 tools, since BOM 200). Coordinates are document-global in mm; levels group and carry
the elevation. Limits: non-convex spaces are solid snapshots (with warning), L/spiral stairs
are natively missing, schedules have no IFC property columns, `bim_create_section_view` renders only in
the GUI session. IFC (14d): `bim_export_ifc` writes IFC4 (staged, atomic, no-clobber) and reads the file back with
IfcOpenShell (hierarchy, types, volume against the model, `verified`); `bim_inspect_ifc` needs no document
(`invalid_ifc` for a broken file); `bim_import_ifc` uses NativeIFC (the legacy importer is broken on 1.1.4) and delivers
a geometric IFC project object without editable Arch objects, materials or properties (loss list in the result).
Only IFC4 promised. Matrix and acceptance: [BIM.md](BIM.md).

FEM (stage 15b-15e, opt-in): the `fem_*` tools (`fem_create_analysis`, `fem_set_material`, `fem_add_constraint`, `fem_edit_constraint`,
`fem_inspect`, `fem_create_mesh`, `fem_mesh_info`, `fem_check`, `fem_solve`, `fem_solve_status`, `fem_cancel_solve`, `fem_get_results`, `fem_show_results`) appear only with `FREECAD_MCP_TOOLSETS=all,fem` (default then 194 tools; `all,fem` 206, `all,bim,fem` 229; since BOM 200/212/235).
Units: mm, N, MPa, kg/m^3, m/s^2; sizes always carry a unit (a bare FreeCAD `Force` number would be mN). Faces and
force directions are revision-checked selections (`stale_selection` after every document change); without a direction a force acts
along the face normal (warning). An analysis has one solver (CalculiX, static), one material and any number of
constraints (at most 64, one self-weight load); deleting a constraint through `preview_delete`/`delete_objects`. Mesh (15c): `fem_create_mesh` runs Gmsh as an external process in a private temp directory (removed afterwards), tetrahedra only
(1st/2nd order), one mesh per analysis (calling again updates), rejection before the start at an estimated more than 500,000 elements
(`limit_exceeded`), abort after 600 s (`timeout`), Gmsh errors as `operation_failed`; the call blocks the GUI thread and may exceed the
GUI wait limit (`FREECAD_MCP_GUI_TIMEOUT_SECONDS`, default 30 s). `fem_mesh_info` (`mesh_missing` without a mesh) reports nodes,
elements, volume against shape volume and edge ratio. Solver (15d): `fem_check` is read only and delivers a problem list (`mesh_missing`, `material_missing`, `no_fixed_constraint`, `no_load`, `empty_reference`, ...).
`fem_solve` writes the ccx deck into a private temp directory and starts ccx **without blocking** (job ID, process-local; lost when FreeCAD restarts: `unknown`).
Errors before the start: `precondition_failed` (same causes as `fem_check`), `job_running` (a job already runs for this analysis; query instead of restarting),
`job_capacity` (at most 2 at once). `fem_solve_status` evaluates the end once (ccx `*ERROR`, exit code, missing `.frd` -> `solver_failed` with a hint to singularity,
watchdog 600 s -> `timeout`) and on success loads the result object into the analysis (own transaction, undo removes it; previous results are only then replaced;
a failed run leaves them unchanged). `fem_cancel_solve` ends ccx and removes the temp directory; for finished or unknown jobs only a message.
`fem_show_results` (15f, 2026-12-27): PNG of the last result (`field` = `von_mises` or `displacement`, `deformation_scale` null = largest displacement as 5 % of the diagonal, 0 = undeformed,
camera presets as `capture_view`). Colours blue (minimum), green (middle), red (maximum); `data.legend` names the three values. GUI only: no recompute, no undo entry. Without `keep_visible` visibility
and deformation are reset; the hidden result mesh keeps the node colours (FreeCAD 1.1.4 crashes when removing them with an empty list).

`fem_get_results`: largest displacement (mm) and von Mises stress (MPa) with node and location, reaction forces per fixed set, sum and applied force; `stale=true` if
material, constraints or mesh were changed since the run; without a result `results_missing`. Every answer carries the note "Solver observation, not a strength approval".
`bridge_api_version` stays 0.11.0: purely additive, opt-in, default contract unchanged. Matrix: [FEM.md](FEM.md).

## Properties and bill of materials (M1/M2, 2026-12-08)

Six additive default tools (194 -> 200): `add_properties`, `remove_properties`, `set_properties_bulk` (toolset `core`), `assembly_create_bom`,
`assembly_get_bom`, `assembly_export_bom` (toolset `assembly`); in addition three opt-in tools in the toolset `procurement` (see below). `bridge_api_version` stays **0.11.0** (no bump, precedent BIM/FEM),
no previously accepted input is rejected. Idea, input checks and basic code of `add_properties`/`create_bom`/`export_bom`
come from PR 3 by calebcsimmons; the implementation here is a rebuild (matrix, criteria and decisions: [BOM.md](BOM.md)).

- `add_properties(doc_name, obj_name, properties?, preset?)`: 1..32 definitions `{name, type, group="Custom", doc, choices}` with `type` in
  `string|bool|integer|float|enumeration` (float without unit). Set values afterwards with `set_properties` (an enumeration starts with the first
  choice). `preset="procurement"` creates in the group `Procurement` PartNumber, Manufacturer, Description, Material, Supplier, SupplierURL,
  UnitCost (float), Currency, DatasheetURL and ProcurementStatus (Draft/Proposed/Approved/Ordered/Received); existing names are
  skipped and reported in `skipped`/`warnings` (for example `App::Part` already has `Material`). An own definition wins against the preset.
  Atomic (validation before any change, rollback on error, one undo unit). Errors: `property_exists` (also for built-in names),
  `invalid_arguments` (name, type, managed names, duplicates, choice values, group/doc length, unknown fields), `recompute_failed`.
- `remove_properties(doc_name, obj_name, names)`: 1..32 unique names; only dynamic properties of the five types, not read only,
  not bound to an expression. Built-in, managed and other dynamic types (for example links): `property_not_removable`; unknown:
  `property_not_found`; expression: `expression_driven`. All or nothing; undo restores property and value. Limit: a property of one of these
  five types created dynamically by a workbench cannot be distinguished from an own one and is therefore removable.
- `assembly_create_bom(doc_name, name="BillOfMaterials", columns?, assembly_name?, detail_parts, detail_sub_assemblies, only_parts)`:
  native `Assembly::BomObject` (under the `BomGroup` of the assembly, otherwise document root). `columns` 1..64 unique names;
  default Index, Name, Quantity plus `.PartNumber`, `.Manufacturer`, `.Description`, `.Material`, `.Supplier`, `.SupplierURL`, `.UnitCost`, `.Currency`,
  `.DatasheetURL`, `.ProcurementStatus`; a name with `.` reads this property of the part. One undo unit.
- **Snapshot rule (finding FreeCAD 1.1.4):** the BOM does not update itself after model changes (not even after `recompute_document`);
  only `touch` plus recompute of the BOM object rewrites the cells. `assembly_get_bom` and `assembly_export_bom` therefore have `refresh`
  (default `true`): updates only this object (`touch`, `recompute([bom])`; other touched objects are not recomputed) as **derived data outside
  the undo history** (an undo of the refresh transaction left the BOM empty, hence no transaction); an undo of a model change does not reset the BOM,
  refresh again. `refresh=false` reads the stored state (warning) without changing the document. With a foreign open
  transaction: `transaction_conflict` (both modes for `export`, for `get` only with `refresh=true`).
- `assembly_get_bom(doc_name, bom_name, refresh=true, offset=0, limit=200)`: `columns` (header), `rows` in pages (texts, integers,
  floating point numbers; Index is text), `total_rows`, `has_more`. The native cells are read (no TSV detour, which changes quotes/line breaks);
  at most 5000 rows (`limit_exceeded`). Not an `Assembly::BomObject`: `invalid_arguments`.
- `assembly_export_bom(doc_name, bom_name, path, overwrite=false, refresh=true, delimiter=comma|semicolon|tab, encoding=utf-8|utf-8-sig)`: CSV per RFC 4180
  (quotes for delimiter, quote and line break), absolute path `.csv`, existing target folder, no-clobber without `overwrite`
  (`file_exists`), staged atomic publication (`os.link`/`os.replace`, no partial file), `empty_bom`, `file_write_failed` (state `unknown`).
  Warning for cells starting with `=`, `+` or `@` (spreadsheet programs could read them as a formula). File output cannot be undone.
- `set_properties_bulk(doc_name, items)`: 1..100 entries `{obj_name, values}` (obj_name unique, at most 500 values in total), every entry is validated completely as with
  `set_properties` before anything is set; an error leaves all objects unchanged; one recompute, one undo unit; result `objects` (per object as
  `get_properties`) and `references`.
- `assembly_export_bom(..., format=csv|json)`: `json` writes `{columns, rows:[{column: value}]}` (ending `.json`, `delimiter` ignored); ending and format must match.
- Toolset `procurement` (opt-in, `FREECAD_MCP_TOOLSETS=all,procurement` = 203 tools): evaluates the rows of a BOM (functions in `assembly_ops`), no price, procurement or strength promise.
  `procurement_check_bom(doc_name, bom_name, required=[PartNumber, Material], refresh, missing_markers)`: findings `column_missing`, `missing_value`, `duplicate_part_number`, `invalid_quantity`,
  `empty_entry`; nothing is repaired. If a part lacks the property entirely, FreeCAD enters a localised placeholder ("N/A", German "Keine Angaben"); both count as missing,
  further texts through `missing_markers`. `procurement_summarize_bom(..., value_columns=[.UnitCost], group_by?)`: sum quantity x value per column and group (for example `.Currency`), without currency
  or unit conversion; empty/non-numeric values are skipped and listed; `column_missing`. **Deviation from proposal M09:** no mass from density x volume (the BOM knows only names,
  no objects); a mass results from a numeric column (own float property `Mass`, column `.Mass`). `procurement_bom_to_spreadsheet(..., sheet_name="BOMSheet", overwrite, refresh)`: static
  copy into a `Spreadsheet::Sheet` (header, at most 20000 cells), text stays text; one undo step; `object_exists`; `overwrite` replaces the object (undo restores it; a sheet emptied
  in place would stay empty after undo), rejected when there are references to the sheet (`dependency_conflict`). The native BOM evaluates property text starting with `=` as a formula (value 2 for `=1+1`); the copy mirrors the BOM.
- **Subassemblies:** `assembly_add_component` with an assembly as source works now (fix: set `LinkTransform` only if present); `Assembly::AssemblyLink` counts as a component in `inspect_assembly`,
  `check_collisions` (reports `invalid_geometry` without a resolved shape) and the component checks. In the BOM the subassembly appears as its own row (index 4) with its parts below (4.1, ...).
- Executor: `get_bom`/`export_bom`/`check_bom`/`summarize_bom`/`bom_to_spreadsheet` run without an outer document transaction (`bom_to_spreadsheet` opens its own); `create_bom`, `add/remove_properties` and `set_properties_bulk` mutate with rollback.
- Limits: the BOM is a snapshot; mass, cost and checks (M07-M10) do not exist in the default (opt-in `procurement`, only on order); quantities are counted by the native Assembly module.
  Not implemented then: XLSX (new dependency). M11 (TechDraw parts list): table since M4a (2026-12-15, `techdraw_create_bom_table`, default 201 tools), balloons since M4b (2026-12-15, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, default 203 tools); details in [BOM.md](BOM.md).

## Document locks (A2, 2026-12-20, opt-in)

- **Activation:** addon environment `FREECAD_MCP_LOCKS=1` (otherwise behaviour unchanged; `get_capabilities.document_locks.enabled`). Toolset `coordination`
  (`FREECAD_MCP_TOOLSETS=all,coordination`, default stayed 214 tools, with the toolset 218): `claim_document(doc_name, ttl_seconds=900)`, `release_document(doc_name)`,
  `get_document_locks()`, since A4 `get_activity_log(limit, agent)`.
- **Identity:** the MCP server sends the HTTP header `X-FreeCAD-MCP-Agent` with `FREECAD_MCP_AGENT_ID` (`[A-Za-z0-9_.-]{1,64}`, otherwise
  a random `agent-<12 hex>` per process; an invalid ID = start error) with every XML-RPC call. The bridge reads the header on the RPC thread (signatures of `execute_function`/`start_job`
  unchanged). If it is missing or invalid, the agent counts as `anonymous`; it can claim nothing (`agent_unidentified`) but is locked out like any foreign agent.
- **Classification** (`locks.py`): `READ_OPERATIONS` (always allowed), `SESSION_OPERATIONS` (`create_document`, `open_document`, `activate_document`, `set_view`, `fit_all`; always allowed),
  everything else is a write access to `doc_name` (for `save_document`/`close_document` to `name`; for `execute_batch` to the `doc_name` of all steps; a preview is read only).
  A host test enforces that every operation of the bridge modules is classified like this and every writing one has a `doc_name`; a renamed function does not silently fall to "writing".
- **Enforcement:** before queueing on the RPC thread (`execute_function`, `start_job`). Foreign write access to a claimed document: error `document_locked`,
  `references=[{"document"}]`, `diagnostics={document, owner, since, expires_at}` (ISO-8601 UTC), model unchanged (nothing ran; `state` stays the default `unknown`). Unclaimed documents are free.
- **Tools:** `claim_document` (ttl 1..14400 s, repeated = extend, `extended`), `release_document` (`released` false if free; a foreign lock = `document_locked`),
  `get_document_locks` (`locks[]`). Without the switch `locks_disabled`; invalid values `invalid_arguments`.
- **Expiry/loss:** time expiry only (default 900 s, max. 4 h), no heartbeat; a FreeCAD restart deletes all locks; closing a document does not release its lock (expiry).
- **`document_required`:** since 2.0 every write access names its document; a call without a document is always rejected, with or without a foreign lock.
- **Activity log (A4, toolset `coordination`):** `get_activity_log(limit=50 (1..500), agent?)` -> `{entries[], held, matching, max_entries, dropped}`; entry `{seq, time (ISO UTC), agent, operation "module.function", documents[], status "ok"|<error code>|"queued", job_id?}`, oldest first. Only changing calls (not read/session), a ring of 500 in the memory of the FreeCAD process, no arguments stored, rejected calls (`document_locked`, `document_required`) appear too. Active independently of `FREECAD_MCP_LOCKS`. Job records (`get_job`) contain `submitted_by`; `document_locked` errors `diagnostics.requested_by`. The agent ID is a label, not a proof (A3 would deliver authentication).
- **Limits:** per document, not per object/body; protection against accidents, no security (the agent ID is a label; the developer path `execute` is not covered; A3 would deliver authentication).
  Active document/selection stay shared state. Not checked: more than two agents, locks across user accounts.

## Bridge token (A3, 2026-12-20, opt-in)

- **Activation:** environment variable `FREECAD_MCP_TOKEN` in FreeCAD (addon) and in the MCP server (same value; 16..512 printable characters without spaces). Not set/empty = no authentication (default unchanged).
- **Protocol:** the MCP server sends `Authorization: Bearer <token>` with every XML-RPC call. The bridge checks in `do_POST` **before** processing (`auth.reject_unauthorized`, `hmac.compare_digest`) and otherwise answers
  with HTTP 401 (`WWW-Authenticate: Bearer`, empty body; the request body is read up to 1 MiB and discarded). Applies to all methods including `ping`.
- **Failure pictures:** `connect` reports "Failed to connect ...: the bridge requires a token: set the same FREECAD_MCP_TOKEN ..."; other tools `ConnectionError` with the same hint. A faulty token (too short/long, spaces, control characters)
  is a start error of the bridge (`start_server`, console) or a clear error in the MCP server (`FREECAD_MCP_TOKEN must be 16..512 printable characters without spaces`), never a silent fallback to "open".
- **Secrecy:** the token appears in no log, no error message, no tool result; `get_capabilities.authentication = {token_required, scheme: "Bearer", transport: "plain HTTP on loopback"}` only says whether one is required.
- **Limits:** no TLS (HTTP on loopback), no protection against a process of the same user (reads the environment); no token change during operation (restart both sides); one bridge, one token (all agents share it; agent IDs from A2/A4 stay labels).
  Loopback binding and the `execute_python` lock stay regardless.

Check criteria: [ACCEPTANCE.md](archive/ACCEPTANCE.md). The current acceptance state and
reproducible test commands are in [memory.md](../memory.md).

## Mass properties, exploded view, parameter study (2026-12-15)

- `get_mass_properties(doc_name, obj_names[1..50], density_kg_m3?, densities?, combine=true)`: closed solids only; units mm, mm^2, mm^3, kg, kg*mm^2 (tensor about the centroid), density in kg/m^3 (0 < d <= 30000). `total` with several objects (mass/centroid/tensor only with a density for all). Errors: `object_not_found`, `unsupported_geometry`, `invalid_geometry`, `invalid_arguments`.
- `assembly_create_exploded_view(doc_name, assembly_name, mode=radial|axis|manual, factor, distance, axis, offsets, name)`: creates a `Part::Feature` with properties `MCPExploded*`; `offsets_mm` per component in the result; `assembly_update_exploded_view` recomputes with the stored parameters (`moved`, `removed_components`). Errors: `empty_assembly`, `invalid_reference`, `invalid_arguments`, `drawing_reference_lost`.
- `run_parameter_study(doc_name, parameters[1..8], outputs[1..24], mode=grid|zip, max_runs<=200, apply_run?)`: runs `runs[].values/results/error`, `baseline`, `restored`, `applied`. A failing run does not abort the study. Errors: `limit_exceeded`, `property_not_found`, `invalid_alias`, `transaction_conflict`, `invalid_arguments`.
- `run_parameter_study` outputs `mass_kg` (`density_kg_m3`) and `interference_volume_mm3` (`other_object`).
- `manage_configurations(doc_name, action=list|save|apply|delete|export|import_table, name?, values?, suppressed?, overwrite?, path?, directory?, format?, obj_names?, step_schema?)`: values are addressed as `Object.parameter`; stored in the document object `MCP_Parameters`; `apply` is one undo step with rollback. Errors include `configuration_not_found`, `configuration_exists`, `range_violation`, `expression_driven`, `file_exists`.
- `manage_parameters(doc_name, action=list|promote|set_range|check_ranges, items?, ranges?, varset?)`: ranges apply to numeric VarSet variables and are enforced by `edit_varset` and configuration apply/export only.
- `get_skill(name?)`: without `name` the list of skills with descriptions, else the text. No FreeCAD access.

## Surface, ShapeBinder (2026-12-16)

- `part_surface(kind=filling|geom_fill|sections|extend, sources, fill_type=Stretched, extend_ratio, name)`: `sources` = `[{obj_name, edges}]` or `[{obj_name, faces}]` (extend, exactly one face); `extend_ratio` is the share of the face size per side. Result as the other Part tools plus `area`, `kind`. Errors as `ValueError` (edge/face not present, duplicate, wrong number, recompute failed; then without leftover object).
- `partdesign_shapebinder(body_name, sources=[{obj_name, subelements?}], bind_mode, fuse, make_face, refine, name)`: sources outside the body; the binder does not become the tip. Result: `faces`, `edges`, `bounding_box`.
- MCP prompts `freecad_workflow(topic)`, `review_model(doc_name, obj_name)`; resources `freecad://guide/workflows`, `.../errors`, `.../toolsets`.


## Tool annotations, VarSet, report view, 3MF/IGES (2026-12-22)

- **MCP annotations:** every tool carries `title`, `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`. Derived
  centrally in `src/freecad_mcp/annotations.py` and set at registration in `SchemaMCP.tool`; names, schemas and defaults
  stay unchanged. Rules: read only = explicit list `READ_ONLY_TOOLS`; destructive (only for tools that are not read only) = delete,
  remove, close document, undo/redo, free code, batch (can delete), save/export, as well as every tool with a parameter
  `overwrite` or `discard_changes`; idempotent = read only, `set_*` and some state changes; `openWorldHint` only `execute_python`.
  The hints are information for the client, no enforcement.
- **VarSet** (`App::VarSet`, FreeCAD 1.1, toolset `core`): `create_varset(doc_name, name="Variables", variables)`, `edit_varset(doc_name,
  varset_name, add, set_values, remove)`, `inspect_varset(doc_name, varset_name?)`. Variable types: string, bool, integer, float,
  enumeration, length (mm), angle (deg), area (mm^2), volume (mm^3); quantity values as a number in the base unit or with `unit`
  (`{"value": 1, "unit": "in"}`). `edit_varset` validates everything before the first change and runs add, set_values, remove in one
  undo step. Errors: `object_exists`, `property_exists`, `property_not_found`, `invalid_unit`, `invalid_enum`,
  `expression_driven` (the variable has an expression itself), `dependency_conflict` (the variable is used by expressions, removal
  rejected), `invalid_arguments`, `recompute_failed`. Object properties are bound with `set_expression`
  (`Variables.Width * 2`); `inspect_varset` lists per variable the using expressions (`used_by`, up to 64). Before,
  `add_properties`/`remove_properties` were enough only for text/number/bool/enum without unit.
- **`get_console_log`** (toolset `core`, read only): end of the FreeCAD report view through the GUI executor (no own path past the
  executor: Qt access only in the GUI thread). Parameters `max_entries` (1..500), `level` (all|error|warning|info), `since_cursor`,
  `since_time` (HH:MM:SS, same day only), `contains`. An entry is a timestamped message with following lines (traceback).
  The report view stores no level: `level` is derived from the text (`level_source: text_heuristic`); debug log lines
  are missing. Text per entry up to 2000 characters, about 24000 in total. `next_cursor` for incremental reading, `cursor_reset` after the
  view was cleared. Errors: `console_unavailable` (no GUI/no report view), `invalid_arguments`. Nothing is executed or typed.
- **3MF and IGES** in `exchange_export`/`exchange_import`: `options.format` `3mf` (optional `linear_deflection`, `angular_deflection`
  as STL/OBJ, all selected objects as one triangle mesh in mm) and `iges` (native, mm, ending `.iges`/`.igs`). Same file rules as
  the other formats (absolute path, ending must match, `file_exists` without `overwrite`, atomic publication). IGES export
  checks the mm unit in the file header; IGES import reads through `Part.read` and sews loose faces into a solid if they form a
  closed shell (otherwise open faces with a warning). Colours, structure and names are not kept. If the
  3MF or IGES writer is missing in the FreeCAD build, `unsupported_feature` follows. Tested on 1.1.4 and 26.3.0.

## Wedge, Helix, ShapeString and document comparison (2026-12-22)

- **`part_wedge`** (toolset `part`): `Part::Wedge` with the base rectangle at `y_min` (`x_min..x_max`, `z_min..z_max`) and the top rectangle at `y_max`
  (`x2_min..x2_max`, `z2_min..z2_max`), all ten values required (mm, amount <= 1e6), plus offset `x`, `y`, `z`. Valid: `x_min < x_max`,
  `y_min < y_max`, `z_min < z_max`, `x2_min <= x2_max`, `z2_min <= z2_max` (equality gives a ridge or tip). Result as the
  other primitives plus `bounding_box_mm {min, max}`. Volume: `V = h/6 * (A1 + 4*Am + A2)` with `h = y_max - y_min`,
  `Am = ((dx1+dx2)/2) * ((dz1+dz2)/2)`. Violation: `ValueError` (tool error, nothing created).
- **`part_helix`** (toolset `part`): `Part::Helix` as a wire around +Z from `(x, y, z)`; `pitch`, `height`, `radius` > 0 (mm), `angle` (cone half angle,
  -80..80 degrees, 0 = cylindrical), `left_handed` (bool), `height / pitch <= 1000` turns; a negative angle must not bring the radius to 0
  or below over the height. Result: object data, `length`, `turns`, `bounding_box_mm`; no volume. Length for angle 0:
  `height/pitch * sqrt((2*pi*radius)^2 + pitch^2)`.
- **`part_shapestring`** (toolset `part`): Draft ShapeString as a compound of planar faces in the XY plane from `(x, y, z)`; `text` 1..200 characters, one line
  (no control characters), `height` (capital height, mm, <= 100000), `tracking` (mm). **Font:** `font_file` null = the osifont shipped with FreeCAD
  (`<resource folder>/Mod/TechDraw/Resources/fonts/osifont-lgpl3fe.ttf`, fixed path, no search); otherwise only an
  absolute path named by the user of an existing regular file ending `.ttf`, `.otf` or `.ttc`, not empty, at most 64 MiB, with a
  TrueType/OpenType signature. Errors `invalid_arguments` (path missing/relative/wrong ending/not a font), `unsupported_feature` (shipped font
  missing in the build), `operation_failed` (no outlines; the created object is removed again). Draft fixes the internal name
  (`ShapeString`, `ShapeString001`, ...): `name` becomes the label, the returned value `name` is the reference. Result: object data, `area`,
  `bounding_box_mm`, `font_file`, `bundled_font`.
- **`part_extrude`** additionally takes a compound consisting only of faces (ShapeString lettering) and extrudes it face by face; all
  other inputs unchanged (wire/face, otherwise `must be one of: Face, Wire`).
- **`compare_document_state(doc_name, path, object_names?, relative_tolerance=1e-6, length_tolerance_mm=1e-4, density_kg_m3?, limit=200)`**
  (toolset `core`, read only, decision: own tool instead of extending `lint_document` because input (file) and output (before/after) differ
  and `lint_document` needs no file). `path`: absolute, ending `.FCStd`, existing non-empty regular file <= 512 MiB; it is read as a ZIP archive
  (`Document.xml` <= 64 MiB, every BRep part <= 256 MiB, together <= 1 GiB, <= 5000 objects), **never opened as a document**, nothing is
  written, the open document is neither recomputed nor changed. Compared per object name: type, shape type, volume (solids only), area,
  optionally `mass_kg` (volume times density), bounding box and centroid (exact geometry, not tessellation), number of solids/faces/edges, plus
  objects only in the file (`object_missing`) or only in the document (`object_added`). Tolerance: `|a-b| <= max(1e-9, relative_tolerance * max(|a|,|b|))` for
  volume, area, mass; absolute `length_tolerance_mm` per coordinate for bounding box and centroid; counts exact. Result: `matches`,
  `summary {compared, equal, different, only_in_file, only_in_document, not_comparable, differences}`, `differences[]` (`object`, `kind`, `stored`,
  `current`, `delta`, `tolerance`), `objects[]` (status and figures, differing ones first), `touched_objects` (changed, not yet recomputed
  objects whose shapes may be stale), `truncated` (lists cut to `limit`, counters complete). Errors: `document_not_found`,
  `object_not_found`, `invalid_arguments` (path, archive, tolerances). With `object_names` only these objects are compared. No proof of
  strength or manufacturing accuracy.

## Sketch profiles and bound dimensions (2026-12-24)

- `sketch_add_profile(doc_name, sketch_name, name, profile, construction=false) -> ContractResponse` (toolset `sketch`): a fully
  determined profile in an existing sketch, named dimensions `<name>_<dimension>`, number or `{"expression": ...}`. Kinds, fields, errors and
  return: [SKETCH_PROFILES.md](SKETCH_PROFILES.md).
- `sketch_info`: per constraint additionally `name` (`null` without a name).
- `execute_batch`/`start_batch_job`: twelfth operation `sketch_add_profile`; profiles are checked before the first change (`invalid_batch`).
- **Migration:** `sketch_set_constraint_value` rejects dimensions with an expression with `expression_driven`. Before, the value was accepted and replaced by the
  expression at the next recompute. Callers change the variable or release the binding first (`set_expression` with `null`).

## Sketch and PartDesign in batches, bindings after undo/redo (2026-12-24)

- `execute_batch`/`start_batch_job`: seven more operations `partdesign_body`, `create_sketch`, `partdesign_pad`, `_pocket`, `_revolution`, `_groove`,
  `_hole` (19 together). `body_name` and `sketch_name` take `{"$ref": id}`; the kind of the target step is checked beforehand. Face and
  edge selections (`*_selection`) are rejected by the pre-check with `invalid_batch`. Contract: [BATCH_MODELING.md](BATCH_MODELING.md).
- Q2: eight more operations (27 together): `create_varset`, `partdesign_datum`, `_linear_pattern`, `_polar_pattern`, `_mirrored`, `_multi_transform`, `_loft`,
  `_subtractive_loft`. `$ref` also applies to `feature_name`, `axis_name`, `direction_name`, `plane_name` and per entry in `feature_names`, `sketch_names` and `transformations`.
- `undo`, `redo` and the rollback of a bridge transaction set expressions of restored objects again; `undo`/`redo` report them additionally in
  `rebound_expressions`. The buttons in FreeCAD itself are not covered.

## Faces of the own body (2026-12-24)

- Affected: `sketch_set_attachment`, `partdesign_datum` and `up_to_face` of `partdesign_pad`/`partdesign_pocket`. A selection on the **own** body is redirected to the same
  sub-element of the tip; the result additionally names `redirected_support: {"from": Body, "to": Tip}`. Reason: the body depends on the new element, the
  dependency cycle computes correctly in FreeCAD only by chance. Existing calls stay valid.
- Type and position of both sub-elements are compared; on deviation or a missing tip `invalid_reference`.
- **Migration:** `sketch_set_attachment` rejects a face whose feature was created from this sketch (`dependency_conflict`); before, a cycle was created.

## Edge filter for fillet and chamfer (2026-12-24)

- `partdesign_fillet`/`partdesign_chamfer`: exactly one of `edges` and `edge_filter` (`{"filters": {...}, "expected_count": n}`). `edges` is no longer required in the schema,
  existing calls still apply; the result additionally names `selected_edges`. Wrong number: `selection_count_mismatch` with the list of hits, no change.
- `list_subelements`/`select_subelement`: for `kind="edge"` additionally `convexity` (`convex`/`concave`) and `on_face` (face filter, exactly one face).
- On FreeCAD 1.x the base is recomputed before fillet/chamfer until the internal edge names are stable. Contract: [EDGE_FILTER.md](EDGE_FILTER.md).
- K2: `part_fillet`/`part_chamfer` also take `edge_filter` (result additionally `selected_edges`). `execute_batch`/`start_batch_job` know `partdesign_fillet` and
  `partdesign_chamfer` (only with `edge_filter`), 29 operations together without BIM.

## Volume change and outer dimensions in PartDesign results (2026-12-25)

Additive, no migration. Applies to all PartDesign features (Pad, Pocket, Revolution, Groove, Loft, Pipe, Hole, Fillet, Chamfer, Thickness, Draft, patterns,
MultiTransform, `partdesign_edit_feature`), also as a step in `execute_batch`/`start_batch_job`. Not for `partdesign_body`, datum elements, ShapeBinder and Part tools.

- `volume_change` (mm^3): volume of the feature minus volume of its base (`BaseFeature`); for the first feature the whole volume. Removal is negative, 0 means: the
  feature changed nothing (for example a pocket beside the part; still success). For `edit_feature` the contribution of the edited feature, not the difference to before.
- `bounding_box` (`{"min": [x, y, z], "max": [x, y, z]}`, mm): exact BRep limits of the body after this feature, in body coordinates.

## Toolset `basic` and note with a reduced tool list (2026-12-25)

Additive, default unchanged (all 219 tools then, no instructions).

- `FREECAD_MCP_TOOLSETS=basic`: 44 selected tools then (`schema.BASIC_TOOLS`); `core` is not added automatically. Further sets are added (`basic,sketch`);
  with `all`, `basic` has no effect. `execute_batch` keeps all batch operations, those of Part too.
- Applies to every selection that leaves out default tools: the MCP instructions name the missing sets with purpose, the setting and that the AI cannot load them
  itself; `get_capabilities.host_toolsets` and `freecad://guide/toolsets` add `notice` and `not_loaded` (`{set: {hidden_tools, purpose}}`).

## Version 2.0 (2026-12-26): moving from 1.x

- `doc_name` is required; `save_document`/`close_document` name the parameter `doc_name` (over RPC still `name`). The SDK silently ignores unknown arguments.
- All tools return the envelope above; `list_objects` in `data.objects`, `screenshot` with `width`, `height`, `format` and the image as a second block.
- Bridge API 1.0.0. A 1.x host with a new addon can keep working if it passes `doc_name`; `get_capabilities` reports `mismatch`.
- The warning `deprecation_warning` and `get_capabilities.deprecations` from 1.x no longer exist.

## BIM: fence and specialist components (2026-12-27, B16/B19)

`bim_create_specialist` (toolset `bim`, also as a batch operation): `kind` = `fence` (`section_name`, `post_name`, `path_name`), `truss` (`points` with 2 points), `pipe` (`points`, `diameter`, optional `wall_thickness`),
`pipe_connector` (`pipe_names` 2-3, shortens the pipes, warning), `rebar` (`host_name`, `sketch_name`, `diameter`, `amount`, `offset`), `structural_system` (`base_name`, `axis_names`), `panel_cut` (`panel_name`),
`panel_sheet` (`panel_cut_names`, `sheet_width`, `sheet_height`). Every kind takes only its parameters; all inputs are checked before the first object, on failure no objects remain.
Panel cut and sheet are flat outlines without volume. No structural design and no standards check.

## Intent tools (`partdesign_enclosure`, `partdesign_screw_connection`)

One call is one undo step. `partdesign_enclosure` creates `<name>Base`, `<name>Lid` and `<name>Params` (App::VarSet); outer dimensions
including the lid, bottom at Z=0, centred around the Z axis; bottom and lid plate are as thick as the walls. Dimensions are changed through
`edit_varset`; screw size, hole diameter and thread depth stay fixed. With `screw`, `wall + lip_height` must be at least
the countersink depth plus 1 mm. `partdesign_screw_connection` expects a planar head face (selection) of a PartDesign body, a second
body behind it and points in document coordinates on the face (projected onto its plane). All points must meet the same thickness.
The hole dimensions are common metric values (ISO 273 medium, DIN 974-1, core hole) and must be checked before manufacturing; screw bodies
are not created.

## PartDesign: helix, primitives, threads (2026-12-28)

| Tool | Contract |
|---|---|
| `partdesign_helix(doc_name, sketch_name, pitch?, height?, turns?, operation="additive", axis="V", axis_name?, left_handed=false, reversed=false, cone_angle=0, name?)` | Exactly two of `pitch`, `height`, `turns`; at most 200 turns. Profile beside the axis, smaller than the pitch. `subtractive` needs a base body. |
| `partdesign_primitive(doc_name, body_name, kind, operation="additive", ..., x, y, z, rotation_x, rotation_y, rotation_z, name?)` | `box` (length, width, height), `cylinder` (radius, height), `sphere` (radius), `cone` (radius, radius2, height), `torus` (radius, radius2), `prism` (sides, radius, height). Other dimensions are rejected. Position in body coordinates; additive it must touch the body. |
| `partdesign_external_thread(doc_name, face_selection, thread_size, length?, thread_pitch?, left_handed=false, other_end=false, name="Thread")` | Cylindrical outer face (360 degrees) of a body; diameter = nominal size (+/-0.05 mm). Basic profile ISO 68-1 (depth 0.6134 P), without tolerance class. Start at the free end (with two, the upper one, +Z; `other_end` the other), the shoulder stays untouched. The profile sketch is set from the current face and does not follow later diameter changes. |
| `partdesign_hole(..., modeled_thread=false)` | Only with `threaded`; really cuts the internal thread (several seconds per hole). If it removes no material, it is rejected. |

`partdesign_edit_feature` additionally knows `width`, `height`, `radius2`, `pitch`, `turns` (only those used by the feature; for cone/torus `radius` is the first radius).
`partdesign_helix` and `partdesign_primitive` are batch operations; the external thread is not (needs a face selection).

## Hole pattern and face feature (2026-12-28)

| Tool | Contract |
|---|---|
| `partdesign_hole_pattern(doc_name, face_selection, pattern, diameter, depth?, through_all=false, cut_type="simple", cut_diameter?, cut_depth?, countersink_angle=90, threaded=false, thread_size="M6", modeled_thread=false, name="Holes")` | `pattern.kind`: `single` (at), `grid` (count_x, count_y, pitch_x, pitch_y, at), `corners` (inset), `bolt_circle` (count, pitch_diameter, start_angle, at). Exactly one of `depth`, `through_all`. Every hole including its countersink must lie completely on the face. |
| `partdesign_face_feature(doc_name, face_selection, operation, shape, depth?, through_all=false, height?, name?)` | `cutout` needs `depth` or `through_all`, `boss` needs `height`. `shape` is a sketch profile `rectangle`, `circle`, `slot` or `polygon` with `position`. Without an effect on the body it is rejected. |

Face coordinates: origin in the middle of the face, x = global +X (for faces with a normal in X: global +Y), y = normal (out of the material) x x.
The sketch is attached to the face and follows later changes; the results name `face.origin`, `x_axis`, `y_axis`, `size`.

## Addendum 2026-12-28: sketch planes, images, post-processor

- `create_sketch(z_up=false)`: default unchanged (XZ local x=+X, y=-Z, normal +Y; YZ x=-Z, y=+Y, normal +X). `z_up=true`: XZ x=+X, y=+Z,
  normal -Y; YZ x=+Y, y=+Z, normal +X. Offset always along the positive global axis.
- `capture_view`: with `objects`/`section`/`direction` global +Z is up (top view +Y, bottom view -Y). A CAM job/operation in `objects` shows the toolpath;
  with `section` toolpaths are not drawn.
- CAM jobs: `post` may be any shipped post-processor; if FreeCAD's field cannot hold it (26.x), it is in `BridgePostProcessor`.

- `cam_export_gcode`: several tools without an executable `M6` -> one file per tool section (`<name>_<n>_T<no><ending>`, `result.files`,
  `result.path` = first file). `split_tools=false` forces one file (with warning). Before every file change the tool and set Z zero again.

## Options from stage A-C (2026-12-29)

| Call | Contract |
|---|---|
| `undo(set_checkpoint?, to_checkpoint?)` | Set a mark at the undo state or return to it; not reachable -> `invalid_state`, nothing changed. |
| `part_fillet(radius_end?)` | The radius runs per edge from `radius` to `radius_end`. |
| `partdesign_face_feature` | `operation` also `rib` (`rib={from,to,thickness,height,end_height?}`), `snap_hook` (`hook={width,height,thickness,overhang,position?,angle?}`), `dome` (circle `shape`, `height` <= radius), `press_pull` (`height` +/-, face of the tip only); `boss` with `screw` = screw dome. |
| `part_shapestring(face_selection, depth, offset?)` | Text raised (+) or engraved (-) on a planar/cylindrical face; new static part. |
| `part_surface` | `kind=trim` (`keep`), `filling` with `tangent=true` (source with `faces` if needed); both static copies. |
| `part_sweep(path_name, frame={section,width,height?,thickness?})` | One profile per straight edge, mitre with two members, otherwise butt; result with `members`, `cut_list`, `stock_length_mm`. |
| `techdraw_create_dimension` | `chain_x/chain_y/ordinate_x/ordinate_y` with 3..32 corner points of a view. |
| `techdraw_create_leader(weld?, gdt?)` | Waypoints Y upwards (correction 2026-12-29); `gdt` is a placed symbol that does not follow the view. |
| `assembly_check_collisions(motion.gif_path?)` | New `.gif` file; needs a GUI and Pillow in FreeCAD. |
| `exchange_export(options.format=urdf, density?)` | Exactly one assembly with a grounded part, joints fixed/revolute/slider as a tree; sliders need limits; zero position = export pose. |
| `cam_check(gouge=true)` | Tool (cylinder or ball) against the model bodies, tolerance 0.05 mm; engrave, deburr, V-carve, thread excluded; holder, clamps, stock not checked. |
| `freecad-mcp serve --http [--port 8765]` | Streamable HTTP on 127.0.0.1 only, `Authorization: Bearer <FREECAD_MCP_HTTP_TOKEN>` (min. 16 characters). |

## Block C before release 2.7.0 (2026-12-30)

| Call | Contract |
|---|---|
| `part_standard(kind, size, length?, position?, direction?, name?)` | One solid with property `Designation`; screws: head bearing face (countersunk head: top) at `position`, shank against `direction`. `length` exactly for screws, keys, pins. Unknown size -> `invalid_arguments` with a list. |
| `part_weld(seams[{face1, face2, a_mm}], name?, sheet_name?)` | 1..64 corners; faces from selections; `a_mm` 0.5..100. Result `seams[]`, `total`, possibly `sheet`. Faces without a contact line -> `precondition_failed`. |
| `part_surface(kind="blend"/"untrim", continuity?)` | blend: two sources with one edge each (`faces` if ambiguous). untrim: one face, result with `area_before`. Static copies. |

## Block B before release 2.7.0 (2026-12-30)

| Call | Contract |
|---|---|
| `part_regenerate(obj_name, changes?)` | An object with a stored recipe, otherwise `precondition_failed`. `changes`: frame `path_name, frame`; lettering `text, height, depth, offset, tracking, font_file`; trim `keep`. Lettering looks for the nearest face of the same kind and direction (warning if moved; `selection_empty` if none fits). Name, label, colour, following features and later moving stay. |
| `assembly_check_collisions.motion` | `coupled[]` with `component`, `joint`, `rotate_deg` or `translate_mm`; gears and belts only with parallel axes (otherwise warning); grounded parts are not moved. |

## Block A before release 2.7.0 (2026-12-29)

| Call | Contract |
|---|---|
| `techdraw_create_page(texts?, keep_sample_texts=false)` | `texts`: template field name to value; unknown names -> `invalid_arguments`, no page remains. Sample texts are emptied (except date, scale, title, language), sheet becomes "1 / 1". |
| `tolerance.stacked` | false: on one line in full size (also with `fit`); true: FreeCAD's stacked half-height display. |
| `fem_create_mesh(refine?)` | 1..16 entries `references` (faces of the meshed shape) and `element_size_mm` (smaller than the maximum). Every call replaces earlier refinements. |
| `fem_get_results` | With bonded parts `parts[]` with `part`, `max_von_mises_mpa`, `max_displacement_mm`; nodes of the joint count for both parts. Not for stale results. |
| `cam_create_operation/cam_edit_operation(allowance_mm?)` | 0..50 mm, profile and helix only; result `operation.allowance_mm`. Helix on 1.1: see the CHANGELOG limit (`unsupported_feature`). |
| General error case | If a transaction is rolled back without a remaining change, the document keeps its revision; selections stay valid. |

## Fits, large assemblies, colours of links (2026-12-29)

Additive, no new tools.

| Option | Contract |
|---|---|
| `techdraw_create_dimension(tolerance?)` | Exactly one: `fit` (ISO 286, hole D..H/JS/K/M/N/P, shaft d..h/js/k/m/n/p, grade 5..13 or K/M/N 6..8, P 6..7, k 5..7, up to 500 mm), `upper` with `lower` (signed, mm or degrees) or `exact` (theoretically exact dimension in a frame). Not for chain/ordinate dimensions, `fit` not for radius/angle. Result with deviations and limit dimensions. The deviations are always printed in mm; FreeCAD's own number display shows values under 0.1 mm in micrometres. |
| `techdraw_create_dimension(count?)` | Prefix `6x` for equal elements, 2..999; not checked against the model. |
| `techdraw_update_page` | Recomputes the deviations of a fit when the nominal size has changed. |
| `assembly_check_collisions(interference_only?)` | Only penetrations, without `distance`/`contact`; `pairs` contains only pairs with near bounding boxes. |
| `assembly_check_collisions` over 20 components | Pairs with separate bounding boxes report their distance as a lower bound (`distance_is_lower_bound: true`). |
| `set_color`, `set_transparency` on a link | Act only on this link (before, the original and thus every copy was coloured). |
| `techdraw_create_section(symbol="A")` | Section letter, one or two capitals; before always `A`. Hatching is now a line pattern (`Diagonal4`, black) instead of an image tile. |
| `techdraw_create_leader` | Fixed: the arrow tip lies at the first point of `points` and rotates with the view; before the line was offset. |
| `gdt`, equal deviations, angles | Tolerance frames with the decimal separator of the language; plus-minus and degree signs no longer doubled. |
| `assembly_check_collisions(between?)` | Two lists of component names; only pairs with one part from each list. Unknown name -> `invalid_reference`, a name in both lists or together with `motion` -> `invalid_arguments`. |
| `cam_add_dressup`, `cam_edit_dressup` with `ramp_entry` | Behaviour unchanged, the description was wrong: `angle_deg` counts as in FreeCAD from the tool axis (87 = flat ramp with 3 degrees, small values plunge almost vertically). The result names `ramp_slope_deg` against the face. |
| `cam_check`, `fem_create_mesh` | May take up to 600 s like the FEM result calls (before 30 s, the result was lost). FreeCAD is blocked for that long. |
| `get_status` | Fixed: aborted with an open FEM mesh (`Shape` is a link there). |

## USD and Rhino exchange (`exchange_export` / `exchange_import`)

No new tools; new format values. Path rules as for the other formats (absolute path, without `overwrite=true`
no existing file). At most 100000 triangles per export or import; `linear_deflection` (default 0.1 mm) and
`angular_deflection` (default 0.5 rad) control the fineness.

| Call | Contract |
|---|---|
| `exchange_export(options.format=usd)` | Ending `.usda` or `.usd`, always ASCII USD, without an extra library. `metersPerUnit=0.001`, `upAxis=Z`. Containers (App::Part, assembly, group, unscaled link to a container) become Xform with a local transformation; one Xform per object, one mesh per solid (faces without a solid and mesh objects: one mesh). Prim names from the label (ASCII cleaned, unique), original in `customData` `freecadLabel`/`freecadName`. One colour and opacity per object (`displayColor` linear from sRGB, `displayOpacity`). |
| `exchange_export(options.format=3dm)` | Ending `.3dm` (version 7), **triangle meshes only**, no NURBS/BRep. Millimetres, world coordinates, containers as nested layers, loose objects in the layer `FreeCAD`, object name and colour; transparency is dropped. |
| `exchange_import(format=3dm)` | Only files containing exclusively mesh objects (unit mm, cm, m, inch or foot, converted to mm); otherwise `unsupported_geometry` and no change. One Mesh::Feature with name and colour per mesh; layers and materials are dropped. |

In containers hidden objects (inputs of other features), datum geometry, sketches/wires and joints are
left out; a directly selected object is exported even if hidden. Exact geometry, joints, materials and
colours per face are not kept. **There is no USD import** (FreeCAD has no USD library; an own parser
would not be reliable for foreign USD/USDC files with references): use STEP for that.

**Rhino needs the optional library `rhino3dm`**, which does not belong to FreeCAD and is not installed by the server.
Without it export and import return `unsupported_feature`. Set it up in an own folder, with a Python of the same
version as in FreeCAD (1.1: 3.11, 26.3: 3.13):

```
python -m pip install --target <folder> rhino3dm
```

Then set the environment variable `FREECAD_MCP_PYLIBS=<folder>` and restart FreeCAD.

Check: `tests/live_drawing_exchange.py` (optional `USD_PYTHON` = Python of an own venv with `usd-core` as an
independent checker, `FREECAD_TEST_RHINO_LIBS` = rhino3dm folder).

## Text, freeform and surface tools (2026-12-31)

Replaces the statement "one line" for `part_shapestring`.

- `part_shapestring`: `text` up to 200 characters in up to 20 lines; `line_spacing` (null = 1.6 x height), `angle`, `align_x`,
  `align_y`, `editable` (needs `face_selection`; native chain ShapeString, extrusion, cut/fuse; planar and outer
  cylindrical faces, width up to 0.8 x r per side). Later changes through the bridge are checked in the transaction;
  not checked: manual changes in FreeCAD and intermediate states of parameter study, export and range check.
- `part_spline(doc_name, points, method=interpolate|approximate, closed, start_tangent, end_tangent, tolerance, name)`.
- `part_loft(guide_names)`: 2..32 sections, 1..16 guide curves that meet every section within 0.01 mm; `ruled`/`closed` false.
  `part_sweep(guide_names, guide_mode=orientation|boundary)`: up to 3 guide curves, several only with `boundary`. Static copies.
- `part_surface(kind="fit", sources, tolerance, direction, thickness)`: height field, no undercuts, at most 150000 points.
- `part_regenerate`: `points`, `set_points`, `set_poles` and spline data; result with `dependents`, `stale_copies`.
- `part_validate(curvature, faces, continuity_edges, control_points)`; `capture_view(shading="zebra"|"curvature")`.
