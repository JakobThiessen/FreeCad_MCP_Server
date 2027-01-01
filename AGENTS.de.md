# Projektanweisungen und Ausbauplan

[English](AGENTS.md) | **Deutsch**

- Before planning or implementing a roadmap stage, read this file and [memory.md](memory.de.md).
- This file defines scope, stage order, and acceptance criteria. `memory.md` records verified progress and the next handoff.
- Work on the stage requested by the user. Do not automatically start another stage or expand scope.
- Before changing code, versions or docs, and before every commit, tag, push or release, check for open pull requests and
  open issues (GitHub: `https://api.github.com/repos/JakobThiessen/FreeCad_MCP_Server/pulls?state=open`, or `gh pr list`).
  Read each open PR, note which files and versions it touches, and tell the user before starting, so external
  contributions are not overlooked or overwritten by version bumps (PR 3 was missed before release 1.2.0). Do not
  merge, close or comment on a PR without the user's order.
- Documentation is English (`X.md`) with a German version (`X.de.md`) and a language switch at the top. Change both
  together (`docs/archive/` stays German only).
- Target structured MCP workflows without user-authored Python or `execute_python` fallbacks. Internal Python implementation and test harnesses remain allowed.
- BIM (stage 14) and FEM (stage 15, linear static only) were explicitly activated by the user on 2026-12-02 and ship as opt-in toolsets (`bim`, `fem`). CAM (stage 13, milling 2.5D) was explicitly activated by the user on 2026-12-10 (plan and contract in [docs/CAM.md](docs/CAM.de.md), planned opt-in toolset `cam`); only 13a is next, and only on the user's order.
- Preserve existing workspace changes and user FreeCAD documents. Do not restart the user's FreeCAD session without approval.
- At the end of each stage or partial stage, update `memory.md` with implemented changes, exact verification results, remaining gaps, and the next entry point. Never label untested work as complete.
- At the end of each stage, partial stage, or maintenance step, add a dated entry at the top of [CHANGELOG.md](CHANGELOG.de.md) (newest first): new tools/options, changed contracts (mark migrations), fixed bugs with cause, tests with short results, and commit/tag once known. Only record verified work; keep untested items out or mark them as open.
- Follow the per-stage verification and handoff rules below. A new chat must not assume an old FreeCAD process, connection, or interpreter is still active.
- Before a release that contains important changes (new or changed tools/contracts, FreeCAD or MCP SDK version
  changes, addon or connection changes), run the on-demand FreeCAD smoke workflow (GitHub Actions `freecad-smoke`,
  `workflow_dispatch`; locally `python scripts/ci_freecad_smoke.py --freecad <path>\\freecad.exe`; plan stage C4 in
  [docs/archive/CI_PLAN.md](docs/archive/CI_PLAN.md)) in addition to the per-release gates, and record its result in `memory.md`.
  If it cannot be run, say so explicitly instead of skipping it silently. Pure doc/CI changes are exempt.
- Release check: `python scripts/release_check.py --freecad <exe> ...` (WSL: `scripts/release_check_wsl.sh`) runs all gates.
- Stage-12 runs: use `python tests/run_stage12_parallel.py --freecad <exe> [--workers 3]` (about 25-35 min instead of 90-160 min). Interim checks may use `--passes 1` or `--gates ...`; the release check keeps both passes (50/50). The serial `mcp_smoke.py --stage12-only` stays valid. Test instances run with pop-up notifications off.
- Generate test models, exports, screenshots, and reports in temporary directories, not in the source tree. Do not commit caches, FreeCAD backups, or the local virtual environment.

Planstand: 2026-09-16. Zusammengefuehrt: 2026-10-09. Aktualisiert: 2026-10-10.
Fortschritt und Testergebnisse: [memory.md](memory.de.md).

## Aktueller Stand

Stufen 1-11 geprueft (Stufe 11 nur auf FreeCAD 1.1.1). Stufe 12 ist in 12a-12d
geteilt: 12a bestanden, 12b (Einzelvarianten-Audit) bestanden, 12c (Addon-Installation/Update/
Prozessverlust) und 12d (Gesamtfreigabe) bestanden; Stufe 12 am 2026-11-19 freigegeben. Stufe 13 (CAM) nicht aktiviert; Stufe 14 (BIM) und 15 (FEM) vom Benutzer aktiviert (siehe unten).
Wartungsplan W1-W5 (2026-11-10) siehe unten; W1 und W2 erledigt (2026-11-11), W3 und W5 erledigt (2026-11-19), W4 (FreeCAD 26.3.0) am 2026-12-05 unter Windows und Linux/WSL2 geprueft (Release 1.2.1).
12b in Teilstufen 12b-1..12b-5 (Plan in `memory.md`); 12b-1 Sketcher, 12b-2a PartDesign
(Datum/Extrusion/Rotation/Loft/Pipe), 12b-2b PartDesign (Hole/Dress-ups/Muster/Edit) und
12b-3 Part (Primitive/Booleans/Transform/N14/N15) bestanden (2026-11-11..13), naechster
12b-4a Assembly (2026-11-16), 12b-4b Draft, 12b-4c Mesh/Austausch und 12b-4d Altpfade (2026-11-17) bestanden;
12b-5 Kriterienzuordnung A1-A5/N01-N07/N19 (2026-11-17) bestanden; 12b-Gates in `--stage12-only` aufgenommen
(50/50, 12b abgeschlossen); 12c (2026-11-18) bestanden (`tests/live_addon_operations.py`);
12d (2026-11-19) bestanden, Stufe 12 freigegeben; weitere Arbeit (W3-W5, 13/14) nur auf Auftrag.
Referenzlaufzeit seit W2: FreeCAD 1.1.4.
Stufe 14 (BIM) am 2026-12-02 vom Benutzer gestartet: Matrix/Abnahme in [docs/BIM.md](docs/BIM.de.md),
E1 bestaetigt; Kern 14a-14e am 2026-12-03 geprueft (opt-in Toolset `bim`, 217 Tools mit `all,bim`, Default 194);
B16-B18 am 2026-12-16, Zaun und B19 am 2026-12-27 umgesetzt (`bim_create_specialist`, siehe memory.md, docs/BIM.md).

Am 2026-12-28 hat der Benutzer FEM erweitert: Eigenfrequenzen/Beulen sowie grosse Verformungen und stationaere Waerme mit Waermespannung
(docs/FEM.md), danach Plastizitaet (nur Belastung), instationaere Waerme und verklebte Teile. Weiterhin nicht: Kontakt (vom Benutzer zurueckgestellt), Dynamik.

Stufe 15 (FEM, zunaechst nur linear-statisch, CalculiX + Gmsh, opt-in Toolset `fem`) am 2026-12-02 vom Benutzer
aktiviert und damit eine ausdrueckliche Ausnahme von "FEM ausgeschlossen": Vertrag in [docs/FEM.md](docs/FEM.de.md);
15a (Vertrag/Laufzeitprobe) am 2026-12-03 abgenommen (Live-Gate `tests/live_fem_runtime.py`); 15b (Analyse, Material, Constraints; Gate `tests/live_fem_setup.py`) am 2026-12-03 umgesetzt und geprueft, voller `--stage12-only`-Lauf nicht gruen (sporadischer A1-Redo-Fehler, siehe memory.md); 15c (Gmsh-Netz, Gate `tests/live_fem_mesh.py`) am 2026-12-03 umgesetzt und geprueft; 15d (Check, Solver-Job) und 15e (Ergebnisse, Gate `tests/live_fem_solve.py`) am 2026-12-04 umgesetzt und geprueft; FA3 (PartDesign-Flansch) am 2026-12-04 bestanden; Stage-12-Gesamtlauf auf dem 15e-Stand am 2026-12-04 bestanden (50/50).

BOM/Properties (docs/BOM.md, M1/M2: `add_properties`, `remove_properties`, `set_properties_bulk`, `assembly_*_bom`, opt-in `procurement`, Default 200 Tools) am 2026-12-08 auf Benutzerauftrag als Nachbau von PR 3 (calebcsimmons) umgesetzt
und auf FreeCAD 1.1.4 geprueft; 26.3.0/Linux/Gesamtlauf siehe `memory.md`. M3 umgesetzt (opt-in `procurement`); M4 (TechDraw-Stueckliste M11) am 2026-12-15 geplant (docs/BOM.md, D1-D5 bestaetigt); M4a (Tabelle, `techdraw_create_bom_table`) und M4b (Positionsnummern, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, Default 203 Tools) am 2026-12-15 umgesetzt und auf 1.1.4/26.3.0 geprueft; M4c (Bildkontrolle, Linux) abgenommen, Stage-12-Gesamtlauf zurueckgestellt.

Stufe 13 (CAM, Fraesen 2.5D plus 3D-Oberflaeche `surface` mit Kugelfraeser seit 2026-12-11, opt-in Toolset `cam`) am 2026-12-10 vom Benutzer aktiviert: Plan und Vertrag in [docs/CAM.md](docs/CAM.de.md)
(Teilstufen 13a-13e, Matrix C01-C33, Entscheidungen C1-C6). 13a (Vertrag/Laufzeitprobe, Ziel-Post GRBL) am 2026-12-10 umgesetzt und auf FreeCAD 1.1.4 und 26.3.0 (Windows) geprueft; 13b (Job, Stock, Werkzeugcontroller, 6 Tools) am 2026-12-10 umgesetzt und auf 1.1.4 und 26.3.0 geprueft; 13c Teil 1 (Operationen Profile/Pocket/Face/Drilling) am 2026-12-10 umgesetzt und geprueft; 13c Teil 2 (Engrave, Dressups) am 2026-12-11 umgesetzt und geprueft; 13d (Check, G-Code-Export, Analyse) am 2026-12-11 umgesetzt und geprueft; 13c erweitert (Helix, Adaptive inkl. Profiling, Slot, V-Carve, Deburr, Gewinde, Boundary, Werkzeug aendern); 13e (CA1-CA3 gruen); danach 13f-13l (verifizierte Posts je Version, Aufspannungen/Fixtures, Linux/WSL2-Nachweis, 3D-Oberflaeche `surface`, `cam_edit_dressup`, Setups je Job) am 2026-12-11 umgesetzt und geprueft (213 Tools mit `all,cam`). Gesamtlaeufe am 2026-12-11 (Stand 539899f): `--stage12-only` 1.1.4 50/50 (48 im Gesamtlauf, 2 einzeln), nativ 109/109 auf 1.1.4 und 26.3.0, Linux-CAM-Gates auf beiden Runtimes gruen; Stage 12 auf 26.3.0 nicht neu gelaufen (zuletzt mit Release 1.2.x). Nicht umgesetzt: Waterline (braucht opencamlib), Tapping, Simulation, echte Maschine (C33).

## Wartungsplan W (2026-11-10)

Anlass: Update-Pruefung am 2026-11-10. Reihenfolge W1 -> W2 -> 12b -> 12c -> 12d,
danach W3-W5 nur auf eigenen Auftrag. Fortschritt in `memory.md`, Kurzstatus in
der README-Checkliste. Jeder Schritt einzeln abschliessen und dokumentieren.

- **W1 MCP-SDK absichern:** `mcp[cli]` auf `>=1.30.0,<2` begrenzen (SDK 2.x entfernt
  `mcp.server.fastmcp`; ungebundene Neuinstallation wuerde den Server brechen).
  Abnahme: venv auf 1.30.0, Hosttests, `mcp_smoke` (Toolzahl/Schemas) und
  `--stage12-only` gegen eigene GUI bestehen; Version in memory/README nachgetragen.
- **W2 FreeCAD 1.1.4 als Referenzlaufzeit:** 1.1.4 enthaelt FCStd-Sicherheitsfixes.
  Native Suite und alle MCP-Gates (inkl. Draft/Mesh/Austausch 11a-11c) auf 1.1.4
  doppelt; erst danach Capabilities/`tested_versions` um 1.1.4 erweitern.
  Entscheidung festhalten, ob 1.1.1 weiter zugesagt wird (Default: nur noch
  1.1.4 zusagen, 1.1.1 als "frueher geprueft" ausweisen).
- **W3 MCP-SDK 2.x Migration (erledigt 2026-11-19, mcp 2.3.0):** `MCPServer`, Konstruktor-Keywords, Image+Text-
  Ergebnisse, sync-Handler im Worker-Thread vs. GUI-Executor, Harness auf
  snake_case, Server-`version`. Abnahme: alle Gates wie W1 auf 2.x.
- **W4 FreeCAD 26.3:** nach finalem Release Kompatibilitaetsaudit; keine
  Zusage vor bestandenen Gates.
- **W5 Toolumfang (erledigt 2026-11-19, opt-in `FREECAD_MCP_TOOLSETS`):** Gruppierung/optionale Toolsets fuer 194 Tools pruefen;
  API-Aenderung nur mit dokumentierter Migration.

## Ziel und Grenzen

Ein nachvollziehbarer, getesteter MCP-Server fuer FreeCAD 1.1 unter Windows,
mit dem ein Assistent die vereinbarten CAD-Aufgaben ausschliesslich ueber
strukturierte Werkzeuge ausfuehren kann. Benutzer und Assistent muessen fuer
diese Aufgaben weder Python schreiben noch `execute_python` verwenden.
Intern bleiben Python, FreeCAD-APIs und Python-Testprogramme erlaubt.

Vollstaendig bedeutet: alle in Stufe 1 vereinbarten Funktionen und Varianten
sind implementiert und abgenommen. Es bedeutet nicht, dass beliebige
Drittanbieter-Workbenches oder jede zukuenftige FreeCAD-Version abgedeckt sind.

- Kernumfang: Dokumente, Eigenschaften, Spreadsheet, Sketcher, PartDesign,
  Part, Geometrieauswahl, Analyse, Assembly, TechDraw, Draft, Mesh und Austausch.
- CAM (Stufe 13, nur Fraesen 2.5D) hat der Benutzer am 2026-12-10 aktiviert (opt-in Toolset `cam`, noch nicht begonnen). BIM (Stufe 14) und FEM (Stufe 15, nur linear-statisch)
  hat der Benutzer am 2026-12-02 ausdruecklich aktiviert; sie sind opt-in Toolsets (`bim`, `fem`) und nicht Teil des Default-Umfangs.
- Keine fertigungstechnischen Sicherheits- oder Festigkeitszusagen allein
  aufgrund gueltiger CAD-Geometrie.
- Bestehende 82 Werkzeuge sind Ausgangsbasis, kein Nachweis voller Abdeckung.

## Arbeitsweise pro Chat

1. `AGENTS.md` und `memory.md` lesen. Aktuellen Arbeitsstand und
   die vom Benutzer angeforderte Stufe feststellen.
   Offene Pull Requests/Issues pruefen (siehe Regel oben) und dem Benutzer melden.
2. Nur die naechste lokale Implementierungsstelle und ihre Tests untersuchen.
   Historische Testberichte nicht als aktuellen Lauf ausgeben.
3. Aufgaben und Abnahmekriterien der Stufe konkretisieren. Bei zu grossem
   Umfang feste Teilstufen bilden und diese in `memory.md` festhalten.
4. Kleine, pruefbare Aenderungen implementieren und unmittelbar gezielt testen.
   Bestehende API-Konventionen und Tests weiterverwenden.
5. Betroffene Vertraege, Dokumentation und Abdeckungsmatrix aktualisieren.
6. Abschluss oder Teilfortschritt in `memory.md` dokumentieren und abgeschlossene
   Schritte als neuen datierten Eintrag oben in `CHANGELOG.md` ergaenzen. Nicht ohne
   Auftrag mit der naechsten Stufe beginnen.

Ein Chat ist eine Arbeitsgrenze, keine Zusage, eine beliebig grosse Stufe in
einem Durchlauf fertigzustellen. Bei Unterbrechung bleibt die Stufe offen und
wird im naechsten Chat an einem konkreten Einstiegspunkt fortgesetzt.

## Gemeinsame Architekturregeln

- Alle Operationen nutzen explizit aufloesbare Dokument- und Objektreferenzen.
  Bestehende optionale Defaults nur mit dokumentierter Migration aendern.
- MCP-Schemas beschreiben Einheiten, Koordinatensysteme, Pflichtfelder,
  unterstuetzte Varianten und moegliche Fehler.
- Ergebnisse liefern gezielte Daten statt unbeschraenkter Eigenschaftslisten:
  betroffene Objekte, Warnungen, Referenzen und strukturierte Fehlerursachen.
- FreeCAD-Zugriffe erfolgen ueber den GUI-Executor. Keine Hintergrundthreads
  fuer ungesicherte direkte Dokument- oder Geometriezugriffe.
- Eigenschaften werden typisiert und nach Schreibbarkeit validiert.
  Keine generische Codeausfuehrung, `eval` oder beliebige Methodenaufrufe als
  Ersatz fuer fehlende MCP-Funktionen.
- Stapelauftraege enthalten nur erlaubte Operationen und Ergebnisreferenzen,
  keine Skriptsprache. Atomaritaet und Teilfehlerverhalten sind explizit.
- Geometrietreffer werden auf Eindeutigkeit und Aktualitaet geprueft.
  Nach Topologieaenderungen keine stillschweigende Neuzuordnung.
- Abbruch langer Berechnungen nur zusagen, wenn technisch moeglich.
  Wiederholte Aufrufe duerfen nach einem Timeout nicht blind dupliziert werden.
- Fehler duerfen keine unerkannten Teilmodelle hinterlassen. Transaktions-
  grenzen fuer Dokumente, Dateien und Stapeloperationen getrennt festlegen.
- Modellieraufgaben muessen auch ueber den echten MCP-Transport testbar sein.
  Interne Python-Tests sind erlaubt; die Abnahme-Workflows verwenden keine
  freie Codeausfuehrung als CAD-Ausweg.

## Stufe 1: Abdeckungsmatrix und Abnahmevertrag

Ziel: Aus dem Gesamtwunsch einen begrenzten, nachpruefbaren Umfang machen.

- Tatsaechlich registrierte Tools und Addon-Operationen inventarisieren.
- Pro Funktion Varianten, Parameter, lesende/aendernde Operationen,
  FreeCAD-Version, vorhandene Tests und fehlende Anteile erfassen.
- Status unterscheiden: vorhanden, teilweise, fehlt, getestet, ausgeschlossen.
- Primaere Referenzaufgaben definieren: Gehaeuse, Wellen-/Flanschbauteil,
  Schraubstock, Gelenkbaugruppe und technische Zeichnung.
- Fuer jede Aufgabe messbare Kriterien festlegen, einschliesslich Bearbeiten,
  Fehlerfaellen, Speichern, erneutem Oeffnen und Export.
- Die folgenden Stufen gegen die Matrix pruefen und bei Bedarf begruendet
  unterteilen, ohne ausgeschlossene Bereiche eigenmaechtig aufzunehmen.

Lieferumfang: `docs/archive/COVERAGE.md` und `docs/archive/ACCEPTANCE.md`; diese beiden Dateien
werden erst in Stufe 1 angelegt. Noch keine funktionale Servererweiterung.
Abnahme: Jede vereinbarte Funktion hat Status, Zielstufe und Pruefkriterium;
offene Entscheidungen und Ausschluesse sind sichtbar. Umfang dem Benutzer
zur Bestaetigung vor Stufe 2 vorlegen.

## Stufe 2: Einheitliche MCP-Vertraege und Infrastruktur

- Faehigkeiten und Versionsmerkmale abfragen; Schemas und Fehler vereinheitlichen.
- Dokument-/Objektreferenzen, Einheiten und Koordinatensysteme definieren.
- Transaktionen, Vorschau riskanter Aenderungen und Rollback konsistent machen.
- Begrenzte Stapelaufrufe mit Ergebnisreferenzen und klaren Fehlerregeln.
- Rueckwaertskompatibilitaet oder ausdrueckliche Migrationsregeln festhalten.

Abnahme: Schema-/Transporttests sowie Stapelerfolg, ungueltige Eingaben,
Teilfehler und Rollback mit mindestens zwei Dokumenten pruefen.

## Stufe 3: Dokumente, Eigenschaften und Parameter bearbeiten

- Dokumente aktivieren und inspizieren; Bodies, Gruppen und Tips verwalten.
- Eigenschaften mit Typ, Einheit, Schreibbarkeit und Auswahlwerten lesen/setzen.
- Expressions, Spreadsheet-Zellen, Aliase und Abhaengigkeiten verwalten.
- Umbenennen, Kopieren, Links, Gruppieren und sichere Loeschvorgaenge.
- Folgefeatures und Auswirkungen einer geplanten Aenderung ermitteln.

Abnahme: Bestehendes parametrisches Teil ausschliesslich per MCP aendern,
recompute, Undo/Redo, speichern und erneut oeffnen. Schreibgeschuetzte
Eigenschaften, fehlerhafte Referenzen und zyklische Expressions testen.

## Stufe 4: Geometrieauswahl, Messung und visuelle Rueckmeldung

- Flaechen/Kanten/Punkte strukturiert auflisten und nach Geometrie filtern.
- Auswahl nach Lage, Normalenrichtung, Form, Radius und Groesse kombinieren.
- Treffer markieren und Screenshots mit gezielten Ansichten liefern.
- Mehrdeutigkeit und veraltete Referenzen erkennen.
- Abstaende, Winkel, Schnittmengen und vereinbarte Kollisionspruefungen.

Abnahme: Auswahl ohne fest codierte Kantennummern; mehrdeutige Treffer und
Topologieaenderungen werden nachvollziehbar behandelt. Messwerte mit
analytisch bekannten Beispielen vergleichen.

## Stufe 5: Sketcher vervollstaendigen

- Geometrie und Constraints anlegen, inspizieren, aendern und entfernen.
- Vereinbarte Constraint-Varianten, Referenzmasse und treibende Masse.
- Externe Geometrie, Befestigung und Skizzen-Koordinatensysteme.
- Trimmen, Verlaengern, Verrunden und weitere vereinbarte Zeichenoperationen.
- Freiheitsgrade, Konflikte und redundante Constraints diagnostizieren.

Abnahme: Profile von Gehaeuse und Flansch per MCP vollstaendig bestimmen und
nachtraeglich aendern; Konfliktfaelle liefern verwertbare Diagnose und Rollback.

## Stufe 6: PartDesign vervollstaendigen

- Bezugsebenen, -achsen und -punkte sowie Attachment-Verwaltung.
- Pad/Pocket-Endbedingungen und beidseitige Varianten laut Matrix.
- Revolution, Groove, Loft/Pipe und deren vereinbarte Optionen.
- Bohrungen, Kantenfeatures, Thickness, Draft, Muster und Mehrfachtransformationen.
- Profile und Featureparameter nachtraeglich aendern; Tip/Abhaengigkeiten sichern.

Abnahme: Gehaeuse und Wellen-/Flanschbauteil mit nachvollziehbarem Featurebaum
erstellen und bearbeiten; gueltige Volumen und erwartete Masse pruefen.

## Stufe 7: Part und Flaechenmodellierung

- Part-Extrusion/-Revolution, Loft/Sweep fuer Volumen und Flaechen.
- Draehte, Flaechen, Schalen und Volumen bilden bzw. umwandeln.
- Boolesche Operationen, Schnitte, Aufteilungen und Offsets.
- Validierung, Formreparatur und Verfeinerung mit klaren Grenzen.

Abnahme: Flaechenmodell schliessen, Boolesche Bauteile bearbeiten und Ergebnisse
pruefen; ungueltige bzw. nicht reparierbare Eingaben kontrolliert behandeln.

## Stufe 8: Auftraege und mechanischer Gesamtworkflow

- Lange Operationen als Auftraege starten, Status/Fortschritt/Ergebnis abrufen.
- Timeout-, Wiederverbindungs-, Wiederholungs- und Abbruchverhalten festlegen.
- Dokumentuebersichten begrenzen; Stapelaufgaben und Bildrueckmeldung optimieren.
- Gehaeuse, Flansch und Schraubstock durchgaengig ueber MCP erstellen,
  bearbeiten, pruefen und exportieren.

Abnahme: Mechanischer Kern ohne `execute_python`-Ausweichweg. Reproduzierbare
MCP-Workflows samt Negativtests und Zeitueberschreitungsfaellen.
Bestehendes Python-Modellskript allein zaehlt nicht als diese Abnahme.

## Stufe 9: Assembly

- Komponenten einfuegen/verknuepfen, fixieren und positionieren.
- Vereinbarte Gelenke, Freiheitsgrade und Gelenkparameter verwalten.
- Bewegungszustaende pruefen, Kollisionen und unloesbare Baugruppen melden.
- Dokumentuebergreifende Referenzen und Baugruppenstruktur erhalten.

Abnahme: Schraubstock oder Gelenkbaugruppe per MCP zusammensetzen und bewegen;
Speichern/Wiederherstellen erhaelt Gelenke und Platzierungen.

## Stufe 10: TechDraw

- Seiten und Vorlagen, Ansichten, Projektionen, Schnitte und Details.
- Masse, Beschriftungen und Layout gezielt erstellen und bearbeiten.
- Modellbezug aktualisieren und PDF/SVG ausgeben.

Abnahme: Technische Zeichnung eines Referenzbauteils mit mehreren Ansichten,
Schnitt und Massen; nach Modellaenderung pruefen und visuell kontrollieren.

## Stufe 11: Draft, Mesh und erweiterter Austausch

- Vereinbarte Draft-Elemente, Arrays und Beschriftungen.
- Netze inspizieren, reparieren und konvertieren, jeweils mit Ergebnisdiagnose.
- In Stufe 1 festgelegte Formate/Optionen, Einheiten und Metadaten erhalten.
- Baugruppenstruktur und Farben beim Austausch pruefen, soweit unterstuetzt.

Abnahme: Format-Roundtrips mit Geometrie-, Einheiten- und Strukturvergleich;
unzulaessige Konvertierungen und Informationsverluste explizit melden.

## Stufe 12: Gesamtabnahme und normaler Betriebsmodus

- Alle vereinbarten Matrixeintraege und Referenzaufgaben abnehmen.
- Dokumentation, Installation/Update und MCP-Neustart nachvollziehbar pruefen.
- Versionen und verbleibende Grenzen klar ausweisen; keine ungeprueften Zusagen.
- Freie Python-Ausfuehrung im normalen Modus deaktivieren; ein etwaiger
  Entwicklermodus muss ausdruecklich aktiviert und dokumentiert sein.
- Sicherstellen, dass freier Code auch nicht ueber andere RPC-Pfade erreichbar
  ist, wenn der normale Modus dies ausschliesst; keine Sandbox behaupten.

Abnahme: Alle Referenzaufgaben bestehen mit deaktivierter freier Codeausfuehrung
ueber den echten MCP-Transport. Ausgeschlossene Bereiche bleiben sichtbar.

## Optionale Stufe 13: CAM

Nur nach eigenem Auftrag: Aufspannungen, Werkzeuge, vereinbarte Operationen,
Werkzeugwege, Simulation und Postprozessoren. Ausgabe nicht ungeprueft als
maschinensicher bezeichnen; Abnahmekriterien vor Implementierung festlegen.
Status: am 2026-12-10 aktiviert (nur Fraesen 2.5D, opt-in `cam`); Plan, Matrix und Abnahme in `docs/CAM.md`, noch keine Umsetzung.

## Optionale Stufe 14: BIM/Arch

Nur nach eigenem Auftrag: Bauelemente, Gebaeudestruktur, Parameter, IFC und
vereinbarte Auswertungen. Abnahmekriterien und IFC-Roundtrips vorher festlegen.
Status: am 2026-12-02 aktiviert, Kern 14a-14e geprueft (siehe `docs/BIM.md`).

## Optionale Stufe 15: FEM

Nur nach eigenem Auftrag, linear-statisch mit CalculiX und Gmsh (opt-in Toolset `fem`).
Status: am 2026-12-02 aktiviert, 15a-15e geprueft (siehe `docs/FEM.md`). Ergebnisse sind Solver-Beobachtungen,
keine Festigkeitsfreigabe.

## Pruef- und Uebergaberegeln

- Je Aenderung zuerst der billigste aussagekraeftige Test, danach relevante
  Integration und MCP-End-to-End-Pruefung. Kein Ersatz durch reine Toolzaehlung.
- Live-Tests in eigenen Dokumenten und moeglichst isolierter FreeCAD-Instanz.
  Vorherige Benutzerdateien und nicht gespeicherte Dokumente nicht veraendern.
- Schematests: Werkzeugregistrierung, Pflichtfelder, Argumentweitergabe,
  Serialisierung, Fehler und kompatible Aufrufer.
- CAD-Tests: erwartete Geometrie/Masse, Zustand, Bearbeitung, Undo/Redo,
  Rollback, Datei-Roundtrip und erforderlichenfalls visuelle Kontrolle.
- Nicht ausfuehrbare Tests samt Grund als offen dokumentieren. Kein automatischer
  Stufenabschluss, nur weil Code geschrieben wurde.
- `memory.md` am Ende aktualisieren: Datum, Status, Aenderungen, betroffene
  Dateien, Testbefehle/Ergebnisse, offene Punkte, Laufzeit/Installation,
  verbleibende Dokumente und konkreter Startauftrag fuer den naechsten Chat.
- `CHANGELOG.md` je abgeschlossenem Schritt ergaenzen (neueste oben, Datum,
  Neu/Geaendert/Behoben/Tests/Doku, Migrationen markiert, Commit/Tag sobald bekannt).
  Nur gepruefte Aenderungen; Commit/Push/Tag weiterhin nur auf Benutzerauftrag.
- API-Aenderungen und geaenderte Entscheidungen samt Begruendung festhalten.
  Alte Arbeit nicht erneut implementieren; alte Testzahlen nicht fortschreiben.
