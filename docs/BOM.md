# Eigenschaften und Stueckliste (BOM): Vorschlag und Abnahmevertrag

Stand: 2026-12-05. **Status: Vorschlag. Nicht aktiviert, nichts umgesetzt, keine Gates gelaufen.**
Umfang und die Entscheidungen im Abschnitt "Zur Bestaetigung" muss der Benutzer bestaetigen, bevor Arbeit beginnt
(analog BIM/FEM). Ziel-Release: 1.3.0 (nur auf Auftrag).
Grundlage: [AGENTS.md](../AGENTS.md), [COVERAGE.md](COVERAGE.md), [ACCEPTANCE.md](ACCEPTANCE.md),
[CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Anlass und Herkunft

Pull Request 3 von `calebcsimmons` ("Add custom property creation and Assembly BOM CSV tools",
Branch `feat/add-properties-and-bom-tools`, Stand 2026-12-04) schlaegt vor:
`add_properties` (typisierte benutzerdefinierte Properties), `assembly_create_bom` (nativ
`Assembly::BomObject`) und `assembly_export_bom` (CSV). Der Benutzer hat dem Autor am 2026-12-05 geantwortet und wartet
auf Rueckmeldung. **Wird der Beitrag uebernommen, bleibt die Urheberschaft erhalten** (Calebs Commits oder
`Co-Authored-By`, Erwaehnung im CHANGELOG und Release-Text).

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
| M01 | `add_properties`: typisierte Properties anlegen (string/bool/integer/float/enumeration), Gruppe, Doku, Auswahlwerte | W | PR 3 | fehlt (im PR vorhanden, ungeprueft) | M1 | Default |
| M02 | `remove_properties`: dynamische Properties entfernen (nur eigene, nicht verwaltete) | W | neu | fehlt | M1 | Default |
| M03 | Property-Satz "Beschaffung" in einem Aufruf (PartNumber, Manufacturer, Description, Material, Supplier, SupplierURL, UnitCost, Currency, DatasheetURL, ProcurementStatus) | W | neu | fehlt | M1 | Default (Option an M01) |
| M04 | `assembly_create_bom`: natives `Assembly::BomObject`, Spalten, optional unter BomGroup der Baugruppe | W | PR 3 | fehlt (im PR vorhanden, ungeprueft) | M2 | Default (Assembly) |
| M05 | `assembly_get_bom`: Zeilen strukturiert zurueckgeben (ohne Datei), Seitenbegrenzung | R | neu | fehlt | M2 | Default (Assembly) |
| M06 | `assembly_export_bom`: CSV; neu Trennzeichen (`,` `;` `\t`) und Encoding (utf-8, utf-8-sig), Ueberschreibschutz, atomar | F | PR 3 + neu | fehlt | M2 | Default (Assembly) |
| M07 | BOM-Pruefung: fehlende/doppelte Teilenummer, Menge 0, fehlendes Material, Teile ohne Eintrag | R | neu | fehlt | M3 | opt-in `procurement` |
| M08 | BOM in ein Spreadsheet-Objekt schreiben (parametrisch, vorhandene Spreadsheet-Werkzeuge) | W | neu | fehlt | M3 | opt-in `procurement` |
| M09 | Summen: Gesamtmasse (Dichte x Volumen), Kostensumme (Preis x Menge) je Baugruppe | R | neu | fehlt | M3 | opt-in `procurement` |
| M10 | XLSX/JSON-Ausgabe | F | neu | fehlt | M3 (JSON), M4 (XLSX, Abhaengigkeit pruefen) | opt-in `procurement` |
| M11 | Stueckliste/Positionsnummern auf der technischen Zeichnung (TechDraw) | W | neu | fehlt | M4 (eigene Abnahme) | TechDraw-Gruppe |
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

## Zur Bestaetigung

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
