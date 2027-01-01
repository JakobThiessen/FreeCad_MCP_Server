# Version 2.0: Vertrag und Migration

Stand: 2026-12-26, gezaehlt auf Commit `86a41e9` (Release 1.10.1, Bridge-API 0.12.0). **Status: Vertrag bestaetigt (V1-V10 am 2026-12-26 wie empfohlen). V2a-V2e umgesetzt; Release 2.0.0 am 2026-12-27 unter Windows und Linux/WSL2 geprueft (Ergebnisse in [RELEASE_2.0.0.md](../releases/RELEASE_2.0.0.md)).**
Grundlage: [CONTRACTS.md](../CONTRACTS.md), [memory.md](../../memory.md), Regeln in [AGENTS.md](../../AGENTS.md).

## Ziel

1. **Ein Ergebnisformat:** Alle Tools antworten mit demselben Umschlag `ContractResponse` (`contract_version`, `status`, `data`, `references`, `warnings`, `error`).
2. **Pflicht-`doc_name`:** Kein Tool arbeitet mehr stillschweigend auf dem gerade aktiven Dokument.

Beides aendert bestehende Aufrufe, deshalb eine Hauptversion.

### Nicht in 2.0

- Keine neuen CAD-Funktionen, keine geaenderte Geometrie, keine geaenderten Einheiten.
- Die Nutzdaten der einzelnen Tools bleiben: `data` enthaelt die heutigen Felder unveraendert (einzige Umformung: `list_objects`).
- Keine Zusammenlegung doppelter Tools (V9). Toolnamen, Toolsets und Toolzahlen bleiben (219 Standard, 275 mit allen Opt-in-Sets).
- Kein Ersatzwert wie `doc_name="active"`. Wer das aktive Dokument meint, liest es mit `get_status` und nennt es.
- `execute_python` bleibt gesperrt wie heute (`FREECAD_MCP_ALLOW_RAW_PYTHON`).
- Das XML-RPC-Format zwischen Host und Addon (`{"result"}` / `{"error", "error_details"}`) bleibt.

## Zaehlung

**Zaehlregel.** Gezaehlt werden die Tools, die der Server mit allen Toolsets tatsaechlich registriert (`list_tools`), nicht Funktionen im Quelltext.

- *Strukturiert* ist ein Tool, wenn sein `outputSchema` das Feld `contract_version` enthaelt.
- *`doc_name` darf fehlen*, wenn das Eingabeschema `doc_name` kennt, es aber nicht unter `required` steht.

```python
# im Projektordner mit .venv\Scripts\python.exe ausfuehren; braucht kein FreeCAD
import asyncio, os, sys
os.environ["FREECAD_MCP_TOOLSETS"] = "all,bim,fem,procurement,cam,coordination"
sys.path.insert(0, "src")
from freecad_mcp import schema, server
tools = [t.model_dump(by_alias=True) for t in asyncio.run(server.mcp.list_tools())]
def props(t, key): return (t.get(key) or {}).get("properties", {})
other = [t["name"] for t in tools if "contract_version" not in props(t, "outputSchema")]
optional = [t["name"] for t in tools if "doc_name" in props(t, "inputSchema")
            and "doc_name" not in t["inputSchema"].get("required", [])]
print(len(tools), len(other), len(optional), set(optional) <= set(other))   # 275 127 119 True
print(sorted({schema.toolset_of(n) for n in other}))                        # core, part, partdesign, sketch
```

| Toolset | Tools | nicht strukturiert | `doc_name` darf fehlen |
|---|---|---|---|
| core | 80 | 30 | 22 |
| sketch | 47 | 46 | 46 |
| part | 30 | 30 | 30 |
| partdesign | 21 | 21 | 21 |
| assembly, techdraw, draft, mesh | 41 | 0 | 0 |
| **Standard zusammen** | **219** | **127** | **119** |
| bim, fem, procurement, cam, coordination | 56 | 0 | 0 |
| **Alle** | **275** | **127** | **119** |

- Alle 119 Tools gehoeren auch zu den 127. Die Opt-in-Tools sind schon heute strukturiert und verlangen `doc_name`, wo ein Dokument gemeint ist.
- **Abweichung zum Merkzettel:** Dort standen 126 statt 127. Dieselbe Regel ergibt auch auf den Staenden `15d592b` und `b2a601e` vom 2026-12-24 und auf 1.9.0 jeweils 127;
  es kam also kein Tool dazu. Welches Tool damals fehlte, ist nicht festgehalten.
- `capture_view` zaehlt mit, weil es kein `outputSchema` hat. Es liefert den Umschlag schon heute, aber nur als Text neben dem Bild.
- Zu den 119 kommt `save_document`: dort heisst der Parameter `name` und darf ebenfalls fehlen. **Ein Dokument wird damit bei 120 Tools neu Pflicht.**

## Umschlag in 2.0

```json
{"contract_version": "2.0", "status": "success", "data": {"name": "Box", "volume": 1000.0},
 "references": [{"document": "Teil", "object": "Box"}], "warnings": [], "error": null}
```

- Der Umschlag steht in `structuredContent` und als derselbe JSON-Text in `content[0]`. Bilder folgen als weiterer Inhaltsblock.
- `references` nennt das betroffene Objekt, sonst das Dokument. `warnings` uebernimmt vorhandene `data.warnings`; das Feld in `data` bleibt.
- `status` beschreibt den Aufruf. Ein gelesener Job mit `data.status="failed"` bleibt `status="success"` wie heute.

### Fehlerantworten

| Fall | Heute: 127 Tools | Heute: 148 strukturierte Tools | 2.0: alle |
|---|---|---|---|
| Fachfehler (z. B. Objekt fehlt) | `isError=true`, nur Text `FreeCAD error: ...`; Code, Zustand und Referenzen gehen verloren | `isError=false`, `status="error"`, `error.code` | `isError=true` **und** Umschlag mit `error.code`, `state`, `references` (V1) |
| Keine Verbindung, Zeitablauf | `isError=true`, Text | `isError=false`, `transport_error` bzw. `execution_timeout` | wie Fachfehler, Codes unveraendert |
| Eingabe passt nicht zum Schema, auch fehlendes `doc_name` | `isError=true`, Text des SDK | gleich | unveraendert: `isError=true` ohne Umschlag, Bridge wird nicht aufgerufen |
| `doc_name` fehlt bei direktem RPC-Aufruf | aktives Dokument | `invalid_arguments` | Addon meldet `document_required` (V4) |
| Dokument nicht offen | `document_not_found`, nur als Text | `document_not_found` | `document_not_found` im Umschlag |

Ausnahmen heute: `connect` und `get_status` melden eine fehlende Verbindung als normalen Text ohne `isError`; `capture_view` meldet Fehler als Text-Umschlag ohne `isError`.

**Warum V1 wichtig ist:** Wuerden die 127 Tools das heutige Verhalten der strukturierten Tools uebernehmen (`isError=false`), hielte jeder Aufrufer, der nur `isError`
prueft, einen Fehler fuer Erfolg. Das SDK (mcp 2.3.0) kann `isError=true` zusammen mit `structuredContent` senden; mit einem kleinen Testserver geprueft.

## Brueche je Tool

### Regelfall (117 Tools)

Heute: `doc_name` darf fehlen, Erfolg ist JSON-Text, Fehler ist Text. In 2.0: **`doc_name` ist Pflicht, das heutige JSON steht unveraendert in `data`, Fehler wie oben.**
Die Tabellen nennen je Tool die Felder; `?` = nur in bestimmten Faellen. Die Felder sind gegen die Antworten der V2c-Laeufe
geprueft (siehe "Stand V2c"). Abkuerzungen:

- **ST** (Skizzenstatus): `degrees_of_freedom`, `fully_constrained`, `solver_status`, `geometry_count`, `constraint_count`, `conflicting_constraint_indices`,
  `redundant_constraint_indices`, `partially_redundant_constraint_indices`
- **FO** (Form): `name`, `label`, `type`, `shape_valid`, `volume`, `num_faces`, `num_edges`, `num_vertices`, `num_wires`, `num_shells`, `num_solids`, `shape_type`, `closed`
- **FR** (PartDesign-Feature): `name`, `label`, `type`, `shape_valid`, `volume`, `volume_change`, `bounding_box`

#### Kern (20 Tools)

| Tool | `data` in 2.0 (= heutiges JSON) | `references` in 2.0 |
|---|---|---|
| `inspect_object` | `name`, `label`, `type`, `properties`, `shape` | `obj_name` |
| `delete_object` | `deleted` | Dokument |
| `set_placement` | `name`, `placement`, `position`, `quaternion` | `obj_name` |
| `move_object` | `name`, `position` | `obj_name` |
| `rotate_object` | `name`, `rotation`, `position`, `quaternion` | `obj_name` |
| `scale_object` | FO | `data.name` |
| `mirror_object` | FO | `data.name` |
| `set_view` | `view`, `document` | Dokument |
| `fit_view` | `status`, `document` | Dokument |
| `set_visibility` | `name`, `visible` | `obj_name` |
| `set_color` | `name`, `color` | `obj_name` |
| `set_transparency` | `name`, `transparency` | `obj_name` |
| `export_step` | `path`, `objects_exported`, `format`, `losses`, `warnings` | Dokument |
| `export_stl` | `path`, `objects_exported`, `facets` | Dokument |
| `import_step` | `path`, `document` | Dokument |
| `import_stl` | `path`, `document` | Dokument |
| `measure` | `name`, `volume`, `area`, `bounding_box`, `center_of_mass`? | `obj_name` |
| `undo` | `status`, `draft_wire_endpoint_repairs`?, `rebound_expressions`? | Dokument |
| `redo` | `status`, `draft_wire_endpoint_repairs`?, `rebound_expressions`? | Dokument |
| `export_obj` | `path`, `objects_exported`, `facets` | Dokument |

#### Skizze (46 Tools)

| Tool | `data` in 2.0 (= heutiges JSON) | `references` in 2.0 |
|---|---|---|
| `create_sketch` | `name`, `label`, `plane` | `data.name` |
| `sketch_add_line` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_rectangle` | ST, `geometry_indices` | `sketch_name` |
| `sketch_add_circle` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_arc` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_ellipse` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_bspline` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_point` | ST, `geometry_index` | `sketch_name` |
| `sketch_add_polygon` | ST, `geometry_indices` | `sketch_name` |
| `sketch_add_slot` | ST, `geometry_indices` | `sketch_name` |
| `sketch_move_point` | ST, `geometry_index`, `point_index` | `sketch_name` |
| `sketch_set_construction` | ST, `geometry_index`, `construction` | `sketch_name` |
| `sketch_delete_geometry` | ST, `deleted_geometry_index`, `deleted_constraint_count` | `sketch_name` |
| `sketch_add_external` | ST, `external_index`, `geometry_index`, `source` | `sketch_name` |
| `sketch_delete_external` | ST, `deleted_external_index` | `sketch_name` |
| `sketch_set_attachment` | ST, `support`, `map_mode`, `redirected_support`? | `sketch_name` |
| `sketch_trim` | ST, `source_geometry_index`, `geometry_count_before` | `sketch_name` |
| `sketch_extend` | ST, `geometry_index`, `point_index`, `increment` | `sketch_name` |
| `sketch_fillet` | ST, `geometry_indices` | `sketch_name` |
| `sketch_copy` | ST, `geometry_indices`, `clone` | `sketch_name` |
| `sketch_mirror` | ST, `geometry_indices` | `sketch_name` |
| `sketch_info` | ST, `name`, `geometries`, `external_geometries`, `constraints`, `attachment` | `sketch_name` |
| `sketch_constrain_coincident` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_tangent` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_perpendicular` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_parallel` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_equal` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_symmetric` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_horizontal` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_vertical` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_lock` | ST, `constraint_index`, `constraint_indices` | `sketch_name` |
| `sketch_constrain_block` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_distance` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_length` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_distance_x` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_distance_y` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_distance_x_between` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_distance_y_between` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_angle` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_angle_to_axis` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_radius` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_diameter` | ST, `constraint_index` | `sketch_name` |
| `sketch_constrain_point_on_object` | ST, `constraint_index` | `sketch_name` |
| `sketch_set_constraint_value` | ST, `constraint_index`, `value`, `unit` | `sketch_name` |
| `sketch_set_constraint_mode` | ST, `constraint_index`, `driving`, `active` | `sketch_name` |
| `sketch_delete_constraint` | ST, `deleted_constraint_index` | `sketch_name` |

#### Part (30 Tools)

| Tool | `data` in 2.0 (= heutiges JSON) | `references` in 2.0 |
|---|---|---|
| `part_box` | FO | `data.name` |
| `part_cylinder` | FO | `data.name` |
| `part_sphere` | FO | `data.name` |
| `part_cone` | FO | `data.name` |
| `part_torus` | FO | `data.name` |
| `part_wedge` | FO, `bounding_box_mm` | `data.name` |
| `part_helix` | FO, `length`, `turns`, `bounding_box_mm` | `data.name` |
| `part_shapestring` | FO, `font_file`, `bundled_font`, `area`, `bounding_box_mm` | `data.name` |
| `part_wire` | FO | `data.name` |
| `part_surface` | FO, `area`, `kind` | `data.name` |
| `part_face` | FO | `data.name` |
| `part_shell` | FO | `data.name` |
| `part_solid` | FO | `data.name` |
| `part_extrude` | FO | `data.name` |
| `part_revolve` | FO | `data.name` |
| `part_loft` | FO | `data.name` |
| `part_sweep` | FO | `data.name` |
| `boolean_fuse` | FO, `quality` | `data.name` |
| `boolean_cut` | FO, `quality` | `data.name` |
| `boolean_common` | FO, `quality` | `data.name` |
| `part_validate` | `name`, `quality`, `diagnostics` | `obj_name` |
| `part_section` | FO | `data.name` |
| `part_split` | FO, `num_parts`, `parts_volume`, `part_volumes` | `data.name` |
| `part_offset_2d` | FO | `data.name` |
| `part_offset_shape` | FO | `data.name` |
| `part_refine` | FO, `before`, `after` | `data.name` |
| `part_sew` | FO, `tolerance`, `healing_mode`, `before`, `after` | `data.name` |
| `part_repair` | FO, `changed`, `native_fix_reported`, `tolerance`, `max_tolerance`, `before`, `after` | `data.name` |
| `part_fillet` | FO, `selected_edges` | `data.name` |
| `part_chamfer` | FO, `selected_edges` | `data.name` |

#### PartDesign (21 Tools)

| Tool | `data` in 2.0 (= heutiges JSON) | `references` in 2.0 |
|---|---|---|
| `partdesign_body` | `name`, `label` | `data.name` |
| `partdesign_shapebinder` | `name`, `label`, `type`, `body`, `sources`, `shape_type`, `faces`, `edges`, `bounding_box` | `data.name` |
| `partdesign_datum` | `name`, `label`, `type`, `kind`, `support`, `attachment`, `attachment_offset`, `redirected_support`? | `data.name` |
| `partdesign_pad` | FR, `redirected_support`? | `data.name` |
| `partdesign_pocket` | FR, `redirected_support`? | `data.name` |
| `partdesign_revolution` | FR | `data.name` |
| `partdesign_groove` | FR | `data.name` |
| `partdesign_loft` | FR | `data.name` |
| `partdesign_sweep` | FR | `data.name` |
| `partdesign_hole` | FR, `diameter`, `depth_type`, `depth`, `cut_type`, `thread`? | `data.name` |
| `partdesign_fillet` | FR, `selected_edges` | `data.name` |
| `partdesign_chamfer` | FR, `selected_edges` | `data.name` |
| `partdesign_thickness` | FR | `data.name` |
| `partdesign_draft` | FR | `data.name` |
| `partdesign_linear_pattern` | FR, `originals`, `occurrences` | `data.name` |
| `partdesign_polar_pattern` | FR, `originals`, `occurrences` | `data.name` |
| `partdesign_mirrored` | FR, `originals` | `data.name` |
| `partdesign_multi_transform` | FR, `originals`, `transformations` | `data.name` |
| `partdesign_edit_feature` | FR, `body`, `tip` | `data.name` |
| `partdesign_subtractive_loft` | FR | `data.name` |
| `partdesign_subtractive_pipe` | FR | `data.name` |

### Sonderfaelle der 127 (10 Tools)

| Tool | Heute | 2.0 |
|---|---|---|
| `list_objects` | `doc_name` darf fehlen; JSON-**Liste** | `doc_name` Pflicht; `data = {"objects": [...]}`, weil `data` ein Objekt sein muss |
| `screenshot` | `doc_name` darf fehlen; nur ein Bild, kein Text | `doc_name` Pflicht; Umschlag mit `width`, `height`, `format`, danach das Bild |
| `capture_view` | `doc_name` schon Pflicht; Umschlag nur als Text, danach Bild; Fehler ohne `isError` | Umschlag auch in `structuredContent`; Reihenfolge Text, Bild bleibt; Fehler mit `isError=true` |
| `save_document` | `name` darf fehlen (aktives Dokument) | Parameter heisst `doc_name` und ist Pflicht (V3); `data` = `name`, `file_name`, `bytes` |
| `close_document` | `name` ist Pflicht | Parameter heisst `doc_name` (V3); `data` = `closed` |
| `create_document` | `name` = Wunschname, darf fehlen | Eingabe unveraendert, kein `doc_name` (Dokument entsteht erst); `data` = `name`, `label` |
| `open_document` | `path` | Eingabe unveraendert; `data` = `name`, `label`, `file_name`, `migrated_joint_viewproviders`? |
| `connect` | Text, auch bei Misserfolg ohne `isError` | Erfolg: `data` = `freecad_version`, `host`, `port`. Misserfolg: `status="error"`, `transport_error` (V7) |
| `get_status` | Zustand als JSON oder Text "Not connected" | immer `status="success"`; `data` = `connected`, `documents`, `active_document`; ohne Verbindung `connected=false` und leer (V7) |
| `execute_python` | JSON-Text `{"result": ...}`; gesperrt: Fehlertext | `data = {"result": ...}`; gesperrt: `raw_python_disabled`; kein `doc_name`, da freier Code |

### Die 148 heute schon strukturierten Tools

- Eingaben und `data` bleiben gleich. Es aendern sich `contract_version` (V2) und `isError=true` bei `status="error"` (V1). Das betrifft auch `execute_batch` bei
  `partial` oder `rolled_back`; die Schrittliste bleibt in `data`.
- **Ohne `doc_name` bleiben richtig** (kein Dokumentbezug oder Dokument steckt in den Argumenten): `execute_batch`, `start_batch_job` (je Schritt), `get_job`, `cancel_job`,
  `get_capabilities`, `get_console_log`, `resolve_subelement`, `measure_distance`, `measure_angle`, `check_interference` (in der Auswahl), `techdraw_list_templates`,
  `bim_inspect_ifc`, `cam_analyze_gcode` (Datei), `get_document_locks`, `get_activity_log`.

### Leise Aenderungen, auf die der Test achten muss

- **Unbekannte Argumente** werden vom SDK still ignoriert. `close_document(name=...)` scheitert in 2.0 daher mit "doc_name Field required", nicht mit "unbekanntes Argument".
- **Nicht endliche Zahlen** (`NaN`, `Infinity`) kann `json.dumps` heute als Text ausgeben. Im Umschlag werden sie zu `null`, und `warnings` nennt es (V2c).
- **Python-Signaturen:** Ein Pflichtparameter kann nicht hinter Parametern mit Standardwert stehen. MCP-Aufrufe sind benannt und nicht betroffen, Hosttests mit
  Positionsargumenten (`server.part_box(...)`) schon.
- **Groesse der Toolliste** (Zeichen JSON, gemessen): Standard heute 705.441; mit dem heutigen `outputSchema` fuer alle Tools 945.619 (+34 %); mit einem kompakten Schema
  566.311 (-20 %). Bei `basic`: 153.677 / 214.322 / 138.114. Daher V8.

## Migration

### Warnung schon in 1.x (Pruefergebnis: sinnvoll und kompatibel moeglich)

Der Host sieht selbst, ob `doc_name` fehlt; das Addon bleibt unveraendert. Vorschlag fuer 1.11.0:

- Fehlt das Dokument bei einem der 120 Tools, enthaelt das Ergebnis zusaetzlich `deprecation_warning` mit Text und Verweis auf 2.0. Mit `doc_name` bleibt die Antwort zeichengleich.
- `list_objects` (Liste) und `screenshot` (Bild) haben keinen Platz fuer ein Feld: Sie erhalten einen zweiten Textblock. Manche Clients zeigen ihn nicht an.
- Bei Fehlerantworten keine Warnung. `get_capabilities` kuendigt beide Brueche an, die Beschreibung von `doc_name` ebenfalls.
- Die Formataenderung selbst laesst sich nicht je Aufruf warnen; dafuer dienen Release-Text und Migrationsliste.
- Nur in Protokollmeldungen zu warnen reicht nicht: Ob ein Client sie anzeigt, ist nicht zugesagt.

### `execute_batch`

- **Eingabe unveraendert:** Jeder Schritt verlangt `doc_name` schon heute; `doc_name` in `arguments` ist verboten. `$ref` und Rollback bleiben.
- **Ergebnis:** gleiche Daten; neu sind nur `contract_version` und `isError=true` bei `status="error"`. `start_batch_job` und `get_job` wie oben.
- Die Pflichtpruefung im Addon darf Schritte nicht treffen, die ihr Dokument vom Stapel erhalten (eigener Test, auch atomar und als Job).

### Host, Addon und Bridge-API

| Host | Addon | Verhalten |
|---|---|---|
| 1.x (0.12.0) | 2.0 (1.0.0) | Aufrufe mit `doc_name` laufen; ohne `doc_name` `document_required`. `get_capabilities` meldet `mismatch` (gibt es schon) |
| 2.0 (1.0.0) | 1.x (0.12.0) | Aufrufe laufen, weil der Host `doc_name` immer sendet; `mismatch`-Warnung |
| 2.0 | 2.0 | `match` |

- Den Umschlag baut allein der Host. Das Addon braucht nur die Pflichtpruefung im GUI-Executor und die neue Versionsnummer.
- `save_document` und `close_document` behalten im RPC den Parameter `name`; der Host uebersetzt. So bleiben Sperren und Protokoll (`locks.NAME_ARGUMENT_OPERATIONS`) unveraendert.
- `document_required` gibt es schon bei fremden Dokumentsperren; in 2.0 gilt der Code immer. Die Sperrpruefung bleibt als zweite Sicherung.
- `freecad-mcp doctor` ruft das Addon direkt auf und meldet abweichende Versionen schon heute.

### Feste Aufrufer

Statische Zaehlung der Aufrufstellen mit Toolnamen in `tests/` und `scripts/` (Naeherung, Schleifen und Hilfsfunktionen zaehlen einfach):

- `tests/mcp_smoke.py`: 2453 Stellen, davon 1422 mit einem der 127 Tools. Bei 1259 geht es um eines der 120 Tools, bei hoechstens 578 davon steht kein Dokument im Aufruf;
  ein Teil bekommt es ueber eine Hilfsfunktion.
- Viele, aber nicht alle Hilfsfunktionen lesen schon beide Formate (Test auf `contract_version`). Direkte Zugriffe wie `json.loads(...content[0].text)["name"]` muessen umgestellt werden.
- Betroffen sind ausserdem: elf Opt-in-Gates (`bom_m1_m2`, `bom_m4`, `stage13a/13b/13e/13f`, `stage14a`, `stage15a-15d`), `stagea1`-`a3`, `stagec7d_*`,
  `live_addon_operations`, `job_process_loss` sowie `test_tool_contracts`, `test_approval`, `test_locks`, `test_batch`.
- Native Suite (`freecad_integration.py`): nur Aufrufe ueber den Executor ohne Dokument; das Format aendert sich dort nicht.
- Texte: README EN/DE, `USER_GUIDE.md`, `CONTRACTS.md`, Prompts und Ressourcen in `server.py`, Schematexte ("Legacy return shape preserved", "Omitted/null uses active document").
- Ausserhalb des Projekts: eigene Skripte, gespeicherte Anleitungen und abgeleitete Projekte. KI-Clients lesen die Schemas nach einem Neustart neu.

### Anleitung fuer Aufrufer (kommt in den Release-Text)

1. `doc_name` bei jedem Aufruf angeben (Name aus der Antwort von `create_document`/`open_document`).
2. Nutzdaten aus `structuredContent.data` lesen statt den Text zu parsen.
3. Fehler an `isError` erkennen, Ursache aus `structuredContent.error.code` lesen.
4. Host und Addon gemeinsam aktualisieren, FreeCAD und MCP-Client neu starten.

## Teilstufen

Jede Teilstufe einzeln und nur auf Auftrag. V2a und V2b brechen nichts und koennen auf `main` in 1.x erscheinen.

| Stufe | Inhalt | Messbare Abnahme |
|---|---|---|
| **V2a** Warnung (1.11.0), **umgesetzt 2026-12-26** | `deprecation_warning`, Ankuendigung in `get_capabilities` | 120 von 120 Tools warnen ohne Dokument (Hosttest ueber die Registrierung); mit Dokument Antwort zeichengleich; Zaehlung bleibt 275/127/119 |
| **V2b** Testgates vorbereiten, **umgesetzt 2026-12-26** | Eine gemeinsame Hilfsfunktion fuer beide Formate; alle Gates nennen `doc_name` | Alle Gates gruen auf 1.x; 0 Warnungen in den Protokollen, ausser in Tests der Warnung selbst; keine Pruefung entfernt |
| **V2c** Umschlag (Host), **umgesetzt 2026-12-26** | 127 Tools und Bilder auf den Umschlag, `isError`, `contract_version` 2.0, kompaktes Schema | Zaehlung 275/**0**/119; je Tool ein Erfolgs- und ein Fehlertest; `data` gleich dem heutigen JSON (Vergleich 1.x gegen 2.0); Toolliste nicht groesser als 708.925 Zeichen (Stand nach V2a) |
| **V2d** Pflicht-`doc_name` | Host-Schema, Umbenennung V3, Pflicht im Addon, Bridge-API 1.0.0 | Zaehlung 275/0/**0**; fehlendes Dokument: Schemafehler ohne Bridge-Aufruf, per RPC `document_required` und Modell unveraendert; beide Mischpaare aus der Tabelle geprueft |
| **V2e** Doku und Release 2.0.0 | Migrationsliste, README EN/DE, CONTRACTS, `RELEASE_2.0.0.md` | Vollstaendige Pruefung unten; Anleitung an einem Beispiel durchgespielt |

V2c und V2d erscheinen nur zusammen, damit Aufrufer einmal umstellen.

| Pruefung | V2a | V2b | V2c | V2d | V2e |
|---|---|---|---|---|---|
| Host und Ruff | ja | ja | ja | ja | ja |
| Native Suite 1.1.4 und 26.3.0 | - | wenn geaendert | - | ja | ja |
| Stage 12, ein Durchgang, 1.1.4 und 26.3.0 | ja | ja | ja | ja | - |
| Stage 12, zwei Durchgaenge, 1.1.4 und 26.3.0, Windows und Linux | - | - | - | - | ja |
| Elf Opt-in-Gates, Windows, beide Versionen | - | ja | ja | ja | ja |
| Elf Opt-in-Gates, Linux | - | - | - | - | ja (seit 1.9.0 offen) |
| `stagea1`-`a3`, `stagec7d`, `live_addon_operations` | - | ja | ja | ja | ja |
| `freecad-smoke` (GitHub oder lokal) | - | - | - | ja | ja |

Erscheint 1.11.0 als eigenes Release, gelten dafuer zusaetzlich die ueblichen Release-Pruefungen aus `AGENTS.md`. Alle Laeufe in eigenen FreeCAD-Instanzen.

## Entscheidungen (vom Benutzer am 2026-12-26 wie empfohlen bestaetigt)

| Nr. | Frage | Entscheidung |
|---|---|---|
| **V1** | Sollen alle Fehler `isError=true` **und** den Umschlag liefern? Aendert auch die 148 schon strukturierten Tools. | **Ja.** Sonst wuerden Fehler der 127 Tools fuer einfache Aufrufer wie Erfolg aussehen. |
| **V2** | `contract_version` fuer alle 275 Tools auf `2.0`? | **Ja**, ein eindeutiges Merkmal fuer Aufrufer. |
| **V3** | `name` bei `save_document` und `close_document` in `doc_name` umbenennen? | **Ja**, einheitlich. `create_document.name` bleibt, weil es ein Wunschname ist. |
| **V4** | Soll auch das Addon ein fehlendes Dokument ablehnen, mit Bridge-API `1.0.0`? | **Ja.** Sonst bleibt das aktive Dokument ueber direkte RPC-Aufrufe erreichbar. |
| **V5** | Vorher 1.11.0 mit Warnung veroeffentlichen? | **Ja**, die Warnung hilft auch beim Umstellen der eigenen Gates. |
| **V6** | Schalter in 2.0 fuer das alte Format? | **Nein.** Er verdoppelt die Tests; wer das alte Format braucht, bleibt auf 1.x. |
| **V7** | `connect`-Misserfolg als Fehler, `get_status` ohne Verbindung als Erfolg mit `connected=false`? | **Ja.** Nach dem Status zu fragen ist kein Fehler, ein gescheiterter Verbindungsaufbau schon. |
| **V8** | Kompaktes `outputSchema` fuer alle Tools statt des ausfuehrlichen? | **Ja.** Toolliste etwa 20 % kleiner statt 34 % groesser; die genaue Beschreibung steht in CONTRACTS. |
| **V9** | Doppelte Tools entfernen (`save_document`/`_safe`, `close_document`/`_safe`, `screenshot`/`capture_view`, `list_objects`/`_page`)? | **Nein, nicht in 2.0.** Hoechstens spaeter mit eigener Ankuendigung. |
| **V10** | V2c und V2d auf einem eigenen Branch, `main` bis dahin nur 1.x? | **Ja**, damit Korrekturen fuer 1.x moeglich bleiben. |

### Stand V2b

- Alle Gates lesen Ergebnisse ueber `tests/gate_client.py` (1.x und 2.0). `GateSession` bricht ab, wenn ein Aufruf das Dokument weglaesst; Tests des Rueckfalls selbst
  nutzen `document_omitted(...)` (derzeit nur `undo` in `live_agents_locks`). So koennen keine Warnungen unbemerkt zurueckkommen.
- `FREECAD_GATE_SIMULATE_V2=1` (nur in V2b, mit V2c entfernt) wandelte 1.x-Antworten vor dem Lesen in das geplante 2.0-Format. Das prueft die Gates, nicht den Server. Fehler der 127 Tools tragen dabei nur den
  Platzhalter `legacy_error`; deshalb besteht `live_agents_locks` diesen Zusatzlauf nicht (es erwartet `document_locked`), das klaert V2c.
- In V2c/V2d noch anzupassen: `contract_version == "1.0"` in `mcp_smoke.py` (zwei Stellen), Bridge-API-Nummern, `name` bei `save_document`/`close_document` (V3), der `undo`-Test in
  `live_agents_locks`, `tests/test_deprecation_v2a.py` und die Fehlercodes der bisherigen Textfehler (`error="tool"`, `"toolerror"`, `"text:..."`).

### Stand V2c

- Der Umschlag entsteht nur in `src/freecad_mcp/contracts.py`; `schema._serialized` macht daraus fuer jedes Tool das MCP-Ergebnis. Auch unerwartete Fehler im Host erhalten einen Umschlag:
  Verbindung `transport_error`, ungueltige Werte `invalid_arguments`, sonst `operation_failed`, jeweils `state="unknown"`.
- Zaehlung 275/0/119; Toolliste (Standard) 597.718 Zeichen, vor V2c 708.925.
- Referenzen fehlen, solange ein Aufruf das Dokument noch weglaesst (bis V2d), und bei `close_document`, weil das Dokument dann nicht mehr offen ist.
- `get_capabilities.data.contract_version` nennt die Fassung des Hosts, weil nur er den Umschlag baut.
- Feldabgleich ueber die Live-Antworten aller Gates: alle Referenzen stimmen; berichtigt sind `measure.center_of_mass` und `partdesign_hole.thread` (nur in bestimmten Faellen)
  sowie `occurrences`, das `partdesign_mirrored` und `partdesign_multi_transform` nie liefern.

### Stand V2d

- Umgesetzt 2026-12-26. 121 Tools verlangen `doc_name` als ersten Parameter; `save_document` und `close_document` nennen ihn jetzt `doc_name`, ueber RPC bleibt `name`.
  Zaehlung 275/0/0 (Standard 219/0/0); Toolliste (Standard) 596.324 Zeichen.
- Addon (Bridge-API 1.0.0): Fehlt das Dokument, antwortet es `document_required`, auch bei direktem RPC; `inspect_ifc` und `analyze_gcode` sind ausgenommen (arbeiten auf Dateien).
- `get_capabilities.deprecations` und die Warnung aus V2a sind entfernt.
- Geprueft (Windows, 1.1.4 und 26.3.0): beide Mischpaare gegen 4d5d0f9 (Bridge-API 0.12.0); native Suite 139/139; Stage 12 33/33 (24 im Hauptlauf, 9 nach einer Testkorrektur
  nachgeholt); 16 weitere Gates; `freecad-smoke` lokal 9/9. Nicht gelaufen: `live_agents_mouse`, Linux, zweiter Durchgang.

**Naechster Einstieg:** V2e (Doku, Release 2.0.0), nur auf Auftrag.
