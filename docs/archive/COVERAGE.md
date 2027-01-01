# Abdeckungsmatrix: strukturierter FreeCAD MCP Server

Stand: 2026-11-19. **Stufen 1-11 im vereinbarten Umfang geprueft; seit W2 auf FreeCAD 1.1.4 (Referenz, zugesagt), 1.1.1 frueher geprueft. Teilnachweis 12a unten (1.1.1, in W2 auf 1.1.4 wiederholt), Stufe 12 (12a-12d) bestanden und am 2026-11-19 freigegeben.**
Grundlage: [Plan](../../AGENTS.md), [Audit vom 2026-09-15](AUDIT.md),
[Projektgedaechtnis](../../memory.md).

## Leseregeln und Zielplattform

- Ziel aller Kernzeilen: FreeCAD 1.1 unter Windows, lokale GUI-Bridge und
  echter MCP-stdio-Transport. Andere Versionen/Betriebssysteme sind nicht zugesagt.
- `vorhanden`: dedizierter strukturierter Pfad fuer die genannten Ist-Varianten.
- `teilweise`: strukturierter Teil vorhanden, vereinbarte Varianten fehlen.
- `fehlt`: kein dedizierter strukturierter Pfad im untersuchten Workspace.
- `getestet`: separater Nachweis mit Datum, Umgebung und begrenztem Testumfang;
  kein Synonym fuer vollstaendige Abnahme. Historische Tests sind als H markiert.
- `ausgeschlossen`: kein Bestandteil der Kernabnahme; CAM/BIM nur nach Freigabe.
- R = lesen, W = Dokument/Ansicht aendern, F = Datei-I/O, C = Verbindung/Steuerung.
  Mehrere Kennzeichen sind moeglich. Alle Parameterangaben bezeichnen den
  aktuellen Bestand, sofern sie nicht ausdruecklich als Ziel bezeichnet sind.
- Jede Funktionszeile erhaelt Zielstufe und messbaren Pruefauftrag. Die zugehoerigen
  Referenzaufgaben und gemeinsamen Regeln werden in Stufe 1 separat festgelegt.

## Evidenz und Grenzen

Geprueft werden die Registrierung in
[server.py](../../src/freecad_mcp/server.py), die oeffentlichen Funktionen der
[Dokumentoperationen](../../freecad_addon/freecad_ai_bridge/operations.py),
[Sketcher-Operationen](../../freecad_addon/freecad_ai_bridge/sketcher_ops.py),
[PartDesign-Operationen](../../freecad_addon/freecad_ai_bridge/partdesign_ops.py),
[Part-Operationen](../../freecad_addon/freecad_ai_bridge/part_ops.py),
[Ansicht/Austausch](../../freecad_addon/freecad_ai_bridge/view_ops.py) sowie der
[RPC-Dienst](../../freecad_addon/freecad_ai_bridge/rpc_server.py).

Die vorhandenen [Vertragstests](../../tests/test_tool_contracts.py) vergleichen
Weiterleitungsziele und Argumentnamen per AST, die oeffentlichen `*_ops.py`-
Funktionen mit MCP-Zielen, die Registrierung von fuenf ergaenzten Tools und
MCP-Bildinhalte. Das ist kein geometrischer Variantenbeweis und prueft nicht
automatisch alle Runtime-Rueckgaben oder das gesamte generierte JSON-Schema.

Der [historische Audit](AUDIT.md) meldet 82 registrierte Tools, 11 lokale Tests,
23 FreeCAD-Integrationstests und einen MCP-Smoke-Test. Diese Zahlen gelten
nicht als neuer Live-Lauf. Das bestehende Schraubstockmodell entstand durch
Python und ist kein Nachweis fuer einen strukturierten Referenzworkflow.

Der RPC-Dienst behaelt `execute` zur Kompatibilitaet; seit Bridge 0.11.0 ist
freie Python-Ausfuehrung standardmaessig gesperrt und nur mit explizitem
Entwickler-Opt-in erlaubt. Das ersetzt keine fehlenden Matrixfunktionen.
Die vorgezogene Abschaltung ist keine Gesamtabnahme von Stufe 12.

## Aktueller Nachweis

### Endnachweis Stufe 12 (2026-11-19)

Native Suite 84/84, `--stage12-only` 50/50 (Exit 0, 194 Tools, eigene GUI FreeCAD 1.1.4, Raw-Python=0), danach mit mcp 2.3.0 erneut 50/50 (W3).
Benutzerfreigabe am 2026-11-19 erteilt; als abgeschlossen akzeptierte Restgrenzen: nur nativ pruefbare Faelle (`brep_invalid`, Frenet auf verdrilltem 3D-Spline,
Per-Face-/Link-Override-Farben) und README-Schritt 4 (VS Code) nur als Konfiguration geprueft. Details: [memory.md](../../memory.md).
Die Tabelle darunter ist der **historische** Teilnachweis 12a (2026-10-10) mit den Zeilen-/Gate-Nachweisen der Folgeschritte.

### Stufe 12a: Teilnachweis 2026-10-10 (historisch)

55/55 Hosttests, 59/59 native Regressionen und 30/30 vorhandene MCP-Gates auf
eigener GUI 1.1.1/Port 9955 bestanden; 15 je Durchlauf, keine freie CAD-Code-
ausfuehrung. Bericht `%TEMP%/freecad-stage12-mcp-pkp8l8di/report.json`.
Dieser Runner ist kein vollstaendiger V-Enumerator. Historische Zeilen darunter
bleiben historische Inventar-/Stufennachweise, nicht aktuelle Vollabnahme.

| IDs/Gate | Aktueller Nachweis | Fuer Stufe 12 noch offen |
| --- | --- | --- |
| N01-N07, Dokumente/Parameter/Geometrie | Vertrags-/Dokument-/Geometriegates zweimal; Capture-Fremdkamera korrigiert; **12b-5 Rest (2026-11-17, FreeCAD 1.1.4):** Zuordnung N01.1-N07.3 in ACCEPTANCE, neues Gate `--stage12b-core-only` zweimal je 666 Aufrufe (Capabilities/194 Schemas/Fehlerumschlag, 100-Schritt-Batch, Dokument-/Containerregeln, 25 Property-Negativfaelle, Spreadsheet 19 Zellfehler/21 Ausdruecke, Labels/Kopie/Link/Loeschen, 13 Filtergrenzen, Auswahl/Messung/Highlight) | Native Fremdtransaktion nur nativ; Legacy-`open_document` ohne Fehlercode; keine Zusage fuer andere FreeCAD-Versionen |
| I05-I17, N08-N09 Sketcher | **12b-1 bestanden 2026-11-11 (FreeCAD 1.1.4):** `--stage12b-sketcher-only` zweimal je 1153 MCP-Aufrufe, 82 Negativfaelle, 23 Skizzen; alle Ebenen/Geometrien/Constraint-Varianten/Zeichenoperationen mit Orakel, Ablehnung bei exakt unveraendertem Zustand, Undo/Redo, FCStd-Reopen und zweiter Aenderung; sieben Produktionsfixes (CONTRACTS 12b-1) | Keine Sketcher-Pflichtvariante offen; Ellipsen-Equal, beliebige Spline-Bearbeitung und Trim gegen Achsen sind durch Benutzerentscheidung 2026-11-18 ausdruecklich aus der Pflicht gestrichen (ACCEPTANCE "Entscheidungen zu Pflichtvarianten") |
| I18-I26, N10-N13 PartDesign | **12b-2a bestanden 2026-11-11 (FreeCAD 1.1.4)** fuer I19-I22/N10-N11: `--stage12b-partdesign-a-only` zweimal je 3259 MCP-Aufrufe, 70 Negativfaelle, 51 Bodies; Datum explizit/Ebene/Zylinder-/Teilzylinderflaeche/Gerade/Vertex, Pad/Pocket alle Endbedingungen und Seiten, Revolution/Groove V/H/Datumachse/Teilwinkel/reversed/symmetric/second_angle, Loft ruled/glatt/geschlossen, Subtractive Loft, Sweep/Pipe standard/frenet/right/round/path_edges mit Volumen-, BBox-, Schwerpunkt- oder Flaechenorakel, Undo/Redo je Mutation, Ablehnung bei unveraendertem Zustand, FCStd-Reopen und zweiter Aenderung; Fixes/Migration CONTRACTS 12b-2a | **12b-2b bestanden 2026-11-12 (FreeCAD 1.1.4)** fuer I23-I26/N12-N13: `--stage12b-partdesign-b-only` zweimal je 7018 MCP-Aufrufe, 216 Negativfaelle, 41 Bodies; Hole simple/Senkung/Senkung konisch (60/90/120 Grad)/blind/durchgehend/ISO Regel+Fein/UTS/mehrere Mittelpunkte, Fillet/Chamfer ein/mehrere Kanten gleich+zwei Abstaende, Thickness innen/aussen x arc/intersection ein/zwei offene Flaechen, Draft Neutralebene Flaeche/Datum, Pull-Kante, beide Vorzeichen, Linear/Polar/Mirrored alle Achsen/Ebenen/Datum/Teilwinkel/mehrere Originale/100 Kopien, MultiTransform geordnete Ketten, edit_feature je Parameter und Featuretyp, Profilwechsel Pad/Pocket/Revolution/Groove/Hole/Loft, mit Volumen-, BBox- und Schwerpunktorakel, Undo/Redo je Mutation, Ablehnung bei unveraendertem Zustand, FCStd-Reopen und zweiter Aenderung; Fixes/Migration CONTRACTS 12b-2b | 12b-3 bis 12b-5 bestanden (siehe Folgezeilen) |
| I27-I31, N14-N15 Part | **12b-3 bestanden 2026-11-13 (FreeCAD 1.1.4):** `--stage12b-part-only` zweimal je 5290 MCP-Aufrufe, 152 Negativfaelle, 352 Objekte; Primitive Box/Zylinder (Teilwinkel 1/45/90/180/270/360)/Kugel/Kegel (spitz, invers, Stumpf, zylindrisch)/Torus (inkl. Horntorus) mit Volumen-, BBox- und Schwerpunktorakel, fuse/cut/common (Ueberlappung, Verschachtelung, Beruehrung, disjunkt, 3 Operanden, parametrische Operandenaenderung), part_fillet/part_chamfer (revisionsgepruefte Kante, vier parallele und alle zwoelf Kanten, Kreiskante, Kette, parametrisch), set_placement X/Y/Z/kombiniert, move, rotate (Achsen, Diagonale, kumulativ), scale und mirror XY/XZ/YZ, Wire/Face mit Loechern/Extrusion/Revolution/Loft ruled+glatt+geschlossen+Flaeche/Sweep Standard+Frenet+Gehrung+Rundecke/Shell/Solid, Section/Split (Ebene beliebig geneigt, Schneidkoerper)/2D-Offset arc+tangent+intersection/3D-Offset arc+intersection/validate/refine/repair/sew mit analytischen Orakeln, Undo/Redo je Mutation, Ablehnung bei unveraendertem Zustand, FCStd-Reopen und zweiter Aenderung; Migration/Fixes CONTRACTS 12b-3 | **Nachtrag 2026-11-18 (`--stage12b-part-only` 2x PASS):** per MCP nachgewiesen: 3D-Pfad aus zwei orthogonalen Viertelkreisen (Frenet = Standard = Pappus-Volumen), planarer S-Pfad mit Wendepunkt (Standard gueltig, Frenet abgelehnt ohne Restobjekt), ungueltige BRep nicht erzeugbar (Bowtie-Flaeche abgelehnt), importiertes STEP mit fehlender Flaeche -> `open_shell`, verschobener Vertex wird geheilt. Nur nativ bleibt: Frenet-gegen-Standard-Unterschied auf verdrilltem 3D-Spline (kein 3D-Spline-Werkzeug) und die `brep_invalid`-Diagnose (nativer Test). 3D-Offset `tangent` ist durch Benutzerentscheidung 2026-11-18 aus der Pflicht gestrichen (`unsupported_feature`) |
| N16 Jobs | Normale Jobs/Reconnect/Fehler im Vertragsgate zweimal; **12c (2026-11-18, FreeCAD 1.1.4):** `tests/live_addon_operations.py` zweimal PASS: Transport-Timeout ohne verdeckten Retry (Bridge-Attrappe zaehlt 1 Aufruf), harter GUI-Prozessverlust mit `transport_error`/`unknown`, MCP-Neustart gegen dieselbe GUI ohne Doppelmutation, MCP vor GUI gestartet | Laufende Kernelberechnung nicht abbrechbar; keine Jobpersistenz ueber Prozessneustart (bewusst) |
| N17/A1-A3 | Je zweimal 64/65/104 Fachaufrufe (Stufe 8); **12b-5 (2026-11-17, FreeCAD 1.1.4):** jede Bullet-Anforderung in der ACCEPTANCE-Tabelle A1.1-A3.5 einer Assertion zugeordnet; neu: Wand-/Bodenflaechen und Hole-Kanten per Geometrieauswahl, Innenmasse 94/92*42*26, Lochzentren auf R=22/23, BBox 60/60/48 (0,001 mm), Tip/Objektzustand nach Negativfaellen, Spindel-/Innenflaechenabstand bei g=30/45/35, STEP je Teil (exchange), STL geschlossen/orientiert mit V<=0,5 % und BBox<=0,1, Bildtest je Teil | Voll-Snapshot je Undo-/Redo-Schritt seit 12d in A1-A3 (objects, Properties/Placement, Form, Solver); Timeout/Prozessverlust gehoeren zu N16/12c (A3-Spindel seit 2026-11-18 durch beide Backen, x=0..85) |
| N18/A4 | Je zweimal 267 Aufrufe, alle fuenf Gelenkfixtures DoF 0/1/1/2/3, Reopen/zweiter Edit/Recompute; 12b-4a `--stage12b-assembly-only` 2x (fuenf Typen x Face/Edge/Vertex/ganze Komponente, Offsets mit Orakel, Limits setzen/einseitig/entfernen, Referenz-Negativfaelle, Reopen + zweiter Edit) | Limits vom statischen Solve nicht erzwungen (dokumentiert); Migration alter Joint-ViewProvider erledigt (2026-11-18, CONTRACTS); **12b-5 Rest:** A4.1-A4.6 einzeln zugeordnet, Gate `--stage9-only` mit Armgeometrie nach Edit/Undo/Redo/Reopen (BBox y 70/60), Placements vor/nach Reopen (1e-9) und STEP-Komponenten-BBox (0,01 mm), 297 Aufrufe je Lauf | Zustaende ueber Komponentenposen; Limits nicht erzwungen; Migration alter Joint-ViewProvider erledigt (2026-11-18) |
| N19/A5 | Je zweimal 125 Aufrufe und 10a je46, native Modellmasse/Rendergates; **12b-5 (2026-11-17, FreeCAD 1.1.4):** `--stage12b-techdraw-only` zweimal je 921 MCP-Aufrufe (126 Vorlagen, 6 Achsen-/Diagonal-/Schraegansichten, Projektionsgruppen aller Achsrichtungen, Schnitte, Details, sieben Massarten mit analytischen Werten, Layout, Text/Leader, Export, Reopen + zweites Mass), A5 mit Zusatzorakeln (Ansichts-BBox, Texte), Sichtkontrolle des finalen Renderings | PDF-Text und Blattlayout nur visuell (manuell je Freigabe); keine universelle Layoutabnahme; nur FreeCAD 1.1.4 geprueft |
| N20 Draft | Je zweimal 182 Aufrufe, acht Elemente/Arrays/Edits/Dateizyklus; 12b-4b `--stage12b-draft-only` 2x je 1767 Aufrufe (6 Geometriearten x 6 Quaternionen mit Orakel, 17 Polar-/13 Ortho-Faelle, Bogen-/Grenz-/Negativfaelle, Array-Quellen/Propagation, Reopen + zweiter Edit) | 12b-4b bestanden; keine Pflichtvariante offen |
| N21, I34-I35/X | Je zweimal 142 Aufrufe, Defekte/Reparatur/Formatroundtrips; 12b-4c `--stage12b-mesh-only` 2x je 772 Aufrufe (Schemagrenzen, Defekt-/Reparaturorakel, Triangulation, STEP AP214/AP242, STL/OBJ-Facettenorakel, DXF/SVG-Einheitenregeln, Reopen) | 12b-4c und 12d-Kriterienaudit bestanden; bestehende Informationsverluste unveraendert |
| I38/N22 Normalmodus/Betrieb | Je113 Negativchecks zweimal; exakter Entwickler-Opt-in Hosttest; TEMP-Wheel und neuer installierter MCP-Prozess | **12c (2026-11-18):** nativer Autoload (`-M`, InitGui-Autostart), Update vor Ort Altpaar 0.10.0 -> Neupaar 0.11.0 inkl. Hash-/Pfad-/Versionsnachweis ueber `get_capabilities.bridge_install`, Mischzustand-Warnung, Rueckrollen, AutoStart-aus/Port-belegt; Gesamtfreigabe 12d erteilt 2026-11-19 |

Keine Pflichtvariante entfernt, keine G-/X-Toleranz reduziert (ausser den ausdruecklich vereinbarten Streichungen, siehe ACCEPTANCE). Gesamtabnahme
und Benutzerfreigabe sind am 2026-11-19 erfolgt. Exakte Befehle/Artefakte/Cleanup und feste
Folgegates: [memory.md](../../memory.md).

### Historischer Stufe-11-Nachweis

11b/N21 Mesh und 11c/I34/I35/X-Austausch: **194 Tools**, sieben additive
Werkzeuge, Bridge 0.11.0/Paket 0.1.0 unveraendert. K11bc: 54 Hosttests
(3,051 s), I11bc: 59 native Regressionen (27,033 s), davon vier Mesh/Exchange-
Tests. M11bc: neue reine GUI 1.1.1 Build 20260414, Raw-Python aus, zweimal
142 protokollierte Fachaufrufe plus je elf Cleanup-Aufrufe, alle erfolgreich.
Fehlende Facette/ganze Wand, Reparaturgrenzen, Duplikate/degenerierte Facetten,
inkonsistente/inverse Normalen, Nonmanifold/Mehrkomponenten-Ablehnung,
globale Placement, Shape/Solid und gekruemmte absolute Triangulation geprueft.
STEP AP214/AP242 mit Labels/RGB/Linkstruktur/BBox/Volumen; ASCII/binaer-STL,
OBJ, DXF/SVG mit offenen/geschlossenen Konturen, Kreis/Bogen, mm-Koordinaten;
Undo/Redo, Rollback, No-Clobber/Overwrite, FCStd-Reopen/zweiter Edit/Reexport.
Kein Schema-Downgrade; Verlust-/Versionsgrenzen in CONTRACTS. 1.1.4 fuer 11
ungeprueft. Artefakte `%TEMP%/freecad-stage11bc-mcp-iyc0kc7w/report.json`;
genaue Befehle/Laufzeit/Cleanup in [memory.md](../../memory.md). Kein Start 12/CAM/BIM/FEM.

Historischer 11a-Nachweis:

Teilstufe 11a/N20: **187 Tools**, fuenf additive Draft-Werkzeuge,
Bridge 0.11.0/Paket 0.1.0 unveraendert. K11a: 52 Hosttests (2,977 s),
I11a: 55 native Regressionen (22,974 s), davon drei Draft-Tests. Eigene
FreeCAD 1.1.1 Build 20260414, native Python 3.11.14. M11a: frische reine GUI,
zweimal 182 strukturierte MCP-Aufrufe ohne Raw-Python, acht Elementvarianten,
Ortho 2x3/XYZ und Polar 4 mit Achsen/Winkel, Quellenpropagation, Undo/Redo,
Negativrollback, Fremddokument-Isolation, FCStd-Reopen und zweite Aenderung.
Native Quellsichtbarkeit bleibt erhalten. Analytische Masse/Koordinaten nach G;
keine Abschwaechung fuer rotierte Kreis-BBox, stattdessen nativer optimaler Pfad.
Capabilities sagen Draft nur fuer GUI 1.1.1 zu; 1.1.4 fuer 11a noch ungeprueft.
Referenzen Names statt UUIDs, kein freier Code, keine neuen Batchoperationen.
Artefakte: `%TEMP%/freecad-stage11a-mcp-qwdw1ihe/report.json` und [memory.md](../../memory.md).
Zum damaligen 11a-Gate blieben N21/I34/I35 offen. Die nachfolgende separate
11b/11c-Abnahme ist oben dokumentiert; der X-Vertrag wurde nicht reduziert.

Historischer Stufe-10-Nachweis:

Stufe 10/N19/A5: **182 Tools**, Bridge 0.11.0/Paket 0.1.0 unveraendert,
kein Release/Installationsupdate. K10b: 51 Hosttests, I10b: 52 native Regressionen
auf eigener FreeCAD 1.1.1 frisch bestanden (23,476 s); vorheriger 1.1.4-Nachweis
bleibt dokumentiert. M10b: auf beiden Versionen je zweimal 125 echte MCP-Aufrufe mit deaktiviertem
Raw-Python in frischer GUI ohne Testvorlauf. A2-Flansch mit Projektionsgruppe,
axialem Schnitt, Detail 2:1 und sechs echten References2D-Massen; 48->58,
Undo/Redo, FCStd-Reopen, danach Dicke 9/Gesamtlaenge 59. Radius/Winkel separat;
Referenzverlust/-umordnung, Fremdtransaktion, Annotation/Leader-Edits, identischer
Objektzustand nach Negativrollback und Export-No-Clobber geprueft. PDF/SVG je
eine A4-Seite, fuenf Konturen numerisch und Pflichtangaben visuell geprueft.
10a-Regressionsdoppelrun je 46 Aufrufe auch auf 1.1.1 bestanden. Frischer
1.1.1-Nachweis: `%TEMP%/freecad-stage10b-mcp-ymvmje2o/`; Capability nur 1.1.1/1.1.4 mit GUI.
Names statt UUID, konservativer Schutz und keine universelle Blattpruefung.
N20/N21/N22 bleiben spaetere Stufen; kein Start 11/12.
Exakte Artefakte/Befehle: [memory.md](../../memory.md).

Historischer 10a-Teilnachweis:

Stufe 10a, Teilstand 2026-10-09: **175 registrierte Tools**, sieben additive
Seiten-/Template-/Einzelansichts-/Layout-/Update-/PDF-/SVG-Werkzeuge.
Bridge-API bleibt 0.11.0, kein Release/Installationsupdate. N19 ist jetzt
**teilweise, 10a getestet**: 50 lokale Tests bestanden (2,657 s), alle 48
nativen 1.1.4-Regressionen bestanden (19,651 s). Eigener globaler Transaktions-
abschluss behebt die Undo-/PDF-Reste; `addView` ueberschreibt keine Wunschposition.
Voller MCP-Doppelrun einschliesslich Quellen-/Layout-Undo/Redo, FCStd-Reopen,
zweiter Aenderung, Referenzverlust, Negativfaellen und Overwrite bestanden:
je 46 Aufrufe, Raw-Python deaktiviert. PDF/SVG gerendert, Einseiten-A4,
Titelblock sowie drei Konturen mit Lage/Massstab geprueft und visuell kontrolliert.
**10a unter FreeCAD 1.1.4 abgenommen; Stufe 10/A5 bleiben offen.** *(Zwischenstand 2026-10-09, ueberholt: 10b/A5 wurden am selben Tag abgenommen, siehe ACCEPTANCE "A5" und Zeile N19.)*
Schnitt/Detail/Projektionsgruppen, modellgebundene Masse, Annotation/Leader
fehlen. Exakte Abnahmeartefakte, Grenzen und naechster
Einstieg in [memory.md](../../memory.md). Stufen 11/12 nicht gestartet.

Historischer Versionsaudit:

Versionsaudit 2026-10-09: **168 Tools**, Bridge **0.11.0**. Alle oeffentlichen
Operationsziele haben MCP-Wrapper; lokale AST-/Schema-/Weiterleitungstests
pruefen den registrierten Bestand, nicht jede geometrische Variante.
Additiv `techdraw_scrub_edges` als statischer, revisionsgepruefter Part-Compound
ueber die native FreeCAD-1.1.4-API. N19 bleibt **fehlt** fuer den vereinbarten
Zeichnungsworkflow; Kantenbereinigung alleine ist keine Zeichnungsabnahme.
N20 Draft bleibt **fehlt**, N21 Mesh/Austausch und N22 Installation/Abnahme
bleiben **teilweise**. Exakte Auditresultate und TODOs in [Notice.md](../../Notice.md).

Stufe 9 technisch abgenommen am 2026-10-01: acht additive Assembly-Tools,
**167 Tools**, Bridge **0.10.0**. N18/A4 sind mit nativen externen Links,
GroundedJoint, Revolute/Slider, exakt begrenzten 2 DoF, drei diskreten
Bewegungszustaenden, Quellenedit 60->70 samt Undo/Redo, Kollisions- und
Ueberbestimmungsdiagnose, FCStd-Reopen, fehlender Quelle und STEP-Verlustbericht
umgesetzt. Zusaetzlich sind Fixed/Revolute/Slider/Cylindrical/Ball mit relativen
DoF 0/1/1/2/3 nativ geprueft. **K9:** 40 lokale Tests. **I9:** 46 native
GUI-Tests. **M9:** zweimal 97 strukturierte MCP-Aufrufe auf Port 9925;
Vertragslauf und Stufe-8-A3-Regression bestanden. Exakter Bericht unter
`C:/Users/jakob/AppData/Local/Temp/freecad-stage9-mcp-91e_jjns/`.

Stufe 5 technisch abgenommen am 2026-09-17: 19 additive Tools, **136 Tools**,
Bridge **0.6.0**. N08/N09 und die Sketcher-Anteile I05-I17 sind im
dokumentierten Umfang umgesetzt. **K5:** 33 lokale Tests. **I5:** 36 native
GUI-Tests, darunter drei Stufe-5-Tests. **M5:** zweimal 52 strukturierte
MCP-Aufrufe mit zwei unabhaengigen FCStd-Roundtrips. Gehaeuse- und Flanschprofil
erreichen DoF 0 ohne Block-Constraint, bleiben nach Massaenderung editierbar;
Konflikte rollen auf den exakten Vorzustand zurueck. Externe Kante, planare
Flaechenbefestigung, Trim, Extend, Fillet, Copy und Mirror sind nativ geprueft.
Vertrags-, Stufe-4-, Stufe-3- und Bestands-MCP-Regressionslaeufe bestanden.
Frische GUI-Bridge auf Port 9886; genaue Daten in [memory.md](../../memory.md).
Keine Vorwegnahme Stufe 6; Installation unveraendert.

Stufe 4a/4b technisch abgenommen am 2026-09-16: neun additive Tools, **116 Tools**,
Bridge **0.5.0**. Auswahl-/Revisions- und Mess-/Ansichtsvertrag in
[CONTRACTS.md](../CONTRACTS.md). **K4:** 32 lokale Tests bestanden.
**I4:** 33 native Tests auf frisch gestarteter FreeCAD-Instanz, darunter fuenf
Stufe-4-Tests fuer Filter/Revision/Topologie-/Namenswechsel, Container/Links,
alle sechs Auswahlverbraucher, analytische Messungen und Ansichtsisolation.
**M4:** zweimal 113 strukturierte MCP-Aufrufe, zwei Dokumente, Datei-Roundtrip,
Markierung/Darstellungs-Roundtrip, sieben Ansichten. 14 PNGs mit 800x600 Pixeln
pixelgeprueft, finale Isometrie/Draufsicht visuell bestaetigt. Native Preset-
Blickrichtungen geprueft; GUI-Auswahl ist kein garantiertes farbiges PNG-Overlay.
Stufe-2-Vertragslauf, zweimal 121 Stufe-3-Regressionsaufrufe und Bestands-Smoke
ebenfalls bestanden. Frischer Port 9883, genaue Artefakte in [memory.md](../../memory.md).
Keine Gesamtabnahme A1-A5 oder Vorwegnahme Stufe 5; Installation unveraendert.

Stufe 3 am 2026-09-16 technisch abgeschlossen: **107 Tools**, Bridge **0.4.0**,
22 neue Werkzeuge in [document_ops.py](../../freecad_addon/freecad_ai_bridge/document_ops.py).
**K3:** 30 lokale Tests; **I3:** 28 native Integrationstests, darunter vier
Stufe-3-Tests mit 29 Property-Typen, Expressions, Container-/Kopier-/Loeschvarianten
und Transformationen. **M3:** zweimal 120 protokollierte strukturierte MCP-Aufrufe,
Gehauseparameter mit Volumen 32088/38328/49536 mm^3, Undo/Redo/Rollback,
Kopie/Links, Dateisperrfehler, FCStd reopen und STEP/STL-Ausgabe. Stufe-2-MCP-
Vertragsregression und Bestands-Smoke ebenfalls bestanden. Frische FreeCAD-
Instanz auf Port 9879; exakte Berichte in [memory.md](../../memory.md).
Parameterteil A1 mit Part-Box/Cut, Body/Tip separat geprueft; keine vorgezogene
Abnahme vollstaendig bestimmter A1-Skizzen/PartDesign-Features (Stufen 5/6/8).
Native Aliasabweichung vom Benutzer bestaetigt; sichere Save/Close als additive
Werkzeuge, Alt-Loeschschutz als dokumentierte Migration in CONTRACTS.

Historischer Abschluss Stufe 2:

Stufe 2 am 2026-09-16 abgeschlossen (K2F/M2F/I2F): **85 Tools**, drei neue
Werkzeuge `get_capabilities`, `resolve_reference`, `execute_batch`.
Feldmetadaten fuer alle Eingabeparameter, explizite Fehler-/Migrationsregeln,
eigene Transaktionen, nichtmutierende Vorschau und Batch mit elf erlaubten
Operationen. Vollstaendige Grenzen: [CONTRACTS.md](../CONTRACTS.md).
**28/28 lokale Tests** (0.654 s), **24/24 FreeCAD-Integrationstests** (4.788 s),
erweiterter MCP-Vertragslauf mit allen elf Batchoperationen und Bestands-Smoke
bestanden. FreeCAD 1.1.1 Build 20260414, Bridge-API 0.3.0, MCP 1.27.1,
Python 3.10.11; frische Workspace-Bridge Port 9877. N01/N02 im dokumentierten
Infrastrukturumfang abgenommen; keine Vorwegnahme spaeterer Fachvarianten.
Benutzerinstallation nicht aktualisiert. Fehlerfunde, Korrekturen und exakte
Laufbefehle im [Protokoll](../../memory.md).

Historischer Zwischenstand 2a vor der abschliessenden Implementierung:

Stufe-2a-Teilfortschritt am 2026-09-16 (K2/M2): **84 Tools**, zwei neue lesende
Werkzeuge `get_capabilities` und `resolve_reference`, 81 direkte Weiterleitungen.
Versionierter additiver Vertrag und Migrationsgrenzen: [CONTRACTS.md](../CONTRACTS.md).
17 lokale Tests bestanden (0.886 s); echter MCP-stdio-Vertragstest mit zwei
Dokumenten, gleichen Objektnamen, Schema-/Referenzfehlern und Cleanup bestanden.
FreeCAD **1.1.1**, Build 20260414, Bridge-API 0.2.0, MCP 1.27.1, Python 3.10.11,
Workspace-Testbridge Port 9876. Bestehender MCP-Smoke ebenfalls bestanden.
Keine Vollabnahme von N01/N02: Alt-Schematransformation und 2b bleiben offen.
Installation nicht aktualisiert; Details und Startfehler im [Protokoll](../../memory.md).

Historischer Stufe-1-Nachweis vom selben Datum, vor Implementierung von 2a:

- `python -m unittest discover -s tests -p "test_tool_contracts.py" -v`:
  **4/4 bestanden**, 0.405 s; im Aufruf wurde der venv-Interpreter explizit benutzt.
- `asyncio.run(server.mcp.list_tools())`, Signaturen und AST-Ziele abgeglichen:
  **82 eindeutige registrierte Tools**, **79 direkte `_call`-Weiterleitungen**.
- Oeffentliche CAD-Funktionen: `operations` 8, `sketcher_ops` 26,
  `partdesign_ops` 17, `part_ops` 15, `view_ops` 14, zusammen **80**.
  79 direkte Ziele plus `operations.get_document_state` ueber den Status-RPC.
- `connect`, `get_status`, `execute_python` verwenden den Connection-Client
  statt `_call`. Eine im Editor angebotene Tool-Liste ist nicht massgeblich
  fuer den aktuellen Workspace-Server.
- Keine Verbindung zu FreeCAD, kein neuer CAD-/MCP-Transport-Live-Lauf,
  keine Aenderung an Installation oder Benutzerdokumenten.

Nachweiskuerzel fuer die folgenden Tabellen:

| Kuerzel | Vorhandener Nachweis und seine Grenze |
| --- | --- |
| K | Lokaler Stufe-1-Vertragstest wie oben; keine Geometrieabnahme. |
| K2 | 17 lokale Tests vom 2026-09-16; Schema-/Fehler-/Referenz-/GUI-Regressionen fuer den implementierten 2a-Teil. |
| M2 | Echter MCP-stdio-Test `--contracts-only` plus Bestands-Smoke am 2026-09-16; zwei Dokumente/Fehler/Geometriezustand/Cleanup, kein Batch-/Vorschau-/vollstaendiger Transaktionsnachweis. |
| K2F | Finaler Stufe-2-Lauf: 28 lokale Tests, einschliesslich aller Parametermetadaten, Batchgrenzen/Referenzen/Typen, Transaktionsbesitz und Rollback. |
| M2F | Finaler MCP-stdio-Vertragslauf: alle elf Batchoperationen, Vorschau, atomarer Erfolg/Undo/Redo/Rollback, Vorvalidierung, Mehrdokument-Teilstatus, Loeschschutz/-Rollback und Cleanup; Bestands-Smoke ebenfalls bestanden. |
| I2F | 24 FreeCAD-Integrationstests auf 1.1.1, einschliesslich fremder ausstehender Transaktionen in zwei Dokumenten; alle bestanden. |
| K4 | 32 lokale Tests am 2026-09-16; neue Auswahl-/Messschemas, Weiterleitungen, native MCP-Bildinhalte und Bestandsregression. |
| I4 | 33 native Integrationstests auf FreeCAD 1.1.1, darunter fuenf Stufe-4-Tests; exakte Grenzen im aktuellen Nachweis. |
| M4 | Zweimal 113 strukturierte MCP-Aufrufe auf frischer Bridge 0.5.0/9883, 14 pixelgepruefte Bilder; weitere Stufe-2/3-/Bestandsregression bestanden. |
| K5 | 33 lokale Tests am 2026-09-17; Stufe-5-Schemas/Weiterleitungen, dynamische Wert-Einheit und Bestandsregression. |
| I5 | 36 native GUI-Integrationstests auf FreeCAD 1.1.1, darunter drei Stufe-5-Tests; alle bestanden. |
| M5 | Zweimal 52 strukturierte Stufe-5-MCP-Aufrufe auf Bridge 0.6.0/9885 mit FCStd save/reopen; Vertrags-/Stufe-3/4-/Bestandsregression auf 9886 bestanden. |
| K9 | 40 lokale Tests am 2026-10-01; Assembly-Schemas/Weiterleitungen, statische RPC-Abdeckung und Bestandsregression. |
| I9 | 46 native GUI-Integrationstests auf FreeCAD 1.1.1, einschliesslich aller fuenf Gelenktypen, exakter diskreter Pose und Rollback. |
| M9 | Zweimal 97 strukturierte A4-Aufrufe auf Bridge 0.10.0/Port 9925 mit FCStd-/STEP-Roundtrip, fehlender Quelle, Bewegung und Negativfaellen. |
| H-I | [Integrationstests](../../tests/freecad_integration.py), 23 Tests historisch am 2026-09-15 bestanden; konkrete `test_`-Suffixe stehen in den Zeilen. |
| H-M | [MCP-Smoke](../../tests/mcp_smoke.py), historisch bestanden: Box/Part-Fillet, Messen, Undo/Redo, STEP/STL/OBJ, PNG und Python-Namensraum. |
| H-U | [Executor](../../tests/test_gui_executor.py) und [Verbindung/Sicherheit](../../tests/test_connection_security.py), historisch bestanden; nicht erneut ausgefuehrt. |
| H-D | Historische Demo-Pruefung eines Python-Modells; Beispiel und separater Modellpruefer beim Aufraeumen am 2026-10-09 entfernt. Kein strukturierter End-to-End-Nachweis. |
| - | Kein dedizierter Test fuer diese Zielfunktion gefunden. |

## Inventar der vorhandenen Werkzeuge

Alle Zeilen beziehen sich auf FreeCAD **1.1/Windows**. `K` gilt fuer die
Weiterleitungsargumente aller direkten Ziele; die drei Sonderpfade sind
gesondert bezeichnet. Funktionen mit gemeinsamem Status werden gruppiert,
aber jedes registrierte Tool ist ausgeschrieben. Bei mehreren Namen sind
Tool und Addon-Ziel jeweils in derselben Reihenfolge zugeordnet.

Zielmodule: O = `freecad_ai_bridge.operations`, S = `freecad_ai_bridge.sketcher_ops`,
D = `freecad_ai_bridge.partdesign_ops`, P = `freecad_ai_bridge.part_ops`,
V = `freecad_ai_bridge.view_ops`. Ein Zielname ohne neuen Modulbuchstaben
uebernimmt den Modulbuchstaben derselben Zelle.

Gemeinsame Parameter: `doc_name` ist seit 2.0 Pflicht (bis 1.x meinte `None` meist das aktive Dokument);
`obj_name`/`base_name`/`sketch_name` sind interne Namen, keine stabilen
Topologiereferenzen. Erzeuger haben meist `name`; Default und Pflichtfelder
sind in der verlinkten Serversignatur nachpruefbar. `None` wird vor `_call`
entfernt. Laengen sind derzeit implizit mm, Winkel meist Grad, Ausnahme
Sketch-Bogen und Ellipsendrehung: Radiant. Parameterlisten unten nennen die
fachlichen Varianten; gemeinsame Namen/Dokumentparameter gelten zusaetzlich.

Die Spalte Pruefkriterium ist ein **zukuenftiger** Auftrag nach den gemeinsamen
Regeln G und Variantentests V aus [ACCEPTANCE.md](ACCEPTANCE.md), kein Testresultat.
Zielstufe bezeichnet die Vervollstaendigung/Abnahme dieser Funktion, nicht den
Zeitpunkt ihrer erstmaligen Implementierung. Jede Variante benoetigt V.

**Hinweis (2026-11-19):** Die Spalten "Status; Nachweis" und "Pruefkriterium / fehlender Anteil" der Zeilen I01-I38 sind der
Stufe-1-Ausgangsstand (historisch). Der aktuelle Nachweis steht in der Tabelle "Aktueller Nachweis" oben und in den
Kriterienzuordnungen von ACCEPTANCE (12b-5, 12c); dortige "teilweise"/"fehlt"-Texte sind keine offenen Luecken mehr.

| ID | Registrierte Tools -> Addon-Ziele | Art; Ist-Parameter/Varianten | Status; Nachweis | Zielstufe | Pruefkriterium / fehlender Anteil |
| --- | --- | --- | --- | --- | --- |
| I01 | `connect` -> Client `connect`/RPC `ping`, `get_version`; `get_status` -> RPC/O.`get_document_state` | C/R; host=127.0.0.1, port=9875; alle offenen Dokumente | teilweise; H-U, H-M (Sonderpfade) | 2 | Zwei Dokumente unterscheiden; Versions-/Faehigkeitsmerkmale und begrenzte Statusantwort fehlen (N01/N16). |
| I02 | `create_document`, `open_document`, `save_document`, `close_document` -> O.`create_document`, `open_document`, `save_document`, `close_document` | W/F; name, path; Save/Save As; close verlangt name | Altpfad erhalten; K3/I3/M3 fuer ergaenzten Workflow | 3 | G-Dateizyklus abgenommen; Aktivieren, Dirty-State und Schutz ueber I02a/N03. Alt-Save/Close nicht als sicher ausgeben. |
| I02a | `inspect_document`, `activate_document`, `recompute_document`, `save_document_safe`, `close_document_safe` -> document_ops | R/W/F; explizite Dokumentnamen, overwrite/discard opt-in | vorhanden/getestet K3/I3/M3 | 3 | N03 erfuellt; Alt-Save/Close bleiben kompatibel, sichere Migration ueber neue Tools. |
| I03 | `list_objects`, `inspect_object` -> O.`list_objects`, `inspect_object` | R; Dokument, Objekt; Basisdaten, Boundingbox, teils in Strings serialisierte Properties | teilweise; K, H-M (list) | 3 | N04: Typ/Einheit/Schreibbarkeit erhalten; unbekanntes Objekt und zwei gleich benannte Objekte in verschiedenen Dokumenten. |
| I03a | `get_properties`, `set_properties` -> document_ops | R/W; typisierte Auswahl/Map, Status/Einheiten/Enums | vorhanden/getestet K3/I3/M3 | 3 | N04 erfuellt fuer 29 explizit freigegebene native Typen; Alt-inspect behaelt seine Stringausgabe. |
| I03b | `add_properties`, `remove_properties` -> document_ops (M01-M03, [BOM.md](../BOM.md)) | W; typisierte benutzerdefinierte Properties (string/bool/integer/float/enumeration), Preset `procurement`, Entfernen eigener Properties | getestet 2026-12-08 (FreeCAD 1.1.4): nativ `test_m1_custom_properties_native`, MCP-Gate `tests/live_bom.py`; 26.3.0/Linux offen | M1 | Rundlauf mit `set_properties`, Fehlerfaelle ohne Teilergebnis, Undo/Redo, Speichern/Reopen. Idee und Grundcode aus PR 3 (calebcsimmons). |
| I03c | `assembly_create_bom`, `assembly_get_bom`, `assembly_export_bom` -> assembly_ops (M04-M06) | W/R/F; natives `Assembly::BomObject`, `.`-Spalten lesen Properties, Zeilen strukturiert, CSV (Trennzeichen/Encoding, no-clobber, atomar) | getestet 2026-12-08 (FreeCAD 1.1.4): nativ `test_m2_assembly_bom_native`, MCP-Gate `tests/live_bom.py`; 26.3.0/Linux offen | M2 | Mengen/Namen/Property-Werte gegen die bekannte Konstruktion, CSV = Zeilen, Snapshot/Refresh, Undo, Reopen. Grenze: `assembly_add_component` kann auf 1.1.4 keine Unterbaugruppe einfuegen (`AssemblyLink` ohne `LinkTransform`, vorbestehend). |
| I03d | `set_properties_bulk` -> document_ops (BOM-Erweiterung) | W; 1..100 Objekte, hoechstens 500 Werte, atomar, eine Undo-Einheit | getestet 2026-12-08 (FreeCAD 1.1.4): nativ `test_m3_bom_procurement_bulk_json_native`, Gate `live_bom.py` | M1 | Validierung vor jeder Aenderung, Fehler laesst alle Objekte unveraendert. |
| I03e | `procurement_check_bom`, `procurement_summarize_bom`, `procurement_bom_to_spreadsheet`, `assembly_export_bom(format=json)` -> assembly_ops (M07-M10 ohne XLSX), opt-in Toolset `procurement` | R/R/W/F; Befundliste, Menge x Wert (ohne Umrechnung), statische Spreadsheet-Kopie, JSON | getestet 2026-12-08 (FreeCAD 1.1.4): nativ und Gate wie oben; 26.3.0/Linux offen | M3 | M09: keine Masse aus Dichte x Volumen (nur numerische Spalte); M11 (TechDraw) und XLSX nicht umgesetzt. |
| I03f | `techdraw_create_bom_table` -> techdraw_ops.create_bom_table (M11, Teilstufe M4a, [BOM.md](../BOM.md)); `techdraw_inspect_page` listet `tables`, `techdraw_set_layout` verschiebt/skaliert Tabellen | W; native `TechDraw::DrawViewSpreadsheet` an `Assembly::BomObject` oder Spreadsheet gebunden, Mitte x/y in Papier-mm, Massstab ueber gedruckte Zeilenhoehe, Bereich hoechstens 200 x 26, muss aufs Papier passen | getestet 2026-12-15: nativ `test_m4a_techdraw_bom_table_native` und Gate `tests/live_bom_drawing.py` auf FreeCAD 1.1.4 und 26.3.0 (Windows); Linux offen | M4a | Positionsnummern (M4b) und Gesamtabnahme (M4c) offen; Ueberlappung mit Schriftfeld/Ansichten nicht geprueft; BOM-Spalten gleich breit. |
| I03g | `techdraw_create_balloons`, `techdraw_update_bom_annotations` -> techdraw_ops (M11, Teilstufe M4b, [BOM.md](../BOM.md)); `techdraw_inspect_page` listet `balloons` | W; native Positionsnummern an projizierten Komponentenmitten, Anker mit Massstab und Rotation, Auto-Layout, Nachfuehren nach Modelländerung | getestet 2026-12-15: nativ `test_m4b_techdraw_balloons_native` und Gate `tests/live_bom_drawing.py` auf 1.1.4 und 26.3.0; offen: Bildkontrolle/Linux (M4c), verschachtelte Ebenen |
| I04 | `delete_object` -> O.`delete_object` | W; obj_name; jetzt nur unreferenzierte Blaetter | vorhanden/getestet K3/I3/M3 plus Stufe-2-Regression | 3 | Referenzierte Ziele ablehnen; Vorschau und bestaetigte Mengenloeschung mit Rollback ueber N06. |
| I05 | `create_sketch` -> S.`create_sketch` | W; XY/XZ/YZ, offset=0, optional body_name; kann ohne Dokument eines anlegen | teilweise; K, H-I `sketch_plane_offsets` | 5 | Alle Ebenen/Offsets; Body ist Container, kein Flaechen-Attachment; N09 ergaenzen. |
| I06 | `sketch_add_line`, `sketch_add_rectangle` -> S.`add_line`, `add_rectangle` | W; x1/y1/x2/y2; construction=False; Rechteck mit Coincident/H/V | vorhanden; K, H-I `sketch_degrees_of_freedom_and_lock`, `symmetric_pad` (Rechteck indirekt) | 5 | Endpunkte und Rechteckflaeche exakt; N08 liefert Bearbeiten/Loeschen, degeneriertes Rechteck ablehnen. |
| I07 | `sketch_add_circle`, `sketch_add_arc` -> S.`add_circle`, `add_arc` | W; cx/cy/radius; Bogen start_angle/end_angle in rad; construction | vorhanden; K, H-I `additive_loft` (Kreis indirekt); Bogen ohne eigenen Live-Test | 5 | Radius, Bogenendpunkte und Sweep-Winkel; Radius <= 0 ablehnen. |
| I08 | `sketch_add_ellipse`, `sketch_add_bspline` -> S.`add_ellipse`, `add_bspline` | W; cx/cy/major_radius/minor_radius/angle(rad); points=[[x,y],...], construction | teilweise; K | 5 | Ellipsenachsen; B-Spline interpoliert Punkte mittels `interpolate`, keine freie Pol-/Knotensteuerung trotz Docstring. Zusaetzlich N08, keine NURBS-Vollabdeckung. |
| I09 | `sketch_add_point`, `sketch_add_polygon`, `sketch_add_slot` -> S.`add_point`, `add_polygon`, `add_slot` | W; x/y; points und close=True; Slot x1/y1/x2/y2/radius; construction | vorhanden; K, H-I `slot_is_closed_and_constrained` | 5 | Punktlage, offener/geschlossener Polygonzug; Slotflaeche = 2*r*Mittelpunktsabstand + pi*r^2; zu wenige Punkte/Slotlaenge 0 ablehnen. |
| I09a | `sketch_add_profile` -> S.`add_profile`, `sketch_profiles.py` ([SKETCH_PROFILES.md](../SKETCH_PROFILES.md), P01-P12) | W; Rechteck, Langloch, Kreis, Lochraster, Lochkreis, Vieleck; benannte Masse, Zahl oder Expression; auch in `execute_batch` | getestet 2026-12-24 (1.1.4 und 26.3.0, Windows): nativ `test_sketch_profiles_*`, Gate `sketch_profiles` | P1-P3 | 0 zusaetzliche Freiheitsgrade; Flaeche/Volumen analytisch nach Aenderung; Linux offen. |
| I09b | `execute_batch` mit `partdesign_body`, `create_sketch`, `_pad`, `_pocket`, `_revolution`, `_groove`, `_hole` ([BATCH_MODELING.md](../BATCH_MODELING.md), Q01-Q04) | W; ganzes Teil in einem Undo-Schritt, geprueftes `$ref`; Bindungen nach Undo/Redo/Rollback | getestet 2026-12-24 (1.1.4 und 26.3.0, Windows): nativ `test_batch_*`, Gate `batch_modeling` | Q1 | Volumen analytisch, kein Rest nach Fehler; Linux offen. |
| I09c | `execute_batch` mit `create_varset`, `partdesign_datum`, `_linear_pattern`, `_polar_pattern`, `_mirrored`, `_multi_transform`, `_loft`, `_subtractive_loft` (Q05-Q07) | W; `$ref` auch in Listen, Art vorab geprueft | getestet 2026-12-24 (1.1.4 und 26.3.0, Windows): nativ `test_batch_variables_patterns_and_lofts`, Gate `batch_modeling` | Q2 | Volumen analytisch, 15 Loecher; Linux offen. |
| I10 | `sketch_info` -> S.`get_sketch_info` | R (ruft Solver); sketch_name; Geometrie/Constraints, DoF, FullyConstrained, Solverstatus | teilweise; K, H-I `sketch_degrees_of_freedom_and_lock` (Statushelper) | 5 | Nullwerte, vollstaendige Referenzen und Konflikt-/Redundanz-IDs fehlen (N08); DoF vor/nach Aenderung pruefen. |
| I11 | `sketch_constrain_coincident`, `sketch_constrain_tangent` -> S.`add_constraint_coincident`, `add_constraint_tangent` | W; zwei geo_idx; Coincident mit zwei point_idx; Tangent ohne oder mit beiden point_idx | vorhanden; K; kein eigener Live-Test beider Wrapper | 5 | Zusammenfallende Punkte; Tangentenwinkel 0; nur ein point_idx muss im Zielvertrag Fehler sein. |
| I12 | `sketch_constrain_perpendicular`, `sketch_constrain_parallel`, `sketch_constrain_equal` -> S.`add_constraint_perpendicular`, `add_constraint_parallel`, `add_constraint_equal` | W; geo_idx1/geo_idx2; Linien bzw. gleiche Laenge/Radius | vorhanden; K | 5 | 90/0 Grad bzw. gleiche Laengen/Radien; inkompatible Typen ablehnen. |
| I13 | `sketch_constrain_symmetric` -> S.`add_constraint_symmetric` | W; zwei Geometrie-/Punktpaare, sym_geo, sym_point optional: Linie/Punkt | vorhanden; K; kein dedizierter Live-Test in der aktuellen Testsuite | 5 | Beide Symmetrievarianten mit bekannten Spiegelkoordinaten; Audit-Zusammenfassung allein ersetzt keinen Test. |
| I14 | `sketch_constrain_horizontal`, `sketch_constrain_vertical` -> S.`add_constraint_horizontal`, `add_constraint_vertical` | W; geo_idx einer Linie | vorhanden; K | 5 | delta-y bzw. delta-x = 0; falscher Geometrietyp. |
| I15 | `sketch_constrain_lock`, `sketch_constrain_block` -> S.`add_constraint_lock`, `add_constraint_block` | W; geo_idx/point_idx fixiert aktuelle Punktlage; Block geo_idx | vorhanden; K, H-I `sketch_degrees_of_freedom_and_lock`, `lock_point_at_origin`; Block ohne eigenen Live-Test | 5 | Lock an Ursprung/Achse/freiem Punkt, Block beseitigt Element-DoF; Bearbeitung durch Entsperren (N08). |
| I16 | `sketch_constrain_distance`, `sketch_constrain_distance_x`, `sketch_constrain_distance_y` -> S.`add_constraint_distance`, `add_constraint_distance_x`, `add_constraint_distance_y` | W; Punkt-Punkt/value; einzelner Punkt/value relativ Ursprung X/Y | teilweise; K | 5 | Gemessene Sollabstaende; fehlende Linienlaenge, Punkt-Punkt-X/Y und Referenzmasse in N08. |
| I17 | `sketch_constrain_angle`, `sketch_constrain_radius` -> S.`add_constraint_angle`, `add_constraint_radius` | W; geo_idx1/geo_idx2/angle(Grad); geo_idx/radius | teilweise; K | 5 | Winkel/Radius nach Aenderung; Durchmesser und Linienwinkel zur Achse in N08. |
| I18 | `partdesign_body` -> D.`create_body`; alternativ `create_container(kind=body)` -> document_ops | W; name | vorhanden/getestet K3/I3/M3 | 3 | Body per MCP, Mitgliedschaft/Tip-Verwaltung mit Fehlerfaellen und Origin-/Loesch-Undo ueber N03 geprueft. |
| I19 | `partdesign_pad`, `partdesign_pocket` -> D.`pad`, `pocket` | W; Mass, bis erste/bis Flaeche, Pocket durch alles; reversed/symmetric/zwei Laengen | getestet 12b-2a (2026-11-11) | 6/12b | N10: Endbedingungen, revisionsgepruefte Zielflaeche (auch Datumebene, geneigt) und analytische Volumen/BBox/Boden-Deckflaechen; Profil muss Body-Skizze sein, Pocket braucht Basis-Solid, `second_length` nur two_lengths, `through_all` ohne Konflikt. |
| I20 | `partdesign_revolution`, `partdesign_groove` -> D.`revolution`, `groove` | W; Voll-/Teilwinkel, reversed/symmetric/zwei Winkel; H/V/N/Datumachse | getestet 12b-2a (2026-11-11) | 6/12b | N11: Pappus-Volumen und Sektorschwerpunkt; Datumachse nur desselben Bodys, Winkelsumme <= 360, N wird als degeneriertes Werkzeug abgelehnt, Groove braucht Basis-Solid. |
| I21 | `partdesign_loft`, `partdesign_subtractive_loft` -> D.`loft`, `subtractive_loft` | W; >=2 verschiedene sketch_names, solid=True, ruled; closed nur additiv mit >=3 Profilen und nicht ruled | getestet 12b-2a (2026-11-11) | 6/12b | Kegelstumpfvolumen additiv/subtraktiv, ruled 3 Profile analytisch, glatt/geschlossen ueber Invarianten (Endflaechen, keine Kappen, Volumenband); Profilwechsel in 12b-2b. |
| I22 | `partdesign_sweep`, `partdesign_subtractive_pipe` -> D.`sweep`, `subtractive_pipe` | W; gesamter Spine oder EdgeN-/Kantenauswahl-Liste; Standard/Frenet; transformed (nur tangentenstetig)/right/round | getestet 12b-2a (2026-11-11) | 6/12b | N11: Gerade/Viertelbogen (Volumen, Schwerpunkt), Knickpfad right=640/round=624+4pi, Teilpfad ueber Auswahl; kein PartDesign-Shell/variables Profil. |
| I23 | `partdesign_hole` -> D.`hole` | W; blind/durchgehend; simple/counterbore/countersink; ISO/UNC, Groesse/Steigung | getestet 12b-2b (2026-11-12) | 6/12b | N12: Bohrzylinder + 118-Grad-Spitze, Senkung/Senkkegel analytisch (Volumen, BBox, Schwerpunkt), Gewinde ISO Regel/Fein/UTS mit gemeldeter Groesse/Steigung/Gewindedurchmesser, angeforderter Durchmesser gilt; keine Gewindehelix. |
| I24 | `partdesign_fillet`, `partdesign_chamfer` -> D.`fillet`, `chamfer` | W; revisionsgepruefte Kanten; konstant bzw. gleiche/ungleiche Fasenabstaende | getestet 12b-2b (2026-11-12) | 6/12b | N07/N12: nur revisionsgepruefte Kanten der Tip-Basis; Fillet-/Fasenvolumen und -schwerpunkt analytisch, Randradius = Flaechenbreite gueltig, zu grosser Wert abgelehnt. |
| I24b | `partdesign_fillet`, `partdesign_chamfer` mit `edge_filter`; `convexity`/`on_face` in `list_subelements` ([EDGE_FILTER.md](../EDGE_FILTER.md), K01-K03) | W; Kanten im Aufruf beschreiben, erwartete Anzahl Pflicht; stabile Kantennamen auf 1.1.4 | getestet 2026-12-24 (1.1.4 und 26.3.0, Windows): nativ `test_edge_filter_and_first_change_after_dressup`, Gate `edge_filter` | K1 | Volumen analytisch; Linux offen. |
| I24c | `part_fillet`, `part_chamfer` mit `edge_filter`; Stapelschritte `partdesign_fillet`, `partdesign_chamfer` (K04, K05) | W; Filter wird beim Lauf des Schritts ausgewertet, falsche Anzahl rollt den Stapel zurueck | getestet 2026-12-24 (1.1.4 und 26.3.0, Windows): nativ `test_edge_filter_on_part_objects_and_in_batches`, Gate `edge_filter` | K2 | Volumen analytisch; Linux offen. |
| I25 | `partdesign_thickness`, `partdesign_draft` -> D.`thickness`, `draft` | W; innen/aussen, arc/intersection; Neutralebene und revisionsgepruefte Pullrichtung | getestet 12b-2b (2026-11-12) | 6/12b | N12: Thickness innen/aussen korrigiert (Migration), arc/intersection analytisch; Draft Vorzeichen, Neutralebene Flaeche/Datum, Pull-Kante, Winkelgrenze 26 Grad gueltig/27 abgelehnt. |
| I26 | Pattern plus `partdesign_multi_transform`, `partdesign_edit_feature` | W; mehrere Originale, Origin-/Datumreferenzen, geordnete Linear/Polar/Mirrored-Kette | getestet 12b-2b (2026-11-12) | 6/12b | N13: Muster 2..100 Kopien, MultiTransform <=100 Instanzen, Reihenfolge der Schritte, edit_feature mit Rollback bei ungueltigem Folgefeature. |
| I27 | `part_box`, `part_cylinder`, `part_sphere`, `part_cone`, `part_torus` -> P.`make_box`, `make_cylinder`, `make_sphere`, `make_cone`, `make_torus` | W; x/y/z/name; length/width/height > 0; radius/height > 0, 0 < angle <= 360; radius > 0; radius1/radius2 >= 0 (nicht beide 0)/height > 0; 0 < radius2 <= radius1 | getestet 12b-3 (2026-11-13) | 7/12b | Analytische Volumen/BBox/Schwerpunkt fuer alle fuenf (Teilzylinder 1-360 Grad, Kegel spitz/invers/Stumpf, Horntorus); ungueltige Masse abgelehnt (vorher stale Standardform bzw. stille Kappung). |
| I28 | `boolean_fuse`, `boolean_cut`, `boolean_common` -> P.`boolean_fuse`, `boolean_cut`, `boolean_common` | W; >= 2 verschiedene obj_names bzw. verschiedene base_name/tool_name, name | getestet 12b-3 (2026-11-13) | 7/12b | Ueberlappung/Verschachtelung/Beruehrung/disjunkt/drei Operanden mit Volumen-, BBox- und Schwerpunktorakel; leere Ergebnisse, doppelte oder einzelne Operanden werden mit Rollback abgelehnt; parametrische Operandenaenderung. |
| I29 | `part_fillet`, `part_chamfer` -> P.`part_fillet`, `part_chamfer` | W; revisionsgepruefte Kanten (Batch-Schritte weiter EdgeN/Integer), radius bzw. size > 0 konstant | getestet 12b-3 (2026-11-13) | 7/12b | Einzelkante, vier parallele, alle zwoelf Kanten (Minkowski-Volumen), Kreiskante (Pappus), Kette, parametrisch; keine Duplikate, zu grosser Wert mit Ursache abgelehnt, veraltete Auswahl N07. |
| I30 | `set_placement`, `move_object`, `rotate_object` -> P.`set_placement`, `move_object`, `rotate_object` | W; x/y/z, rx/ry/rz (X dann Y dann Z); dx/dy/dz; axis_x/y/z (nicht null) und angle um den Objektursprung | getestet 12b-3 (2026-11-13) | 3/12b | BBox/Schwerpunkt aus Rotationsmatrizen fuer X/Y/Z/kombiniert/negativ/Diagonalachse/kumulativ, Ergebnis nennt `position`/`quaternion`; Nullachse abgelehnt (drehte vorher still um Z); Elternkoordinatenvertrag N02. |
| I31 | `scale_object`, `mirror_object` -> P.`scale_object`, `mirror_object` | W; 0 < factor <= 1e6 (uniforme statische Shape-Kopie um den globalen Ursprung), name; plane XY/XZ/YZ (Part::Mirroring, case-insensitiv) | getestet 12b-3 (2026-11-13) | 7/12b | Faktor 2/0,5/1/3,25 mit Volumen-/BBox-/Schwerpunktorakel, Original unveraendert; Spiegelung aller Ebenen parametrisch; unbekannte Ebene (vorher still XY), Faktor <= 0 und > 1e6 abgelehnt. Kein parametrisches Scale zugesagt. |
| I32 | `screenshot`, `set_view`, `fit_view` -> V.`get_screenshot`, `set_view`, `fit_all`; additiv `capture_view`, `highlight_subelements`, `get_view_state` -> geometry_ops | R/W; neue Aufnahme explizit dokumentgezielt, 64..2048 px, sieben nichtanimierte Ansichten, GUI-Auswahl separat | vorhanden/getestet K4/I4/M4 | 4b | N07 abgenommen: richtige Blickrichtung/Dimensionen, sichtbare Geometrie, fremde Kamera/Aktivdokument/Auswahl erhalten. Alt-Screenshot recomputet weiterhin; neue Aufnahme nicht. |
| I33 | `set_visibility`, `set_color`, `set_transparency` -> V.`set_visibility`, `set_color`, `set_transparency`; lesen via `get_view_state` | W/R; explizites Objekt; r/g/b endliche Werte 0..1; transparency integer, geklemmt 0..100 mit tatsaechlichem Rueckgabewert | vorhanden/getestet K4/I4/M4 | 4b | Lesen/Setzen/Wiederherstellen sowie negative/obere Grenzwerte und ungueltige Farben geprueft. |
| I34 | Additiv `exchange_export` -> exchange_ops.export_model; Legacy `export_step`, `export_stl`, `export_obj` bleiben kompatibel | F/R; explizite Auswahl/Pfade, STEP AP214/AP242/mm, STL ASCII/binaer und absolute lineare/angularen Optionen, OBJ, planares DXF/SVG, Overwrite-Schutz | vorhanden/getestet K11bc/I11bc/M11bc zweimal auf GUI 1.1.1 | 11c | X-Vertrag: Solids/Placement/Labels/uniforme geerbte RGB/einfache Struktur je Schema, Mesh-Volumen/BBox/Orientierung, Konturen/Radius/Koordinaten und explizite Verluste. |
| I35 | Additiv `exchange_import` -> exchange_ops.import_model; Legacy `import_step`, `import_stl` bleiben kompatibel | W/F; explizites Dokument/Pfad/Format/mm-Annahme, STEP/STL/OBJ/DXF/SVG, gezielte Referenzen/Metadaten | vorhanden/getestet K11bc/I11bc/M11bc zweimal auf GUI 1.1.1 | 11c | Native Imports ueber echten MCP-Transport in frische Dokumente; Undo/Redo und Negativrollback, keine stille Parametrikrekonstruktion. |
| I36 | `measure` -> V.`measure_object`; additiv `measure_distance`, `measure_angle`, `check_interference` -> geometry_ops | R; Volumen/Flaeche/BBox/Schwerpunkt, endlicher BRep-Minimalabstand, kleinste unorientierte Linien-/Ebenenwinkel, statische Solid-Interferenz | vorhanden/getestet K4/I4/M4 | 4b | Box 10*20*30: V6000/A2200/Schwerpunkt(5,10,15), Abstand5, Kontakt V0, Ueberlappung V3000, 0/90-Grad-Winkel und Toleranzkontakt bestanden. Keine Masse ohne Dichte. |
| I37 | `undo`, `redo` -> V.`undo`, `redo` | W; doc_name | teilweise; K, H-I `rpc_undo_redo_and_rollback`, H-M | 2 | Transaktions-/Mehrdokumentregeln N02; Dateien sind nicht per Undo rueckgaengig. |
| I38 | `execute_python` -> Client/RPC `execute` -> Executor `_execute_code` | C/W/F; code, freie Python-Ausfuehrung | ausgeschlossen als CAD-Ausweg; H-U, H-M (Sonderpfad) | 12 | Normalmodus deaktiviert auch direkte/indirekte RPC-Codepfade; kein Sandbox-Versprechen (N22). |

### RPC- und interne Infrastruktur

Die fuenf exponierten Dienstmethoden in `FreecadRPCService` sind `ping`,
`get_version`, `get_document_state`, `execute_function` und `execute`.
`execute_function(module,function,args_json)` ist der strukturierte Dispatcher;
`execute` fuehrt freien Code aus. Diese Methoden sind keine fuenf weiteren
MCP-Tools und werden nicht zu den 80 CAD-Funktionen addiert.

`start_server`/`stop_server`, `GuiExecutor` sowie
[security.py](../../freecad_addon/freecad_ai_bridge/security.py) mit
`check_command`, `check_module`, `resolve_function` sind Infrastruktur, keine
CAD-Tools. Allowlist und Herkunftspruefung erlauben nur passende oeffentliche
Funktionen der fuenf CAD-Module. Der GUI-Executor gruppiert bestimmte Mutationen
in vorhandenen Dokumenten in Transaktionen, uebernimmt jedoch keine bereits
offene Transaktion. Er kann wartende Auftraege verwerfen, laufende nicht sicher
stoppen. Einheitlicher Batch-/Job-/Dateitransaktionsvertrag fehlt.

## Fehlende Zielanteile und begrenzte Varianten

Diese Zeilen ergaenzen I01-I38, nicht eine beliebige Workbench-Vollabdeckung.
Neue Tool-Namen werden hier **nicht** als bereits bestehende API festgelegt.
Auch hier gilt FreeCAD 1.1/Windows; alle Zielparameter sind bestaetigter Zielumfang.
Stufe-1-Stand: keine dedizierte Testsuite fuer die neuen Anteile (`-`); die Abnahme je Zeile
steht inzwischen in den 12b-/12c-Gates und Kriterienzuordnungen (ACCEPTANCE), sofern nicht anders angegeben. Positive und negative Kriterien gelten je
aufgezaehlter Variante nach V; nicht bloss je Sammelzeile.

| ID | Funktion und verbindlich vorgeschlagene Varianten/Parameter | Art | Status; bisheriger Nachweis | Zielstufe | Pruefkriterium |
| --- | --- | --- | --- | --- | --- |
| N01 | Version/Capabilities, Schemas, strukturierte Fehler: FreeCAD/Bridge/MCP-Version, Featureflags, Eingaben/Einheiten, betroffene Referenzen, Warnungen/Fehlercode | R/C | vorhanden/getestet K2F/M2F; additive Migration und genaue Grenzen in CONTRACTS | 2 | Abgenommen: Versions-/Workbench-/implementierte Optionsmerkmale, Pflichtfelder/Defaults/Metadaten, neue strikte Schemas, Serialisierung, Fehler und Alt-Kompatibilitaet. Native Fachvarianten bleiben ihren Zielstufen zugeordnet. |
| N02 | Explizite Dokument-/Objektreferenzen; Koordinaten; Mutationstransaktionen; Vorschau; erlaubte Batches mit Ergebnisreferenzen, maximal 100 Schritte; ein Dokument atomar, dokumentuebergreifend expliziter Teilstatus, Datei-I/O nicht im atomaren Batch | R/W/C | vorhanden/getestet K2F/M2F/I2F; elf erlaubte Batchoperationen, statische Vorschau laut CONTRACTS | 2 | Abgenommen: Erfolg/Mittelfehler/Undo/Redo/Rollback, gleiche Namen in zwei Dokumenten, fremde ausstehende Transaktionen, Vorvalidierung, 100-Schritt-/Payloadgrenze, Datei-/Lifecycle-Ausschluss. Keine Geometriesimulation oder Dateitransaktion zugesagt. |
| N03 | Dokument aktivieren/recompute/Dirty-State; Body/Gruppe anlegen, Mitglieder und Tip lesen/setzen; sichere Close-/Save-As-Regeln | R/W/F | vorhanden/getestet K3/I3/M3 | 3 | Abgenommen: zwei Dokumente, Tip/Mitgliedschaft, Dirty-/Dateisperr-/Ueberschreibschutz, Save/reopen. Sichere Werkzeuge additiv; Altverhalten dokumentiert. |
| N04 | Typisierte Properties lesen/setzen: Bool, Integer, Float, String, Enumeration, Quantity, Vector, Placement, Link/LinkSub und native Listen; Metadaten Typ/Einheit/Schreibbarkeit/Auswahlwerte; explizite freigegebene Typen, keine Methodenaufrufe | R/W | vorhanden/getestet K3/I3/M3 | 3 | Abgenommen fuer 29 native Typen laut Capabilities: Roundtrip, Fehler/Rollback, Read-only/Enum/Einheit/Referenz/Constraint-Clamping. Unbekannte Typen nur Diagnose. |
| N05 | Spreadsheet erstellen, Zellenbereiche lesen/setzen/leeren, Aliase setzen/entfernen; Expressions lesen/setzen/entfernen und Abhaengigkeiten auflisten; arithmetische Formeln mit Einheiten/Zell- und Objektverweisen | R/W | vorhanden/getestet K3/I3/M3 | 3 | Abgenommen: A1-Parameterteil, Recompute, Doppelalias/Referenz/Zyklus/ungueltige Innenmasse mit Rollback. Keine Makros/Funktionsaufrufe; native-kompatible Aliase freigegeben. |
| N06 | Label umbenennen (interner Name stabil), unabhaengige Objektkopie, App::Link im/zwischen Dokumenten, Gruppieren/Ungruppieren; In-/Out-Abhaengigkeiten, Loeschvorschau und explizites Loeschen einer bestaetigten abhaengigen Menge | R/W | vorhanden/getestet K3/I3/M3 | 3 | Abgenommen: rekursive Kopie inkl. Expressionsquelle unabhaengig, Links propagieren vor/nach reopen, Container/Zyklen/Origin-Loeschmenge/Undo. Externe Abhaengige blockieren Loeschen. |
| N07 | Flaechen/Kanten/Vertices auflisten und kombinierte Filter: Typ, Position/BBox, Normalen-/Achsenrichtung, Radius, Flaeche/Laenge; Toleranz, Trefferzahl, Dokumentrevision; Highlight und dokumentgezielte Ansicht; Minimalabstand, Linien-/Ebenenwinkel, Schnittvolumen und Kontakt/Interferenz | R/W | vorhanden/getestet K4/I4/M4; neun Tools in geometry_ops, Vertrag in CONTRACTS | 4a/4b | Abgenommen: analytische Fixtures, 0/1/mehrere Treffer, Topologie-/Namenswechsel, Undo/Redo/reopen, sechs revisionsgepruefte Dress-up-Verbraucher, Messungen/Ansichtsisolation. GUI-Markierung separat vom nativen PNG; nur statische diskrete Kollision. |
| N08 | Geometrie/Constraints inspizieren, aendern/loeschen; Construction umschalten; treibend/Referenz und aktiv/inaktiv; zusaetzlich Linienlaenge, Punkt-Punkt-X/Y, Durchmesser, Punkt-auf-Objekt, Linienwinkel zur Achse; Diagnose DoF, Konflikte/Redundanzen mit IDs | R/W | vorhanden/getestet K5/I5/M5 | 5 | Abgenommen: Gehaeuse/Flansch DoF=0 ohne Block, Massaenderung bleibt editierbar; Konfliktrollback erhaelt den exakten Vorzustand. Keine beliebige Spline-Edit-Suite. |
| N09 | Externe Geometrie projizieren/verknuepfen/entfernen; Sketch-Attachment an Datum oder planare Flaeche mit Offset/Rotation; Trimmen, Verlaengern, Verrunden fuer Linien/Kreisboegen, Spiegeln/Kopieren einer Sketch-Auswahl | R/W | vorhanden/getestet K5/I5/M5 | 5 | Abgenommen fuer revisionsgepruefte Kanten, `FlatFace`/`ObjectXY`, Trim/Extend/Fillet/Copy/Mirror. FreeCAD 1.1: Trim ohne Achsen; keine automatische Reparatur verlorener Supports. |
| N10 | Datumebene/-achse/-punkt: explizites Placement oder planare/zylindrische Referenz, Attachment-Offset; Pad/Pocket-Endbedingungen und Seiten | R/W | getestet 12b-2a (2026-11-11) | 6/12b | Datum-Supports jetzt nativ gueltig (FlatFace/TwoPointLine/AxisOfCurvature an Kreisrandkante/Vertex), Geometrieorakel nach Erzeugung, Undo/Redo und Reopen; Endbedingungen und Seiten mit Volumen/BBox. |
| N11 | Revolution/Groove, Loft und Pipe-Optionen; Profile/Parameter nachtraeglich ersetzen | R/W | getestet 12b-2a/2b (2026-11-11/12) | 6/12b | Rotation/Pipe analytisch inkl. Schwerpunkt; Loft ruled/glatt/geschlossen; keine variable Mehrprofil-Pipe. |
| N12 | Hole-, Dress-up-, Thickness- und Draft-Varianten laut Zielvertrag | R/W | getestet 12b-2b (2026-11-12) | 6/12b | Senkung, Gewindemetadaten, ungleiche Fase, Thickness-Verbindung und Bearbeitung ueber MCP mit Orakel geprueft. |
| N13 | Mehrfachoriginale, Datumreferenzen, MultiTransform und Featurebearbeitung mit Tip-Sicherung | R/W | getestet 12b-2b (2026-11-12) | 6/12b | Geordnete Ketten, Datumreferenzen, Mehrfachoriginale, Tip-Roundtrip, strikte Vorvalidierung und Profilwechsel geprueft. |
| N14 | Part-Extrusion/Revolution aus Draht/Flaeche mit Vektor/Laenge bzw. Achse/Winkel; Loft ruled/glatt/geschlossen und Sweep konstantes Profil Standard/Frenet, als Flaeche oder Solid; geordnete Kanten zu Draht, planare Flaeche mit Loechern, Flaechen zu Shell, geschlossene Shell zu Solid | R/W | getestet 12b-3 (2026-11-13); statische Shape-Ableitungen | 7/12b | Drahtabschluss/Verbindung, Flaeche mit Loechern (Flaechenorakel, sieben Ablehnungsarten), Prismen/Scherung/Flaechen, Revolution (Pappus, Sektoren, Versatzachse, Flaeche), Loft (Kegel-/Pyramidenstumpf, quadratisch glatt 552 mm^3, Ausbauchung, Flaeche, geschlossen >= 3 Sektionen, Placement), Sweep (Stab, Viertelbogen, Gehrung 20 pi, Rundecke 20 pi - (4-pi)/3, Standard=Frenet auf ebenen Pfaden, Flaeche), Shell/Solid aus sechs Flaechen; Nullvolumen-Ergebnisse, nicht zusammenhaengende Shells und `transformed` an Knickpfaden abgelehnt. |
| N15 | Boolesche Qualitaetsdiagnose; Section-Kurven, Split an Ebene/Schneidkoerper, 2D-Draht-/3D-Shape-Offset; BRep-Validierung, refine, toleranzbegrenztes Sewing/Shape-Fix mit Vorher-/Nachherbericht | R/W | getestet 12b-3 (2026-11-13); finite Gap-Heilung eng auf sechs planare achsparallele Quaderflaechen begrenzt, siehe CONTRACTS | 7/12b | Section (6/4/2 Kanten), Split mit exakten `part_volumes` auch fuer schraege Ebenen (Zentrierungsfehler behoben), 2D-Offset-Baender (40+pi, 44, 36, 7pi, 5pi), 3D-Offset Minkowski-Volumen (arc 1698,4/intersection 1728/innen 512, Kugel, Zylinder, Flaeche); `tangent` 3D nativ nicht ausfuehrbar -> `unsupported_feature`; validate (valid/multiple_solids/open_shell/no_shape), refine 10 -> 6 Flaechen idempotent, repair `changed` ehrlich, sew exakt/offen/Spalt 0,005 mm bei 0,001 offen und 0,01 Solid (nur achsparallel). |
| N16 | Jobs starten, ID/Status/Fortschritt soweit verfuegbar/Ergebnis abrufen; Timeout/Wiederverbinden, wiederholtes Ergebnislesen ohne Mutation, queued cancel; running cancel nur als unterstuetzt melden wenn tatsaechlich moeglich; paginierte Objektuebersichten und begrenzte Bildgroessen | R/W/C | vorhanden/getestet K8/M8: sechs Statuswerte, idempotentes Lesen, Same-Process-Reconnect, queued cancel, running cancel_not_supported, Pagination, echter Timeout und kontrollierter Prozessverlust | 8 | Abgenommen: keine doppelte Mutation; Timeout ist keine Cancellation; nach Neustart alte ID explizit unknown mit Warnung. Keine Jobpersistenz ueber Prozessneustart. |
| N17 | Durchgaengige mechanische MCP-Workflows fuer Gehaeuse, Flansch, Schraubstock; strukturierte Batch-Ergebnisreferenzen und Bildrueckmeldung | R/W/F | vorhanden/getestet M8; A1-A3 zweimal frisch, analytische Orakel, Negativrollback, FCStd/STEP/STL und A3-PNG | 8 | Abgenommen ohne Codeausweg: A1-A3 erstellen, aendern, Undo/Redo, Fehler behandeln, pruefen, speichern/oeffnen/exportieren und Austausch roundtrip-pruefen. |
| N18 | Native FreeCAD-Assembly: Komponenten/Links aus einem oder mehreren Dokumenten, fixieren/positionieren, Fixed/Revolute/Slider/Cylindrical/Ball-Gelenke; Referenzen, Limits/Offsets soweit fuer den Typ definiert, DoF/Solverdiagnose, diskrete Bewegungszustaende | R/W/F | vorhanden/getestet K9/I9/M9 | 9 | A4 und alle fuenf Gelenktypen bestanden (12b-4a: Connector-/Offset-/Limit-/Referenzvarianten, `clear_limits`); DoF nur fuer einen fixierten verbundenen azyklischen Baum exakt, Bewegung diskret und Kollision statisch, Limits gespeichert aber vom Solve nicht erzwungen. |
| N19 | TechDraw: mitgelieferte/benannte SVG-Vorlage, Seite, Einzel-/Projektionsansichten, orthogonaler Schnitt, Detail; Laengen/Abstands-/Durchmesser/Radius/Winkelmasse, Text/Leader; Position/Massstab, Aktualisierung, PDF/SVG | R/W/F | vorhanden/getestet K10b/I10b/M10b auf 1.1.1 und 1.1.4; volle A5-Abnahme und 10a-Regression bestanden | 10 | A5/Radius/Winkel/Detail, 48->58->Reopen->59; Referenzverlust/-umordnung, Rollback, Fremdtransaktion, Export/Overwrite und Pflichttexte geprueft; Grenzen im Vertrag. **12b-5:** Variantenaudit aller Vorlagen/Ansichten/Gruppen/Schnitte/Details/Massarten/Layout/Text/Export (`--stage12b-techdraw-only`, ACCEPTANCE "N19 Variantenaudit"); Vertragsschaerfung CONTRACTS 12b-5 (Nullmasse, Leerschnitt, Zahlengrenzen, +-X-Gruppe, Normierung). |
| N20 | Draft: Linie, offener/geschlossener Wire, Rechteck, Kreis/Bogen, Text/Custom-Label mit Placement; Ortho-XYZ- und Polararray; fuenf `draft_*`-Tools -> `draft_ops`, Loeschen ueber bestehende APIs | R/W; explizites Dokument, interne Names, vollstaendige gleichartige Spezifikation, mm/Grad, Quaternion XYZW; maximal 1000 Arrayinstanzen | vorhanden; K11a, I11a, M11a zweimal getestet auf GUI 1.1.1; andere Patches ungeprueft; 12b-4b Draft-Enums/Achsen/Grenzen auf 1.1.4 bestanden | 11a/12b-4b | Analytische Masse/Placement, 2x3=6 und Polar=4, XYZ/Polarachsen, Propagation, Undo/Redo, Negativrollback, Quellverlust, GUI-Isolation, FCStd-Reopen/zweite Aenderung bestanden. Grenzen in CONTRACTS; kein kompletter Draft-Befehlskatalog. |
| N21 | Fuenf mesh_* -> mesh_ops fuer Diagnose/Reparatur/Konvertierung; zwei exchange_* -> exchange_ops fuer X-Formate; TechDraw PDF/SVG bei N19 | R/W/F; globale mm, absolute Triangulation, begrenzte native Reparatur, static Shape/Solid und Formatoptionen | vorhanden/getestet K11bc/I11bc/M11bc zweimal auf GUI 1.1.1 | 11b/11c | Fehlende Facette/ganze Wand repariert; Nonmanifold, nicht ausreichend geschlossene und Mehrkomponenten-Solid-Eingaben kontrolliert abgewiesen; X-Roundtrips/Geometrie/Einheiten/Verluste, FCStd-Reopen/zweiter Edit/Reexport bestanden. Keine automatische Reverse-Engineering-Parametrik. 12b-4c: Grenzen, `triangulation_failed`, SVG-Vorpruefung und degenerierte STEP-Kanten auf 1.1.4 bestanden. |
| N22 | Normalmodus ohne freie Codeausfuehrung, Installieren/Update/MCP-Neustart, Versions-/Grenzdokumentation; optionaler Entwicklermodus nur explizit und ohne Sandboxbehauptung | C/R | 12a/12c bestanden (Allowlist, Installation/Update/Neustart per `live_addon_operations.py`); Gesamtfreigabe 12d erteilt 2026-11-19 | 12 | A1-A5 und alle I/N-Varianten ueber echten MCP-Transport; direkter RPC `execute` und indirekte Codeaufrufe im Normalmodus abweisen; frische Installation/Neustart pruefen. |
| X01 | FEM, Solver, Lasten, Vernetzung fuer FEM, Festigkeitsnachweise | `fem_*`, opt-in Toolset `fem` | umgesetzt (nur linear-statisch); Festigkeitsnachweise ausgeschlossen | 15 | Vertrag und Abnahme: [FEM.md](../FEM.md). |
| X02 | CAM: Aufspannung, Werkzeuge, Werkzeugwege, Simulation, Postprozessoren | `cam_*`, opt-in Toolset `cam` | umgesetzt (Fraesen); Simulation und Gewindebohren fehlen | 13 | Vertrag und Abnahme: [CAM.md](../CAM.md); keine Maschinensicherheitszusage. |
| X03 | BIM/Arch: Bauelemente, Gebaeude, IFC, Auswertungen | `bim_*`, opt-in Toolset `bim` | umgesetzt; IFC-Import nur Geometrie | 14 | Vertrag und Abnahme: [BIM.md](../BIM.md). |

## Stufenabgleich und bestaetigte Teilstufen

Stufe 1 liefert diese Matrix und [ACCEPTANCE.md](ACCEPTANCE.md); ihr Gate ist
die am 2026-09-16 erteilte ausdrueckliche Umfangsbestaetigung. Kein Matrixeintrag ist dadurch bereits
funktional abgenommen. Stufen 2-12 bleiben Kern, 13/14 optional, FEM draussen.

| Stufe | Matrixbezug | Begruendete Teilung und Abnahmegate |
| --- | --- | --- |
| 2 | I01/I37, N01-N02 | 2a Schemas/Referenzen/Capabilities, 2b Transaktionen/Vorschau/Batch; verhindert Vermischung von API-Migration und Mutationsverhalten. Zwei-Dokument-Test vor Abschluss. |
| 3 | I02-I04/I18/I30, N03-N06 | 3a Dokumente/Properties, 3b Spreadsheet/Expressions, 3c Kopien/Links/Abhaengigkeiten; A1-Parameterteil und G-Dateizyklus. |
| 4 | I32-I33/I36, N07 | 4a Auswahl/Revision, 4b Messung/Kollision/Bild; analytische Fixtures und Mehrdeutigkeit. |
| 5 | I05-I17, N08-N09 | 5a CRUD/Constraints/Diagnose, 5b Referenzen/Zeichenbearbeitung; A1/A2-Profile DoF=0. |
| 6 | I19-I26, N10-N13 | 6a Datum/Endbedingungen, 6b Rotation/Loft/Pipe, 6c Hole/Dress-ups/Muster; getrennte API-Risiken, A1/A2 und Variantentests. |
| 7 | I27-I29/I31, N14-N15 | 7a Part/Flaechenbildung, 7b Schnitt/Offset/Validierung/Reparatur; geschlossener Wuerfel und Negativfixtures. |
| 8 | N16-N17, I34 Basis | 8a Job-/Timeoutvertrag, 8b A1-A3 End-to-End; kein Demo-Skript als Ersatz. |
| 9 | N18 | 9a Komponenten/Links, 9b Gelenke/Solver/Bewegungszustaende; A4 und fuenf Gelenkfixtures. |
| 10 | N19 | 10a/10b und vollstaendige A5-/Exportabnahme auf 1.1.1 und 1.1.4 bestanden; native Masse, Radius/Winkel, Edit/Reopen, Referenzschutz, numerische/visuelle Ausgabe. |
| 11 | I34-I35, N20-N21 | 11a Draft, 11b Mesh, 11c Austausch; eigene Geometrie-/Informationsverlustorakel erforderlich. |
| 12 | I38, N22, alle Kernzeilen | 12a Betriebsmodus/Installation, 12b Gesamtabnahme (bestanden), 12c Installation/Update/Prozessverlust (bestanden), 12d Gesamtfreigabe (erteilt 2026-11-19); keine offenen Pflichtvarianten oder stillen Capability-Ausnahmen. |
| 13/14 | X02/X03 | Keine Planung/Implementierung ohne gesonderten Auftrag. |

Diese Teilung veraendert nicht die Stufenreihenfolge und startet keine Teilstufe.
Bei nicht verfuegbarer FreeCAD-1.1-API: betroffene Zeile blockiert lassen und
eine Umfangsaenderung zur Entscheidung vorlegen, nicht automatisch streichen
oder durch freie Python-Ausfuehrung ersetzen. Offene Entscheidungen stehen
zentral im [Abnahmevertrag](ACCEPTANCE.md).
