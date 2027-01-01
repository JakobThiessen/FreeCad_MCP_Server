# Eigenschaften und Stueckliste (BOM): Vorschlag und Abnahmevertrag

[English](BOM.md) | **Deutsch**


Stand: 2026-12-08, Matrixstatus, Plan M11 und M4a 2026-12-15. **Status: M1 (Properties), M2 (Kern-BOM) und M3 (Pruefung, Summen, Spreadsheet, JSON; opt-in `procurement`) auf FreeCAD 1.1.4 umgesetzt und geprueft (Windows).**
Offen: Lauf auf 26.3.0 und Linux, Gesamtlauf `--stage12-only` auf dem Endstand (siehe "Nachweis und offene Punkte"), Release 1.3.0 nur auf Auftrag.
M4 (XLSX, TechDraw-Stueckliste M11) ist nicht umgesetzt. **Plan fuer M11 (Teilstufen M4a-M4c) am 2026-12-15 vorgelegt; D1-D5 wie vorgeschlagen bestaetigt; M4a (Tabelle), M4b (Positionsnummern) und M4c (Bildkontrolle, Linux) am 2026-12-15 umgesetzt und geprueft; `--stage12-only` bewusst zurueckgestellt (Gesamtlauf erst am Ende)**, siehe "M4: TechDraw-Stueckliste (M11)".
Der Benutzer hat die Umsetzung am 2026-12-08 beauftragt (Nachbau von PR 3 mit den Vorschlaegen E1/E5 unten als Standard).
Grundlage: [AGENTS.md](../AGENTS.de.md), [COVERAGE.md](archive/COVERAGE.md), [ACCEPTANCE.md](archive/ACCEPTANCE.md),
[CONTRACTS.de.md](CONTRACTS.de.md), [memory.md](../memory.de.md).

## Anlass und Herkunft

Pull Request 3 von `calebcsimmons` ("Add custom property creation and Assembly BOM CSV tools",
Branch `feat/add-properties-and-bom-tools`, Stand 2026-12-04) schlaegt vor:
`add_properties` (typisierte benutzerdefinierte Properties), `assembly_create_bom` (nativ
`Assembly::BomObject`) und `assembly_export_bom` (CSV). Der Benutzer hat dem Autor am 2026-12-05 geantwortet und wartet
auf Rueckmeldung. **Wird der Beitrag uebernommen, bleibt die Urheberschaft erhalten** (Calebs Commits oder
`Co-Authored-By`, Erwaehnung im CHANGELOG und Release-Text).

**Umsetzung (2026-12-08, E3):** Nachbau auf dem Branch des Maintainers statt Uebernahme der PR-Commits (PR 3 ist nach Stufe 14/15 konfliktbehaftet).
Calebs Idee, Eingabepruefung und die Struktur von `add_properties`, `create_bom` und `export_bom` sind uebernommen und angepasst; Erwaehnung in CHANGELOG,
CONTRACTS, README und Release-Text. Den PR schliesst, kommentiert oder mergt nur der Benutzer.

Bewertung des PR-Codes (2026-12-05, nur gelesen): Konventionen eingehalten, strenge Eingabepruefung, atomarer CSV-Schreibvorgang,
kein freies Python. Nicht mergebar in der vorliegenden Form wegen: Bridge-API-Anhebung 0.11.0 auf 0.12.0 ohne Not
(neue Tools haben die API bisher nicht angehoben), Versionskollision, fehlende native Tests/MCP-Gate/Doku, kein Nachweis
auf FreeCAD 26.3, `export_bom` ohne Transaktionspruefung.

## Leseregeln und Grenzen

- Plattform wie der Kern: FreeCAD 1.1.4 (Referenz) und 26.3.0, Windows und Linux (WSL2), echter MCP-stdio-Transport,
  `raw_python` aus. `execute_python` zaehlt nicht als Abnahme.
- Statuswerte wie in COVERAGE: `vorhanden`, `teilweise`, `fehlt`, `getestet`, `ausgeschlossen`.
  Kennzeichen: R = lesen, W = Dokument aendern, F = Datei-I/O.
- Auswertungen (Masse, Kosten) sind **Rechnung auf Modelldaten**, keine Zusage zu Festigkeit, Fertigung oder
  Preis. Kosten/Zeitplanung sind in BIM ausgeschlossen (BIM.md); dieser Vorschlag gilt nur fuer mechanische Baugruppen.
- Keine neue Python-Abhaengigkeit im Default. XLSX nur, wenn eine Bibliothek sauber gebuendelt oder optional ist.

## Matrix

| ID | Funktion | Kz. | Herkunft | Status | Zielstufe | Toolset |
|---|---|---|---|---|---|---|
| M01 | `add_properties`: typisierte Properties anlegen (string/bool/integer/float/enumeration), Gruppe, Doku, Auswahlwerte | W | PR 3 | getestet (1.1.4, 26.3.0) | M1 | Default |
| M02 | `remove_properties`: dynamische Properties entfernen (nur eigene, nicht verwaltete) | W | neu | getestet (1.1.4, 26.3.0) | M1 | Default |
| M03 | Property-Satz "Beschaffung" in einem Aufruf (PartNumber, Manufacturer, Description, Material, Supplier, SupplierURL, UnitCost, Currency, DatasheetURL, ProcurementStatus) | W | neu | getestet (`preset="procurement"`) | M1 | Default (Option an M01) |
| M04 | `assembly_create_bom`: natives `Assembly::BomObject`, Spalten, optional unter BomGroup der Baugruppe | W | PR 3 | getestet (1.1.4, 26.3.0) | M2 | Default (Assembly) |
| M05 | `assembly_get_bom`: Zeilen strukturiert zurueckgeben (ohne Datei), Seitenbegrenzung | R | neu | getestet (1.1.4, 26.3.0) | M2 | Default (Assembly) |
| M06 | `assembly_export_bom`: CSV; neu Trennzeichen (`,` `;` `\t`) und Encoding (utf-8, utf-8-sig), Ueberschreibschutz, atomar | F | PR 3 + neu | getestet (1.1.4, 26.3.0) | M2 | Default (Assembly) |
| M07 | BOM-Pruefung: fehlende/doppelte Teilenummer, Menge 0, fehlendes Material, Teile ohne Eintrag | R | neu | getestet (`procurement_check_bom`) | M3 | opt-in `procurement` |
| M08 | BOM in ein Spreadsheet-Objekt schreiben (parametrisch, vorhandene Spreadsheet-Werkzeuge) | W | neu | getestet (`procurement_bom_to_spreadsheet`) | M3 | opt-in `procurement` |
| M09 | Summen: Gesamtmasse (Dichte x Volumen), Kostensumme (Preis x Menge) je Baugruppe | R | neu | teilweise (Kosten/numerische Spalten; keine Dichte x Volumen) | M3 | opt-in `procurement` |
| M10 | XLSX/JSON-Ausgabe | F | neu | getestet (1.1.4, 26.3.0; XLSX ueber Standardbibliothek, keine Abhaengigkeit) | M3 (JSON), 2026-12-16 (XLSX) | opt-in `procurement` |
| M11 | Stueckliste/Positionsnummern auf der technischen Zeichnung (TechDraw) | W | neu | getestet (M4a-M4c, 1.1.4/26.3.0 Windows und Linux; Stage-12-Gesamtlauf zurueckgestellt) | M4a-M4c | Default (TechDraw) |
| M12 | Zuschnittlisten, Verbindungselemente-Kataloge | - | Idee | ausgeschlossen (Nische) | - | - |

Teilstufen: **M1** Properties (M01-M03), **M2** Kern-BOM (M04-M06), **M3** Auswertung und Pruefung (M07-M10 ohne XLSX),
**M4** XLSX und TechDraw (M10 XLSX, M11). M1 und M2 sind das Ziel fuer 1.3.0; M3/M4 nur nach eigener Entscheidung.

## Abnahmekriterien (je Teilstufe)

Fuer jede Teilstufe gilt: Host-Tests (Vertrag, Weiterleitung, Toolzahl), native Tests in eigener GUI, MCP-Gate ueber den
echten Transport, Lauf auf FreeCAD 1.1.4 **und** 26.3.0, danach `--stage12-only` ohne Regression, Doku (COVERAGE,
CONTRACTS, README, CHANGELOG, memory).

**M1 (Properties):**
1. Anlegen von je einem Property jedes Typs; Werte danach ueber `set_properties` setzbar und lesbar (Rundlauf).
2. Fehlerfaelle: vorhandener Name, verwalteter Name, ungueltiger Name, Doppelnamen im Aufruf, leere/doppelte Auswahlwerte,
   Gruppen-/Doku-Laenge; jeder Fehler hinterlaesst kein Teil-Ergebnis.
3. Atomaritaet: Fehler in Eintrag N macht Eintraege 1..N-1 rueckgaengig; `undo`/`redo` stellen Properties her bzw. entfernen sie
   (zu pruefen, nicht vorauszusetzen).
4. Speichern, Schliessen, erneutes Oeffnen: Properties, Typ, Gruppe, Auswahlwerte und Werte bleiben erhalten.
5. `remove_properties` entfernt nur dynamische Properties; verwaltete und eingebaute werden abgelehnt.

**M2 (Kern-BOM):**
1. Baugruppe mit mindestens 3 verschiedenen Teilen, davon eines mehrfach und eines in einer Unterbaugruppe: Mengen, Index und
   Namen stimmen mit der bekannten Konstruktion ueberein; `.`-Spalten (Auto-Fill) liefern die gesetzten Property-Werte.
2. `assembly_get_bom` und die CSV stimmen zeilenweise ueberein (Umlaute, Komma, Zeilenumbruch und Anfuehrungszeichen im Wert).
3. CSV: Trennzeichen und Encoding wie angefordert; Existierende Datei ohne `overwrite` bleibt unveraendert; Fehler waehrend des
   Schreibens hinterlaesst keine Teildatei; fremde offene Transaktion fuehrt zu `transaction_conflict`.
4. `assembly_export_bom` oeffnet keine Dokument-Transaktion (reine Datei-I/O); `create_bom` ist undo-/redo-faehig.
5. BOM ueberlebt Speichern und erneutes Oeffnen; Aenderung einer Property ist nach Neuberechnung in `get_bom` sichtbar.
6. Pfadregeln wie bei den anderen Exporten (absoluter Pfad, vorhandener Zielordner, Endung `.csv`).

**M3/M4:** Kriterien vor Beginn festlegen (siehe "Zur Bestaetigung" E4).

## Toolset-Entscheidung

- Die Default-Tools wachsen mit M1/M2 von 194 auf 199 (`add_properties`, `remove_properties`, `assembly_create_bom`,
  `assembly_get_bom`, `assembly_export_bom`); M03 ist Option an `add_properties`. Zahl und Vertragstests werden mit
  der Umsetzung festgelegt; bei der Uebernahme von PR 3 gaelte 197 als Zwischenstand.
- Maxime des Projekts: Opt-in nur fuer Werkzeuge mit zusaetzlicher Laufzeit (BIM: IfcOpenShell, FEM: ccx/Gmsh) oder
  eigenem Themenfeld. Properties und native Assembly-BOM brauchen nichts davon und gehoeren daher in den Default.
  Pruefungen, Summen und Tabellenformate (M07-M10) werden als opt-in `procurement` vorgeschlagen, damit der Default
  klein bleibt (viele Tools verschlechtern die Nutzung in MCP-Clients).
- Keine Anhebung der Bridge-API fuer M1/M2 (Praezedenz BIM/FEM). Paketversion 1.3.0 setzt der Maintainer beim Merge.

## Umsetzung und Abweichungen vom Vorschlag (2026-12-08)

- Umgesetzt: M01, M02, M03 (`preset="procurement"`), M04, M05, M06, M07 (`procurement_check_bom`), M08 (`procurement_bom_to_spreadsheet`), M09 teilweise (`procurement_summarize_bom`, Kosten/numerische Spalten,
  **keine Masse aus Dichte x Volumen**: die BOM kennt Namen, keine Objekte; Masse ueber eine numerische Spalte `.Mass`), M10 nur JSON (`assembly_export_bom(format=json)`). Nicht umgesetzt: M10 XLSX, M11 (TechDraw-Stueckliste:
  braucht eigene Abnahme, eine reine Textblock-Loesung waere keine echte Tabelle), M12 (ausgeschlossen). Zusaetzlich: `set_properties_bulk` (Sammelaufruf ueber mehrere Objekte) und der Fix fuer Unterbaugruppen.
- **Keine API-Anhebung**, Default 200 Tools (194 + 6), `core` 72; Toolset `procurement` opt-in (+3, `all,procurement` = 203).
- **Befund: die BOM ist ein Snapshot.** Nach einer Property-Aenderung bleibt sie auch nach `recompute_document` alt; erst `touch` plus Recompute des BOM-Objekts schreibt die Zellen neu.
  Das PR-`export_bom` (`document.recompute()`) haette deshalb veraltete Werte exportiert. Neu: `refresh` (Standard `true`) bei `get_bom`/`export_bom`.
- **Refresh ausserhalb des Undo-Verlaufs:** Als eigene Transaktion fuehrte ein Undo zu einer leeren BOM (nativ gemessen). Der Refresh ist abgeleitete Daten, aktualisiert nur dieses
  Objekt (`doc.recompute([bom])`) und braucht keine fremde offene Transaktion (`transaction_conflict`). Die frueher geplante Formulierung "export oeffnet keine Transaktion"
  gilt damit fuer beide Modi; `refresh=false` veraendert das Dokument gar nicht.
- **`get_bom` liest Zellen statt der TSV-Ausgabe** (`exportFile`): Die TSV-Datei quotet nicht; Werte mit Anfuehrungszeichen oder Zeilenumbruch gingen verloren. Folge: `rows` sind
  Texte/Zahlen, die Spalte Index ist Text, Quantity eine Zahl.
- **Zusatz gegenueber dem Vorschlag:** `refresh`, Paging, `delimiter`/`encoding` (E5: Komma bleibt Standard), `empty_bom`, Formel-Warnung fuer Zellen mit `=`, `+`, `@`.
- **Vorbestehender Fehler behoben:** `assembly_add_component` mit einer Baugruppe als Quelle schlug auf 1.1.4 fehl (`'Assembly.AssemblyLink' object has no attribute 'LinkTransform'`); die Zeile war nie getestet.
  Fix: `LinkTransform` nur setzen, wenn vorhanden; `Assembly::AssemblyLink` zaehlt als Komponente (`inspect_assembly`, `check_collisions`). In der BOM steht die Unterbaugruppe als eigene Zeile (Index 4) mit ihren Teilen (4.1).
- **Befunde fuer die Auswertung:** Fehlt einem Teil die Property ganz, schreibt FreeCAD einen lokalisierten Platzhalter ("N/A", deutsch "Keine Angaben") statt einer leeren Zelle; `check_bom` kennt beide und `missing_markers`.
  Die native BOM wertet Property-Text mit fuehrendem `=` als Formel aus. Ein an Ort und Stelle geleertes Spreadsheet bleibt nach Undo leer (wie die BOM), daher ersetzt `overwrite` das Objekt.

## Nachweis und offene Punkte (Stand 2026-12-08)

Geprueft auf FreeCAD 1.1.4, Windows (Endstand siehe `memory.md` und CHANGELOG): Host 90/90, native Suite 98/98 (+3: `test_m1_custom_properties_native`, `test_m2_assembly_bom_native`,
`test_m3_bom_procurement_bulk_json_native`), MCP-Gate `tests/live_bom.py` (echter stdio-Transport, Raw-Python aus, Toolsets default/`core`/`all,procurement`).
Zuordnung zu den Kriterien: M1.1-M1.5 und M2.1-M2.6 nativ und im Gate (Unterbaugruppe ueber `assembly_add_component`).
Offen: 26.3.0, Linux/WSL2, Release 1.3.0, PR-Antwort.

## M4: TechDraw-Stueckliste (M11) - Plan (2026-12-15, nur Doku, kein Code)

Ziel: Zu einer Baugruppe mit nativer BOM (`assembly_create_bom`) entsteht ueber MCP eine Zeichnung mit
**Stuecklistentabelle** und **Positionsnummern** (Balloons), deren Nummern der Spalte Index der BOM entsprechen.
Ergebnis ist eine dokumentierte Zeichnungsbeschriftung, keine Normpruefung (DIN EN ISO 7200/6433 wird nicht zugesagt).
XLSX (M10) gehoert nicht zu diesem Plan (siehe D3).

### Laufzeitprobe (2026-12-15, `freecadcmd` 1.1.4 headless, eigenes Wegwerfdokument, Benutzer-GUI unberuehrt)

- `Assembly::BomObject` ist von `Spreadsheet::Sheet` abgeleitet. `TechDraw::DrawViewSpreadsheet` (`Source`, `CellStart`, `CellEnd`,
  `TextSize`, `Font`, `LineWidth`, `TextColor`) erzeugt daraus eine native SVG-Tabelle auf der Seite (`Symbol` gefuellt, Umlaute und
  Anfuehrungszeichen erhalten, Status `Valid`). Damit ist die Tabelle parametrisch an die BOM gebunden: keine Textblock-Loesung noetig.
- `TechDraw::DrawViewBalloon`: `SourceView`, `Text`, `OriginX`/`OriginY` (`App::PropertyDistance`, Ankerpunkt), `X`/`Y` (Lage der Blase),
  `BubbleShape` (Circular, None, Triangle, Inspection, Hexagon, Square, Rectangle, Line), `EndType` (Filled arrow, Open arrow, Tick, Dot,
  Open circle, Fork, Filled triangle, None), `ShapeScale`, `KinkLength`. Headless anlegbar, Status `Valid`.
- `DrawViewPart.projectPoint(Vector)` bildet einen Modellpunkt in Ansichtskoordinaten ab (Box-Mitte (55, 5, 5) -> (55, 5, 0) bei Blick +Z).
  Damit laesst sich der Anker je Komponente berechnen. Massstab/Rotation sind in M4b geprueft (siehe "M4b umgesetzt").
- Speichern und erneutes Oeffnen erhalten Balloon-Text, `SourceView`, Anker und Tabellenquelle.
- **Befunde fuer den Vertrag:** Der Anker ist ein gespeicherter Wert und folgt Modellaenderungen nicht von selbst. Die BOM ist ein
  Snapshot (siehe oben), die Tabelle zeigt also nur nach BOM-Refresh neue Werte. Nicht geprueft: FreeCAD 26.3.0, Linux, GUI-Darstellung,
  PDF-Export, Ansicht einer Baugruppe mit Links als `Source`.

### Vorgeschlagene Tools (Default-Toolset, TechDraw-Gruppe; Zahl nach D1)

| Tool | Kz. | Inhalt |
|---|---|---|
| `techdraw_create_bom_table` | W | `doc_name`, `page_name`, `bom_name` (BomObject oder beliebiges Spreadsheet), `x`, `y` (Papier-mm), optional `cell_range` (Standard: belegter Bereich, Grenze 200 Zeilen x 26 Spalten), `text_size`, `line_width`, `refresh` (Standard `true`, Refresh wie `assembly_get_bom`), `name`. Ergebnis: Referenz, Zeilen/Spalten, Kopfzeile, Tabellengroesse in mm, Warnung bei Ueberlappung mit dem Schriftfeld/Papierrand. |
| `techdraw_create_balloons` | W | `doc_name`, `page_name`, `view_name`, `bom_name`, `items` (`"all"` oder Liste von Index-Werten), `level` (`top`/`detail`, siehe D2), `placement` (`auto` oder je Index `{x, y}`), optional `anchors` je Index (Override in Ansichts-mm), `shape`, `end_type`, `text_size`. Eine Transaktion. Ergebnis: Balloons mit Index, Komponente(n), Anker, Lage; Liste `not_in_view` (Komponente nicht Quelle der Ansicht) und `anchor_unverified` (Anker koennte verdeckt sein). |
| `techdraw_update_bom_annotations` | W | Refresh der BOM, Neuberechnung der Tabelle, Neu-Anker der per MCP erzeugten Balloons (Kennung als schreibgeschuetzte Property `MCPBomIndex`/`MCPBomSource`, wie bei Leadern); Blasenlage bleibt, ausser `relayout=true`. Meldet entfernte Indizes (Balloon verwaist, wird nicht stillschweigend geloescht) und neue Indizes ohne Balloon. |

Ergaenzungen an bestehenden Tools: `techdraw_inspect_page` listet Tabellen (Quelle, Bereich, Groesse) und Balloons (Text, Anker, Lage,
Quelle); `techdraw_set_layout` verschiebt auch Balloons/Tabellen (`view_name` = deren Name). Loeschen ueber `delete_object`. Keine
Bridge-API-Anhebung (wie BOM/CAM).

**Zuordnung Index -> Komponente:** ueber die Baugruppenstruktur, die die BOM erzeugt hat (gleiche Regeln wie `assembly_get_bom`, inkl.
Unterbaugruppe und mehrfacher Teile). Anker = projizierte Mitte der Boundingbox der ersten sichtbaren Instanz in globaler Lage; bei mehreren
Instanzen ein Balloon (Standard). Die Sichtbarkeit (verdeckt/sichtbar) wird nicht garantiert; dafuer gibt es den Override `anchors`.
**Auto-Layout:** Blasen auf einem Rahmen ausserhalb der projizierten Ansichtsbox, nach Winkel des Ankers sortiert, Mindestabstand
(Blasendurchmesser + 2 mm), nicht ausserhalb des Papiers; was nicht passt, kommt in `unplaced` statt still zu ueberlappen.

### Teilstufen

- **M4a Tabelle:** `techdraw_create_bom_table`, Inspektion/Layout fuer Tabellen, Refresh-Verhalten. Native Tests, Host-Vertrag.
- **M4b Positionsnummern:** `techdraw_create_balloons`, `techdraw_update_bom_annotations`, Anker mit Massstab und Rotation, Auto-Layout.
- **M4c Abnahme:** MCP-Gate `tests/live_bom_drawing.py` (echter stdio-Transport, Raw-Python aus), FreeCAD 1.1.4 und 26.3.0 Windows,
  Linux/WSL2, native Gesamtsuite, `--stage12-only` ohne Regression, Doku (COVERAGE, CONTRACTS, README EN/DE, CHANGELOG, memory).

### Abnahmekriterien M4 (Referenz: Baugruppe aus M2 mit 3 Teilen, eines doppelt, eine Unterbaugruppe)

1. **Tabelle = BOM:** Zellen der Tabelle (aus `Symbol`/Inspektion) stimmen zeilenweise mit `assembly_get_bom` ueberein, inkl. Umlaut,
   Komma, Anfuehrungszeichen; SVG- und PDF-Export der Seite enthalten Kopfzeile und alle Index-Werte.
2. **Positionsnummern:** genau ein Balloon je angefordertem Index; Text = Index; Anker liegt bei bekannten Platzierungen innerhalb
   0,5 mm (Papier) an der analytisch projizierten Komponentenmitte, auch bei Ansichtsmassstab 1:2 und Rotation 90 Grad; Blasen
   ueberlappen sich nicht und liegen auf dem Papier.
3. **Aenderungen:** Property-Aenderung (z. B. Description) erscheint nach `techdraw_update_bom_annotations` in der Tabelle; nach
   Verschieben einer Komponente und Update folgt der Anker (innerhalb 0,5 mm), die Blasenlage bleibt; entfernte Komponente -> Balloon
   als verwaist gemeldet, nicht geloescht.
4. **Fehler ohne Teilergebnis:** unbekannter Index, Ansicht ohne Bezug zur Baugruppe (`not_in_view`, kein Balloon), BOM einer anderen
   Baugruppe, leere BOM, Bereich ueber der Grenze, Seite ohne Vorlage, fremde offene Transaktion (`transaction_conflict`).
5. **Undo/Redo:** jedes erzeugende Tool ist ein Undo-Schritt; Redo stellt Tabelle bzw. alle Balloons vollstaendig wieder her.
6. **Datei-Roundtrip:** Speichern, Schliessen, Oeffnen erhaelt Tabelle, Balloons, Anker und MCP-Kennungen; Update danach funktioniert.
7. **Visuelle Kontrolle:** Screenshot/PNG der Seite in der GUI, Tabelle und Blasen lesbar (einmal je Laufzeit, Bild in `%TEMP%`).
8. **Plattform:** FreeCAD 1.1.4 und 26.3.0 (Windows), Linux/WSL2 mindestens 1.1.4; kein Rueckschritt in `--stage12-only`.

### Risiken

- Ansicht einer Baugruppe mit `App::Link`/`AssemblyLink` als Quelle: ob TechDraw sie in 1.1.4 und 26.3.0 projiziert, ist zuerst in M4a
  nativ zu pruefen; sonst Quelle = Teile der Baugruppe (bekannter Weg aus Stufe 10).
- Projektion laeuft asynchron (`_finish_projection`); Anker vor Projektionsende waeren falsch.
- Tabellenaussehen haengt von Schrift/Spaltenbreiten des Sheets ab (`columnWidths`); keine Zusage zur typografischen Normgestalt.
- 26.3.0 kann Property-Namen oder Enumerationen von `DrawViewBalloon` geaendert haben (erst Probe, dann Vertrag).

### Entscheidungen D1-D5 (vom Benutzer am 2026-12-15 mit "M4a starten" wie vorgeschlagen bestaetigt)

- **D1 Toolset:** drei neue Tools im Default (200 -> 203) oder in `procurement`? Vorschlag: Default, weil Zeichnung und BOM schon Default sind.
- **D2 Ebene:** Positionsnummern nur fuer oberste BOM-Ebene (`4`) oder auch Teile der Unterbaugruppe (`4.1`)? Vorschlag: `top` als
  Standard, `detail` als Option.
- **D3 XLSX (M10):** getrennt und spaeter (eigene Abhaengigkeit `openpyxl` noetig). Vorschlag: nicht Teil von M4.
- **D4 Mehrfachinstanzen:** ein Balloon je Index (Vorschlag) oder einer je Instanz?
- **D5 Reihenfolge der Freigabe:** M4a und M4b je einzeln abnehmen, M4c am Ende; Release erst nach M4c und nur auf Auftrag.

### M4a umgesetzt (2026-12-15)

- Neu: `techdraw_create_bom_table` (Default, Toolset `techdraw`; Default 200 -> 201, `all,procurement` 204, `all,bim` 224, `all,fem` 213, `all,cam` 214, alle Opt-in-Sets 252;
  `core` 72 unveraendert). `techdraw_inspect_page` liefert `tables`; `techdraw_set_layout` verschiebt Tabellen und erlaubt `scale`. Keine Bridge-API-Anhebung (0.11.0).
  Vertrag: [CONTRACTS.de.md](CONTRACTS.de.md) (TechDraw-Tabelle), Abdeckung I03f in [COVERAGE.md](archive/COVERAGE.md).
- **Abweichung vom Plan:** statt `text_size` allein bestimmt `row_height` (Standard 7 mm) den Massstab; `text_size` (Standard halbe Zeilenhoehe), `line_width`.
  Ueberlappung mit dem Papierrand ist ein Fehler (`layout_out_of_paper`) statt einer Warnung; Schriftfeld/Ansichten werden nicht geprueft (Warnung).
- **Befunde (FreeCAD 1.1.4, in 26.3.0 bestaetigt):** (1) TechDraw druckt Tabelleneinheiten als 96-dpi-Pixel: gedruckte Groesse = Einheiten x Scale x 25,4/96 mm
  (gemessen im GUI-SVG-Export; ohne Faktor waere jede Tabelle 3,78-mal zu gross gerechnet). (2) X/Y ist die Tabellenmitte (Export: 299,84 | 200,0 mm bei Soll 300 | 200).
  (3) Ein BOM-Refresh setzt Spaltenbreiten und Zeilenhoehen auf 100 x 30 Einheiten zurueck, daher keine Spaltenbreiten an der BOM; ein BOM-Standard mit 13 Spalten ist bei 7 mm
  Zeilenhoehe 303 mm breit (passt auf A3 quer, nicht auf A4) - weniger Spalten ueber `assembly_create_bom(columns=...)` oder `cell_range`.
  (4) Ein leeres Spreadsheet liefert keinen gueltigen Bereich (jetzt `empty_bom`). (5) Nach dem Oeffnen einer Datei braucht die Seite `techdraw_update_page`, bevor `inspect_page` die Ansichten akzeptiert (bestehendes Verhalten).
- Nachweis: Host 94/94; nativ `test_m4a_techdraw_bom_table_native` auf 1.1.4 und 26.3.0, native Gesamtsuite 110/110 auf 1.1.4 (26.3.0 nicht als Gesamtlauf);
  MCP-Gate `tests/live_bom_drawing.py` (echter stdio-Transport, Raw-Python aus) Exit 0 auf 1.1.4 und 26.3.0. Kriterien 1 (Tabelle = BOM, SVG/PDF-Export), 4 (Fehler ohne Teilergebnis, ausser
  fremder Transaktion nur nativ), 5 (Undo/Redo), 6 (Roundtrip) fuer die Tabelle erfuellt; 2/3 (Positionsnummern, Neu-Anker) gehoeren zu M4b; 7 (Bildkontrolle) und 8 (Linux, `--stage12-only`) zu M4c.

## Zur Bestaetigung (Stand des Vorschlags, E1/E3/E5 am 2026-12-08 durch den Auftrag entschieden)

- **E1:** M1 und M2 als Grundfunktion (Default-Toolset)? (Vorschlag: ja.)
- **E2:** `procurement` als opt-in Toolset fuer M3, spaeter? (Vorschlag: ja, nur auf eigenen Auftrag.)
- **E3:** Uebernahme von PR 3: durch Caleb ueberarbeitet oder durch den Maintainer auf eigenem Branch mit Erhalt der
  Urheberschaft? (Warten auf Antwort bis zur Entscheidung.)
- **E4:** Kriterien fuer M3/M4 (Masse aus Material/Dichte, Waehrung, XLSX-Abhaengigkeit, TechDraw-Stueckliste) erst festlegen,
  wenn M1/M2 abgenommen sind.
- **E5:** Standard-Trennzeichen der CSV: Komma (wie PR) oder `;` fuer deutsche Excel-Installationen? (Vorschlag: Komma als
  Default, `;` als Option.)

## Ablauf bei Freigabe

1. Offene Pull Requests/Issues erneut pruefen (AGENTS.md), PR 3 lesen.
2. Branch von `main`; Code von PR 3 uebernehmen oder rebasen (Autor erhalten), API-Anhebung und Paketversion des PR verwerfen.
3. M1, dann M2 mit Tests, Doku, Gates auf 1.1.4 und 26.3.0; `memory.md`/`CHANGELOG.md` je Teilstufe.
4. Release 1.3.0 erst nach vollem `--stage12-only` auf beiden Laufzeiten (Windows, Linux) und auf Auftrag.

### M4b umgesetzt (2026-12-15)

- **Tools** (Default-Toolset `techdraw`, Default jetzt 203 Tools): `techdraw_create_balloons(doc_name, page_name, view_name, bom_name, items=null, assembly_name=null, positions=null, anchors=null, shape="Circular", end_type="Dot", shape_scale=1, refresh=true, name="Balloon")`
  und `techdraw_update_bom_annotations(doc_name, page_name, bom_name, refresh=true, relayout=false)`. `techdraw_inspect_page` listet `balloons`; die Balloons tragen die schreibgeschuetzten
  Kennungen `MCPBomIndex/MCPBomName/MCPBomSource/MCPViewName/MCPAssembly`; ein verlorener Quellbezug (`SourceView`) liefert `drawing_reference_lost`.
- **Anker:** erste Komponente der BOM-Zeile (Zuordnung ueber das Label des gelinkten Objekts, D4 = ein Balloon je Index), Anker = projizierter Bounding-Box-Mittelpunkt (`Shape.BoundBox.Center` des Links) relativ zum
  projizierten `getGeometricCenter()` der Ansicht, abgelegt als `OriginX/OriginY` (ungedrehte, unskalierte Ansichts-mm, Y oben). Papierposition = Ansichtsmitte + R(Rotation) * Massstab * Origin;
  die Blase (`X/Y`) wird nur skaliert, nicht gedreht. Ueberschreibung je Index ueber `anchors` (globale mm). Nur oberste Ebene (D2); verschachtelte Zeilen (`3.1`) werden in `skipped_nested` gemeldet.
- **Layout:** Blasen auf einem Rahmen um die gezeichnete Geometrie, nach Ankerrichtung sortiert, Mindestabstand Durchmesser + 2 mm (Radius 6,28 mm bei `shape_scale` 1, konservativ), innerhalb des Papiers;
  `positions` (Papier-mm) je Index ueberschreibt. Nicht platzierbare: `unplaced` (`no_room`, `out_of_paper`); nicht zuordenbare Zeilen: `unmatched` (`component_not_found`, `ambiguous_name`, `no_shape`). Verdeckung/Ueberlappung mit anderen Zeichnungsobjekten wird nicht geprueft.
- **Update:** `techdraw_update_bom_annotations` aktualisiert BOM und Tabellen und fuehrt Anker und Index-Text der MCP-Balloons ueber den BOM-Namen nach; die Blasenposition bleibt (ausser `relayout=true`).
  Entfallene/uneindeutige Zeilen: `orphaned` (Balloon bleibt), Zeilen ohne Balloon: `rows_without_balloon`.
- **Befunde:** TechDraw 26.3.0 zeichnet Blasen als Bezierkurven mit ca. 8,7-9 mm Durchmesser (1.1.4: ca. 12,6 mm, Text "1"); die Ankerpunkte (Punkt-Enden) stimmen auf beiden Versionen auf unter 0,35 mm mit der analytischen Projektion ueberein.
  Nach dem BOM-Refresh wird die Baugruppe (Ansichtsquelle) beruehrt; sie wird jetzt direkt danach neu berechnet, sonst meldet die Seitenpruefung `geometry_not_ready`.
- **Nachweis:** nativ `test_m4b_techdraw_balloons_native` (Anker analytisch bei Massstab 1/0,5 und Rotation 0/90, Export-SVG Punkte/Blasen, Fehlerfaelle ohne Reste, fremde Transaktion, Undo/Redo, Update folgt dem Modell, umbenannte Zeile -> orphaned, veraltete Nummer -> renumbered,
  Speichern/Oeffnen, verlorener Quellbezug) auf 1.1.4 und 26.3.0 gruen; MCP-Gate `tests/live_bom_drawing.py` (`check_m4b`) auf beiden gruen; Host 95/95; native Gesamtsuite 111/111 auf 1.1.4.
- **Offen:** Mehrfachinstanzen je Index sind nicht umgesetzt.

### M4c Abnahme (2026-12-15)

- **Bildkontrolle (Kriterium 7):** A3-Zeichnung mit Front- und Isoansicht einer Baugruppe (Platte, 2 Schrauben, Scheibe), Positionsnummern und BOM-Tabelle, SVG-Export mit Headless-Edge gerendert und angesehen: Nummern 1-3 und Tabelle korrekt, Leader-Punkte auf den Bauteilen, alles im Papier. (Ein Qt-Offscreen-Render zeigte die Blasentexte als Quadrate: Fontartefakt des Renderers, das SVG enthaelt die Texte.)
- **Bekannte Grenzen:** liegen zwei Anker fast aufeinander (Scheibe und Platte in der Frontansicht), kreuzen sich die Leader und die Blasen stehen dicht; Leader koennen Geometrie kreuzen (keine Verdeckungspruefung). Abhilfe: `positions`/`anchors`.
- **Linux/WSL2 (Kriterium 8, Teil 1):** Ubuntu 24.04, Kopie ~/repo140; `live_bom_drawing.py` Exit 0 und native `test_m4*` (2 Tests) gruen auf 1.1.4 und 26.3.0.
- **Zurueckgestellt:** `--stage12-only` und weitere Gesamtlaeufe auf Benutzerentscheidung erst nach der Implementierung weiterer Funktionen; bis dahin nur Kurztests (Host, nativ M4, Gate, Zaehl-Gates).

### M11 Nachtrag: verschachtelte Ebenen (2026-12-15)

- `techdraw_create_balloons(..., level="top"|"detail")`: `detail` beschriftet zusaetzlich die Zeilen der Unterbaugruppen (`3.1`, `3.2.1`, ...). Anker = Bounding-Box-Mittelpunkt der Komponente in der Unterbaugruppe, in globale Koordinaten ueber die verketteten Link-Platzierungen (`_row_point`); `items` darf Indizes wie `"3.1"` nennen (bei `top` weiter `invalid_arguments`). `skipped_nested` ist bei `detail` leer.
- `techdraw_update_bom_annotations` fuehrt verschachtelte Balloons ueber den BOM-Namen auf Ebene "verschachtelt" nach (gleicher Name in zwei Unterbaugruppen = `ambiguous_name`, Balloon bleibt als `orphaned`); `rows_without_balloon` enthaelt verschachtelte Zeilen, sobald ein verschachtelter Balloon existiert.
- Grenze: Platzierung der Assembly selbst (`assembly.Placement`) wird nicht in die Kette einbezogen, wie schon bei den obersten Zeilen.
- Nachweis: nativ `test_m4b_techdraw_balloons_native` (Anker `3.1` analytisch bei Massstab 0,5 / Rotation 90, Update, Fehler) auf 1.1.4 und 26.3.0, Gate `live_bom_drawing.py` (Unterbaugruppe `Pack`) auf beiden, Host 51/51 in test_tool_contracts.
