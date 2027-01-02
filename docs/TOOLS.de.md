# Tools

[English](TOOLS.md) | **Deutsch**

Erzeugt von `scripts/generate_tool_docs.py` aus dem Server; nicht von Hand aendern. Die Beschreibungen der Tools sind die des Servers und daher englisch.

233 Tools als Standard, 370 mit allen Opt-in-Sets. Verhalten, Grenzen und Fehler: [CONTRACTS.de.md](CONTRACTS.de.md). Sets waehlen: [TOOLSETS.de.md](TOOLSETS.de.md).

| Toolset | Tools | Standardmaessig geladen |
|---|---|---|
| [core](#core) | 82 | ja |
| [assembly](#assembly) | 13 | ja |
| [draft](#draft) | 5 | ja |
| [mesh](#mesh) | 6 | ja |
| [part](#part) | 34 | ja |
| [partdesign](#partdesign) | 28 | ja |
| [sketch](#sketch) | 47 | ja |
| [techdraw](#techdraw) | 18 | ja |
| [bim](#bim) | 25 | opt-in |
| [cam](#cam) | 13 | opt-in |
| [carpentry](#carpentry) | 9 | opt-in |
| [coordination](#coordination) | 4 | opt-in |
| [drivetrain](#drivetrain) | 6 | opt-in |
| [emotor](#emotor) | 4 | opt-in |
| [engine](#engine) | 7 | opt-in |
| [fem](#fem) | 13 | opt-in |
| [gear](#gear) | 7 | opt-in |
| [laser](#laser) | 7 | opt-in |
| [printing](#printing) | 7 | opt-in |
| [procurement](#procurement) | 3 | opt-in |
| [sheetmetal](#sheetmetal) | 12 | opt-in |
| [springs](#springs) | 4 | opt-in |
| [steelwork](#steelwork) | 6 | opt-in |
| [valve](#valve) | 3 | opt-in |
| [woodwork](#woodwork) | 7 | opt-in |

## core

| Tool | Was es tut |
|---|---|
| `activate_document` | Activate an explicitly named open document. |
| `add_properties` | Create typed custom properties (no values yet; assign them with set_properties) in one atomic, undoable step. |
| `cancel_job` | Cancel a job, or without job_id the call FreeCAD is working on (e.g. after execution_timeout). |
| `capture_view` | PNG of the 3D model or of a TechDraw page, plus the result envelope. |
| `check_interference` | Static closed-solid collision check: distance, intersection volume and separated/contact/interference. |
| `close_document` | Close a document. |
| `close_document_safe` | Close with unsaved_changes/dependency_conflict protection. |
| `compare_document_state` | Regression check: compare the shapes stored in a .FCStd file with the current state of an open document. |
| `connect` | Connect to a running FreeCAD instance with the AI Bridge addon. |
| `copy_object` | Recursively copy a native object and its inputs in the same document; reject retained source references. |
| `create_container` | Create a document group or PartDesign Body and return its actual internal Name. |
| `create_document` | Create a new FreeCAD document. |
| `create_link` | Create App::Link to an explicit source in this or another document. |
| `create_spreadsheet` | Create a native Spreadsheet parameter sheet and return its actual internal Name. |
| `create_varset` | Create an App::VarSet (FreeCAD 1.1 design-variable container) with typed variables in one undoable step. |
| `delete_object` | Delete an object from the document. |
| `delete_objects` | Delete exactly the confirmed dependency/ownership closure in one transaction. |
| `edit_varset` | Add, change and remove VarSet variables atomically (order: add, set_values, remove) and recompute dependents. |
| `exchange_export` | Export explicit geometry with checked STEP schema, IGES, 3MF/STL/OBJ meshes (absolute triangulation tolerances) or bounded planar native formats, or URDF of one assembly (links, fixed/revolute/slider joints, STL... |
| `exchange_import` | Import static geometry transactionally with metadata and loss diagnostics; malformed or unsupported geometry rolls back. |
| `execute_batch` | Execute or preview allowlisted CAD operations with explicit document ownership. |
| `export_obj` | Export selected objects, or visible final objects, as a Wavefront OBJ mesh. |
| `export_step` | Export to STEP format (industry standard). |
| `export_stl` | Export to STL format (for 3D printing). |
| `fit_view` | Zoom to fit all objects in the 3D view of a document. |
| `get_capabilities` | Read FreeCAD build, bridge/host versions, feature flags and units (mm, deg). |
| `get_console_log` | Read the tail of FreeCAD's Report view (errors, warnings, tracebacks) without executing anything. |
| `get_dependencies` | Read direct dependencies/dependents and transitive affected objects, including external references. |
| `get_expressions` | Read native property paths and Expressions without evaluating Python or mutating the document. |
| `get_job` | Read queued/running/succeeded/failed/cancelled/unknown state idempotently. |
| `get_mass_properties` | Volume, area, center of mass, mass and inertia (about the center of mass, global axes, kg*mm^2) of whole solid objects. |
| `get_properties` | Read property type, writable/status, unit, enum choices and typed value. |
| `get_skill` | How-to guides for this server: steps, checks and known traps for modeling, sheet metal, drawings, assemblies, 3D printing, parameters, gears, enclosures, CAM, FEM, BIM and more. |
| `get_status` | Check connection status and get document state. |
| `get_view_state` | Read explicit document camera quaternion, GUI selection and appearance for restoration with existing set_visibility/color/transparency tools. |
| `highlight_subelements` | Mark revision-checked matches in the GUI without changing visibility or geometry. |
| `import_step` | Import a STEP file. |
| `import_stl` | Import an STL file. |
| `inspect_document` | Read active/modified/file state, object states, Body Tips and container members without recompute. |
| `inspect_object` | Get detailed information about a specific object (properties, shape info, etc.). |
| `inspect_varset` | Read VarSet variables (type, unit, value, own expression) and the expressions of other objects that use each variable. |
| `lint_document` | Read-only model quality check: invalid or touched objects, open or isolated sketch geometry, solver conflicts, under-constrained sketches, invalid/open/multi-solid shapes, empty Bodies, tip problems, parts that... |
| `list_objects` | List all objects in a document with their types and properties. |
| `list_objects_page` | Read a bounded object overview for one explicit document. |
| `list_subelements` | List filtered BRep faces/edges/vertices with global geometry and revision tokens, without recompute. geometry_not_ready requires explicit recompute. |
| `manage_configurations` | Design variants stored in the document: named sets of VarSet/spreadsheet values plus suppressed PartDesign features. |
| `manage_parameters` | Overview and management of the values that drive a model. |
| `measure` | Measure an object: volume, area, bounding box, center of mass. |
| `measure_angle` | Smallest unoriented angle (0..90 deg) between selected straight edges/planar faces, including line-plane. |
| `measure_distance` | Minimum distance in mm between finite BReps, with up to 32 closest-point pairs in document-global coordinates. |
| `mirror_object` | Mirror an object across a global coordinate plane through the origin (XY, XZ, or YZ, case-insensitive; parametric). |
| `move_object` | Move an object by a relative offset. |
| `open_document` | Open a FreeCAD document from file. |
| `preview_delete` | Read complete deletion set and required confirmation without mutation. |
| `read_spreadsheet` | Read raw cell contents, evaluated values and aliases. |
| `recompute_document` | Recompute and reject invalid object states with recompute_failed and transaction rollback. |
| `redo` | Redo the last undone operation. |
| `remove_properties` | Remove custom properties; built-in, managed, read-only, expression-bound and other types are rejected (property_not_removable). |
| `rename_object` | Rename the display Label without invalidating Name-based references. |
| `resolve_reference` | Resolve exact names without mutation, label search or document activation. |
| `resolve_subelement` | Validate and inspect an issued selection. |
| `rotate_object` | Rotate an object about its own placement origin around a nonzero parent-frame axis; angle in degrees. |
| `run_parameter_study` | Parametric study / variants: set parameter values, recompute, read result quantities, repeat; the document is restored afterwards. |
| `save_document` | Save a document. |
| `save_document_safe` | Save with file_exists protection. |
| `scale_object` | Scale an object uniformly about the global origin (creates an independent static shape copy); 0 < factor <= 1e6. |
| `screenshot` | Capture the 3D view of a document as PNG after fitting all objects (1..4096 pixels per side). |
| `select_subelement` | Select exactly one subelement without hard-coded indices. |
| `set_body_tip` | Set Body Tip to one of its PartDesign features; null clears Tip. |
| `set_color` | Set object or face color (RGB values 0.0-1.0). |
| `set_container_members` | Group/ungroup or replace Body members. |
| `set_expression` | Set/remove a native property Expression, recompute and roll back on failure. |
| `set_placement` | Set position and X/Y/Z rotations in degrees, applied X then Y then Z. |
| `set_properties` | Atomically edit typed properties and recompute with one Undo entry; no generic methods or string coercion. |
| `set_properties_bulk` | Set properties on several objects of one document atomically with one recompute and one Undo entry. |
| `set_spreadsheet_alias` | Set/remove a Spreadsheet alias. |
| `set_spreadsheet_cells` | Atomically set/clear spreadsheet cells and recompute dependents. |
| `set_transparency` | Set object transparency (0=opaque, 100=fully transparent). |
| `set_view` | Set the 3D view direction of a document (lowercase names). |
| `set_visibility` | Show or hide an object. |
| `start_batch_job` | Queue a structured batch and return a stable process-local job ID immediately. |
| `undo` | Undo the last operation. |

## assembly

| Tool | Was es tut |
|---|---|
| `assembly_add_component` | Insert a local or cross-document source as a native Assembly component link. |
| `assembly_check_collisions` | Check every component pair for contact and intersection volume, at the current pose or step by step along a motion. |
| `assembly_create` | Create a native Assembly with its persistent JointGroup. |
| `assembly_create_bom` | Create a native Assembly::BomObject (undoable). |
| `assembly_create_exploded_view` | Create an exploded view of the top-level components as a static Part feature (use it as a TechDraw view source). |
| `assembly_create_joint` | Create a native persistent joint, resolve both connectors, and solve. |
| `assembly_export_bom` | Write the BOM as CSV (quoted per RFC 4180), JSON or XLSX, atomic, no clobber without overwrite. |
| `assembly_get_bom` | Read BOM header and data rows as structured values (strings, integers, floats) with paging. |
| `assembly_inspect` | Read component sources, placements, native joints, limits, solver state, and bounded exact DoF. |
| `assembly_set_component_pose` | Apply one discrete motion state to a component and normally solve it. |
| `assembly_set_grounded` | Create or remove the native GroundedJoint for one component. |
| `assembly_set_joint` | Edit joint suppression, connector offsets, limits (set or clear) and distance/angle values, then solve. |
| `assembly_update_exploded_view` | Recompute an exploded view from the current assembly state with its stored mode and parameters; reports moved and removed components. |

## draft

| Tool | Was es tut |
|---|---|
| `draft_create_array` | Create a nonfused native rectangular, polar or path array of a valid same-document Shape source. |
| `draft_create_element` | Create a native parametric Draft line/wire/rectangle/circle/arc/polygon/ellipse/text/custom label in an explicit document. |
| `draft_edit_array` | Replace array parameters of the same kind; missing/replaced sources fail without reassignment. |
| `draft_edit_element` | Replace the complete same-kind specification, retaining identity and native array dependencies. |
| `draft_inspect` | Read bounded native Draft geometry, placement, annotation or array diagnostics without recompute. |

## mesh

| Tool | Was es tut |
|---|---|
| `mesh_create` | Create a native mesh from bounded document-global triangles in mm; open/defective input stays diagnosable. |
| `mesh_from_shape` | Triangulate valid Shape with absolute linear mm/angular rad tolerances; static result, no source dependency. |
| `mesh_inspect` | Read facet/point/component counts, global bbox, closure, orientation and defect counts without recompute. |
| `mesh_modify` | Simplify or smooth a mesh in place (one Undo step); reports statistics before and after. |
| `mesh_repair` | Repair on a copy then replace original inside transaction; report before/after defects and bounds. |
| `mesh_to_shape` | Create static faceted BRep; solid requires one closed outward-oriented defect-free component. |

## part

| Tool | Was es tut |
|---|---|
| `boolean_common` | Common (intersection) of two or more distinct objects; parametric Part::MultiCommon. |
| `boolean_cut` | Cut (subtract) tool from base; parametric Part::Cut. |
| `boolean_fuse` | Fuse (union/add) two or more distinct objects; parametric Part::MultiFuse. |
| `part_box` | Create a box (Part primitive) with corner at (x, y, z) in document-global mm; dimensions must be > 0. |
| `part_chamfer` | Bevel edges of a Part object with an equal-distance chamfer (parametric Part::Chamfer). |
| `part_cone` | Create a cone (Part primitive), base radius1 at z, top radius2 at z + height along +Z. |
| `part_cylinder` | Create a cylinder (Part primitive) with its axis along +Z from (x, y, z); radius/height > 0. |
| `part_extrude` | Extrude a wire, a face or a compound of faces (e.g. part_shapestring lettering) along a document-global vector in mm. |
| `part_face` | Build a planar face from a closed outer wire and optional closed hole wires. |
| `part_fillet` | Round edges of a Part object (parametric Part::Fillet), with a constant radius or one that changes along each edge. |
| `part_helix` | Create a helix wire (Part::Helix) around +Z from (x, y, z); pitch, height, radius in mm, height / pitch <= 1000 turns. |
| `part_loft` | Create a ruled or smooth loft through ordered wire sections; closed=true (periodic) needs at least three. |
| `part_offset_2d` | Offset a planar wire in its plane; distance is mm. |
| `part_offset_shape` | Offset a face, shell, or solid in 3D with explicit mm tolerance; join is arc or intersection. |
| `part_refine` | Remove redundant splitter edges and report before/after quality. |
| `part_regenerate` | Build a fixed copy again after its sources changed (or with changed values), keeping the same object. |
| `part_repair` | Apply bounded OpenCascade shape fixing and report before/after quality; `changed` compares before and after. |
| `part_revolve` | Revolve a wire or face around a document-global axis; angle is degrees. |
| `part_section` | Create intersection curves between two shapes. |
| `part_sew` | Sew faces, open shells or compounds of faces within an explicit tolerance of at most 1 mm; a closed result becomes a solid. |
| `part_shapestring` | Create text outlines as planar faces (Draft ShapeString) in the XY plane at (x, y, z); height = capital height in mm. |
| `part_shell` | Build a shell from individual face objects. |
| `part_solid` | Convert a closed shell to exactly one solid; reject open shells. |
| `part_sphere` | Create a sphere (Part primitive) centered at (x, y, z); radius > 0. |
| `part_spline` | Create a spatial B-spline wire through 3D points (path, guide, loft section or surface boundary). |
| `part_split` | Split a solid using exactly one cutting shape or document-global plane (centered at plane_origin). |
| `part_standard` | Create a standard part (ISO/DIN screw, nut, washer, ball bearing, key, pin) from built-in nominal dimensions. |
| `part_surface` | Create a native Surface-workbench face (an open shell face, not a solid; close it with part_sew/part_solid when needed). |
| `part_sweep` | Sweep one constant wire profile along a wire path (document-global mm), or build a frame with a cut list. |
| `part_torus` | Create a torus around the Z axis centered at (x, y, z); radius1 = major, radius2 = minor, 0 < radius2 <= radius1. |
| `part_validate` | Inspect BRep validity and topology diagnostics without mutation; optionally surface quality and control points. |
| `part_wedge` | Create a wedge (Part::Wedge, frustum with rectangular ends); all lengths in mm, document-global after offset (x, y, z). |
| `part_weld` | Model fillet welds as bodies along the lines where two faces meet, and return the seam list. |
| `part_wire` | Build a wire from ordered edges; optionally require it to be closed. |

## partdesign

| Tool | Was es tut |
|---|---|
| `partdesign_body` | Create a new PartDesign Body (container for features). |
| `partdesign_chamfer` | Add a chamfer to edges of the Body Tip (the base must be the Tip). |
| `partdesign_datum` | Create a datum plane, axis, or point with an optional revision-checked support and attachment offset. |
| `partdesign_draft` | Add a draft angle to faces of the Body Tip (for mold release). |
| `partdesign_edit_feature` | Replace profiles or edit allowlisted dimensions of an existing PartDesign feature while preserving the Body Tip. |
| `partdesign_enclosure` | Build a complete box with fitting lid in one call: two PartDesign bodies <name>Base and <name>Lid plus the VarSet <name>Params (bottom at Z=0, centred on the Z axis, lid in place). |
| `partdesign_external_thread` | Cut a modelled ISO metric screw thread into a shaft or stud of a PartDesign Body. |
| `partdesign_face_feature` | Cut an opening or recess into a face, raise a boss, rib, snap hook or dome from it, or move the face, in one call. |
| `partdesign_fillet` | Add a constant-radius fillet to edges of the Body Tip (the base must be the Tip). |
| `partdesign_groove` | Create a groove (subtractive revolution); options as partdesign_revolution, requires a base solid. |
| `partdesign_helix` | Sweep a sketch profile along a helix in a PartDesign Body: spring, worm or groove. |
| `partdesign_hole` | Create a hole feature: one hole per circle or point of the profile sketch in a PartDesign Body that already has a solid. |
| `partdesign_hole_pattern` | Drill several holes into a face in one call: single, grid, the four corners, or a bolt circle. |
| `partdesign_linear_pattern` | Create a linear pattern (array) of a feature. |
| `partdesign_loft` | Create a loft (blend) between multiple sketch profiles. |
| `partdesign_mirrored` | Mirror a feature about a plane (XY, XZ, or YZ). |
| `partdesign_multi_transform` | Apply an ordered native MultiTransform chain to one or more feature originals. |
| `partdesign_pad` | Pad (extrude) a sketch to create a solid. |
| `partdesign_pocket` | Create a pocket (subtractive extrusion) from a sketch. |
| `partdesign_polar_pattern` | Create a polar (circular) pattern of a feature. |
| `partdesign_primitive` | Add or cut a primitive solid as a feature of a PartDesign Body (no sketch needed). |
| `partdesign_revolution` | Revolve a sketch around an axis to create a solid of revolution. |
| `partdesign_screw_connection` | Screw two parts together in one call: clearance holes through the part of head_face and tap core holes in target_body, both with the usual metric sizes. |
| `partdesign_shapebinder` | Add a PartDesign SubShapeBinder to a Body to reference geometry from other objects (e.g. as sketch support). |
| `partdesign_subtractive_loft` | Cut a solid using a loft between at least two distinct sketch profiles; requires a base solid. |
| `partdesign_subtractive_pipe` | Cut a solid by sweeping a sketch profile along a path; options as partdesign_sweep, requires a base solid. |
| `partdesign_sweep` | Sweep a profile sketch along a spine/path. |
| `partdesign_thickness` | Shell the Body Tip: the selected faces are removed and the walls get the given thickness. |

## sketch

| Tool | Was es tut |
|---|---|
| `create_sketch` | Create a new sketch on a plane (XY, XZ, or YZ). |
| `sketch_add_arc` | Add a counterclockwise arc to a sketch. |
| `sketch_add_bspline` | Add an interpolating B-spline through >=2 points; consecutive points must differ. |
| `sketch_add_circle` | Add a circle with radius > 0 to a sketch. |
| `sketch_add_ellipse` | Add an ellipse to a sketch; major_radius > minor_radius > 0, major-axis angle in radians. |
| `sketch_add_external` | Project one revision-checked edge from another object into this sketch. |
| `sketch_add_line` | Add a line segment to a sketch. |
| `sketch_add_point` | Add a point to a sketch. |
| `sketch_add_polygon` | Add a polygon (connected lines) to a sketch. |
| `sketch_add_profile` | Add one complete profile to an existing sketch: no added degrees of freedom, named dimensions, optional variable binding. |
| `sketch_add_rectangle` | Add a rectangle to a sketch (4 lines with coincident + H/V constraints). |
| `sketch_add_slot` | Add a slot (two parallel lines connected by semicircles) to a sketch. |
| `sketch_constrain_angle` | Set angle between two lines (in degrees). |
| `sketch_constrain_angle_to_axis` | Set a line angle in degrees relative to the sketch-local positive X axis. |
| `sketch_constrain_block` | Block a geometry element (prevent any movement). |
| `sketch_constrain_coincident` | Make two points coincident (same location). |
| `sketch_constrain_diameter` | Set the diameter of a circle or arc in mm. |
| `sketch_constrain_distance` | Set distance between two points. |
| `sketch_constrain_distance_x` | Set horizontal distance from origin to a point. |
| `sketch_constrain_distance_x_between` | Set signed horizontal distance in mm between two sketch points. |
| `sketch_constrain_distance_y` | Set vertical distance from origin to a point. |
| `sketch_constrain_distance_y_between` | Set signed vertical distance in mm between two sketch points. |
| `sketch_constrain_equal` | Make two lines equal in length or two circles/arcs equal in radius; mixed types are rejected. |
| `sketch_constrain_horizontal` | Constrain a line to be horizontal. |
| `sketch_constrain_length` | Set the length of a line segment in mm. |
| `sketch_constrain_lock` | Lock a point at its current position. |
| `sketch_constrain_parallel` | Make two lines parallel. |
| `sketch_constrain_perpendicular` | Make two lines perpendicular, or a line normal to a circle/arc. |
| `sketch_constrain_point_on_object` | Constrain a sketch point onto another curve or a sketch axis. |
| `sketch_constrain_radius` | Set radius of a circle or arc. |
| `sketch_constrain_symmetric` | Make two points symmetric about a line (omit sym_point) or a point. |
| `sketch_constrain_tangent` | Make two curves tangent; give both point_idx1/point_idx2 (endpoints 1/2) for endpoint tangency or neither. |
| `sketch_constrain_vertical` | Constrain a line to be vertical. |
| `sketch_copy` | Copy selected local sketch geometry by an XY offset; clone=true adds equality-style clone constraints. |
| `sketch_delete_constraint` | Delete one constraint from a sketch. |
| `sketch_delete_external` | Remove an external geometry link by its zero-based external-list index. |
| `sketch_delete_geometry` | Delete one geometry element and constraints that natively depend on it. |
| `sketch_extend` | Extend start point 1 or end point 2 of a line/circular arc by a signed length increment in mm (arc length for arcs). |
| `sketch_fillet` | Create a tangent fillet between two sketch lines or circular arcs. |
| `sketch_info` | Get sketch geometries (incl. points, arc parameters, ellipse axes, B-spline poles), projected external geometries, constraints with name or null (angle values in rad), attachment/placement and solver status with... |
| `sketch_mirror` | Mirror selected local geometry about a local/external line (point 0) or supported point. |
| `sketch_move_point` | Move a geometry point to an absolute sketch-local XY position in mm. |
| `sketch_set_attachment` | Attach to a datum plane (ObjectXY) or revision-checked planar face (FlatFace); omit both supports to detach. |
| `sketch_set_constraint_mode` | Change a constraint between driving/reference and active/inactive; provide at least one mode. |
| `sketch_set_constraint_value` | Change a dimensional constraint; angle constraints use degrees, all lengths use mm. |
| `sketch_set_construction` | Set one geometry element to normal or construction geometry. |
| `sketch_trim` | Trim a line, circle or circular arc at a sketch-local pick point lying on it (<=0.001 mm). |

## techdraw

| Tool | Was es tut |
|---|---|
| `techdraw_create_annotation` | Create native drawing text, separate from model-bound measurements. |
| `techdraw_create_balloons` | Place native position-number balloons (text = BOM Index) anchored at the assembly components on a model view; one undoable step. |
| `techdraw_create_bom_table` | Place a native source-linked table (TechDraw spreadsheet view) of a BOM or spreadsheet on a page; one undoable step. |
| `techdraw_create_detail` | Create a native circular detail from a same-page model view at an explicit scale. |
| `techdraw_create_dimension` | Create a genuine model-bound native dimension, never arbitrary text. |
| `techdraw_create_leader` | Create a native leader attached to a same-page model view, optionally with a weld symbol or GD&T symbol (a placed drawing symbol that techdraw_set_layout and techdraw_update_page move along with the view). |
| `techdraw_create_page` | Create a native drawing page and SVG template at scale 1:1 in an explicit document. |
| `techdraw_create_projection_group` | Create a native first-angle Front/Top/Right projection group with linked model sources. |
| `techdraw_create_section` | Create a model-linked orthogonal native section; reject missing bases, invalid cuts and planes that miss the model. |
| `techdraw_create_view` | Create a native model-linked single projection. |
| `techdraw_export_page` | Export current native drawings through TechDrawGui, stage/validate output, and protect existing files. |
| `techdraw_inspect_page` | Read bounded native views/layout/title fields without recompute; reject lost or unready sources. |
| `techdraw_list_geometry` | Read projected edges/vertices and issue revision-checked selections; native indices are zero-based. |
| `techdraw_list_templates` | List installed named SVG drawing templates; custom trusted absolute SVG paths are also supported. |
| `techdraw_scrub_edges` | Clean face-boundary edges using native TechDraw.scrubEdges. |
| `techdraw_set_layout` | Partially edit a view's position/custom scale/rotation, hidden edges and circle center marks, or page scale and title-block fields. |
| `techdraw_update_bom_annotations` | Refresh the BOM, recompute its tables and re-anchor/renumber the MCP balloons of that BOM on a page; one undoable step. |
| `techdraw_update_page` | Recompute the page document and verify projected views and persistent source references. |

## bim

| Tool | Was es tut |
|---|---|
| `bim_create_axes` | Create parallel structural axes; returns the global start/end point of every line so walls can be aligned to them. |
| `bim_create_axis_system` | Group axes objects into a native Arch axis system (B03); other object kinds fail with invalid_arguments. |
| `bim_create_element` | Create a native Arch panel, curtain wall, frame, equipment or stair railing (B16-B18); each kind takes only its own parameters. |
| `bim_create_grid` | Create a native Arch grid of rows x columns cells spanning width (X) x height (Y) mm (B03); the span is verified. |
| `bim_create_opening` | Create a native window or door in a wall: the wall volume is reduced by width x height x wall thickness. |
| `bim_create_roof` | Create a native Arch roof from a closed wire: one slope for all edges (angle, run) or per edge (edges). |
| `bim_create_schedule` | Create a native Arch schedule as a spreadsheet (B31) and return the rows with their values. |
| `bim_create_section_plane` | Create a native Arch section plane (B32) and report the cut regions per element (area and extents in mm). |
| `bim_create_section_view` | Place a native Arch section view (TechDraw DrawViewArch) of a BIM section plane on a TechDraw page (B32). |
| `bim_create_space` | Create a native Arch space (room, B20) and report its floor area (area_mm2 / area_m2). |
| `bim_create_specialist` | Create a native Arch fence or specialist part (truss, pipe, pipe connector, rebar, structural system, panel cut/sheet). |
| `bim_create_stairs` | Create a native stair flight: length = horizontal run (local +X), width extends to local -Y, height = total rise (mm). |
| `bim_create_structure` | Create a native Arch Project, Site, Building or Level (Building Storey) and optionally nest it under a parent. |
| `bim_create_structure_element` | Create a native parametric Arch column, beam or slab as a box: length along local X, width along Y, height along Z (mm). |
| `bim_create_wall` | Create a native parametric Arch Wall from points, an edge-path object or a solid, optionally inside a Level. |
| `bim_edit_element` | Edit native parameters of a BIM wall or structure element with validation, recompute and rollback (B11). |
| `bim_export_ifc` | Export BIM objects to an IFC4 file with the native exporter (B40) and read the file back for verification. |
| `bim_import_ifc` | Import an IFC file with the NativeIFC importer (B42), as one project object or with separate elements. |
| `bim_inspect` | Read the bounded BIM hierarchy (omit obj_name) or one Arch object: kind, IfcType, level/building, host, material, quantities. |
| `bim_inspect_ifc` | Inspect an IFC file without importing it (B41, IfcOpenShell): schema, entity counts per element type, spatial structure, and per-element geometry volumes in mm^3. |
| `bim_quantities` | Read quantities (B30): per element volume (net of openings), wall length and side area, and totals by kind. |
| `bim_set_containment` | Move a BIM object into another container or release it (B02); a generated wall base moves with its wall. |
| `bim_set_hosting` | Attach a window or door to a host or release it; reports the volume of every affected host before and after. |
| `bim_set_ifc` | Read or set the IFC type and IFC properties of a BIM component (B22); with no change fields it only reads. |
| `bim_set_material` | Assign a material (name), a layered wall material (layers) or release the material when both are omitted (B21). |

## cam

| Tool | Was es tut |
|---|---|
| `cam_add_dressup` | Wrap a CAM operation (or another dressup) of a job into a dressup and compute its toolpath; option fields apply per kind. |
| `cam_analyze_gcode` | Analyze a G-code file (read-only): lines, move counts, X/Y/Z extents of all and of cutting moves, feed and spindle ranges, cutting and rapid length and a rough cutting-time estimate. |
| `cam_check` | Check a CAM job before export (read-only): missing tool controller or operations, zero spindle speed or feed, empty or invalid toolpaths, depths outside the stock, unavailable postprocessor. |
| `cam_create_job` | Create a CAM job (FreeCAD CAM workbench, units mm) for model objects with stock, postprocessor and one default tool controller. |
| `cam_create_operation` | Create a 2.5D milling operation (profile, pocket, face, drilling, engrave, helix, adaptive, slot, vcarve, deburr) on faces of the job's model and compute its toolpath. |
| `cam_create_tool_controller` | Create a tool bit and a tool controller (tool number, spindle speed, feeds) and add it to a job. |
| `cam_delete` | Preview or delete a CAM job, tool controller or operation together with the objects it owns (clone of the model, groups, stock, tool bits). |
| `cam_edit_dressup` | Change the options of an existing CAM dressup (tags, ramp_entry, lead_in_out, dogbone or boundary); at least one field is required. |
| `cam_edit_job` | Change label, postprocessor, stock, height offsets, fixtures (work offsets) or output order of a job; at least one field is required. |
| `cam_edit_operation` | Change an operation and recompute its toolpath; at least one field is required. |
| `cam_edit_tool_controller` | Change label, tool number, spindle, feeds, tool diameter and flutes of a tool controller; at least one field is required. |
| `cam_export_gcode` | Post-process a CAM job to G-code and write it atomically; the result holds the analysis of the written code (extents, depths, feeds, length, time). |
| `cam_inspect` | Read a CAM job: models, stock (kind, size, bounding box), postprocessor, height offsets, tool controllers with tool values, operations. |

## carpentry

| Tool | Was es tut |
|---|---|
| `floor_plan_create` | Create a floor plan in one call: native BIM walls, doors, windows and rooms from rectangles, with the floor areas. |
| `roof_covering_create` | Add counter battens, tile battens and insulation, and a quantity list (area, battens, tiles, insulation). |
| `roof_dormer_create` | Build a dormer: opening with trimmers, front posts and header, cheeks, dormer rafters and window. |
| `roof_frame_create` | Create a timber roof (gable, shed, hip, half-hip, mansard or flat): wall plates, purlins and notched rafters as separate solids. |
| `roof_window_create` | Put a roof window into a slope: trims the rafters, adds the trimmers (Wechsel), frame and glass. |
| `stair_create` | Create a straight, 90 degree or 180 degree stair (landing or winders) and report the opening the upper floor needs for the headroom. |
| `stair_design` | Riser, going and run of a stair from the floor height by the step rule, with the arguments for bim_create_stairs. |
| `timber_check` | Estimate bending and deflection of rafters and ridge purlin (C24). |
| `timber_list` | Write the cutting list of all timbers (quantity, section, length, cuts, volume) into a new spreadsheet. |

## coordination

| Tool | Was es tut |
|---|---|
| `claim_document` | Claim a document so other agents cannot change it (they may still read). |
| `get_activity_log` | Read who changed what: recent changing calls (time, agent ID, operation, documents, status ok/error code/queued, job_id), oldest first. |
| `get_document_locks` | List live document claims (document, owner agent ID, since, expires_at). |
| `release_document` | Release this agent's claim on a document. |

## drivetrain

| Tool | Was es tut |
|---|---|
| `bearing_select` | Deep groove ball bearings for a shaft diameter with their basic rating life (ISO 281) and the smallest one that is enough, plus fit suggestions for shaft and housing. |
| `shaft_check` | Check an assembled shaft: every part sits on a fitting diameter, can be pushed on past the steps, is held axially on both sides, nothing overlaps, bearings are at the supports and wheels at the loads. |
| `shaft_create` | Create a stepped shaft as one solid with shoulder radii, chamfers, keyways, retaining ring grooves, relief grooves, centre bores, splines or a through bore. |
| `shaft_data_table` | Write the steps with tolerance classes, grooves and keyways of a shaft into a new spreadsheet for the drawing. |
| `shaft_design` | Calculate a shaft on two bearings without creating it: bearing forces and life, fatigue and yield safety of every shoulder, groove and keyway with the diameter it would need, deflection at wheels, slope in bearings,... |
| `shaft_mount` | Put bearings, keys, retaining rings, spacers and existing wheels onto their places on a shaft. |

## emotor

| Tool | Was es tut |
|---|---|
| `coupling_create` | Create a slit clamp coupling that joins a motor shaft to another shaft, with clamp screw holes. |
| `motor_create` | Create a simplified motor: flange face at the position, shaft along the direction, body behind it. |
| `motor_data` | Interface dimensions of a motor: hole pattern, screws, pilot, shaft and key. |
| `motor_mount_create` | Create a plate or bracket with the motor's hole pattern and pilot bore, optionally slotted for belt tensioning. |

## engine

| Tool | Was es tut |
|---|---|
| `camshaft_create` | Create a camshaft with disc cams for a roller follower. |
| `camshaft_design` | Check a disc cam with a radial roller follower without creating it: pressure angle, curvature, undercut, acceleration. |
| `crank_create` | Create crankshaft, connecting rod, piston with ring grooves, wrist pin and liner of one cylinder, placed at a crank angle. |
| `crank_design` | Kinematics of a crank drive without creating it: displacement, piston motion, speed, acceleration, forces. |
| `crank_inline_create` | Create a multi-cylinder inline crank drive: one crankshaft, rod, piston, wrist pin and liner per cylinder. crank_set_angle turns it. |
| `crank_set_angle` | Turn a crank drive to a crank angle; crankshaft, rod and piston follow exactly. |
| `piston_valve_check` | Smallest gap between piston and valves over a four stroke cycle from the valve timing. |

## fem

| Tool | Was es tut |
|---|---|
| `fem_add_constraint` | Add a contact, fixed, force, pressure, self-weight or thermal constraint to an analysis. |
| `fem_cancel_solve` | Stop a running fem_solve job (kills ccx, removes its temp directory); finished or unknown jobs are reported unchanged. |
| `fem_check` | Check whether an analysis can be solved: structured problem list (mesh_missing, mesh_outdated, material_missing, no_fixed_constraint, no_load, ...). |
| `fem_create_analysis` | Create a FEM analysis with a CalculiX solver (units mm/N/MPa/degC): static (optionally large deflection), natural frequencies, linear buckling, or heat (stationary, or transient with duration_s) with thermal stress. |
| `fem_create_mesh` | Create or regenerate the Gmsh tetrahedral volume mesh of an analysis (one mesh per analysis). |
| `fem_edit_constraint` | Change value, faces, direction or orientation of an existing constraint; its kind cannot change. |
| `fem_get_results` | Read the latest solve result: peak displacement (mm) and von Mises stress (MPa) with node location, reaction forces (N). |
| `fem_inspect` | Read an analysis: solver type, material values, constraints with faces/values/direction, and setup warnings. |
| `fem_mesh_info` | Read the analysis mesh: node/element counts, element sizes, mesh volume against shape volume and element aspect ratio. |
| `fem_set_material` | Set the single isotropic solid material of an analysis from a preset or explicit E, nu and density. |
| `fem_show_results` | Return a PNG of the latest solve result, mesh coloured by stress or displacement and drawn deformed, plus its legend. |
| `fem_solve` | Start the CalculiX solve of the analysis as a background job and return its job_id (does not wait). |
| `fem_solve_status` | Poll a fem_solve job: running, succeeded (result reference), failed (error code) or cancelled; unknown after a FreeCAD restart. |

## gear

| Tool | Was es tut |
|---|---|
| `gear_check` | Do two gears work together as they are placed? |
| `gear_create` | Create one gear with exact involute flanks and the root curve of a rack tool (undercut shows in the model): external, internal or rack, straight, helical or herringbone, with bore, keyway and hub. |
| `gear_create_pair` | Create two gears that mesh: placed at the right centre distance along +X, teeth phased, helix hands matched, ring teeth shortened where they would interfere. |
| `gear_create_planetary` | Create a planetary set (sun, planets, ring with sun + 2 x planet teeth), phased to mesh; refuses tooth numbers that cannot be assembled or planets that would touch. |
| `gear_create_wheel` | Create a chain sprocket, a timing belt pulley (GT2, HTD) or an involute spline shaft or hub. |
| `gear_data_table` | Write the gear data (teeth, module, diameters, span and ball measure) into a new spreadsheet; put it on a drawing with techdraw_create_bom_table (cell_range from the result). |
| `gear_design` | Calculate a gear or gear pair without creating anything: diameters, centre distance, profile shifts, contact ratio, undercut, span and ball measures for inspection, forces and an estimated tooth root/flank safety... |

## laser

| Tool | Was es tut |
|---|---|
| `laser_box_create` | Create a box from plates with finger joints, material thickness from the laser profile. |
| `laser_check` | Can the part be laser cut: flat, right thickness, square edges, no pockets, webs, small openings, sheet size. |
| `laser_engrave` | Put text on a plate (also wood panels) as outlines on a separate engraving layer for laser_export. |
| `laser_export` | Write the cutting file: outlines corrected by half the kerf, laid out on sheets, engravings on layer ENGRAVE. |
| `laser_profile` | Store material and machine values for the other laser tools. |
| `laser_tabs` | Plug two plates together at a right angle: tabs on the first, matching slots in the second (also for sheet metal). |
| `laser_test_coupon` | Create a test strip with slots of different widths to find kerf and fit on the own machine. |

## printing

| Tool | Was es tut |
|---|---|
| `print_calibration` | Create a test print whose measurements give the values for print_profile. |
| `print_check` | Check a part as it lies (+Z up) for 3D printing: overhangs, bridges, thin walls, small holes, size, bed contact. |
| `print_feature` | Add a printing feature to a copy of the part: heat set insert hole, nut pocket, snap hook, film hinge, bed chamfer or bridge membrane. |
| `print_fit` | Make a copy of the part with holes widened and pins slimmed by the printer's clearance. |
| `print_orient` | Compare print positions by support, height, bed contact and layer direction. |
| `print_profile` | Store printer and material values (build volume, nozzle, clearances) in the document for the other print tools. |
| `print_split` | Split a part that is too large into two halves with dowel pins or a sliding dovetail. |

## procurement

| Tool | Was es tut |
|---|---|
| `procurement_bom_to_spreadsheet` | Copy the BOM into a Spreadsheet (header in row 1, at most 20000 cells); a static copy, one undoable step. |
| `procurement_check_bom` | Check a BOM: missing columns/values, duplicate part numbers, quantity <= 0 or not a number, rows without any property value. |
| `procurement_summarize_bom` | Sum Quantity x value per column (and per group). |

## sheetmetal

| Tool | Was es tut |
|---|---|
| `sheetmetal_add_flange` | Bend a flange at edges of a sheet metal part. |
| `sheetmetal_add_forming` | Emboss the shape of a tool solid into the sheet; it protrudes on the side opposite the selected face. |
| `sheetmetal_add_hem` | Hem (fold back or roll) edges of a sheet metal part. width_mm must be at least radius plus thickness for Teardrop/Open. |
| `sheetmetal_bend_table` | List every bend of a sheet part and suggest a bend order. |
| `sheetmetal_corner_relief` | Add a relief cut where two bends meet at a corner. |
| `sheetmetal_create_base` | Start a sheet metal part from a sketch (in a PartDesign Body if the sketch is in one). |
| `sheetmetal_create_shape` | A ready-made sheet metal shape with outer sizes: length along X, width along Y, centred, base at z = 0. |
| `sheetmetal_cutout` | Cut holes or openings through a sheet metal part, also across bends, so that it still unfolds. |
| `sheetmetal_fold` | Bend a flat sheet along a sketch line; the flat size of the part stays what it was. |
| `sheetmetal_from_solid` | Turn a solid (e.g. a box) into a bent sheet part that can be unfolded; unselected edges between kept faces become bends. |
| `sheetmetal_rip` | Cut open corners of a thin-walled solid (junction) so that it can be unfolded. |
| `sheetmetal_unfold` | Unfold a sheet metal part to its flat pattern (solid, sketches, flat_size_mm) and optionally export a DXF for cutting. |

## springs

| Tool | Was es tut |
|---|---|
| `seal_design` | O-ring groove dimensions (depth, width, squeeze, fill) and ring size for a shaft, bore or face seal. |
| `seal_groove_create` | Cut an O-ring groove into an existing solid (a Part::Cut, the original stays unchanged) and add the O-ring. |
| `spring_create` | Create a spring as a solid: compression with closed ground ends, extension with end loops, torsion with straight legs. |
| `spring_design` | Calculate a compression, extension or torsion spring without creating it: rate, lengths, travel and stress at the load points, buckling and solid length (after EN 13906 with typical wire strength; check with the... |

## steelwork

| Tool | Was es tut |
|---|---|
| `steel_check` | Check bolt edge and pitch distances, room to fit the bolts and collisions of all steel parts. |
| `steel_cut_list` | Write saw list, plates, bolts, weight and paint area into a new spreadsheet. |
| `steel_end_plate` | Weld a base or end plate with bolt holes to one end of a member; reports distances that are too small. |
| `steel_gusset` | Bolt a gusset plate beside the webs of two members that meet at one end. |
| `steel_profile_create` | Create a steel member with its real cross section from one point to another; horizontal members stand web upright. |
| `steel_splice` | Splice two collinear I or U members end to end with bolted web plates; drills the webs. |

## valve

| Tool | Was es tut |
|---|---|
| `valve_create` | Create a valve as separate solids: poppet valve with body, cap, poppet and closing spring, or ball valve with body, ball and handle. |
| `valve_design` | Estimate a valve without creating it: free flow area, Kv, flow or pressure drop, closing force and a fitting spring. |
| `valve_set_opening` | Open or close a valve from valve_create: moves the poppet and compresses the spring, or turns ball and handle. |

## woodwork

| Tool | Was es tut |
|---|---|
| `cabinet_check` | Collisions between the panels (closed, doors open, drawers out) and dowel/fitting hole distances: to the edge, to each other and to the other face. |
| `cabinet_create` | Create a cabinet as separate panels in a group: sides, bottom, top, back in a groove, shelves, doors or drawers. |
| `cabinet_design` | Plan a cabinet without creating it: panel list with sizes and edge banding, weight and how far the shelves sag. |
| `wood_cut_list` | Write the cut list (quantity, length along the grain, width, thickness, edges) into a new spreadsheet. |
| `wood_joint` | Join two touching panels: drills both for dowels or cam fittings, slots them for biscuits, or cuts tenons or dovetails into them. |
| `wood_milling_create` | Lay flat panels on a raw board and create the CAM job for a 3-axis router: holes, grooves and outlines with holding tabs. |
| `wood_nesting` | Distribute the panels on raw boards in saw strips, per material and thickness, with the waste. |
