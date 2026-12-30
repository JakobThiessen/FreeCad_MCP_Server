# CAM: Abdeckungsmatrix und Abnahmevertrag (Stufe 13)

Stand: 2026-12-11. **Status: Stufe 13 vom Benutzer aktiviert (2026-12-10); 13a-13l umgesetzt und geprueft (Windows, FreeCAD 1.1.4 und 26.3.0; Linux/WSL2: MCP-Gates). Seit 2026-12-21 zusaetzlich 13m Waterline (siehe unten). Seit 2026-12-30 zusaetzlich 13n Materialabtragssimulation (C33, `cam_check simulate=true`, siehe unten). Nicht umgesetzt: Tapping (fuer das Ziel GRBL ohne Wirkung, siehe 13m), echte Maschine. Release 1.4.0 vorbereitet. Die Abschnitte unten halten den jeweiligen Stand je Teilstufe fest; der Matrixstand steht im Nachweisstatus.**
Entscheidungen des Benutzers (2026-12-10): CAM wird aktiviert; Plan mit 13a als Start; **C2: Zielsteuerung GRBL**. Weitere Fragen siehe "Offene Entscheidungen" (C1, C3-C6).
Grundlage: [AGENTS.md](../AGENTS.md), [FEM.md](FEM.md) und [BIM.md](BIM.md) (Toolset-Muster), [CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Grenzen

- Plattform wie der Kern: FreeCAD 1.1.4 und 26.3.0 (Referenz je nach Ergebnis von 13a, siehe C1), Windows, GUI-Bridge, echter MCP-stdio-Transport.
  Kein `execute_python`, keine frei waehlbaren G-Code-Zeilen, keine Skripte.
- **Fraesen, 2.5D.** Ausgeschlossen bis auf Weiteres: Drehen, Laser/Plasma, 3D-Strategien (Surface, Waterline, Adaptive 3D), 4./5. Achse,
  Probing, freier Postprozessor-Code, eigene Postprozessor-Skripte, Maschinenanbindung (kein Senden an eine Steuerung).
  Adaptive (2.5D) und V-Carve sind Kandidaten fuer 13c, werden aber erst nach 13a entschieden (C3).
- **Keine Maschinensicherheit.** Erzeugter G-Code ist eine Beobachtung zum modellierten Job, kein freigegebenes Programm. Jede Antwort mit
  G-Code-Bezug traegt den Hinweis "Nicht maschinengeprueft, vor Einsatz Simulation und Kontrolle am Postprozessor-Ziel." Keine Kollisions-,
  Spannmittel- oder Werkzeugbruchzusage. Einheiten: mm, mm/min, 1/min.
- Wiederverwendung: Geometrieauswahl (`resolve_subelement`, `select_subelement`), Jobs (`start_batch_job`, `get_job`, `cancel_job`),
  Eigenschaften, Undo/Redo, Speichern, Export-/Temp-Regeln. Neue Werkzeuge nur fuer CAM-Semantik.
- Referenz zum Vergleich (nur gelesen, nicht uebernommen): `blwfish/freecad-mcp` hat 3 Dispatcher-Tools (`cam_operations`, `cam_tools`,
  `cam_tool_controllers`), nutzt daneben freies `execute_python` und nennt fuer CAM einen Weekly-Dev-Build (Path-API 1.1 -> 26.x inkompatibel).
  Das ist Fremdangabe aus der Doku und fuer uns **nicht verifiziert**; 13a prueft die Lage selbst.

## Risiken (vor der Probe nur Annahmen)

1. **Versionsstabilitaet der API:** ToolBit/ToolController-Bibliotheken wurden ab 1.0 umgebaut; moeglich, dass 1.1.4 und 26.3.0 unterschiedliche
   Wege brauchen. Ergebnis von 13a entscheidet C1 (Referenzlaufzeit).
2. **GUI-Abhaengigkeit:** Manche Operationen/Jobs erzeugen ViewProvider oder importieren `FreeCADGui`. Headless-Lauf, GUI-Bridge und Linux/WSL2
   getrennt pruefen. Fremdbericht: Linux-SIGSEGV durch `import FreeCADGui` headless (Coin/XML-Symbolkollision); nur Hinweis, nicht verifiziert.
3. **Einheitenfalle** (wie FEM): Zahlen ohne Einheit in Quantity-Properties koennen in Basiseinheiten gelesen werden. Server uebergibt Groessen
   immer als Quantity; Tests pruefen das.
4. **Postprozessor/G-Code:** Ohne Zielsteuerung keine sinnvolle Abnahme (C2). Postprozessoren laufen als FreeCAD-Python; es duerfen nur
   mitgelieferte, per Name gewaehlte Postprozessoren verwendet werden, keine Pfade, keine freien Argumente (C4).
5. **Dateien:** G-Code und Reports nur im Temp-Verzeichnis bzw. ein ausdruecklich uebergebener Zielpfad mit no-clobber und atomarem Schreiben
   (Muster aus `assembly_export_bom`).

## Architektur

- Addon: `freecad_ai_bridge/cam_ops.py`; `import Path`/`CAM` nur lazy. 13a liefert nur `_probe_runtime()`
  (in `get_capabilities` als `cam_runtime`: `usable`, `module` (Path oder CAM), Version, verfuegbare Operationstypen, Postprozessorliste,
  ToolBit-Bibliotheksstatus, `gui_required`, `problems`).
- Server: Werkzeuge mit Praefix `cam_`, Toolset `cam` **opt-in** (nicht im Default; aktivierbar mit `FREECAD_MCP_TOOLSETS=all,cam`).
  Der generische Mechanismus (`OPT_IN_TOOLSETS` in `schema.py`) existiert seit 14a; 13b fuegt nur `cam` hinzu.
- Zuschnitt: **kompakt** (Zielgroesse 25-30 Tools): eine Operationserzeugung mit Typparameter und Schema je Typ statt eines Tools je Strategie.
  Endgueltige Toolzahl nach 13c festlegen (C5); `bridge_api_version` bleibt 0.11.0, solange rein additiv.
- Prozesse: Postprozessor und Simulation laufen im Addon (Python), mit Timeout; lange Laeufe als Job (`start_batch_job`-Muster oder eigene
  Job-Verwaltung wie bei FEM).

## Teilstufen

| Stufe | Inhalt | Abnahme (Kurz) |
|---|---|---|
| **13a** | Vertrag, Laufzeitprobe, Live-Gate. Klaert: Modul (Path/CAM), Version, headless vs. GUI, Operationstypen, Postprozessorliste, ToolBit-API auf 1.1.4 und 26.3.0 | `cam_runtime` in `get_capabilities`, natives Gate `tests/cam_native_feasibility.py`, MCP-Gate `tests/stage13a_cam_runtime.py`; Entscheidung C1; keine `cam_`-Tools |
| **13b** | Job, Stock, Ursprung/Fixture, Sicherheitshoehen, Werkzeugbibliothek, ToolController (anlegen, lesen, aendern, loeschen) | Job lesbar, Undo/Redo, Speichern/Reopen, Quantity-Pflicht, Fehlerfaelle mit Rollback |
| **13c** | 2.5D-Operationen (Profile, Pocket, Face, Drilling, Engrave; weitere nach C3) und Dressups (Tags, Ramp-Entry, Lead-in/out, Dogbone, Boundary) | je Operation gueltiger Toolpath (Bahnlaenge > 0, Tiefen im Stock), Bearbeiten wirkt im naechsten Lauf, ungueltige Referenz -> strukturierter Fehler |
| **13d** | Postprozessor, G-Code-Export, G-Code-Analyse (Bounding Box, Z-Min/Max, Vorschub-/Drehzahlbereich, Zeitschaetzung), Simulation soweit headless moeglich | G-Code gegen Soll-Geometrie (Bounding Box, Tiefen); Warnhinweis je Antwort; no-clobber, atomar |
| **13e** | Referenzaufgaben CA1-CA3, Negativfaelle, Gesamtlauf, Regression | CA1/CA2 ohne `execute_python` ueber echten MCP-Transport, `raw_python=false`; `--stage12-only` gruen |

Jede Teilstufe einzeln abnehmen und in `memory.md`/`CHANGELOG.md` festhalten; keine automatische Folgestufe.

## Matrix

Art: R lesen, W Dokument aendern, J Job/Prozess. Werkzeugnamen sind Vorschlaege. **Alle Zeilen: fehlt.**

| ID | Funktion | Quelle | Tool (Vorschlag) | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| C01 | Laufzeit melden (Modul, Operationsmodule, Postprozessoren, ToolBit-Formen, Probleme; `FreeCAD`-Version steht in `get_capabilities`) | `_probe_runtime` | `get_capabilities.cam_runtime` | R | getestet (Gate, 1.1.4 und 26.3.0) | 13a | fehlende Teile strukturiert gemeldet, kein Absturz; 17 Operationsmodule/33 Posts (1.1.4), 21/41 (26.3.0) |
| C02 | Native Machbarkeit: Job + Profil-Operation + GRBL-G-Code headless | CAM-API | `tests/cam_native_feasibility.py` | J | getestet (nativ, 1.1.4 und 26.3.0) | 13a | G-Code-Bounding-Box X/Y = Block +/- Werkzeugradius (Toleranz 0.05 mm), Z-Min 0 |
| C10 | Job anlegen (Modell, Stock, Ursprung, Sicherheitshoehen) | `Path.Job` | `cam_create_job` | W | getestet | 13b | Job lesbar, Undo/Redo, Reopen; zweiter Job isoliert |
| C11 | Job/Stock lesen und aendern | Properties | `cam_inspect`, `cam_edit_job` | R/W | getestet | 13b | begrenzte Antwort; Aenderung wirkt im naechsten Lauf |
| C12 | Werkzeug anlegen/lesen/aendern/loeschen (Endmill, Bohrer, Durchmesser, Laenge, Schneiden) | ToolBit | `cam_create_tool_controller` (Bit im Dokument; Durchmesser/Schneiden per `cam_edit_tool_controller` ueber Ersatz-Bit, ein Undo-Schritt; Typ nicht aenderbar, kein Bibliotheksdatei-Zugriff) | W | teilweise | 13b | Werte gegen Eingabe; Quantity-Pflicht; Version-API aus 13a |
| C13 | ToolController (Werkzeug, Drehzahl, Vorschub, Plunge) | ToolController | `cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` | W | getestet | 13b | Werte gegen Eingabe; Drehzahl/Vorschub <= 0 abgelehnt |
| C20 | Operation anlegen: Profile, Pocket, Face, Drilling, Engrave, Helix, Adaptive, Slot (Tiefen, Step-down, Step-over, Seite/Richtung) | CAM-Operationen | `cam_create_operation` (`kind`: profile, pocket, face, drilling; Engrave getestet; helix, adaptive, slot seit 13c Teil 3) | W | getestet (1.1.4 und 26.3.0) fuer profile/pocket/face/drilling/engrave | 13c | Toolpath gueltig; Referenz per revisionsgeprueftem Flaechen-/Kantenverweis; veraltete Referenz -> Fehler |
| C21 | Operation bearbeiten, listen, loeschen, Reihenfolge | Properties | `cam_edit_operation`, Loeschen ueber `cam_delete` | R/W | getestet | 13c | Wirkung im naechsten Lauf; Loeschvorschau |
| C22 | Dressups (Tags, Ramp-Entry, Lead-in/out, Dogbone, Boundary) | CAM-Dressups | `cam_add_dressup` (`kind`: tags, ramp_entry, lead_in_out, dogbone, boundary) | W | teilweise (getestet 1.1.4 und 26.3.0) | 13c | je Dressup Bahnveraenderung messbar (Laenge/Punkte) |
| C30 | Job pruefen (fehlendes Werkzeug, Stock, Tiefen ausserhalb Stock, leerer Toolpath) | Pruefregeln | `cam_check` | R | getestet (1.1.4 und 26.3.0) | 13d | Negativfaelle liefern verwertbare Liste; keine Dateien geschrieben |
| C31 | Postprozessor waehlen (nur Name aus Liste), G-Code erzeugen/exportieren | Post | `cam_export_gcode` | J | getestet (grbl, 1.1.4 und 26.3.0) | 13d | Datei no-clobber, atomar; unbekannter Post -> Fehler; Warnhinweis |
| C32 | G-Code analysieren (BBox, Z-Bereich, Bahnlaenge, Zeit) | G-Code-Parser | `cam_analyze_gcode` | R | getestet (1.1.4 und 26.3.0) | 13d | gegen Soll-Geometrie und Handrechnung |
| C33 | Simulation (Materialabtrag) headless, wenn moeglich | eigenes Hoehenfeld (numpy), nicht FreeCADs GUI-Simulation | `cam_check` (`simulate`) | R | getestet (1.1.4 und 26.3.0, Windows) | 13n | analytische Faelle, Gegenprobe mit Brute Force aus dem G-Code |

## Referenzaufgaben (Entwurf, Zielwerte vor Umsetzung festlegen)

- **CA1 Platte mit Aussenkontur und Taschen (13e):** 100x60x10 mm Aluminium-Stock; Aussenkontur (Profile), rechteckige Tasche 40x20 mm
  Tiefe 4 mm (Pocket), 4 Bohrungen (Drilling). Soll: G-Code-Bounding-Box passt zur Kontur plus Werkzeugradius, Z-Min = Tiefe, Bohrungspositionen
  gegen Modell. Bearbeiten: Taschentiefe 4 -> 6 mm, Werkzeug 6 -> 8 mm Durchmesser wirken im naechsten Lauf. Undo/Redo, Reopen.
- **CA2 Negativfaelle:** fehlendes Werkzeug, Tiefe unter Stock, veraltete Flaechenreferenz, unbekannter Postprozessor, vorhandene Zieldatei,
  Timeout/Abbruch -> jeweils strukturierter Fehler, kein Teilmodell, keine Teildatei.
- **CA3 Bauteil aus dem Kern (optional):** Flansch aus PartDesign, Kontur und Bohrungen fraesen; nur Plausibilitaet, keine Maschinenzusage.

## Abnahmekriterien (zusaetzlich zu G)

- CA1/CA2 ohne `execute_python` ueber den echten MCP-Transport, `raw_python=false`.
- Toolset-Gating `cam` (Default unveraendert 200 Tools), Schema-/Vertragstests, Capabilities melden Modul, Version und Postprozessoren.
- Fremddokument-Isolation und Rollback; Abbruch beendet Prozesse; Temp-Verzeichnis wird aufgeraeumt.
- Jede Antwort mit G-Code-Bezug enthaelt den Hinweis "Nicht maschinengeprueft".
- Regression: `--stage12-only` bleibt gruen; native Suite und Gates auf allen zugesagten Laufzeiten (Windows 1.1.4/26.3.0, Linux/WSL2 nach C1).

## Offene Entscheidungen

- **C1 Referenzlaufzeit:** 1.1.4 und/oder 26.3.0; haengt von der CAM-API ab. Entscheidung am Ende von 13a. Ist CAM nur auf 26.3.0 tragfaehig,
  wird die Zusage ausdruecklich darauf begrenzt (Default bleibt 1.1.4 fuer den Kern).
- **C2 Zielsteuerung/Postprozessor (entschieden 2026-12-10): GRBL.** Ziel-Post ist `grbl`; ob eine echte Maschine vorhanden ist, bleibt offen
  (G-Code wird ohnehin nicht als maschinengeprueft ausgewiesen). Weitere gemeldete Posts bleiben per Name waehlbar, abgenommen wird nur `grbl`.
- **C3 Operationsumfang:** Vorschlag 2.5D (Profile, Pocket, Face, Drilling, Engrave); Adaptive 2.5D/V-Carve/Helix/Slot/Deburr nach 13a entscheiden;
  3D (Surface, Waterline) ausgeschlossen.
- **C4 Postprozessor-Aufruf:** nur Name aus der gemeldeten Liste, keine Pfade/Argumente/Skripte; Dateiausgabe nur Temp oder ausdruecklicher Pfad (no-clobber).
- **C5 Toolzahl:** kompakter Zuschnitt (25-30), opt-in `cam`; keine Default-Aufnahme. Endgueltig nach 13c.
- **C6 Fraesen-Umfang:** nur Fraesen. Drehen/Laser/Plasma bleiben ausgeschlossen, bis der Benutzer sie eigens startet.

## Nachweisstatus

**13a (2026-12-10), Windows, FreeCAD 1.1.4 (`C:\Program Files\FreeCAD 1.1`) und 26.3.0 (`C:\FreeCAD_26.3`):**
- Natives Gate `freecadcmd tests/cam_native_feasibility.py` (headless, GUI aus): Exit 0 und `CAM13A_PASS` auf beiden. Job + Profil (Aussenkontur,
  Platte 60x40x10, Standardwerkzeug 5 mm) + GRBL-Post: G-Code-Bounding-Box X -2.5..62.5, Y -2.5..42.5, Z 0..16 (= Block +/- Werkzeugradius);
  37 (1.1.4) bzw. 33 (26.3.0) Toolpath-Befehle, 60 bzw. 57 G-Code-Zeilen.
- MCP-Live-Gate `tests/stage13a_cam_runtime.py` (eigene isolierte GUI, `raw_python_enabled=false`, Default 200 Tools, kein `cam_`-Tool):
  Exit 0 auf 1.1.4 (17 Operationsmodule, 33 Postprozessoren, 15 ToolBit-Formen, `usable`, `problems` leer) und auf 26.3.0 (21, 41, 15).
- Hosttests 90/90; `stage15a_fem_runtime.py` Exit 0; `mcp_smoke --contracts-only` Exit 0 (eigene GUI, Port 9971).
- Nicht gelaufen: native Gesamtsuite (`freecad_integration.py`), `--stage12-only`, Linux/WSL2. Benutzer-GUI nicht angefasst.

**Befunde fuer den Vertrag (13a)**
1. **C1 vorlaeufig:** Die Kernstrecke (Job, Profil, GRBL-Post) laeuft auf 1.1.4 und 26.3.0 headless **mit demselben Code**. Die Fremdangabe,
   CAM brauche einen Dev-Build, trifft fuer diese Strecke nicht zu. Fuer ToolBit-Bearbeitung (13b), weitere Operationen und Dressups (13c) ist
   das noch offen; C1 wird erst nach 13b/13c endgueltig.
2. **Unterschiede der Versionen:** 26.3.0 hat zusaetzlich `MillFacing`, `PlanarSurface`, `Flute`, `RotarySurface` und neue Postprozessoren
   (`*_legacy`, `haas`, `generic_multi_axis_industrial`, `generic_sheet_cutting`, `masso_g3`, `test`); 1.1.4 hat `refactored_*`-Posts.
   `grbl` existiert auf beiden, ist aber auf 26.3.0 die neue Implementierung (`grbl_legacy` ist die alte). Der Vertrag nennt Posts per Name aus der
   gemeldeten Liste (C4); G-Code-Unterschiede zwischen `grbl` 1.1.4 und 26.3.0 sind noch nicht verglichen.
3. **Tiefen:** Profil auf der Oberflaeche (`Face6`) schneidet nur auf Hoehe z=10; fuer volle Tiefe war die Bodenflaeche (`Face5`) noetig.
   Tiefen-Eingabe (`FinalDepth`) wird bei der Neuberechnung aus der Basis ueberschrieben; 13c muss Tiefen ueber den dokumentierten Weg setzen
   und die Wirkung am G-Code messen.
4. **Standardwerkzeug:** `PathJob.Create` legt einen ToolController mit 5-mm-Standardwerkzeug an (ToolBit-ID wird im Log gemeldet); 13b ersetzt/steuert das.
5. **Post-Aufruf:** `PostProcessorFactory.get_post_processor(job, "grbl").export()` liefert Abschnitte `(Name, G-Code)`; auf 26.3.0 meldet das Log
   `Machine '' not found in factory` (Warnung, kein Fehler).
6. **Headless:** `gui_available=false` genuegt fuer Job, Operation und Post. GUI-Pflicht bei Dressups/Simulation in 13c/13d zu pruefen.

**13b (2026-12-10), Windows, FreeCAD 1.1.4 und 26.3.0:** Toolset `cam` (opt-in), 6 Tools: `cam_create_job`, `cam_inspect`, `cam_edit_job`,
`cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` (Vorschau, dann Bestaetigung mit `confirmed_objects`). Default 200 Tools, `all,cam` 206, alle Toolsets 244.
- Native Gate `test_stage13b_cam_job_native` (Job, Stock from_base/box/cylinder, Controller, Fehlerfaelle ohne Teilmodell, Undo/Redo, Reopen, Fremddokument, Loeschen): OK auf 1.1.4 und 26.3.0.
- MCP-Gate `tests/stage13b_cam_job.py` (Port 9981, `all,cam`, 206 Tools): Exit 0 auf beiden; Hosttests 93/93; `stage13a`, `stage15a`, `stage14a_bim`, `mcp_smoke --contracts-only` Exit 0.
- Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux/WSL2.

**Befunde (13b)**
1. CAM-Code nutzt `FreeCAD.ActiveDocument`; der Executor aktiviert das Zieldokument fuer `cam_ops`.
2. Undo der Job-Anlage laesst das `Stock`-Objekt zurueck (FreeCAD-Verhalten, ohne Bridge reproduziert); Loeschen daher ueber `cam_delete`.
3. Generisches `delete_objects` ist fuer CAM ungeeignet (Controller-Loeschen zoege den Job mit, Job-Loeschen laesst Waisen); `cam_delete` loescht abhaengige Objekte ohne Waisen und schuetzt das bearbeitete Modell.
4. Werkzeugwerte nach der Anlage zu aendern baut den Bit-Body neu und erzeugt einen eigenen "Delete"-Undo-Schritt; deshalb Durchmesser/Schneiden nur beim Anlegen (Bit per `from_dict` gebaut), Edit nur Label, Nummer, Drehzahl, Richtung, Vorschuebe.
5. `assignTool=True` im Controller erzeugt ebenfalls einen Delete-Schritt; Controller wird mit `assignTool=False` angelegt.
6. Werkzeugtyp `vbit` scheitert auf 1.1.4 (Flutes None), daher nur endmill, ballend, bullnose, drill.
7. `shape.BoundBox` folgt der GUI-Triangulation; Stock-Box wird mit `optimalBoundingBox` gelesen.
8. Standardwerte: Stock from_base 1 mm Rand, Freiheitsabstand 5 mm, Sicherheitshoehe 3 mm; Standardcontroller hat Drehzahl/Vorschub 0.

Naechster Einstieg: 13c (Operationen, Dressups) nur auf Auftrag; C3/C5/C6 vorher bestaetigen.


**13c Teil 1 (2026-12-10), Windows, FreeCAD 1.1.4 und 26.3.0:** Operationen Profile, Pocket, Face, Drilling; Dressups und Engrave **offen**.
Neu `cam_create_operation`, `cam_edit_operation` (Toolset `cam`: 8 Tools, `all,cam` 208, alle Toolsets 246); `cam_delete` kennt Operationen; `cam_inspect` liefert je Operation
Toolpath-Kennzahlen (Befehle, Schnittlaenge, Min/Max nur der Schnittbewegungen; Bohrzyklen G81-G89 beruecksichtigt).
- Natives Gate `test_stage13c_cam_operations_native` (Handwerte: Profil aussen X -2.5..62.5, Y -2.5..42.5, Z 0; Pocket-Boden Z 6 innerhalb der Tasche; Face Z 10; Bohrung X/Y 15/20, Z 0; Fehlerfaelle ohne Teilmodell; Edit Tiefe/Schrittweite/Peck (G83 Q2); Undo/Redo; Reopen; Operation loeschen): OK auf beiden Versionen. MCP-Gate `tests/stage13b_cam_job.py` (jetzt mit Operationsteil) Exit 0 auf beiden; Host 93/93; Regression `stage13a`, `stage14a_bim`, `stage15a`, `mcp_smoke --contracts-only` Exit 0.

**Befunde (13c)**
1. Tiefen (`StartDepth`, `FinalDepth`) und `StepDown`/`PeckDepth` haengen per Expression an Stock/Werkzeug; ein vorgegebener Wert muss die Expression zuerst loeschen, sonst wird er beim Recompute ueberschrieben (13a-Befund 3 geklaert).
2. Operationen referenzieren den Job-Klon des Modells; die API nimmt den Originalnamen und bildet auf den Klon ab. Faces werden gegen Anzahl und Flaechentyp geprueft (Pocket/Face eben, Drilling zylindrisch); keine Revisionspruefung (Topologieaenderung -> Fehler nur bei nicht mehr vorhandenem Face).
3. Pocket mit Bodenflaeche begrenzt die Tiefe auf die Flaeche (`final_depth_mm` darunter wirkt nicht).
4. Eine Operation ohne Toolpath wird nicht behalten (`operation_failed`).
5. Bohren erzeugt Zyklen (G81/G83) statt Einzelbewegungen; Peck wirkt als `Q` im G83.



**13c Teil 2 (2026-12-11), Windows, FreeCAD 1.1.4 und 26.3.0:** Engrave als `kind` von `cam_create_operation` (Edge-Subelemente), neu `cam_add_dressup` (tags, ramp_entry, lead_in_out, dogbone). Toolset `cam`: 9 Tools, `all,cam` 209, alle Toolsets 247, Default 200.
- Natives Gate `test_stage13c_cam_dressups_native` (Engrave Z 8, Tags/Lead/Ramp/Dogbone gueltig mit Pfad, `dressed_by` in `cam_inspect`, Fehlerfaelle, Undo/Redo, Dressup loeschen, Basis loeschen nimmt Wrapper mit): OK auf beiden. MCP-Gate `tests/stage13b_cam_job.py` (mit Dressup-Teil) Exit 0 auf beiden; Host 93/93; Regression `stage13a`, `stage14a`, `stage15a`, Smoke Exit 0.

**Befunde (13c Teil 2)**
1. Ramp Entry braucht Vorschuebe > 0 am ToolController (26.3.0 bricht sonst mit `'HorizFeed' is 0` ab); `add_dressup` meldet `precondition_failed` vorab.
2. Dressups sind eigene Objekte, die Basisoperation bleibt in der Operationsliste (`dressed_by`). Welche der beiden Pfade der Postprozessor ausgibt, ist in 13d zu pruefen.
3. Die Konstruktoren `RampEntry/LeadInOut.ObjectDressup` unterscheiden sich: 26.3.0 erwartet `(obj, base)`, 1.1.4 nur `(obj)`; der Code erkennt das per Signatur. Die `Create`-Funktionen oeffnen ein Task-Panel und werden deshalb nicht benutzt.
4. Tags: 4 automatisch gesetzte Tags auf 1.1.4, 5 auf 26.3.0; Positionen sind nicht einstellbar (nur Breite, Hoehe, Winkel, Radius).
5. Boundary-Dressup nicht angeboten (der Probelauf lieferte einen leeren Pfad); Dragknife/Array/AxisMap/ZCorrect ausserhalb des Umfangs.



**13d (2026-12-11), Windows, FreeCAD 1.1.4 und 26.3.0:** `cam_check`, `cam_export_gcode`, `cam_analyze_gcode`. Toolset `cam`: 12 Tools, `all,cam` 212, alle Toolsets 250, Default 200.
- Natives Gate `test_stage13d_cam_check_export_native` (Check-Befunde, grbl-Export einer Platte mit Tags-Dressup: Schnitt-Bounding-Box X -2.5..62.5, Y -2.5..42.5, Z 0; Vorschub 800, Drehzahl 10000; keine Doppelausgabe; no-clobber, overwrite, Fehlerfaelle ohne Staging-Reste; handgerechnetes G-Code-Programm mit Kreisbogen und Bohrzyklus: Schnittlaenge und Tiefe) OK auf beiden Versionen. MCP-Gate `tests/stage13b_cam_job.py` (jetzt mit Export und Analyse) Exit 0 auf beiden; Host 93/93; Regression `stage13a/14a/15a`, Smoke Exit 0.
- Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux/WSL2. Der G-Code wurde in keinem Simulator und an keiner Maschine geprueft.

**Befunde (13d)**
1. **GUI-Hang:** Postprozessoren oeffnen im GUI-Prozess einen modalen G-Code-Editor (`SHOW_EDITOR`, auf 1.1.4 die Legacy-Skripte, auf 26.3.0 auch die neuen Posts); der Export haengt dann ohne Fehler. Der Export setzt deshalb temporaer `--no-show-editor` in `PostProcessorArgs` und stellt den Wert danach wieder her.
2. **Doppelausgabe:** FreeCAD laesst eine von einem Dressup umhuellte Operation in der Operationsliste, der Postprozessor schneidet sie dann zweimal (gemessen: G-Code-Laenge ~ Summe beider Pfade). Der Export nimmt die umhuellten Basisoperationen waehrend des Exports aus der Liste (vor Erzeugung des Prozessors, denn 26.3.0 uebernimmt die Liste dort) und stellt sie danach wieder her.
3. `get_post_processor(...).export()` liefert Abschnitte; die Dateiausgabe schreibt der Server selbst atomar (no-clobber, `os.link`); ein gesetztes `PostProcessorOutputFile` am Job wird abgelehnt, damit der Post nirgends sonst schreibt.
4. `cam_check` fuehrt Fehler (kein Controller/keine Operation/leerer Toolpath/Post fehlt), Warnungen (Vorschub oder Drehzahl 0, Tiefen ausserhalb des Blocks) und Hinweise; Export wird bei Fehlern verweigert.
5. Die G-Code-Analyse ist Textanalyse (G0-G3, G20/G21, G90/G91, Bohrzyklen): Zeit nur fuer Schnittbewegungen, ohne Eilgang, Beschleunigung und Verweilzeit.
6. **C33 Simulation:** in 13d nicht umgesetzt (FreeCADs Materialabtragssimulation braucht die GUI-Simulationsansicht und liefert keinen headless pruefbaren Wert). Seit 13n eigene Hoehenfeld-Simulation im Addon.



**13e (2026-12-11), Windows, FreeCAD 1.1.4 und 26.3.0:** MCP-Gate `tests/stage13e_cam_reference.py` (eigene isolierte GUI, `raw_python_enabled=false`, `all,cam`, nur MCP-Werkzeuge, kein `execute_python`; dieses wird abgewiesen). Exit 0 auf beiden Versionen.
- **CA1 (Platte 100x60x10, Tasche 40x20 ab Z 6, vier 6-mm-Bohrungen):** Modell mit `part_box`/`part_cylinder`/`boolean_cut`; Flaechen ueber `list_subelements` nach Geometrie gewaehlt (keine festen Nummern). Profil aussen mit 5-mm-Fraeser: G-Code-Schnitt-Bounding-Box X -2.5..102.5, Y -2.5..62.5, Z-Min 0; Taschenboden Z 6; alle vier Bohrpositionen im G-Code bis Z 0 angefahren (auf 1.1.4 als expandierte Plunges, auf 26.3.0 als G81-Zyklen); Spindeldrehzahlen 4000/12000. Bearbeiten: 8-mm-Fraeser und Tiefe 3 wirken im naechsten Lauf (X-Min -4.0, Z-Min 3); Undo stellt Werkzeug und Tiefe wieder her, Redo wendet sie an; Speichern, Schliessen und Wiederoeffnen erhalten Operationen und Toolpaths.
- **CA2 (Negativfaelle):** leerer Job -> Export `precondition_failed`, keine Datei; nicht vorhandene Flaeche -> `invalid_reference`; Bohren auf Ebene -> `invalid_reference`; Starttiefe unter Endtiefe -> `invalid_arguments`; unbekannter Post -> `invalid_arguments` (Export und Job-Anlage); Tiefe unter Block -> Operation entsteht, `cam_check` warnt `depth_below_stock`; Job ohne Controller -> Operation `precondition_failed`, Check meldet `no_tool_controller`; vorhandene Zieldatei -> `file_exists`, Inhalt unveraendert, keine Staging-Reste im Verzeichnis; Fremddokument sieht den Job nicht.
- **Nicht abgedeckt:** Timeout/Abbruch (Operationen und Export laufen synchron und kurz; kein Hintergrundjob, daher kein Abbruchpfad); Linux/WSL2 nicht geprueft.
- **Befund (13e):** Mit mehreren Controllern im Job scheitert `Path.Op.*.Create` in FreeCAD (`findToolController`, `tc` nicht gesetzt; im GUI wuerde ein Auswahldialog erscheinen). `cam_create_operation` blendet waehrend der Anlage alle Controller ausser dem gewaehlten aus und stellt die Liste danach wieder her.
- **CA3 (13e, 2026-12-11):** PartDesign-Flansch (Scheibe R50x10, vier 6-mm-Bohrungen auf R35), Aussenkontur und Bohren ueber MCP; Kontur-Bounding-Box +-52.5, alle vier Bohrpositionen im G-Code; Exit 0 auf 1.1.4 und 26.3.0.
- **Befund (13e):** Die Bounding-Box der Toolpath-Kennzahlen (`_path_metrics`) und der G-Code-Analyse (`_analyze_text`) nutzte bei Boegen nur Start-/Endpunkte; Kreisbahnen wurden zu klein gemeldet (Kontur-Max 37.1 statt 52.5). Behoben: Achsenextrema innerhalb des Bogens werden einbezogen.

**13c Teil 3 (2026-12-11), C3 = Helix, Adaptive, Slot:** `cam_create_operation`/`cam_edit_operation` um `kind` helix (zylindrische Lochflaechen, Direction CW/CCW, Step-down), adaptive (ebene Flaechen, nur Clearing, Side, Step-over, Step-down) und slot (genau eine ebene Flaeche, Schnitt entlang der laengsten Richtung, oder genau eine Kante) erweitert; keine neuen Tools (Toolzahl unveraendert: `all,cam` 212, alle 250). Adaptive braucht das FreeCAD-Modul `area` (vorhanden auf 1.1.4 und 26.3.0); die Prozent-Property heisst `StepOver` (1.1.4, ganzzahlig) bzw. `StepOverPercent` (26.3.0). Nicht angeboten: Adaptive Profiling, V-Carve, Deburr. Nachweis: natives Gate `test_stage13c3_cam_helix_adaptive_slot_native` (Toolpath-Extent, Edit, Undo/Redo, Validierung ohne Reste) und MCP-Gate `tests/stage13e_cam_reference.py` (Funktion `c3`, inkl. Export und Analyse mit Boegen) gruen auf 1.1.4 und 26.3.0; Host 93/93; `stage13b_cam_job.py` gruen auf beiden. Nicht geprueft: G-Code-Plausibilitaet gegen eine Maschine, Linux.

**13c Teil 4 (2026-12-11), Werkzeug aendern und Adaptive Profiling:**
- `cam_edit_tool_controller` hat neu `diameter_mm` und `flutes`. FreeCAD baut den Bit-Koerper bei Wertaenderung am angehaengten Bit in einem eigenen "Delete"-Undo-Schritt neu; deshalb wird ein Ersatz-Bit mit den neuen Werten gebaut, der alte Bit samt eigener Hilfsobjekte zuerst entfernt (Reihenfolge wie `cam_delete`) und das neue danach zugewiesen. Ergebnis: ein Undo-Schritt, keine Objektreste (Befund: wird der alte Bit nach dem Zuweisen entfernt, entsteht der zusaetzliche Schritt oder er bleibt als Rest im Dokument). Operationen, die den Controller nutzen, werden neu berechnet (Toolpaths aendern sich); nach Undo ist ein Recompute noetig, damit die Toolpaths wieder stimmen (FreeCAD-Verhalten).
- `cam_create_operation`/`cam_edit_operation` haben neu `operation_type` (Clearing, Profiling; nur adaptive). Profiling Outside umfaehrt die Flaeche (getestet); Profiling Inside lieferte auf 26.3.0 auf der Probe den gleichen Pfad wie Clearing, auf 1.1.4 einen anderen: das Verhalten kommt aus FreeCAD und ist nicht normiert.
- Nachweis: natives Gate `test_stage13c4_cam_tool_edit_and_adaptive_profiling_native` (vier native CAM-Tests gesamt) und MCP-Gate `c3` (Werkzeug-Edit mit Undo/Redo ueber MCP, Profiling, Validierung) gruen auf 1.1.4 und 26.3.0; `stage13b_cam_job.py` gruen auf beiden; Host-Tests gruen.
- Der Gesamtlauf `--stage12-only` wurde zunaechst nach 12/50 abgebrochen; am 2026-12-11 (Stand 539899f, Windows, 1.1.4) lief er bis 48/50 ohne Fehlschlag (3-h-Zeitlimit), die zwei fehlenden Gates wurden einzeln bestanden. Linux-Nachlauf 13i-13l (1.1.4 und 26.3.0): 13a, 13b, 13e, 13f grbl/linuxcnc Exit 0.

**13c Teil 5 (2026-12-11), V-Carve und Deburr:** `cam_create_operation`/`cam_edit_operation` `kind` vcarve (ebene Flaechen, Tiefe aus Werkzeugwinkel; braucht V-Bit/Chamfer-Tool, sonst `precondition_failed`) und deburr (Flaechen oder Kanten, `width_mm` = Fasenbreite, Direction CW/CCW; keine Start-/Endtiefe: `invalid_arguments`). `cam_create_tool_controller` kennt neu `tool_type` `chamfer` (60 Grad) und `v-bit` (90 Grad); die Tool-Zusammenfassung meldet `cutting_angle_deg`. Befund: Shape-ID `vbit` scheitert auf 1.1.4 (Flutes None), `v-bit` und `chamfer` laufen auf beiden Versionen. Deburr hat keine StartDepth/FinalDepth; `_is_operation`, Zusammenfassung, Check und Edit behandeln fehlende Tiefen. Nachweis: natives Gate `test_stage13c5_cam_vcarve_deburr_native` (7 native CAM-Tests gesamt) und MCP-Gate `c3` gruen auf 1.1.4 und 26.3.0; `stage13b_cam_job.py` gruen; Host gruen. Nicht geprueft: Qualitaet des V-Carve-Pfads auf Text/Skizzen (nur Flaechen als Basis).

**13c Teil 6 (2026-12-11), Gewindefraesen:** `kind` thread_mill in `cam_create_operation`/`cam_edit_operation` (Innengewinde in zylindrischen Lochflaechen, Rechtsgewinde, Climb) mit `pitch_mm` (Pflicht bei Anlage), `minor_diameter_mm` (Default: Lochdurchmesser), `major_diameter_mm` (Default: minor + 1.0825 x Pitch, ISO 60 Grad) und `passes` (1..20); `tool_type` thread-mill fuer `cam_create_tool_controller`. Vorpruefungen vor jeder Objektanlage: Tool ohne Crest -> `precondition_failed`, Werkzeug nicht kleiner als Kerndurchmesser oder major <= minor -> `invalid_arguments`. Nicht umgesetzt: Aussengewinde, Linksgewinde, Gewindetabellen (ThreadName/-Type), Lead-in/out, Tapping (erzeugt G84, GRBL kann es nicht). Nachweis: natives Gate `test_stage13c6_cam_thread_mill_native` (8 native CAM-Tests gesamt) und MCP-Gate `c3` gruen auf 1.1.4 und 26.3.0; `stage13b_cam_job.py` und Host gruen. Das Gewinde wurde nicht gegen reale Gewindelehren oder Maschine geprueft.

**13c Teil 7 (2026-12-11), Boundary-Dressup:** `cam_add_dressup` `kind` boundary mit `region_mm` = [x_min, y_min, x_max, y_max] (Dokumentkoordinaten, Pflicht) und `inside` (Default true: Toolpath bleibt im Rechteck; false: nur was ausserhalb liegt). Die Maske ist ein Quader ueber den gesamten Z-Bereich des Stocks (Stock-Z-Min - 10 bis Z-Max + 100 mm). Befund zur frueheren Probe mit leerem Pfad: Eine Maske, deren Oberseite genau auf der Schnitthoehe liegt, schneidet nichts aus (Schnitt auf der Flaeche zaehlt als ausserhalb); deshalb die Z-Reserve. Die FreeCAD-Vorgabe-Stock-Maske des Dressups wird ersetzt; beim Loeschen des Dressups (`cam_delete`) verschwindet die Maske mit, es bleiben keine Objekte. Ein Dressup wird wie die anderen nicht nachtraeglich bearbeitet (loeschen und neu anlegen). Eine bereits umhuellte Operation kann nicht ein zweites Mal direkt umhuellt werden; das zweite Dressup muss das erste als Basis nehmen (FreeCAD-Verhalten). Nur Rechteckmasken; keine beliebigen Konturen. Nachweis: natives Gate `test_stage13c7_cam_boundary_dressup_native` (9 native CAM-Tests gesamt) und MCP-Gate `c3` gruen auf 1.1.4 und 26.3.0; `stage13b_cam_job.py` und Host gruen.

**13f Postprozessoren (2026-12-11):** Gate `tests/stage13f_cam_posts.py --post <name>` (echter MCP-Transport, Kontur + Taschenfraesen + vier Bohrungen, Pruefung von Schnittbox, Bohrpositionen, mm, Spindeldrehzahlen). Ergebnis je Post auf 1.1.4 / 26.3.0: **grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie bestanden auf beiden**. `generic` scheitert auf 1.1.4 (keine Schnittbewegungen im Export), geht auf 26.3.0. `marlin` besteht auf 26.3.0, auf 1.1.4 fehlen die Spindeldrehzahlen (Marlin ist ein 3D-Drucker-Dialekt). `haas` und `masso_g3` gibt es nur in 26.3.0 (Bestanden dort, aber in 1.1.4 nicht vorhanden). `get_capabilities.cam_runtime.verified_postprocessors` nennt die sechs bestandenen; `cam_export_gcode` mit anderen Posts exportiert weiter, haengt aber die Warnung "not verified" an. Zielpost bleibt grbl. Keine Maschinenfreigabe; Dialekte nicht an Steuerungen geprueft.

**13g Aufspannung/Setups (2026-12-11):** `cam_create_job` und `cam_edit_job` nehmen `fixtures` (1..6 verschiedene Nullpunkte G54..G59, Reihenfolge = Ausgabereihenfolge) und `order_output_by` (Fixture/Tool/Operation) an; keine neuen Tools (212/250). Befund (1.1.4 und 26.3.0): FreeCAD gibt den gesamten Job einmal je Fixture aus, jeweils mit eigener G5x-Zeile; zwei Fixtures verdoppeln die Schnittlaenge (Test: 2x, Toleranz 0.5 mm). Ungueltige Werte (doppelt, G60, leer, unbekannte Reihenfolge) werden vor jeder Aenderung abgelehnt; `cam_inspect` meldet `fixtures` und `order_output_by`. Grenzen: Die Ausgabe wiederholt dieselben Wege je Offset (jede Aufspannung bearbeitet das gleiche Werkstueck an anderer Nullpunktlage); unterschiedliche Operationen je Aufspannung oder gedrehte Modelllagen sind nicht modelliert. `SplitOutput` (mehrere Dateien) wird nicht angeboten. Der Einfluss von `order_output_by` bei mehreren Werkzeugen wurde nicht pruefend ausgewertet. Nachweis: `test_stage13g_cam_fixtures_native` (10 native CAM-Tests) und MCP-Gate `c3` gruen auf beiden Versionen; stage13b gruen; Host gruen.

**13h Linux/WSL2 (2026-12-11):** Stand `b0ceaa1` (frischer Klon, Ubuntu 24.04 unter WSL2, FreeCAD 1.1.4 und 26.3.0 AppImages, Python-venv mit mcp 2.3.0, GUI ueber WSLg). Gates `stage13a_cam_runtime`, `stage13b_cam_job`, `stage13e_cam_reference` (CA1-CA3, C3 inkl. Boundary und Fixtures) und `stage13f_cam_posts` (grbl, linuxcnc) Exit 0 auf beiden Versionen. Nicht gelaufen unter Linux: der komplette native CAM-Test (nur Windows), die uebrigen vier Posts, `--stage12-only`.

**13i 3D-Oberflaeche (2026-12-11, Benutzerentscheidung: 3D-Fraesen mit Kugelfraeser, ohne Mehrachsen):** `cam_create_operation`/`cam_edit_operation` `kind` surface (planarer Rasterscan, Oberflaechen beliebiger Art, Kugelfraeser empfohlen) mit `step_over_percent` und neuem `sample_interval_mm` (0.05..10). Keine neuen Tools (212/250). Befunde (1.1.4 und 26.3.0): Surface laeuft ohne opencamlib (Experimenteller Rasterpfad); **Waterline wird nicht angeboten**: Der Standardalgorithmus braucht opencamlib (`ocl`, nicht mit FreeCAD ausgeliefert, Waterline liefert damit einen leeren Pfad), der Algorithmus "Experimental" liefert auf 1.1.4 einen leeren Pfad und auf 26.3.0 nur zwei Ebenen. Eine Basisauswahl nur aus der Kuppelflaeche schneidet nur deren oberen Teil (Werkzeug-Z ab etwa 13 mm statt 5 mm); fuer die ganze Kuppel alle Flaechen waehlen. Rotations-Scan (4./5. Achse) nicht angeboten. Hohe Rechenzeit moeglich (Kuppel 60x60 mm, 1 mm Abtastung: 3-8 s). Nachweis: `test_stage13i_cam_surface_native` (11 native CAM-Tests: Bahn-Z von 5.0 bis hoechstens 20.01 mm, groeberes Step-over kuerzt, Undo, Ablehnung ungueltiger Werte), MCP-Gate `c3` und stage13b gruen auf beiden Versionen, Host gruen.

**13j Posts je Version (2026-12-11):** `verified_postprocessors` haengt jetzt von der FreeCAD-Version ab: sechs gemeinsam bestandene Posts (grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie) plus auf FreeCAD 26.x generic, marlin, haas und masso_g3 (Gate 13f dort bestanden, siehe 13f). Auf 1.1.x bleiben generic und marlin ungeprueft (Warnung "not verified"), haas und masso_g3 sind dort nicht vorhanden. Nachweis: Gate 13a und natives 13d auf beiden Versionen gruen.

**13k Dressups bearbeiten (2026-12-11):** neues Tool `cam_edit_dressup` (13 CAM-Tools, 213 mit `all,cam`, 251 mit allen Toolsets, Default 200). Gleiche Felder und Pro-Art-Regeln wie `cam_add_dressup`, die Art bleibt fest; ungueltige Werte werden vor jeder Aenderung abgelehnt (Nicht-Dressup, Option einer anderen Art, leeres Rechteck, nichts zu aendern). Bei Boundary ersetzt eine neue `region_mm` die Maske (kein Rest im Dokument), `inside` schaltet innen/aussen um. Liefert die Aenderung einen leeren Pfad, bleibt das Dressup bestehen und eine Warnung nennt es (Undo stellt zurueck). Nachweis: native Tests (Boundary: Region/inside, Tags: Breite/Hoehe, Fehlerfaelle) und MCP-Gate `c3` gruen auf 1.1.4 und 26.3.0; stage13b prueft 213 Tools.

**13l Operationen je Aufspannung (2026-12-11):** FreeCAD kennt keine Zuordnung einer Operation zu einem Fixture; jede Aufspannung ist ein eigener Job im selben Dokument (z. B. Job 1 `fixtures=["G54"]`, Job 2 `fixtures=["G55"]`, je mit eigenen Operationen und eigener G-Code-Datei). **Fehler behoben:** `cam_create_operation` scheiterte bei mehr als einem Job im Dokument ("No job associated with the operation"), weil FreeCAD den Job nicht bestimmen kann; die Operation bekommt jetzt `parentJob` uebergeben (Fix wirkt fuer alle Operationsarten auf 1.1.4 und 26.3.0). Dressups funktionieren im zweiten Job. Nachweis: `test_stage13g_cam_fixtures_native` erweitert (zweiter Job G55 mit Profil und Tags, Export enthaelt nur G55, Job 1 unveraendert), native CAM-Tests (11) und MCP-Gate gruen auf beiden Versionen.

**13m Waterline und Machbarkeit Tapping/Simulation (2026-12-21):** `cam_create_operation`/`cam_edit_operation` `kind` waterline (Konturen konstanter Z-Hoehe beliebiger Flaechen, Kugelfraeser empfohlen) mit `step_down_mm` (Lagenabstand), `start_depth_mm`/`final_depth_mm` und `sample_interval_mm`; `LayerMode` wird auf Multi-pass gesetzt (Standard "Single-pass" schneidet nur eine Kontur in der Endtiefe). Keine neuen Tools (Toolzahlen unveraendert). **Korrektur zu 13i:** OpenCAMLib wird mit FreeCAD ausgeliefert (Python-Modul `opencamlib` 2023.01.11 auf Windows 1.1.4/26.3.0 und in den Linux-AppImages, nicht unter dem Namen `ocl`); Waterline mit Algorithmus "OCL Dropcutter" liefert damit Pfade. Nachweis: `test_stage13m_cam_waterline_native` (Lagen Z=5,8,11,14,17, Kontur schrumpft nach oben, groeberer Lagenabstand kuerzt, Undo; gruen auf 1.1.4 und 26.3.0), MCP-Gate `stage13e_cam_reference.py` (Windows und Linux/WSL2, beide Versionen). **Tapping nicht umgesetzt:** `Path.Op.Tapping` und das Werkzeug `tap` funktionieren, aber der verifizierte GRBL-Post gibt den Gewindezyklus (G84) nicht aus (nur auskommentierte G98/G80, keine Schneidbewegung) und GRBL kennt keine Festzyklen; ein Tapping ohne Wirkung waere gefaehrlich irrefuehrend. Ohne Ziel-Post mit Festzyklen (z. B. LinuxCNC) nicht sinnvoll. **Simulation:** bleibt ausgeschlossen (GUI-Simulationsansicht, kein headless pruefbarer Wert).

**Gewindebohren (2026-12-28, ersetzt "Tapping nicht umgesetzt" in 13m):** `cam_create_tool_controller(tool_type="tap", pitch_mm=...)` und
`cam_create_operation(kind="tapping")` (Rechtsgewinde in zylindrischen Kernloechern, Spindel Forward). Nur FreeCAD 1.1.x und nur
Export mit `linuxcnc` oder `fanuc`: Vorschub jeder G84-Zeile = Steigung x Drehzahl wird vor dem Schreiben geprueft. `mach3_mach4`
schreibt einen falschen Vorschub, GRBL kennt G84 nicht, auf 26.3.0 schreiben alle Posts F = 60 x Steigung (dort `unsupported_feature`).
Nur Textpruefung, nicht an einer Maschine erprobt. Simulation bleibt ausgeschlossen.

**Block A (2026-12-29):** `direction` wirkt jetzt auch bei helix (ueber FreeCADs Schnittmodus); `allowance_mm` (Aufmass an der Wand) fuer profile und helix.
Auf FreeCAD 1.1 rechnet die Helix ein Aufmass auch auf den Innenradius; deshalb nur bei Lochradius <= Werkzeugdurchmesser + Aufmass, sonst `unsupported_feature`.
Nachweis: `test_stage13c3_cam_helix_adaptive_slot_native` (G2/G3, 0,3 mm Versatz) auf 1.1.4 und 26.3.0.

**13n Materialabtragssimulation (2026-12-30), Windows, FreeCAD 1.1.4 und 26.3.0:** `cam_check` hat neu `simulate`, `resolution_mm` (0.02..10 mm) und `operations` (Namen von Operationen oder Dressups); keine neuen Tools. Modul `freecad_ai_bridge/cam_sim.py` (numpy aus FreeCAD: 1.26.4 bzw. 2.5.3).

- **Verfahren:** Stock und Modell werden tesselliert und als Hoehe je Zellmitte gerastert (Z-Map). Jede Bewegung der exportierten Toolpaths (Dressup statt umhuellter Operation) senkt die Zellen auf die Werkzeugunterseite ab. Fuer Flach- und Kugelfraeser sind auch Rampen geschlossen geloest, fuer Torus- und Kegelform per Bisektion; Boegen als Sehnen (Pfeilhoehe 0.003 mm), Bohrzyklen samt Positionierbewegungen.
- **Werkzeugformen:** endmill, ballend, bullnose, drill (Spitzenwinkel), chamfer, v-bit (Winkel und Spitzendurchmesser). Thread-mill, Tap und Tapping werden uebersprungen (Warnung `sim_operation_skipped`), bei ausdruecklicher Auswahl mit `unsupported_feature` abgelehnt.
- **Ergebnis `data.simulation`:** `removed_volume_mm3`; `remaining_on_part` (max, Mittel, Volumen, Flaeche ueber Toleranz, bis zu 5 Orte); `remaining_outside_part` (Aufmass neben der Teilprojektion, Abfall, Lochkerne; kein Fehler); `gouges` (Tiefe, Volumen, Flaeche, Orte mit Operation); `rapid_through_material`; `deeper_than_cutting_edge`; `shank_collisions`; Aufloesung, Gitter, Laufzeit, Genauigkeitshinweis. Gouge, Eilgang im Material und Schaftkollision sind Fehler (`ok=false`); Restmaterial ist nur Information. Ohne `simulate` aendert sich nichts; der Export ruft die Simulation nicht auf.
- **Toleranzen:** 0.05 mm Tiefe; bei Gouge und Eilgang darf das Werkzeug seitlich 0.02 mm streifen (Tessellierung, Bahntoleranz).
- **Schaft und Halter:** Schaft nur, wenn das Toolbit `CuttingEdgeHeight` und `ShankDiameter` hat und der Schaft dicker als die Schneide ist; sonst faengt die Pruefung "tiefer als Schneidenlaenge" den Fall ab (Bohrer ohne Schneidenlaenge: nicht geprueft). Halter, Spannmittel und Fixtures werden nicht geprueft (Toolbits haben keine Halterform).
- **Grenzen:** Ein Hoehenfeld kennt keine Hinterschneidungen; Seitenbohrungen und Ueberhaenge werden gemeldet (Hinweis in `notes`), aber nicht simuliert. Strukturen schmaler als die Aufloesung koennen fehlen; Flaechen und Volumina sind um etwa Randlaenge x halbe Aufloesung unsicher. Mehrere Fixtures werden einmal simuliert. Kein Maschinenmodell, keine Abdraengung. Kein Bild oder Netz des Ergebnisses (`cam_check` bleibt ohne Schreibzugriff).
- **Schranken:** automatische Aufloesung ab 0.1 mm (etwa 400.000 Zellen, groeber bei viel Weg), hoechstens 4 Mio. Zellen und 1 Mio. Bewegungen, Zeitbudget 240 s (danach `complete=false` und Warnung `sim_incomplete`); `check_job` ist ein Langlaeufer (600 s).
- **Nachweis:** `tests/stagef_cam_sim.py` gruen auf beiden Versionen. Kern (freecadcmd): Planfraesen entfernt exakt 40x30x2 mm3; Taschenecken r^2(1-pi/4); Kugelnut gegen Kreisabschnitt (-0.0007 %); Bohrkegel; Gouge 1 mm; Eilgang; Schaft; Rampen gegen Abtastung (hoechstens 0.0012 mm). MCP mit echten Jobs: Planfraesen (Abtrag + Rest = 4800 mm3; FreeCADs Zickzack laesst 26.39 mm2 Randstreifen, Brute Force aus dem G-Code 26.41), Tasche (11.49 = 11.49 mm2 statt 5.37 mm2 nur Ecken, weil ohne Wandschlichtgang), 1 mm zu tief -> Gouge 1.0 mm, Bohren, uebersprungenes Gewindefraesen, Dressup, Innenkontur, Kugelschlichten einer Kuppel. Laufzeit der Simulation 0.1-4 s; 480.000 Zellen mit 600 Rampen ueber 400 mm in 3-5 s. Regression: `tests/stage13e_cam_reference.py` (mit Gouge-Pruefung) auf beiden Versionen gruen, Host 202 Tests OK (2 uebersprungen). Nicht geprueft: Linux, sehr grosse Jobs (nahe an den Schranken), Schaftfall ueber MCP.
- **Befund:** `cam_edit_operation` mit `final_depth_mm` unter dem Taschenboden aenderte in der Probe den Pfad einer Tasche nicht (vermutlich begrenzt FreeCAD auf die Flaeche; nicht naeher untersucht).
