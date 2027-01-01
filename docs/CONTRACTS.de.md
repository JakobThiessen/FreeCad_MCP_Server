# MCP-Vertrag 2.0

[English](CONTRACTS.md) | **Deutsch**


Seit Release 2.0.0 gelten die Abschnitte "Antworten und Fehler" fuer **alle** Tools. Aeltere datierte Abschnitte beschreiben Stufen und Werkzeuge; wo sie ein anderes Ergebnisformat
oder ein weglassbares Dokument nennen, ist das ueberholt.

## Stufen 2 bis 11

Stand: 2026-10-10. Implementierte Stufen 2 bis 11 und Teilnachweis 12a aus
[AGENTS.md](../AGENTS.de.md); Gesamtabnahme Stufe 12 bleibt offen.
Teststand und offene Gates: [memory.md](../memory.de.md).
Dieser additive Vertrag umfasst Schemas, Referenzen, Transaktionsbesitz,
Vorschau und begrenzte Batchausfuehrung. Die Alt-API bleibt dokumentiert.

## Stufe 12: Teilnachweis 2026-10-10

Normalmodus: `execute`/`execute_python` lehnen mit `raw_python_disabled` ab;
private, fremde oder importierte RPC-Ziele mit `rpc_not_allowed`, unzulaessige
Jobziele mit `job_operation_not_allowed`. Nur exakt der Prozess-Opt-in
`FREECAD_MCP_ALLOW_RAW_PYTHON=1` aktiviert freien Entwicklercode. Keine Sandbox.
113 Negativchecks je Lauf pruefen direkte RPC-, MCP-, Job-/Batch- und
Expression-/Spreadsheetpfade. Native Spreadsheet-Zellen koennen `=import os`
als maskierten Literaltext speichern; dies ist keine Ausfuehrung. Ausfuehrbare
Funktionsausdruecke werden abgewiesen. Zulaessige Texte sind nicht generell verboten.

`capture_view` erhaelt jetzt die Orientierung des vorher aktiven Fremddokuments
explizit und pausiert dessen Kameraanimation waehrend des GUI-Wechsels.
Native Assembly-Gelenke erhalten bei Erzeugung ihren `ViewProviderJoint`, damit
FCStd-Restore/zweiter Edit/Recompute keinen numerischen Proxyplatzhalter aufruft.
API/Schemas und Versionen bleiben 0.11.0/0.1.0; geladenen Code per Hash pruefen.
Neue Dateien profitieren vom Fix; eine Migration bereits fehlerhaft gespeicherter
Gelenk-ViewProvider ist nicht implementiert und bleibt offen.

30 vorhandene MCP-Gates bestanden auf GUI 1.1.1; daraus folgt keine vollstaendige
V-Abdeckung. Der genaue Restumfang und isolierte Installationsteil stehen in
[COVERAGE.md](archive/COVERAGE.md). Gesamtabnahme und Benutzerfreigabe bleiben offen.

## Werkzeuge und Referenzen

### Mesh und Austausch: 11b/11c auf FreeCAD 1.1.1 und 1.1.4 geprueft

Sieben additive Werkzeuge, insgesamt 194 registrierte Tools; Bridge 0.11.0 und
Paket 0.1.0 unveraendert. ContractResponse, explizite Dokument-/Objekt-Names,
GUI-Executor, keine freie Codeausfuehrung oder neue Batchoperationen.
mesh_editing/structured_exchange gelten nur fuer die geprueften GUI-Patches
1.1.1 und 1.1.4 (1.1.4 seit W2); andere Patches sind ungeprueft.

| Werkzeug | Eingaben und Ergebnis |
| --- | --- |
| mesh_create | 1..100000 Dreiecke mit je drei endlichen XYZ-mm-Punkten; natives Mesh::Feature und Diagnose. |
| mesh_inspect | Facetten/Punkte/Komponenten, globale BBox, Flaeche/Volumen, Abschluss/Orientierung, doppelte/degenerierte Facetten, Rand-/Nonmanifoldkanten, Normalen, Selbstschnitte und ungueltige Punkte. |
| mesh_from_shape | Absolute lineare Abweichung in mm, Winkel in rad bis pi, Relative=False; globale statische Triangulation mit angewandten Optionen. |
| mesh_repair | Duplikate/degenerierte Facetten entfernen, native Normalenkorrektur; max_hole_edges 0..10000, 0 deaktiviert Lochfuellung; Flaechentoleranz in mm2, require_closed; Diagnose vor/nach, entfernte Facetten und Grenzen. |
| mesh_to_shape | target shape/solid, positive mm-Toleranz; valide statische facettierte BRep. Solid nur fuer eine geschlossene, konsistent nach aussen orientierte Komponente ohne die diagnostizierten Defekte. |
| exchange_export | Explizite eindeutige Auswahl 1..100 Names; absoluter Pfad mit passender Endung, diskriminierte Optionsobjekte, overwrite=False. |
| exchange_import | Explizites Zieldokument, absoluter Pfad, Format und mm-Annahme; neue Referenzen, gezielte Geometrie/Metadaten und Verlustwarnungen. |

Mesh-Reparatur ersetzt das Original erst nach erfolgreicher Zielpruefung und
laeuft in einer eigenen Undo-Transaktion. Nonmanifold, ungueltige Punkte und
Selbstschnitte sind ausserhalb des Reparaturvertrags. Keine allgemeine Heilungs-
oder Reverse-Engineering-Zusage. Konvertierungen sind statisch, ohne
parametrische Quellabhaengigkeit. Parent-/Mesh-Placement geht genau einmal in
globale Messung, Konvertierung und Export ein. Native Mesh.Volume ist auf der
geprueften Version unsigned; Orientierung nutzt signiertes Facettenvolumen.
Strukturierte Fehler koennen additiv error.diagnostics enthalten.

STEP verlangt step_schema AP214/AP242; AP214IS/AP242DIS und mm werden intern
gesetzt und bestehende native Einstellungen auch bei Fehlern restauriert.
Der wirkliche FILE_SCHEMA-Header wird geprueft, kein stiller Downgrade.
Geprueft: zwei unterschiedlichfarbige Links, Labels, globale Placements,
8000 mm3 je Solid und ein Container mit zwei Kindern je Schema. App::Part und
einfache Dokumentgruppen werden als statische native Baugruppenknoten exportiert.
Uniforme geerbte Objekt-RGB sind nachgewiesen; per-Face-Paletten und eigene
Link-Farbueberschreibungen sind ungeprueft. Featurebaum, externe Linkidentitaet,
Expressions, Constraints und Gelenke gehen verloren und werden nicht versprochen.

STL verlangt encoding ascii/binary; OBJ importiert/exportiert Dreiecksmeshes.
Beide erlauben absolute linear_deflection/angular_deflection in mm/rad,
Defaults 0.1/0.5. Einheiten sind explizit mm, da Meshdateien keine verlaessliche
Einheit tragen. Keine Materialien, Texturen, Farben oder Baugruppen zugesagt.
DXF/SVG: Linien, offene/geschlossene Polylinien, Kreis/Bogen in globalem XY,
Z=0. DXF nutzt native Kantensortierung zur statischen Wire-Rekonstruktion;
Quellsegmentierung/Labels gehen verloren. SVG normalisiert die native XML-
Huelle auf mm und CAD-Koordinaten; kreisfoermige native Ellipsen werden nur
bei gleichen Halbachsen innerhalb 1e-7 mm als Kreis erkannt. Keine echte
Ellipse-/Spline-/3D-/Text-/CSS-/Bild-/Layout-Roundtripzusage.

Import maximal 64 MiB und 1000 erzeugte Objekte; Mesh maximal 100000 Facetten.
Fehlerhafte Imports rollen die eigene Dokumenttransaktion zurueck. Export
verweigert fremde offene Dokument-/Anwendungstransaktionen, arbeitet in einer
eigenen temporaeren Kopie und veraendert nicht die Quellobjekte. App-/GUI-
Aktivdokument und Auswahl werden restauriert. Staged Datei im Zielverzeichnis,
atomare No-Clobber-Publikation bzw. expliziter Replace; Fehler hinterlassen
keine neue Zieldatei. Dateien sind nicht per Dokument-Undo rueckgaengig.
Legacy export_step/export_stl/export_obj bleiben kompatibel; explizite neue
Formatoptionen laufen ueber exchange_export, nicht ueber deren native Defaults.

### Draft: Teilstufe 11a auf FreeCAD 1.1.1 und 1.1.4 geprueft

Fuenf additive Werkzeuge verwenden `ContractResponse`, explizite Dokumente,
den GUI-Executor und eigene Dokumenttransaktionen. `draft_modeling=true` gilt
nur mit GUI auf den geprueften Patchversionen 1.1.1 und 1.1.4 (seit W2);
`options.draft` beschreibt
Varianten und Grenzen. Kein neuer Release: insgesamt 194 Tools, Bridge 0.11.0/Paket 0.1.0.

| Tool | Vertrag |
| --- | --- |
| `draft_create_element(doc_name, spec, name="DraftElement")` | Native Linie, offener/geschlossener Wire, Rechteck, Kreis, Bogen, Text oder Custom-Label; diskriminierter `kind`, keine freien Methoden oder Codefelder. `name` setzt das Label; den nativen internen Name aus der Antwort fuer Folgeaufrufe verwenden. |
| `draft_edit_element(doc_name, obj_name, spec)` | Vollstaendige Spezifikation derselben Art; Identitaet und Parametrik bleiben erhalten. Weggelassene optionale Werte werden auf Defaults gesetzt, kein partieller Patch. Abhaengige strukturierte Arrays werden nach Recompute validiert. |
| `draft_create_array(doc_name, base_name, spec, name="DraftArray")` | Native nichtverschmolzene Ortho-/Polararrays einer gueltigen, recomputeten gleichdokumentigen Shape; Quellsichtbarkeit bleibt erhalten. Quellen ohne Shape (z.B. Text) unzulaessig. |
| `draft_edit_array(doc_name, obj_name, spec)` | Vollstaendige Spezifikation derselben Arrayart, ohne Quellenwechsel. |
| `draft_inspect(doc_name, obj_name)` | Gezielte native Referenz/Art, Placement, Geometriekennwerte oder Text sowie Quellenreferenz/Instanzzahl; kein Recompute. Globale analytische BBox ueber `optimalBoundingBox(False, False)`. |

Koordinaten/Einheiten: alle Laengen und Textgroessen in mm; elementlokale
XYZ-Punkte werden durch `placement.position` (dokumentglobal, Default Null)
und normiertes Quaternion XYZW (Default Identitaet) transformiert. Label-
`target_point`, Array-Zentrum und Array-Achse sind dokumentglobal. Nur endliche
echte Zahlen, keine Booleans. Linie verlangt zwei verschiedene Punkte; Wire
2..256 (geschlossen mindestens 3), ohne doppelte Nachbarpunkte oder explizit
wiederholten Abschluss. Rechteckseiten/Radius/Textgroesse strikt positiv.
Bogen: Grad, `0 <= start_angle < end_angle <= 360`, Sweep kleiner als 360.
Text/Custom-Label: 1..32 nichtleere Zeilen bis je 4096 Zeichen, Defaultgroesse
3.5 mm; Label verlangt einen Zielpunkt. Native ViewObject.FontSize fuer beide.

Ortho: drei ganzzahlige XYZ-Anzahlen je 1..1000, Produkt hoechstens 1000;
signierte Achsabstaende, fuer wiederholte Richtungen nicht null. Polar: Anzahl
1..1000, Winkel `(0,360]` Grad, nichtnuller beliebiger XYZ-Achsenvektor. Beide
bleiben native parametrische Arrays mit `Fuse=false` und ohne Link-Modus;
Quellenaenderungen propagieren. Draft-Mutationen aktivieren voruebergehend nur
ihr Zieldokument und restaurieren App-/GUI-Aktivdokument und GUI-Auswahl nach
Transaktion und GUI-Update. Fremde Dokument-/Anwendungstransaktionen werden
abgelehnt, nicht uebernommen.

Native Draft-Wires/Linien schreiben in `onChanged` den ersten/letzten Punkt aus
globalem `Start`/`End` mit dem gerade gueltigen Placement neu. Undo/Redo/Abbruch
stellen Eigenschaften in nicht festgelegter Reihenfolge wieder her; unter FreeCAD
1.1.4 verschob das reproduzierbar einen Endpunkt um das Placement-Delta. `undo`,
`redo` und der Transaktions-Rollback korrigieren vor dem Recompute nur diese
exakte Signatur (Placement und Endpunkt durch die Wiederherstellung geaendert,
Punkt entspricht dem alten Placement); `undo`/`redo` melden betroffene Objekte
additiv in `draft_wire_endpoint_repairs`. Manuell geaenderte Placements ohne
Recompute bleiben unberuehrt.

Bearbeiten/Inspektion sind auf die mit diesen Werkzeugen erzeugten nativen
Objekte begrenzt (`MCPDraftKind`, fuer Arrays `MCPDraftSource`, schreibgeschuetzt).
Fehlende/gewechselte Quelle liefert `draft_reference_lost`; keine stille
Neuzuordnung. Referenzen sind interne Names, keine UUIDs: identisch benannte
Ersetzung ist nicht erkennbar. Loeschen nutzt unveraendert `delete_object`
bzw. `preview_delete`/`delete_objects`; abhaengige Quellen nicht implizit
kaskadierend loeschen. Diese Altwerkzeuge koennen MCP `isError=true` liefern;
Draft-Domainfehler sind strukturierte `ContractResponse`-Fehler. Keine neuen
Batchoperationen. Kein vollstaendiger Draft-Befehlskatalog oder Dynamic-Label-
Ausdrucksvertrag. Nachweis: native Geometrie, XYZ-/Polarachsen X/Y/Z, GUI-
Isolation, zweimal echter MCP-Normalmodus; Artefakte in [memory.md](../memory.de.md).
Der historische 11a-Nachweis prueft FCStd; die separate 11b/11c-Abnahme steht in ACCEPTANCE und memory.md.

### TechDraw: A5 unter FreeCAD 1.1.1 und 1.1.4 abgenommen

Vierzehn additive Tools verwenden `ContractResponse` und den GUI-Executor:

| Tool | Vertrag |
| --- | --- |
| `techdraw_list_templates()` | Mitgelieferte SVG-Namen relativ zum nativen Templates-Verzeichnis, einschliesslich Unterordnern. |
| `techdraw_create_page(doc_name, template, name="Page")` | Explizites Dokument; benannte Vorlage oder vertrauenswuerdiger absoluter SVG-Pfad. Relative Pfade bleiben im Templates-Verzeichnis; SVG verlangt positive explizite mm-Breite/-Hoehe bis 2000 mm. Native DrawPage/DrawSVGTemplate, Massstab 1. |
| `techdraw_create_view(doc_name, page_name, source_names, direction, x, y, scale=1, name="View")` | Native DrawViewPart; 1..32 eindeutige gleichdokumentige Shape-Quellen; nichtnuller dokumentglobaler Richtungsvektor. Papiermittelpunkt x/y in mm vom linken unteren Eck; positiver Papier-/Modell-Massstab. |
| `techdraw_inspect_page(doc_name, page_name, check=false)` | Gezielte Referenzen, Papier, Template-Texte, Ansichten, Quell-/Projektions-Boundingboxen, Kantenanzahl und Warnungen; kein Recompute. `check=true` ergaenzt `completeness`: `findings` (`kind`, `severity`, `object`, `why`, `heuristic`) und `coverage` (geprueft, nicht geprueft, auf dieser Seite uebersprungen). Verlorene/veraltete Referenzen werden dann gemeldet (`current=false`, `validation_error`, keine Ansichtsdaten) statt abzulehnen. Arten: page_without_views, page_without_template, view_source_lost, view_not_current, view_without_geometry, dimension_reference_broken, dimension_text_overridden, view_off_paper, text_off_paper, views_overlap, view_overlaps_title_block, circle_without_dimension, arc_without_dimension, overall_extent_missing, view_without_dimension, title_block_empty, title_block_sample_text. Teilweise Heuristiken; ein leeres Ergebnis ist keine Zusage, dass die Zeichnung vollstaendig ist. |
| `techdraw_update_page(doc_name, page_name)` | Expliziter Recompute und nativer Projektionsabschluss, danach Inspektion. |
| `techdraw_set_layout(doc_name, page_name, view_name=null, x=null, y=null, scale=null, rotation=null, texts=null, hidden_lines=null, center_marks=null)` | Ansicht muss zur Seite gehoeren; Papiermittelpunkt innerhalb Blatt, Rotation in Grad, positiver Massstab. Ohne Ansicht nur Seitenmassstab bzw. bekannte Template-Schriftfeldschluessel; 1..100 Texte bis je 4096 Zeichen. Benutzerdefinierte Ansichtsmasstaebe bleiben unabhaengig vom Seitenmassstab. `hidden_lines` zeigt verdeckte Kanten (vor dem Bemassen setzen), `center_marks` zeichnet bzw. entfernt Strichpunkt-Mittelkreuze auf allen sichtbaren Vollkreisen; beides braucht `view_name` einer Modellansicht. `set_color`/`set_transparency` wirken auf `App::Link` (Baugruppen-Komponenten) als Material-Override des Links. |
| `techdraw_export_page(doc_name, page_name, path, format, overwrite=false)` | Nur native PDF-/SVG-Ausgabe einer validierten nichtleeren Seite; absoluter formatpassender Pfad, vorhandener Elternordner. Ausgabe im Zielverzeichnis zwischengespeichert und validiert, danach No-Clobber-Hardlink bzw. explizites `os.replace`. |
| `techdraw_create_projection_group(doc_name, page_name, source_names, direction, x, y, scale=1, name="ProjectionGroup")` | Native First-angle-Gruppe Front/Top/Right; Kinder liefern absolute Papierpositionen. Quellenvertrag wie Einzelansichten. |
| `techdraw_create_section(doc_name, page_name, base_view, origin, normal, x, y, scale=1, name="Section")` | Gleichseitige Basisansicht; Ursprung dokumentglobal in mm, nichtnuller Normalenvektor senkrecht zur Basisblickrichtung; nativer orthogonaler Schnitt. |
| `techdraw_create_detail(doc_name, page_name, base_view, anchor, radius, x, y, scale=2, name="Detail")` | Native Detailansicht; Anchor XY in unskalierten Basisansichts-mm mit Y nach unten, positiver Clipradius in Modell-mm. Native Clipkontur hat in den Fixtures 1 Prozent Zugabe. |
| `techdraw_list_geometry(doc_name, page_name, view_name)` | Ausgegebene native Edge0/Vertex0-Indizes inklusive verdeckter Geometrie und Kreismittelpunkten, Revision, Laenge/Radius/Zentrum/Punkte; unskalierte Ansichts-mm, Y nach unten. Anders als 1-basierte Modell-Subelemente. |
| `techdraw_create_dimension(doc_name, page_name, kind, selections, x, y, name="Dimension")` | length/distance/distance_x/distance_y/diameter/radius/angle; 1..2 ausgegebene DrawingSelections derselben Ansicht mit aktueller Revision. Kreis fuer Durchmesser/Radius, zwei Geraden fuer Winkel. Native projizierte References2D, Arbitrary=false; Zahlenwert in mm bzw. Grad. |
| `techdraw_create_annotation(doc_name, page_name, text, x, y, size=3.5, name="Annotation")` | 1..32 nichtleere Zeilen bis je 4096 Zeichen; Papierposition/Textgroesse in mm. Bearbeiten typisiert ueber set_properties: Text und TextSize. |
| `techdraw_create_leader(doc_name, page_name, view_name, points, name="Leader")` | 2..32 XY-Wegpunkte in ansichtslokalen Papier-mm, Y nach oben (die nativen WayPoints zaehlen Y nach unten); expliziter gleichseitiger LeaderParent. Bearbeiten typisiert ueber WayPoints als XYZ-Vektorliste. |
| `techdraw_create_bom_table(doc_name, page_name, bom_name, x, y, cell_range=null, row_height=7, text_size=null, line_width=0.35, refresh=true, name="BOMTable")` | Native `TechDraw::DrawViewSpreadsheet` einer `Assembly::BomObject` oder eines Spreadsheets, an die Quelle gebunden (Kennung `MCPTableSource`; Quelle entfernt -> `drawing_reference_lost`). x/y = Tabellenmitte in Papier-mm (im GUI-SVG-Export gemessen). Massstab so, dass die erste Zeile `row_height` mm hoch ist (2..30); Spaltenbreiten im Verhaeltnis des Blatts (BOM: gleich breit, FreeCAD setzt Breiten beim Refresh zurueck). TechDraw druckt Tabelleneinheiten als 96-dpi-Pixel (1 Einheit = 25,4/96 mm x Scale). `text_size` 0,1 mm bis 90 % der Zeilenhoehe (null = halbe Zeilenhoehe), `line_width` 0,05..5 mm. `cell_range` `A1:D12`, Standard belegter Bereich, hoechstens 200 x 26 (`limit_exceeded`); leeres Blatt `empty_bom`; Tabelle ausserhalb des Papiers `layout_out_of_paper` (Schriftfeld/Ansichten werden nicht geprueft). `refresh=true` aktualisiert eine BOM vorher ausserhalb des Undo-Verlaufs (wie `assembly_get_bom`), fuer einfache Spreadsheets wirkungslos (Warnung). Eigene Transaktion, ein Undo-Schritt; fremde offene Transaktion: `transaction_conflict`. `techdraw_inspect_page` liefert `tables` (Quelle, Bereich, Kopfzeile, Groesse/Lage in mm), `techdraw_set_layout` verschiebt Tabellen und erlaubt `scale`. |
| `techdraw_create_balloons(doc_name, page_name, view_name, bom_name, items=null, assembly_name=null, level="top", positions=null, anchors=null, shape="Circular", end_type="Dot", shape_scale=1, refresh=true, name="Balloon")` | Native `TechDraw::DrawViewBalloon` je BOM-Zeile (Text = Index; `level="detail"` auch Zeilen der Unterbaugruppen wie `3.1`, sonst nur oberste Ebene) an der ersten Komponente, auf einer Ansicht der Baugruppe (sonst `not_in_view`); Anker = projizierter Bounding-Box-Mittelpunkt, Blasen automatisch auf einem Rahmen um die Ansicht oder je Index in `positions` (Papier-mm); eine Transaktion nach dem BOM-Refresh. Antwort `balloons`, `unmatched`, `unplaced`, `skipped_nested`; Fehler `balloon_exists`, `not_in_view`, `empty_bom`, `column_missing`, `limit_exceeded`, `transaction_conflict`, `invalid_arguments`. Keine Verdeckungspruefung. |
| `techdraw_update_bom_annotations(doc_name, page_name, bom_name, refresh=true, relayout=false)` | Aktualisiert BOM, Tabellen und die MCP-Balloons der BOM (Anker und Index-Text ueber den BOM-Namen); Blasen bleiben ausser bei `relayout`. Antwort `updated` (`moved`, `renumbered`), `orphaned` (bleiben bestehen), `rows_without_balloon`. |

Der Vertrag meldet `techdraw_pages` und nur auf den geprueften GUI-Patchversionen
1.1.1 und 1.1.4 `techdraw_drawings=true`; `tested_versions` nennt genau diese
beiden Versionen. Die frische 1.1.1-10b/A5-Abnahme ist separat dokumentiert;
andere Patchversionen und Betrieb ohne GUI erhalten keine 10b-Zusage.
Bridge-API 0.11.0 und Paketversion bleiben unveraendert; dieser
Arbeitsbaum ist kein neuer Release und kein Update der Standardinstallation.

Mutationen nutzen vorhandene Dokumenttransaktionen. Eine bereits aktive fremde
Anwendungstransaktion wird auch bei einem anderen Zieldokument abgelehnt.
Nach Commit/Rollback wird nur die beim eigenen `openTransaction` erfasste,
noch unveraenderte globale Transaktions-ID geschlossen. Auch leere Updates
duerfen keine eigene globale ID fuer spaetere GUI-Recompute-/Redraw-Aufrufe
hinterlassen. Fremde IDs werden weder uebernommen noch geschlossen.
Fehlende Vorlage und
ungueltige Eingaben liefern strukturierte Fehler und eigenen Rollback.
`MCPSourceNames` erhaelt erwartete Quellnamen im FCStd; geaenderte/entfernte
Source-Verknuepfungen liefern `drawing_reference_lost`. Wiederverwendete Namen
sind keine UUID-Identitaet; manuell erstellte Ansichten ohne diese Provenienz
und andere als die oben genannten Ansichtstypen liefern `unsupported_feature`.
Nicht aktualisierte Quellen/Ansichten liefern `geometry_not_ready` bzw.
`drawing_not_ready`; es gibt keine Neuzuordnung verlorener Modellreferenzen.

Exakte native HLR laeuft im GUI asynchron. Der interne Abschluss nutzt zwei
Waits auf FreeCADs globalen Qt-Threadpool, je maximal 10 Sekunden, mit
GUI-Ereignisverarbeitung ohne Benutzereingaben. Quellenmutationen werden vor
dem eigenen Commit nachgefuehrt. Das kann auch andere native Pooljobs abwarten;
es ist weder isolierte Jobsteuerung noch eine harte Gesamtzeit-/Abbruchgarantie.
Kernelarbeit und ein moeglicher Rollback bleiben nicht sicher abbrechbar.

Die frueheren Transaktionsreste nach Quellen-Undo bzw. PDF sind im vollstaendigen
MCP-Doppelrun nicht mehr reproduzierbar. Die native Spur zeigte nach Undo eine
erneut geoeffnete alte `MCP: update_page`-ID; der eigene globale Abschluss
behebt den Rest, ohne den Fremdtransaktionsschutz zu umgehen. Bestehende Dateien
bleiben ohne `overwrite=true` geschuetzt; Dateiveroeffentlichung und
Dokumentrollback sind getrennt, bereits publizierte Dateien werden nicht
automatisch entfernt. Auf Dateisystemen ohne Hardlink-Unterstuetzung kann
No-Clobber-Publikation mit `file_write_failed` scheitern.

Dimensionen persistieren erwartete References2D, nativen Typ und eine geordnete
Geometrie-Rangsignatur der Kanten/Punkte/Kreiszentren/-radien. Verlorene Referenzen,
Arbitrary, Typ/Messmodus und geaenderter LeaderParent: drawing_reference_lost;
geaenderte Projektionsnachbarschaft: drawing_reference_stale. Keine Neuzuordnung;
konservative Ablehnung kann auch sinnvolle Aenderungen treffen. Neu erzeugen
erst nach expliziter Auswahl. 48->58->59 und FCStd-Reopen sind belegt, keine
universelle Topologieidentitaet. projected_bbox_mm ist unskaliert; gedruckte
Groesse ist Boundingbox mal Scale. Manuelle Kindpositionen via set_layout
deaktivieren AutoDistribute, damit Recompute das Layout nicht ueberschreibt.
Text-/Leader-/FormatSpec-Edits nutzen typisierte Eigenschaften; feste Zahlen
duerfen keine Modellbindung ersetzen. Export lehnt auch fremde globale
Transaktionen in anderen Dokumenten ab und erhaelt deren ID/Dateien.

Keine automatische Blattbelegung/Ueberlappungspruefung;
nur der Ansichts-Mittelpunkt wird auf Blattgrenzen geprueft. A5 besteht auf beiden
geprueften Versionen je zweimal 125 frische MCP-Aufrufe, Einseiten-A4-PDF/SVG, fuenf vermessene Konturen, sechs
native Masse und visuelle Pflichttextpruefung. Der feste Renderer in
`tests/mcp_smoke.py --stage10b-only` braucht lokal PyMuPDF im Host, nicht im
Server/FreeCAD. Konturen: 0,5 mm Strichtoleranz; Papier: 0,15 mm PDF-Rundung.
Keine Pixelidentitaet/identische Schriftfamilie beider nativen Exporter zugesagt.
`tests/mcp_smoke.py --stage10a-only --stage10a-render` benoetigt fuer den
optionalen Render-Gate PyMuPDF in der Host-Testumgebung, nicht im Server oder
FreeCAD. Rasterkonturen werden mit 0,8 mm Strichbreiten-/Rastertoleranz geprueft,
Papierabmessungen mit 0,15 mm PDF-Rundungstoleranz. Siehe
[ACCEPTANCE.md](archive/ACCEPTANCE.md) und [memory.md](../memory.de.md).

### Freigabedialoge (C7d, opt-in, Vertragserweiterung ohne Versionsanhebung)

- `FREECAD_MCP_CONFIRM=off|destructive|all` (Prozessumgebung von FreeCAD, Standard `off`; unbekannter Wert wirkt wie
  `destructive`). `destructive` fragt vor `delete_object(s)`, `close_document*` mit `discard_changes=true`,
  `save_document*` mit `overwrite=true` auf eine vorhandene Datei, `export_*` auf eine vorhandene Datei und Code im
  Entwicklermodus; `all` zusaetzlich vor jedem dokumentaendernden Aufruf. Der Dialog laeuft auf dem GUI-Thread und
  blockiert den GUI-Executor bis zur Antwort; atomare Batches rollen bei Ablehnung eines Schritts komplett zurueck.
- Fehler `approval_denied` / `approval_timeout` (Zustand `unchanged` bzw. `rolled_back`). Zeitlimit
  `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` (Standard 20 s, 1..3600), stets mindestens 5 s kleiner als das GUI-Timeout, damit
  der Dialog vor dem Client-Timeout endet. `get_capabilities.approval` meldet Modus, Zeitlimit und die Liste.
- `FREECAD_TEST_CONFIRM=allow|deny` entscheidet ohne Dialog und ist nur fuer automatische Gates gedacht. Kein
  Zugriffsschutz: wer den FreeCAD-Prozess steuert, kann den Modus abschalten.

### Versionsaudit: Bridge 0.11.0

- `execute`/`execute_python` sind standardmaessig gesperrt, Code
  `raw_python_disabled`. Einzig `FREECAD_MCP_ALLOW_RAW_PYTHON=1` in der
  FreeCAD-Prozessumgebung aktiviert den nicht sandboxed Entwicklermodus.
  Registrierung bleibt erhalten; Clients muessen Fehler pruefen.
  `get_capabilities` meldet diesen Zustand wahrheitsgemaess. Lokale Clients
  sind weiterhin eine Vertrauensgrenze; es gibt keine Authentifizierung.
- Nicht lokal definierte oder private RPC-Ziele liefern `rpc_not_allowed`.
  Jobkapazitaet wird vor Queue-Einreichung geprueft: `job_capacity` startet
  keinen unerfassten Auftrag. Bereits laufende Jobs bleiben unabbrechbar.
- RPC `get_version` erhaelt die Patchversion; `get_capabilities` weiterhin
  alle vorhandenen Buildfelder.
- `techdraw_scrub_edges(doc_name, edges, name="ScrubbedEdges")` verlangt
  1..256 `SubelementSelection`-Kanten aus demselben expliziten Dokument.
  Revisionen und dokumentglobale Transformation werden vor Ausfuehrung
  geprueft. Native API `TechDraw.scrubEdges` muss vorhanden sein, sonst
  `unsupported_feature`; kein Python- oder geometrischer Ersatzpfad.
  Quellen bleiben unveraendert. Ergebnis ist ein unabhaengiger Part-Compound
  mit `reference`, `input_edges`, `output_edges`, `source_names` und
  `parametric=false`. Undo/Redo und eigener Transaktionsrollback gelten.
  Die native API bereinigt Flaechenraender und darf offene/lose Endstuecke
  entfernen; dies wird im MCP-Schema und in `warnings` benannt. Eingangsgeometrie
  wird explizit kopiert, weil die native API interne Shapes veraendern darf.
  Keine Zusage einer geometrischen Vereinigung oder bestimmter Segmentzahlen.
  Ausgabe ist keine Seite, Projektion oder parametrische Zeichnung.
- `techdraw_scrub_edges` ist ein runtime-geprueftes Featureflag.
  `draft_modeling` und `mesh_editing` blieben damals `false` (seit W2 auf 1.1.4
  `true`); TechDraw siehe oben.
  Keine Abnahme der Stufen 11/12; Details in [Notice.md](../Notice.de.md).

- `get_capabilities()` liest FreeCAD-Version inklusive vorhandener Buildfelder,
  Bridge-API-Version, installierte MCP-Server-/SDK-Version, GUI-Verfuegbarkeit,
  registrierte Workbenches und explizite Featureflags. Unbekannte Paketversionen
  lauten `unknown`. Workbench-Praesenz garantiert keine einzelne API-/Enum-Option.
- `resolve_reference(doc_name, obj_name=null)` verlangt einen nichtleeren internen
  Dokumentnamen. Optionaler Objektname ist ebenfalls ein nichtleerer interner Name.
  Keine Suche nach Label/Dateipfad, kein aktives Dokument als Ersatz, keine
  Aktivierung, kein Recompute und keine Mutation. Typ und Label werden gezielt
  ausgegeben; keine unbeschraenkte Property- oder Geometrieliste.
- Referenzdaten: `{"document": "Doc", "object": "Box"}` bzw.
  `{"document": "Doc"}`. Im typisierten Antwortfeld `references` kann ein
  fehlendes Objekt als `null` serialisiert sein. Zwei Dokumente duerfen denselben
  Objektnamen enthalten; der Dokumentname bestimmt die Aufloesung eindeutig.
- Referenzen sind aktuelle Namensabfragen, keine persistenten Identitaeten.
  Nach Schliessen/Loeschen und Wiederverwendung eines Namens ist eine neue
  Aufloesung notwendig. Keine Erkennung wiederverwendeter Namen zugesagt;
  Revisionsgepruefte Subelementauswahl ist additiv in Stufe 4 verfuegbar (unten).

## Antworten und Fehler

Jedes Tool hat ein kompaktes MCP-`outputSchema` und liefert `structuredContent` sowie denselben JSON-Text als ersten Inhaltsblock; Bilder folgen danach:

```json
{
  "contract_version": "2.0",
  "status": "success",
  "data": {"name": "Box", "volume": 1000.0},
  "references": [{"document": "Teil", "object": "Box"}],
  "warnings": [],
  "error": null
}
```

- **Dokument:** Jedes Tool, das an einem Dokument arbeitet, verlangt `doc_name` (auch `save_document` und `close_document`). Es gibt keinen Rueckfall auf das aktive Dokument.
  Ausnahmen ohne eigenes `doc_name`: Aufrufe ohne Dokumentbezug oder mit Dokument in den Argumenten (z. B. `execute_batch` je Schritt, `get_job`, `get_capabilities`).
- **Fehler:** immer `isError=true` mit `status="error"` und `error={code,message,cause,references,retryable,state,rollback_error}`. `data=null` bei Ablehnung vor der
  Ausfuehrung; Batchlaufzeitfehler liefern in `data` zusaetzlich die Schrittstatus. `status` beschreibt den Aufruf: ein gelesener fehlgeschlagener Job ist `success`.
- **Schemafehler** (fehlende Pflichtfelder, falscher Typ) lehnt das MCP-SDK vor dem RPC-Aufruf mit `isError=true` ab; sie haben keinen Umschlag.
- **Nicht endliche Zahlen** werden `null`, `warnings` nennt es. `get_status` ohne Verbindung ist `success` mit `connected=false`; ein gescheitertes `connect` ist `transport_error`.
- Feldlisten je Tool und Unterschiede zu 1.x: [V2_CONTRACT.md](archive/V2_CONTRACT.md).

| Code | Bedeutung |
| --- | --- |
| `document_required` | Aufruf ohne Dokument (auch direkt ueber RPC); Modell unveraendert |
| `invalid_arguments` | Ungueltige Argumente in der Bridge; MCP-Schemapruefung kann vorher ablehnen |
| `document_not_found` | Expliziter interner Dokumentname ist nicht geoeffnet |
| `object_not_found` | Objekt fehlt im expliziten Dokument |
| `rpc_not_allowed` | RPC-Modul-/Funktionsname vom Eingangsschutz abgelehnt |
| `execution_timeout` | GUI-Auftrag wartend verworfen oder bereits laufend; Ergebniszustand unbekannt |
| `operation_failed` | Sonstiger Bridgefehler; keine pauschale Rollbackzusage |
| `transaction_conflict` | Fremde ausstehende Dokument- oder Anwendungstransaktion; vor Mutation abgelehnt |
| `approval_denied` | Freigabedialog (opt-in `FREECAD_MCP_CONFIRM`) vom Benutzer abgelehnt; Modell unveraendert, in einem atomaren Batch wird zurueckgerollt |
| `approval_timeout` | Freigabedialog nicht rechtzeitig beantwortet (`FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS`, Standard 20 s, immer mindestens 5 s unter dem GUI-Timeout); Modell unveraendert |
| `invalid_batch` | Batchstruktur, Typen, Grenzen, Operation oder Ergebnisreferenzen ungueltig |
| `dependency_conflict` | Batchloeschziel wird referenziert; keine implizite rekursive Loeschung |
| `transport_error` | Verbindungs-/XML-RPC-Fehler; keine automatische Wiederholung |
| `legacy_error` | Alte Bridge liefert nur Text; Ursache bzw. erforderliches Update aus Meldung ermitteln |

`retryable` ist konservativ `false`. `state="unchanged"` fuer explizite
Vorvalidierungsfehler, `rolled_back` nach erfolgreichem eigenen Abort, sonst
`unknown`. Ein Rollbackfehler steht in `rollback_error`. Insbesondere bedeutet
ein Timeout weder sicheren Abbruch noch sicheren Rollback. `warnings=[]` bei den
beiden lesenden Tools. Fehlerreferenzen werden auch im Antwortfeld wiederholt.

XML-RPC behaelt `{"result": ...}` bzw. `{"error": "Text"}`; strukturierte
Funktionsfehler ergaenzen `error_details`. Alte Clients koennen weiterhin den
Text lesen. Der neue Client wirft `FreeCADRemoteError`, eine Unterklasse von
`RuntimeError`, mit `.code` und `.details`; alte Bridges werden weiter gelesen.
GUI-Futures erhalten die urspruengliche Ausnahme statt eines Textwrappers.
Unklassifizierte Altoperationen erhalten nur allgemeine Codes, keine erfundene
dedizierte Geometrie-/Solverdiagnose. Raw-Python-/Status-Altpfade behalten ihr
bisheriges Fehlerformat.

## Einheiten und Koordinaten

Zielvertrag: Laenge mm, Flaeche mm^2, Volumen mm^3, Winkel Grad;
Modellkoordinaten dokumentglobal, Sketch-Geometrie im lokalen XY-System der
Skizze. Neue geometrische Werkzeuge muessen ihr Bezugssystem und ihre Einheiten
im jeweiligen Schema benennen. Die beiden neuen Abfragen enthalten keine
geometrischen Eingabeparameter und konvertieren keine Einheiten.

Bestandsparameter werden nicht still konvertiert. Insbesondere bleiben
`sketch_add_arc.start_angle/end_angle` und `sketch_add_ellipse.angle` in rad;
Sketch-Winkelconstraints bleiben Grad. Mesh-Winkelabweichung ist intern rad.
Placement/Move/Rotate arbeiten im Elternsystem (bei Objekten auf Dokumentebene
dokumentglobal), Sketch-Geometrie lokal XY. Die Registrierung versieht jeden
Altparameter mit Beschreibung und geometrische Groessen mit `x-unit` und
`x-coordinate-system`; Screenshot-Abmessungen sind px. JSON-Schemas behalten
Pflichtfelder, Typen und Defaults; optionales null ist explizit.
Geometrische Varianten werden weiterhin in ihren Fachstufen abgenommen.

## Transaktionen und Batch

`execute_batch(steps, atomic=true, preview=false)` akzeptiert 1..100 Schritte,
maximal 65536 UTF-8-Bytes fuer das JSON der Schritte. Nur diese Operationen:
`part_box`, `part_cylinder`, `part_sphere`, `part_cone`, `part_torus`,
`move_object`, `set_placement`, `boolean_cut`, `part_fillet`, `part_chamfer`,
`delete_object`, `sketch_add_profile`, `partdesign_body`, `create_sketch`, `partdesign_pad`,
`partdesign_pocket`, `partdesign_revolution`, `partdesign_groove`, `partdesign_hole`, `create_varset`, `partdesign_datum`,
`partdesign_linear_pattern`, `partdesign_polar_pattern`, `partdesign_mirrored`,
`partdesign_multi_transform`, `partdesign_loft`, `partdesign_subtractive_loft`.
Die begrenzte Liste wird in Capabilities ausgegeben;
keine beliebigen RPC-Funktionen oder Python-Skriptsprache.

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

Jeder Schritt hat genau `id`, `operation`, `doc_name`, `arguments`.
IDs sind eindeutige ASCII-Identifier mit fuehrendem Buchstaben, maximal 64
Zeichen. Argumente sind die Parameter des jeweiligen Werkzeugs ohne doc_name;
keine stillen String-/Bool-zu-Zahl-Konvertierungen. Nichtendliche Zahlen,
negative/Null-Pflichtabmessungen und ungueltige Kantenselektoren werden abgelehnt.
Objektnamenargumente akzeptieren `{"$ref":"fruehere_id"}` und erhalten deren
Ergebnisfeld `name`. Nur rueckwaerts, nur dasselbe Dokument, kein Verweis auf
Loeschresultate; keine Pfadsprache, Forward-/Zyklusreferenzen oder Codeauswertung.

Der gesamte Auftrag wird vor Mutation strukturell validiert, einschliesslich
aller Dokumente und fremder ausstehender Transaktionen. Laufzeitfehler wie
nicht vorhandene Objekte, ungeeignete Topologie und Kernelversagen koennen erst
bei Ausfuehrung auftreten. Leere/ungueltige Partformen zaehlen als Fehler.

- `atomic=true`: genau ein bestehendes Dokument, eine eigene Transaktion und
  ein Undo-Eintrag. Fehler nimmt alle Schritte zurueck; fruehere Ergebnisse
  sind nicht weiterverwendbar. Sichtbarkeit wird innerhalb der eigenen
  Transaktionsgrenze wiederhergestellt, nicht durch neue Aenderungen nach Abort.
- `atomic=false`: mehrere explizite Dokumente erlaubt, Transaktion je Schritt;
  beim ersten Fehler stoppen. Fruehere Erfolge bleiben bestehen und sind je
  Dokument einzeln undo-faehig. Kein verteiltes Rollbackversprechen.
- Ergebnis `data.status`: `preview`, `succeeded`, `rolled_back`, `partial` oder
  `error`; je Schritt `planned`, `succeeded`, `failed`, `rolled_back`, `unknown`
  oder `not_executed`. Betroffene Referenzen und Fehler werden ausgegeben.
  Nach Rollback sind fruehere `data` und Ergebnisreferenzen entfernt.
- `preview=true`: gleiche Struktur-/Dokument-/Transaktionspruefung, geplante
  Auswirkungen und explizite Ziele, keine CAD-Operation, keine Temporaergeometrie.
  Keine geometrische Simulation, Erfolgsgarantie oder gespeicherte Bestaetigung.
  Ausfuehrung validiert neu; volle abhaengigkeitsbasierte Loeschvorschau folgt
  in Stufe 3. Batchloeschung lehnt referenzierte Ziele ab.
- Datei-I/O, Dokumenterzeugen/-schliessen/-wechsel, Undo/Redo, verschachtelte
  Batches und freie Codepfade sind in allen Batches ausgeschlossen.

Auch einzelne strukturierte Modelliermutationen verwenden eigene Transaktionen.
Eine fremde ausstehende Dokumenttransaktion wird nicht uebernommen, committed
oder abgebrochen; auch Undo/Redo/Save/Close werden dann abgelehnt. FreeCADs
`HasPendingTransaction` bezeichnet eine Transaktion mit ausstehenden Aenderungen;
ein blosses leeres `openTransaction` reserviert dort noch keinen solchen Status.
Interne Batch-Unteraufrufe teilen nur die explizit eigene Transaktion.
Ergebnisse werden vor Commit auf JSON-Serialisierbarkeit geprueft. Nach
Loesch-Rollback kann FreeCAD die interne Objektaufzaehlung anders ordnen;
Objektidentitaeten und Inhalt werden erhalten, eine Listenreihenfolge ist nicht
zugesagt. Referenzen duerfen nicht ueber Listenpositionen definiert werden.

Dateien sind eine getrennte Grenze: Alt-Save/Export behalten ihr bisheriges
Verhalten und koennen bestehende Ziele ueberschreiben; sie sind nicht durch
Dokument-Undo geschuetzt. Fuer bestehende Dateien ist ausserhalb dieser Alt-API
vorher explizite Zustimmung erforderlich. Die sicheren Datei-Workflows in den
folgenden Fachstufen muessen diese Migration umsetzen; kein atomarer Batch kann
diese Altpfade aufrufen. Import liest Dateien innerhalb einer Dokumentmutation,
rollt aber niemals die Quelldatei zurueck. Raw-Python bleibt ein eigener Altpfad.

## Installation, Update und Betrieb (12c, 2026-11-18)

Bridge-API bleibt **0.11.0**, Paket 0.1.0, 194 Tools; alle Aenderungen sind additiv, **keine bisher akzeptierte Eingabe wird abgelehnt**.

- `get_capabilities` liefert zusaetzlich `bridge_install` (`package_path` des geladenen Addon-Pakets, `file_count`, `sha256` ueber die
  sortierten `*.py`-Namen und -Bytes) und `compatibility` (`status` `match`|`mismatch`, `host_expects_bridge_api_version`,
  `bridge_api_version`). Bei `mismatch` enthaelt die Antwort eine Warnung: Host und Addon gemeinsam aktualisieren und FreeCAD sowie
  MCP-Client neu starten. Das Hostpaket traegt die erwartete Bridge-Version als `EXPECTED_BRIDGE_API_VERSION` (Hosttest: gleich
  `BRIDGE_API_VERSION`; bei jedem Bridge-Versionssprung gemeinsam anheben).
- Ein neuer Host gegen ein altes Addon (0.10.0) zeigt `mismatch`; ein nur im neuen Paar vorhandenes Tool liefert einen strukturierten
  Fehler des alten Addons (`rpc_not_allowed`, "Command blocked by security filter"), der **nicht** als Versionsfehler beschriftet ist.
  Massgeblich ist die Warnung in `get_capabilities`. Ein alter Host gegen ein neues Addon prueft nichts (kein `compatibility`).
- `FREECAD_MCP_TOOLSETS` (Umgebung des MCP-Prozesses, W5): leer/`all` = alle Default-Tools (194 zur Zeit von W5, seit BOM M1/M2 am 2026-12-08 200, seit M4a am 2026-12-15 201, seit M4b 203; Standard, kein Vertragsbruch); sonst
  kommagetrennte Liste aus `core, sketch, part, partdesign, assembly, techdraw, draft, mesh` (`core` stets enthalten; `boolean_*` zaehlt
  zu `part`, `create_sketch` zu `sketch`); unbekannte Namen brechen den Start mit `ValueError` ab. Nicht angebotene Tools fehlen in der
  Toolliste (Aufruf = unbekanntes Tool); Schemas der angebotenen Tools unveraendert.
- `FREECAD_MCP_TIMEOUT_SECONDS` (Umgebung des MCP-Prozesses) setzt das Transport-Timeout je Anfrage (Standard 30 s unveraendert;
  endlich, 0,1..3600). Ein ungueltiger Wert beendet den MCP-Start mit `ValueError`. Ein Timeout bedeutet unbekannten Ausgang: kein
  automatischer Wiederholungsversuch durch den MCP-Server (Gate zaehlt genau einen Aufruf an der Bridge); Zustand per `get_job`/
  `inspect_document` pruefen. Das Python-`xmlrpc`-Transport wiederholt bei Timeout nicht (gate-belegt) und kennt keinen eigenen Retry bei Timeout.
- `Init.py`/`InitGui.py` ermitteln den Addon-Ordner aus `sys.path` (FreeCAD traegt den Modulordner vor dem Start ein, auch bei
  `--module-path`) und fallen sonst auf `<UserAppData>/Mod/FreecadAIBridge` zurueck. Vorher wurde immer der Benutzer-Mod-Pfad
  vorangestellt, wodurch eine zweite Kopie die geladene verdraengen konnte. Hinweis: ein in einem Benutzerordner liegendes **altes**
  Addon mit eigenem Pfadcode laedt FreeCAD trotzdem zusaetzlich; bei mehreren Kopien gewinnt die zuerst importierte Kopie, danach
  meldet FreeCAD "AI Bridge RPC server already running". Gesamtkontrolle: `bridge_install.package_path` pruefen.
- Prozessverlust: Jobs und Auswahlrevisionen sind prozesslokal. Nach einem GUI-Neustart liefert jede alte Job-ID `unknown` mit Warnung,
  ungespeicherte Dokumente sind weg (`document_not_found`), gespeicherte Dateien bleiben unveraendert. Tools ohne Vertragsumschlag
  (Legacy) melden die verlorene Verbindung als MCP-Fehler, Vertragstools als `transport_error`. Der MCP-Prozess verbindet nach GUI-
  Neustart mit `connect` neu.
- Der Altstand 0.10.0 (vor Normalmodus) hat Raw-Python **aktiv**; ein Update auf das Neupaar schaltet es ab (Entwicklermodus nur mit
  `FREECAD_MCP_ALLOW_RAW_PYTHON=1`).

## Migration und Grenzen

### Stufe 9: Native Assembly

Bridge-API **0.10.0**, **167 Tools**. Die acht additiven Werkzeuge
`assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
`assembly_create_joint`, `assembly_set_joint`, `assembly_set_component_pose`,
`assembly_inspect` und `assembly_check_collisions` liefern `ContractResponse`.
Dokument-, Assembly-, Komponenten- und Gelenknamen sind explizit. Externe
Komponenten verlangen gespeicherte Quell- und Assembly-Dokumente; `App::Link`
erhaelt das Quellplacement mit `LinkTransform=true`. Die Quelldatei muss
separat gespeichert und verfuegbar bleiben.

Unterstuetzte native Gelenke sind Fixed, Revolute, Slider, Cylindrical, Ball, Distance, Parallel und Angle mit
relativen DoF 0/1/1/2/3/-/4/5; Distance hat zwischen zwei ebenen Flaechen 3, sonst ist die Zahl unbestimmt.

`distance` (mm) und `angle` (Grad, 0 < angle < 180) sind Pflicht beim Anlegen des passenden Gelenks und bei
`assembly_set_joint` aenderbar. Zwischen zwei ebenen Flaechen ist `distance` der Spalt entlang der Aussennormalen der
Flaeche von `component1` (negativ = Ueberlappung; bei `set_joint`/`inspect` bezogen auf `reference1`) und `angle` der
Winkel zwischen den Aussennormalen (180 = Flaeche auf Flaeche); ob die Flaechen sich ansehen oder buendig stehen,
entscheidet die naehere Ausgangslage. Der Server richtet das bewegliche Teil vor dem Loesen aus, weil der native Solver
einige Startlagen (parallel bei genau 90 Grad) nicht verlaesst und trotzdem Erfolg meldet, und misst ebene Flaechen
nach (`assembly_unsolved`, falls nicht erfuellt). Fuer Kanten und Punkte gelten die nativen FreeCAD-Werte ohne Nachmessung. Referenzen sind komponentenverwurzelte native
`PropertyXLinkSub`-Werte. Revolute/Cylindrical akzeptieren Winkelgrenzen in Grad,
Slider/Cylindrical Laengengrenzen in mm. Nicht mitgesendete Felder einer
partiellen Gelenkaenderung bleiben unveraendert. XYZ-Euler-Eingaben werden auf
FreeCADs Yaw(Z)-Pitch(Y)-Roll(X)-Konstruktor abgebildet.

`assembly_inspect` meldet exakte Gesamt-DoF nur fuer einen vollstaendig
verbundenen, azyklischen Baum unter genau einer GroundedJoint. Schleifen,
unverbundene Komponenten, mehrere Fixierungen und unbekannte Gelenktypen liefern
keine erfundene Zahl. Eine weitere Fixierung in einem bereits fixierten aktiven
Gelenkbaum wird als `assembly_unsolved` transaktional abgelehnt. Diskrete Posen
koennen mit `solve=true` nativ geloest oder mit `solve=false` exakt gesetzt
werden; letzteres meldet ausdruecklich, dass danach nicht geloest wurde und
begruendet keine dynamische Simulation.

Kollisionen werden paarweise am aktuellen diskreten Zustand aus BRep-Abstand
und positivem Schnittvolumen geprueft. Es gibt keine kontinuierliche
Bewegungs-, Fertigungs- oder Sicherheitszusage. FCStd erhaelt Links, Gelenke,
Limits und Placements bei verfuegbaren Quellen. STEP exportiert ausgewaehlte
Komponentensolids und meldet explizit den Verlust von Featurehistorie,
Constraints und Assembly-Gelenken.

### Assembly-Joint-ViewProvider-Migration (12d-Vorbereitung, 2026-11-18)

**Ursache (reproduziert auf FreeCAD 1.1.4 mit dem Addon vor Commit f1ca258):** `assembly_create_joint`/`assembly_set_grounded`
legten die FeaturePython-Gelenke ohne nativen ViewProvider-Proxy an. Nach FCStd-Wiedereroeffnen in einer frischen GUI schlug
`recompute_document` mit `J1: 'int' object has no attribute 'redrawJointPlacements'` fehl (Proxy der ViewObject = Integer 0);
im selben GUI-Prozess trat es nicht auf. Seit f1ca258 erhalten neue Gelenke den Proxy (und er wird im FCStd gespeichert).

**Migration (additiv, keine Eingabe abgelehnt):** `assembly_ops._migrate_joint_viewproviders(document)` setzt in der GUI fuer
Objekte mit Proxy `Joint`/`GroundedJoint` ohne passenden ViewProvider-Proxy `ViewProviderJoint`/`ViewProviderGroundedJoint` und ruft
`attach` auf (FreeCAD haengt einen nach dem Laden gesetzten Proxy nicht selbst ein; ohne `attach` folgt `switch_JCS1`-Fehler). Nur
der fehlende Proxy wird ergaenzt; Gelenkdaten und Placements bleiben unveraendert. Aufgerufen von `open_document` (Antwort enthaelt
dann zusaetzlich `migrated_joint_viewproviders: [Namen]`, sonst fehlt das Feld), `recompute_document` und jeder Assembly-Operation
(`_assembly`). `assembly_set_grounded` legt zusaetzlich den GroundedJoint-ViewProvider an. Ohne GUI (Headless) keine Aenderung.
Nach dem naechsten Speichern ist der Proxy persistiert; weiteres Oeffnen migriert nichts mehr. Grenzen: Dokumente, die der Benutzer
direkt in der GUI oeffnet und ohne Bridge-Aufruf recomputet, werden erst beim ersten Bridge-Zugriff migriert.

### Stufe 8a: Auftraege und begrenzte Uebersichten

Bridge-API **0.9.0**, **159 Tools**. `start_batch_job` reiht ausschliesslich
den bestehenden strukturierten `execute_batch`-Vertrag ein und gibt sofort eine
prozesslokale UUID zurueck. `get_job` unterscheidet `queued`, `running`,
`succeeded`, `failed`, `cancelled` und `unknown`; Ergebnislesen ist idempotent
und fuehrt den Batch nicht erneut aus. Fortschritt ist `null`, solange FreeCAD
keinen belastbaren Wert liefert. Bis zu 256 Jobs werden gespeichert; bei voller
Belegung werden nur abgeschlossene Eintraege verdraengt.

`cancel_job` verhindert die Ausfuehrung eines noch wartenden GUI-Futures.
**Geaendert (Migration):** Laufende Arbeit mit Pruefpunkten (`execute_batch` zwischen Schritten, Kollisions-/Bewegungspruefung,
Parameterstudie, Konfigurationsexport, Bereichspruefung) antwortet `cancel_requested` und endet vor dem naechsten Schritt
als `cancelled` (atomarer Batch: Rollback; nicht atomar und bereits geschriebene Exportdateien bleiben). Ohne `job_id` gilt
`cancel_job` dem gerade laufenden GUI-Aufruf (`nothing_running`, wenn keiner laeuft). Ein einzelner Kernelaufruf (Boolean,
Recompute, Vernetzung, Export) ist nicht unterbrechbar: `cancel_not_supported` bzw. er laeuft zu Ende. Der RPC-Server
bearbeitet dafuer jede Anfrage in einem eigenen Thread; FreeCAD-Arbeit bleibt in der GUI-Warteschlange. Nach Wiederverbindung mit demselben FreeCAD-Prozess
bleibt die UUID abfragbar. Eine unbekannte UUID, insbesondere nach Prozessverlust,
liefert `unknown` mit der Aufforderung, den Dokumentzustand vor einem neuen
Mutationsversuch zu inspizieren. Es gibt keine Jobpersistenz ueber Prozessneustart.

`list_objects_page` liefert fuer ein explizites Dokument `offset`, `limit`,
`total`, `has_more` und hoechstens 256 knappe Objekteintraege. Die Reihenfolge
ist keine persistente Identitaet. `capture_view` bleibt auf 64..2048 Pixel je
Achse und hoechstens 100 Hervorhebungen begrenzt. Der alte `get_status`- und
`list_objects`-Rueckgabevertrag bleibt aus Kompatibilitaetsgruenden bestehen.

8a ist implementiert und lokal sowie ueber echten MCP-Transport geprueft. Das
vollstaendige Stufe-8-Gate bleibt wegen der A1-A3-Gesamtworkflows und weiterer
kontrollierter Prozessverlust-/Timeout-Abnahmefaelle offen.

### Stufe 7: Part und Flaechen

Bridge-API **0.8.0**, **155 Tools**. N14 ergaenzt `part_wire`, `part_face`,
`part_shell`, `part_solid`, `part_extrude`, `part_revolve`, `part_loft` und
`part_sweep`. Wire-Kanten koennen revisionsgepruefte Stufe-4-Auswahlen sein;
ihre Reihenfolge ist verbindlich. Solid-Extrusion/-Revolution verlangt ein
geschlossenes planares Profil. Face normalisiert Lochorientierungen, akzeptiert
aber nur geschlossene, koplanare und innerhalb des Aussenwires liegende Loecher.
Shell wird nur bei tatsaechlicher Geschlossenheit zu genau einem Solid.

N15 ergaenzt `part_validate`, `part_section`, `part_split`, `part_offset_2d`,
`part_offset_shape`, `part_refine`, `part_sew` und `part_repair`. Split verlangt
genau einen Schneidkoerper oder eine Ebene aus globalem Punkt/Normalenvektor und
mindestens zwei Ergebnis-Solids. Offset-Join ist arc/tangent/intersection.
Validierung ist lesend; Refine, Sewing und Shape-Fix erzeugen neue Features mit
Vorher-/Nachherbericht. Sewing-/Reparaturtoleranz ist positiv und hoechstens
1 mm; nicht reparierbare Formen schlagen kontrolliert fehl. FreeCAD 1.1
`Shape.sewShape` verbindet exakt koinzidente Flaechen, schloss im verifizierten
Probeaufbau aber auch einen 0,005-mm-Spalt bei 0,01 mm Eingabetoleranz nicht.
Als enger deterministischer Fallback darf `part_sew` genau sechs planare,
nahezu rechteckige und achsparallele Flaechen zu einem Quader rekonstruieren:
jede Flaeche muss einer von zwei Stuetzeebenen pro Achse entsprechen und jede
Ecke innerhalb der Eingabetoleranz an den ermittelten Quadergrenzen liegen.
Die Antwort nennt `healing_mode=axis_aligned_planar_hexahedron`; sonst bleibt
`native_sewing`. Es gibt keine universelle Reparatur-, Fertigungs- oder
Festigkeitszusage.

Die neuen Part-Bildungs-, Offset- und Reparaturfeatures sind absichtlich
statische, nachvollziehbar mit `SourceNames` markierte Shape-Ableitungen; sie
recomputen bei spaeterer Quellaenderung nicht parametrisch. Bestehende native
Part-Boolesche und Part-Dress-ups bleiben parametrisch und liefern zusaetzlich
Eingabe-/Ausgabe-Qualitaetsdiagnose. Alle Mutationen laufen weiter im
GUI-Executor-Transaktionsrahmen; leere, ungueltige oder typwidrige Ergebnisse
werden vor Commit abgewiesen.

#### 12b-3 Vertragsschaerfung Part (2026-11-13, Migration)

Keine Tools hinzugefuegt (194), Signaturen additiv (Ergebnisfelder, Schema-Grenzen). Benutzer-
entscheidungen vom 2026-11-13 (ask_user, alle Empfehlungen angenommen). Alle Ablehnungen erfolgen
vor der Mutation oder rollen ueber den GUI-Executor auf Objektliste, Sichtbarkeit und Masse zurueck.
`volume` ist nur fuer Solids aussagekraeftig (offene Shells/Flaechen koennen 0 oder negativ melden).

- **Migration (Ablehnung bisher akzeptierter Eingaben, Wirkung statt stiller Ersatzform):**
  - Primitive: `length/width/height/radius/radius1/radius2 > 0` (Kegel: ein Radius darf 0 sein, nicht
    beide), Zylinder `0 < angle <= 360`, Torus `radius2 <= radius1`. Ursache: ein fehlgeschlagener
    Recompute von `Part::Cylinder`/`Part::Cone` (Height <= 0, Angle <= 0) steht auf "Invalid", behaelt aber
    die vorherige Standardform; `part_*` meldete Erfolg mit Standardhoehe 10 mm. `Angle = 361` kappt
    FreeCAD still auf 360. `_shape_result` prueft jetzt den Objektstatus ("native recompute failed").
  - Booleans: mindestens zwei verschiedene Operanden (Schema `min_length=2`), `cut` mit base == tool
    abgelehnt; ein leeres Ergebnis (cut verbraucht die Basis, common ohne gemeinsames Volumen oder nur
    mit Beruehrung) wird mit Rollback abgelehnt statt als leerer Compound gemeldet.
  - `part_fillet`/`part_chamfer` (MCP-Tool): `edges` nur revisionsgepruefte Auswahlen (Schema; nackte
    `EdgeN`/Integer abgelehnt), keine Duplikate, `radius`/`size > 0`; Ergebnis ohne Volumenwirkung
    oder zu grosser Wert wird mit Ursache ("radius 10 mm may be too large ...") abgelehnt. Batch-Schritte
    behalten EdgeN/Integer (Batch unveraendert, siehe Capabilities `legacy_selectors`).
  - `rotate_object`: Nullachse abgelehnt (FreeCAD drehte still um Z); `mirror_object`: nur XY/XZ/YZ
    (case-insensitiv, unbekannte Ebene spiegelte still an XY); `scale_object`: `0 < factor <= 1e6`
    (Faktor -1 war eine Punktspiegelung, 1e9 ein unbrauchbares Modell). Alle Werte endlich.
  - `part_shell`: Ergebnis muss genau eine zusammenhaengende Shell sein (disjunkte Flaechen lieferten
    einen Compound als Erfolg); `part_loft` `closed=True` braucht >= 3 Sektionen (zwei lieferten ein
    gueltiges Solid mit Volumen 0); Solids/Flaechen ohne Volumen bzw. Flaeche aus Extrusion (Vektor in
    der Profilebene, Strich entlang seiner Richtung), Revolution (Achse in der Profilnormalen) und
    Sweep werden als degeneriert abgelehnt; native Fehler ohne Ursache ("BRep_API: command not done")
    nennen jetzt die Ursache (Wire-Verbindung, Revolution durch die Profilflaeche, Sweep-Profil).
  - `part_sweep` `transition`: **Zuordnung korrigiert (Ergebnisse tauschen)**: `right_corner` ist jetzt
    die ebene Gehrung (OCC Modus 1, Volumen `pi r^2 (L1+L2)`, bei r=1/L=10+10 exakt 20 pi), `round` die
    Rundecke (OCC Modus 2, `20 pi - (4-pi)/3`); vorher lieferte `round` die Gehrung und `right_corner` die
    Rundecke. `transformed` nur fuer tangentenstetige Pfade (bei Knick fegte FreeCAD nur das erste
    Segment, Volumen 10 pi statt 20 pi), wie D8 bei `partdesign_sweep`; Default bleibt `transformed`.
  - `part_offset_shape` `join="tangent"`: nativ fuer Box, Kugel, Zylinder, Kegel, Torus, Flaeche, Shell
    und Solid nie ausfuehrbar ("BRepOffsetAPI_MakeOffsetShape not done"); wird mit `unsupported_feature`
    und Hinweis auf `arc`/`intersection` abgelehnt, das Schema bleibt (Entscheidung: nicht streichen).
    2D-`tangent` funktioniert (bei Polygonen wie `intersection`, bei spitzen Winkeln nativ leer).
- **Behoben (ohne Migration):** `part_split` mit schraeger Ebene (z. B. Normale 1,1,1) scheiterte, weil
  `Part.makePlane` eigene In-Plane-Achsen waehlt und das Schneidblatt nicht um `plane_origin` lag; es wird
  jetzt zentriert. Split verlangt ein Solid. `part_repair` meldete `changed=true` auch fuer unveraenderte
  gueltige Shapes (`Shape.fix` liefert immer True); `changed` vergleicht jetzt Validitaet, Topologie, Flaeche
  und Volumen, das Kernel-Flag steht in `native_fix_reported`.
- **Neu (additiv):** `set_placement`/`rotate_object` melden `position`/`quaternion`; `part_split` meldet
  `part_volumes` (aufsteigend); `part_repair` `native_fix_reported`; Schema-Grenzen mit Einheit
  (`gt=0`, `le=360`, `le=1e6`); Capabilities `part_modeling` (Primitive, Booleans, Dress-ups, Transform,
  Loft/Sweep-Optionen, Offset-Joins).
- **FreeCAD-Semantik (unveraendert, dokumentiert):** `rotate_object` dreht um den Objektursprung
  (Placement.Base bleibt) mit Parentachse; `scale_object` skaliert um den globalen Ursprung und erzeugt
  eine statische Kopie; `mirror_object` spiegelt an Ebenen durch den Ursprung; BBox gekruemmter Flaechen
  stammt aus der Tessellation und ist bis ca. 0,06 mm ungenau; `part_wire` akzeptiert weiter nackte
  Kantennamen; Frenet und Standard unterscheiden sich nur auf verdrillten 3D-Pfaden (nativ geprueft,
  per MCP gibt es keine nichtplanare Kurvenquelle); Sewing heilt Spalte nur im dokumentierten
  achsparallelen Quaderfall.

#### 12b-4a Vertragsschaerfung Assembly-Gelenke (2026-11-16)

Keine Tools hinzugefuegt (194); eine additive Option. Benutzerentscheidung 2026-11-16 (ask_user):
Limit-Entfernen ueber `clear_limits`. Ablehnungen erfolgen vor der Mutation oder rollen ueber den
GUI-Executor auf Objektliste, Gelenke und Platzierungen zurueck.

- **Neu (additiv):** `assembly_set_joint.clear_limits` (Liste eindeutiger Eintraege aus `length_min`,
  `length_max`, `angle_min`, `angle_max`). Bisher bedeutete `null` "unveraendert", ein gesetztes Limit liess sich
  nie mehr entfernen. Ein Limit darf im selben Aufruf nicht gesetzt und entfernt werden; Entfernen eines nicht
  gesetzten Limits ist ein erlaubter No-op. Bestehende Aufrufe bleiben unveraendert gueltig.
- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - `subelement1/2` und `vertex1/2` muessen leer oder `FaceN`/`EdgeN`/`VertexN` mit `N >= 1` sein (ohne
    fuehrende Nullen/Leerzeichen). Ursache: ein Name wie `Foo` wurde als Connector akzeptiert und lieferte
    ein Gelenk mit Muellreferenz; ein vorhandenes Format mit nichtexistentem Index (`Face99`) bleibt
    `invalid_joint_reference`.
  - Positionen (`position`, `offset1_position`, `offset2_position`) mit Betrag je Komponente > 1e6 mm werden
    abgelehnt (1e300 wurde bisher als Erfolg gemeldet).
- **FreeCAD-Semantik (nativ geprueft, unveraendert, dokumentiert):**
  - Connector-Offsets wirken im Connector-Frame (Z = Flaechennormale): bei Flaeche/Flaeche mit Normalen +X/-X
    verschiebt `offset1_position=[0,0,d]` Komponente 2 um `+d` und `offset2_position=[0,0,d]` um `-d` in X;
    laterale Offsets `[a,b,0]` verschieben Komponente 2 um `(0, -b, a)` (Offset 1) bzw. `(0, b, -a)` (Offset 2).
    `offset*_rotation` dreht um den Connector (Komponente 2 um X mit `-w` bzw. `+w`).
  - Der native Solve behaelt den Orientierungszweig der aktuellen Pose (Connector-Z gleich oder gespiegelt,
    siehe `Joint.matchJCS`). Nach grossen Rotationsaenderungen kann ein Reset der Offsets daher auf der gespiegelten
    gueltigen Loesung landen (Connectormittelpunkte fallen weiterhin zusammen); `assembly_set_component_pose`
    setzt die gewuenschte Lage wieder an.
  - Limits werden gespeichert und persistiert, der statische Solve erzwingt sie nicht: eine diskrete Pose
    ausserhalb von `length_min..length_max` wird mit `solver_code=0` uebernommen.
  - Fixed/Ball tragen keine Limits (Ablehnung), Slider nur Laengen-, Revolute nur Winkellimits, Cylindrical beide;
    einseitige Limits sind erlaubt, `min == max` ist erlaubt.

#### 12b-4b Vertragsschaerfung Draft (2026-11-17, Migration)

Keine Tools hinzugefuegt (194), keine neuen Optionen. Ablehnungen erfolgen vor der Mutation oder rollen ueber den
GUI-Executor zurueck.

- **Migration (Ablehnung bisher akzeptierter Eingaben):** Groessen (Radius, Laenge, Breite, Spacing-Betrag) 1e-6..1e8 mm,
  Textgroesse 1e-6..1e6 mm, Koordinaten, Spacing, Center und Label-Ziel je Komponente Betrag <= 1e9 mm.
  Ursache: Radius 1e300 scheiterte erst nach der Erzeugung bei der JSON-Ausgabe, Position 1e300 meldete Erfolg,
  ein Kreis mit r=1e9 meldete `closed=false`. Boegen mit Sweep < 0,001 Grad werden abgelehnt (lieferten
  Nulllaenge bzw. Vollkreis); die Bogenlaenge wird gegen `radius * Sweep` geprueft.
  Die Mesh-Werkzeuge behalten ihre bisherigen Schematypen.
- **Behoben (Ergebnis aendert sich):** `draft_create_element` `kind=wire` ignorierte `position`/`quaternion` in der
  Geometrie (`Draft.make_wire` erwartet globale Punkte und wendet die inverse Platzierung an); jetzt wird die Form
  lokal erzeugt und danach platziert, identisch zu `draft_edit_element`. Inspect meldet den Bogen-Endwinkel 360
  statt nativ 0.
- **FreeCAD-Semantik (nativ geprueft, unveraendert):** Polarwinkel < 360 teilt in `count-1` Schritte (letzte Instanz
  bei `angle`), 360 in `count` Schritte; Achse darf unnormiert sein, Nullachse wird abgelehnt; Spacing von Achsen
  mit Anzahl 1 wird ignoriert, Anzahl > 1 verlangt Spacing ungleich null; Quellen duerfen Draft-Elemente, Arrays und
  Part-Solids sein (Text/Label: `invalid_geometry`); geschlossene kollineare und selbstschneidende Wires werden
  ohne Flaeche akzeptiert.

#### 12b-4c Vertragsschaerfung Mesh/Austausch (2026-11-17, Migration)

Keine Tools hinzugefuegt (194), keine neuen Optionen. Ablehnungen erfolgen vor der Mutation oder rollen ueber den
GUI-Executor zurueck; Dateien werden nur atomar veroeffentlicht.

- **Migration (Ablehnung bisher akzeptierter Eingaben), Ursachen nativ auf FreeCAD 1.1.4 verifiziert:**
  - Mesh-Koordinaten (`mesh_create`, STL/OBJ-Import, Ergebnisnetze) nur bis +-1e6 mm: ab 1e8 mm meldete der
    native Mesh-Kern eine Access Violation (Import: `mesh_limit`, Schema/Eingabe: `invalid_arguments`).
  - `linear_deflection` 1e-3..1e6 mm und mindestens 1e-4 der Bounding-Box-Diagonale der Quellform,
    `angular_deflection` 0,05..pi rad (gilt auch fuer STL/OBJ-Export): 1e-6 mm blockierte die GUI ueber das
    Executor-Timeout hinaus, 0,02 rad brauchte 10 s und scheiterte erst am Facettenlimit.
  - `mesh_to_shape.tolerance` 1e-6..100 mm (1e300 lieferte irrefuehrend `mesh_not_solid`);
    `area_tolerance` 0..1e12 mm2.
  - SVG-Import verlangt Wurzelbreite mit mm/cm/in, ein `viewBox` und kein Inkscape-Metadatum: der native
    Importer oeffnet sonst einen modalen DPI-Dialog (GUI blockiert, Executor-Timeout) bzw. erzeugt Splines.
    Fehler: `invalid_arguments` bzw. `unsupported_feature` (Inkscape), leeres SVG `empty_import`.
- **Behoben:** `mesh_from_shape` meldete bei sehr groben Toleranzen Erfolg mit offenem, nichtmannigfaltigem
  Netz (Kugel mit 1000 mm/3,14 rad: 10 Facetten, 3 Komponenten); jetzt `triangulation_failed` (Rollback)
  fuer Quellen mit Volumenkoerper, wenn das Netz nicht geschlossen/aussen orientiert/defektfrei ist.
  STEP-Import schlug fuer Formen mit degenerierten Kanten (Kugelpole) mit `undefined curve type` fehl; Kanten ohne
  Kurve werden jetzt als Typ `degenerated` gemeldet.
- **FreeCAD-Semantik (nativ geprueft, unveraendert):** Mesh-Punkte sind float32 (Volumen/Flaeche entsprechend
  ungenau); Boundary-/Duplikat-/Entartungsdefekte werden nur ueber `mesh_repair` entfernt, ein offenes Netz
  scheitert bei `mesh_to_shape` mit `mesh_not_solid`, ein inkonsistentes mit `invalid_mesh`; STEP mit mehreren
  Objekten erzeugt einen `App::Part`-Container namens `MCP_Exchange` (Produktname der Exportkopie); Kegelspitzen
  erscheinen als winziger Kreis statt `degenerated`; OBJ-Vierecke werden zu zwei Dreiecken; SVG/DXF-Import
  rekonstruiert verbundene Kanten als Wires, SVG-`rect` liefert Flaechen und wird mit `unsupported_geometry`
  zurueckgerollt.

#### 12b-4d Vertragsschaerfung Altpfade (2026-11-17, Migration)

Keine Tools hinzugefuegt (194). Benutzerentscheidung 2026-11-17 (ask_user): Altpfade werden wie die `*_safe`-Varianten
abgesichert. Die Altwerkzeuge liefern weiter JSON-Text, Fehler kommen als Toolfehler (`isError`).

- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - `save_document`: nur absoluter `.FCStd`-Pfad in vorhandenem Ordner (Altverhalten: relative Pfade landeten im
    Arbeitsverzeichnis von FreeCAD, falsche Endungen bekamen `.FCStd` angehaengt, fehlende Ordner und Ordnerpfade wurden
    hingenommen). Neues Argument `overwrite=false`: ein anderes vorhandenes Ziel wird nicht mehr still ueberschrieben
    (`file_exists`); Speichern in die eigene Datei braucht kein `overwrite`; Ziel einer anderen offenen Datei
    `dependency_conflict`. Ergebnis zusaetzlich `bytes`, `file_name` ist der aufgeloeste Pfad.
  - `close_document`: neues Argument `discard_changes=false`; Dokumente mit ungespeicherten Aenderungen
    (`unsaved_changes`) oder Verknuepfungen aus anderen Dokumenten (`dependency_conflict`) werden nicht mehr
    stillschweigend geschlossen. Aufrufer, die verwerfen wollen, setzen `discard_changes=true`.
  - `screenshot`: Breite/Hoehe als Ganzzahlen 1..4096 (ein Bild 20000x20000 beendete FreeCAD; 4096x4096 dauert ca. 4 s),
    `view` nur noch die sieben kleingeschriebenen Voreinstellungen, `doc_name` nicht leer.
  - `set_view`: `direction` als Enum (kleingeschrieben; `TOP` wird vom Schema abgelehnt).
- **Neu (additiv):** `set_view(doc_name)` und `fit_view(doc_name)` wirken auf das Dokument statt blind auf das aktive
  (fehlendes Dokument oder fehlende 3D-Ansicht: Toolfehler statt `AttributeError`); Ergebnis nennt `document`.
- **Behoben:** `set_view`/`screenshot(view)` kehrten zurueck, waehrend FreeCADs Navigationsanimation die Kamera noch
  drehte (`get_view_state` direkt danach lieferte Zwischenorientierungen); die Animation ist jetzt waehrend des Wechsels
  abgeschaltet und danach wiederhergestellt.
- **Gepruefte Vertraege ohne Aenderung:** `cancel_job` (queued -> `cancelled`, wiederholt idempotent, laufend ->
  `cancel_not_supported` und der Job laeuft normal zu Ende, fertig -> `already_finished`, unbekannt -> `unknown`) und
  `techdraw_scrub_edges` (Kreis-, Quadrat- und gemischte Kantenmengen, Duplikate, Namenskollision, Flaeche
  `invalid_reference`, veraltete Auswahl `stale_selection`, fremdes Dokument, Undo/Redo, statisches unabhaengiges Ergebnis,
  Reopen).

#### 12b-5 Vertragsschaerfung TechDraw (N19) und Messung (2026-11-17, Migration)

Keine Tools hinzugefuegt (194), Bridge 0.11.0 unveraendert. Benutzerentscheidungen 2026-11-17 (ask_user): Nullmasse
ablehnen, Leerschnitte ablehnen, Zahlengrenzen einfuehren. Alle Ablehnungen erfolgen mit stabilem Code
`invalid_arguments` (Schemagrenzen als Schemafehler) bei exakt unveraendertem Dokument- und Seitenzustand.

- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - `techdraw_create_dimension`: `length` verlangt genau eine Kante; `distance`/`distance_x`/`distance_y` eine Kante oder
    zwei **verschiedene** Subelemente (ein einzelner Vertex ist ungueltig); identische Referenzen und jeder Nullwert
    (z. B. `distance_x` einer senkrechten Kante) werden abgelehnt (vorher Erfolg mit Wert 0,0). Winkel verlangt zwei
    verschiedene gerade Kanten, Durchmesser/Radius genau eine Kreiskante (unveraendert).
  - `techdraw_create_section`: eine Schnittebene, die den Modellkoerper nicht durchschneidet (alle BBox-Ecken auf einer Seite
    oder auf der Ebene, Toleranz 1e-6 mm), wird abgelehnt (vorher Erfolg mit ungeschnittener Ansicht, 6 statt 4 Kanten).
  - Massstab `0,001..1000` fuer `techdraw_create_view`, `_projection_group`, `_section`, `_detail` und `_set_layout`
    (Seite und Ansicht; vorher beliebig, Seitenmassstab 1e9 wurde angenommen). Texthoehe von `techdraw_create_annotation`
    `0,1..100` mm (vorher 1e-9 und 1e6). Leader-Punkte `+-1000` mm (vorher 1e9). Die Ansichtsgroesse selbst bleibt
    quellenabhaengig: ein zu grosser Massstab scheitert weiter mit `drawing_not_ready` und Rollback.
- **Behoben:**
  - Projektionsgruppe mit Frontrichtung +-X war nativ undefiniert (`drawing_not_ready`), weil die Standard-`XDirection`
    parallel zur Blickrichtung liegt; nur in diesem Fall wird jetzt die globale Y-Achse als `XDirection` gesetzt, alle
    anderen Richtungen behalten ihr bisheriges Layout.
  - Richtungsvektoren (Ansicht, Gruppe, Schnittnormale) werden vor der Verwendung normiert: ein Vektor mit Betrag < 1e-12
    (z. B. `[1e-11,1e-11,1e-11]`) wurde von FreeCAD still durch die Standardrichtung ersetzt, ein Betrag um 1e300 lieferte
    `drawing_not_ready`. Nur der exakte Nullvektor wird abgelehnt.
  - `techdraw_set_layout(rotation)` klemmte Werte ausserhalb +-360 still (370 -> 360); jetzt Rest modulo 360 (370 -> 10).
  - `direction` eines Details meldete den nativen Standardwert statt der Richtung der Basisansicht.
  - `measure.bounding_box` (Alt-Tool, kein neues Feld): mit vorhandener GUI-Triangulation folgte `Shape.BoundBox` dem
    groben Netz und untertrieb gekruemmte Koerper (Flansch Radius 30: z-Ausdehnung 59,88 statt 60; rotierter Zylinder Radius 4:
    7,94 statt 8). Jetzt `optimalBoundingBox(False, False)` (BRep-exakt), Werte auf 1e-9 mm gerundet; `x/y/z_length`
    aus den gerundeten Grenzen.
- **Grenzen/Hinweise:** Legacy-`export_stl` tesselliert mit der Standardabweichung (ca. 0,1 mm); bei kleinen Radien
  (Spindel r=4) verfehlt das Netz das G-Kriterium 0,5 % Volumen (ca. 1 %). Fuer die G-Toleranzen
  `exchange_export` mit `linear_deflection`/`angular_deflection` verwenden. A3: Seit 2026-11-18 liegt die Spindel bei x=0..85 und durchquert
  beide Backenbohrungen vollstaendig (zuvor x=15..85, nur bewegliche Bohrung; Testgeometrie, kein Serververtrag).

#### 12b-5 Rest: Vertragsschaerfung Dokumente, Ausdruecke, Auswahl (2026-11-17, Migration)

Keine Tools hinzugefuegt (194), Bridge 0.11.0 unveraendert. Benutzerentscheidungen 2026-11-17 (ask_user): Formelsyntax ablehnen,
Ausdruckseinheit/Endlichkeit ablehnen, Filterkoordinaten begrenzen. Die Begrenzung der Placement-/Vektor-Position auf 1e9 mm ist
die gleiche Regel fuer `set_properties` (vom Benutzer fuer Filter entschieden, hier gleichartig angewendet).

- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - `set_spreadsheet_cells`: eine Formel (`=...`), die FreeCAD nur als Text ablegen wuerde (z. B. `=A1 +`, `=(`), wird mit
    `invalid_expression` abgelehnt; Text mit fuehrendem Apostroph (`'=text`) bleibt moeglich.
  - `set_expression`: das Ergebnis muss endlich sein und, wenn es eine Einheit traegt, zur Einheit der Zieleigenschaft passen
    (Length/Distance mm, Angle deg, Area mm^2, Volume mm^3, Speed, Acceleration, Pressure, Force; `Placement.Base.*` mm,
    `Placement.Rotation.Angle` deg; Float/Integer einheitenlos). Einheitenlose Zahlen und einheitenlose Quotienten
    (`1 m / 1 mm`) bleiben fuer Quantity-Eigenschaften erlaubt. Vorher wurden `Length = 5 deg`, `5 mm*3 mm`, `1/0 mm` und eine mm^2-Zelle akzeptiert.
  - `list_subelements`, `select_subelement` und die Filter der Auswahl-Verbraucher: `position`, `normal`, `axis` und `bbox` mit
    Betrag je Komponente <= 1e9 (Schema); vorher lieferte 1e300 `operation_failed (Result too large)`.
  - `set_properties` fuer Placement und Vektor: `|Koordinate| <= 1e9 mm` (`invalid_arguments`); vorher wurde 1e308 angenommen.
  - `set_container_members`: ein Objekt, das bereits Mitglied einer anderen Gruppe ist, liefert `dependency_conflict`
    (vorher `operation_failed`), Zustand unveraendert.
- **Behoben:** Ein abgelehnter Ausdruck mit falscher Einheit hinterliess nach dem Rollback eine Eigenschaft mit der falschen Einheit
  (z. B. Box `Length` danach `10 deg`), weil FreeCAD die Einheit nicht zuruecksetzt. Die Pruefung laeuft jetzt **vor** dem Binden.
- **Gepruefte Vertraege ohne Aenderung:** Capabilities/Fehlerumschlag, Batches (100 Schritte, ein Undo-Eintrag), Save/Save As/Open,
  Typ-Roundtrips, Aliase, Bereichsgrenzen (256 Zellen), Labels, Kopie/Link/Loeschvorschau, Messung/Highlight/Capture.

### Stufe 6: PartDesign

Bridge-API **0.7.0**, **139 Tools**. Neu sind `partdesign_datum`,
`partdesign_multi_transform` und `partdesign_edit_feature`; bestehende
PartDesign-Werkzeuge erhalten die in COVERAGE N10-N13 vereinbarten Varianten.
Datum-Supports, Up-to-face-Ziele und Pullrichtungen verwenden revisionsgepruefte
Stufe-4-Auswahlen und werden vor jeder Mutation aufgeloest.

Pad/Pocket unterstuetzen Mass, bis erste/bis Flaeche, Pocket durch alles sowie
reversed, symmetric und zwei Laengen. Revolution/Groove akzeptieren Origin-
oder Datumachsen und zwei Winkel. Pipe bleibt ein konstantes Profil, bietet
ausgewaehlte EdgeN-Pfade, Standard/Frenet und transformed/right/round. Hole,
Chamfer, Thickness, Draft und Pattern bilden die in N12/N13 aufgefuehrten
Optionen ab. MultiTransform ist eine geordnete Kette aus Linear, Polar und
Mirrored; Eingabelisten und unbekannte Schrittfelder werden vor RPC abgewiesen.

Featurebearbeitung ist absichtlich auf freigegebene Profile und Parameter
begrenzt, validiert die Ergebnisform und erhaelt den Body-Tip. Gewinde bleiben
native Hole-Metadaten ohne modellierte Helix; variable Mehrprofil-Pipes und
beliebige Propertybearbeitung sind nicht Teil dieses Vertrags. Exakte
Laufdaten und Artefakte stehen in [memory.md](../memory.de.md).

#### 12b-2a Vertragsschaerfung PartDesign Datum/Extrusion/Rotation/Loft/Pipe (2026-11-11, Migration)

Keine Signatur geaendert, 194 Tools. Benutzerentscheidungen vom 2026-11-11 (D1-D10).
Alle Ablehnungen erfolgen **vor** der Mutation; Fehler nach Mutation rollen ueber den
GUI-Executor zurueck (Objektliste, Tip und Featureeigenschaften unveraendert).

- **Behoben (Datum-Supports):** Achse auf Zylinderflaeche/Gerade und Punkt auf Vertex
  meldeten Erfolg, waren nativ aber `Invalid` (`Concentric`/`Translate` gibt es fuer
  Linien-/Punkt-Attacher nicht). Jetzt: Ebene/planare Flaeche `FlatFace`; Achse/Gerade
  `TwoPointLine`; Achse/Zylinderflaeche `AxisOfCurvature` an einer Kreisrandkante der
  Flaeche (exakte Zylinderachse auch bei Teilzylindern; Richtung parallel, Vorzeichen nicht
  zugesagt; ohne Kreisrandkante Ablehnung); Punkt/Vertex `Vertex`. Offset im angebundenen
  Rahmen. Ein nicht berechenbares Datum wird abgelehnt. Additiv: `attachment`
  (`map_mode`, angebundene `subelements`). Support aus anderem Dokument: eigene Meldung.
- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - D1 Pocket, Groove, Subtractive Loft (und Subtractive Pipe) verlangen ein vorhandenes
    Solid im Body; FreeCAD 1.1 erzeugte ohne Basis Material.
  - D3 `angle + second_angle > 360` (vorher still falsches Teilvolumen).
  - D4 `axis_name` muss eine Datumachse desselben Bodys sein.
  - D5 `closed=True` verlangt >= 3 Profile (vorher still ignoriert); `closed` + `ruled`
    abgelehnt (FreeCAD 1.1 erzeugt ungueltige BRep; scheiterte vorher unklar).
  - D6 Pocket `through_all=True` mit abweichendem `end_condition` (vorher still ueberstimmt).
  - D7 `second_length` nur mit `two_lengths` (Pad/Pocket; vorher still ignoriert).
  - D8 `transition="transformed"` nur fuer tangentenstetige Pfade; bei Knick fegte FreeCAD
    still nur das erste Segment. Hinweis auf `right`/`round`. Default bleibt `transformed`.
  - D9 doppelte `path_edges` (vorher Volumen ~0 als Erfolg).
  - D10 Profile (Pad/Pocket/Revolution/Groove/Loft/Pipe) muessen Sketcher-Skizzen in einem
    PartDesign Body sein (vorher lose PartDesign-Features ausserhalb jedes Bodys).
- **D2 Achse `N`** bleibt formal im Vertrag; sie steht senkrecht zur Skizzenebene und wird
  durch die neue Werkzeugvolumenpruefung abgelehnt (Revolution vorher Volumen-0-Erfolg).
- Neu fuer alle acht Featuretypen: `AddSubShape` mit |V| <= 1e-6 mm^3 wird abgelehnt
  ("degenerate tool shape"); klare Meldungen "produced no shape"/"produced invalid BRep
  geometry" statt "failed: Valid"; `up_to_face`-Ziel muss Flaeche sein (eigene Meldung).
- `path_edges` akzeptiert additiv revisionsgepruefte Kantenauswahlen der Spine; Namen
  muessen existieren; Spine != Profil; `orientation`/`transition` vorab validiert.
- Unveraendert (bewusst): `up_to_face`-Ziel ausserhalb des Bodys; Pad/Pocket ohne
  Materialaenderung (FreeCAD-Semantik); Datumachse ueber Zylinderflaeche nur mit
  Kreisrandkante.
- `measure` liefert `center_of_mass` jetzt auch fuer generische Shapes (z. B. Pocket-
  Ergebnisse) als volumengewichteten Schwerpunkt der Solids (vorher Feld fehlend).

#### 12b-2b Vertragsschaerfung PartDesign Hole/Dress-ups/Muster/MultiTransform/edit_feature (2026-11-12, Migration)

Keine Tools hinzugefuegt (194), Signaturen additiv (`plane_selection`, Ergebnisfelder, Schema-
Grenzen). Benutzerentscheidungen vom 2026-11-12. Alle Ablehnungen erfolgen **vor** der Mutation
oder rollen ueber den GUI-Executor auf Objektliste, Tip und Featureeigenschaften zurueck.

- **Migration (Ergebnis aendert sich):** `partdesign_thickness` `direction` war invertiert
  (FreeCAD `Reversed=False` waechst nach aussen). Jetzt `inside` = Wand nach innen
  (Aussenmass unveraendert), `outside` = nach aussen; Aufrufe mit dem Default `inside`
  liefern ein anderes Ergebnis als bisher.
- **Migration (Ablehnung bisher akzeptierter Eingaben):**
  - Fillet/Chamfer/Thickness/Draft: `edges`/`faces` nur revisionsgepruefte Auswahlen
    (Schema typisiert, nackte `EdgeN`/`FaceN`-Strings abgelehnt), keine Duplikate, Basis muss
    der Tip des Bodys sein (vorher scheiterte eine Nicht-Tip-Basis nativ oder lieferte ein
    Ergebnis ohne das spaetere Feature). Ein Feature ohne Volumenaenderung (z. B. Thickness mit
    allen Flaechen offen, Hole ausserhalb des Koerpers) wird abgelehnt.
  - Draft: `angle` ungleich 0 und |angle| < 90 (0 war stiller No-op, >= 90 scheiterte mit leerer
    Meldung); Pull-Richtung nur gerade Kante (Flaechen lehnt FreeCAD ab, vorher spaeter Fehler);
    Neutralebene muss planare Flaeche (`Objekt.FaceN` oder neu `plane_selection`) oder Datumebene
    sein und keine entformte Flaeche.
  - Hole: Body braucht ein Solid; `thread_type` nur `ISO`/`UTS`; `thread_pitch` nur ISO
    (waehlt Regel- oder Feingewinde, `M6x0.75` oder `thread_size="M6x0.75"`); Groesse/Pitch
    muessen existieren und widerspruchsfrei sein; `diameter` und `depth` > 0 (Schema).
  - Muster: `occurrences` 2..100 (`occurrences=1000` stuerzte die GUI ab, 200 ueberlappende
    Kopien blockierten sie > 30 s); MultiTransform: Gesamtinstanzen (Produkt der `occurrences`,
    Mirrored zaehlt 2) <= 100, hoechstens 16 Schritte.
  - MultiTransform-Schritte: Pflichtfelder je Typ (linear: `length`, `occurrences`; polar:
    `angle`, `occurrences`; mirrored: keine) und fremde Felder werden schon im Schema
    abgelehnt; `direction`/`direction_name` (analog `axis`/`plane`) schliessen sich aus.
  - `edit_feature`: modusfremde Parameter werden abgelehnt (`second_length` nur Pad/Pocket mit
    zwei Laengen, `second_angle` nur Zwei-Winkel-Rotation, `second_size` nur Zwei-Abstaende-Fase,
    `length` nur bei Endbedingung Laenge, `depth` nur bei Hole mit Tiefe); `angle`+`second_angle`
    <= 360; Draft-Winkel wie oben; `occurrences` ganzzahlig 2..100; Profile muessen distinkte
    Skizzen desselben Bodys sein.
- **Behoben:** Gewindeloch ueberschrieb `diameter` still mit dem Kernloch der Gewindegroesse
  (M6 -> 5,0 mm); der angeforderte Bohrdurchmesser gilt jetzt. Ergebnis meldet `diameter`,
  `depth`, `depth_type`, `cut_type` und bei Gewinde `thread` (`type`, `freecad_type`, `size`,
  `pitch`, `thread_diameter`).
- **Behoben:** `partdesign_draft` mit `pull_selection` scheiterte stets mit "Document changed"
  (die Auswahl wurde erst nach der Mutation aufgeloest).
- **Behoben:** `edit_feature` meldete Erfolg, wenn die Aenderung ein Folgefeature oder den Tip
  ungueltig machte; jetzt Ablehnung mit Rollback ("invalidated '<Feature>'"). Profilwechsel
  einer Revolution/Groove behielt die Achse `V/H/N_Axis` der alten Skizze (Feature ungueltig);
  die Achse wandert jetzt mit dem Profil.
- **Neu (additiv):** `partdesign_draft` `plane_selection`; `edit_feature` Parameter `value`
  (Thickness-Wandstaerke); Pattern-Ergebnisse `originals` und `occurrences`; Capabilities
  `partdesign_patterns.max_occurrences/multi_transform_max_instances`, `partdesign_dressup`
  (`selections`, `base`, `draft_angle_deg`), `partdesign_hole.thread_pitch/requires_base_solid`.
  Meldungen nennen bei nativ leerem Status eine Ursache ("radius 25 mm may be too large ...").
- **Schema:** Eingaben mit Grenzen (`gt=0`, `ge=2`) behalten Einheit und Beschreibung; der
  Schema-Dekorator ergaenzt Standardmetadaten jetzt auch fuer annotierte Parameter.
- **FreeCAD-Semantik (unveraendert, dokumentiert):** Bohrspitze 118 Grad, `depth` ist die
  zylindrische Tiefe ohne Spitze; Gewinde sind Metadaten ohne Helix. Positiver Draft-Winkel
  verjuengt den Querschnitt horizontaler Neutralebenen in +Z. Muster-Kopien ausserhalb des
  Materials entfallen still (Pad/Pocket ohne Materialaenderung bleibt akzeptiert); Fillet mit
  Radius bis zur Flaechenbreite ist gueltig.

### Stufe 5: Sketcher

Bridge-API **0.6.0**, **136 Tools**, 19 neue Werkzeuge in
[sketcher_ops.py](../freecad_addon/freecad_ai_bridge/sketcher_ops.py).
`sketch_info` liefert Geometrien, Constraints, Construction, treibend/referenz,
aktiv/inaktiv, Freiheitsgrade sowie Konflikt-, Redundanz- und Teilredundanz-IDs.
Mutationen pruefen den Solver im selben GUI-Thread-Transaktionsrahmen; Fehler
rollen auf den exakten Vorzustand zurueck und nennen bekannte Constraint-IDs.

Neu sind Geometrie bewegen/Construction setzen/loeschen; Constraint-Wert und
-Modus setzen/loeschen; Linienlaenge, Punkt-Punkt-X/Y, Durchmesser,
Punkt-auf-Objekt und Linienwinkel zur Achse. Laengen sind mm, Winkelconstraints
Grad; bestehende Bogen-/Ellipsenwinkel bleiben Radiant. Geometriepunkte und
Zeichenoperationen verwenden Sketch-lokales XY.

Externe Geometrie akzeptiert genau eine revisionsgepruefte Kante aus demselben
Dokument; nach jeder Mutation muss die Auswahl neu abgefragt werden. Attachment
unterstuetzt `PartDesign::Plane` (`ObjectXY`) oder revisionsgepruefte planare
Flaechen (`FlatFace`) mit XYZ-Offset und X/Y/Z-Rotation sowie explizites Loesen.
Trim und Extend sind auf Linien/Kreisboegen begrenzt; FreeCAD 1.1 erlaubt beim
Trim kein `include_axes=true`. Fillet gilt fuer Linien/Kreisboegen. Copy/Clone
und Mirror akzeptieren hoechstens 100 eindeutige lokale Geometrieindizes; keine
beliebige Spline-Edit-Suite oder automatische Reparatur verlorener Supports.

Abnahme und exakte Laufdaten: [memory.md](../memory.de.md).

#### 12b-1 Vertragsschaerfung Sketcher (2026-11-11, Migration)

Keine Signatur geaendert, 194 Tools. Geaenderte Laufzeitvertraege:

- **Migration:** `conflicting/redundant/partially_redundant_constraint_indices` (alle
  Sketcher-Ergebnisse, `sketch_info`, Solver-Fehlertexte) sind jetzt **0-basiert** wie
  `constraint_index`; bis 2026-11-11 lieferten sie FreeCADs 1-basierte Nummern.
- `create_sketch` XZ/YZ bleiben bewusst unveraendert (keine Migration): XZ lokal x=+X,
  y=-Z, Normale +Y; YZ lokal x=-Z, y=+Y, Normale +X. XY lokal = global. Offset entlang
  der jeweiligen Ebenennormale (+Z/+Y/+X). Abweichung von FreeCADs Origin-Ebenen.
- Vorvalidierung **vor** jeder Mutation (Fehler ohne Transaktion, klare Ursache):
  endliche Zahlen; Kreis/Bogen r>0; Bogen ccw mit `0 < end_angle-start_angle < 2*pi`
  (vorher wurden z. B. 0..7 rad still gekuerzt und umgekehrte Winkel umgedeutet);
  Ellipse `major > minor > 0`; B-Spline/Polygon gueltige [x,y]-Paare, verschiedene
  Folgepunkte; Linie/Rechteck nicht degeneriert. Punktpositionen je Typ (Punkt 1, Linie
  1/2, Kreis/Ellipse 3, Bogen 1/2/3, B-Spline 1/2; Ursprung = Geometrie -1 Punkt 1).
  Typen: horizontal/vertical/length/angle_to_axis nur lokale Linie; parallel/angle zwei
  Linien; perpendicular Linie-Linie oder Linie-Kreis/Bogen; equal zwei Linien oder zwei
  Kreise/Boegen (Ellipsenpaare abgelehnt); radius/diameter Kreis/Bogen >0; Punkt-Punkt-
  Abstand >0 (0 ueber Coincident); tangent nur Kurven, beide oder keine point_idx
  (Endpunkte 1/2), vorher wurde ein einzelner point_idx still ignoriert; point_on_object
  Kurve oder Achse, nicht die eigene Geometrie; symmetric Linie oder Punkt; block/lock
  nur lokale Geometrie. `set_constraint_value` nur treibende Mass-Constraints (Distance/
  Radius/Diameter >0, DistanceX/Y vorzeichenbehaftet, Angle Grad); `driving` nur fuer
  Mass-Constraints.
- `sketch_set_constraint_value` (seit 2026-12-25, nach 1.10.0): wuerde der neue Wert die Skizze oder ein abhaengiges Objekt ungueltig machen, bricht
  der Aufruf mit `recompute_failed` ab, nennt die betroffenen Objekte und behaelt den alten Wert. Vorher meldete er Erfolg. Bereits vorher ungueltige
  Objekte blockieren die Aenderung nicht. Andere Skizzenaenderungen (Geometrie, neue Constraints, `sketch_set_constraint_mode`) pruefen das nicht.
- `sketch_trim`: Pick-Punkt muss auf Linie/Kreis/Bogen liegen (<=0,001 mm); vorher
  fuehrte ein entfernter Punkt zu "Unknown C++ exception" bzw. nativem Absturz. Ohne
  Schnittpunkte loescht FreeCAD das gewaehlte Element (nativ, dokumentiert).
- `sketch_extend`: Inkrement ist auch fuer Boegen Bogenlaenge in mm (nativ rad, jetzt
  umgerechnet). extend/trim/fillet sind jetzt korrekt Undo/Redo-faehig (natives In-place-
  Aendern von Boegen wurde zuvor nicht in der Transaktion erfasst).
- `sketch_set_attachment(support_name=Datum)` wirkt jetzt (ObjectXY); vorher verwarf
  FreeCAD den Support ohne Unterelement still. Ausgabe `subelements` bleibt `[]`.
- `sketch_add_external`/`sketch_delete_external`: externer Index zaehlt alle projizierten
  Kanten (vorher nach Quellobjekt gruppiert -> falscher Index, Loeschen abgelehnt).
- `sketch_info` additiv: `point`, `parameter_range` (Boegen, rad), `major_radius`/
  `minor_radius`/`major_axis` (Ellipse), `degree`/`poles`/`periodic` (B-Spline),
  `external_geometries` (Index -3.., Typ, Koordinaten), `attachment.placement`.
  Constraint-`value` von Winkeln bleibt intern rad. Lesen ueber `sketch_info` macht
  ausgegebene Subelement-Revisionen nicht mehr ungueltig (Solver-Flag `FullyConstrained`
  zaehlt nicht als Geometrieaenderung).

### Stufe 4: Auswahl, Messung und Bild

Bridge-API **0.5.0**, **116 Tools**, neun neue Werkzeuge in
[geometry_ops.py](../freecad_addon/freecad_ai_bridge/geometry_ops.py).
Testnachweise und Abnahmestand: [memory.md](../memory.de.md).

| Teil | Werkzeuge |
| --- | --- |
| 4a | `list_subelements`, `select_subelement`, `resolve_subelement` |
| 4b | `measure_distance`, `measure_angle`, `check_interference`, `highlight_subelements`, `get_view_state`, `capture_view` |

`list_subelements(doc_name,obj_name,kind,filters,...)`: `kind` face/edge/vertex,
AND-verknuepfte Filter geometry_type, position, bbox, normal, axis, radius,
area, length. Position ist geometrischer Schwerpunkt, bei Vertex der Punkt;
BBox verlangt vollstaendige Einbettung in min/max. Radius/Flaeche/Laenge sind
Intervalle mit min und/oder max. Globale Dokumentkoordinaten in mm, Flaeche
mm^2, Winkel Grad; verschachtelte Placements und App::Links beruecksichtigt.
Normalen sind orientiert und nur fuer planare Flaechen definiert; Achsen sind
unorientierte analytische Achsen bzw. Tangenten gerader Kanten. Nicht vorhandene
Merkmale sind null und passen nicht zu einem entsprechenden Filter.
Typen: plane/cylinder/cone/sphere/torus/bspline_surface, line/circle/ellipse/
bspline_curve/bezier_curve, vertex/other. Kein universeller Radius fuer freie
Kurven oder Ellipsen, keine einzelne konstante Normale fuer gekruemmte Flaechen.

Standardtoleranz 0.001 in mm bzw. mm^2 fuer Flaechenintervalle, Winkeltoleranz
0.001 Grad. Nichtendliche Werte, Nullrichtungsvektoren, ungueltige Intervalle
und unbekannte Filter werden abgewiesen. `limit` 1..256, `offset` >=0;
maximal 10000 Subelemente pro Abfrage, total zaehlt alle Treffer. Pagination
gilt nur innerhalb derselben Revision. `select_subelement` verlangt exakt
einen Treffer: `selection_empty` bzw. `selection_ambiguous`, keine Rangheuristik.
Fehlende/defekte Shape: `invalid_geometry`; Touched/Invalid: `geometry_not_ready`.
Abfragen recomputen nicht heimlich.

Jeder Treffer enthaelt `selection={document,object,revision,subelement}`.
Revision ist ein opaker, pro Sitzung/Dokument erzeugter Token samt Zaehler.
Native Objektanlage/-loeschung/-aenderung, Recompute, Undo/Redo invalidieren
konservativ die Auswahlen des gesamten Dokuments, auch bei gleicher Topologie
oder nach Undo zum gleichen geometrischen Zustand. Close/reopen und Wieder-
verwendung desselben Dokument-/Objektnamens geben alten Tokens keine neue
Gueltigkeit. Kein persistenter Topological-Naming-Vertrag und keine automatische
Neuzuordnung: nach `stale_selection` geometrisch neu abfragen. Ein fehlendes
Dokument bleibt `document_not_found`. Kamera und GUI-Markierung recomputen nicht.

Die sechs vorhandenen Dress-up-Tools Part-Fillet/-Chamfer und PartDesign-
Fillet/-Chamfer/-Thickness/-Draft akzeptieren in edges/faces zusaetzlich diese
Auswahlobjekte. Alle Tokens, Besitzer und Subelementtypen werden vor Anlage
eines Folgefeatures im selben GUI-Aufruf validiert. Fehler lassen keine
Teilfeatures zurueck. **Alte Strings/Part-Integer bleiben ohne Revisionsschutz**;
auch Draft plane_name und generische Property-LinkSubs sind weiterhin Altpfade.
Die elf Batchoperationen behalten ihre bisherigen Selektoren und Allowlist.

`measure_distance` akzeptiert ganze Objekte `{document,object}` im aktuellen
Zustand oder vollstaendige Subelementauswahlen. Beide Ziele muessen dasselbe
Dokument nutzen, sonst `coordinate_system_mismatch`; keine stillschweigende
Gleichsetzung verschiedener Dokumentkoordinatensysteme. Kernel-Minimalabstand
zwischen endlichen BReps, bis zu 32 naechste Punktpaare, Gesamtanzahl und
Trunkierungsflag. `measure_angle` verlangt gerade Kanten/planare Flaechen:
Linie-Linie, Ebene-Ebene und Linie-Ebene; kleinster unorientierter Winkel
0..90 Grad, keine Drehrichtung oder Reflexwinkel. Andere Typen werden mit
`unsupported_geometry` abgewiesen.

`check_interference` verlangt ganze Objekte mit geschlossenen Solids, keine
Flaechen-/Kantenauswahl oder gemischte Solid/Flaechenformen. Es liefert Abstand
und Schnittvolumen, nicht nur Boolean. Standard: V > 1e-6 mm^3 ist Interferenz;
sonst Abstand <= 0.001 mm Kontakt, sonst getrennt. Beide Toleranzen explizit
aenderbar und im Ergebnis enthalten; `within_contact_tolerance` unabhaengig
vom Interferenzflag. Nur statischer diskreter Zustand, keine kontinuierliche
Kollisions-, Fertigungs- oder Festigkeitszusage. Altes `measure` bleibt erhalten.

`highlight_subelements` validiert 0..100 eindeutige Tokens vor dem Ersetzen
der Zielauswahl; leere Liste loescht nur die Auswahl dieses Dokuments. Keine
implizite Sichtbarkeitsaenderung, kein Dokument-Undo. Ungueltige Auswahl behaelt
vorherige Markierungen. `get_view_state` liest Kameraquaternion, Auswahl und
bis zu 256 explizite Objekte mit Visibility/ShapeColor/Transparency. Native
ShapeColor kann RGBA liefern; fuer set_color die ersten drei Kanaele verwenden.
Darstellung mit bestehenden Settern wiederherstellen. RGB verlangt endliche
Werte 0..1; Transparency bleibt auf 0..100 geklemmt und gibt nun den tatsaechlich
gesetzten Wert zurueck. Dies korrigiert die alte Antwort bei Grenzwerten.

`capture_view` adressiert ein Dokument unabhaengig vom aktiven Dokument,
64..2048 Pixel je Achse und sieben Presets isometric/front/back/top/bottom/
left/right. Fit aller sichtbaren Objekte, kein Recompute; vorher bei Bedarf
`recompute_document`. selections=null erhaelt Markierung, [] leert sie,
sonst validierte neue Markierung. Native Kamerapresets koennen Auswahl leeren;
die Bridge stellt sie vor dem Rendern dokumentuebergreifend wieder her.
Fuer zuverlaessiges Rendern wird das Zieldokument temporaer aktiviert; danach
werden vorheriges aktives Dokument und Auswahl wiederhergestellt. Die Antwort
enthaelt additiv `active_document_before` und `active_document` (Aktivdokument bei
Aufrufbeginn bzw. Rueckgabe); beide sind gleich. Das Aktivdokument ist GUI-eigener
Zustand: War das FreeCAD-Hauptfenster kurz inaktiv (z. B. Fortschrittsdialog beim
Oeffnen/Speichern), sperrt Qt MDI-Umschaltungen und reaktiviert spaeter das zuletzt
gemerkte Tab; FreeCAD setzt das Aktivdokument dann asynchron auf dessen Dokument.
Ein spaeteres `inspect_document(...).active` ist daher nicht garantiert; Tools
mit explizitem `doc_name` sind davon nicht betroffen (W2, FreeCAD 1.1.4 belegt).
Kameraanimation
wird fuer die Aufnahme deaktiviert und danach zurueckgesetzt, damit PNG und
ausgegebenes Kameraquaternion den Sollwinkel statt einen Zwischenstand zeigen.
Kamera des anderen Dokuments bleibt erhalten. Native saveImage-Ausgaben koennen
GUI-Auswahlhervorhebungen ausblenden; Markierungszustand separat mit
get_view_state pruefen, keine farbige PNG-Hervorhebung zugesagt.
Antwort: ContractResponse als **JSON-Text plus nativer MCP-PNG-Inhalt**, kein
automatisches outputSchema fuer die gemischte Inhaltsliste. Fehler liefern nur
den JSON-Vertragstext. Alte screenshot/set_view/fit_view-Signaturen unveraendert;
deren Recompute-/Aktivdokumentverhalten gilt nicht fuer capture_view.

Weitere Optionen von `capture_view` (additiv):
- `direction=[x,y,z]`: freie Blickrichtung der Kamera, ersetzt `view`; die Antwort nennt `view="custom"`.
- `section={"axis": "x"|"y"|"z", "offset": mm|null, "keep": "below"|"above"|null}`: Schnitt an einer Achsebene, Schnittflaechen orange. `offset=null`
  schneidet mittig, `keep=null` behaelt die Seite, bei der die Schnittflaeche zur Kamera zeigt. Antwort `section` mit `offset`, `keep`, `cut_faces`,
  `cut_area_mm2`.
- `objects=[Name, ...]`: nur diese Objekte zeichnen (auch ausgeblendete).
- `section`/`objects` zeichnen Formkopien in einem temporaeren Dokument: Sichtbarkeit und Kamera des Benutzers bleiben unveraendert. Gezeichnet wird
  nur BRep-Geometrie (keine Meshes, keine FEM-Farben, keine Markierung; `selections` ist damit nicht kombinierbar).
- `page_name`: Bild einer TechDraw-Seite mit Rahmen und Schriftfeld aus dem nativen SVG-Export; `width` gilt, die Hoehe folgt dem Papier. Die
  Seitenansicht wird dafuer kurz geoeffnet. Probleme der Seite stehen als Warnung in der Antwort. Keine Ersatzpruefung fuer die PDF-Ausgabe.

### Stufe 3: Dokumente und Parameter

Bridge-API **0.4.0**, insgesamt **107 Tools**. Die 22 neuen Tools benutzen
`ContractResponse`, explizite `doc_name`/interne Objektnamen und den GUI-Executor.
Sie erweitern nicht die elf Batchoperationen. Neue Modellmutationen erhalten
eine eigene Transaktion, Recompute und Pruefung auf `Invalid`-Objektzustaende
vor Commit. Fehler rollen eigene Aenderungen zurueck; eine bereits defekte
Dokumentstruktur kann weitere Aenderungen konservativ verhindern.

| Bereich | Neue Tools |
| --- | --- |
| Dokument | `inspect_document`, `lint_document` (lesender Modell-Lint, siehe CHANGELOG 2026-12-19), `activate_document`, `recompute_document`, `save_document_safe`, `close_document_safe` |
| Container | `create_container`, `set_container_members`, `set_body_tip` |
| Properties | `get_properties`, `set_properties` |
| Parameter | `get_expressions`, `set_expression`, `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias` |
| Struktur | `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`, `delete_objects` |

`inspect_document` liest Datei, GUI-Modified, Aktivzustand, Pending-Transaktion,
Objektzustaende, Mitglieder und Tips ohne Recompute. Aktivieren ist nicht undo-bar.
Gruppen/Body-Mitglieder werden als vollstaendige geordnete Namensliste ersetzt
(max. 100, keine Duplikate/Zyklen); leere Liste gruppiert aus. Bodies akzeptieren
Sketcher-Skizzen und PartDesign-Features; keine implizite Uebernahme aus anderem
Body. Vor Entfernen des Tips diesen umsetzen oder mit null leeren. Ein neuer
Tip muss PartDesign-Feature desselben Bodys sein. `rename_object` aendert nur
Label, nie Name (max. 256 Zeichen).

`get_properties` liest maximal 256 ausgewaehlte Properties mit Typ, nativen
Statusnamen, Schreibbarkeit, Einheit, Enum-Auswahl und Wert. Unbekannte Typen
liefern `supported=false`, `writable=false`, `value=null`, keinen Stringersatz.
Freigegebene native Typnamen stehen in Capabilities: Bool/Integer/Float/String,
Enumeration, Integer-/FloatConstraint, Quantity und Laenge/Abstand/Winkel/
Flaeche/Volumen/Geschwindigkeit/Beschleunigung/Druck/Kraft, Vector, Placement,
Link/LinkSub sowie native Bool-/Integer-/Float-/String-/Vector-/Placement-/
Link-/LinkSub-Listen. Keine beliebigen dynamischen Properties oder Methoden.

`set_properties` akzeptiert 1..100 Werte, Listen jeweils max. 256 Eintraege:

- Skalare behalten ihre JSON-Typen; Bool ist keine Zahl, NaN/Infinity unzulaessig.
- Quantity: `{"value":2,"unit":"cm"}`; native Einheitenumrechnung, Ausgabe
  `{"value":20,"unit":"mm"}`. Zusammengesetzte Basiseinheiten z.B. `mm*s^-2`.
- Vector: `[x,y,z]` in mm; Placement: `{"position":[x,y,z],"quaternion":[x,y,z,w]}`
  im Elternsystem, normiertes Quaternion. Listen enthalten dieselben Strukturen.
- Link: `{"document":"Doc","object":"Box"}` oder null. LinkSub:
  `{"reference":{"document":"Doc","object":"Box"},"subelements":["Face1"]}`
  oder null. Property-Links sind gleichdokumentig, existent und zyklusfrei.
  Subelemente werden aktuell aufgeloest, sind noch keine revisionsfesten Referenzen.
- Read-only/Immutable, native Constraint-Clamping, ungueltige Enums/Einheiten,
  ungueltige Referenzen und expression-getriebene Direktzuweisungen werden
  abgewiesen. Group/Tip/Origin/ExpressionEngine/Label/LinkedObject sind verwaltet;
  dafuer die dedizierten Tools verwenden. Schreibbarkeitsmetadaten beziehen
  sich auf Property-Status/Typ; bestehende Expressions separat abfragen.

Expressions verwenden native arithmetische Formeln, Einheiten und gleichdokumentige
Objekt-/Zell-/Aliasreferenzen, `+ - * / ^` und Klammern. Keine Funktionsaufrufe,
Makros, Python oder dokumentuebergreifenden Formeln. Propertypfade unterstuetzen
Komponenten und Indizes, z.B. `Placement.Base.x`, `Constraints[0]`; native
Zielkompatibilitaet wird beim Setzen geprueft. null entfernt die Expression.
Ungueltige Referenzen, Zyklen und Recompute-Fehler fuehren zu Rollback.

Spreadsheet: Zellen A1..ZZ99999, Bereiche max. 256 Zellen, Inhalte max. 4096
Zeichen. `read_spreadsheet` liefert Inhalt, ausgewerteten Skalar/Quantity und
Alias. `set_spreadsheet_cells` setzt eine Map aus Zelle zu Rohtext; fuehrendes
`=` ist Formel, null leert. Aliase sind native eindeutige Identifier; null
entfernt sie. Native reservierte Namen wie `W` werden abgewiesen. Benutzer
bestaetigte am 2026-09-16 fuer A1 `LengthParam/WidthParam/HeightParam/WallParam`
anstelle `L/W/H/t`; Geometrie und Sollwerte unveraendert.

Kopien verwenden rekursives natives Kopieren im selben Dokument, einschliesslich
referenzierter Parametertabellen. Verbleibende Quellenreferenzen verursachen
Rollback, keine angeblich unabhaengige Kopie. App::Link selbst wird nicht als
unabhaengige Kopie akzeptiert; seine Quelle kopieren. Links sind lokal oder
extern; fuer externe Links muessen **beide Dokumente vorher gespeichert** sein.
Quelldateien separat speichern/erhalten, betroffene externe Dokumente explizit
recomputen. Kein verteilter Undo-/Rollbackvertrag. Assembly-Gelenke folgen spaeter.

`get_dependencies` liefert OutList/InList und transitive Folgeobjekte.
`preview_delete` erweitert Wurzelobjekte um Abhaengige und Containerbesitz
(Mitglieder/Origin/OriginFeatures). Die Vorschau aendert nichts und simuliert
keine Geometrie. `delete_objects` verlangt exakt diese aktuelle vollstaendige
Menge als `confirmed_objects`; geaenderte Menge oder externe Abhaengige fuehren
zur Ablehnung. Native Nebenloeschungen werden vor Commit gegen die Menge geprueft.
**Migration:** Das alte `delete_object` behaelt Signatur/Ergebnis, lehnt jetzt
aber referenzierte Ziele oder Ziele mit eigenen Unterobjekten ab. Fuer diese
Faelle Vorschau plus bestaetigte Mengenloeschung verwenden.

Sichere Dateien: `save_document_safe` verlangt absoluten .FCStd-Pfad bzw.
bereits gespeichertes Dokument. Jede existierende Datei, auch beim normalen
Save, verlangt `overwrite=true`. Verzeichnisziele, fehlende Elternverzeichnisse
und von anderem offenen Dokument belegte Pfade werden abgewiesen. Nach Erfolg
wird GUI-Modified zurueckgesetzt. Bei Schreibfehler: `file_write_failed`,
`state=unknown`, moeglicher Artefaktpfad in Meldung; **kein Datei-Rollback**.
`close_document_safe` verweigert ungespeicherte Aenderungen ohne
`discard_changes=true` und verweigert offene externe Abhaengige auch mit Discard.
Fremde Pending-Transaktionen bleiben geschuetzt. Alte Save/Close behalten ihre
Signaturen und ihr ungeschuetztes Altverhalten; neue Workflows migrieren auf
die `_safe`-Tools. Strukturierter Exportschutz ist in Stufe 11 ueber exchange_export implementiert; Legacy-Exports bleiben unveraendert.

Neue Fehlercodes: `recompute_failed`, `file_exists`, `file_write_failed`,
`unsaved_changes`, `property_not_found`, `property_read_only`,
`unsupported_property`, `invalid_enum`, `invalid_unit`, `invalid_reference`,
`expression_driven`, `invalid_expression`, `invalid_alias`, `dependency_cycle`,
`confirmation_required`; bestehende Referenz-/Transaktionsfehler bleiben.

Installation: Das neue `document_ops.py` zusammen mit allen Bridge-Dateien
aktualisieren und MCP-Server neu starten; keine automatische Aenderung der
Benutzersitzung. Workspace-Abnahme: `tests/mcp_smoke.py --stage3-only`, zwei
unabhaengige Laeufe mit JSON-Transkripten/FCStd/STEP/STL im ausgegebenen TEMP-Pfad.
Parameterteil von A1 verwendet hier Part-Box/Cut; vollstaendig bestimmte
Sketcher-/PartDesign-Referenzaufgabe bleibt Stufen 5/6/8 vorbehalten.

### Historische Migration Stufe 2

82 Altwerkzeuge behalten Namen, Signaturen, optionale Dokumentdefaults und
Ergebnisformen; dazu kommen drei Tools (85 insgesamt). Bestehende Aufrufer
muessen sich fuer die Migration nicht gleichzeitig umstellen. Neue Workflows
uebergeben explizite Dokumentnamen und benutzen zurueckgegebene interne Namen.
Neue Vertragsantworten gelten fuer die drei neuen Tools; Alttools behalten
ihre Text-/Bildantworten. Additive Bridgefehler sind in beiden Pfaden gleich
klassifiziert, der alte MCP-Textpfad bleibt absichtlich kompatibel.

Bridge-API `0.3.0` bezeichnet dieses Protokoll, nicht die Distributionsversion
des MCP-Servers (aktuell `0.1.0`). Host-Paketversion und Bridge-API werden separat
ausgewiesen. MCP-SDK `mcp[cli]>=2.3.0,<3` (W3, geprueft mit 2.3.0; SDK 1.x wird nicht mehr unterstuetzt:
`MCPServer` aus `mcp.server.mcpserver`; Tool-Handler laufen im SDK 2.x in Worker-Threads, der Host serialisiert sie wie unter 1.x;
Ausnahmetexte werden als `ToolError` weitergereicht); nach Update Abhaengigkeiten
mit `pip install -e .` aktualisieren.
Addon-Dateien inklusive `contracts.py`, `batch.py`, `transactions.py` muessen gemeinsam aktualisiert
und geladen werden; danach MCP-Server neu starten, damit die Toolliste erneuert
wird. Eine alte Bridge bleibt fuer alte Tools nutzbar, bietet aber die neuen
Operationen nicht. Kein automatisches Installieren/Reload/Neustarten der
Benutzersitzung. Workspace-Testinstanz: [start_bridge.FCMacro](../tests/start_bridge.FCMacro).

Capabilities melden `atomic_batch`, `multi_document_batch`,
`mutation_preview` und `consistent_transactions` fuer den beschriebenen
Umfang als `true`. Die Variantenliste bezeichnet implementierte Bridge-Optionen,
keine pauschale native API-Garantie fuer andere FreeCAD-Versionen.
`raw_python_enabled=true` beschreibt ehrlich den noch vorhandenen Altpfad;
Normalmodusumstellung bleibt Stufe 12. CAM wird nicht aktiviert; BIM und FEM nur als opt-in Toolset.

BIM (Stufe 14, opt-in): Die `bim_*`-Tools erscheinen nur mit `FREECAD_MCP_TOOLSETS=all,bim`
(Default damals 194 Tools, seit BOM 200). Koordinaten sind dokumentglobal in mm; Level gruppieren und tragen
die Elevation. Grenzen: nicht-konvexe Raeume sind Solid-Snapshots (mit Warnung), Eck-/Wendeltreppen
fehlen nativ, Schedules haben keine IFC-Eigenschaftsspalten, `bim_create_section_view` rendert nur in
der GUI-Sitzung. IFC (14d): `bim_export_ifc` schreibt IFC4 (staged, atomar, no-clobber) und liest die Datei mit
IfcOpenShell zurueck (Hierarchie, Typen, Volumen gegen Modell, `verified`); `bim_inspect_ifc` braucht kein Dokument
(`invalid_ifc` bei defekter Datei); `bim_import_ifc` nutzt NativeIFC (der Legacy-Importer ist auf 1.1.4 defekt) und liefert
ein geometrisches IFC-Projektobjekt ohne editierbare Arch-Objekte, Materialien oder Properties (Verlustliste im Ergebnis).
Nur IFC4 zugesagt. Matrix und Abnahme: [BIM.de.md](BIM.de.md).

FEM (Stufe 15b-15e, opt-in): Die `fem_*`-Tools (`fem_create_analysis`, `fem_set_material`, `fem_add_constraint`, `fem_edit_constraint`,
`fem_inspect`, `fem_create_mesh`, `fem_mesh_info`, `fem_check`, `fem_solve`, `fem_solve_status`, `fem_cancel_solve`, `fem_get_results`, `fem_show_results`) erscheinen nur mit `FREECAD_MCP_TOOLSETS=all,fem` (Default damals 194 Tools; `all,fem` 206, `all,bim,fem` 229; seit BOM 200/212/235).
Einheiten: mm, N, MPa, kg/m^3, m/s^2; Groessen tragen immer eine Einheit (eine nackte FreeCAD-`Force`-Zahl waere mN). Flaechen und
Kraftrichtungen sind revisionsgepruefte Auswahlen (`stale_selection` nach jeder Dokumentaenderung); ohne Richtung wirkt eine Kraft
entlang der Flaechennormalen (Warnung). Eine Analyse hat einen Solver (CalculiX, statisch), ein Material und beliebig viele
Constraints (hoechstens 64, eine Eigengewichtslast); Loeschen eines Constraints ueber `preview_delete`/`delete_objects`. Netz (15c): `fem_create_mesh` laeuft Gmsh als externen Prozess in einem privaten Temp-Verzeichnis (danach entfernt), nur Tetraeder
(1./2. Ordnung), eine Netz je Analyse (erneuter Aufruf aktualisiert), Ablehnung vor dem Start bei geschaetzt mehr als 500 000 Elementen
(`limit_exceeded`), Abbruch nach 600 s (`timeout`), Gmsh-Fehler als `operation_failed`; der Aufruf blockiert den GUI-Thread und kann das
GUI-Wartelimit (`FREECAD_MCP_GUI_TIMEOUT_SECONDS`, Standard 30 s) ueberschreiten. `fem_mesh_info` (`mesh_missing` ohne Netz) meldet Knoten,
Elemente, Volumen gegen Formvolumen und Kantenverhaeltnis. Solver (15d): `fem_check` ist rein lesend und liefert eine Problemliste (`mesh_missing`, `material_missing`, `no_fixed_constraint`, `no_load`, `empty_reference`, ...).
`fem_solve` schreibt das ccx-Deck in ein privates Temp-Verzeichnis und startet ccx **ohne zu blockieren** (Job-ID, Prozess-lokal; geht beim FreeCAD-Neustart verloren: `unknown`).
Fehler vor dem Start: `precondition_failed` (gleiche Ursachen wie `fem_check`), `job_running` (fuer diese Analyse laeuft schon ein Job; abfragen statt neu starten),
`job_capacity` (hoechstens 2 gleichzeitig). `fem_solve_status` wertet das Ende einmalig aus (ccx-`*ERROR`, Exit-Code, fehlendes `.frd` -> `solver_failed` mit Hinweis auf Singularitaet,
Watchdog 600 s -> `timeout`) und laedt bei Erfolg das Ergebnisobjekt in die Analyse (eigene Transaktion, Undo entfernt es; vorherige Ergebnisse werden erst dann ersetzt;
ein fehlgeschlagener Lauf laesst sie unveraendert). `fem_cancel_solve` beendet ccx und entfernt das Temp-Verzeichnis; bei beendeten oder unbekannten Jobs nur Meldung.
`fem_show_results` (15f, 2026-12-27): PNG des letzten Ergebnisses (`field` = `von_mises` oder `displacement`, `deformation_scale` null = groesste Verschiebung als 5 % der Diagonale, 0 = unverformt,
Kameravorgaben wie `capture_view`). Farben blau (Minimum), gruen (Mitte), rot (Maximum); `data.legend` nennt die drei Werte. Nur GUI: kein Recompute, kein Undo-Eintrag. Ohne `keep_visible` werden Sichtbarkeit
und Verformung zurueckgesetzt; das ausgeblendete Ergebnisnetz behaelt die Knotenfarben (FreeCAD 1.1.4 stuerzt beim Entfernen ueber eine leere Liste ab).

`fem_get_results`: groesste Verschiebung (mm) und von-Mises-Spannung (MPa) mit Knoten und Ort, Reaktionskraefte je fester Menge, Summe und angesetzte Kraft; `stale=true`, wenn
Material, Constraints oder Netz seit dem Lauf geaendert wurden; ohne Ergebnis `results_missing`. Jede Antwort traegt den Hinweis "Solver observation, not a strength approval".
`bridge_api_version` bleibt 0.11.0: rein additiv, opt-in, Default-Vertrag unveraendert. Matrix: [FEM.de.md](FEM.de.md).

## Eigenschaften und Stueckliste (M1/M2, 2026-12-08)

Sechs additive Default-Tools (194 -> 200): `add_properties`, `remove_properties`, `set_properties_bulk` (Toolset `core`), `assembly_create_bom`,
`assembly_get_bom`, `assembly_export_bom` (Toolset `assembly`); dazu drei opt-in Tools im Toolset `procurement` (siehe unten). `bridge_api_version` bleibt **0.11.0** (kein Bump, Praezedenz BIM/FEM),
keine bisher akzeptierte Eingabe wird abgelehnt. Idee, Eingabepruefung und Grundcode von `add_properties`/`create_bom`/`export_bom`
stammen aus PR 3 von calebcsimmons; die Umsetzung hier ist ein Nachbau (Matrix, Kriterien und Entscheidungen: [BOM.de.md](BOM.de.md)).

- `add_properties(doc_name, obj_name, properties?, preset?)`: 1..32 Definitionen `{name, type, group="Custom", doc, choices}` mit `type` in
  `string|bool|integer|float|enumeration` (float ohne Einheit). Werte setzt man danach mit `set_properties` (Enumeration beginnt mit der ersten
  Auswahl). `preset="procurement"` legt in der Gruppe `Procurement` PartNumber, Manufacturer, Description, Material, Supplier, SupplierURL,
  UnitCost (float), Currency, DatasheetURL und ProcurementStatus (Draft/Proposed/Approved/Ordered/Received) an; vorhandene Namen werden
  uebersprungen und in `skipped`/`warnings` gemeldet (z. B. besitzt `App::Part` bereits `Material`). Eigene Definition gewinnt gegen das Preset.
  Atomar (Validierung vor jeder Aenderung, bei Fehler Rueckbau, eine Undo-Einheit). Fehler: `property_exists` (auch fuer eingebaute Namen),
  `invalid_arguments` (Name, Typ, verwaltete Namen, Duplikate, Auswahlwerte, Gruppe/Doku-Laenge, unbekannte Felder), `recompute_failed`.
- `remove_properties(doc_name, obj_name, names)`: 1..32 eindeutige Namen; nur dynamische Properties der fuenf Typen, nicht schreibgeschuetzt,
  nicht an eine Expression gebunden. Eingebaute, verwaltete und andere dynamische Typen (z. B. Links): `property_not_removable`; unbekannt:
  `property_not_found`; Expression: `expression_driven`. Alles oder nichts; Undo stellt Property und Wert wieder her. Grenze: Eine von einer
  Workbench dynamisch angelegte Property eines dieser fuenf Typen ist von einer eigenen nicht unterscheidbar und damit entfernbar.
- `assembly_create_bom(doc_name, name="BillOfMaterials", columns?, assembly_name?, detail_parts, detail_sub_assemblies, only_parts)`:
  natives `Assembly::BomObject` (unter der `BomGroup` der Baugruppe, sonst Dokumentwurzel). `columns` 1..64 eindeutige Namen;
  Standard Index, Name, Quantity plus `.PartNumber`, `.Manufacturer`, `.Description`, `.Material`, `.Supplier`, `.SupplierURL`, `.UnitCost`, `.Currency`,
  `.DatasheetURL`, `.ProcurementStatus`; ein Name mit `.` liest diese Property des Teils. Eine Undo-Einheit.
- **Snapshot-Regel (Befund FreeCAD 1.1.4):** Die BOM aktualisiert sich nach Modelländerungen nicht selbst (auch nicht nach `recompute_document`);
  erst `touch` plus Recompute des BOM-Objekts schreibt die Zellen neu. `assembly_get_bom` und `assembly_export_bom` haben deshalb `refresh`
  (Standard `true`): aktualisiert nur dieses Objekt (`touch`, `recompute([bom])`; andere beruehrte Objekte werden nicht neu berechnet) als **abgeleitete Daten ausserhalb
  des Undo-Verlaufs** (ein Undo der Refresh-Transaktion liess die BOM leer zurueck, daher keine Transaktion); ein Undo einer Modelländerung stellt die BOM
  nicht zurueck, erneut aktualisieren. `refresh=false` liest den gespeicherten Stand (Warnung) ohne das Dokument zu veraendern. Bei fremder offener
  Transaktion: `transaction_conflict` (beide Modi bei `export`, bei `get` nur mit `refresh=true`).
- `assembly_get_bom(doc_name, bom_name, refresh=true, offset=0, limit=200)`: `columns` (Kopfzeile), `rows` seitenweise (Texte, ganze Zahlen,
  Gleitkommazahlen; Index ist Text), `total_rows`, `has_more`. Gelesen werden die nativen Zellen (kein TSV-Umweg, der Anfuehrungszeichen/Zeilenumbrueche
  veraendert); hoechstens 5000 Zeilen (`limit_exceeded`). Kein `Assembly::BomObject`: `invalid_arguments`.
- `assembly_export_bom(doc_name, bom_name, path, overwrite=false, refresh=true, delimiter=comma|semicolon|tab, encoding=utf-8|utf-8-sig)`: CSV nach RFC 4180
  (Anfuehrungszeichen bei Trenner, Anfuehrungszeichen und Zeilenumbruch), absoluter Pfad `.csv`, vorhandener Zielordner, no-clobber ohne `overwrite`
  (`file_exists`), gestufte atomare Veroeffentlichung (`os.link`/`os.replace`, keine Teildatei), `empty_bom`, `file_write_failed` (Zustand `unknown`).
  Warnung bei Zellen, die mit `=`, `+` oder `@` beginnen (Tabellenkalkulationen koennten sie als Formel lesen). Dateiausgabe ist nicht undo-faehig.
- `set_properties_bulk(doc_name, items)`: 1..100 Eintraege `{obj_name, values}` (obj_name eindeutig, hoechstens 500 Werte insgesamt), jeder Eintrag wird wie bei
  `set_properties` vollstaendig validiert, bevor etwas gesetzt wird; ein Fehler laesst alle Objekte unveraendert; ein Recompute, eine Undo-Einheit; Ergebnis `objects` (je Objekt wie
  `get_properties`) und `references`.
- `assembly_export_bom(..., format=csv|json)`: `json` schreibt `{columns, rows:[{Spalte: Wert}]}` (Endung `.json`, `delimiter` ignoriert); Endung und Format muessen zusammenpassen.
- Toolset `procurement` (opt-in, `FREECAD_MCP_TOOLSETS=all,procurement` = 203 Tools): wertet die Zeilen einer BOM aus (Funktionen in `assembly_ops`), keine Preis-, Beschaffungs- oder Festigkeitszusage.
  `procurement_check_bom(doc_name, bom_name, required=[PartNumber, Material], refresh, missing_markers)`: Befunde `column_missing`, `missing_value`, `duplicate_part_number`, `invalid_quantity`,
  `empty_entry`; nichts wird repariert. Fehlt einem Teil die Property ganz, traegt FreeCAD einen lokalisierten Platzhalter ein ("N/A", deutsch "Keine Angaben"); beide zaehlen als fehlend,
  weitere Texte ueber `missing_markers`. `procurement_summarize_bom(..., value_columns=[.UnitCost], group_by?)`: Summe Menge x Wert je Spalte und Gruppe (z. B. `.Currency`), ohne Waehrungs-
  oder Einheitenumrechnung; leere/nichtnumerische Werte werden uebersprungen und gelistet; `column_missing`. **Abweichung vom Vorschlag M09:** keine Masse aus Dichte x Volumen (die BOM kennt nur Namen,
  keine Objekte); eine Masse ergibt sich aus einer numerischen Spalte (eigene Float-Property `Mass`, Spalte `.Mass`). `procurement_bom_to_spreadsheet(..., sheet_name="BOMSheet", overwrite, refresh)`: statische
  Kopie in ein `Spreadsheet::Sheet` (Kopfzeile, hoechstens 20000 Zellen), Text bleibt Text; ein Undo-Schritt; `object_exists`; `overwrite` ersetzt das Objekt (Undo stellt es wieder her; ein an Ort und Stelle geleertes
  Blatt wuerde nach Undo leer bleiben), abgelehnt bei Referenzen auf das Blatt (`dependency_conflict`). Die native BOM wertet Property-Text, der mit `=` beginnt, als Formel aus (Wert 2 fuer `=1+1`); die Kopie spiegelt die BOM.
- **Unterbaugruppen:** `assembly_add_component` mit einer Baugruppe als Quelle funktioniert jetzt (Fix: `LinkTransform` nur setzen, wenn vorhanden); `Assembly::AssemblyLink` zaehlt als Komponente in `inspect_assembly`,
  `check_collisions` (meldet ohne aufgeloeste Form `invalid_geometry`) und den Komponentenpruefungen. In der BOM erscheint die Unterbaugruppe als eigene Zeile (Index 4) mit ihren Teilen darunter (4.1, ...).
- Executor: `get_bom`/`export_bom`/`check_bom`/`summarize_bom`/`bom_to_spreadsheet` laufen ohne aeussere Dokumenttransaktion (`bom_to_spreadsheet` oeffnet seine eigene); `create_bom`, `add/remove_properties` und `set_properties_bulk` mutierend mit Rollback.
- Grenzen: Die BOM ist ein Snapshot; Masse, Kosten und Pruefungen (M07-M10) gibt es nicht (opt-in `procurement`, nur auf Auftrag); die Mengen zaehlt das native Assembly-Modul.
  Nicht umgesetzt: XLSX (neue Abhaengigkeit). M11 (TechDraw-Stueckliste): Tabelle seit M4a (2026-12-15, `techdraw_create_bom_table`, Default 201 Tools), Positionsnummern seit M4b (2026-12-15, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, Default 203 Tools); Details in [BOM.de.md](BOM.de.md).

## Dokumentsperren (A2, 2026-12-20, opt-in)

- **Aktivierung:** Addon-Umgebung `FREECAD_MCP_LOCKS=1` (sonst Verhalten unveraendert; `get_capabilities.document_locks.enabled`). Toolset `coordination`
  (`FREECAD_MCP_TOOLSETS=all,coordination`, Default bleibt 214 Tools, mit Toolset 218): `claim_document(doc_name, ttl_seconds=900)`, `release_document(doc_name)`,
  `get_document_locks()`, ab A4 `get_activity_log(limit, agent)`.
- **Identitaet:** Der MCP-Server sendet bei jedem XML-RPC-Aufruf den HTTP-Header `X-FreeCAD-MCP-Agent` mit `FREECAD_MCP_AGENT_ID` (`[A-Za-z0-9_.-]{1,64}`, sonst
  zufaellig `agent-<12 hex>` je Prozess; ungueltige ID = Startfehler). Die Bruecke liest den Header auf dem RPC-Thread (Signaturen von `execute_function`/`start_job`
  unveraendert). Fehlt oder ist er ungueltig, gilt der Agent `anonymous`; er kann nichts beanspruchen (`agent_unidentified`), wird aber wie jeder fremde Agent gesperrt.
- **Einstufung** (`locks.py`): `READ_OPERATIONS` (immer erlaubt), `SESSION_OPERATIONS` (`create_document`, `open_document`, `activate_document`, `set_view`, `fit_all`; immer erlaubt),
  alles andere ist ein Schreibzugriff auf `doc_name` (bei `save_document`/`close_document` auf `name`; bei `execute_batch` auf die `doc_name` aller Schritte; Vorschau ist lesend).
  Ein Host-Test erzwingt, dass jede Operation der Bridge-Module so eingestuft ist und jede schreibende ein `doc_name` hat; eine umbenannte Funktion faellt nicht still auf "schreibend".
- **Durchsetzung:** vor dem Einreihen auf dem RPC-Thread (`execute_function`, `start_job`). Fremder Schreibzugriff auf ein beanspruchtes Dokument: Fehler `document_locked`,
  `references=[{"document"}]`, `diagnostics={document, owner, since, expires_at}` (ISO-8601 UTC), Modell unveraendert (es lief nichts; `state` bleibt der Standardwert `unknown`). Nicht beanspruchte Dokumente sind frei.
- **Tools:** `claim_document` (ttl 1..14400 s, wiederholt = verlaengern, `extended`), `release_document` (`released` false wenn frei; fremde Sperre = `document_locked`),
  `get_document_locks` (`locks[]`). Ohne Schalter `locks_disabled`; ungueltige Werte `invalid_arguments`.
- **Ablauf/Verlust:** nur Zeitablauf (Default 900 s, max. 4 h), kein Heartbeat; FreeCAD-Neustart loescht alle Sperren; Schliessen eines Dokuments gibt seine Sperre nicht frei (Ablauf).
- **`document_required`:** Seit 2.0 nennt jeder Schreibzugriff sein Dokument; ein Aufruf ohne Dokument wird immer abgewiesen, mit oder ohne fremde Sperre.
- **Aktivitaetsprotokoll (A4, Toolset `coordination`):** `get_activity_log(limit=50 (1..500), agent?)` -> `{entries[], held, matching, max_entries, dropped}`; Eintrag `{seq, time (ISO UTC), agent, operation "modul.funktion", documents[], status "ok"|<Fehlercode>|"queued", job_id?}`, aelteste zuerst. Nur aendernde Aufrufe (nicht lesend/Sitzung), Ring von 500 im Speicher des FreeCAD-Prozesses, keine Argumente gespeichert, auch abgewiesene Aufrufe (`document_locked`, `document_required`) erscheinen. Aktiv unabhaengig von `FREECAD_MCP_LOCKS`. Job-Records (`get_job`) enthalten `submitted_by`; `document_locked`-Fehler `diagnostics.requested_by`. Die Agenten-ID ist ein Etikett, kein Beweis (A3 wuerde Authentisierung liefern).
- **Grenzen:** je Dokument, nicht je Objekt/Body; Schutz vor Versehen, keine Sicherheit (Agenten-ID ist ein Etikett; der Entwicklerpfad `execute` ist nicht abgedeckt; A3 wuerde Authentisierung liefern).
  Aktives Dokument/Auswahl bleiben gemeinsamer Zustand. Nicht geprueft: mehr als zwei Agenten, Sperren ueber Benutzerkonten.

## Bridge-Token (A3, 2026-12-20, opt-in)

- **Aktivierung:** Umgebungsvariable `FREECAD_MCP_TOKEN` in FreeCAD (Addon) und im MCP-Server (gleicher Wert; 16..512 druckbare Zeichen ohne Leerzeichen). Nicht gesetzt/leer = keine Authentisierung (Default unveraendert).
- **Protokoll:** Der MCP-Server sendet bei jedem XML-RPC-Aufruf `Authorization: Bearer <Token>`. Die Bruecke prueft im `do_POST` **vor** dem Verarbeiten (`auth.reject_unauthorized`, `hmac.compare_digest`) und antwortet sonst
  mit HTTP 401 (`WWW-Authenticate: Bearer`, leerer Body; der Request-Body wird bis 1 MiB gelesen und verworfen). Gilt fuer alle Methoden einschliesslich `ping`.
- **Fehlerbilder:** `connect` meldet "Failed to connect ...: the bridge requires a token: set the same FREECAD_MCP_TOKEN ..."; andere Tools `ConnectionError` mit demselben Hinweis. Ein fehlerhaftes Token (zu kurz/lang, Leerzeichen, Steuerzeichen)
  ist ein Startfehler der Bruecke (`start_server`, Konsole) bzw. ein klarer Fehler im MCP-Server (`FREECAD_MCP_TOKEN must be 16..512 printable characters without spaces`), nie ein stiller Rueckfall auf "offen".
- **Geheimhaltung:** Das Token erscheint in keinem Log, keiner Fehlermeldung, keinem Tool-Ergebnis; `get_capabilities.authentication = {token_required, scheme: "Bearer", transport: "plain HTTP on loopback"}` nennt nur, ob eines verlangt wird.
- **Grenzen:** Kein TLS (HTTP auf Loopback), kein Schutz vor einem Prozess desselben Benutzers (liest die Umgebung); kein Token-Wechsel im laufenden Betrieb (beide Seiten neu starten); eine Bruecke, ein Token (alle Agenten teilen es; Agenten-IDs aus A2/A4 bleiben Etiketten).
  Loopback-Bindung und `execute_python`-Sperre bleiben unabhaengig davon bestehen.

Pruefkriterien: [ACCEPTANCE.md](archive/ACCEPTANCE.md). Aktueller Abnahmestatus und
reproduzierbare Testbefehle stehen in [memory.md](../memory.de.md).

## Massenkennwerte, Explosionsansicht, Parameterstudie (2026-12-15)

- `get_mass_properties(doc_name, obj_names[1..50], density_kg_m3?, densities?, combine=true)`: nur geschlossene Solids; Einheiten mm, mm^2, mm^3, kg, kg*mm^2 (Tensor um den Schwerpunkt), Dichte in kg/m^3 (0 < d <= 30000). `total` bei mehreren Objekten (Masse/Schwerpunkt/Tensor nur mit Dichte fuer alle). Fehler: `object_not_found`, `unsupported_geometry`, `invalid_geometry`, `invalid_arguments`.
- `assembly_create_exploded_view(doc_name, assembly_name, mode=radial|axis|manual, factor, distance, axis, offsets, name)`: erzeugt ein `Part::Feature` mit Properties `MCPExploded*`; `offsets_mm` je Komponente im Ergebnis; `assembly_update_exploded_view` berechnet mit gespeicherten Parametern neu (`moved`, `removed_components`). Fehler: `empty_assembly`, `invalid_reference`, `invalid_arguments`, `drawing_reference_lost`.
- `run_parameter_study(doc_name, parameters[1..8], outputs[1..24], mode=grid|zip, max_runs<=200, apply_run?)`: Laeufe `runs[].values/results/error`, `baseline`, `restored`, `applied`. Ein Fehlerlauf bricht die Studie nicht ab. Fehler: `limit_exceeded`, `property_not_found`, `invalid_alias`, `transaction_conflict`, `invalid_arguments`.
- `run_parameter_study` outputs `mass_kg` (`density_kg_m3`) and `interference_volume_mm3` (`other_object`).
- `manage_configurations(doc_name, action=list|save|apply|delete|export|import_table, name?, values?, suppressed?, overwrite?, path?, directory?, format?, obj_names?, step_schema?)`: values are addressed as `Object.parameter`; stored in the document object `MCP_Parameters`; `apply` is one undo step with rollback. Errors include `configuration_not_found`, `configuration_exists`, `range_violation`, `expression_driven`, `file_exists`.
- `manage_parameters(doc_name, action=list|promote|set_range|check_ranges, items?, ranges?, varset?)`: ranges apply to numeric VarSet variables and are enforced by `edit_varset` and configuration apply/export only.
- `get_skill(name?)`: without `name` the list of skills with descriptions, else the text. No FreeCAD access.

## Surface, ShapeBinder (2026-12-16)

- `part_surface(kind=filling|geom_fill|sections|extend, sources, fill_type=Stretched, extend_ratio, name)`: `sources` = `[{obj_name, edges}]` bzw. `[{obj_name, faces}]` (extend, genau eine Flaeche); `extend_ratio` ist der Anteil der Flaechengroesse je Seite. Ergebnis wie die anderen Part-Tools plus `area`, `kind`. Fehler als `ValueError` (Kante/Face nicht vorhanden, doppelt, falsche Anzahl, Neuberechnung fehlgeschlagen; dann ohne Restobjekt).
- `partdesign_shapebinder(body_name, sources=[{obj_name, subelements?}], bind_mode, fuse, make_face, refine, name)`: Quellen ausserhalb des Bodys; der Binder wird nicht Tip. Ergebnis: `faces`, `edges`, `bounding_box`.
- MCP-Prompts `freecad_workflow(topic)`, `review_model(doc_name, obj_name)`; Ressourcen `freecad://guide/workflows`, `.../errors`, `.../toolsets`.


## Tool-Annotationen, VarSet, Berichtsansicht, 3MF/IGES (2026-12-22)

- **MCP-Annotationen:** Jedes Tool traegt `title`, `readOnlyHint`, `destructiveHint`, `idempotentHint` und `openWorldHint`. Zentral
  abgeleitet in `src/freecad_mcp/annotations.py` und beim Registrieren in `SchemaMCP.tool` gesetzt; Namen, Schemas und Defaults
  bleiben unveraendert. Regeln: lesend = explizite Liste `READ_ONLY_TOOLS`; zerstoerend (nur bei nicht lesenden Tools) = loeschen,
  entfernen, Dokument schliessen, Undo/Redo, freier Code, Batch (kann loeschen), Speichern/Export, sowie jedes Tool mit Parameter
  `overwrite` oder `discard_changes`; idempotent = lesend, `set_*` und einige Zustandswechsel; `openWorldHint` nur `execute_python`.
  Die Hinweise sind Information fuer den Client, keine Durchsetzung.
- **VarSet** (`App::VarSet`, FreeCAD 1.1, Toolset `core`): `create_varset(doc_name, name="Variables", variables)`, `edit_varset(doc_name,
  varset_name, add, set_values, remove)`, `inspect_varset(doc_name, varset_name?)`. Variablentypen: string, bool, integer, float,
  enumeration, length (mm), angle (deg), area (mm^2), volume (mm^3); Mengenwerte als Zahl in der Basiseinheit oder mit `unit`
  (`{"value": 1, "unit": "in"}`). `edit_varset` validiert alles vor der ersten Aenderung und fuehrt add, set_values, remove in einem
  Undo-Schritt aus. Fehler: `object_exists`, `property_exists`, `property_not_found`, `invalid_unit`, `invalid_enum`,
  `expression_driven` (Variable hat selbst einen Ausdruck), `dependency_conflict` (Variable wird von Ausdruecken benutzt, Entfernen
  abgelehnt), `invalid_arguments`, `recompute_failed`. Objekteigenschaften werden mit `set_expression` gebunden
  (`Variables.Width * 2`); `inspect_varset` listet je Variable die nutzenden Ausdruecke (`used_by`, bis 64). Zuvor reichten
  `add_properties`/`remove_properties` nur fuer Text/Zahl/Bool/Enum ohne Einheit.
- **`get_console_log`** (Toolset `core`, lesend): Ende der FreeCAD-Berichtsansicht ueber den GUI-Executor (kein eigener Pfad am
  Executor vorbei: Qt-Zugriff nur im GUI-Thread). Parameter `max_entries` (1..500), `level` (all|error|warning|info), `since_cursor`,
  `since_time` (HH:MM:SS, nur derselbe Tag), `contains`. Ein Eintrag ist eine zeitgestempelte Meldung samt Folgezeilen (Traceback).
  Die Berichtsansicht speichert keine Stufe: `level` wird aus dem Text abgeleitet (`level_source: text_heuristic`); Debug-Log-Zeilen
  fehlen. Text je Eintrag bis 2000 Zeichen, gesamt etwa 24000. `next_cursor` fuer inkrementelles Lesen, `cursor_reset` nach Leeren der
  Ansicht. Fehler: `console_unavailable` (kein GUI/keine Berichtsansicht), `invalid_arguments`. Es wird nichts ausgefuehrt oder eingegeben.
- **3MF und IGES** in `exchange_export`/`exchange_import`: `options.format` `3mf` (optional `linear_deflection`, `angular_deflection`
  wie STL/OBJ, alle Auswahlobjekte als ein Dreiecksnetz in mm) und `iges` (nativ, mm, Endung `.iges`/`.igs`). Gleiche Dateiregeln wie
  die uebrigen Formate (absoluter Pfad, Endung muss passen, `file_exists` ohne `overwrite`, atomare Veroeffentlichung). IGES-Export
  prueft die mm-Einheit im Dateikopf; IGES-Import liest ueber `Part.read` und naeht lose Flaechen zu einem Volumenkoerper, wenn sie eine
  geschlossene Schale bilden (sonst offene Flaechen mit Warnung). Farben, Struktur und Namen bleiben nicht erhalten. Fehlt der
  3MF- oder IGES-Schreiber im FreeCAD-Build, folgt `unsupported_feature`. Geprueft auf 1.1.4 und 26.3.0.

## Wedge, Helix, ShapeString und Dokumentvergleich (2026-12-22)

- **`part_wedge`** (Toolset `part`): `Part::Wedge` mit Grundrechteck bei `y_min` (`x_min..x_max`, `z_min..z_max`) und Deckrechteck bei `y_max`
  (`x2_min..x2_max`, `z2_min..z2_max`), alle zehn Werte Pflicht (mm, Betrag <= 1e6), dazu Versatz `x`, `y`, `z`. Gueltig: `x_min < x_max`,
  `y_min < y_max`, `z_min < z_max`, `x2_min <= x2_max`, `z2_min <= z2_max` (Gleichheit ergibt Grat bzw. Spitze). Ergebnis wie die
  anderen Primitive plus `bounding_box_mm {min, max}`. Volumen: `V = h/6 * (A1 + 4*Am + A2)` mit `h = y_max - y_min`,
  `Am = ((dx1+dx2)/2) * ((dz1+dz2)/2)`. Verletzung: `ValueError` (Tool-Fehler, nichts angelegt).
- **`part_helix`** (Toolset `part`): `Part::Helix` als Draht um +Z ab `(x, y, z)`; `pitch`, `height`, `radius` > 0 (mm), `angle` (Kegelhalbwinkel,
  -80..80 Grad, 0 = zylindrisch), `left_handed` (bool), `height / pitch <= 1000` Windungen; ein negativer Winkel darf den Radius ueber die Hoehe nicht
  auf 0 oder darunter bringen. Ergebnis: Objektdaten, `length`, `turns`, `bounding_box_mm`; kein Volumen. Laenge fuer Winkel 0:
  `height/pitch * sqrt((2*pi*radius)^2 + pitch^2)`.
- **`part_shapestring`** (Toolset `part`): Draft-ShapeString als Compound ebener Flaechen in der XY-Ebene ab `(x, y, z)`; `text` 1..200 Zeichen, einzeilig
  (keine Steuerzeichen), `height` (Grossbuchstabenhoehe, mm, <= 100000), `tracking` (mm). **Schrift:** `font_file` null = die mit FreeCAD gelieferte
  osifont (`<Ressourcenordner>/Mod/TechDraw/Resources/fonts/osifont-lgpl3fe.ttf`, fester Pfad, keine Suche); sonst nur ein vom Benutzer genannter
  absoluter Pfad einer vorhandenen regulaeren Datei mit Endung `.ttf`, `.otf` oder `.ttc`, nichtleer, hoechstens 64 MiB, mit
  TrueType/OpenType-Signatur. Fehler `invalid_arguments` (Pfad fehlt/relativ/falsche Endung/keine Schrift), `unsupported_feature` (mitgelieferte Schrift
  fehlt im Build), `operation_failed` (keine Umrisse; das angelegte Objekt wird wieder entfernt). Draft legt den internen Namen fest
  (`ShapeString`, `ShapeString001`, ...): `name` wird das Label, der Rueckgabewert `name` ist der Verweis. Ergebnis: Objektdaten, `area`,
  `bounding_box_mm`, `font_file`, `bundled_font`.
- **`part_extrude`** nimmt zusaetzlich ein Compound, das nur aus Flaechen besteht (ShapeString-Schrift), und extrudiert es flaechenweise; alle
  uebrigen Eingaben unveraendert (Wire/Face, sonst `must be one of: Face, Wire`).
- **`compare_document_state(doc_name, path, object_names?, relative_tolerance=1e-6, length_tolerance_mm=1e-4, density_kg_m3?, limit=200)`**
  (Toolset `core`, lesend, Entscheidung: eigenes Tool statt Erweiterung von `lint_document`, weil Eingabe (Datei) und Ausgabe (Vorher/Nachher) anders sind
  und `lint_document` ohne Datei auskommt). `path`: absolut, Endung `.FCStd`, vorhandene nichtleere regulaere Datei <= 512 MiB; sie wird als ZIP-Archiv
  gelesen (`Document.xml` <= 64 MiB, je BRep-Teil <= 256 MiB, zusammen <= 1 GiB, <= 5000 Objekte), **nie als Dokument geoeffnet**, nichts wird
  geschrieben, das offene Dokument wird weder neu berechnet noch veraendert. Verglichen wird je Objektname: Typ, Formtyp, Volumen (nur Solids), Flaeche,
  optional `mass_kg` (Volumen mal Dichte), Bounding-Box und Schwerpunkt (exakte Geometrie, nicht Tessellation), Zahl der Solids/Flaechen/Kanten, dazu
  Objekte nur in der Datei (`object_missing`) oder nur im Dokument (`object_added`). Toleranz: `|a-b| <= max(1e-9, relative_tolerance * max(|a|,|b|))` fuer
  Volumen, Flaeche, Masse; absolut `length_tolerance_mm` je Koordinate fuer Bounding-Box und Schwerpunkt; Zaehler exakt. Ergebnis: `matches`,
  `summary {compared, equal, different, only_in_file, only_in_document, not_comparable, differences}`, `differences[]` (`object`, `kind`, `stored`,
  `current`, `delta`, `tolerance`), `objects[]` (Status und Kennzahlen, abweichende zuerst), `touched_objects` (veraenderte, noch nicht neu berechnete
  Objekte, deren Formen veraltet sein koennen), `truncated` (Listen auf `limit` gekuerzt, Zaehler vollstaendig). Fehler: `document_not_found`,
  `object_not_found`, `invalid_arguments` (Pfad, Archiv, Toleranzen). Mit `object_names` werden nur diese Objekte verglichen. Kein Nachweis einer
  Festigkeit oder Fertigungsgenauigkeit.

## Skizzenprofile und gebundene Masse (2026-12-24)

- `sketch_add_profile(doc_name, sketch_name, name, profile, construction=false) -> ContractResponse` (Toolset `sketch`): ein vollstaendig
  bestimmtes Profil in einer vorhandenen Skizze, benannte Masse `<name>_<Mass>`, Zahl oder `{"expression": ...}`. Arten, Felder, Fehler und
  Rueckgabe: [SKETCH_PROFILES.de.md](SKETCH_PROFILES.de.md).
- `sketch_info`: je Constraint zusaetzlich `name` (`null` ohne Namen).
- `execute_batch`/`start_batch_job`: zwoelfte Operation `sketch_add_profile`; Profile werden vor der ersten Aenderung geprueft (`invalid_batch`).
- **Migration:** `sketch_set_constraint_value` lehnt Masse mit Expression mit `expression_driven` ab. Bisher wurde der Wert angenommen und beim
  naechsten Recompute durch die Expression ersetzt. Aufrufer aendern die Variable oder loesen zuerst die Bindung (`set_expression` mit `null`).

## Skizze und PartDesign im Stapel, Bindungen nach Undo/Redo (2026-12-24)

- `execute_batch`/`start_batch_job`: sieben weitere Operationen `partdesign_body`, `create_sketch`, `partdesign_pad`, `_pocket`, `_revolution`, `_groove`,
  `_hole` (zusammen 19). `body_name` und `sketch_name` nehmen `{"$ref": id}`; die Art des Zielschritts wird vorab geprueft. Flaechen- und
  Kantenauswahlen (`*_selection`) lehnt die Vorabpruefung mit `invalid_batch` ab. Vertrag: [BATCH_MODELING.de.md](BATCH_MODELING.de.md).
- Q2: acht weitere Operationen (zusammen 27): `create_varset`, `partdesign_datum`, `_linear_pattern`, `_polar_pattern`, `_mirrored`, `_multi_transform`, `_loft`,
  `_subtractive_loft`. `$ref` gilt auch fuer `feature_name`, `axis_name`, `direction_name`, `plane_name` und je Eintrag in `feature_names`, `sketch_names` und `transformations`.
- `undo`, `redo` und das Rollback einer Bridge-Transaktion setzen Expressions wiederhergestellter Objekte neu; `undo`/`redo` melden sie additiv in
  `rebound_expressions`. Die Schaltflaechen in FreeCAD selbst sind davon nicht erfasst.

## Flaechen des eigenen Body (2026-12-24)

- Betroffen: `sketch_set_attachment`, `partdesign_datum` und `up_to_face` bei `partdesign_pad`/`partdesign_pocket`. Eine Auswahl auf dem **eigenen** Body wird auf dasselbe
  Unterelement des Tips umgeleitet; das Ergebnis nennt additiv `redirected_support: {"from": Body, "to": Tip}`. Grund: Der Body haengt vom neuen Element ab, der
  Abhaengigkeitskreis rechnet in FreeCAD nur zufaellig richtig. Bestehende Aufrufe bleiben gueltig.
- Typ und Lage beider Unterelemente werden verglichen; bei Abweichung oder fehlendem Tip `invalid_reference`.
- **Migration:** `sketch_set_attachment` lehnt eine Flaeche ab, deren Feature aus dieser Skizze entstanden ist (`dependency_conflict`); bisher entstand ein Kreis.

## Kantenfilter fuer Fillet und Chamfer (2026-12-24)

- `partdesign_fillet`/`partdesign_chamfer`: genau eines von `edges` und `edge_filter` (`{"filters": {...}, "expected_count": n}`). `edges` ist im Schema nicht mehr Pflicht,
  bestehende Aufrufe gelten weiter; das Ergebnis nennt additiv `selected_edges`. Falsche Anzahl: `selection_count_mismatch` mit Liste der Treffer, keine Aenderung.
- `list_subelements`/`select_subelement`: fuer `kind="edge"` zusaetzlich `convexity` (`convex`/`concave`) und `on_face` (Flaechenfilter, genau eine Flaeche).
- Auf FreeCAD 1.x wird die Basis vor Fillet/Chamfer neu berechnet, bis die internen Kantennamen stabil sind. Vertrag: [EDGE_FILTER.de.md](EDGE_FILTER.de.md).
- K2: `part_fillet`/`part_chamfer` nehmen ebenfalls `edge_filter` (Ergebnis additiv `selected_edges`). `execute_batch`/`start_batch_job` kennen `partdesign_fillet` und
  `partdesign_chamfer` (nur mit `edge_filter`), zusammen 29 Operationen ohne BIM.

## Volumenaenderung und Aussenmasse in PartDesign-Ergebnissen (2026-12-25)

Additiv, keine Migration. Gilt fuer alle PartDesign-Features (Pad, Pocket, Revolution, Groove, Loft, Pipe, Hole, Fillet, Chamfer, Thickness, Draft, Muster,
MultiTransform, `partdesign_edit_feature`), auch als Schritt in `execute_batch`/`start_batch_job`. Nicht fuer `partdesign_body`, Bezugselemente, ShapeBinder und Part-Tools.

- `volume_change` (mm^3): Volumen des Features minus Volumen seiner Basis (`BaseFeature`); beim ersten Feature das ganze Volumen. Abzug ist negativ, 0 heisst: das
  Feature hat nichts veraendert (z. B. Tasche neben dem Teil; weiterhin Erfolg). Bei `edit_feature` der Beitrag des bearbeiteten Features, nicht die Differenz zu vorher.
- `bounding_box` (`{"min": [x, y, z], "max": [x, y, z]}`, mm): exakte BRep-Grenzen des Koerpers nach diesem Feature, in Body-Koordinaten.

## Toolset `basic` und Hinweis bei verkleinerter Toolliste (2026-12-25)

Additiv, Standard unveraendert (alle 219 Tools, keine Instructions).

- `FREECAD_MCP_TOOLSETS=basic`: 44 ausgewaehlte Tools (`schema.BASIC_TOOLS`); `core` kommt nicht automatisch dazu. Weitere Sets werden addiert (`basic,sketch`);
  mit `all` ist `basic` wirkungslos. `execute_batch` behaelt alle Stapel-Operationen, auch die von Part.
- Gilt fuer jede Auswahl, die Standard-Tools weglaesst: Die MCP-Instructions nennen die fehlenden Sets mit Zweck, die Einstellung und dass die KI nicht selbst
  nachladen kann; `get_capabilities.host_toolsets` und `freecad://guide/toolsets` ergaenzen `notice` und `not_loaded` (`{set: {hidden_tools, purpose}}`).

## Version 2.0 (2026-12-26): Umstieg von 1.x

- `doc_name` ist Pflicht; `save_document`/`close_document` nennen den Parameter `doc_name` (ueber RPC weiter `name`). Unbekannte Argumente ignoriert das SDK still.
- Alle Tools liefern den Umschlag oben; `list_objects` in `data.objects`, `screenshot` mit `width`, `height`, `format` und dem Bild als zweitem Block.
- Bridge-API 1.0.0. Ein 1.x-Host mit neuem Addon kann weiter arbeiten, wenn er `doc_name` mitgibt; `get_capabilities` meldet `mismatch`.
- Die Warnung `deprecation_warning` und `get_capabilities.deprecations` aus 1.x gibt es nicht mehr.

## BIM: Zaun und Fachbauteile (2026-12-27, B16/B19)

`bim_create_specialist` (Toolset `bim`, auch als Batch-Operation): `kind` = `fence` (`section_name`, `post_name`, `path_name`), `truss` (`points` mit 2 Punkten), `pipe` (`points`, `diameter`, optional `wall_thickness`),
`pipe_connector` (`pipe_names` 2-3, verkuerzt die Rohre, Warnung), `rebar` (`host_name`, `sketch_name`, `diameter`, `amount`, `offset`), `structural_system` (`base_name`, `axis_names`), `panel_cut` (`panel_name`),
`panel_sheet` (`panel_cut_names`, `sheet_width`, `sheet_height`). Jede Art nimmt nur ihre Parameter; alle Eingaben werden vor dem ersten Objekt geprueft, bei Fehlschlag bleiben keine Objekte zurueck.
Zuschnitt und Platte sind flache Umrisse ohne Volumen. Keine statische Bemessung und keine Normpruefung.

## Absichts-Tools (`partdesign_enclosure`, `partdesign_screw_connection`)

Ein Aufruf ist ein Undo-Schritt. `partdesign_enclosure` legt `<name>Base`, `<name>Lid` und `<name>Params` (App::VarSet) an; Aussenmasse
inklusive Deckel, Boden bei Z=0, um die Z-Achse zentriert; Boden und Deckelplatte sind so dick wie die Waende. Masse werden ueber
`edit_varset` geaendert; Schraubengroesse, Lochdurchmesser und Gewindetiefe bleiben fest. Mit `screw` muss `wall + lip_height` mindestens
die Senktiefe plus 1 mm sein. `partdesign_screw_connection` erwartet eine ebene Kopfflaeche (Auswahl) eines PartDesign-Bodys, einen zweiten
Body dahinter und Punkte in Dokumentkoordinaten auf der Flaeche (auf ihre Ebene projiziert). Alle Punkte muessen dieselbe Dicke treffen.
Die Lochmasse sind uebliche metrische Werte (ISO 273 mittel, DIN 974-1, Kernloch) und vor der Fertigung zu pruefen; Schraubenkoerper
entstehen nicht.

## PartDesign: Helix, Grundkoerper, Gewinde (2026-12-28)

| Werkzeug | Vertrag |
|---|---|
| `partdesign_helix(doc_name, sketch_name, pitch?, height?, turns?, operation="additive", axis="V", axis_name?, left_handed=false, reversed=false, cone_angle=0, name?)` | Genau zwei von `pitch`, `height`, `turns`; hoechstens 200 Windungen. Profil neben der Achse, kleiner als die Steigung. `subtractive` braucht einen Basiskoerper. |
| `partdesign_primitive(doc_name, body_name, kind, operation="additive", ..., x, y, z, rotation_x, rotation_y, rotation_z, name?)` | `box` (length, width, height), `cylinder` (radius, height), `sphere` (radius), `cone` (radius, radius2, height), `torus` (radius, radius2), `prism` (sides, radius, height). Andere Masse werden abgelehnt. Lage in Body-Koordinaten; additiv muss es den Koerper beruehren. |
| `partdesign_external_thread(doc_name, face_selection, thread_size, length?, thread_pitch?, left_handed=false, other_end=false, name="Thread")` | Zylindrische Aussenflaeche (360 Grad) eines Body; Durchmesser = Nennmass (+/-0,05 mm). Grundprofil ISO 68-1 (Tiefe 0,6134 P), ohne Toleranzklasse. Beginn am freien Ende (bei zweien oben, +Z; `other_end` das andere), Schulter bleibt unberuehrt. Profilskizze wird aus der aktuellen Flaeche gesetzt und folgt spaeteren Durchmesseraenderungen nicht. |
| `partdesign_hole(..., modeled_thread=false)` | Nur mit `threaded`; schneidet das Innengewinde echt (mehrere Sekunden je Bohrung). Entfernt es kein Material, wird abgelehnt. |

`partdesign_edit_feature` kennt zusaetzlich `width`, `height`, `radius2`, `pitch`, `turns` (nur die vom Feature genutzten; bei Kegel/Torus ist `radius` der erste Radius).
`partdesign_helix` und `partdesign_primitive` sind Stapeloperationen; das Aussengewinde nicht (braucht eine Flaechenauswahl).

## Lochbild und Flaechenfeature (2026-12-28)

| Werkzeug | Vertrag |
|---|---|
| `partdesign_hole_pattern(doc_name, face_selection, pattern, diameter, depth?, through_all=false, cut_type="simple", cut_diameter?, cut_depth?, countersink_angle=90, threaded=false, thread_size="M6", modeled_thread=false, name="Holes")` | `pattern.kind`: `single` (at), `grid` (count_x, count_y, pitch_x, pitch_y, at), `corners` (inset), `bolt_circle` (count, pitch_diameter, start_angle, at). Genau eines von `depth`, `through_all`. Jede Bohrung samt Senkung muss vollstaendig auf der Flaeche liegen. |
| `partdesign_face_feature(doc_name, face_selection, operation, shape, depth?, through_all=false, height?, name?)` | `cutout` braucht `depth` oder `through_all`, `boss` braucht `height`. `shape` ist ein Skizzenprofil `rectangle`, `circle`, `slot` oder `polygon` mit `position`. Ohne Wirkung auf den Koerper wird abgelehnt. |

Flaechenkoordinaten: Ursprung in der Mitte der Flaeche, x = globales +X (bei Flaechen mit Normale in X: globales +Y), y = Normale (aus dem Material) x x.
Die Skizze haengt an der Flaeche und folgt spaeteren Aenderungen; die Ergebnisse nennen `face.origin`, `x_axis`, `y_axis`, `size`.

## Ergaenzung 2026-12-28: Skizzenebenen, Bilder, Postprozessor

- `create_sketch(z_up=false)`: Default unveraendert (XZ lokal x=+X, y=-Z, Normale +Y; YZ x=-Z, y=+Y, Normale +X). `z_up=true`: XZ x=+X, y=+Z,
  Normale -Y; YZ x=+Y, y=+Z, Normale +X. Offset immer entlang der positiven globalen Achse.
- `capture_view`: mit `objects`/`section`/`direction` ist global +Z oben (Draufsicht +Y, Untersicht -Y). CAM-Job/-Operation in `objects` zeigt den Werkzeugweg;
  mit `section` werden Bahnen nicht gezeichnet.
- CAM-Jobs: `post` darf jeder mitgelieferte Postprozessor sein; kann FreeCADs Feld ihn nicht halten (26.x), steht er in `BridgePostProcessor`.

- `cam_export_gcode`: mehrere Werkzeuge ohne ausfuehrbares `M6` -> eine Datei je Werkzeugabschnitt (`<name>_<n>_T<nr><endung>`, `result.files`,
  `result.path` = erste Datei). `split_tools=false` erzwingt eine Datei (mit Warnung). Vor jeder Datei Werkzeug wechseln und Z-Null neu setzen.

## Optionen aus Stufe A-C (2026-12-29)

| Aufruf | Vertrag |
|---|---|
| `undo(set_checkpoint?, to_checkpoint?)` | Marke am Undo-Stand setzen bzw. dorthin zurueck; nicht erreichbar -> `invalid_state`, nichts geaendert. |
| `part_fillet(radius_end?)` | Radius laeuft je Kante von `radius` nach `radius_end`. |
| `partdesign_face_feature` | `operation` auch `rib` (`rib={from,to,thickness,height,end_height?}`), `snap_hook` (`hook={width,height,thickness,overhang,position?,angle?}`), `dome` (Kreis-`shape`, `height` <= Radius), `press_pull` (`height` +/-, nur Flaeche des Tip); `boss` mit `screw` = Schraubdom. |
| `part_shapestring(face_selection, depth, offset?)` | Text erhaben (+) oder graviert (-) auf ebener/zylindrischer Flaeche; neues festes Teil. |
| `part_surface` | `kind=trim` (`keep`), `filling` mit `tangent=true` (Quelle ggf. mit `faces`); beides feste Kopien. |
| `part_sweep(path_name, frame={section,width,height?,thickness?})` | Ein Profil je gerader Kante, Gehrung bei zwei Staeben, sonst stumpf; Ergebnis mit `members`, `cut_list`, `stock_length_mm`. |
| `techdraw_create_dimension` | `chain_x/chain_y/ordinate_x/ordinate_y` mit 3..32 Eckpunkten einer Ansicht. |
| `techdraw_create_leader(weld?, gdt?)` | Wegpunkte Y nach oben (Korrektur 2026-12-29); `gdt` ist ein abgelegtes Symbol, das der Ansicht nicht folgt. |
| `assembly_check_collisions(motion.gif_path?)` | Neue `.gif`-Datei; braucht GUI und Pillow in FreeCAD. |
| `exchange_export(options.format=urdf, density?)` | Genau eine Baugruppe mit einem fixierten Teil, Gelenke fixed/revolute/slider als Baum; Slider brauchen Grenzen; Nullstellung = Exportpose. |
| `cam_check(gouge=true)` | Werkzeug (Zylinder bzw. Kugel) gegen die Modellkoerper, Toleranz 0,05 mm; Gravur, Entgraten, V-Carve, Gewinde ausgenommen; Halter, Spannmittel, Rohteil nicht geprueft. |
| `freecad-mcp serve --http [--port 8765]` | Streamable HTTP nur auf 127.0.0.1, `Authorization: Bearer <FREECAD_MCP_HTTP_TOKEN>` (min. 16 Zeichen). |

## Block C vor Release 2.7.0 (2026-12-30)

| Aufruf | Vertrag |
|---|---|
| `part_standard(kind, size, length?, position?, direction?, name?)` | Ein Solid mit Property `Designation`; Schrauben: Kopfauflage (Senkkopf: Oberseite) bei `position`, Schaft entgegen `direction`. `length` genau bei Schrauben, Passfedern, Stiften. Unbekannte Groesse -> `invalid_arguments` mit Liste. |
| `part_weld(seams[{face1, face2, a_mm}], name?, sheet_name?)` | 1..64 Ecken; Flaechen aus Auswahlen; `a_mm` 0,5..100. Ergebnis `seams[]`, `total`, ggf. `sheet`. Flaechen ohne Beruehrlinie -> `precondition_failed`. |
| `part_surface(kind="blend"/"untrim", continuity?)` | blend: zwei Quellen mit je einer Kante (`faces` falls mehrdeutig). untrim: eine Flaeche, Ergebnis mit `area_before`. Feste Kopien. |

## Block B vor Release 2.7.0 (2026-12-30)

| Aufruf | Vertrag |
|---|---|
| `part_regenerate(obj_name, changes?)` | Objekt mit gespeichertem Rezept, sonst `precondition_failed`. `changes`: frame `path_name, frame`; lettering `text, height, depth, offset, tracking, font_file`; trim `keep`. Schrift sucht die naechste Flaeche gleicher Art und Richtung (Warnung, wenn verschoben; `selection_empty`, wenn keine passt). Name, Label, Farbe, Folgefeatures und spaeteres Verschieben bleiben. |
| `assembly_check_collisions.motion` | `coupled[]` mit `component`, `joint`, `rotate_deg` oder `translate_mm`; Zahnraeder und Riemen nur bei parallelen Achsen (sonst Warnung); feste Teile werden nicht bewegt. |

## Block A vor Release 2.7.0 (2026-12-29)

| Aufruf | Vertrag |
|---|---|
| `techdraw_create_page(texts?, keep_sample_texts=false)` | `texts`: Feldname der Vorlage zu Wert; unbekannte Namen -> `invalid_arguments`, keine Seite bleibt zurueck. Beispieltexte werden geleert (ausser Datum, Massstab, Titel, Sprache), Blatt wird "1 / 1". |
| `tolerance.stacked` | false: einzeilig in voller Groesse (auch bei `fit`); true: FreeCADs gestapelte halbhohe Darstellung. |
| `fem_create_mesh(refine?)` | 1..16 Eintraege `references` (Flaechen der vernetzten Form) und `element_size_mm` (kleiner als das Maximum). Jeder Aufruf ersetzt fruehere Verfeinerungen. |
| `fem_get_results` | Bei verklebten Teilen `parts[]` mit `part`, `max_von_mises_mpa`, `max_displacement_mm`; Knoten der Fuge zaehlen fuer beide Teile. Nicht bei veralteten Ergebnissen. |
| `cam_create_operation/cam_edit_operation(allowance_mm?)` | 0..50 mm, nur profile und helix; Ergebnis `operation.allowance_mm`. Helix auf 1.1: siehe CHANGELOG-Grenze (`unsupported_feature`). |
| Fehlerfall allgemein | Wird eine Transaktion ohne verbleibende Aenderung zurueckgerollt, behaelt das Dokument seine Revision; Auswahlen bleiben gueltig. |

## Passungen, grosse Baugruppen, Farben von Verknuepfungen (2026-12-29)

Additiv, keine neuen Werkzeuge.

| Option | Vertrag |
|---|---|
| `techdraw_create_dimension(tolerance?)` | Genau eines: `fit` (ISO 286, Loch D..H/JS/K/M/N/P, Welle d..h/js/k/m/n/p, Grad 5..13 bzw. K/M/N 6..8, P 6..7, k 5..7, bis 500 mm), `upper` mit `lower` (vorzeichenbehaftet, mm bzw. Grad) oder `exact` (theoretisch genaues Mass im Rahmen). Nicht fuer Ketten-/Koordinatenmasse, `fit` nicht fuer Radius/Winkel. Ergebnis mit Abmassen und Grenzmassen. Die Abmasse werden immer in mm gedruckt; FreeCADs eigene Zahlendarstellung zeigt Werte unter 0,1 mm in Mikrometern. |
| `techdraw_create_dimension(count?)` | Vorsatz `6x` fuer gleiche Elemente, 2..999; wird nicht gegen das Modell geprueft. |
| `techdraw_update_page` | Rechnet die Abmasse einer Passung neu, wenn sich das Nennmass geaendert hat. |
| `assembly_check_collisions(interference_only?)` | Nur Durchdringungen, ohne `distance`/`contact`; `pairs` enthaelt nur Paare mit nahen Huellquadern. |
| `assembly_check_collisions` ueber 20 Komponenten | Paare mit getrennten Huellquadern melden deren Abstand als untere Schranke (`distance_is_lower_bound: true`). |
| `set_color`, `set_transparency` auf einer Verknuepfung | Wirken nur auf diese Verknuepfung (vorher wurde das Original und damit jede Kopie gefaerbt). |
| `techdraw_create_section(symbol="A")` | Schnittbuchstabe, ein oder zwei Grossbuchstaben; vorher immer `A`. Schraffur ist jetzt ein Linienmuster (`Diagonal4`, schwarz) statt einer Bildkachel. |
| `techdraw_create_leader` | Behoben: die Pfeilspitze liegt am ersten Punkt von `points` und dreht mit der Ansicht; vorher war die Linie versetzt. |
| `gdt`, gleiche Abmasse, Winkel | Toleranzrahmen mit dem Dezimalzeichen der Sprache; Plusminus- und Gradzeichen nicht mehr doppelt. |
| `assembly_check_collisions(between?)` | Zwei Listen von Komponentennamen; nur Paare mit je einem Teil aus jeder Liste. Unbekannter Name -> `invalid_reference`, Name in beiden Listen oder zusammen mit `motion` -> `invalid_arguments`. |
| `cam_add_dressup`, `cam_edit_dressup` mit `ramp_entry` | Verhalten unveraendert, Beschreibung war falsch: `angle_deg` zaehlt wie in FreeCAD ab der Werkzeugachse (87 = flache Rampe mit 3 Grad, kleine Werte tauchen fast senkrecht ein). Das Ergebnis nennt `ramp_slope_deg` gegen die Flaeche. |
| `cam_check`, `fem_create_mesh` | Duerfen wie die FEM-Ergebnisaufrufe bis 600 s dauern (vorher 30 s, das Ergebnis ging verloren). FreeCAD ist so lange blockiert. |
| `get_status` | Behoben: brach mit offenem FEM-Netz ab (`Shape` ist dort eine Verknuepfung). |

## USD- und Rhino-Austausch (`exchange_export` / `exchange_import`)

Keine neuen Werkzeuge; neue Formatwerte. Pfadregeln wie bei den anderen Formaten (absoluter Pfad, ohne `overwrite=true`
keine bestehende Datei). Hoechstens 100000 Dreiecke je Export bzw. Import; `linear_deflection` (Default 0.1 mm) und
`angular_deflection` (Default 0.5 rad) steuern die Feinheit.

| Aufruf | Vertrag |
|---|---|
| `exchange_export(options.format=usd)` | Endung `.usda` oder `.usd`, immer ASCII-USD, ohne Zusatzbibliothek. `metersPerUnit=0.001`, `upAxis=Z`. Container (App::Part, Baugruppe, Gruppe, unskalierter Link auf einen Container) werden Xform mit lokaler Transformation; je Objekt ein Xform, je Solid ein Mesh (Flaechen ohne Solid und Netzobjekte: ein Mesh). Prim-Namen aus dem Label (ASCII bereinigt, eindeutig), Original in `customData` `freecadLabel`/`freecadName`. Eine Farbe und Deckkraft je Objekt (`displayColor` linear aus sRGB, `displayOpacity`). |
| `exchange_export(options.format=3dm)` | Endung `.3dm` (Version 7), **nur Dreiecksnetze**, keine NURBS/BRep. Millimeter, Weltkoordinaten, Container als verschachtelte Layer, lose Objekte im Layer `FreeCAD`, Objektname und -farbe; Transparenz entfaellt. |
| `exchange_import(format=3dm)` | Nur Dateien, die ausschliesslich Netzobjekte enthalten (Einheit mm, cm, m, Zoll oder Fuss, Umrechnung nach mm); sonst `unsupported_geometry` und keine Aenderung. Je Netz ein Mesh::Feature mit Name und Farbe; Layer und Materialien entfallen. |

In Containern werden ausgeblendete Objekte (Eingaben anderer Features), Bezugsgeometrie, Skizzen/Draehte und Gelenke
ausgelassen; ein direkt ausgewaehltes Objekt wird auch ausgeblendet exportiert. Exakte Geometrie, Gelenke, Materialien und
Farben je Flaeche bleiben nicht erhalten. **USD-Import gibt es nicht** (FreeCAD hat keine USD-Bibliothek; ein eigener Parser
waere fuer fremde USD/USDC-Dateien mit Referenzen nicht verlaesslich): dafuer STEP verwenden.

**Rhino braucht die optionale Bibliothek `rhino3dm`**, die nicht zu FreeCAD gehoert und vom Server nicht installiert wird.
Ohne sie liefern Export und Import `unsupported_feature`. Einrichtung in einen eigenen Ordner, mit einem Python derselben
Version wie in FreeCAD (1.1: 3.11, 26.3: 3.13):

```
python -m pip install --target <Ordner> rhino3dm
```

Danach die Umgebungsvariable `FREECAD_MCP_PYLIBS=<Ordner>` setzen und FreeCAD neu starten.

Pruefung: `tests/live_drawing_exchange.py` (optional `USD_PYTHON` = Python einer eigenen venv mit `usd-core` als
unabhaengiger Pruefer, `FREECAD_TEST_RHINO_LIBS` = rhino3dm-Ordner).

## Text, Freiform und Flaechenwerkzeuge (2026-12-31)

Ersetzt fuer `part_shapestring` die Angabe "einzeilig".

- `part_shapestring`: `text` bis 200 Zeichen in bis zu 20 Zeilen; `line_spacing` (null = 1.6 x Hoehe), `angle`, `align_x`,
  `align_y`, `editable` (braucht `face_selection`; native Kette ShapeString, Extrusion, Cut/Fuse; ebene und aeussere
  Zylinderflaechen, Breite bis 0.8 x r je Seite). Spaetere Aenderungen ueber die Bridge werden in der Transaktion geprueft;
  nicht geprueft: Handaenderungen in FreeCAD und Zwischenstaende von Parameterstudie, Export und Bereichspruefung.
- `part_spline(doc_name, points, method=interpolate|approximate, closed, start_tangent, end_tangent, tolerance, name)`.
- `part_loft(guide_names)`: 2..32 Schnitte, 1..16 Fuehrungskurven, die jeden Schnitt auf 0.01 mm treffen; `ruled`/`closed` false.
  `part_sweep(guide_names, guide_mode=orientation|boundary)`: bis 3 Fuehrungskurven, mehrere nur mit `boundary`. Feste Kopien.
- `part_surface(kind="fit", sources, tolerance, direction, thickness)`: Hoehenfeld, keine Hinterschnitte, hoechstens 150000 Punkte.
- `part_regenerate`: `points`, `set_points`, `set_poles` und Spline-Angaben; Ergebnis mit `dependents`, `stale_copies`.
- `part_validate(curvature, faces, continuity_edges, control_points)`; `capture_view(shading="zebra"|"curvature")`.
