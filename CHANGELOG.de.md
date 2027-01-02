# Changelog

[English](CHANGELOG.md) | **Deutsch**

Alle relevanten Aenderungen am FreeCAD-MCP-Server, je abgeschlossenem Schritt
(Stufe, Teilstufe oder Wartungsschritt). Neueste Eintraege stehen oben; jeder
Eintrag nennt Datum, Commit/Tag (sofern vorhanden), neue Funktionen, geaenderte
Vertraege/Verhalten, Fehlerbehebungen und den Pruefnachweis in Kurzform.
Ausfuehrliche Laufdaten: [memory.md](memory.de.md); Vertraege: [docs/CONTRACTS.md](docs/CONTRACTS.de.md).

Kategorien: **Neu** (Tools/Optionen), **Geaendert** (Vertrag/Verhalten, Migrationen
markiert), **Behoben** (Fehler mit Ursache), **Tests**, **Doku**.

## 2027-01-02 - Demos 09-20 zu den neuen Werkzeugpaketen

- **Doku:** Demos 09-20 mit Skripten, Bildern und GIFs (Zahnraeder, Moebel, Haus, Stahl-Vordach, Motor, Ventile,
  Motorantrieb, Federn und Dichtungen, 3D-Druck, Laser-Kasten, Daecher und Treppen), gelistet in
  [demos/README.de.md](demos/README.de.md).
- **Tests:** jede Demo lief auf FreeCAD 1.1.4 (Windows); nicht auf 26.3.0 oder Linux, Prompts nicht ausprobiert.
- **Offen:** von den Demos gefundene Werkzeugfehler, siehe [memory.md](memory.de.md); Demo 13 und 19 sind deshalb
  reduziert.

## 2027-01-02 - Dachausbauten, gewendelte Treppen, Fraes-Bruecke (nicht veroeffentlicht)

- **Neue Tools** (370 mit allen Opt-in-Sets, Standard 233 unveraendert): `roof_window_create`, `roof_dormer_create`,
  `roof_covering_create`, `stair_create`, `crank_inline_create`, `wood_milling_create`.
- **Neue Optionen:** `roof_frame_create` mit Pult-, Walm-, Krueppelwalm-, Mansard- und Flachdach und Kehlbalken;
  `wood_joint` Art `biscuit` (Lamello); `cabinet_check` prueft Lochabstaende (`min_edge`, `min_web`, `min_wall`);
  `print_split` mit `connector="dovetail"`.
- **Behoben:** Giebelwaende (und BIM-Waende aus dem Code) scheiterten, wenn das Zieldokument nicht das aktive war, weil
  die Arch- und Draft-Aufrufe von FreeCAD im aktiven Dokument bauen.
- **Tests:** Ergebnisse in [memory.de.md](memory.de.md).
- Grenzen: Fraes-Schnittwerte sind Startwerte, keine Maschine gelaufen; Gaubendaecher werden nicht eingedeckt;
  Brechpfetten beim Mansarddach brauchen Stuetzen oder Waende.

## 2027-01-02 - Toolsets fuer Maschinenelemente und Werkstatt (nicht veroeffentlicht)

- **Neu:** Opt-in-Toolsets `drivetrain` (6 Tools), `springs` (4), `valve` (3), `emotor` (4), `engine` (6), `woodwork` (6),
  `carpentry` (5), `steelwork` (6), `printing` (7) und `laser` (7); Anleitung [docs/WORKSHOP.de.md](docs/WORKSHOP.de.md),
  Skills `machine-elements`, `woodworking`, `steelwork`; `laser-cutting` und `printing` erweitert. Die Standard-Toolzahl
  (233) bleibt, 364 mit allen Opt-in-Sets.
- **Behoben waehrend der Entwicklung:** Tools, deren Name nicht mit dem Toolset-Namen beginnt (`shaft_`, `motor_`,
  `steel_`, `print_` und andere), wurden standardmaessig angeboten; die Hosttests haben es vor einem Release gefunden.
- **Tests:** Ergebnisse in [memory.de.md](memory.de.md).
- Grenzen: Festigkeits-, Last- und Lebensdauerwerte sind Schaetzungen, kein Nachweis; Tabellenwerte sind nicht gegen
  Normen geprueft.

## 2027-01-02 - Zahnrad-Toolset (noch nicht veröffentlicht)

- **Neu:** Opt-in-Toolset `gear` mit sieben Werkzeugen: `gear_design`, `gear_create`, `gear_create_pair`,
  `gear_create_planetary`, `gear_check`, `gear_data_table`, `gear_create_wheel`; `part_regenerate` baut Räder und
  Antriebsräder neu. Anleitung [docs/GEARS.de.md](docs/GEARS.de.md), Skill `gears` neu gefasst. Die Standard-Toolzahl
  (233) bleibt.
- **Geändert:** Die Werkzeugsuche führt "gear"/"Zahnrad" zu den Zahnradwerkzeugen statt zu "helix".
- **Behoben:** `call_function` nimmt Modul- und Funktionsnamen nur noch als Positionsargumente, damit ein
  Werkzeugargument namens `module` nicht mehr kollidiert. Während der Entwicklung: Hohlradzähne waren ein halbes Modul zu
  lang (Werkzeugbögen auf falschem Radius), Innenpaare klemmten, bis die Hohlradzähne gekürzt wurden.
- **Während der Entwicklung behoben:** Schrägzähne aus einem Sweep brauchten auf FreeCAD 26.3 über 10 Minuten; sie entstehen
  jetzt als Loft durch gedrehte Querschnitte (Pfeilradhälften vernäht), auf beiden Versionen gleich schnell.
- **Tests:** 221 Hosttests (2 übersprungen); `tests/live_gears.py` über MCP unter Windows, FreeCAD 1.1.4 (188 s) und
  26.3.0 (216 s), neues Gate in `release_check.py`.
- **Offen:** Kegel- und Schneckenräder, Toleranzen, vollständiger Festigkeitsnachweis; nicht unter Linux gelaufen.

## 2027-01-01 - Demo 8: Zweigang-Getriebe

- **Neu:** `demos/08_two_speed_gearbox` (schraegverzahnte Evolventenraeder, Wellen, Lager, Gehaeuse, Zahnfuss-FEM,
  Handrechnung, Bewegungs-GIF, FEM-Bild). Zahnraddaten aus der oeffentlichen WatchYourSTEP-Aufgabe. Keine Aenderung an Server oder Addon.
- **Tests:** `run.py`, `fem.py`, `strength.py` unter Windows, FreeCAD 1.1.4, Server und Addon vom Tag v2.10.0 durchgelaufen:
  33 Teile, drei Zahnradpaare ohne Durchdringung, Zahnfuss-Vergleichsspannung 125/166/128/155 MPa. Nicht auf 26.3.0,
  Linux oder 2.10.1 gelaufen.
  `animation.py` hat die 74 Bilder ebenso erzeugt; das fertige GIF wurde daraus mit seinem `save_gif` zusammengesetzt.

## 2027-01-01 - Release-Pruefung fuer 2.10.1

- **Veroeffentlicht:** Tag `v2.10.1` auf d489098; GitHub-Release, PyPI und MCP-Registry, danach nachgeprueft.
- **Behoben:** `tests/freecad_integration.py` ueberschrieb das FEM-Netz-Zeitlimit seit der Aufteilung im alten Modul.
- **Tests:** Windows 86 bestanden / 1 rot (dieser Test, behoben und gruen wiederholt) / Ruff uebersprungen; Linux 85 / 2 / 1; Stage 12 66/66 auf allen vier Runtimes.
- **Offen:** Unter Linux stuerzt die FreeCAD-26.3.0-Testinstanz mit Addon manchmal ab (Segfault; auch mit dem Addon 2.10.0; ohne Addon 0 von 3 Starts). Das ist die Ursache der frueheren `stagea3_token`-Fehler; warum es abstuerzt, ist unbekannt.

## 2027-01-01 - Dokumentation englisch mit deutscher Fassung

- **Geaendert:** Die Seiten unter `docs/` sind jetzt englisch (`X.md`); die bisherigen deutschen Texte liegen als `X.de.md` daneben. Jede Seite hat oben die Umschaltzeile wie das README. Deutsche Seiten und `README.de.md` verlinken auf die deutschen Fassungen. `CHANGELOG.md`, `memory.md`, `AGENTS.md` und `Notice.md` ebenso; `docs/archive/` bleibt deutsch.
- **Neu:** `scripts/generate_tool_docs.py` schreibt zusaetzlich `docs/TOOLS.de.md` (Rahmen deutsch, Tool-Beschreibungen wie im Server englisch).
- **Behoben:** Der Linux-Sprunglink in beiden READMEs zeigte ins Leere; in `docs/LINUX.de.md` fehlten drei Tabellenzeilen.
- **Tests:** Konsistenz- und Anleitungstests; Pruefung aller relativen Links und Anker.

## 2027-01-01 - Release 2.10.1: Wartbarkeit Schritte 6 und 7

- **Geaendert:** interne Helfer von `part_ops`, `bim_ops`, `cam_ops`, `partdesign_ops`, `fem_ops`, `techdraw_ops` und
  `assembly_ops` nach `*_support.py` verschoben; Definitionen unveraendert, RPC-Oberflaeche unveraendert.
- **Neu:** `freecad-smoke` auch unter Linux (gruen auf 1.1.4 und 26.3.0), macOS als Versuch; `release-dry-run` prueft
  Paketweg und Signaturpruefung ohne Veroeffentlichung (gruen); Actions angehoben (PRs 7, 8, 9).
- **Behoben:** Beenden der Testinstanz unter macOS (EPERM).

## 2027-01-01 - Wartbarkeit Schritt 5: Tool-Uebersicht und Zahlenpruefung (noch nicht veroeffentlicht)

- **Neu:** `scripts/generate_tool_docs.py` erzeugt `docs/TOOLS.md`; Hosttests pruefen, dass die Datei aktuell ist, und
  die genannten Zahlen fuer Blech, Koordination und Skills.
- **Behoben:** veraltete Toolzahlen in den Texten zu Blech (239 statt 245), Koordination (234/214/233 statt 237) und
  der Summe aller Opt-in-Sets (287 statt 291; mit Blech 303).
- **Tests:** 209 Hosttests.

## 2027-01-01 - Wartbarkeit Schritt 4: README gekuerzt (noch nicht veroeffentlicht)

- **Geaendert:** README (de/en) von rund 890 auf 540 bzw. 510 Zeilen; Toolsets, Linux/ohne Fenster und Mehrere Agenten
  in eigene Seiten (`docs/TOOLSETS*.md`, `docs/LINUX*.md`, `docs/MULTI_AGENT*.md`), Testablauf in `tests/README.md`,
  Toollisten nach `docs/TOOLS.md` (Schritt 5). Benutzerhandbuch: Skills und Neues seit 2.10.0.
- **Tests:** 206 Hosttests.

## 2027-01-01 - Wartbarkeit Schritt 3: Dokumentation geordnet (noch nicht veroeffentlicht)

- **Neu:** `docs/README.md` (Inhalt), `docs/ARCHITECTURE.md`.
- **Geaendert:** Release-Notizen liegen in `docs/releases/`; AUDIT, CI_PLAN, V2_CONTRACT, ACCEPTANCE, COVERAGE in
  `docs/archive/`. Verweise angepasst.

## 2027-01-01 - Wartbarkeit Schritt 2: Testhelfer und Namen (noch nicht veroeffentlicht)

- **Neu:** `tests/freecad_instance.py` startet Testinstanzen und wartet, bis die Bruecke antwortet; `tests/README.md`.
- **Geaendert:** Live-Pruefungen heissen `tests/live_<bereich>_<thema>.py` (Zuordnung zu den alten Namen in `tests/README.md`).
- **Tests:** 206 Hosttests; auf 1.1.4 die drei Agenten-Pruefungen, Gelenkbewegung, Ausdruecke und der Parallellaeufer (2 Gates).

## 2027-01-01 - Wartbarkeit Schritt 1: Verbindungsgrund (noch nicht veroeffentlicht)

- **Neu:** `connect` und Verbindungsfehler nennen den Grund (abgelehnt, keine Antwort innerhalb der Zeitgrenze, sonstiger).
- **Behoben (Test):** `start_bridge.FCMacro` meldete auch dann "bereit", wenn der Server nicht starten konnte.
- **Tests:** zwei neue Hosttests; 206 gruen (2 uebersprungen).

## 2027-01-01 - Release 2.10.0

- Version 2.10.0 in `pyproject.toml`, `package.xml`, `server.json`; READMEs und `docs/releases/RELEASE_2.10.0.md`.
- Release-Check auf 1.1.4 und 26.3.0: Windows 87/0, Linux/WSL2 86/1 (`stagea3_token` 26.3.0 sporadisch, danach 8/8 einzeln).
- Behoben: ungenutzter Import in `motion_study.py` (GitHub-Ruff rot).

## 2027-01-01 - Zeichnungspruefung, GD&T, Bewegung mit Loeser, Farben, Abbrechen, zehn Skills

- **Neu:** `techdraw_inspect_page(check=true)` meldet fehlende Bohrungs-/Zapfenpositionen, doppelte Masse, geschlossene
  Ketten, Langloecher, Fasen/Winkel, Textueberlappung, unbenannte Gewinde, fehlende Bezuege (Heuristik).
- **Neu:** GD&T-Symbole folgen ihrer Ansicht, Materialbedingungen M/L, Oberflaechenzeichen.
- **Neu:** Bewegungspruefung mit `motion.solver` (Gelenkketten ueber den Assembly-Loeser), `clearance`, `trace`;
  `assembly_create_joint` warnt, wenn Drehgelenke trotz Erfolg offen bleiben.
- **Neu:** Flaechenfarben bleiben bei den Modellierschritten des Servers erhalten.
- **Geaendert:** `cancel_job` bricht laufende Stapel-, Kollisions-, Studien- und Exportlaeufe zwischen zwei Schritten ab;
  ohne `job_id` den laufenden Aufruf. Der Bruecken-Server bearbeitet Anfragen in Threads. Ein einzelner CAD-Kernaufruf
  laesst sich nicht abbrechen.
- **Neu:** Skills drawing-review, tolerancing, motion-study, weldment, assembly-instructions, laser-cutting,
  milling-design, screw-joints, manufacturing-handover, scan-rebuild (29 Skills).
- **Behoben:** STEP-Export einer Baugruppe verlor die Bauteilnamen; zweites gleiches Normteil warnt jetzt (eigene
  Stuecklistenzeile).
- **Tests:** neue Gates `stagef_drawing_review`, `stagef_linkage`, `stagef_colour_cancel`.

## 2027-01-01 - Flaechen, Text auf Freiformflaechen, Pressenkollision 

- **Behoben:** `part_surface blend` meldete bei manchen Kantenlagen und bei geschlossenen Kanten Erfolg, obwohl die
  Flaeche weit ueber die Kanten hinausschoss (bis 117 mm bei 30-mm-Teilen, auch in 2.9.0). Der Blend wird jetzt aus
  Querschnittskurven aufgebaut; geschlossene Kanten (beide) gehen, gefaltete Ergebnisse werden abgelehnt.
- **Neu:** `trim` behaelt das ganze zusammenhaengende Stueck einer mehrteiligen Flaeche, projiziert mit `direction` eine
  Skizze/Kurve, trimmt mit `keep_tool` zwei Flaechen gegenseitig und vernaeht sie.
- **Neu:** tangentiale Fuellflaechen lassen sich mit `part_regenerate` neu aufbauen; Wiederzuordnung der Kanten im
  Objektkoordinatensystem (auch nach Drehen und Groessenaenderung).
- **Neu:** `part_shapestring` praegt/graviert auf Freiformflaechen (konstante Tiefe; nicht `editable`, aber
  `part_regenerate`); abgelehnt bei mehr als 60 Grad Flaechendrehung; 4-22 s je kurzem Wort.
- **Neu:** `sheetmetal_bend_table(press_brake=...)`: Kollision je Biegeschritt gegen Stempel, Matrize und Balken, nur
  parallele Biegungen, sonst `not_checked`.
- **Tests:** neue Gates `stagef_shaping`, `stagef_freeform_text`, `stagef_press` (in `release_check`); Ergebnisse in
  `memory.md`. README-Tippfehler in der Vergleichstabelle behoben.

## 2026-12-31 - Release 2.9.0

- Version 2.9.0 in `pyproject.toml`, `package.xml`, `server.json`; READMEs und `docs/releases/RELEASE_2.9.0.md`.
- **Tests:** Release-Check mit zwei Stage-12-Durchgaengen unter Windows und Linux/WSL2, FreeCAD 1.1.4 und 26.3.0:
  Host 204, nativ 155/155, Stage 12 66/66, Smoke 9/9. Drei Gates fielen im Gesamtlauf je einmal aus (Zeitueberschreitung
  bzw. Bridge nicht erreichbar) und bestanden unveraendert einzeln; Ursache unter Linux nicht gefunden. Details in
  `docs/releases/RELEASE_2.9.0.md`.
- Veroeffentlicht: Tag `v2.9.0` auf 678f607; GitHub-Release mit Wheel, sdist und SHA256SUMS; PyPI und MCP-Registry 2.9.0
  nachgeprueft.

## 2026-12-31 - Text und Gravur, Freiform, Flaechenwerkzeuge, Fehler aus dem Durchspielen der Skills (noch nicht veroeffentlicht)

**Neu** (ein Standard-Werkzeug, jetzt 233; zwei Skills, jetzt 19)

- `part_spline`: 3D-Spline durch 2..1000 Punkte (interpolieren oder annaehern, geschlossen, Endtangenten).
- `part_shapestring`: bis 20 Zeilen, `line_spacing`, `angle`, `align_x`, `align_y`, `editable` (ebene Flaechen und aeussere
  Zylinderflaechen; spaetere Aenderungen, die den Text ungueltig machen, werden abgelehnt und zurueckgenommen).
- `part_loft` mit `guide_names` (Kurvennetz, 1..16 Fuehrungskurven); `part_sweep` mit bis zu 3 `guide_names` und `guide_mode`.
- `part_surface`: `kind=fit` (Punktwolke/Netz), `filling` mit `guides`; `part_validate`: Kruemmung, Stetigkeit, Kontrollpunkte,
  Pruefung der Fuehrungskurven; `part_regenerate` aendert Splines und Punktflaechen; `capture_view(shading="zebra"|"curvature")`.
- Skills `freeform` und `lettering`.

**Geaendert**

- Zeilenumbruch in `part_shapestring` erzeugt eine neue Zeile (bisher abgelehnt).
- `part_sew` naeht auch Schalen und Flaechen-Compounds (z. B. STEP/IGES-Importe).
- `fem_check` meldet `mesh_outdated` nach Geometrieaenderungen; `fem_solve` verlangt dann neues Vernetzen.
- `bim_inspect` nennt bei Raeumen `area_m2`; `bim_import_ifc` zaehlt alle Formen mit Flaechen.

**Behoben**

- BIM: Raum brach nach Schichtmaterial (Flaechennummern der Waende); Satteldach im IFC-Export mit nur einem Drittel Volumen.
- FEM: `stale` blieb nach Geometrieaenderungen `false`.
- `manage_configurations import_table`: formatierte leere Zellen in XLSX.
- `cam_delete`: falscher Hinweis in der Vorschau.
- CAM: Operationen anlegen/aendern (z. B. 3D-Oberflaeche) brach unter Linux nach 30 s ab, obwohl FreeCAD weiterrechnete;
  die Frist ist jetzt 600 s (trat schon mit dem letzten Commit auf).
- 17 vorhandene Skills an echten Aufgaben durchgespielt und korrigiert; im Zahnrad-Skill war die Reihenfolge falsch.

**Tests**: neue Gates `stagef_text`, `stagef_freeform`, `stagef_surfaces`, `stagef_gaps` und die Parametrik-Gates in
`release_check.py`; der Lauf nutzt ein eigenes FreeCAD-Profil, damit kein installiertes Addon den Arbeitsstand ueberdeckt.

## 2026-12-31 - Luecken aus dem Durchspielen der Skills (noch nicht veroeffentlicht)

**Neu**

- `preview_delete` / `delete_objects`: `features_only=true` loescht einzelne PartDesign-Features; das folgende Feature wird auf
  dem vorherigen neu aufgebaut, `blockers` nennt, was das Feature noch benutzt.
- `assembly_check_collisions`: `motion.max_seconds` (Standard 540); Ergebnis mit `complete`, `within_limits`, `limit_violations`.
- `assembly_inspect`: `position` und `limits_exceeded` bei Gelenken mit Grenzen.

**Geaendert** (nur zusaetzliche Angaben, keine neue Ablehnung bisher gueltiger Aufrufe ausser dem Ausdruck unten)

- `assembly_set_component_pose` warnt, wenn die Pose eine Gelenkgrenze ueberschreitet (setzt sie weiterhin).
- Pocket, Groove, Subtractive Loft/Pipe ohne Volumenaenderung melden eine Warnung.
- `set_expression` auf `AttachmentOffset` eines nicht befestigten Objekts wird abgelehnt (`invalid_arguments`); bisher wirkungslos.
- Kollisionspruefungen duerfen 600 s laufen.

**Behoben**

- Huellmasse (`get_mass_properties`, Batch `expect`, Parameterstudie, TechDraw `source_bbox_mm`) und der Vorfilter der
  Kollisionspruefung nutzten `BoundBox` (folgt der Darstellungs-Triangulierung: 80er Scheibe 79,88).
- Ein neues Feature in einem gefaerbten Body erschien grau.

**Tests**: neues Gate `tests/stagef_bugfixes.py` auf 1.1.4 und 26.3.0 (in `release_check.py` aufgenommen).

## 2026-12-31 - Skills, Konfigurationen und Parameter, Ausdruecke beim Erzeugen (noch nicht veroeffentlicht)

**Neu** (drei Standard-Werkzeuge, jetzt 232)

- `get_skill`: 17 Skills abrufbar (13 neu, 4 bestehende ausgebaut); auch ueber den Prompt `freecad_workflow`.
- `manage_configurations`: `list`, `save`, `apply`, `delete`, `export` (STEP/STL je Variante), `import_table` (CSV/XLSX);
  unterdrueckte PartDesign-Features je Konfiguration.
- `manage_parameters`: `list`, `promote`, `set_range`, `check_ranges`.
- `run_parameter_study`: Ergebnisgroessen `mass_kg` (mit `density_kg_m3`) und `interference_volume_mm3` (mit `other_object`).
- `{"expression": ...}` fuer Masse von Pad, Pocket, Revolution, Groove, Hole, Lochbild, Fillet, Chamfer, Thickness,
  Linear-/Polarmuster und `partdesign_edit_feature`, auch in `execute_batch` (dort ohne Hole-Lochbild, Thickness, Edit).

**Geaendert**

- `partdesign_edit_feature` lehnt eine Zahl auf ein ausdrucksgebundenes Mass mit `expression_driven` ab (vorher wirkungslos).
- `edit_varset` haelt gespeicherte Wertebereiche ein. `set_properties`, `set_expression` und Spreadsheet-Schreiben nicht.

**Behoben**

- PLY- und PCD-Punktwolken liessen sich nicht importieren (`Unknown ending`), auch im zuvor gepushten Stand `2dcd254`:
  `Points.Points.read` kann nur ASC; jetzt `Points.insert`.

**Tests** (FreeCAD 1.1.4, Windows): Host-Tests gruen; Gates `stagef_parameters`, `stagef_expressions`, `stagef_options` auf 1.1.4 und 26.3.0; Stage 12 PartDesign, Draft, Mesh 7/7 (1.1.4).

## 2026-12-30 - Biegeradien je Biegung, Normteile aus der Bohrung, Punktwolke, Gerber, MJCF (noch nicht veroeffentlicht)

**Neu** (keine neuen Werkzeuge, nur Argumente und Formate)

- `sheetmetal_create_shape` `radii_mm`: eigener Innenradius je Biegung. Die Form entsteht dann aus Grundplatte und Laschen;
  Ecken zwischen Features bleiben offen, obere Box-Laschen stehen je Ende 1 mm zurueck.
- `part_standard`: `seat`/`seat_offset` (Groesse und Schraubenlaenge aus der Bohrung), ISO 7380-1, ISO 4026, ISO 4035,
  ISO 7093-1, Lager 63xx/68xx/69xx. `size` ist mit `seat` optional.
- `exchange_import`/`exchange_export`: Punktwolken XYZ/PLY/PCD, Gerber-Umriss; Export MJCF. `mesh_inspect` `compare_to`.

## 2026-12-30 - README: Vergleich mit anderen CAD-MCP-Servern

- Neuer, eingeklappter Abschnitt in README.md und README.de.md, nur zur Orientierung. Fremdangaben vorher gegen deren
  Quellen geprueft (Dokumentation und Quelltext, keine Ausfuehrung).

## 2026-12-30 - Release 2.8.0 veroeffentlicht

GitHub v2.8.0 auf 4667e68 mit Wheel, sdist und SHA256SUMS; PyPI 2.8.0 und MCP-Registry 2.8.0 nachgeprueft; test, codeql
und freecad-smoke gruen.

## 2026-12-30 - Release 2.8.0: Abschlusspruefung

- Windows (1.1.4, 26.3.0): 61 Schritte gruen; Ruff meldete vier ungenutzte Namen (behoben, erneut gruen).
- Linux/WSL2: 58 gruen, 3 rot: `stagef_cam_sim` suchte `freecadcmd` am Windows-Ort (Test korrigiert, beide Versionen
  gruen), `stagea3_token` einmal Verbindungsfehler auf 26.3.0 (danach 3/3 gruen). Kein neuer Gesamtlauf.

## 2026-12-30 - Release 2.8.0 vorbereitet

Version 2.8.0 (Text: docs/releases/RELEASE_2.8.0.md). Gesamtlauf Windows und Linux folgt; noch nicht veroeffentlicht.

## 2026-12-30 - Lueckenplan L12: FEM-Kontakt (fuer 2.8.0)

- **Neu:** `fem_create_mesh` mit `joint="separate"` und Randbedingung `contact` (Abheben, Gleiten, Reibung); nur
  statisch, nur ebene Flaechen ohne Spalt. Ergebnisse werden nur geladen, wenn die Auflagerkraefte zur Last passen.
- **Behoben:** `reaction_forces`/`reaction_sum_n` enthielten bei mehreren Lastschritten (z. B. `yield_curve`) jeden
  Schritt und waren dadurch zu gross (betraf auch 2.7.0).
- **Grenzen:** Abheben konvergiert langsam und bei feinem Netz schwerer; keine Festigkeitsfreigabe (docs/FEM.md).
- **Tests:** `stagef_fem_contact` gegen Handrechnung (1.1.4, 26.3.0, Windows; auf main 1.1.4); Host 203 OK.

## 2026-12-30 - Lueckenplan L7: Tool-Suche auf Deutsch und mit fremden Begriffen (fuer 2.8.0)

- **Geaendert:** `find_tools` (Suchmodus) versteht deutsche Anfragen (auch zusammengesetzte Woerter und Umlaute) und
  Begriffe aus anderen CAD-Programmen (`vocabulary.py`).
- **Messung** (richtiges Tool unter den ersten fuenf, je 40 unabhaengig geschriebene Anfragen vor der letzten
  Ergaenzung): Deutsch 28/40 (vorher 2), Englisch 38/40 (vorher 32). `scripts/measure_tool_search.py` unveraendert
  29/30 und 28/30. Freie deutsche Formulierungen werden weiterhin nicht immer getroffen.
- **Standard:** unveraendert volle Liste (229 Tools, rund 577 kB; `search` rund 167 kB).
- **Tests:** `test_tool_search_wording`; Host 203 OK.

## 2026-12-30 - Lueckenplan L11: CAM-Abtragssimulation (fuer 2.8.0)

- **Neu:** `cam_check` mit `simulate`, `resolution_mm`, `operations`: Materialabtrag als Hoehenfeld; meldet Restmaterial
  gegen das Modell, Verletzungen, Eilgaenge durch Material, zu tiefe Schnitte und Schaftkollisionen.
- **Grenzen:** keine Hinterschneidungen, kein Halter und keine Spannmittel, Genauigkeit haengt von der Aufloesung ab;
  Gewindefraeser und Tapping werden nicht simuliert.
- **Tests:** `stagef_cam_sim` und `stage13e_cam_reference` (1.1.4, 26.3.0, Windows). Ein Lauf lief unter Parallellast
  in einen Timeout, die Wiederholung bestand (92 s).

## 2026-12-30 - Lueckenplan L13: USD und Rhino (fuer 2.8.0)

- **Neu:** `exchange_export` mit `format=usd` (ASCII-USD ohne Zusatzbibliothek; Netz je Solid, Hierarchie, Namen,
  Farben, mm, Z oben). Kein USD-Import.
- **Neu:** `exchange_export`/`exchange_import` mit `format=3dm` (Rhino, nur Dreiecksnetze; Container als Layer). Braucht
  die optionale Bibliothek `rhino3dm` (`FREECAD_MCP_PYLIBS`), sonst klare Fehlermeldung. Keine NURBS/BRep.
- **Tests:** `stagef_drawing_exchange` (1.1.4, 26.3.0, Windows; USD mit `usd-core` geprueft); Host 202 OK.

## 2026-12-30 - Lueckenplan L2-L5 und L8 (fuer 2.8.0)

- **Neu:** `techdraw_inspect_page(check=true)` meldet Fehlendes fuer die Fertigung und Fehler auf dem Blatt (fehlende
  Gesamtmasse, Kreise ohne Durchmesser, verlorene Masse, Ueberlappungen, Schriftfeld); teils Heuristik, mit Angabe des
  nicht Geprueften.
- **Neu:** `sheetmetal_bend_table` mit Schenkellaenge, Biegelinie im Zuschnitt und Vorschlag zur Biegereihenfolge
  (Faustregel, keine Kollisionspruefung mit der Presse).
- **Neu:** `part_regenerate` auch fuer Normteile (kind/size/length), Schweissraupen (a_mm) und Uebergangsflaechen.
- **Neu:** `part_surface kind=points`: glatte Flaeche durch ein Punktgitter (Freiform), mit `thickness` als Koerper.
- **Behoben:** `part_surface blend` scheiterte zwischen gekruemmten oder versetzten Flaechen oft an G1 (Spalt bis 0,3 mm);
  Loeser jetzt mit mehr Stuetzpunkten und zweitem Versuch.
- **Tests:** `stagef_options` (1.1.4, 26.3.0) mit geneigtem Koerper und "neu erzeugen"; `stagef_drawing_check`,
  `stagef_sheetmetal` (1.1.4, 26.3.0, Windows); Host 202 OK. Linux folgt im Gesamtlauf.

## 2026-12-30 - Release 2.7.0 veroeffentlicht

- GitHub-Release `v2.7.0` (Tag auf 3f81e85) mit Wheel, sdist und `SHA256SUMS.txt`; PyPI `freecad-mcp-server` 2.7.0
  (Pruefsummen gleich den Release-Dateien); MCP-Registry 2.7.0 als neueste Version.

## 2026-12-30 - Release 2.7.0: Abschlusspruefung

- Stand 6ac58e1: Release-Check Windows 56/56 und Linux/WSL2 55 bestanden, 0 Fehler, 1 uebersprungen (ruff dort nicht
  installiert), jeweils FreeCAD 1.1.4 und 26.3.0; echtes Blech-Gate auf allen vier Kombinationen; GitHub-Workflow
  `freecad-smoke` (Lauf 52712499818) gruen. Die fruehere Linux-Meldung "Connection refused" trat nicht wieder auf.

## 2026-12-30 - Release 2.7.0 vorbereitet

- Version 2.7.0 (`pyproject.toml`, `package.xml`, `server.json`), Release-Text `docs/releases/RELEASE_2.7.0.md` mit den
  Einschraenkungen der Normteile (nicht gegen die Normblaetter geprueft); Hinweis auch in README und Toolbeschreibung.

## 2026-12-30 - Normteilmasse abgeglichen

- **Geprueft:** die Tabellenwerte von `part_standard` gegen oeffentliche Seiten (fasten.it, boltsparts, wermac,
  torqbolt, Westfield, igus, Kinex, MROSupply, Ganter), nicht gegen die Normblaetter. Alle Werte passen; einzelne
  widersprechende Seitenangaben (M6/M16-Mutter, M10-Scheibe, Lager 6205) stehen gegen jeweils mindestens zwei andere
  Quellen oder sind offensichtliche Tippfehler. Nur eine Quelle: ISO 4762, Stift-Durchmesser, Passfedern ab 14x9
  (dort eine zurueckgezogene Ausgabe von 1968). DIN 7991 ist zurueckgezogen (Nachfolger ISO 10642).
- **Geaendert:** Innensechskant-Tiefe der Senkschrauben aus der Tabelle (vorher geschaetzt 0,6 x Kopfhoehe).
- **Tests:** FreeCAD 1.1.4 und 26.3.0 (Windows): nativer Test aller Normteilgroessen, Gate stagef_options, Ruff gruen.

## 2026-12-30 - Gesamtlauf: Zeitlimit der Blech-Werkzeuge

- **Behoben:** Die `sheetmetal_*`-Aufrufe, die Geometrie erzeugen, duerfen jetzt 600 s statt 30 s dauern (Host und Addon).
  Ursache: auf FreeCAD 26.3.0 unter Windows brauchen die booleschen Operationen des SheetMetal-Add-ons (0.8.31) je Hat-/Box-Form rund
  30 s (1.1.4 unter 1 s); der Aufruf endete mit `transport_error`, Zustand unbekannt. Die Laufzeit selbst bleibt.
- **Tests:** Gesamtlauf Windows 56/56 (1.1.4 und 26.3.0, vor dieser Korrektur; Blech-Gate dort nur ohne Add-on).
  Danach echtes Blech-Gate gruen: 1.1.4 (143 s), 26.3.0 (1077 s).
- **Linux/WSL2 (beide Versionen):** 53 Schritte gruen, Ruff uebersprungen (nicht installiert, unter Windows gruen),
  `stagea2_locks` und `stagea3_token` auf 26.3.0 einmal "Connection refused", danach einzeln je zweimal gruen (Ursache
  nicht geklaert). Echtes Blech-Gate gruen: 1.1.4 (59 s), 26.3.0 (85 s); die lange Laufzeit betrifft also nur Windows.

## 2026-12-30 - Plan Block C: Normteile, Schweissnaehte, Freiform

- **Neu:** `part_standard` baut Zylinder-, Sechskant- und Senkschrauben (ISO 4762, ISO 4017, DIN 7991), Muttern
  (ISO 4032), Scheiben (ISO 7089), Rillenkugellager, Passfedern (DIN 6885 A) und Zylinderstifte (ISO 2338) aus im Addon
  eingetragenen Nennmassen; keine fremden Dateien, keine Downloads. Grenzen: kein Gewinde, Lager vereinfacht, Masse vor
  einer Fertigung gegen die Norm pruefen.
- **Neu:** `part_weld` erzeugt Kehlnaehte als Koerper an der Beruehrlinie zweier Flaechen mit Nahtliste (a, Schenkel,
  Laenge, Volumen, Stahlgewicht), auf Wunsch als Spreadsheet. Keine Nahtvorbereitung, kein Festigkeitsnachweis.
- **Neu:** `part_surface` `blend` (Uebergangsflaeche G1 oder G2 zwischen je einer Kante zweier Flaechen), `untrim` und
  `continuity` fuer die tangentiale Fuellflaeche. Passt die Stetigkeit nicht, wird abgelehnt. `blend` ist nur an ebenen
  Nachbarflaechen geprueft und kann keine geschlossenen Kanten.
- **Tests:** FreeCAD 1.1.4 und 26.3.0 (Windows): Host 202 (2 uebersprungen), Ruff sauber, API-Abzuege neu erzeugt,
  nativ 7 betroffene Tests (darunter alle Normteilgroessen), MCP-Gate stagef_options (Normteile, Naht, Untrim, Blend) gruen.

## 2026-12-30 - Plan Block B: Kopplungen, neu erzeugen, Werkzeugsuche

- **Neu:** `part_regenerate(obj_name, changes?)` baut Rahmen, Schrift auf Flaechen und getrimmte Flaechen aus den heutigen
  Quellen neu (oder mit geaenderten Werten) im selben Objekt. Nur fuer Objekte, die dieser Stand erzeugt hat.
- **Neu:** `assembly_check_collisions(motion=...)` bewegt ueber `gears`, `belt`, `rack_pinion`, `screw` gekoppelte Teile
  mit (`motion.coupled`); Schraube als Rechtsgewinde. Ein einzelnes `assembly_set_component_pose` bewegt sie weiter nicht.
- **Geaendert:** `find_tools` ignoriert Fuellwoerter, nutzt Wortstaemme, gewichtet seltene Woerter hoeher und kennt
  Alltagswoerter (z. B. bevel, merge, heavy). Messung ohne KI: `scripts/measure_tool_search.py`, 2 x 30 Aufgabensaetze;
  unter den ersten fuenf von 15 auf 29 (Entwicklung) und von 18 auf 28 (Kontrolle). Grenze: Saetze und Wortliste stammen
  vom selben Autor, nur englisch.
- **Tests:** FreeCAD 1.1.4 und 26.3.0 (Windows): Host 202 (2 uebersprungen), Ruff sauber, nativ 15 betroffene Tests,
  MCP-Gates stagef_options (neu erzeugen), stagef_assembly_motion (Zahnrad, Zahnstange, Schraube), stagef_batch_check gruen.

## 2026-12-29 - Plan Block A: Zeichnung, FEM, Helix, Meldungen

- **Neu:** `techdraw_create_page(texts, keep_sample_texts)` fuellt das Schriftfeld; `tolerance.stacked`;
  `fem_create_mesh(refine=[{references, element_size_mm}])` (lokale Verfeinerung, bis 16); `fem_get_results` liefert bei
  verklebten Teilen `parts` (groesste Spannung und Verschiebung je Teil); `allowance_mm` (Aufmass an der Wand) in
  `cam_create_operation`/`cam_edit_operation` fuer profile und helix.
- **Geaendert (Migration):** Abmasse stehen einzeilig in voller Schriftgroesse hinter dem Mass (`stacked=true` fuer die
  fruehere kleine Darstellung). Neue Seiten leeren die Beispieltexte der Vorlage (`keep_sample_texts=true` behaelt sie).
  Ein abgelehnter Aufruf laesst vorher abgefragte Flaechen-/Kantenauswahlen gueltig.
- **Behoben:** Mittelkreuze und Mittellinien waren auf 1.1.4 unsichtbar (Farbe ohne Deckkraft) bzw. gestrichelt; Masse
  galten nach Mittelkreuzen als veraltet; Einzelheiten eines Schnitts hatten keine Schraffur; `direction` wirkte bei der
  Helix nicht (FreeCAD leitet sie aus dem Schnittmodus ab); `stale_selection` nach abgelehnten Aufrufen; Meldung
  `geometry_not_ready` unterscheidet fehlgeschlagene und nicht neu berechnete Objekte. Doku: Detail-Anker Y nach oben.
- **Grenze:** Helix-Aufmass auf FreeCAD 1.1 nur bei Lochradius <= Werkzeugdurchmesser + Aufmass (sonst bliebe ein Zapfen
  stehen; der Aufruf wird abgelehnt).
- **Tests:** FreeCAD 1.1.4 und 26.3.0 (Windows): Host 201 (2 uebersprungen), Ruff sauber, nativ 154 (dabei gefundene
  Fehler behoben und die betroffenen Tests erneut gruen: neu vergebene Linienkennungen nach dem Umschreiben, FEM-Liste
  auf 26.3), MCP-Gates stagef_options, stagef_fem_advanced, stagef_drawing_exchange, stagef_batch_check,
  bom_m4_techdraw_gate, stage13e, stage15c, stage15d gruen. Linux und Stage 12 folgen im Gesamtlauf.
- **Offen:** Die Schraffur der Einzelheit entsteht beim Anlegen und bei `techdraw_update_page`, nicht von selbst.

## 2026-12-29 - Gesamtlauf Windows und Linux, Test fuer Masslage und Blattwarnung

- **Tests:** `stagef_options` prueft zusaetzlich: Durchmessermass ohne `x`/`y` liegt ausserhalb der Ansicht, `distance_x` ohne
  `x`/`y` wird abgelehnt, Projektionsgruppe neben dem Blatt meldet eine Warnung.
- **Tests:** Release-Check mit beiden Durchgaengen (Stand b9acc4a plus dieser Test), FreeCAD 1.1.4 und 26.3.0: Windows 55 PASS,
  0 FAIL; Linux/WSL2 54 PASS, 1 FAIL (`stagea3_token` 26.3.0: Verbindung abgelehnt), das Gate danach zweimal einzeln PASS.
  Darin je nativ 154 und Stage 12 66/66. Ruff ueber `src freecad_addon tests scripts` sauber (im Release-Check uebersprungen).
- **Offen:** Ruff meldet in `demos/07_cycloidal_drive/drawings.py` dreimal E731 (Ordner wird in CI nicht geprueft).
  Maus-Gate nicht gelaufen.

## 2026-12-29 - Test fuer den Lochkreis mit Variablen

- **Tests:** Neu `test_bolt_circle_follows_variables` (nativ: Lage, Volumen, Senkung, dickere Platte, Datei neu geoeffnet, acht
  abgelehnte Eingaben) und `bolt_circle` in `stagef_options` (ueber MCP, abgelehnte Aufrufe hinterlassen nichts). PASS auf
  FreeCAD 1.1.4 und 26.3.0. Keine Aenderung am Server noetig.

## 2026-12-29 - Passungen in Zeichnungen, Demo 7 Zykloidgetriebe

- Commit 21b24e9.
- **Neu:** `techdraw_create_dimension` mit `tolerance` (ISO-286-Passung mit Abmassen, eigene Grenzen, theoretisch genaues Mass) und
  `count` ("6x"); Tabelle in `iso_fits.py`. `techdraw_create_section` mit `symbol`.
- **Neu:** `assembly_check_collisions` mit `interference_only` und `between=[[Namen],[Namen]]` (nur Paare zwischen zwei Gruppen).
- **Neu:** `demos/07_cycloidal_drive`: Getriebe 19:1 fuer NEMA 23, 22 verschiedene Teile, 71 Komponenten, Kollisions- und
  Montagewegpruefung, Stueckliste, STEP, neun Zeichnungsblaetter, elf GRBL-Programme, FEM der Abtriebsbolzen, Animation.
- **Neu:** `partdesign_hole_pattern`: beim `bolt_circle` duerfen `count` und `pitch_diameter` eine `{expression}` sein; Ergebnis ist
  dann eine Bohrung mit PolarPattern. Durchmesser-/Radiusmasse ohne `x`/`y` suchen ihre Lage selbst; Warnung bei Ansichten neben dem Blatt.
- **Geaendert:** `fem_create_mesh` und `cam_check_job` duerfen 600 s statt 30 s dauern. Rampen-Dressup meldet `ramp_slope_deg`.
- **Behoben:** `get_status` brach bei offenem FEM-Netz ab (Shape-Eigenschaft ist dort ein Link); Farben verlinkter Teile in Bildern;
  Spitze der Hinweislinie; doppeltes +/- und Gradzeichen; Dezimalzeichen in Toleranzrahmen.
- **Doku:** `angle_deg` der CAM-Rampe zaehlt ab der Werkzeugachse (87 = flache Rampe von 3 Grad), war falsch beschrieben.
- **Tests:** Host OK (2 uebersprungen). FreeCAD 1.1.4 und 26.3.0 je: 24 native Tests, `stagef_options`, `stagef_assembly_motion`,
  `stage15c_fem_mesh`, `stage13e_cam_reference` PASS. Ebenso auf beiden: `stagef_drawing_exchange`, `bom_m4_techdraw_gate`,
  Stage 12 A5 und `stage12b_techdraw` PASS (vor den letzten Korrekturen an CAM, FEM und Kollision).
- **Offen:** Volle native Suite, volles Stage 12, Linux und Ruff nicht gelaufen. G-Code nie auf einer Maschine.

## 2026-12-29 - Demos und MCP-Registry-Workflow

- **Neu:** Demo 6 (Flansch Schritt fuer Schritt, Animation); Demo 5 prueft die Bewegung der Backe an 17 Stellungen und speichert
  `motion.gif`; beide Animationen in den READMEs.
- **Neu:** `.github/workflows/mcp-registry.yml` traegt `server.json` per GitHub-OIDC in die offizielle MCP-Registry ein. Lauf 52540346008: 2.6.0 ist dort gelistet (Commit a105f32).
- **Tests:** Demo 5 und 6 auf Windows mit FreeCAD 1.1.4 gelaufen.

## 2026-12-29 - Release 2.6.0 veroeffentlicht

- GitHub-Release `v2.6.0` (Commit 4602656) mit Wheel, sdist und `SHA256SUMS.txt`; `publish.yml` lief erstmals ueber den
  Release-Ausloeser (Lauf 52533282287) und hat 2.6.0 auf PyPI geladen. Pruefsummen auf PyPI wie im Release; Installation in
  eine leere venv geprueft (`freecad-mcp --help`, `install-addon --dry-run`).

## 2026-12-29 - Release 2.6.0 vorbereitet

- Version 2.6.0 (`pyproject.toml`, `package.xml`, `server.json`), Release-Text `docs/releases/RELEASE_2.6.0.md`.
- **Tests:** Release-Check mit beiden Durchgaengen auf dem 2.6.0-Stand, je FreeCAD 1.1.4 und 26.3.0: Windows 55 PASS,
  Linux/WSL2 55 PASS, kein FAIL, kein Einzel-Nachlauf (Stage12 je 66/66, nativ je 152, `freecad-smoke` je 9/9); Ruff separat
  ohne Befund. `stagef_sheetmetal` nur Pfad ohne Addon; Maus-Gate nicht wiederholt.

## 2026-12-29 - 2.5.0 auf PyPI

- `freecad-mcp-server` 2.5.0 per `publish.yml` veroeffentlicht (Tag v2.5.0, Lauf 52498713251); Installation von PyPI in eine
  leere venv geprueft (`freecad-mcp --help`, `install-addon --dry-run`). README-Hinweis "noch nicht veroeffentlicht" entfernt.

## 2026-12-29 - Anleitung fuer Gemini, PyPI-Workflow

- **Neu:** `.github/workflows/publish.yml` laedt ein GitHub-Release per Trusted Publishing auf PyPI. README-Anpassungsschritt
  vorab lokal mit der README von 2.5.0 geprueft.

- **Doku:** `README.md`/`README.de.md`: Einrichtung mit Antigravity CLI und Gemini CLI nach Googles Dokumentation.
  Mit Gemini selbst nicht getestet.

## 2026-12-29 - Stufen A, B und C aus dem Vergleich

Keine neuen Tools: alles als Option oder `kind` bestehender Werkzeuge (Default weiter 226).

- **Neu:** `undo` mit `set_checkpoint`/`to_checkpoint`; `execute_batch` meldet je Schritt `delta_volume_mm3`; mit
  `FREECAD_MCP_SELECTION=1` stehen die in FreeCAD markierten Elemente als `user_selection` in den Antworten.
- **Neu:** `part_fillet radius_end` (variabel); `partdesign_face_feature` kann `rib`, `snap_hook`, `dome`, `press_pull` und
  Schraubdome (`boss` mit `screw`); `part_shapestring` praegt/graviert auf ebene und zylindrische Flaechen (`face_selection`,
  `depth`); `part_surface` `kind=trim` und `filling tangent=true` (OCC, feste Kopie, Tangentenfehler geprueft).
- **Neu:** Zeichnung: Ketten- und Koordinatenmasse (`chain_x|y`, `ordinate_x|y`), Schweisssymbole (`weld`), Toleranzrahmen und
  Bezugsbuchstaben (`gdt`) an Fuehrungslinien.
- **Neu:** `assembly_check_collisions` schreibt mit `motion.gif_path` eine Animation; `exchange_export` `format=urdf`;
  `part_sweep frame={...}` baut Gestelle mit Gehrungen und Zuschnittliste; `cam_check gouge=true` faehrt die Werkzeuge
  gegen das Fertigteil; `freecad-mcp serve --http` (nur 127.0.0.1, Token `FREECAD_MCP_HTTP_TOKEN`).
- **Geaendert:** `techdraw_create_dimension` nimmt fuer die Reihenmasse bis zu 32 Auswahlen; drei oder mehr bei den
  anderen `kind` melden jetzt `invalid_arguments` statt eines Schemafehlers (Erwartung in `tests/mcp_smoke.py` angepasst).
- **Behoben (Migration):** `techdraw_create_leader` zeichnete Wegpunkte mit Y nach unten, obwohl der Vertrag "Y nach oben"
  nennt; ausserdem klappte FreeCAD das letzte Segment waagerecht (jetzt nur noch beim Schweisssymbol). Wer das bisherige
  Verhalten ausgeglichen hat, muss das Vorzeichen von Y umdrehen.
- **Tests:** neues Gate `tests/stagef_options.py`; Bewegungs-Gate um GIF und URDF, CAM-Referenz um `gouge` erweitert,
  `tests/test_http_transport.py`; API-Snapshots 1.1.4/26.3.0 neu. Host 199 OK, Ruff sauber.
  Windows 1.1.4: 26 Bloecke des Gesamtlaufs PASS, Stage12 alle 33 Teiltests gruen (ein Durchgang, zweiter Lauf 16 plus
  Nachlauf 17), nativ 152. 26.3.0: `stagef_options`, Bewegungs-Gate und CAM-Referenz PASS. Linux/WSL nicht geprueft.

## 2026-12-29 - Release 2.5.0

- Ausbauplan P0-P7 (ohne 27c, 32, 33); Release-Text `docs/releases/RELEASE_2.5.0.md`.

## 2026-12-29 - Ausbauplan P7: Wartbarkeit (Teil)

- **Geaendert (ohne Verhaltensaenderung):** G-Code-Lesen nach `cam_gcode.py`, IFC-Lesen nach `bim_ifc.py`. `bim_ops.py` und
  `cam_ops.py` bleiben gross; weitere Schnitte erst, wenn diese Bereiche ohnehin geaendert werden.

## 2026-12-29 - Ausbauplan P6: Einstieg und Auffindbarkeit

- **Neu:** `freecad-mcp setup claude-desktop|claude-code|cursor|vscode` traegt den Server ein (Sicherung `.bak`, `--dry-run`, `--force`).
- **Neu:** `package.xml`: das Addon laesst sich im FreeCAD-Addon-Manager als eigenes Repository einbinden (per `-M` mit FreeCAD 1.1.4
  geprueft; die Installation ueber die Oberflaeche des Addon-Managers selbst nicht).
- **Neu:** `server.json` und `mcp-name` in der README fuer die offizielle MCP-Registry; noch nicht eingereicht (braucht PyPI).
- **Tests:** Host-Test fuer `setup`; Versionsgleichheit von `package.xml` und `server.json` im Konsistenztest.

## 2026-12-29 - Ausbauplan P5: Bewegung, Zeichnung, Austausch

- **Neu:** Gelenktypen `gears`, `belt`, `rack_pinion`, `screw` (mit `distance`, `distance2`). Sie werden als native Gelenke gespeichert;
  beim einfachen Loesen einer Pose fuehrt FreeCAD das gekoppelte Teil nicht mit.
- **Neu:** `assembly_check_collisions(motion={drives, steps})` prueft entlang einer Bewegung und stellt die Teile zurueck.
- **Neu:** Zeichnungsexport als DXF; `techdraw_set_layout(center_lines=...)`; `lint_document` meldet Ansichten neben dem Blatt,
  Seiten ohne Masse und unbemasste Kreise.
- **Neu:** `exchange_export` als `glb` (nur mit GUI); `exchange_import` mit `format="fcstd"` (Teile aus Bibliotheksdateien),
  `position` und `rotation`.
- **Behoben:** neue CAM-Bahnen und Dressups erschienen erst nach Speichern und Oeffnen (fehlender Darstellungs-Proxy).
- **Nicht umgesetzt:** Blech-Erweiterungen (Punkt 29, "nur bei Bedarf").
- **Tests:** neue Gates `stagef_assembly_motion`, `stagef_drawing_exchange` (1.1.4 Windows); CAM-Live-Ansicht per Bildkontrolle.

## 2026-12-29 - Ausbauplan P3: Suchmodus

- **Neu (opt-in):** `FREECAD_MCP_TOOLSETS=search` listet 60 Tools (125.063 statt 401.088 Zeichen): `basic`, alle loeschenden/ueberschreibenden
  Tools, `find_tools`, `call_tool`. Alles andere bleibt ueber `call_tool` mit denselben Pruefungen aufrufbar. Standard unveraendert.
- **Nicht umgesetzt (Punkt 20):** `sketch_constrain_*` (21 Tools, 21.849 Zeichen, 5 %) nicht zusammengefasst: waere ein Bruch (Version 3)
  und die Trefferquote ist ohne Modell-Testlauf nicht messbar.
- **Tests:** Host-Test fuer den Suchmodus; Host-Tests 196 OK (2 Skips).

## 2026-12-29 - Ausbauplan P4: Entwurfsqualitaet

- **Neu:** `bim_create_roof(gable_walls=...)` schliesst die Giebel; `bim_create_opening(sill_board=...)` baut die Fensterbank aussen.
- **Neu:** `set_color(faces=[...])` faerbt einzelne Flaechen.
- **Neu:** `capture_view` mit `perspective`, `edges=false` und `views` (2-4 Ansichten in einem Bild).
- **Neu:** vier Skills (`src/freecad_mcp/skills`: modeling, changing, checking, design), auch als Themen des Prompts `freecad_workflow`.
- **Geaendert:** Gartenhaus-Demo mit geschlossenen Giebeln, Fenstern auf allen Seiten, Stufen, Rinnen, Kamin und Garten.
- **Tests:** `tests/stagef_batch_check.py` prueft Giebel, Fensterbank, Flaechenfarbe und Bildoptionen; Demo 4 gelaufen (1.1.4 Windows).

## 2026-12-29 - Ausbauplan P2: Pruefschleife

- **Neu:** `execute_batch`: `measure` (Volumen, Abmessungen, Koerperzahl) je Schritt, `expect` (Abweichung rollt alles zurueck,
  Fehler `expectation_failed`), `dry_run` (wirklich rechnen, dann zurueckrollen), `capture` (Bild des fertigen Modells).
- **Neu:** `lint_document` meldet sich durchdringende Koerper (`solids_overlap`) und Teile ohne Beruehrung (`part_disconnected`).
- **Behoben:** Host-Tests, die seit P1 rot waren (Toolzahlen und `execute_python` in zwei Tests; P1 war damit gepusht worden).
- **Tests:** neues Gate `tests/stagef_batch_check.py` gruen (1.1.4 Windows); Host-Tests gruen.

## 2026-12-29 - Ausbauplan P1: kleinere Toolliste ohne Funktionsverlust

- **Geaendert:** Der gemeinsame Vertragsabsatz steht einmal in den Server-Instructions statt an jedem Tool. Beschreibungen plus
  Eingabeschemas: 505 908 auf 409 763 Zeichen (-19 %), `basic` 121 080 auf 102 783.
- **Geaendert (Migration):** `execute_python` steht nur noch in der Toolliste, wenn `FREECAD_MCP_ALLOW_RAW_PYTHON=1` auch beim
  MCP-Server gesetzt ist (226 statt 227 Standard-Tools). Freigeschaltet wird weiterhin nur in FreeCAD.
- **Geaendert:** `screenshot`, `export_step/stl/obj`, `import_step/stl`, `measure`, `list_objects` sind als veraltet gekennzeichnet;
  sie bleiben nutzbar.
- **Tests:** Host-Tests; Toolzahlen in Gates und Anleitungen angepasst.

## 2026-12-29 - Ausbauplan P0: Verlaesslichkeit

- **Geaendert (Migration):** Argumente, die ein Tool nicht hat, werden mit `invalid_arguments` (`state: unchanged`) und Hinweis auf
  den richtigen Namen abgelehnt. Bisher wurden sie still verworfen und der Aufruf meldete Erfolg.
- **Geaendert (Migration):** `set_placement`: nicht genannte Werte behalten den bisherigen Stand (bisher 0).
- **Geaendert:** `fem_solve_status`, `fem_get_results`, `fem_show_results` duerfen 600 s dauern (Host und Addon), sonst weiter 30 s.
- **Geaendert:** `fem_set_material` lehnt `yield_curve` in instationaeren Analysen ab (CalculiX konvergiert nicht).
- **Behoben:** Zwei FEM-Gates schickten ein Argument mit, das es nicht gibt (`unsaved_policy`).
- Die GRBL-Werkzeugwechsel-Frage war bereits mit 2.4.0 geloest (ein Programm je Werkzeug).
- **Tests:** Host 195 OK (2 skip); `stagef_fem_advanced` gruen (Plastizitaet mit verklebten Lagen: 4,03 mm). Voller Lauf am Ende des Plans.

## 2026-12-28 - Release 2.4.0

- Version 2.4.0, Release-Text `docs/releases/RELEASE_2.4.0.md`. Tag `v2.4.0` (ca92636), GitHub-Release; `test`, `codeql`, `freecad-smoke` erfolgreich.
- **Doku:** `fem_solve_status` und `docs/FEM.md` sagen, dass nach `execution_timeout` (grosses Ergebnis wird noch geladen) dieselbe
  `job_id` erneut abgefragt wird.
- **Tests:** FEM-Gate fragt nach Zeitueberschreitung erneut ab; Toleranz des Frequenzpaars im nativen Test 0,1 % statt 0,01 Hz.
  Release-Pruefung Windows und Linux/WSL2, je 1.1.4/26.3.0: Stage12 66/66, 20 Gates, nativ 152, Smoke 9/9, Host-Tests und Ruff
  bestanden. Unter Linux liefen 7 Gates und 1 nativer Test erst im Einzellauf gruen (Zeitueberschreitungen bei zwei parallelen
  Gesamtlaeufen, eine zu enge Toleranz).

## 2026-12-28 - Doku: Blech und FEM

- Neu: `docs/SHEETMETAL.md` (Einrichtung, Werkzeuge, Masse, k-Faktor mit Formeln, Biegetabelle, Praegungen, Gepruefte/nicht gepruefte Faelle).
- `docs/FEM.md`: Anleitung zu Plastizitaet (Fliesskurve, Umrechnung aus dem Zugversuch, Ergebnisse, Grenzen), instationaerer Waerme und
  verklebten Teilen; veraltete Aussagen "keine Plastizitaet" und "nicht instationaer" korrigiert.
- Keine Code-Aenderung.

## 2026-12-28 - Blech: Grenzen geklaert, Gates im Release-Check

- **Neu:** `sheetmetal_add_forming` liefert `stretch_percent` und `mean_thickness_mm` (Schaetzung aus dem Volumenkoerper) und warnt ueber
  25 % mittlerer Streckung; `sheetmetal_unfold` warnt, wenn das Teil Praegungen enthaelt.
- **Geprueft:** gerundetes und rundes Werkzeug, offene Flaeche, Drehwinkel 90 Grad, Versatz; geformtes Teil mit Biegung wickelt auf
  denselben Zuschnitt ab wie ohne Praegung (100 x 84,084 mm). 1.1.4 und 26.3.0, Windows und Linux/WSL2.
- **Release-Check:** `stagef_fem_thermal`, `stagef_fem_advanced`, `stagef_sheetmetal` in `scripts/release_check.py` (Blech voll nur mit
  `SHEETMETAL_DIR`, sonst nur der Fall ohne Addon, so vermerkt).
- **Weiterhin nicht:** Biegereihenfolge und Kollision mit der Presse (braucht die Werkzeugdaten der Presse), Rueckfederung.

## 2026-12-28 - FEM: verklebte Teile

- **Neu:** `fem_create_mesh(..., shape_names=[...])` vernetzt 2..20 beruehrende Koerper mit gemeinsamen Knoten (ideal verklebt, ohne
  Klebschicht und ohne Versagen der Fuge); `fem_set_material(..., parts=[...])` gibt einzelnen Teilen ein eigenes Material.
- **Hinweis:** Randbedingungen erst danach auf dem Objekt `data.shape` setzen; dessen Flaechenliste enthaelt auch die Klebeflaechen.
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 und 26.3.0: zwei Lagen = ein Stueck (1,9097 zu 1,9096 mm), Stahl+Alu in Reihe
  0,0950 mm (Hand 0,0952), Bimetall 4,09 mm (Timoshenko 3,95); Luecke und Ueberlappung werden abgelehnt.

## 2026-12-28 - FEM: instationaere Waerme

- **Neu:** `fem_create_analysis(..., duration_s, time_step_s)` rechnet thermomech instationaer (1..100 feste Schritte);
  `fem_get_results` liefert den letzten Schritt plus `history` (Zeit, Temperaturen, Verformung, Spannung).
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 und 26.3.0: abkuehlender Stahlwuerfel 10 mm, nach 60 s 50,4..50,9 Grad C
  (analytisch 50,15), nach 20 s 78,4 (77,8).

## 2026-12-28 - FEM: Plastizitaet

- **Neu:** `fem_set_material` nimmt `yield_curve` (Fliesskurve, isotrope Verfestigung, static/thermomech); `fem_get_results` liefert dann
  `max_equivalent_plastic_strain` und `yielded`. Nur Belastung: keine Entlastung, Rueckfederung oder Ermuedung.
- **Geaendert:** Jeder Aufruf definiert das Material ganz; ohne `yield_curve` wird die Plastizitaet entfernt. Von den Laststufen bleibt
  nur das Ergebnis bei voller Last.
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 und 26.3.0: Zugstab unter Fliessgrenze 0,095 mm ohne plastische Dehnung; bei 275 MPa
  4,0 mm (Handwert einachsig 4,13, Einspannung behindert die Querkontraktion); Ueberlast liefert `solver_failed` mit Hinweis.

## 2026-12-28 - Blech Stufe 3: Praegung und Biegetabelle

- **Neu:** `sheetmetal_add_forming` (Praegung aus einem Werkzeugkoerper, einmal oder an Skizzenpunkten) und `sheetmetal_bend_table`
  (Richtung, Winkel, Innenradius, Laenge, Zuschlag, Abzug, optional CSV; aus der Geometrie gelesen, aendert nichts). `all,sheetmetal` = 240 Tools.
- **Hinweis:** Die Abwicklung eines gepraegten Teils liefert den ebenen Umriss; die Materialstreckung ist nicht beruecksichtigt.
- **Tests:** `tests/stagef_sheetmetal.py` auf 1.1.4 und 26.3.0, Windows und Linux/WSL2: U-Zuschlag 3,77 mm wie gerechnet, Richtungen
  L/Wanne/Hut/Kasten (Hut 4 hoch, 4 runter), Winkel 45 und 135 Grad, Materialtabelle (DIN), Tropfenumschlag, zwei Praegungen =
  doppelter Volumenzuwachs einer. Nicht geprueft: Praegewerkzeuge mit Rundungen oder offenen Flaechen, Drehwinkel.

## 2026-12-28 - Blech Stufe 2: Grundformen, Volumen zu Blech, Aufreissen, Eckfreischnitt, Ausschnitt

- **Neu:** `sheetmetal_create_shape` (Flat, L, U, Wanne, Hut, Kasten), `sheetmetal_from_solid`, `sheetmetal_rip`,
  `sheetmetal_corner_relief`, `sheetmetal_cutout` (mit `all,sheetmetal` jetzt 238 Tools).
- **Tests:** `tests/stagef_sheetmetal.py` auf 1.1.4 und 26.3.0, Windows und Linux/WSL2: Aussenmasse der Grundformen, U-Zuschnitt wie
  gerechnet (auch mit Ausschnitt ueber die Biegung), Kasten 80x60x30 abgewickelt 140,2 x 120,2 mm, Aufreissen 60 mm3 wie gerechnet.
  Nicht geprueft: Abwickeln eines aufgerissenen Teils, Eckfreischnitt-Formen ausser Circle, Grundformen Hat/Box abgewickelt.

## 2026-12-28 - Blech Stufe 1: Gehrung, Freischnitt, Umschlag, Kanten an Linie, Materialtabelle

- **Neu:** `sheetmetal_add_hem` (flach, offen, Tropfen, gerollt), `sheetmetal_fold` (entlang einer Skizzenlinie); `sheetmetal_add_flange` mit
  Gehrungswinkeln, `auto_miter` und Freischnitt (Form, Breite, Tiefe); `sheetmetal_unfold(material_sheet=...)` statt `k_factor`.
- **Hinweis:** Ohne `networkx` (liegt FreeCAD unter Windows nicht bei) nimmt SheetMetal die naechsthoehere Tabellenzeile statt zu interpolieren;
  das Ergebnis nennt `table_rule`. Angegebene Gehrungswinkel schalten die automatische Gehrung ab (das Addon wuerde sie sonst verwerfen).
- **Tests:** `tests/stagef_sheetmetal.py` auf 1.1.4 und 26.3.0, Windows und Linux/WSL2: Gehrung 346,4 mm3 wie gerechnet, Falten und Abwickeln
  ergibt wieder 100 x 60 mm, Umschlaghoehen 3,0/4,0 mm, Tabellenwert wie erwartet. Die lineare Tabellenregel (mit `networkx`) ist ungeprueft.

## 2026-12-28 - FEM: grosse Verformungen, Waerme und Waermespannung

- **Neu:** `fem_create_analysis(nonlinear_geometry=true)` (static/thermomech) und `analysis_type="thermomech"` (stationaere Waermeleitung mit
  Waermespannung, `initial_temperature_c`, Default 20). Neue Randbedingungen `temperature`, `heat_flux`, `convection`; thermische Materialwerte
  (auch in den Presets); `fem_get_results` liefert `temperature_c` (min/max), `fem_show_results(field="temperature")`. Keine neuen Tools.
- **Geaendert:** `fem_set_material` schreibt bei Presets jetzt auch Waermeleitfaehigkeit, Ausdehnung und Waermekapazitaet ins Material.
- **Tests:** `tests/stagef_fem_thermal.py` auf 1.1.4 und 26.3.0: Kragblech 97,3 mm (Elastica 97,8; linear 121), freie Dehnung, Lagerkraft 26,0 kN
  (einachsig 25,2), Waermestrom 40 Grad, Konvektion 60 Grad, Speichern/Oeffnen. Gates 15b/15d (beide) und 15c (1.1.4) gruen. Linux ungeprueft.

## 2026-12-28 - Blech (opt-in `sheetmetal`)

- **Neu:** `sheetmetal_create_base`, `sheetmetal_add_flange`, `sheetmetal_unfold` (Abwicklung, DXF). Brauchen die SheetMetal-Workbench (LGPL-2.1,
  vom Benutzer ueber den Addon-Manager installiert); fehlt sie, kommt `unsupported_feature` mit Anleitung. Nichts wird nachgeladen.
- **Tests:** `tests/stagef_sheetmetal.py` auf 1.1.4 und 26.3.0 mit SheetMetal 0.8.31 (Commit e0812b2) und ohne Addon: Volumen und Zuschnitt
  108,357 x 100 mm wie von Hand gerechnet, Undo/Redo, DXF, Speichern/Oeffnen. Kein echtes Biegen geprueft.
  Linux/WSL2 mit beiden Runtimes, mit und ohne Addon: ebenfalls gruen, gleiche Werte.

## 2026-12-28 - G-Code-Export: eine Datei je Werkzeug

- **Geaendert (Migration):** `cam_export_gcode` schreibt bei mehreren Werkzeugen und einem Post ohne echten Werkzeugwechsel (GRBL: `M6` nur als
  Kommentar) je Werkzeugabschnitt eine Datei `name_1_T1.nc`, `name_2_T2.nc`, ...; `path` selbst entsteht dann nicht. `result.files` listet die Dateien.
- **Neu:** `split_tools` (true/false/leer). `split_tools=false` liefert wie bisher eine Datei und warnt, dass die Maschine nicht anhaelt.
- **Behoben:** Die Maschine waere mit dem alten Werkzeug weitergefahren, ohne dass der Export davor warnte.
- **Tests:** native CAM 13/13, Gates 13b/13e/13f und Demo 3 auf 1.1.4 und 26.3.0. Keine echte Maschine.

## 2026-12-28 - Bilder, XZ/YZ-Skizzen, Postprozessor auf 26.3

- **Neu:** `create_sketch(z_up=true)`: XZ/YZ wie FreeCADs Ursprungsebenen (lokales y = globales +Z, XZ-Normale -Y). Default unveraendert, keine Migration.
- **Neu:** `capture_view(objects=[...])` zeichnet bei CAM-Job oder -Operation den Werkzeugweg (gruen Vorschub, rot Eilgang), berechnet aus den Bahndaten.
- **Behoben:** Ansichten einzelner Objekte/Schnitte und freie Blickrichtungen waren verkippt (Blickrichtung ohne Oben-Vektor gesetzt); global +Z ist jetzt oben.
- **Behoben:** `cam_create_job`/`cam_edit_job` mit `post="linuxcnc"`, `fanuc` usw. brachen auf 26.3.0 mit ValueError ab (FreeCADs Job-Feld kennt dort nur
  `*_legacy`-Posts). Der Server merkt sich solche Posts im Job (`BridgePostProcessor`), der Export nutzt sie; FreeCADs eigener Job-Dialog zeigt dann keinen Post.
- **Geaendert:** Demo 3 macht das Werkzeugweg-Bild mit `capture_view` statt mit eigenem SVG.
- **Tests:** Host 193 OK (2 skip); native Auswahl (Skizzen, Ansichten, CAM) 31/31 auf 1.1.4 und 26.3.0; Gates 13b, 13e, 13f auf beiden; Demos 1, 3, 5 auf beiden.
  Kein Gesamtlauf, nicht unter Linux (folgt einmalig vor dem naechsten Release).
- **Offen:** Im FreeCAD-Fenster selbst erscheinen neu erzeugte Bahnen auf 1.1.4 nicht, auf 26.3.0 nur teilweise, bis zum Speichern und erneuten Oeffnen.
  GRBL-Werkzeugwechsel ist weiterhin nur ein Kommentar.

## 2026-12-28 - Demos

- **Neu:** Ordner `demos/` mit fuenf ausfuehrbaren Beispielen (Gehaeuse, FEM-Vergleich, Fraesteil, BIM-Gartenhaus, Schraubstock), je Anleitung und
  Vorschaubild. Nicht Teil des sdist.
- **Tests:** alle fuenf auf FreeCAD 1.1.4 und 26.3.0 (Windows) durchgelaufen; Ruff ohne Befund. Linux nicht gelaufen; Prompts nicht mit einem Modell getestet.

## 2026-12-28 - Release 2.3.0

- Version 2.3.0 (227 Standard-Tools): die Eintraege darunter seit 2.2.0. Release-Text: docs/releases/RELEASE_2.3.0.md.
- **Tests:** volle Release-Pruefung unter Windows und Linux/WSL2 (1.1.4, 26.3.0): Stage12 66/66, nativ 150/150, 17 Gates, Smoke 9/9, Host-Tests und
  Ruff ohne Befund. Behoben: vier Gates erwarteten noch die Tool-Liste von 2.2.0 (nur Tests geaendert, 5df006a).

## 2026-12-28 - CAM: Gewindebohren (nur FreeCAD 1.1, LinuxCNC/Fanuc)

- **Neu:** Werkzeug `tap` (`pitch_mm`) und Operation `tapping`; keine neuen Tools. Export nur mit `linuxcnc`/`fanuc`, G84-Vorschub
  wird vor dem Schreiben geprueft. Auf 26.3.0 abgelehnt (FreeCAD-Posts schreiben dort einen falschen Vorschub). Neues Addon noetig.
- **Grenze:** nicht an einer Maschine erprobt.
- **Tests:** native CAM-Tests, FreeCAD 1.1.4 und 26.3.0.

## 2026-12-28 - BIM: IFC-Import mit einzelnen Elementen

- **Neu:** `bim_import_ifc(separate_elements=true)` legt je IFC-Element ein Objekt unter Gebaeude/Geschoss an und listet
  IFC-Klasse, Geschoss und Volumen (Fenster kommen ohne Volumenkoerper an, Volumen dann null). Parametrische Waende/Fenster entstehen weiterhin nicht. Neues Addon noetig.
- **Tests:** nativer BIM-Test, FreeCAD 1.1.4 und 26.3.0.

## 2026-12-28 - Mesh vereinfachen/glaetten; Draft Polygon, Ellipse, Pfad-Array

- **Neu:** `mesh_modify` (decimate, smooth), 227 Standard-Tools. `draft_create_element` kennt `polygon` und `ellipse`,
  `draft_create_array` kennt `path_array`. Neues Addon noetig.
- **Tests:** nativer Test, FreeCAD 1.1.4 und 26.3.0.

## 2026-12-28 - FEM: Eigenfrequenzen und lineares Beulen

- **Neu:** `fem_create_analysis(analysis_type=static|frequency|buckling, mode_count)`; keine neuen Tools. Neues Addon noetig.
- **Grenze:** fuer Frequenz/Beulen nur Zahlenwerte, keine Ergebnisbilder (FreeCAD-Importfehler bei gleichen Frequenzen umgangen).
- **Tests:** nativer Test gegen analytische Werte, FreeCAD 1.1.4 und 26.3.0.

## 2026-12-28 - Absichts-Tools: Lochbild und Ausschnitt/Zapfen auf einer Flaeche

- **Neu:** `partdesign_hole_pattern` und `partdesign_face_feature`. 226 Standard-Tools (vorher 224). Neues Addon noetig.
- **Tests:** nativer Test (Lochpositionen und Volumen, Achsen auf drei Flaechen, Skizze folgt der Flaeche, Fehleingaben), FreeCAD 1.1.4 und 26.3.0.

## 2026-12-28 - Betrieb ohne Fenster (`freecad-mcp headless`)

- **Neu:** `freecad-mcp headless` laesst die Bridge in `freecadcmd` laufen. Was ein Fenster braucht, liefert `gui_required`; Liste und Grenzen in README "Betrieb ohne Fenster".
  Neues Addon und Host noetig.
- **Tests:** neues Gate `tests/headless_gate.py` (in `release_check.py`), Windows mit 1.1.4 und 26.3.0; derselbe Ablauf unter Linux/WSL2.

## 2026-12-28 - PartDesign: Helix, Grundkoerper, modellierte Gewinde

- **Neu:** `partdesign_helix`, `partdesign_primitive`, `partdesign_external_thread`; `partdesign_hole(modeled_thread=...)`. 224 Standard-Tools (vorher 221).
  `helix` und `primitive` auch in `execute_batch`; `partdesign_edit_feature` aendert ihre Masse. Neues Addon noetig.
- **Tests:** nativer Test (Volumen gegen Rechnung, Rechts-/Linksgewinde, Schulter, Fehleingaben).

## 2026-12-28 - Release 2.2.0 (Tag `v2.2.0`)

- **Inhalt:** die folgenden Eintraege seit 2.1.0: Gelenke, `capture_view`, Absichts-Tools, Zeichnungsoptionen, Teilebibliothek, Fehlerbehebungen.
- **Tests (Release):** Windows und Linux/WSL2, je FreeCAD 1.1.4 und 26.3.0: Stage 12 66/66 und 16 Gates (Stand e4571f7); nach den Zeichnungs-/Farb-Aenderungen
  erneut Host, nativ 145, Smoke (beide Plattformen) und Stage 12 ein Durchlauf 33/33 (Windows). Ein veralteter Test (Farbe auf `App::Link`) wurde angepasst.

## 2026-12-28 - Zeichnungen: verdeckte Kanten und Mittelkreuze; Farbe auf Baugruppen-Teilen; README gekuerzt

- **Neu:** `techdraw_set_layout(hidden_lines=..., center_marks=...)`.
- **Behoben:** `set_color`/`set_transparency` gingen nicht auf `App::Link` (Baugruppen-Komponenten); ganzzahlige Farbwerte wurden als 0..255 gelesen.
- **Doku:** READMEs gekuerzt (Versionsverlauf und Stufenliste raus), Beispielauftrag ergaenzt.
- **Geprueft:** gezielte native Tests auf FreeCAD 1.1.4 und 26.3.0 (Windows), Konsistenz- und API-Tests.

## 2026-12-27 - Anleitung fuer eine eigene Teilebibliothek

- **Doku:** `docs/PART_LIBRARY.md`: vorhandene Teile einbauen (`.FCStd`, STEP), Schraube, Mutter und Scheibe mit vorhandenen Werkzeugen
  parametrisch erzeugen und ablegen. Kein neues Tool, keine Fremddateien (Schritt 5 der Analyse).
- **Geprueft:** Ablauf ueber MCP auf FreeCAD 1.1.4; Volumen gleich der Rechnung, STEP-Rundlauf, Einbau in eine Baugruppe.

## 2026-12-27 - Absichts-Tools: Gehaeuse mit Deckel, Schraubverbindung

- **Neu:** `partdesign_enclosure` (Unterteil und Deckel mit Steckrand, optional vier Schraubdome M3-M12, Masse an einem VarSet) und
  `partdesign_screw_connection` (Durchgangsloecher mit Senkung im oberen, Kernloecher im unteren Teil). Keine Schraubenkoerper.
  221 Standard-Tools (vorher 219). Neues Addon noetig (`assist_ops.py`).
- **Tests:** nativer Test (Masse nach Variablenaenderung, keine Ueberschneidung, Volumen der Loecher), Aufgaben `lidded` und `screwjoint`.

## 2026-12-27 - Assembly-Gelenke: Abstand, parallel, Winkel

- **Neu:** `assembly_create_joint` kennt `distance`, `parallel` und `angle`; `distance`/`angle` sind auch in `assembly_set_joint` aenderbar.
  Zwischen ebenen Flaechen zaehlen die Aussennormalen (Spalt in mm, Winkel zwischen den Normalen). Neues Addon noetig.
- **Behoben (im nativen Verhalten abgefangen):** Der FreeCAD-Solver richtet "parallel" bei genau 90 Grad Startlage nicht aus und meldet
  trotzdem Erfolg; das Vorzeichen des Abstands haengt an der Flaechenachse. Der Server richtet vor dem Loesen aus und misst ebene Flaechen nach.
- **Tests:** neuer nativer Test (vertauschte Reihenfolge, 90-Grad-Lage, Aendern, Fehleingaben); Aufgabe `joints` in der Aufgabensammlung (jetzt 15).

## 2026-12-27 - Test-Instanzen unsichtbar, Aufgabensammlung

- **Geaendert:** Der Server gibt jeder KI einen kurzen Hinweis mit (`execute_python` ist gesperrt; mehrere Schritte ueber `execute_batch`,
  Profile ueber `sketch_add_profile`). Gegenprobe an drei Aufgaben: 5 statt 9-25 Aufrufe, keine Fehlversuche.
- **Behoben:** `partdesign_pocket` in `execute_batch` verlangte `length` auch bei `through_all`/`up_to_first`/`up_to_face`.
- **Tests:** FreeCAD-Testinstanzen laufen unter Windows auf einem eigenen, nicht angezeigten Desktop (kein Fenster, keine Meldung, kein Fokuswechsel;
  `FREECAD_TEST_VISIBLE=1` zeigt sie wieder). Benachrichtigungsbereich in allen Testprofilen aus. Native Suite je 141 auf 1.1.4 und 26.3.0. Alle 16 Gates auf 1.1.4 unsichtbar bestanden.
- **Neu:** `scripts/task_eval.py` mit 14 Aufgaben (`scripts/task_defs.py`, `docs/TASKS.md`); Referenzloesungen bestehen die Pruefungen auf beiden
  Versionen. Erster KI-Lauf: 14/14, Befunde in `docs/TASKS.md`.

## 2026-12-27 - capture_view: Schnitt, freier Blickwinkel, Zeichnungsblatt

- **Neu:** `capture_view` mit `direction` (freie Blickrichtung), `section` (Schnitt an einer Achsebene, Schnittflaechen orange), `objects` (nur diese
  Objekte) und `page_name` (Bild einer TechDraw-Seite mit Rahmen und Schriftfeld). Keine neuen Tools, bestehende Aufrufe unveraendert.
- **Tests:** nativer Test auf FreeCAD 1.1.4 und 26.3.0, Schema-Test, Aufruf ueber den echten MCP-Transport auf 1.1.4.

## 2026-12-27 - Lesefehler bei FEM-Netzen, Release-Skript, Aufteilung von server.py

- **Doku:** Empfehlung fuer `FREECAD_MCP_TOOLSETS=basic` in README, README.de und Benutzerhandbuch; Standard unveraendert. `.gitattributes`: LF fuer `*.sh`.
- **Behoben:** `list_subelements`, `get_mass_properties`, `measure_object`, `capture_view` und die Exporte aller sichtbaren Objekte brachen mit
  `'PrimitivePy' object has no attribute 'isNull'` ab, wenn ein FEM-Gmsh-Netz im Dokument lag (auch in 2.1.0). Gemeinsame Pruefung `contracts.has_shape`.
- **Neu:** `scripts/release_check.py` und `scripts/release_check_wsl.sh` (Release-Pruefung aus dem Repository). Neuer nativer Test ruft die lesenden
  Operationen auf allen Objektarten auf; er fand die obigen Fehler.
- **Geaendert (intern):** Tools liegen in `src/freecad_mcp/tools/*.py`, gemeinsames in `app.py`; `server.py` 4518 -> 1267 Zeilen. Alle 277 Toolschemas,
  Prompts und Ressourcen sind unveraendert. `memory.md` bis 2026-12-25 nach `docs/archive/` ausgelagert; veraltete Angaben in README und COVERAGE korrigiert.

## 2026-12-27 - Release 2.1.0 (Tag `v2.1.0`): FEM-Ergebnisansicht, BIM-Fachbauteile, Fehler in list_objects

- **Tests (Release):** Windows und Linux/WSL2, 1.1.4 und 26.3.0: Stage 12 66/66, native Suite 139/139, 16 Gates gruen; Smoke 9/9 (Windows).

- **Tests:** Windows, 1.1.4 und 26.3.0: native Suite 139/139, Stage 12 parallel 33/33 (1 Durchlauf), 16 Gates gruen (stage15b nach Korrektur der erwarteten Toolzahl im Gate), Smoke 9/9, Hosttests 193, Ruff. Linux nicht gelaufen.
- **Neu:** `bim_create_specialist` (Toolset `bim`, 25 Tools; `all,bim` = 244, alle Sets 277): Zaun, Fachwerkbinder, Rohr und Verbinder, Bewehrung, Tragwerk, Zuschnitt und Plattenbelegung.
  `stage14a` auf 1.1.4 und 26.3.0 (Windows) gruen.
- **Neu:** `fem_show_results` (Toolset `fem`, 13 Tools; `all,fem` = 232, alle Sets 276): Bild des verformten Netzes, gefaerbt nach Spannung oder Verschiebung, mit Legendenwerten.
- **Behoben:** `list_objects` und `list_objects_page` brachen mit `'PrimitivePy' object has no attribute 'isNull'` ab, sobald das Dokument ein FEM-Netz enthielt (auch in 2.0.0):
  die Eigenschaft `Shape` des Gmsh-Netzobjekts ist eine Verknuepfung, keine Geometrie.
- **Tests:** Hosttests und Ruff sauber; `stage15b`, `stage15c`, `stage15d` (erweitert um Bild- und `list_objects_page`-Pruefung) auf 1.1.4 und 26.3.0 (Windows) gruen. Linux und Gesamtlauf fuer diese Aenderung offen.

## 2026-12-27 - Testaufbau: unter Linux bleibt keine FreeCAD-Instanz mehr zurueck (nur Tests)

- **Behoben:** `stagea1/a2/a3`, der parallele Stage-12-Laeufer und `scripts/ci_freecad_smoke.py` beendeten unter Linux mit dem 1.1.4-AppImage nur `AppRun`
  (ohne `exec`); FreeCAD lief weiter und belegte den Testport. Neu `tests/freecad_process.py`: eigene Prozessgruppe unter POSIX, die als Ganzes beendet wird.
  Windows unveraendert. Kein Produktcode geaendert.
- **Tests:** Hosttests und Ruff sauber; `tests/test_freecad_process.py` (nur Linux) 2/2 in WSL2. Linux und Windows, je 1.1.4 und 26.3.0: A1-A3, Smoke 9/9 und
  Stage 12 (Stichprobe `contracts`, `part`) gruen; unter Linux A1-A3 nacheinander auf denselben Ports, danach keine uebrige Instanz. Voller Stage-12-Lauf nicht wiederholt.

## 2026-12-27 - Release 2.0.0 (V2e, Commit `0200d4f`, Tag `v2.0.0`)

- **Geaendert:** Version 2.0.0; Migrationsanleitung in README EN/DE und `docs/releases/RELEASE_2.0.0.md`; `docs/CONTRACTS.md` und `docs/USER_GUIDE.md` auf 2.0 umgestellt.
- **Behoben (Doku):** Die README-Beispiele riefen Tools ohne Dokument auf; das Beispiel ist auf 1.1.4 und 26.3.0 durchgespielt.
- **Tests (2026-12-26/27):** Windows und Linux/WSL2, je 1.1.4 und 26.3.0: Stage 12 (beide Durchgaenge) 66/66, native Suite 139/139, 16 Opt-in-/Agenten-Gates;
  Windows zusaetzlich `freecad-smoke` 9/9; Hosttests und Ruff sauber. Nicht gelaufen: `stagec7d_mouse`, natives Linux, Flatpak, macOS.
  A2/A3 scheiterten unter Linux 1.1.4 zuerst an uebrig gebliebenen Testinstanzen (AppRun ohne `exec`) und bestehen mit eigenen Ports.
- **Korrektur zu V2d:** Die dort genannte native Suite 139/139 lief unter Windows gegen das installierte 0.12.0-Addon, nicht gegen den Branch. Sie wurde fuer 2.0.0 mit dem richtigen Addon wiederholt.

## 2026-12-26 - Pflicht-Dokument, Bridge-API 1.0.0 (V2d, Branch `v2`, noch nicht freigegeben)

- **Geaendert (Migration):** 121 Tools verlangen `doc_name`; `save_document` und `close_document` nehmen `doc_name` statt `name`. Das aktive Dokument wird nie mehr ersatzweise verwendet.
- **Geaendert (Migration):** Addon mit Bridge-API 1.0.0 lehnt Aufrufe ohne Dokument mit `document_required` ab, auch ueber RPC. Addon und Host gemeinsam aktualisieren.
- **Geaendert:** `get_capabilities.deprecations` und die Uebergangswarnung entfallen.
- **Tests:** Ruff sauber, Hosttests gruen; auf 1.1.4 und 26.3.0 (Windows) native Suite 139/139, Stage 12 (ein Durchgang) 33/33, 16 weitere Gates, `freecad-smoke` lokal 9/9 und beide Mischpaare mit 0.12.0.
  Zwei Gates mussten ihre absichtlichen Aufrufe ohne Dokument als solche kennzeichnen. Nicht gelaufen: `stagec7d_mouse`, Linux, zweiter Durchgang.

## 2026-12-26 - Einheitliches Ergebnisformat (V2c, Branch `v2`, noch nicht freigegeben)

- **Geaendert (Migration, nur zusammen mit V2d als 2.0.0):** Jedes Tool antwortet mit demselben Umschlag `contract_version` 2.0, `status`, `data`, `references`, `warnings`, `error`,
  gleich in `structuredContent` und im ersten Textblock, Bilder danach. Jeder Fehler setzt `isError=true`, auch bei den bisher strukturierten Tools.
  `deprecation_warning` entfaellt; der Hinweis steht in `warnings`. Feldlisten je Tool: docs/archive/V2_CONTRACT.md.
- **Geaendert:** Veroeffentlichtes `outputSchema` kompakt; Standard-Toolliste 597.718 statt 708.925 Zeichen.
- **Tests:** Ruff sauber, Hosttests gruen; auf 1.1.4 und 26.3.0 (Windows) Stage 12 (ein Durchgang) und 16 weitere Gates.
  Vergleich 1.x gegen 2.0 ueber 124 Tools: gleiche Bridge-Aufrufe und Daten, geplante Unterschiede nur `list_objects` und `screenshot`.
  Nicht gelaufen: native Suite (Addon unveraendert), `stagec7d_mouse`, Linux, `freecad-smoke`, zweiter Durchgang.

## 2026-12-26 - Testgates fuer Version 2.0 vorbereitet (V2b, nur Tests, keine Versionsaenderung)

- **Tests, geaendert:** Alle Gates lesen Ergebnisse ueber die neue `tests/gate_client.py`, die 1.x- und 2.0-Format versteht. Ein Aufruf ohne Dokument laesst ein Gate scheitern.
  Hosttests und native Suite nennen das Dokument ebenfalls. Keine Pruefung entfernt; Server und Addon unveraendert.
- **Tests, behoben:** `delete_object` mit abhaengigen Objekten galt in zwei Draft-Gates als Schemafehler; geprueft wird jetzt der Werkzeugfehler.
- **Tests:** Ruff sauber, Host 182/182; auf 1.1.4 und 26.3.0 (Windows) Stage 12 (ein Durchgang) 33/33, native Suite 139/139, elf Opt-in-Gates, `stagea1`-`a3`, `stagec7d_approval` und
  `stage12c_operations` gruen. Zusatzlauf im nachgebildeten 2.0-Format (1.1.4): Stage 12 33/33, 14 von 15 weiteren Gates (`stagea2_locks` braucht die echten 2.0-Fehlercodes).
  Nicht gelaufen: `stagec7d_mouse` (braucht Bedienung), Linux, `freecad-smoke`, zweiter Durchgang.

## 2026-12-26 - Warnung bei fehlendem Dokument, Ankuendigung Version 2.0 (V2a, nach 1.10.1, keine Versionsaenderung)

- **Neu (additiv):** Laesst ein Aufruf das Dokument weg, enthaelt das Ergebnis `deprecation_warning` (120 Tools; `list_objects` und `screenshot` als zweiter Textblock).
  Der Aufruf gelingt weiterhin; ab 2.0 ist das Dokument Pflicht. Mit Dokument bleibt die Antwort unveraendert. Vertrag: docs/CONTRACTS.md.
- **Neu:** `get_capabilities.deprecations` kuendigt Pflicht-Dokument und einheitliches Ergebnisformat an; die Parameterbeschreibungen raten nicht mehr zum Weglassen.
- **Tests:** Ruff sauber, Host 174/174, Stage 12 (ein Durchgang) 33/33 und MCP-Probe der Warnung auf 1.1.4 und 26.3.0, Windows. Native Suite nicht erneut gelaufen
  (Addon unveraendert), Opt-in-Gates, Linux und `freecad-smoke` nicht gelaufen.

## 2026-12-26 - Vertrag Version 2.0 (keine Code-Aenderung, keine Versionsaenderung)

- **Doku:** [docs/archive/V2_CONTRACT.md](docs/archive/V2_CONTRACT.md) plant ein einheitliches Ergebnisformat und Pflicht-`doc_name`: neu gezaehlte Bruchliste (127 bzw. 119 von 275 Tools),
  Migration und Teilstufen V2a-V2e. Entscheidungen V1-V10 wie empfohlen bestaetigt, nichts umgesetzt.

## 2026-12-25 - Release 1.10.1 (Tag v1.10.1)

Fehlerbehebung gegenueber 1.10.0: 219 Standard-Tools, Bridge-API 0.12.0. Inhalt: der folgende Eintrag. Text: docs/releases/RELEASE_1.10.1.md.

- **Tests:** Stage 12 (zwei Durchgaenge) 66/66 und native Suite 139/139 je auf 1.1.4 und 26.3.0 unter Windows und Linux/WSL2; Hosttests 169/169, Ruff sauber; Opt-in-Gates (BOM, CAM, BIM 14a, FEM 15a-15d) und Smoke 9/9 auf beiden Versionen (Windows). Opt-in-Gates unter Linux nicht gelaufen.

## 2026-12-25 - Skizzenmass meldet keinen falschen Erfolg mehr (nach 1.10.0, keine Versionsaenderung)

- **Behoben, Verhalten geaendert:** `sketch_set_constraint_value` meldete Erfolg, auch wenn ein spaeteres Feature dadurch ungueltig wurde (Ursache: nach dem
  Neuberechnen wurde der Objektzustand nicht geprueft). Jetzt `recompute_failed` mit den betroffenen Objekten, der alte Wert bleibt. Vertrag: docs/CONTRACTS.md.
- **Tests:** Ruff sauber, Host 169/169, neuer nativer Test (vor der Korrektur rot auf 1.1.4), native Suite 139/139 und Stage 12 (ein Durchgang) 33/33 auf 1.1.4 und 26.3.0, Windows. Opt-in-Gates, Linux und `freecad-smoke` nicht gelaufen.

## 2026-12-25 - Release 1.10.0 (Tag v1.10.0)

Additiv gegenueber 1.9.0: 219 Standard-Tools, Bridge-API 0.12.0, keine geaenderten Aufrufe. Inhalt: die drei folgenden Eintraege. Text: docs/releases/RELEASE_1.10.0.md.

- **Tests:** Stage 12 (zwei Durchgaenge) 66/66 und native Suite 138/138 je auf 1.1.4 und 26.3.0 unter Windows und Linux/WSL2; Hosttests 169/169, Ruff sauber; Opt-in-Gates (BOM, CAM, BIM 14a, FEM 15a-15d) und Smoke 9/9 auf beiden Versionen (Windows). Opt-in-Gates unter Linux nicht gelaufen.

## 2026-12-25 - Toolset `basic` mit Hinweis fuer die KI (nach 1.9.0, keine Versionsaenderung)

- **Neu:** `FREECAD_MCP_TOOLSETS=basic` laedt 44 Tools fuer normale Teile, ohne `core`; weitere Sets werden addiert (`basic,sketch`). Standard unveraendert (219 Tools).
- **Neu:** Fehlt ein Teil der Standard-Tools, nennen MCP-Instructions, `get_capabilities.host_toolsets` (`notice`, `not_loaded`) und `freecad://guide/toolsets` die
  fehlenden Sets, die Einstellung und den noetigen Neustart. Vertrag: docs/CONTRACTS.md.
- **Tests:** Ruff sauber, Host 169/169, Stage 12 (ein Durchgang) 33/33 auf 1.1.4 und 26.3.0, Windows; ueber den echten MCP-Transport mit `basic` auf beiden eine Platte
  modelliert und als STEP exportiert. Native Suite nicht erneut gelaufen (Addon unveraendert), Opt-in-Gates und Linux nicht gelaufen.

## 2026-12-25 - Volumenaenderung und Aussenmasse in PartDesign-Ergebnissen (nach 1.9.0, keine Versionsaenderung)

- **Neu (additiv):** Alle PartDesign-Feature-Ergebnisse liefern `volume_change` (mm^3, gegen das Basisfeature; 0 = das Feature hat nichts veraendert) und `bounding_box`
  (`min`/`max` in mm, exakte BRep-Grenzen in Body-Koordinaten). Vertrag: docs/CONTRACTS.md.
- **Tests:** Host 168/168, Ruff sauber, native Suite 138/138 und Stage 12 (ein Durchgang) 33/33, je FreeCAD 1.1.4 und 26.3.0, Windows. Neuer nativer Test
  `test_partdesign_results_report_volume_change_and_bounding_box`, Pruefung im MCP-Gate `edge_filter`. Opt-in-Gates und Linux nicht gelaufen.

## 2026-12-25 - Quellpaket im GitHub-Release 1.8.0 ersetzt

- **Behoben:** `freecad_mcp_server-1.8.0.tar.gz` und `SHA256SUMS.txt` im Release v1.8.0 ausgetauscht (2740483 -> 1606804 Byte). Neu aus dem Tag v1.8.0 gebaut: genau die
  Dateien des Tags plus `PKG-INFO`, ohne die 70 `.claude`-Eintraege. Einzige weitere Abweichung zum alten Paket: `memory.md` enthaelt jetzt den Stand des Tags.
  Wheel unveraendert. Neue SHA-256 des sdist: `d4c20dabd161bb1b3ecdf6cac43fb088c49b885b210320b977242b90ead439c1`.
- **Tests:** Dateien nach dem Hochladen erneut geladen, Pruefsummen stimmen.

## 2026-12-25 - Quellpaket ohne lokale Agenten-Ordner (nach 1.9.0, keine Versionsaenderung)

- **Behoben:** Das sdist nahm `.claude/worktrees` aus dem Arbeitsbaum mit (70 Eintraege im Quellpaket von 1.8.0; Suche nach gaengigen Token-, Schluessel- und Passwortmustern ohne
  Treffer). Ursache: `.claude` steht nicht in `.gitignore`, hatchling schliesst nur Ignoriertes aus. Jetzt `exclude = ["/.claude"]` in `pyproject.toml`. Wheel nicht betroffen;
  1.9.0 wurde aus dem sauberen Git-Stand gebaut.
- **Tests:** Bau aus dem Arbeitsbaum mit vorhandenem Worktree: sdist enthaelt genau die Dateien aus `git ls-files` plus `PKG-INFO`; neuer Hosttest
  `test_source_package_excludes_local_agent_files`, Host 168/168, Ruff sauber. FreeCAD-Laeufe entfallen (keine Aenderung an Server oder Addon).

## 2026-12-25 - Release 1.9.0 (Tag v1.9.0, Commit 0ffa670)

- **Umfang:** alle Eintraege vom 2026-12-24 (Skizzenprofile, Stapelaufruf Q1/Q2, Umleitung auf den Tip, Kantenfilter K1/K2). Zwei Migrationen: `expression_driven` in
  `sketch_set_constraint_value`, `dependency_conflict` in `sketch_set_attachment`. Notizen: [docs/releases/RELEASE_1.9.0.md](docs/releases/RELEASE_1.9.0.md).
- **Toolzahlen:** Standard 219 (vorher 218), alle sechs Sets 275; Bridge-API 0.12.0 unveraendert.
- **Tests:** Stage 12 `--workers 3 --passes 2` 66/66 und native Suite 137/137 auf 1.1.4 und 26.3.0, jeweils Windows und Linux/WSL2 (Linux 1642 s / 2310 s);
  dazu `stage13e` und `stage13f` (grbl, linuxcnc) auf beiden Versionen (Windows); lokaler `ci_freecad_smoke` 9/9 auf beiden.
- **Nicht gelaufen:** Opt-in-Gates unter Linux, `freecad-smoke` auf GitHub.

## 2026-12-24 - Kantenfilter fuer Part und im Stapelaufruf (K2, nach 1.8.0, keine Versionsaenderung, Commit b2a601e)

- **Neu:** `part_fillet` und `part_chamfer` nehmen statt `edges` auch `edge_filter`; Ergebnis zusaetzlich `selected_edges`.
- **Neu:** `execute_batch`/`start_batch_job` nehmen `partdesign_fillet` und `partdesign_chamfer` mit `edge_filter` (zusammen 29 Operationen ohne BIM). `base_name` darf `{"$ref": id}` auf ein
  Feature, Muster, Fillet oder Chamfer sein. Eine verrundete Platte mit Loch ist damit ein Aufruf und ein Undo-Schritt; eine falsche Kantenzahl rollt den Stapel zurueck.
- **Geaendert:** `edges` ist bei `part_fillet`/`part_chamfer` im Schema nicht mehr Pflicht (genau eines von beiden). Bestehende Aufrufe gelten weiter.
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 167/167, Ruff sauber; nativ 137/137 (neu `test_edge_filter_on_part_objects_and_in_batches`); Stage 12 `--workers 3 --passes 2`
  66/66 auf beiden (2290 s / 2812 s); neun Opt-in-Gates je Version; lokaler `ci_freecad_smoke` 9/9 auf beiden.
- **Nicht gelaufen:** Linux, `freecad-smoke` auf GitHub, `stage13e/13f`.

## 2026-12-24 - Kantenfilter fuer Fillet und Chamfer (K1), Kantenverlust auf FreeCAD 1.1.4 behoben (nach 1.8.0, keine Versionsaenderung, Commit 25bc693)

- **Neu:** `partdesign_fillet` und `partdesign_chamfer` nehmen statt `edges` auch `edge_filter` (`{"filters": {...}, "expected_count": n}`): Kanten im selben Aufruf beschreiben.
  Bei falscher Anzahl aendert sich nichts, `selection_count_mismatch` listet die Treffer. Ergebnis zusaetzlich `selected_edges`. Vertrag: [docs/EDGE_FILTER.md](docs/EDGE_FILTER.de.md).
- **Neu:** Kantenmerkmale `convexity` (`convex`/`concave`) und `on_face` in `list_subelements` und `select_subelement`. `edge_filter` trifft Nahtkanten und tangentiale Uebergaenge nie.
- **Geaendert:** `edges` ist im Schema beider Tools nicht mehr Pflicht (genau eines von beiden, sonst Fehler). Bestehende Aufrufe gelten weiter.
- **Behoben (nur FreeCAD 1.1.4):** Nach Fillet oder Chamfer an senkrechten Pad-Kanten scheiterte die erste Aenderung von Pad oder Skizze (`Invalid edge link`). Ursache: FreeCAD
  benennt diese Kanten bei den ersten zwei Neuberechnungen intern um. Beide Tools berechnen die Basis jetzt vorher neu, bis die Namen stabil sind.
  Schon vorhandene oder in der Oberflaeche angelegte Verrundungen sind nicht erfasst.
- **Doku:** README-Beispiel mit veraltetem `edges=["Edge1", ...]` ersetzt.
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 166/166, Ruff sauber; nativ 136/136 (neu `test_edge_filter_and_first_change_after_dressup`); neues Gate `edge_filter`,
  Stage 12 `--workers 3 --passes 1` 33/33 auf beiden (1377 s / 1718 s); neun Opt-in-Gates je Version gruen. Ein erster Stage-12-Lauf war nicht verwertbar: Die
  Windows-Speicheroptimierung lief waehrenddessen, Testordner in `%TEMP%` verschwanden; Wiederholung mit Testablage auf D:.
- **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## 2026-12-24 - Flaechen des eigenen Body werden auf den Tip umgeleitet (nach 1.8.0, keine Versionsaenderung, Commit ef92607)

- **Behoben:** `sketch_set_attachment`, `partdesign_datum` und `up_to_face` bei Pad/Pocket nahmen eine Flaeche des eigenen Body an. Ursache: Der Body haengt vom neuen Element
  ab; diesen Kreis rechnet FreeCAD nur zufaellig richtig (Messung Bezugsebene: 1 von 6 auf 1.1.4, 3 von 6 auf 26.3.0). Jetzt wird dasselbe Unterelement des Tips
  verwendet, das Ergebnis nennt `redirected_support`. Vertrag: `docs/CONTRACTS.md`.
- **Geaendert (Migration):** `sketch_set_attachment` lehnt eine Flaeche ab, deren Feature aus dieser Skizze entstanden ist (`dependency_conflict`).
- **Doku:** Vertragsentwurf Kantenfilter [docs/EDGE_FILTER.md](docs/EDGE_FILTER.de.md), nicht umgesetzt, E1-E6 offen.
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 166/166, Ruff sauber; nativ 135/135 (neu `test_own_body_faces_are_taken_from_the_tip`; auf 26.3.0 `test_stage15d_fem_solve_native`
  erst in der Wiederholung ohne parallelen Lauf, gemeinsamer Temp-Ordner); Stage 12 `--workers 3 --passes 1` 32/32 auf beiden; neun Opt-in-Gates je Version gruen.
- **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## 2026-12-24 - Variablen, Bezugselemente, Muster und Lofts im Stapelaufruf (Q2, nach 1.8.0, keine Versionsaenderung, Commit 88f76e4)

- **Neu:** `execute_batch`/`start_batch_job` nehmen `create_varset`, `partdesign_datum`, `partdesign_linear_pattern`, `_polar_pattern`, `_mirrored`, `_multi_transform`,
  `_loft` und `_subtractive_loft` (zusammen 27 Operationen). `{"$ref": id}` gilt auch fuer `feature_name`, `axis_name`, `direction_name`, `plane_name` und je Eintrag in
  `feature_names`, `sketch_names` und `transformations`; Art des Zielschritts und Art des Bezugselements werden vorab geprueft.
  Vertrag: [docs/BATCH_MODELING.md](docs/BATCH_MODELING.de.md).
- **Toolzahlen:** unveraendert (Standard 219, alle sechs Sets 275); Gate `batch_modeling` erweitert (weiter 32 Stage-12-Gates).
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 166/166, Ruff sauber; native Suite 134/134 auf beiden (fuenf Teile je Version); Stage 12 `--workers 3 --passes 1`
  32/32 auf beiden; neun Opt-in-Gates je Version gruen.
- **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## 2026-12-24 - Skizze und PartDesign im Stapelaufruf (Q1), Bindungen nach Undo/Redo (nach 1.8.0, keine Versionsaenderung, Commit 6ff48a3)

- **Neu:** `execute_batch`/`start_batch_job` nehmen `partdesign_body`, `create_sketch`, `partdesign_pad`, `_pocket`, `_revolution`, `_groove` und `_hole` (zusammen 19
  Operationen): ein ganzes Teil in einem Aufruf und einem Undo-Schritt. `body_name` und `sketch_name` nehmen `{"$ref": id}`, die Art des Zielschritts wird
  vorab geprueft; Flaechen- und Kantenauswahlen werden abgelehnt. Vertrag: [docs/BATCH_MODELING.md](docs/BATCH_MODELING.de.md) (D1-D5 bestaetigt).
- **Behoben:** Objekte, die durch `redo`, `undo` einer Loeschung oder das Rollback einer Bridge-Transaktion wieder entstehen, folgten ihren Variablen nicht mehr.
  Ursache: FreeCAD stellt die Expression wieder her, aber nicht ihre Meldekette. Expressions werden jetzt neu gesetzt; `undo`/`redo` nennen die Objekte additiv in
  `rebound_expressions`. **Grenze:** Die Schaltflaechen in FreeCAD laufen nicht ueber den Server und verlieren die Bindung weiterhin.
- **Toolzahlen:** unveraendert (Standard 219, alle sechs Sets 275). Neues Stage-12-Gate `batch_modeling` (32. Gate). Bridge-API unveraendert.
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 165/165, Ruff sauber; native Suite 133/133 auf beiden (auf 1.1.4 in vier parallelen Teilen); Stage 12
  `--workers 4 --passes 1` 32/32 auf beiden; neun Opt-in-Gates je Version gruen.
  Testfehler behoben: `test_sketch_profiles_drive_solids` hing eine Skizze an eine Flaeche ihres eigenen Body (Abhaengigkeitskreis, rechnet nur zufaellig richtig, auf 1.1.4
  sporadisch rot); jetzt Flaeche des Pads, danach 53 Wiederholungen ohne Fehler.
- **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## 2026-12-24 - Skizzenprofile P1-P3: `sketch_add_profile`, Stapelaufruf, Schutz gebundener Masse (nach 1.8.0, keine Versionsaenderung, Commit 15d592b)

- **Neu:** `sketch_add_profile` (Toolset `sketch`): ein Aufruf legt in einer vorhandenen Skizze ein vollstaendig bestimmtes Profil an (Rechteck auch mit Eckenradius,
  Langloch, Kreis, Lochraster, Lochkreis, regelmaessiges Vieleck). Masse heissen `<name>_<Mass>` und sind Zahlen oder an Variablen, Tabellenzellen und
  Objekteigenschaften gebunden. Vertrag: [docs/SKETCH_PROFILES.md](docs/SKETCH_PROFILES.de.md).
  `execute_batch`/`start_batch_job` nehmen `sketch_add_profile` als zwoelfte Operation. `sketch_info` nennt je Constraint `name`.
- **Geaendert (Migration):** `sketch_set_constraint_value` lehnt Masse mit Expression mit `expression_driven` ab; bisher wurde der Wert angenommen und beim naechsten
  Recompute wieder ersetzt. Abhilfe: Variable aendern oder Bindung mit `set_expression` (`null`) loesen.
- **Toolzahlen:** Standard 219 (vorher 218), alle sechs Sets 275. Neues Stage-12-Gate `sketch_profiles` (31. Gate). Bridge-API 0.12.0 unveraendert.
- **Tests (Windows, FreeCAD 1.1.4 und 26.3.0):** Host 164/164, Ruff sauber; native Suite 131/131 auf beiden (sechs neue `test_sketch_profiles_*`); Stage 12
  `--workers 3 --passes 1` 31/31 auf 1.1.4 (1391 s) und 26.3.0 (1681 s); Opt-in-Gates `bom_m1_m2`, `bom_m4_techdraw`, `stage13a/13b`, `stage14a`, `stage15a-15d` je Version gruen
  (`stage15d` auf 1.1.4 erst in der Wiederholung: der Test vergleicht einen gemeinsamen Temp-Ordner, in den der gleichzeitige 26.3-Lauf schrieb).
- **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## 2026-12-22 - Release 1.8.0: Part-Wedge/-Helix/-ShapeString, Dokumentvergleich, Annotationen, VarSet, Berichtsansicht, 3MF/IGES (Commits e79fcd1, 528626a; Tag v1.8.0 folgt)

**Nachpruefung Zaehler-Gates und Transaktionsbefund:** Zaehler-Gates (`bom_m1_m2`, `bom_m4_techdraw`, `stage13a/13b/13e`, `stage13f` grbl+linuxcnc, `stage14a`, `stage15a-15d`) auf Windows 1.1.4 und 26.3.0: 24/24 Exit 0 (nur Exit-Code ausgewertet). Befund 'offene Transaktion' geklaert: kein Produktfehler. `run_parameter_study` hinterlaesst keine Anwendungstransaktion (neue Pruefung `FreeCAD.getActiveTransaction()` nach dem Lauf besteht); Ursache war der Test selbst: seine 'foreign'-Transaktion wurde nur per `doc.abortTransaction()` beendet, die Anwendungstransaktion blieb offen. Behoben in `tests/freecad_integration.py` (schliesst sie mit `closeActiveTransaction`, prueft danach leer); native Suite 125/125 auf 1.1.4 (160 s) und 26.3.0 (201 s), nicht committet.

**Nachweis (nachgetragen):** Nachpruefung auf Stand e79fcd1 (Stage 12, `--workers 3 --passes 2`, 60 Aufgaben, 30 Gates): Windows 26.3.0 60/60 (2311 s), Linux/WSL2 1.1.4 60/60 (1366 s), Linux/WSL2 26.3.0 60/60 (1703 s); native Suite unter Linux 125/125 auf 26.3.0 und 1.1.4. Zusammen mit Windows 1.1.4 60/60 und nativer Suite 125/125 (Windows, beide Versionen) ist Stage 12 auf allen vier Kombinationen nachgewiesen. Nicht gelaufen: `freecad-smoke`, Zaehler-Gates `bom_*`/`stage13*`/`stage14a`/`stage15*` (nur Toolzahlen angepasst).

- **Neu:** `part_wedge` (Part::Wedge, zehn Pflichtwerte in mm mit Grenzen), `part_helix` (Part::Helix: Steigung, Hoehe, Radius, Kegelwinkel -80..80 Grad, linksgaengig, <= 1000 Windungen; liefert Laenge, Windungen, Bounding-Box),
  `part_shapestring` (Draft-ShapeString; Schrift nur die mit FreeCAD gelieferte osifont oder ein ausdruecklich genannter absoluter `.ttf`/`.otf`/`.ttc`-Pfad mit Signaturpruefung, keine Suche; `name` wird das Label, der Verweis ist der
  zurueckgegebene `name`), `compare_document_state` (Toolset `core`, lesend: gespeicherte `.FCStd` gegen das offene Dokument; Volumen, Flaeche, optional Masse, Bounding-Box, Schwerpunkt, Solid-/Flaechen-/Kantenzahl, Objektliste je Objekt mit
  Toleranzen; Datei nur als Archiv gelesen, kein Dokument geoeffnet, nichts neu berechnet oder geschrieben). Entscheidung: eigenes Tool statt Erweiterung von `lint_document` (andere Eingabe und Ausgabe). Vertrag: `docs/CONTRACTS.md`.
- **Geaendert:** `part_extrude` akzeptiert zusaetzlich ein Compound aus ausschliesslich Flaechen (ShapeString-Schrift); alle anderen Eingaben wie bisher abgelehnt.
- **Toolzahlen:** Standard 218 (vorher 214), `core` 80, `all,bim,fem,procurement,cam` 270, mit allen sechs Sets 274; README EN/DE, Host-Tests und Gate-Skripte nachgezogen. Neues Stage-12-Gate `part_additions` (30. Gate).
- **Tests:** Host 162/162 (+`test_part_additions_schemas_and_forwarding`), Ruff sauber; nativ neu `test_part_wedge_helix_shapestring` und `test_compare_document_state`, Suite 125/125 auf FreeCAD 1.1.4 und 26.3.0 (Windows);
  Gate `mcp_smoke.py --part-additions-only` 2 Durchlaeufe gruen auf 1.1.4 und 26.3.0, `--contracts-only` auf 1.1.4 gruen; API-Snapshots 1.1.4/26.3.0 neu (`Part::Wedge`, `Part::Helix`; nur Ergaenzungen).
  Oracle: Wedge `V = h/6 (A1 + 4 Am + A2)` (Stumpf, Grat, Spitze), Helix-Laenge `turns * sqrt((2 pi r)^2 + p^2)`, ShapeString-Flaeche skaliert mit Hoehe^2, extrudierte Schrift `A * h`; Undo/Redo, Speichern/Wiederoeffnen.
- **Stage 12:** `run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4 **60/60 in 1589,9 s** (30 Gates x 2). Ein erster Lauf endete 40/60, weil ein Worker mit `WinError 10055` (Socket-Pufferspeicher) ausstieg; Wiederholung gruen. Nicht gelaufen: Stage 12 auf 26.3.0 und Linux, `freecad-smoke`, die Zaehler-Gates `bom_*`, `stage13*`, `stage14a`, `stage15*` (nur Zahlen angepasst).
- **Befund (nicht behoben):** `test_parameter_study_native` hinterlaesst eine offene Anwendungs-Transaktion (`FreeCAD.getActiveTransaction()`), danach scheitert die erste aendernde Operation auf einem neuen Dokument mit `transaction_conflict`; die neuen nativen Tests
  schliessen sie zu Beginn. Ursache im Codepfad von `run_parameter_study` ungeklaert.
- **Grenzen:** ShapeString nur einzeilig; die Schrift wird nicht auf fehlende Glyphen geprueft (nur ein Ergebnis ganz ohne Flaeche wird mit `operation_failed` abgelehnt; das Verhalten bei einzelnen fehlenden Zeichen ist nicht untersucht); Vergleich nur ueber Objektnamen (Umbenennung = entfernt + neu), Masse nur mit angegebener Dichte, Formen nicht neu berechneter (touched) Objekte stehen in `touched_objects`.

## 2026-12-22 - Tool-Annotationen, VarSet, Berichtsansicht, 3MF/IGES (nach 1.7.0, nicht committet, keine Versionsaenderung)

**Nachweis auf allen Laufzeiten (nachgetragen):** Stage 12 (`--workers 3 --passes 2`, 58 Aufgaben, 29 Gates) mit den Aenderungen dieses Eintrags: Windows 1.1.4 58/58 (1531 s), Windows 26.3.0 58/58 (1980 s), Linux/WSL2 1.1.4 58/58 (1407 s), Linux/WSL2 26.3.0 58/58 (1742 s); native Suite unter Linux 123/123 auf 26.3.0 und 1.1.4. Nicht gelaufen: `freecad-smoke`.
**Doku**: README EN/DE: Abschnitt FreeCAD-Versionen und Checkliste W4 auf FreeCAD 26.3.0 (finales Release 2026-12-03) aktualisiert.

- **Neu:** MCP-Annotationen fuer jedes Tool (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`), zentral in
  `src/freecad_mcp/annotations.py` abgeleitet und in `SchemaMCP.tool` gesetzt; Toolnamen, Schemas und Defaults unveraendert.
  VarSet-Tools `create_varset`, `edit_varset`, `inspect_varset` (`App::VarSet`, Variablen mit Typ und Einheit, atomar, Undo/Redo, Bindung per
  `set_expression`); `get_console_log` (lesender Zugriff auf die Berichtsansicht, begrenzt, mit Cursor/Zeit/Stufenfilter);
  `exchange_export`/`exchange_import` um `3mf` und `iges` erweitert.
- **Toolzahlen:** Standard 214 (vorher 210; +3 VarSet, +1 Berichtsansicht), mit allen sechs Opt-in-Sets 270 (vorher 266); `all,bim,fem,procurement,cam` 266.
  Bridge-API 0.12.0 und Version 1.7.0 unveraendert (Vertragserweiterung ohne Migration; Entscheidung ueber Versionsnummer beim Benutzer).
- **Geaendert:** Capabilities `exchange.formats` um `iges` und `3mf`; README EN/DE, `docs/CONTRACTS.md`, `docs/USER_GUIDE.md`; API-Snapshots 1.1.4 und
  26.3.0 neu aufgenommen (nur Ergaenzungen: `App::VarSet`, `Part.Shell`, `Part.Solid`, `Part.read`).
- **Grenzen:** Die Berichtsansicht speichert keine Meldungsstufe; `level` wird aus dem Text abgeleitet (`level_source: text_heuristic`), Debug-Log-Zeilen fehlen,
  `since_time` kennt nur die Uhrzeit. Kein eigener Pfad am GUI-Executor vorbei (Qt nur im GUI-Thread). 3MF ist ein zusammengefuehrtes Dreiecksnetz in mm; IGES liest
  lose Flaechen und naeht sie nur bei geschlossener Schale zu einem Volumenkoerper (Farben/Struktur gehen verloren). `ImportGui.insert` liefert fuer IGES in der GUI
  keine Objekte, daher `Part.read`.
- **Tests:** neu `test_every_tool_has_annotations` (266 Tools mit allen Sets: Annotationen, lesende Tools idempotent/nicht zerstoerend, bekannte zerstoerende Tools),
  nativ `test_x1_varset_native`, `test_x2_console_log_native`, `test_x3_exchange_3mf_and_iges_native`; MCP-Gate `tool_additions` (neues Gate Nr. 29 in
  `mcp_smoke.py`, `--tool-additions-only`, `GATE_SECONDS`). Ergebnisse: siehe memory.md (Eintrag 2026-12-22 Tool-Annotationen).

## 2026-12-22 - Native Suite nach Release 1.7.0 auf 26.3.0 und Linux
- **Tests:** `freecad_integration.py` (120 Tests) auf Windows 26.3.0 120/120 (184 s), Linux/WSL2 26.3.0 120/120 und Linux 1.1.4 120/120 (Skript `native150_linux.sh`, Repo-Kopie `~/repo150`); damit ist die in den 1.7.0-Release-Notizen als offen genannte Luecke geschlossen. Kein Code geaendert.

## 2026-12-22 - Release 1.7.0 (Tag v1.7.0)

- **Geaendert:** Version 1.7.0 (`pyproject.toml`, README EN/DE, `docs/releases/RELEASE_1.7.0.md`); Standard bleibt 210 Tools, Bridge-API 0.12.0 unveraendert, keine Migration.
  Inhalt seit 1.6.0: Mehrinstanz je Agent (A1), opt-in Dokumentsperren/Aktivitaetsprotokoll (A2/A4, Toolset `coordination`, 214 mit `all,coordination`),
  Bruecken-Token (A3), Freigabedialoge Modus `all` (D), CAM-Waterline (G), Plattformstatus (E), Ruff-Gate (C), paralleler Stage-12-Treiber (F), Gate-Aufteilung.
- **Tests (Release-Stand):** Stage 12 `run_stage12_parallel.py --workers 3 --passes 2`: Windows 1.1.4 56/56 (1649 s), Windows 26.3.0 56/56 (1443 s),
  Linux 1.1.4 56/56 (1310 s), Linux 26.3.0 56/56 (1668 s); Host 159/159; native Suite 1.1.4 120/120; `freecad-smoke` lokal 9/9 auf 1.1.4 und 26.3.0 und
  GitHub Actions Run 50995329651 (1.1.4 und 26.3.0) success.
- Offen: native Suite auf 26.3.0/Linux nicht neu gelaufen (Stage 12 und Smoke dort gruen); Tapping, CAM-Simulation, echte Maschine, FEM-Ergebnisansicht, B19.

## 2026-12-21 - Ruff-Regeln erweitert, langsamste Stage-12-Gates aufgeteilt

**Geaendert (nur Test-/Lint-Infrastruktur, keine Tool- oder Vertragsaenderung):**
- Ruff `select` um E402, E702, E731, B006 erweitert; 35 Treffer behoben (11 Lambdas zu `def`, 14 Semikolon-Zeilen getrennt,
  6 B006 in `server.py` und 4 E402 mit begruendetem `noqa`; Schema-Defaults bleiben unveraendert).
- Gate `stage12b_draft` geteilt in `stage12b_draft` (Elemente) und `stage12b_draft_arrays` (Arrays); Gate `stage12b_partdesign_b`
  geteilt in `_b` (Bohrungen/Dress-ups), `_b_patterns` und `_b_edits` (je ein Rumpf mit `scope`, neue Schalter
  `--stage12b-draft-arrays-only`, `--stage12b-partdesign-b-patterns-only`, `--stage12b-partdesign-b-edits-only`). 28 Gates, 56 Aufgaben.
  Erster Teilungsversuch scheiterte (0/3) an Namen aus anderen Bereichen (`dress`, `polar`, `prismatoid`); behoben, per AST geprueft.

**Tests:** Host 159/159, Ruff alle Regeln gruen; native Suite Windows 1.1.4 120/120 (175 s);
`run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4: **56/56 in 1649 s** (vorher 50/50 in 2982 s).
Zwei Laeufe zuvor brachen mit `No space left on device` ab (C: voll, Ursache ausserhalb des Projekts; nach Freigabe von 17 GB gruen).
Nicht gelaufen: 26.3.0/Linux mit der neuen Aufteilung, `freecad-smoke`.

## 2026-12-21 - Stage 12 nach C und G unter Linux, Gate-A4-Aufraeumfehler behoben

- **Behoben (Test):** In `check_stage9` (Assembly-Gate A4) blieben sporadisch die beim Oeffnen der Baugruppe
  automatisch nachgeladenen Dokumente `base` und `slider` offen (FreeCAD schliesst verknuepfte Quelldokumente nicht
  immer mit der Baugruppe); die Schlussassertion scheiterte und verdeckte den eigentlichen Zustand. Das Aufraeumen
  schliesst diese Dokumente jetzt und meldet sie. Kein Produktfehler.
- **Tests:** Linux/WSL2 FreeCAD 1.1.4 50/50 in 1490 s. Linux 26.3.0: erster Lauf 40/50 (Fehler vor der Korrektur),
  5 Wiederholungen der Gates A4, A1, A3, stage12b_legacy, stage12b_mesh je 10/10 nach der Korrektur, danach Gesamtlauf 50/50 in 1814 s.

## 2026-12-21 - Stage 12 nach C und G auf 26.3.0 (Windows)

- **Tests:** Paralleler Stage-12-Gesamtlauf (3 Instanzen, 2 Durchgaenge) auf FreeCAD 26.3.0 50/50 in 2850 s.

## 2026-12-21 - Stage 12 nach C und G (Windows 1.1.4)

- **Tests:** Stage-12-Gesamtlauf (paralleler Treiber, 3 Instanzen, 2 Durchgaenge) 50/50 in 2982 s.
  Zwei fruehere Laeufe waren ungueltig: 41/50 (Gate A4 brach ab, echte Ursache durch die
  `finally`-Assertion verdeckt) und 0/50 (Temp-Verzeichnisse der Worker von aussen geloescht,
  Ursache ungeklaert). Der dritte Lauf nutzte ein eigenes Temp-Basisverzeichnis.
- **Geaendert (Tests):** `tests/mcp_smoke.py` zeigt Aufraeumfehler vor Gates und bei A4 an und
  maskiert den eigentlichen Fehler nicht mehr. Der A4-Abbruch trat im gruenen Lauf nicht auf (nicht reproduziert).

## 2026-12-21 - E und G: Plattformen (nicht pruefbar), CAM-Waterline
- Neu (G): CAM `kind: waterline` in `cam_create_operation`/`cam_edit_operation` (Konturen konstanter Z-Hoehe, `step_down_mm` als Lagenabstand, `sample_interval_mm`); keine neuen Tools. Korrektur: OpenCAMLib (`opencamlib` 2023.01.11) wird mit FreeCAD ausgeliefert (Windows und Linux-AppImages, 1.1.4 und 26.3.0); die fruehere Aussage "nicht ausgeliefert" kam vom Importnamen `ocl`.
- Tests: `test_stage13m_cam_waterline_native` (1.1.4 und 26.3.0; Teilmenge CAM-Tests 12/12 auf 26.3.0), MCP-Gate `stage13e_cam_reference.py` mit Waterline gruen auf Windows und Linux/WSL2, je 1.1.4 und 26.3.0; Host 159/159, Ruff ohne Befund. Nicht gelaufen: Stage 12 danach.
- Entscheidungen: Tapping nicht umgesetzt (GRBL-Post gibt G84 nicht aus, keine Schneidbewegung), Simulation bleibt ausgeschlossen.
- E: Plattformen konnten nicht geprueft werden (kein Mac, kein natives Linux, WSL2 ohne sudo fuer Flatpak). Neu: `docs/PLATFORMS.md` mit Status und Pruefablauf fuer Dritte.

## 2026-12-21 - C: Ruff-Gate auf alle F-Regeln erweitert
- Geaendert: `pyproject.toml` `select = ["E9", "F"]` (vorher nur `E9, F63, F7, F82`): jetzt auch ungenutzte Importe/Variablen und Neudefinitionen. 37 Treffer behoben: 8 echte unbenutzte Importe entfernt, Importe mit Nebenwirkung (`FreeCAD`, `FreeCADGui`, `Mesh`, `Part`) mit `# noqa: F401` und Begruendung markiert, absichtlich ungenutzte Rueckgabewerte in Tests mit Unterstrich benannt, doppelte Hilfsfunktion `prismatoid` in `mcp_smoke.py` entfernt, Schleifenvariable `part` in einem Test umbenannt (ueberdeckte ein Modul).
- Tests: `ruff check src freecad_addon tests scripts` (0.17.8, wie in CI) ohne Befund; Host 159/159; native Suite 119/119 auf FreeCAD 1.1.4 (Windows). Nicht neu gelaufen: `--stage12-only` (Aenderungen nur in Testhilfen und ungenutzten Importen/Namen).
- Offen: weitere Regeln (E731 Lambda-Zuweisung, E702 Semikolon, B006, E402) bleiben ausserhalb des Gates.

## 2026-12-21 - D: Freigabedialoge, Modus `all` und echte Bedienung
- Neu: Phasen `all_deny`/`all_allow` im Gate `tests/stagec7d_approval.py` (Modus `all`: aendernde Aufrufe an vorhandenen Dokumenten fragen, Lesen und Dokumentanlage nicht; abgelehnte Aenderung laesst das Dokument unveraendert); manuelles Gate `tests/stagec7d_mouse.py` fuer den echten Qt-Dialog (nicht automatisiert).
- Tests: Gate gruen auf Windows 1.1.4 und 26.3.0, Linux/WSL2 1.1.4 und 26.3.0; echter Dialog vom Benutzer bedient: Nein -> `approval_denied`, Modell unveraendert; Ja -> Objekt geloescht. Kein Produktcode geaendert.

## 2026-12-20 - B: Benutzerhandbuch mit Client-Konfigurationen und Beispielablaeufen
- Neu: `docs/USER_GUIDE.md` (Installation in drei Schritten, Konfigurationen fuer Claude Desktop, Claude Code, VS Code, Cursor u. a., uvx, Quellbaum, Mehr-Agenten-/Token-Beispiel; Tabelle aller `FREECAD_MCP_*`-Variablen; fuenf Beispielablaeufe; Fehlertabelle). README EN/DE verweisen darauf.
- Tests: `tests/test_user_guide.py` (3 Tests: JSON-Bloecke gueltig, jede genannte Umgebungsvariable im Code vorhanden, jeder genannte Werkzeugname definiert). Die Beispielablaeufe selbst sind Gespraechsvorlagen und nicht automatisch ausgefuehrt.

## 2026-12-20 - A3: optionales Bruecken-Token (`FREECAD_MCP_TOKEN`)
- Neu (opt-in, Default unveraendert aus): gemeinsames Geheimnis zwischen MCP-Server und Addon. Der Server sendet `Authorization: Bearer <Token>`, die Bruecke prueft vor jeder Verarbeitung in konstanter Zeit (`auth.py`, `RequestHandler.do_POST`) und antwortet sonst mit HTTP 401. Gilt fuer alle Methoden einschliesslich `ping`. Das Token erscheint in keinem Log, Fehler oder Tool-Ergebnis; `get_capabilities.authentication.token_required` nennt nur, ob eines verlangt wird.
- Fehlerbilder: `connect`/andere Tools melden "the bridge requires a token: set the same FREECAD_MCP_TOKEN ..."; ein fehlerhaftes Token (<16 oder >512 Zeichen, Leerzeichen, Steuerzeichen) stoppt Bruecke bzw. MCP-Server mit klarer Meldung statt still offen zu laufen. Grenzen: kein TLS, kein Schutz vor Prozessen desselben Benutzers (Umgebung lesbar); Vertrag in `docs/CONTRACTS.md` ("Bridge-Token"), README EN/DE.
- Tests: Host `tests/test_auth.py` (7), Host gesamt 156/156 (Windows, venv Python 3.10); Gate `tests/stagea3_token.py` (zwei Instanzen: gesichert/offen; kein/falsches/fehlerhaftes Token abgelehnt, richtiges geht, Token in keiner Ausgabe) gruen auf Windows 1.1.4 und 26.3.0 sowie Linux/WSL2 1.1.4 und 26.3.0; Gate A2 nach der Aenderung erneut gruen (Windows 1.1.4).
- Behoben nebenbei: `gui_executor` baute die Qt-Weckklasse beim Import (brach `test_approval` ohne echtes Qt); jetzt `_make_waker()` in `start()`, mit Rueckfall auf den 50-ms-Takt.

## 2026-12-20 - F: Stage-12-Laufzeit (paralleler Treiber, schnellerer GUI-Executor)
- Neu: `tests/run_stage12_parallel.py` (Stage 12 auf N isolierten FreeCAD-Instanzen, LPT-Verteilung, `--workers/--passes/--gates/--weights`, zusammengefuehrter Bericht); `mcp_smoke.py --stage12-tasks=1:gate,...` (gezielte Aufgaben, Dokumente vor jedem Gate schliessen) und Sekunden je Tool im Gate-Report; Host-Test `tests/test_stage12_parallel.py`.
- Geaendert: `gui_executor.py` weckt die GUI sofort statt im 50-ms-Takt (Einzelgate `stage12b_draft` 806 -> 541 s, `stage12b_partdesign_b` 720 -> 551 s); Test-Instanzen starten ohne Fehler-Popups (`start_bridge.FCMacro`, Profil-Seed im Treiber; vom Benutzer bestaetigt).
- Behoben (Test-Infrastruktur): Gate A4 setzt eine leere Instanz voraus und brach bei anderer Reihenfolge ab (Linux-Verteilung); der parallele Modus raeumt vor jedem Gate auf.
- Tests: paralleler Lauf 50/50: Windows 26.3.0 1899 s, Linux/WSL2 1.1.4 1384 s, Linux/WSL2 26.3.0 1711 s, Windows 1.1.4 2549-2974 s (zuletzt 2549 s auf dem Stand mit Token/A3, ohne Last; seriell 92-158 min); Host 156/156. Offen: Gates `stage12b_draft`/`partdesign_b` aufteilen, `draft_inspect`/`list_objects` beschleunigen, native Suite nach dem Executor-Umbau.

## 2026-12-20 - A4: Aktivitaetsprotokoll mit Agenten-ID (opt-in Toolset `coordination`, nicht committet)
- Neu: `get_activity_log(limit, agent)` (Ring von 500 aendernden Aufrufen: Zeit, Agenten-ID, Operation, Dokumente, Status/Fehlercode/`queued`+`job_id`; keine Argumente, keine Lesezugriffe); `get_job` meldet `submitted_by`; `document_locked` nennt `requested_by`. Toolset `coordination` jetzt 4 Tools (214 mit `all,coordination`, Default 210).
- Geaendert (Nachtrag zu A2): Schreibzugriff ohne `doc_name` (z. B. `undo`, `delete_object` mit Default) wird mit `document_required` abgewiesen, solange ein anderer Agent eine gueltige Sperre haelt; vorher umging er die Sperre ueber das aktive Dokument (Luecke in A2, im Live-Gate aufgefallen). Ohne fremde Sperre unveraendert.
- Tests: Host `tests/test_activity.py` (4) und erweiterte `tests/test_locks.py`; Gate `tests/stagea2_locks.py` prueft Protokoll und `document_required` live (Ergebnisse je Laufzeit siehe memory.md).

## 2026-12-20 - A2: Dokumentsperren fuer mehrere Agenten auf einer Instanz (opt-in, nicht committet)
- Neu: Toolset `coordination` (`claim_document`, `release_document`, `get_document_locks`; Default 210 unveraendert, `all,coordination` = 213) und Addon-Schalter `FREECAD_MCP_LOCKS=1`. Sperre je Dokument, fremde Schreibzugriffe (Einzeltool, `execute_batch`, `start_batch_job`, Undo/Redo, Speichern, Schliessen) = `document_locked` mit Eigentuemer/Ablauf in `diagnostics`; Lesen und nicht beanspruchte Dokumente bleiben frei. Agenten-ID `FREECAD_MCP_AGENT_ID` per HTTP-Header. Ablauf per TTL (900 s, max. 4 h), kein Heartbeat.
- Neu: `get_capabilities.document_locks`; Einstufung jeder Bridge-Operation als lesend/Sitzung/schreibend mit Host-Test (eine umbenannte Operation faellt nicht still auf "schreibend").
- Ohne Schalter unveraendert (kein Vertragsbruch). Doku: README EN/DE, `docs/CONTRACTS.md`, `docs/archive/CI_PLAN.md`.
- Tests: Host 141/141 (12 neue); Gate `tests/stagea2_locks.py` gruen auf FreeCAD 1.1.4 und 26.3.0, Windows und Linux/WSL2; A1-Gate danach gruen. Offen: Stage-12-Gesamtlauf und native Suite nicht neu gelaufen, ruff lokal nicht verfuegbar.

## 2026-12-20 - A2: Konzeptentwurf (keine Code-Aenderung)
- `docs/archive/CI_PLAN.md`: Entwurf fuer Dokument-Eigentuemer/Sperren (opt-in, Toolset `coordination`), offene Entscheidungen E1-E4. Nichts umgesetzt, nichts getestet.

## 2026-12-20 - A1: eine FreeCAD-Instanz je Agent (nicht committet)

**Neu**: Umgebungsvariablen `FREECAD_MCP_HOST` / `FREECAD_MCP_PORT`. Addon (`InitGui.py`, neues Modul `freecad_ai_bridge/endpoint.py`): ueberschreiben die gespeicherten Einstellungen Host/Port; Server (`connection.default_endpoint()`): `FreeCADConnection()` und `connect` ohne Argumente (unveraenderte Standardwerte) folgen der Variable; ein ungueltiger Port ist ein Fehler, kein stiller Rueckfall. Portkonflikt beim Start nennt jetzt die Variable. Keine Vertrags- oder Schemaaenderung (Tool-Schemas und Toolzahl 210 unveraendert), Bridge-API bleibt 0.12.0.
**Tests**: Host `tests/test_endpoint.py` (3), Host gesamt 129/129. Neues Gate `tests/stagea1_multi_instance.py`: zwei isolierte FreeCAD-GUIs (eigenes Profil und Port) plus zwei MCP-Server, gleichnamige Dokumente, gleichzeitige Aenderungen, Undo/Loeschen in einer Instanz laesst die andere unberuehrt; PASS auf FreeCAD 1.1.4 und 26.3.0 unter Windows und unter Linux/WSL2 (4 Laeufe).
**Doku**: README EN/DE Abschnitt "Several agents at once", Stand in `docs/archive/CI_PLAN.md`. Offen: A2-A4, Test mit mehr als zwei Instanzen.
**Hinweis (Vorfall, kein Produktfehler)**: Beim ersten Linux-Versuch loeschte ein falsch aufgerufener `rsync --delete` (leere Variable, Ziel `/`) Dateien unter `D:\USB_STICK_ARBEIT\_Studium\BPP\source...` auf dem Windows-Laufwerk des Entwicklers; WSL haengt C:/D: jetzt schreibgeschuetzt ein (`/etc/wsl.conf` `[automount] options="ro"`, Sicherung `wsl.conf.bak-20261220`). Linux-Laeufe nur noch ueber Skripte im WSL-Home (`~/a1_linux.sh`, `~/run_linux_s12.sh`).

## 2026-12-20 - Release 1.6.0 (Default 210 Tools, Commit 26d5bf1, Tag v1.6.0)

**Neu**: `lint_document` (C6), Freigabedialoge `FREECAD_MCP_CONFIRM` (C7d, opt-in), Ruff/pre-commit/CodeQL/Dependabot (C7a), `scripts/run_headless_linux.sh` (C7c); Details in den Eintraegen vom 2026-12-19. Bridge-API 0.11.0 -> **0.12.0** (additiv: `lint_document`, Fehlercodes `approval_denied`/`approval_timeout`, `get_capabilities.approval`; keine Migration), Paketversion 1.6.0.
**Behoben**: (1) `get_status` "Not connected" aus fremdem Worker-Thread (Thread-Proxy, siehe Eintrag oben). (2) **Draft-Linien nach Undo/Redo verschoben** (Gate `stage12b_draft`, `Line001.bbox_mm`, in 3 von 5 Gesamtlaeufen auf Windows 1.1.4): Draft `Wire.onChanged` baut `Points` bei Aenderung von Start/End/Length mit der gerade gueltigen Platzierung neu auf; Undo stellt Eigenschaften in unbestimmter Reihenfolge wieder her, die Punkte verschieben sich starr. Die alte Reparatur (`repair_draft_wire_endpoints`) kannte nur eine Signatur. Neu: `transactions.draft_wire_restore_guard` tauscht waehrend `undo`/`redo` (keine offene Transaktion) `obj.Proxy` gegen einen Wrapper, der von `onChanged` nur die Buchfuehrung behaelt; gespeicherte Werte kommen unveraendert zurueck. Abbruch einer Transaktion (`abortTransaction`) bleibt bei der alten Reparatur (Proxy-Wechsel waere Teil der Transaktion). Ein Klassen- und Instanz-Patch von `onChanged` wirkte nicht (FreeCAD fragt `obj.Proxy` je Aufruf ab); der Proxy-Tausch wirkt.
**Tests**: neuer nativer Test `test_c7_draft_wire_restore_guard`; native Suite 119/119 auf 1.1.4 und 26.3.0 (Windows); Host 126/126; `--stage12-only` (raw Python aus, echter MCP-Transport) auf dem Release-Stand **50/50** auf Windows 1.1.4, Windows 26.3.0, Linux/WSL2 1.1.4 und Linux/WSL2 26.3.0. Zwei vorherige Gesamtlaeufe auf 1.1.4 scheiterten am Draft-Fehler, ein weiterer an einem Standby des Rechners (Umgebung, kein Produktfehler). GitHub auf dem Release-Stand: `test`, `codeql` und `freecad-smoke` (Run 50635942799, 1.1.4 und 26.3.0) gruen.
**Doku**: `docs/releases/RELEASE_1.6.0.md`; Wartungsschritt "S12-Laufzeit" (Stage-12-Laufzeit verkuerzen, nur geplant) in `docs/archive/CI_PLAN.md`. Offen: Stage-12-Laufzeit (ca. 90-150 min), C7e (nur Wunsch), blwfish-Testvergleich.

## 2026-12-19 - Test-CI C7a/C7c/C7d: Analyse, Headless-Skript, Freigabedialoge (nicht committet)

**Neu**: (C7d, opt-in) Freigabedialoge im Addon: `FREECAD_MCP_CONFIRM=off|destructive|all` (Standard `off`) fragt in FreeCAD vor Loeschen, Verwerfen ungespeicherter Aenderungen, Ueberschreiben vorhandener Dateien und Entwicklercode; Ablehnung `approval_denied`, Zeitablauf `approval_timeout` (Standard 20 s, unter dem GUI-Timeout), Modell unveraendert, atomare Batches rollen zurueck; `get_capabilities.approval`. (C7c) `scripts/run_headless_linux.sh` (Xvfb + Bridge, `--smoke`). (C7a) Ruff-Lint-Job (nur Fehlerregeln), `pre-commit`, CodeQL-Workflow, Dependabot fuer GitHub Actions.
**Geaendert**: Vertragserweiterung ohne Versionsanhebung (Bridge-API 0.12.0 beim Release): neue Fehlercodes und `approval` in den Capabilities, siehe docs/CONTRACTS.md. Veraltete Toolzahlen (+1 seit C6) in neun Stage-Gate-Skripten angehoben.
**Tests**: Host 126/126; nativ `test_c7d_approval_dialogs` (inkl. echtem Qt-Dialog mit Zeitablauf) und `test_c6_lint_document` gruen auf 1.1.4 und 26.3.0, Windows und Linux/WSL2; MCP-Gate `tests/stagec7d_approval.py` gruen auf 1.1.4 und 26.3.0 (Windows); `run_headless_linux.sh --smoke` gruen auf 1.1.4 und 26.3.0. Offen: GitHub-Lauf von `lint`/`codeql`, Dialog mit Mausbedienung, Modus `all` per MCP, Linux-MCP-Gate. Docker (C7b) entfaellt, C7e wartet auf Entscheidung.

## 2026-12-19 - Verbindungsfix `get_status` und Stage-12-Gesamtlauf auf C6-Stand (nicht committet)

**Behoben**: `get_status` meldete gelegentlich "Not connected to FreeCAD", obwohl die Verbindung bestand. Ursache: Der XML-RPC-Proxy ist pro Thread angelegt (Fix fuer parallele Aufrufe); `is_connected` fand im Worker-Thread eines anderen Aufrufs als `connect` keinen Proxy. `is_connected` legt jetzt den Thread-Proxy an, wenn die Verbindung besteht (`src/freecad_mcp/connection.py`).
**Tests**: neuer Hosttest `test_connected_state_is_visible_from_other_threads` (Host 118/118); `mcp_smoke` meldet unlesbare `get_status`-Antworten mit Rohtext. `--stage12-only` auf FreeCAD 1.1.4 (210 Tools): 50/50 PASS. Davor ein sporadischer Draft-Undo-Bounding-Box-Fehler (`Line001`), nicht reproduzierbar (Draft-Gate einzeln 6/6 PASS), Ursache offen. Nicht gelaufen: Linux, 26.3.0.

## 2026-12-19 - Test-CI C6: Modell-Lint `lint_document` (nicht committet)

**Neu**: Tool `lint_document(doc_name, object_names?, limit?)` (Kern-Toolset, lesend, Addon-Modul `lint_ops.py`; Standardumfang 209 -> 210, `core` 74 -> 75). Liefert nach Schwere geordnete Befunde mit Objektreferenz: `object_invalid`, `object_touched`; Skizzen `sketch_solver_failed`, `sketch_conflicting_constraints`, `sketch_redundant_constraints`, `sketch_underconstrained`, `sketch_empty`, `sketch_open_profile` (nicht verbundene Endpunkte, Toleranz 1e-6 mm), `sketch_isolated_point`, `sketch_degenerate_geometry`, `sketch_unused`; Formen `null_shape`, `brep_invalid`, `open_shell`, `multiple_solids`, `zero_volume`; Bodies `body_empty`, `body_without_tip`, `tip_not_last`. Konstruktionsgeometrie wird ignoriert. `limit` (1..1000) begrenzt nur die Liste, die Zaehler bleiben vollstaendig (`truncated`).

**Luecke gegenueber vorhandener Diagnose**: DoF, Konflikte und Redundanzen lieferte schon `sketch_info`; neu sind offene Profile, einzelne Punkte, degenerierte Geometrie, ungueltige/ungenutzte Objekte und Body-Zustaende in einem Aufruf je Dokument.

**Geaendert**: README EN/DE-Toolzahlen und `tests/test_tool_contracts.py`-Zahlen (210/234/222/246/213/249/223/262). Bridge-API und Paketversion bleiben bewusst unveraendert (Anhebung gehoert in den Release; ein aelteres Addon liefert `rpc_not_allowed`).

**Tests**: Host 117/117 (Windows, `.venv`; die Konsistenz- und Registertests fuehrten die Zahlenstellen). Nativ `test_c6_lint_document` gruen auf FreeCAD 1.1.4 und 26.3.0 (isolierte Instanz): sauberes Pad-Profil ohne Befund, offene Skizze mit Punkt, offene Schale, leerer Body, Filter, Limit, unveraenderte Objektzustaende, Fehlerfaelle. Nicht gelaufen: Stage-12-Gesamtlauf, Linux-Lauf des neuen Tests, mcp_smoke gegen die neue Toolzahl.

## 2026-12-18 - Test-CI C4: FreeCAD-Smoke auf Abruf (Commit f35275c, GitHub-Lauf gruen 2026-12-19)

**Neu**: `scripts/ci_freecad_smoke.py` (startet `freecad.exe` mit eigenem Profil und `tests/start_bridge.FCMacro`, 9 native Tests, beendet nur den eigenen Prozess), `.github/workflows/freecad-smoke.yml` (nur `workflow_dispatch`, Windows, FreeCAD 1.1.4 mit SHA256-Pruefung), Host-Test gegen umbenannte Smoke-Tests. `FREECAD_INTEGRATION_PATTERN` nimmt kommagetrennte Globs. AGENTS.md: Smoke vor Releases mit wichtigen Aenderungen.

**Befund**: `freecadcmd` genuegt nicht, der Addon-Executor braucht die GUI-Ereignisschleife; deshalb GUI-Prozess statt Headless-Lauf.

**Tests**: lokal 9/9 auf FreeCAD 1.1.4 und 26.3.0 (je ca. 48 s), Host 117/117. GitHub: Workflow `test` gruen (6 Jobs: Ubuntu 3.10/3.12/3.13, Windows 3.10, ungepinntes mcp, Wheel); `freecad-smoke` gruen (9/9, FreeCAD 1.1.4) nach Korrekturen: `bin\freecad.exe` statt Launcher, Software-OpenGL (`QT_OPENGL=software`, `opengl32sw.dll`) auf dem GPU-losen Runner; Archiv-SHA256 bestaetigt. Nachtrag 2026-12-19: Workflow als Matrix 1.1.4 und 26.3.0 mit den offiziellen GitHub-Digests der Release-Dateien (Hash von 1.1.4 gegen FreeCAD-Release gegengeprueft); Lauf 50407683464 beide gruen.

## 2026-12-18 - Test-CI C5: Robustheitstests und Fix paralleler Aufrufe (nicht committet)

**Behoben (Ursache)**: `FreeCADConnection` teilte einen einzigen `xmlrpc.client.ServerProxy` zwischen allen Threads. Das MCP-SDK fuehrt synchrone Tool-Handler in Worker-Threads aus; bei parallelen Tool-Aufrufen kollidierten die Anfragen auf der gemeinsamen HTTP-Verbindung (`ConnectionError`, verlorene Antworten). Jetzt hat jeder Thread seinen eigenen Proxy (`src/freecad_mcp/connection.py`). Verhalten sonst unveraendert, keine Migration.

**Neu (Tests)**: `tests/test_connection_robustness.py` (8 Tests, Fake-Bridge als echter XML-RPC-Server, ohne FreeCAD): unveraenderte Sonderzeichen/1-MB-Payload, Timeout ohne Wiederholung, nicht erreichbare Bridge, Neustart, Abbruch mitten im Request, Nicht-JSON-Antwort, strukturierter Fehler, 8 parallele Aufrufer.

**Tests**: Der Concurrency-Test schlug vor dem Fix an (6 Fehler), danach Host 116/116 (Windows, `.venv`). Nicht gelaufen: echter FreeCAD-Lauf mit parallelen MCP-Aufrufen (`mcp_smoke` braucht eine laufende Bridge), Linux.

## 2026-12-18 - Test-CI C3: API-Surface-Snapshot je FreeCAD-Version (nicht committet)

**Neu**: `scripts/freecad_api_snapshot.py` (in `freecadcmd`, ohne GUI), `scripts/api_surface_lib.py`, `scripts/compare_api_snapshots.py`, eingecheckte Snapshots `tests/api_surface/freecad-1.1.4.json` und `-26.3.0.json` (78 Objekttypen, 11 Module), `accepted_differences.json`, `tests/test_api_surface.py` (6 Tests, ohne FreeCAD). Neue FreeCAD-Versionen werden als Diff sichtbar, bevor ein Stundenlauf startet.

**Befund (kein Fehler)**: 1.1.4 -> 26.3.0 verlieren `PartDesign::Groove/Revolution.Type` die Auswahl `TwoAngles` (jetzt `?TwoAngles`, vom Addon bereits behandelt) und `Sketcher::SketchObject._ExternalGeoVersion` (intern); beides mit Begruendung akzeptiert. Hinweis: Eine Property, die in beiden Versionen gleich bleibt, aber ihre Bedeutung aendert, erkennt der Snapshot nicht.

**Tests**: Snapshots mit FreeCAD 1.1.4 und 26.3.0 (Windows) erzeugt; Host-Test 6/6; Gegenprobe mit kuenstlich entfernter Property, Typ und Modulattribut wird erkannt.

## 2026-12-18 - Test-CI C2: Konsistenztests (nicht committet)

**Neu**: `tests/test_consistency.py` (5 Tests, ohne FreeCAD): Paketversion gegen README EN/DE, CHANGELOG und `docs/RELEASE_<version>.md`; Bridge-API-Version identisch in Host, Addon und READMEs; alle Toolzahlen der READMEs (Default, je Opt-in-Set, Kombinationen, `core`) gegen die echte Tool-Registry; Default enthaelt keine Opt-in-Praefixe.

**Behoben (Doku, vom neuen Test gefunden)**: README EN/DE nannten +23 statt +24 BIM-Tools (Ueberschrift, BIM-Abschnitt), und `all,bim,fem,procurement` = 241 statt 248.

**Tests**: Host 102/102 (Windows, `.venv`, Python 3.10.11, 97 s); der neue Test schlug vor der Korrektur an 4 Stellen an. Nicht gelaufen: Linux/CI-Runner fuer die neuen Tests.

## 2026-12-18 - Test-CI C1 (Plan docs/archive/CI_PLAN.md, nicht committet)

**Neu**: `.github/workflows/test.yml` (push auf main, PR, manuell): Host-Tests mit hash-geprueftem `requirements.lock` auf Ubuntu Python 3.10/3.12/3.13 und Windows 3.10; Lauf gegen die neueste `mcp` 2.x (ungepinnt, `<3`); Wheel bauen, in sauberer venv installieren, `freecad-mcp --help` und Addon-Dateien im Wheel pruefen. Kein FreeCAD noetig; FreeCAD-Gates bleiben manuell.

**Doku/Regel**: [docs/archive/CI_PLAN.md](docs/archive/CI_PLAN.md) (Teilstufen C1-C7, Entscheidungen: kostenlos im oeffentlichen Repo, Python 3.10 bleibt, C4 nur auf Abruf). AGENTS.md: vor Releases mit wichtigen Aenderungen den FreeCAD-Smoke (C4, noch nicht gebaut) ausfuehren.

**Tests (lokal, Workflow selbst auf GitHub noch nicht gelaufen)**: Host 97/97 mit `.venv` (Windows, Python 3.10.11, mcp 2.3.0) und 97/97 auf Ubuntu 24.04 (WSL2, Python 3.12.3, Lock-Datei); Wheel 1.5.0 gebaut, in frischer venv installiert, `freecad-mcp --help` ok, Addon und `server.py` im Wheel. Nicht geprueft: Python 3.13, ungepinntes `mcp`, Lauf auf GitHub-Runnern.

## 2026-12-16 - Release 1.5.0 (Default 209 Tools, Commit a3f2691, Tag v1.5.0)

**Geaendert**: Paketversion 1.4.0 -> 1.5.0 (`pyproject.toml`), README/README.de Statuszeile und Wheel-Name, Release-Text [docs/releases/RELEASE_1.5.0.md](docs/releases/RELEASE_1.5.0.md). Bridge-API 0.11.0 unveraendert, rein additiv, keine Migration.

**Tests (`--stage12-only` auf dem Stand b3a7d0c, normaler Modus, echter MCP-Transport)**: Windows 1.1.4 50/50, Windows 26.3.0 50/50, Linux/WSL2 1.1.4 50/50, Linux/WSL2 26.3.0 50/50 (alle Exit 0). Gepusht, Tag `v1.5.0` und GitHub-Release mit Wheel, sdist und SHA256SUMS am 2026-12-16 auf Benutzerauftrag angelegt.

## 2026-12-16 - BOM-XLSX-Export (M10) und BIM-Elemente B16-B18 (Default 209 Tools, `all,bim` 233)

**Neu**
- `assembly_export_bom(format="xlsx")`: eine Tabelle, Zahlen als Zahlen, Text als Inline-Text (nie als Formel, auch bei `=`/`+`/`@` am Zellanfang), atomar, ohne Ueberschreiben ohne `overwrite`. Reine Standardbibliothek (zipfile + XML), keine neue Abhaengigkeit; Trennzeichen/Encoding werden ignoriert.
- `bim_create_element` (opt-in `bim`, auch als Batch-Schritt): `kind` panel, curtain_wall, frame, equipment, railing (Gelaender an einer vorhandenen Arch-Treppe, Ergebnis listet die Pipe-Teile in `parts`, `volume_mm3_total`). Je Art nur eigene Parameter, sonst `invalid_arguments`; ein fehlgeschlagener Aufruf entfernt Hilfsobjekte wieder; Undo entfernt Element und Hilfsobjekte gemeinsam.

**Tests**: nativ `test_m2_assembly_bom_native` (XLSX-Paket, Zellen, Formeltext, kein Ueberschreiben) und `test_bim_elements_native` auf FreeCAD 1.1.4 und 26.3.0 gruen; Host 97/97; Gates `stage14a_bim` und `stage15b_fem_setup` (Toolzahlen) auf 1.1.4 gruen.

**Nicht umgesetzt (Grund)**: CAM Waterline (opencamlib fehlt), Tapping (GRBL-Ziel-Post kennt keinen Gewindebohrzyklus G84, nicht pruefbar), Simulation (C33, kein headless pruefbarer Wert), FEM M41 Ergebnisansicht (nur GUI), Zaun/B19 (Truss, Pipe, Rebar, ...; eigener Abnahmeauftrag), Sheet Metal/Gears/Fasteners (externe Addons nicht in FreeCAD).

## 2026-12-16 - Stage 12 Gesamtlauf auf dem Stand 1.5-Kandidat (Default 209 Tools)

**Tests (`--stage12-only`, 50 Gates, normaler Modus, echter MCP-Transport)**: Windows FreeCAD 1.1.4 50/50, Windows 26.3.0 50/50, Linux/WSL2 26.3.0 50/50, Linux/WSL2 1.1.4 50/50 (alle mit den unten genannten Testkorrekturen; siehe memory.md).

**Behoben (nur Testcode)**
- `tests/mcp_smoke.py` `full_state`: Snapshots werden auf 9 Stellen gerundet (`_round_floats`). Ursache der bekannten A1-Redo-Flake auf 26.3.0: nach Undo/Redo liefert der Sketch-Solver 8.9e-16 statt 0.0. Die Redo-Assertions geben jetzt `state_diff` aus.
- `check_stage12b_draft`: `list_objects`-Vergleiche nach Undo ignorieren `bounding_box` (OCC-BoundBox gekruemmter Formen ist nicht exakt und wich nach Undo/Redo ab, -6.19 statt -1.0); die exakte Pruefung bleibt `draft_inspect.bbox_mm`.

**Hinweise**: Ein Windows-Lauf auf 1.1.4 endete einmal mit einem FreeCAD-Absturz (Heap-Fehler `0xc0000374`) im Gate `geometry`; das Gate allein und alle Wiederholungen bestanden, nicht reproduziert. Mesh/Core-Gates brauchen `FREECAD_MCP_TIMEOUT_SECONDS=180` (sonst 30-s-Timeout). Gesperrte Windows-Sitzung bremst die GUI erheblich.

## 2026-12-16 - Surface, ShapeBinder, MCP-Prompts/Ressourcen (Default 209 Tools)

**Neu**
- `part_surface` (part_ops): `Surface::Filling`, `Surface::GeomFillSurface` (Stretched/Curved/Coons), `Surface::Sections`, `Surface::Extend`; Randkanten revisionsgeprueft aufgeloest, fehlgeschlagene Neuberechnung entfernt das Feature wieder (`ValueError`). Coons scheitert bei nicht durchgehend orientierten Kanten (Default daher `Stretched`).
- `partdesign_shapebinder` (partdesign_ops): `PartDesign::SubShapeBinder` im Body fuer ganze Objekte oder Face/Edge/Vertex fremder Objekte.
- MCP-Prompts `freecad_workflow` (modeling/assembly/drawing), `review_model` und Ressourcen `freecad://guide/workflows|errors|toolsets` (statisch, ohne FreeCAD-Zugriff).

**Nicht umgesetzt (Grund)**: Sheet Metal, Gears, Fasteners/Gewinde-Addons sind keine Bestandteile von FreeCAD 1.1.4/26.3 (externe Addons, im Probelauf nicht vorhanden); native Gewinde laufen weiter ueber `partdesign_hole`.

**Geaendert**: Toolzahlen +2 (Default 209, `all,procurement` 212, `all,bim` 232, `all,fem` 221, `all,cam` 222, alle Opt-ins 260). Keine Migration.

**Tests**: native `test_surface_and_shapebinder_native` gruen auf 1.1.4 und 26.3.0; Host gruen (97 Tests); Gates 14a, 15b, 15c, 15d, 13b siehe memory.md.

## 2026-12-15 - Massenkennwerte, Explosionsansicht, Varianten/Parameterstudie (4 neue Tools, Default 207)

**Neu**
- `get_mass_properties` (geometry_ops, read-only): Volumen, Flaeche, Schwerpunkt, Bounding Box je Objekt; mit Dichte (`density_kg_m3`, `densities`) Masse, Traegheitstensor (kg*mm^2, um den Schwerpunkt) und Hauptmomente/-achsen; Gesamtwert mehrerer Objekte per Steinerschem Satz. Nur geschlossene Solids (`unsupported_geometry` sonst), Ueberlappungen werden doppelt gezaehlt (Warnung), keine Festigkeitsaussage.
- `assembly_create_exploded_view` / `assembly_update_exploded_view` (assembly_ops): Explosionsansicht als statisches `Part::Feature` (Modi radial, axis, manual); Baugruppe/Gelenke bleiben unveraendert. `techdraw_create_balloons`/`techdraw_update_bom_annotations` akzeptieren die Explosionsansicht als View-Quelle (Ankerpunkte folgen den Offsets).
- `run_parameter_study` (document_ops): Parameter (Spreadsheet-Zelle/Alias oder Objekteigenschaft, Zahlen oder Werte mit Einheit), Modus grid/zip, Ausgaben (Formmasse oder numerische Eigenschaft); jeder Lauf wird neu berechnet und validiert, Fehlerlaeufe werden gemeldet; die Studie laeuft in einer zurueckgerollten Transaktion (`restored`), optional `apply_run` als eigener Undo-Schritt.

**Geaendert**: Toolzahlen +4 (Default 207, `all,procurement` 210, `all,bim` 230, `all,fem` 219, `all,cam` 220, alle Opt-ins 258). Keine Migration.

**Tests**: native `test_mass_properties_native`, `test_exploded_view_native`, `test_parameter_study_native` gruen auf FreeCAD 1.1.4 und 26.3.0 (Windows); Host 96/96. Kein Stage-12-Lauf (bewusst zurueckgestellt).

## 2026-12-15 - BOM M11 Nachtrag: Positionsnummern auf verschachtelten Ebenen (`level="detail"`)

- **Neu:** `techdraw_create_balloons` Parameter `level` (`top` Default, `detail` = auch Zeilen der Unterbaugruppen wie `3.1`); `techdraw_update_bom_annotations` fuehrt verschachtelte Balloons nach. Anker ueber verkettete Link-Platzierungen (`_row_point`). Tool-Anzahl unveraendert (203).
- **Geaendert:** `skipped_nested` ist bei `detail` leer; `items` mit `3.1` bei `top` weiter `invalid_arguments`. Additiver Parameter, keine Migration.
- **Tests:** nativ `test_m4b_techdraw_balloons_native` (Anker `3.1` analytisch bei Massstab 0,5/Rotation 90) auf 1.1.4 und 26.3.0; MCP-Gate `bom_m4_techdraw_gate.py` mit Unterbaugruppe auf beiden; Host siehe memory. Nicht gelaufen: Linux-Nachlauf, Gesamtsuite, `--stage12-only` (zurueckgestellt).
- **Offen:** Mehrfachinstanzen je Index; Placement der Top-Assembly nicht in der Kette.

## 2026-12-15 - BOM M4c: Abnahme Positionsnummern/Stueckliste (Bildkontrolle, Linux)

- **Tests:** Bildkontrolle einer A3-Zeichnung (Front/Iso, Nummern, Tabelle) per SVG-Render ohne Befund; Linux/WSL2 (Ubuntu 24.04): `bom_m4_techdraw_gate.py` und native `test_m4*` gruen auf FreeCAD 1.1.4 und 26.3.0.
- **Doku:** BOM.md (M4c-Abschnitt, Grenzen: dichte/gekreuzte Leader bei nahen Ankern, keine Verdeckungspruefung), M11 jetzt "getestet".
- **Offen:** `--stage12-only` und Gesamtlaeufe auf Benutzerentscheidung zurueckgestellt (spaeter nach weiteren Funktionen); Release nur auf Auftrag.

## 2026-12-15 - BOM M4b: Positionsnummern auf der Zeichnung (`techdraw_create_balloons`, `techdraw_update_bom_annotations`)

- **Neu:** `techdraw_create_balloons` (native `DrawViewBalloon` je oberster BOM-Zeile, Text = Index, Anker am projizierten Bounding-Box-Mittelpunkt der ersten Komponente, Auto-Layout der Blasen auf einem Rahmen um die Ansicht oder je Index in `positions`) und `techdraw_update_bom_annotations` (BOM + Tabellen aktualisieren, Anker/Nummern der MCP-Balloons nachfuehren, Blasen bleiben, entfallene Zeilen als `orphaned`). `techdraw_inspect_page` listet `balloons`; Kennungen `MCPBomIndex/MCPBomName/MCPBomSource/MCPViewName/MCPAssembly`.
- **Geaendert:** Default-Tools 201 -> 203 (`all,procurement` 206, `all,bim` 226, `all,fem` 215, `all,cam` 216, alle Opt-in-Sets 254; `core` 72 unveraendert); beide Tools sind im Executor von der Standard-Transaktion ausgenommen (BOM-Refresh ausserhalb der Undo-Historie, danach eigene Transaktion). `techdraw_create_bom_table` berechnet die Baugruppe nach dem BOM-Refresh neu.
- **Behoben:** Nach einem BOM-Refresh war die Baugruppe (Ansichtsquelle) beruehrt und die Seitenpruefung meldete `geometry_not_ready`; jetzt wird direkt nach dem Refresh neu berechnet.
- **Befunde:** Ballon-Origin ist relativ zur Ansichtsmitte, mit Massstab multipliziert und mit der Ansicht gedreht; die Blasenposition X/Y wird nur skaliert. Blasendurchmesser 1.1.4 ca. 12,6 mm, 26.3.0 ca. 8,7-9 mm (Bezierkurven).
- **Tests:** Host 95/95; nativ `test_m4b_techdraw_balloons_native` auf FreeCAD 1.1.4 und 26.3.0 (Anker analytisch bei Massstab 1/0,5 und Rotation 0/90, Export-SVG, Fehler ohne Reste, Undo/Redo, Update, Roundtrip); native Gesamtsuite 111/111 auf 1.1.4; MCP-Gate `tests/bom_m4_techdraw_gate.py` (m4a+m4b) auf 1.1.4 und 26.3.0 gruen; `mcp_smoke --contracts-only` sowie die Zaehl-Gates bom_m1_m2, stage14a, stage15a, stage15b, stage13a, stage13b auf 1.1.4 gruen. Nicht gelaufen: stage15c/15d, `--stage12-only`, Linux, Gesamtsuite auf 26.3.0.
- **Doku:** BOM.md (M4b umgesetzt), CONTRACTS, COVERAGE (I03g), README EN/DE, AGENTS.
- **Offen (M4c):** Bildkontrolle, Linux/WSL2, `--stage12-only`; verschachtelte Ebenen und Mehrfachinstanzen je Index.

## 2026-12-15 - BOM M4a: Stuecklistentabelle auf der Zeichnung (`techdraw_create_bom_table`)

- **Neu:** `techdraw_create_bom_table` (Default-Toolset `techdraw`): native, an die Quelle gebundene TechDraw-Tabelle eines `Assembly::BomObject` oder Spreadsheets; Mitte x/y in Papier-mm, Massstab ueber die gedruckte Zeilenhoehe (Standard 7 mm), `text_size`, `line_width`, `cell_range` (hoechstens 200 x 26), `refresh` (BOM vorher aktualisieren, ausserhalb des Undo-Verlaufs). Ein Undo-Schritt. Fehler `layout_out_of_paper`, `limit_exceeded`, `empty_bom`, `transaction_conflict`.
- **Geaendert:** Default-Tools 200 -> 201 (`all,procurement` 204, `all,bim` 224, `all,fem` 213, `all,cam` 214, alle Opt-in-Sets 252; `core` 72 unveraendert); Bridge-API bleibt 0.11.0. `techdraw_inspect_page` liefert zusaetzlich `tables`; `techdraw_set_layout` verschiebt Tabellen und erlaubt fuer sie `scale`; Seiten mit Tabellen werden nicht mehr als "Unsupported drawing object" abgelehnt.
- **Befunde:** TechDraw druckt Tabelleneinheiten als 96-dpi-Pixel (Groesse = Einheiten x Scale x 25,4/96 mm); X/Y ist die Tabellenmitte; ein BOM-Refresh setzt Spaltenbreiten zurueck (BOM-Spalten daher gleich breit).
- **Tests:** Host 94/94; nativ `test_m4a_techdraw_bom_table_native` auf FreeCAD 1.1.4 und 26.3.0, native Gesamtsuite 110/110 auf 1.1.4; MCP-Gate `tests/bom_m4_techdraw_gate.py` Exit 0 auf 1.1.4 und 26.3.0 (Tabelle = BOM, Groesse/Mitte im SVG-Export auf 0,5 mm, PDF, Undo/Redo, Refresh, Fehler, Layout, Datei-Roundtrip); `mcp_smoke --contracts-only` Exit 0; Zaehler-Gates auf 1.1.4 Exit 0: `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`, `stage15b`, `stage13a`, `stage13b` (15c/15d nur Zahl geaendert, nicht gelaufen). Nicht gelaufen: `--stage12-only`, Linux/WSL2, native Gesamtsuite auf 26.3.0.
- **Doku:** BOM.md (M4a-Status, Befunde), CONTRACTS, COVERAGE (I03f), README EN/DE.

## 2026-12-15 - Plan BOM M4: TechDraw-Stueckliste und Positionsnummern (M11, nur Doku)

- **Doku:** [docs/BOM.md](docs/BOM.de.md) um den Plan M4a-M4c ergaenzt (Tools `techdraw_create_bom_table`, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, Abnahmekriterien, Risiken, offene Entscheidungen D1-D5). Matrixstatus M01-M10 auf den geprueften Stand korrigiert.
- **Tests:** nur Laufzeitprobe headless (FreeCAD 1.1.4): BOM-Objekt als native TechDraw-Tabelle und Balloons mit projiziertem Anker anlegbar, Speichern/Oeffnen erhaelt beides. Kein Code, keine Gates; 26.3.0/Linux nicht geprueft.

## 2026-12-15 - Sponsoring: FUNDING.yml, PayPal-Badge aus der README entfernt

- **Neu:** `.github/FUNDING.yml` (Sponsor-Button, Link `custom` auf die bisherige PayPal-Adresse).
- **Geaendert:** PayPal-Badge in `README.md` und `README.de.md` entfernt. Reine Doku-/Repo-Aenderung, kein Code, keine Tests noetig.

## 2026-12-11 - Release 1.4.0 veroeffentlicht (CAM, Tag v1.4.0 auf 1cc5eb5)

- **Geaendert:** Paketversion 1.4.0 (`pyproject.toml`), README-Statuszeilen, Toolset-Abschnitt `cam`, Checkliste und Wheel-Hinweise (EN/DE), neuer Text [docs/releases/RELEASE_1.4.0.md](docs/releases/RELEASE_1.4.0.md), `docs/CAM.md`-Kopfzeile. Bridge-API unveraendert 0.11.0, 200 Standard-Tools unveraendert. Veroeffentlicht auf Benutzerauftrag: Tag `v1.4.0`, GitHub-Release mit Wheel, sdist und SHA256SUMS.txt.
- **Tests:** Host 93/93, Wheel 1.4.0 baut; Stage 12 auf Windows/1.1.4 siehe Eintrag unten, auf Windows/26.3.0 nicht neu gelaufen. Linux/WSL2 (Stand 4216972, Release-Texte danach): native Suite 109/109 und `--stage12-only` 50/50 auf FreeCAD 1.1.4 (1 h 07) und 26.3.0 (1 h 13), alle verifizierten Posts (6 auf 1.1.4, 10 auf 26.3.0) gruen.

## 2026-12-11 - Gesamtlaeufe nach CAM 13l (Stand 539899f)

- **Tests:** `--stage12-only` auf Windows/FreeCAD 1.1.4: 48/50 Gates im Gesamtlauf bestanden, Abbruch am 3-h-Zeitlimit des Laeufers (kein Fehlschlag); die letzten zwei Gates (`stage12b_techdraw`, `stage12b_core`, Durchgang 2) einzeln und je zweimal bestanden. Damit alle 50 Gates abgedeckt, aber nicht in einem einzigen Lauf.
- **Tests:** Linux/WSL2 (Ubuntu 24.04), FreeCAD 1.1.4 und 26.3.0: `stage13a`, `stage13b`, `stage13e`, `stage13f` (grbl, linuxcnc) Exit 0; native CAM-Tests, uebrige Posts und `--stage12-only` unter Linux nicht gelaufen.
- **Tests:** nativer Gesamtlauf auf Windows: 109/109 auf FreeCAD 1.1.4 und 109/109 auf 26.3.0.
- **Offen:** Stage-12-Lauf auf 26.3.0 nicht neu ausgefuehrt (zuletzt Release 1.2.x).

## 2026-12-11 - Stufe 13l (CAM): Operationen je Aufspannung, Fix mehrere Jobs

- **Behoben:** `cam_create_operation` schlug mit mehr als einem Job im Dokument fehl (FreeCAD: "No job associated"); Ursache: Create ohne `parentJob`. Fix fuer alle Operationsarten.
- **Doku:** Setups mit unterschiedlichen Operationen = ein Job je Aufspannung (eigenes Fixture, eigene Datei).
- **Tests:** erweitertes 13g-Gate, 11 native CAM-Tests, MCP-Gate auf 1.1.4 und 26.3.0 gruen.

## 2026-12-11 - Stufe 13k (CAM): Dressups bearbeiten

- **Neu:** Tool `cam_edit_dressup` (CAM 13 Tools; 213 mit `all,cam`, 251 mit allen Toolsets, Default unveraendert 200). `cam_add_dressup` verweist darauf statt auf Loeschen und Neuanlegen.
- **Tests:** native CAM-Tests (11), MCP-Gates 13b/13e auf 1.1.4 und 26.3.0, Host-Contracts gruen.

## 2026-12-11 - Stufe 13j (CAM): Posts je FreeCAD-Version

- **Geaendert:** `cam_runtime.verified_postprocessors` zaehlt auf FreeCAD 26.x zusaetzlich generic, marlin, haas, masso_g3; die Exportwarnung nennt die Liste der aktuellen Version. Tests 13a/13d gruen auf 1.1.4 und 26.3.0.

## 2026-12-11 - Stufe 13i (CAM): 3D-Oberflaeche (surface)

- **Neu:** `kind` surface in `cam_create_operation`/`cam_edit_operation`, Parameter `sample_interval_mm`; keine neuen Tools. Umfang auf Wunsch des Benutzers um 3D-Fraesen mit Kugelfraeser erweitert (keine Mehrachsen).
- **Nicht angeboten:** Waterline (braucht opencamlib, sonst leerer Pfad), Tapping (GRBL ohne G84), Simulation.
- **Tests:** nativ 11 CAM-Tests, MCP-Gate und stage13b gruen auf 1.1.4 und 26.3.0.

## 2026-12-11 - Stufe 13h (CAM): Linux/WSL2

- **Tests:** CAM-Gates 13a, 13b, 13e und 13f (grbl, linuxcnc) Exit 0 auf Ubuntu 24.04/WSL2 mit FreeCAD 1.1.4 und 26.3.0 (Stand `b0ceaa1`). Keine Code-Aenderung.

## 2026-12-11 - Stufe 13g (CAM): Aufspannung/Setups

- **Neu:** `fixtures` (G54..G59) und `order_output_by` in `cam_create_job`/`cam_edit_job`, `order_output_by` in `cam_inspect`; keine neuen Tools.
- **Tests:** natives Gate `test_stage13g_cam_fixtures_native` (10 CAM-Tests), MCP-Gate und stage13b gruen auf 1.1.4 und 26.3.0.
- **Offen:** unterschiedliche Operationen je Aufspannung; Wirkung von `order_output_by` bei mehreren Werkzeugen nicht ausgewertet.

## 2026-12-11 - Stufe 13f (CAM): Postprozessoren

- **Neu:** `cam_runtime.verified_postprocessors` (grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie); `cam_export_gcode` mit anderen Posts fuegt die Warnung "not verified" hinzu. Gate `tests/stage13f_cam_posts.py`.
- **Befund:** `generic` leer auf 1.1.4, `marlin` ohne Spindeldrehzahl auf 1.1.4; `haas`/`masso_g3` nur 26.3.0.
- **Tests:** 20 Gate-Laeufe (10 Posts x 2 Versionen), 9 native CAM-Tests, 13a/13b-Gates und Host-Contracts gruen.

## 2026-12-11 - Stufe 13c Teil 7 (CAM): Boundary-Dressup

- **Neu:** `cam_add_dressup` `kind` boundary (`region_mm`, `inside`); keine neuen Tools (212/250). Maske wird mit dem Dressup geloescht.
- **Geaendert:** `boundary` ist nicht mehr "nicht angeboten"; Tests mit ungueltiger Dressup-Art nutzen `drag_knife`.
- **Tests:** nativ 9 CAM-Tests und MCP-Gate gruen auf 1.1.4 und 26.3.0; Host gruen.

## 2026-12-11 - Stufe 13c Teil 6 (CAM): Gewindefraesen

- **Neu:** `kind` thread_mill (`pitch_mm`, `major_diameter_mm`, `minor_diameter_mm`, `passes`) und `tool_type` thread-mill; Innengewinde in Lochflaechen. Keine neuen Tools (212/250). Details und Grenzen in `docs/CAM.md`.
- **Tests:** nativ 8 CAM-Tests und MCP-Gate gruen auf 1.1.4 und 26.3.0; Host gruen.

## 2026-12-11 - Stufe 13c Teil 5 (CAM): V-Carve, Deburr, V-Bit/Chamfer-Werkzeuge

- **Neu:** `kind` vcarve und deburr (`width_mm`); `tool_type` chamfer und v-bit; `cutting_angle_deg` in der Tool-Zusammenfassung. Keine neuen Tools (212/250).
- **Behoben:** Operationen ohne Tiefenbereich (Deburr) liessen `cam_inspect`/`cam_check`/`cam_edit_operation` an fehlendem `FinalDepth` scheitern.
- **Tests:** nativ 7 CAM-Tests und MCP-Gate gruen auf 1.1.4 und 26.3.0; Host gruen.

## 2026-12-11 - Stufe 13c Teil 4 (CAM): Werkzeug aendern, Adaptive Profiling

- **Neu:** `cam_edit_tool_controller` mit `diameter_mm` und `flutes` (Ersatz-Bit in einem Undo-Schritt); `operation_type` (Clearing/Profiling) fuer adaptive in `cam_create_operation`/`cam_edit_operation`. Keine neuen Tools (212/250).
- **Geaendert:** der Hinweis "Bit nicht editierbar" entfaellt; nur der Typ bleibt unveraenderlich.
- **Tests:** natives Gate und MCP-Gate gruen auf FreeCAD 1.1.4 und 26.3.0; Host-Tests gruen. `--stage12-only` auf Wunsch nach 12/50 bestandenen Gates abgebrochen, Gesamtlauf steht aus.

## 2026-12-11 - Stufe 13c Teil 3 (CAM): Helix, Adaptive, Slot (C3)

- **Neu:** `cam_create_operation`/`cam_edit_operation` `kind` helix, adaptive (nur Clearing), slot; keine neuen Tools (212/250 unveraendert). Details in `docs/CAM.md`.
- **Geaendert:** `kind="adaptive"` wird nicht mehr als ungueltig abgewiesen (Tests auf `vcarve` umgestellt); Step-over bei Adaptive property-versionsabhaengig (`StepOver` int auf 1.1.4, `StepOverPercent` auf 26.3.0).
- **Tests:** natives Gate und MCP-Gate (`c3` in `stage13e_cam_reference.py`) gruen auf FreeCAD 1.1.4 und 26.3.0; Host-Tests gruen; `stage13b_cam_job.py` gruen auf beiden.

## 2026-12-11 - Stufe 13e (CAM): Referenzaufgaben CA1/CA2 ueber MCP (teilweise abgenommen)

- **Tests:** neues Gate `tests/stage13e_cam_reference.py` (eigene GUI, `raw_python=false`, nur MCP-Tools): CA1 (Platte 100x60x10, Aussenkontur, Tasche, vier Bohrungen, G-Code-Export, Bearbeiten mit Undo/Redo, Speichern/Wiederoeffnen) und CA2 (Negativfaelle) Exit 0 auf FreeCAD 1.1.4 und 26.3.0. Host-Tests 93/93.
- **Neu:** CA3 (PartDesign-Flansch) im Gate; gruen auf 1.1.4 und 26.3.0; native CAM-Tests 4/4 auf beiden.
- **Behoben:** Bounding-Box bei Boegen (`cam_inspect`-Toolpath und `cam_analyze_gcode`) ignorierte Achsenextrema, Kreiskonturen wurden zu klein gemeldet.
- **Behoben:** `cam_create_operation` scheiterte bei mehreren Controllern im Job (FreeCAD `findToolController`: `tc` nicht gesetzt); waehrend der Anlage ist nur der gewaehlte Controller sichtbar, danach wird die Liste wiederhergestellt.
- **Offen:** `--stage12-only` (nur am Ende der Implementierung, betrifft CAM-Code nicht; ein frueherer Lauf war bis 20/50 gruen, dann durch Ruhezustand abgebrochen), nativer Gesamtlauf, Linux/WSL2. 13e deshalb nicht als abgeschlossen markiert.

## 2026-12-11 - Stufe 13d (CAM): Check, G-Code-Export, G-Code-Analyse

- **Neu:** `cam_check`, `cam_export_gcode` (grbl; absoluter Pfad, no-clobber/overwrite, atomar; Analyse im Ergebnis), `cam_analyze_gcode`. `all,cam` 212 Tools, alle Toolsets 250, Default 200.
- **Behoben (waehrend der Umsetzung):** Export haengte im GUI wegen modalem G-Code-Editor des Postprozessors (jetzt `--no-show-editor`); von Dressups umhuellte Operationen wurden doppelt exportiert (jetzt aus der Liste genommen und wiederhergestellt; 26.3.0 uebernimmt die Liste bei Erzeugung des Prozessors).
- **Tests:** natives Gate und MCP-Gate gruen auf FreeCAD 1.1.4 und 26.3.0; Host 93/93; Regression `stage13a/14a/15a`, Smoke. Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux. G-Code nicht simuliert und nicht an einer Maschine geprueft; C33 (Simulation) bewusst ausgeschlossen.

## 2026-12-11 - Stufe 13c Teil 2 (CAM): Engrave und Dressups

- **Neu:** `cam_create_operation` kind `engrave`; `cam_add_dressup` (tags, ramp_entry, lead_in_out, dogbone); `cam_inspect` zeigt Dressups und `dressed_by`; `cam_delete` loescht Dressups, Basisoperation nimmt ihre Wrapper mit. `all,cam` 209 Tools, alle Toolsets 247, Default 200.
- **Behoben (waehrend der Umsetzung):** Dressup-Konstruktoren auf 26.3.0 anders als auf 1.1.4; Ramp-Entry scheitert auf 26.3.0 ohne Vorschub (jetzt `precondition_failed`).
- **Tests:** natives Gate und MCP-Gate gruen auf FreeCAD 1.1.4 und 26.3.0; Host 93/93; Regression `stage13a/14a/15a`, Smoke. Offen: Boundary, Adaptive/Helix/Slot (C3), native Gesamtsuite, `--stage12-only`, Linux.

## 2026-12-10 - Stufe 13c Teil 1 (CAM): Operationen Profile, Pocket, Face, Drilling (Dressups/Engrave offen, nicht committet)

- **Neu:** `cam_create_operation` (kind profile/pocket/face/drilling, Base-Flaechen mit Typpruefung, Tiefen/Schrittweite/Seite/Richtung/Peck), `cam_edit_operation`; `cam_inspect` je Operation mit Toolpath-Kennzahlen; `cam_delete` loescht Operationen. `all,cam` 208 Tools, alle Toolsets 246, Default 200.
- **Geaendert:** Warnhinweis lautet jetzt "Toolpath preview only, not G-code and not machine-checked"; `cam_runtime.stage` = 13c.
- **Tests:** natives Gate und MCP-Gate gruen auf FreeCAD 1.1.4 und 26.3.0 (Handwerte fuer Profil, Pocket, Face, Bohrung; Fehlerfaelle, Edit, Undo/Redo, Reopen, Loeschen); Host 93/93; Regression `stage13a/14a/15a`, `mcp_smoke --contracts-only`.
- **Offen:** Engrave, Dressups, weitere Operationen (C3), native Gesamtsuite, `--stage12-only`, Linux.

## 2026-12-10 - Stufe 13b (CAM): Job, Stock, Werkzeugcontroller (opt-in Toolset `cam`)

- **Neu:** 6 Tools `cam_create_job`, `cam_inspect`, `cam_edit_job`, `cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` (Vorschau/Bestaetigung); Modul `cam_ops` in `ALLOWED_MODULES`. Default 200 Tools, `all,cam` 206, alle Toolsets 244.
- **Geaendert:** Toolset `cam` in `OPT_IN_TOOLSETS`; `cam_runtime.stage` = 13b. Werkzeugbit (Durchmesser, Schneiden) nur beim Anlegen festlegbar, Grund siehe `docs/CAM.md`.
- **Behoben (waehrend der Umsetzung):** zusaetzlicher "Delete"-Undo-Schritt beim Controller-Anlegen (Ursache `assignTool=True` und nachtraegliche Bit-Aenderung); Teilmodelle bei ungueltigen Werten (jetzt vor dem Anlegen geprueft); Zylinder-Stock-Bounding-Box.
- **Bekannt:** Undo der Job-Anlage laesst `Stock` zurueck (FreeCAD); Loeschen ueber `cam_delete`.
- **Tests:** Hosttests 93/93; natives Gate und MCP-Gate `stage13b_cam_job.py` auf FreeCAD 1.1.4 und 26.3.0 gruen; Regression `stage13a`, `stage15a`, `stage14a_bim`, `mcp_smoke --contracts-only` Exit 0. Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux.

## 2026-12-10 - Stufe 13a (CAM): Laufzeitprobe (nicht committet)

- **Neu:** `get_capabilities.cam_runtime` (Modul, Operationsmodule, Postprozessoren, ToolBit-Formen, Ziel-Post `grbl`, Probleme); `cam_ops._probe_runtime` (privat, lazy). Keine `cam_`-Tools, Default 200, `bridge_api_version` 0.11.0 (rein additiv).
- **Entscheidung:** C2 Zielsteuerung GRBL (Benutzer).
- **Tests:** natives Gate `tests/cam_native_feasibility.py` (`CAM13A_PASS` auf FreeCAD 1.1.4 und 26.3.0: Job + Profil + GRBL-G-Code, Bounding Box = Block +/- Werkzeugradius, Z 0..16); MCP-Gate `tests/stage13a_cam_runtime.py` Exit 0 auf beiden (1.1.4: 17 Operationsmodule/33 Posts; 26.3.0: 21/41); Host 90/90; `stage15a` und `mcp_smoke --contracts-only` Exit 0. Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux/WSL2.
- **Doku:** `docs/CAM.md` Matrix C01/C02 getestet, Befunde (Kernstrecke auf beiden Versionen gleich, Tiefenverhalten, `grbl` 26.3.0 neu); C1 bleibt bis nach 13b/13c offen.

## 2026-12-10 - Stufe 13 (CAM) aktiviert, Plan und Vertrag (nur Doku, nicht committet)

- **Doku:** neues [docs/CAM.md](docs/CAM.de.md) (Grenzen Fraesen 2.5D, Risiken, Teilstufen 13a-13e, Matrix C01-C33, Referenzaufgaben CA1-CA3, offene Entscheidungen C1-C6); `AGENTS.md` und `memory.md` auf CAM aktiviert umgestellt.
- **Nicht umgesetzt:** kein Code, keine Tools, keine Tests; alle Matrixzeilen `fehlt`. Offene PRs/Issues geprueft: keine. Naechster Einstieg 13a nur auf Auftrag.

## 2026-12-09 - Release 1.3.0 vorbereitet (Version, README, Release-Text; nicht getaggt)

- **Geaendert:** Paketversion 1.3.0 (`pyproject.toml`), README-Statuszeilen und Wheel-Hinweise (EN/DE), neuer Text `docs/releases/RELEASE_1.3.0.md`. Bridge-API unveraendert 0.11.0. Commit/Tag/Push erst auf Benutzerauftrag.

## 2026-12-08 - BOM M1/M2 + Erweiterungen: Properties, Assembly-Stueckliste, Pruefung/Summen/Tabelle/JSON (nicht committet)

Nachbau der Idee aus PR 3 von **calebcsimmons** ("Add custom property creation and Assembly BOM CSV tools"); Idee, Eingabepruefung und Struktur von
`add_properties`, `create_bom` und `export_bom` stammen von ihm und sind angepasst uebernommen (Co-Autor im Commit/Release-Text vorgesehen).

- **Neu (6 Default-Tools, 194 -> 200, `core` 69 -> 72):** `add_properties` (typisierte Properties string/bool/integer/float/enumeration, Preset `procurement`), `remove_properties`,
  `set_properties_bulk` (1..100 Objekte, validate-all-then-assign), `assembly_create_bom`, `assembly_get_bom` (strukturierte Zeilen, Paging),
  `assembly_export_bom` (CSV: Komma/Semikolon/Tab, utf-8/utf-8-sig, oder JSON; no-clobber, atomar).
- **Neu (opt-in Toolset `procurement`, 3 Tools):** `procurement_check_bom` (fehlende Pflichtwerte, M07), `procurement_summarize_bom` (Summen/Gruppierung ueber numerische Spalte, M09 teilweise),
  `procurement_bom_to_spreadsheet` (BOM als Spreadsheet, M08).
- **Geaendert:** Toolzahlen 200 (Default), 223 (`all,bim`), 212 (`all,fem`), 235 (`all,bim,fem`), 203 (`all,procurement`), 238 (alle). **Keine Migration:** `bridge_api_version` bleibt 0.11.0, rein additiv.
  Executor: BOM-Lesepfade nicht-mutierend, `bom_name` in der Objektpruefung; `set_properties` intern auf gemeinsame Dekodierung umgestellt (Verhalten unveraendert).
- **Behoben:** `assembly_add_component` mit einer Baugruppe als Quelle schlug auf 1.1.4 fehl (`AssemblyLink` hat kein `LinkTransform`); `LinkTransform` wird nur gesetzt, wenn vorhanden,
  und `AssemblyLink` zaehlt in `inspect_assembly`/`check_collisions` als Komponente.
- **Abweichung vom PR (Befund FreeCAD 1.1.4):** Eine BOM aktualisiert sich nicht selbst, auch nicht nach `recompute_document`; das PR-`export_bom` haette veraltete Werte exportiert.
  `get_bom`/`export_bom` haben `refresh` (Standard `true`: `touch` + `recompute([bom])`, abgeleitete Daten ausserhalb des Undo-Verlaufs, weil ein Undo der Refresh-Transaktion die BOM leer liess).
  `get_bom` liest die nativen Zellen statt der TSV-Ausgabe (die quotet nicht). Fehlende Properties erscheinen als lokalisierter Platzhalter ("N/A"/"Keine Angaben"), Texte mit `=` werden als Formel ausgewertet.
  Spreadsheet-Ueberschreiben ersetzt das Objekt (geleertes Sheet blieb nach Undo leer); mit Referenzen `dependency_conflict`. Bridge-API-Bump und Paketversion des PR verworfen.
- **Nicht umgesetzt:** M11 (BOM in TechDraw), XLSX-Export, Masse aus Dichte x Volumen (Summen nur ueber vorhandene numerische Spalte wie `.Mass`); M12 ausgeschlossen.
- **Tests (FreeCAD 1.1.4, Windows, eigene GUIs):** Host 90/90; native Suite **98/98** (+M1/M2/M3-Tests); `tests/bom_m1_m2_gate.py` Exit 0 (echter Transport, Raw-Python aus, inkl. Unterbaugruppe und Toolset-Gating);
  `stage14a_bim`, `stage15a`-`15d` je Exit 0; `mcp_smoke --contracts-only` Exit 0. `mcp_smoke --stage12-only` auf dem Endstand **50/50, Exit 0** (2026-12-09, ca. 2 h 50 min, `raw_python=false`; ein erster Lauf in der Nacht wurde durch Standby des Rechners bei Gate 43 abgebrochen und komplett wiederholt). **FreeCAD 26.3.0 (Windows, `C:\FreeCAD_26.3`, eigene GUIs):** native Suite **98/98**; `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`-`15d` und `mcp_smoke --contracts-only` je Exit 0 (kein `--stage12-only` auf 26.3.0 auf diesem Stand). **Linux (Ubuntu 24.04/WSL2, FreeCAD 1.1.4 AppImage, eigene GUI, Stand = Arbeitsbaum vom 2026-12-09):** native Suite **98/98**; `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`-`15d` je Exit 0 (kein `--stage12-only`, kein 26.3.0 auf Linux, nach Benutzerentscheidung). Offen: native Linux-Maschine, Flatpak, macOS.
- **Doku:** `docs/BOM.md`, `docs/CONTRACTS.md`, `docs/archive/COVERAGE.md` (I03b-I03e), README (EN/DE), AGENTS.md.

## 2026-12-05 - Nachweis native Suite auf Linux (Doku, kein Code)

- **Tests:** native Suite (`freecad_integration.py` in eigener GUI via `start_bridge.FCMacro`, Linux/WSL2, Stand `addf268`): **95/95 auf FreeCAD 26.3.0** und **95/95 auf 1.1.4**. Damit sind auf Linux alle fuer Windows gefuehrten Pruefungen (Stage 12, 12c, BIM/FEM-Gates, native Suite) fuer 26.3.0 und 1.1.4 nachgewiesen.
- **Offen:** native Linux-Maschine, Flatpak, macOS.

## 2026-12-05 - Nachweis Stufe 12c auf Linux (Doku, kein Code)

- **Tests:** `tests/stage12c_operations.py` (Installation/Update, Prozessverlust, Timeout) auf Linux (WSL2) mit FreeCAD **26.3.0** und **1.1.4**: je 3/3 Phasen bestanden (Stand `addf268`, Klon mit Git-Verlauf, alter Referenz-Host `mcp 1.30.0` in eigenem venv). Ein erster Versuch scheiterte am Testaufbau (Archiv ohne `.git`, Referenzstand `730aa0f` nicht exportierbar), nicht am Code.
- **Offen auf Linux:** native Suite, native Linux-Maschine, Flatpak, macOS.

## 2026-12-05 - Nachweis BIM/FEM-Gates, README-Stand (Doku, kein Code)

- **Tests:** `stage14a_bim` und `stage15a`-`15d` Exit 0 auf **Windows/FreeCAD 1.1.4**, **Linux (WSL2)/26.3.0** und **Linux/1.1.4** (zuvor bereits Windows/26.3.0). Damit sind die opt-in Toolsets `bim` und `fem` auf beiden Laufzeiten und beiden Plattformen geprueft; Stand `4982459`.
- **Doku:** README (EN/DE): Stufe 15 abgehakt (Stage-12-Gesamtlauf 50/50 auf dem 15e-Stand am 2026-12-04, FA1-FA3), deutsche README um BIM/FEM-Toolsets und Roadmap korrigiert, veraltete Aussagen "FEM ausgeschlossen" ersetzt; Linux-Tabelle und Release-Text 1.2.1 ergaenzt. Nicht auf Linux wiederholt: Stufe 12c und native Suite.

## 2026-12-05 - Vorschlag BOM/Properties (nur Doku, nicht aktiviert)

- **Doku:** `docs/BOM.md` (Matrix M01-M12, Abnahmekriterien M1/M2, Toolset-Entscheidung, offene Entscheidungen E1-E5) als Grundlage fuer die moegliche Uebernahme von PR 3 (calebcsimmons). Kein Code, keine Tests; Umsetzung nur auf Auftrag, Ziel 1.3.0.

## 2026-12-05 - Release 1.2.1: Linux fuer FreeCAD 26.3.0 und 1.1.4 geprueft (Nachweis, kein Code-Unterschied zu 1.2.0)

- **Geaendert:** Nur Paketversion 1.2.1 (Server- und Addon-Code identisch zu 1.2.0, Bridge-API 0.11.0). Der Tag `v1.2.0` blieb unveraendert bestehen; 1.2.1 weist zusaetzlich die Linux-Laeufe aus.
- **Tests (Ubuntu 24.04 unter WSL2, Python 3.12, mcp 2.3.0, eigene GUI per WSLg, `raw_python=false`):** `mcp_smoke --stage12-only` **50/50 auf FreeCAD 1.1.4** und **50/50 auf FreeCAD 26.3.0** (Stand `4982459`). Ein erster 26.3-Lauf fiel bei Gate 8 (A1: `Redo must restore the complete post-edit state`) aus; A1 allein (`--stage8-a1-only`) bestand, der Wiederholungs-Gesamtlauf bestand 50/50. Das ist der bekannte sporadische A1-Redo-Ausfall (Ursache weiter ungeklaert). Ein allererster 26.3-Start meldete die Bridge nicht (Startkontrolle abgelaufen), der Neustart lief problemlos.
- **Nicht geprueft:** native Linux-Maschine, Flatpak, macOS; die 14a/15x-Gates, 12c und die native Suite wurden auf Linux fuer 1.2.x nicht erneut ausgefuehrt.
- **Doku:** README (EN/DE), `docs/releases/RELEASE_1.2.1.md`, `memory.md`, `AGENTS.md` (neue Regel: vor Aenderungen/Commit/Tag/Release offene Pull Requests und Issues pruefen, Anlass PR 3).

## 2026-12-05 - Release 1.2.0: FreeCAD 26.3.0 geprueft (W4, Windows), 1.1.4 bleibt Referenzlaufzeit

- **Neu/Geaendert:** FreeCAD 26.3.0 (Py 3.13, OCCT 8) ist zusaetzlich zu 1.1.4 geprueft; `TESTED_PATCH_VERSIONS` und bim-`tested_versions` um `26.3.0` erweitert. Paketversion 1.2.0 (Bridge-API unveraendert 0.11.0, keine Vertragsaenderung, keine Migration). Linux fuer 26.3/1.2.0 noch offen (Linux wurde nur fuer 1.1.2 unter WSL2 geprueft).
- **Behoben (nur 26.3-Verhalten, Verhalten unter 1.1.4 unveraendert):** Revolution `SideType` statt `Midplane`/`Type`; Sketch `solve()` markiert Objekt als geaendert (`purgeTouched`, Revisionszaehler ignoriert Solver-Schreibzugriffe); Verrunden mit Eckpunkt (`fillet`/`create_corner`) und `copy_geometry` ohne Hilfsgeometrie; Gmsh-Aufruf ohne `param_working_dir` (Signaturpruefung); Arch-Ebenenhoehe verschiebt Mitglied und Base nicht doppelt; TechDraw PDF-Export nur mit geoeffneter Seitenansicht, Schnittansicht-Zentrierung/Ablauf und Schnitt-von-Schnitt weiterhin abgelehnt; unbekannte Gelenk-Subelemente werden explizit abgelehnt (26.3 prueft nicht mehr); NaviCube wird im Screenshot ausgeblendet (nur FreeCAD >= 26).
- **Tests:** Host 87/87; `mcp_smoke --stage12-only` 50/50 auf 26.3.0 und auf 1.1.4; native Suite 95/95 auf beiden; auf 26.3.0 zusaetzlich `--contracts-only`, `--stage10b-only`, `stage14a_bim`, `stage15a`-`15d` je Exit 0. Test-Aenderungen: Versionspruefung akzeptiert 1.1.4 und 26.3.0, Fillet-/Draft-/Loft-Assertions fuer 26.x angepasst.
- **Doku:** README (EN/DE), `docs/releases/RELEASE_1.2.0.md`, `memory.md`. Commit/Tag: `v1.2.0` (siehe Git).

## 2026-12-04 - Entscheidung F1: `fem` bleibt dauerhaft opt-in

- **Geaendert (Entscheidung, kein Code):** Das Toolset `fem` wird nicht Default; Aktivierung weiter nur ueber `FREECAD_MCP_TOOLSETS=all,fem`. Default bleibt 194 Tools. Doku: `docs/FEM.md` (F1), `memory.md`.

## 2026-12-04 - Stage-12-Gesamtlauf auf dem 15e-Stand bestanden (Nachweis, keine Codeaenderung)

- **Tests:** `mcp_smoke.py --stage12-only` (eigene GUI Port 9993, Timeouts 180 s, `raw_python=false`, Default-Toolset 194 Tools): 50/50 Gates bestanden, Exit 0, Summe der Gate-Zeiten 6576 s.
- **Hinweis Laufzeit:** Eine gesperrte Windows-Sitzung (`LogonUI`) blockiert den GUI-Thread von FreeCAD wiederholt um ca. 5 s und verlaengert Laeufe um ein Vielfaches (A1 allein: 238 s gesperrt, 31 s entsperrt). Gesamtlaeufe nur bei entsperrtem Rechner starten.
- **Vorlaeufe:** Lauf 1 fiel sporadisch bei Gate 23 `stage12b_legacy` aus (Bildseitenverhaeltnis 6.38 gegen 5.67, Toleranz 0.7; Einzelgate danach 2x bestanden), Lauf 2 wurde wegen der gesperrten Sitzung abgebrochen. Der frueher beobachtete A1-Redo-Flake trat nicht auf, ist aber weiter ungeklaert.
- **Doku:** `memory.md`, `docs/FEM.md`, `AGENTS.md` auf "Stage-12-Lauf bestanden" aktualisiert. Commit: offen.

## 2026-12-04 - Stufe 15d/15e: FEM-Check, Solver-Job, Ergebnisse (opt-in Toolset `fem`)

- **Nachtrag:** FA3 (PartDesign-Flansch, Gate `stage15d_fem_solve.py`, Reaktionssumme 998.06 N axial) bestanden; `atexit`-Cleanup laufender ccx-Prozesse (nativ getestet; vorher blieb das Temp-Verzeichnis nach `kill` ohne `wait` unter Windows gesperrt). Gate und nativer 15d-Test erneut gruen. Nicht committet.

- **Neu:** `fem_check`, `fem_solve` (nicht blockierender ccx-Job, 600 s Watchdog), `fem_solve_status`, `fem_cancel_solve`, `fem_get_results` (Spitzenverschiebung/von Mises mit Ort, Reaktionskraefte, `stale`). Toolzahl Default 194, `all,fem` 206, `all,bim,fem` 229. Gate `tests/stage15d_fem_solve.py`, nativ `test_stage15d_fem_solve_native`.
- **Geaendert (keine Migration):** `get_capabilities.fem_runtime` Stage 15e; `bridge_api_version` bleibt 0.11.0; FEM-Jobs haben eigene Verwaltung (nicht `get_job`/`cancel_job`). M41 (Ergebnisfaerbung) nicht umgesetzt.
- **Behoben (waehrend 15d):** Ergebnis-Signatur enthielt den Dokumentnamen -> nach Save As faelschlich `stale`.
- **Tests (FreeCAD 1.1.4, ccx 2.22):** Host 87/87; native Suite in eigener GUI 95/95; `stage15d_fem_solve.py` Exit 0 (FA1 0.26 % Abweichung gegen FL^3/(3EI)); Gates 15a/15b/15c und `mcp_smoke --contracts-only` Exit 0. **Offen:** `--stage12-only` auf dem 15e-Stand, FA3; nicht committet.

## 2026-12-03 - Stufe 15c: FEM-Gmsh-Netz (opt-in Toolset `fem`)

- **Neu:** `fem_create_mesh` (Gmsh-Tetraeder 1./2. Ordnung, Schaetzlimit 500 000 Elemente, Timeout 600 s, privates Temp-Verzeichnis) und `fem_mesh_info` (Zaehlungen, Volumenabgleich, Kantenverhaeltnis); `fem_inspect` meldet das Netz. Toolzahl Default 194, `all,fem` 201, `all,bim,fem` 224. Gates `tests/stage15c_fem_mesh.py`, nativ `test_stage15c_fem_mesh_native`.
- **Geaendert (keine Migration):** `get_capabilities.fem_runtime` Stage 15c; `bridge_api_version` bleibt 0.11.0. Der Netzlauf blockiert den GUI-Thread; feine Netze brauchen ggf. `FREECAD_MCP_GUI_TIMEOUT_SECONDS`.
- **Behoben (waehrend 15c):** Netzobjekt wurde nicht erkannt (TypeId `Fem::FemMeshShapeBaseObjectPython`, Erkennung ueber Proxy-Typ), dadurch `mesh_missing` trotz vorhandenem Netz.
- **Tests (FreeCAD 1.1.4, gmsh 4.15.0):** Host 87/87; native Suite in eigener GUI 94/94; `stage15c_fem_mesh.py`, `stage15a_fem_runtime.py`, `stage15b_fem_setup.py` je Exit 0; `mcp_smoke --contracts-only` Exit 0. **Offen:** `--stage12-only` auf dem 15c-Stand nicht gelaufen (letzter Lauf auf 15b nicht gruen, A1-Redo-Flake); 15d-15e nicht begonnen. Nicht committet.

## 2026-12-03 - Stufe 15b: FEM-Analyse, Material, Constraints (opt-in Toolset `fem`)

- **Neu:** 5 Tools nur mit `FREECAD_MCP_TOOLSETS=all,fem`: `fem_create_analysis`, `fem_set_material` (Preset steel/aluminium oder E/nu/Dichte), `fem_add_constraint` (fixed, force, pressure, gravity; Flaechen/Richtung als revisionsgepruefte Auswahl), `fem_edit_constraint`, `fem_inspect` (mit Setup-Warnungen). Addon `fem_ops.py`; Gates `tests/stage15b_fem_setup.py`, nativ `test_stage15b_fem_analysis_setup_native`. Toolzahl Default 194 (unveraendert), `all,fem` 199, `all,bim,fem` 222.
- **Geaendert (keine Migration):** `OPT_IN_TOOLSETS` um `fem`; `get_capabilities.fem_runtime` meldet Stage 15b und `operations`; `bridge_api_version` bleibt 0.11.0 (rein additiv, opt-in). Analysemitgliedschaft zaehlt beim Loeschen nicht als Abhaengigkeit (`_is_bim_container_of`). Entscheidungen F1-F3 festgelegt (siehe docs/FEM.md).
- **Behoben (waehrend 15b):** Selbstgewicht wurde nicht erkannt (`Fem::ConstraintPython`, Proxy-Typ), zweites Eigengewicht war moeglich; Materialwerte mit Float-Rauschen (7850.000000000001).
- **Tests (FreeCAD 1.1.4):** Host 87/87; native Suite in eigener GUI 93/93; MCP-Gate `stage15b_fem_setup.py` Exit 0; `stage15a_fem_runtime.py` Exit 0; `mcp_smoke --contracts-only` Exit 0. **Nicht bestanden:** voller `--stage12-only`-Lauf (Durchlauf 1 ok, Durchlauf 2 Gate 33 A1 `Redo must restore the complete post-edit state`, Gates 34-50 nicht gelaufen; A1 allein besteht; derselbe sporadische Fehler trat schon vor 15b einmal auf). 15c-15e nicht begonnen.

## 2026-12-03 - Stufe 15a: FEM-Laufzeitprobe abgenommen (Live-Gate)

- **Neu:** `tests/stage15a_fem_runtime.py` (MCP-Live-Gate auf eigener isolierter GUI, Port 9989 per `--port` aenderbar).
- **Tests (Stand main `ba6341d`, FreeCAD 1.1.4, ccx 2.22, gmsh 4.15.0):** Host 84/84; natives `fem_native_feasibility.py` `FEM15A_PASS` (0.19113 vs. 0.19048 mm, 0.34 %); Live-Gate Exit 0: Default 194 Tools ohne `fem_`-Tool, `raw_python_enabled=false`, `get_capabilities.fem_runtime` usable, keine Probleme.
- **Nicht separat gelaufen:** `--stage12-only` auf `ba6341d` (50/50 liegt auf BIM-Stand `a6ba008`, enthaelt den 15a-Code).
- **Doku:** `docs/FEM.md` Nachweisstatus, F4 erledigt; 15b-15e nicht begonnen. Kein Commit, kein Push.

## 2026-12-03 - Stufe 14e: BIM-Gesamtabnahme (Kern 14a-14e)

- **Geprueft auf Stand 406d80f (FreeCAD 1.1.4, IfcOpenShell 0.8.4, mcp 2.x):** Host-Tests 84/84; native Gesamtsuite 92/92 OK (187,8 s); `mcp_smoke --contracts-only` success, 194 Tools im Default; MCP-Gate `stage14a_bim.py` (217 Tools mit `all,bim`) Exit 0; `--stage12-only` 50/50 (siehe Eintrag davor).
- **Abnahmekriterien BIM.md:** ohne `execute_python`/`raw_python=false` ueber echten MCP-Transport, Fehlerfaelle, Undo/Redo, Reopen, Fremddokument-Isolation, Batch-Rollback, Toolset-Gating, IFC4-Export/Inspektion/Import (Import nur geometrisch, Verlustliste dokumentiert), Default 194 unveraendert.
- **Nicht im Umfang (14x, nicht abgenommen):** B16 Gelaender/Zaun, B17 Fassade/Panel/Frame, B18 Ausstattung, B19 Fachbauteile.
- **Offen/bekannt:** A1-Redo-Ausfall (Gate 8) aus einem frueheren Gesamtlauf nicht reproduziert; auf diesem Rechner brauchen `mesh`/`core` die Timeout-Overrides (180 s).

## 2026-12-03 - Stage-12-Gesamtlauf auf Stand 14d (a6ba008): 50/50 bestanden

- `--stage12-only` (FreeCAD 1.1.4, eigene GUI Port 9989, freie Python-Ausfuehrung aus, `FREECAD_MCP_TIMEOUT_SECONDS=180`, `FREECAD_MCP_GUI_TIMEOUT_SECONDS=180`): Report `success: true`, 50/50 Gates in 131,5 min, keine Fehler/Tracebacks im Log.
- Der Gate-8-Ausfall (A1, "Redo must restore the complete post-edit state") aus dem ersten Lauf trat nicht wieder auf; Ursache bleibt ungeklaert (vermutlich sporadisch/lastabhaengig), bei Wiederauftreten hier protokollieren.
- Hinweis: Ohne die Timeout-Overrides scheitern auf diesem Rechner `mesh` und `core` an den festen 30 s (siehe Eintrag davor).

## 2026-12-03 - Stage-12-Einzelgates 22-25 auf Stand 14d bestanden; GUI-Timeout konfigurierbar

- **Neu:** `FREECAD_MCP_GUI_TIMEOUT_SECONDS` (Umgebung des FreeCAD-GUI-Prozesses, 1..3600 s, Standard 30 s unveraendert, ungueltig = 30) fuer das Warte-Limit synchroner GUI-Aufrufe (`gui_executor.py`). Bridge-API-Version unveraendert (0.11.0).
- **Ursache der Gate-Ausfaelle 22/core:** Auf diesem Rechner dauern `mesh_to_shape` bzw. ein synchroner `execute_batch` mit 100 `part_box` laenger als die festen 30 s (Transport bzw. GUI-Limit); kein Funktionsfehler.
- **Tests:** Einzelgates mit `FREECAD_MCP_TIMEOUT_SECONDS=180` (core zusaetzlich `FREECAD_MCP_GUI_TIMEOUT_SECONDS=180`), je 2 Durchlaeufe, eigene GUI: `stage12b_mesh` PASS (736 Aufrufe, 43,9 min), `stage12b_legacy` PASS (16,1 min, ohne Override), `stage12b_techdraw` PASS (663 Aufrufe, 51,9 min), `stage12b_core` PASS (25,2 min). Ohne Override scheiterten mesh und core mit `transport_error`/`execution_timeout` (30 s). Host-Tests 84/84.
- **Offen:** Ein durchgehender `--stage12-only`-Lauf (50/50) auf Stand 14d ist nicht bestanden; Gate-8-Ausfall (A1, Redo) aus Lauf 1 nicht reproduziert, Ursache ungeklaert. Durchlauf 2 der Gates 1-21 nicht einzeln wiederholt.

## 2026-12-03 - Stage-12-Gesamtlauf auf Stand 14d: NICHT bestanden (Transport-Timeout)

- Lauf 1 (`--stage12-only`, FreeCAD 1.1.4, eigene GUI): Gates 1-7 bestanden, Gate 8 (A1) fiel mit "Redo must restore the complete post-edit state" aus; A1 allein (`--stage8-a1-only`) bestand sofort danach (Exit 0, 3,4 min).
- Lauf 2: Gates 1-21 bestanden (inkl. A1, 87,7 min bis Abbruch), Gate 22 (`stage12b_mesh`) brach mit `transport_error timed out` bei `mesh_to_shape` ab; Gates 22-50 nicht gelaufen. Dieselbe Timeout-Signatur trat frueher auch auf `main` auf (nicht BIM-bedingt); der Einzelgate mesh bestand zuvor (Exit 0).
- Damit ist der volle 50/50-Lauf auf diesem Stand **offen**; kein Stufenabschluss. Naechster Schritt: Einzelgates ab 22 bzw. Wiederholung des Gesamtlaufs.

## 2026-12-03 - Stufe 14d: IFC4-Export, Inspektion und NativeIFC-Import (opt-in Toolset `bim`)

- **Neu** (217 Tools mit `all,bim`, nur `bim`: 92, Default 194): `bim_export_ifc` (B40: nativer Exporter, IFC4 erzwungen und geprueft, staged + atomar, no-clobber ausser `overwrite=true`; liest die Datei per IfcOpenShell zurueck: Entitaeten je Typ, Struktur Project/Building/Storey, Volumen je Element gegen Modell, `verified`); `bim_inspect_ifc` (B41: nur IfcOpenShell, kein Dokument noetig; defekte Datei -> `invalid_ifc`); `bim_import_ifc` (B42: NativeIFC, E3-Spike bestanden; ein geometrisches IFC-Projektobjekt, Volumen gegen IFC verglichen, Verlustliste im Ergebnis). B43-Roundtrip: Export -> Inspect -> Import, Volumen innerhalb 0.5 %.
- **Befund (gemessen):** `nativeifc.ifc_import.insert` oeffnet in der GUI einen modalen Optionsdialog und blockiert die Sitzung; die Bridge ruft ihn mit `silent=True`, expliziten Optionen und `singledoc=False` auf (kein Dokument-Lock). Der Legacy-Importer bleibt auf 1.1.4 defekt und wird nicht genutzt. IFC-Einheit der Exportdatei ist METRE, Geometrie wird in mm^3 ausgewertet.
- **Geaendert:** GuiExecutor behandelt `bim_ops.inspect_ifc` ohne Dokumentpflicht und `export_ifc` wie einen lesenden Aufruf (Transaktionskonflikt-Pruefung); Capabilities Stage `14d`, Block `ifc`.
- **Tests:** Host 84/84; nativ `test_stage14d` (Export/Inspect/Import/Fehlerfaelle/No-Clobber/keine Staging-Reste); MCP-Gate `tests/stage14a_bim.py` Exit 0 (217 Tools, BA3 gegen BA1-Gebaeude, 13 IFC-Elemente). Volle native Suite 92/92 OK (1044 s). Voller Stage-12-Lauf auf diesem Stand: offen.

## 2026-12-03 - Stufe 14c-4: Schnittansicht, Raster-Zellgroessen, Schedule-Filter (opt-in Toolset `bim`)

- **Neu** (214 Tools mit `all,bim`, nur `bim`: 89, Default 194): `bim_create_section_view` (B32: native `TechDraw::DrawViewArch` einer Schnittebene auf einer TechDraw-Seite; liefert `path_count`/`extent_mm`, leere Ansicht -> `invalid_geometry`; nur in der GUI-Sitzung gerendert); `bim_create_grid` mit `row_sizes`/`column_sizes` (Summe muss Hoehe/Breite entsprechen; Linienpositionen `x_lines_mm`/`y_lines_mm` gemeldet, Zeilen laufen von oben nach -Y); Schedule-Zeilenfilter `ifc_type` und `material`.
- **Grenzen dokumentiert:** Eck-/Wendeltreppen nativ nicht verfuegbar, nicht-konvexe Raeume sind Solid-Snapshots, keine IFC-Eigenschaftsspalten im Schedule.
- **Tests:** Host 83/83; nativ `test_stage14*` 7/7 (FreeCAD 1.1.4, eigene Instanz); MCP-Gate `tests/stage14a_bim.py` Exit 0 (214 Tools, Schnittansicht auf echter Seite). Voller Stage-12-Lauf auf diesem Stand noch offen.

## 2026-12-03 - Stufe 14c-3: Level-Edit und nicht-konvexe Raeume (opt-in Toolset `bim`)

- **Neu:** `bim_edit_element` bearbeitet jetzt auch Level (`elevation`, `height`). Gemessen: Die Elevation folgt der Level-Placement (z); bereits enthaltene Mitglieder wandern in globalen Koordinaten mit; Undo/Redo stellen beides wieder her. `bim_create_space` akzeptiert nicht-konvexe Wandringe (z. B. L-Form): der Umriss entsteht aus den Wand-Basislinien; Arch schneidet Raeume mit den unendlichen Ebenen der Begrenzungsflaechen, das stimmt nur konvex, deshalb wird ein nicht-konvexer Raum als Volumenkoerper (Umriss minus Waende) angelegt und mit Warnung "snapshot, nicht parametrisch" gemeldet; konvexe Raeume bleiben parametrisch.
- **Geaendert:** Die Ringpruefung erkennt offene Wandringe jetzt schon an nicht geschlossenen Basislinien (`invalid_geometry`).
- **Befund (gemessen):** L-Ring (Mittellinie 18e6 mm^2, Wandstaerke 200) -> Raum 16.05e6 mm^2: Wandenden liegen auf der Mittellinie, das Quadrat am einspringenden Eck gehoert zum Raum (formel 18e6 - 20000*100 + 5*100^2).
- **Tests:** Host 83/83; nativ `test_stage14*` (7 Tests: 14a/14b/14c); MCP-Gate `tests/stage14a_bim.py` Exit 0 (213 Tools); Stage-12-Einzelgates mesh, core, legacy, techdraw Exit 0 (techdraw 51.9 min; der frühere Exit 143 war das 40-min-Limit des Hilfsskripts, kein Fehler).

## 2026-12-03 - Stufe 14c-2: Raeume, Schedule, Schnittebene, Loeschvorschau (opt-in Toolset `bim`)

- **Neu** (nur mit `FREECAD_MCP_TOOLSETS=all,bim`; 213 Tools, Default 194): `bim_create_space` (B20: aus geschlossenem Wandring (Innenflaechen) oder geschlossenem Solid; Flaeche gemeldet; offene Raeume -> `invalid_geometry`, zurueckgerollt), `bim_create_schedule` (B31: natives Arch-Schedule als Spreadsheet, Zeilen count/volume/length/area, gegen B30-Mengen geprueft), `bim_create_section_plane` (B32: Schnittebene xy/xz/yz mit Schnittregionen je Element); alle auch als Batchschritte. `options.bim.stage` = "14c-2".
- **Geaendert (B24):** `preview_delete`/`delete_objects` zaehlen BIM-Container (Project/Site/Building/Level) nicht mehr als Abhaengigkeit: das Loeschen einer Wand loescht weder Level/Gebaeude noch Geschwister; ein ausdruecklich genannter Container nimmt weiter seine Mitglieder mit. Die von `bim_create_wall` erzeugte Basislinie wird mit der Wand geloescht, sofern nur diese Wand sie nutzt. Abhaengige (Fenster/Tueren, Raum, Schnittebene) erscheinen weiter in der Vorschau. (Vorher: Wand loeschen haette ueber den Level-Container das ganze Gebaeude erfasst.)
- **Befunde (gemessen):** Arch-Space braucht einen Solid-Base oder Begrenzungsflaechen; ein Rechteck-Face als Base ergibt Flaeche 0. Vier Waende (Mittellinie 6000x4000, t=200) -> Innenraum 5800x3800 = 22.04 m^2. Ein offener Ring wird erkannt, weil der Raum die aussere Ausdehnung der Waende erreicht. Native Schedule-Werte `Shape.Volume`/`Length`/`Area` (nicht `Volume`); Werte auf 2 Nachkommastellen gerundet; Schnitt yz bei x=3000 durch Wandring: zwei Waende je 200 breit, 2800 hoch.
- **Tests:** Host 83/83; nativ `test_stage14c2` bestanden; MCP-Gate `tests/stage14a_bim.py` Exit 0 (213 Tools); volle native Suite 91/91 in 63 s (FreeCAD 1.1.4, eigene GUI).
- **Offen:** Raeume nur konvex/Wandring, TechDraw-Ansicht direkt aus der Schnittebene, Schedule-Filter/IFC-Eigenschaften als Spalten.

## 2026-12-03 - Stufe 14b-3: Rest von 14b (Dach je Kante, U-Treppe, Achssystem, Raster)

- **Neu** (opt-in Toolset `bim`; 210 Tools mit `all,bim`, Default 194): `bim_create_roof` mit `edges` (je Kante `{angle, run}`, 90 Grad = Giebelkante); `bim_create_stairs` mit `flight` (Straight/HalfTurnLeft/HalfTurnRight) und `landing` ("At center"); neu `bim_create_axis_system` (B03) und `bim_create_grid` (B03); alle auch als Batchschritte.
- **Geaendert (Migration):** Bridge-Funktion `create_roof(doc_name, base, thickness, angle=None, run=None, edges=None, ...)`: `thickness` steht jetzt vor `angle`/`run`, Tool `bim_create_roof` entsprechend (Positionsaufrufe anpassen; Keyword-/MCP-Aufrufe unveraendert). Batch-Pruefung `edges` (Fillet-Kantenliste) gilt nur noch fuer Nicht-BIM-Operationen.
- **Befunde (gemessen):** Gemischte Kantenneigung 30/45 Grad: Rise = max der Kanten (1500); Giebelkante: Arch `Heights` 0. Treppe mit Zwischenpodest: Auftritt 200 mm (Arch-Vorgabe), Halbwendung braucht `landing "At center"` (sonst ignoriert Arch die Wendung), `At each corner` ist wirkungslos und wird abgelehnt; U-Treppe 4000x1000: x -200..2400, y -1000..1000. Arch-Raster: `Rows/Columns` + Width/Height; Bounding-Box = Width x Height.
- **Tests:** Host 83/83; nativ `test_stage14b*` (3 Tests); MCP-Gate `tests/stage14a_bim.py` Exit 0 (210 Tools).
- **Offen:** Wendel-/Podesttreppen mit Eckpodesten, Raster-Unterteilungen.

## 2026-12-03 - Stufe 14c-1: Bearbeiten, IFC, Material, Mengen (opt-in Toolset `bim`)

- **Neu** (nur mit `FREECAD_MCP_TOOLSETS=all,bim`; 208 Tools, Default 194): `bim_edit_element` (B11: Wand width/height/align/Basispunkte, Struktur length/width/height; Volumen vorher/nachher), `bim_set_ifc` (B22: IfcType mit Auswahlliste im Fehler, IFC-Properties setzen/lesen/entfernen), `bim_set_material` (B21: Einzelmaterial wiederverwendet per Label, Farbe/Dichte, Wandschichten), `bim_quantities` (B30: je Element und Summen je Kind, Wandvolumen netto, Laenge/Seitenflaeche); `bim_edit_element`/`bim_set_ifc`/`bim_set_material` auch als Batchschritte. `options.bim.stage` = "14c-1". Teilstufe 14c-2 (B20 Raum, B31 Schedule, B32 Schnittebene, B24 Loeschvorschau) offen.
- **Befund (gemessen):** Ein Arch-MultiMaterial mit Schichtsumme != Wandbreite ueberschreibt die Wandbreite still (200 -> 250); deshalb verlangt `bim_set_material` Summe == Breite (sonst `invalid_arguments`). Mit Schichten besteht die Wand aus einem Solid je Schicht, Gesamtvolumen unveraendert. IFC-Properties: Schluessel `name;;pset`, Wert `typ;;wert`.
- **Tests:** Host 83/83; nativ `test_stage14*` 5/5; MCP-Gate `tests/stage14a_bim.py` Exit 0 (194 Default / 208 mit `all,bim`). Volle native Suite und Stage-12-Gates auf diesem Stand nicht neu gelaufen.

## 2026-12-03 - Stufe 14b-2: Dach, Treppe, Achsen (opt-in Toolset `bim`)

- **Neu** (nur mit `FREECAD_MCP_TOOLSETS=all,bim`; 204 Tools, Default 194): `bim_create_roof` (B14: geschlossener Wire, Neigung/Run/Dicke; offene/mehrfache Profile -> `invalid_arguments`, Rise = run*tan(angle) gemeldet), `bim_create_stairs` (B15: gerader Lauf, Steighoehe/Auftritt/Blondel gemeldet, Vergleich mit Level-Hoehe), `bim_create_axes` (B03: absolute Positionen -> inkrementelle Arch-`Distances`, globale Endpunkte der Linien, Richtung x/y); alle auch als Batchschritte (`base` als `$ref`; Batch akzeptiert jetzt int-Parameter). `options.bim.stage` = "14b-2".
- **Befunde (gemessen, FreeCAD 1.1.4):** Dach-bbox-Hoehe = Rise + Dicke/cos(angle); Treppe: Auftritt = length/(steps-1), Steighoehe = height/steps, Lauf erstreckt sich nach -Y, Oberkante bei height-riser; Achs-`Distances` sind inkrementell (erste = Offset), Achsen tragen kein `IfcType` (Kind `axis`).
- **Tests:** Host 83/83 (neuer Forward-/Validierungstest); nativ `test_stage14*` 4/4; MCP-Gate `tests/stage14a_bim.py` Exit 0 (194 Default / 204 mit `all,bim`). Vollstaendige native Suite und Stage-12-Gates auf diesem Stand nicht neu gelaufen (siehe 14b-1 zu den Stage-12-Timeouts).
- **Offen:** Achssystem/Raster (`makeAxisSystem`/`makeGrid`), Dach mit Einzelkanten-Neigungen, Treppen mit Podesten/Wendel.

## 2026-12-03 - Stufe 14b-1: Struktur-Elemente, Fenster/Tueren, Hosting (opt-in Toolset `bim`)

- **Neu** (nur mit `FREECAD_MCP_TOOLSETS=all,bim`, Default bleibt 194 Tools): `bim_create_structure_element` (B13: column/beam/slab), `bim_create_opening` (B12: Fenster-/Tuer-Presets in geraden Wandsegmenten, Voidvolumen geprueft), `bim_set_hosting` (B23); alle auch als Batchschritte (`host`/`level` als `$ref`). `options.bim.stage` = "14b-1".
- **Tests (FreeCAD 1.1.4, eigene GUIs):** Host 82/82; native Suite 87/87; MCP-Gate `tests/stage14a_bim.py` Exit 0 (194 Default / 201 mit `all,bim`).
- **Stage 12 (offen, nicht BIM-bedingt):** Teilgates auf dem Stand: `stage12b_legacy` bestanden; `stage12b_mesh` (`mesh_to_shape`), `stage12b_core` scheitern mit `transport_error: timed out`, `stage12b_techdraw` lief in das 1500-s-Limit. `stage12b_core` scheitert identisch auf `main` (7277d21, ohne BIM) -> Umgebungs-/Laufzeitproblem (native Suite ebenfalls ca. 6x langsamer als frueher), Ursache ungeklaert; Stufe-12-Gesamtlauf auf diesem Stand NICHT bestanden/verifiziert.

## 2026-12-02 - Stufe 14a Rest: B02 `bim_set_containment` und BIM-Batch (opt-in Toolset `bim`)

**Neu**: `bim_set_containment` (Objekt in Level/Building/Site/Project verschieben oder loesen; Art und Zyklen vorab geprueft, generierte Wandbasis wandert mit, No-op meldet Warnung). `execute_batch`/`start_batch_job` erlauben `bim_create_structure`, `bim_create_wall`, `bim_set_containment` (Bridge-Allowlist; im Host-Schema nur mit Toolset `bim`), `{"$ref": ...}` auch fuer `parent`, `container`, `spec.level` und `spec.base.name`. Toolzahl: 194 Default, 198 mit `all,bim`.
**Tests**: Host 82/82; native `test_stage14a_bim_containment_and_batch_native` und `test_stage14a_bim_native` 2/2 (FreeCAD 1.1.4, eigene GUI); MCP-Gate `tests/stage14a_bim.py` bestanden (B02 inkl. Undo/Redo, Batch atomar mit `$ref`, atomarer Rollback `rolled_back`/`failed`, nicht-atomar ueber zwei Dokumente `partial` ohne Wirkung im Fremddokument, Preview). **Offen**: `--stage12-only` Lauf auf diesem Stand (siehe memory.md).

## 2026-12-02 - Stufe 14a (BIM): Struktur, Wand, Inspect (opt-in Toolset `bim`)

**Neu**: `freecad_addon/freecad_ai_bridge/bim_ops.py` (lazy `import Arch`) und Tools `bim_create_structure` (Project/Site/Building/Level mit Elternpruefung, Level-Elevation/-Hoehe), `bim_create_wall` (Basis: Punkte, Kantenpfad-Objekt oder Solid; Breite/Hoehe/Ausrichtung Left/Center/Right; optional Level), `bim_inspect` (begrenzte Hierarchie oder ein Arch-Objekt: Typ, IfcType, Level/Building, Host, Material, Mengen). `get_capabilities` meldet `options.bim` (Arch/IfcOpenShell-Version) und `host_toolsets`.
**Geaendert (Migration, E1)**: neues generisches opt-in Toolset-Konzept in `schema.py` (`OPT_IN_TOOLSETS`, `DEFAULT_TOOLSETS`): `all`/Default bleibt 194 Tools, `bim` nur mit `FREECAD_MCP_TOOLSETS=all,bim` (197 Tools). Keine bisherige Eingabe geaendert. Bridge-API bleibt 0.11.0 (additive Operationen).
**Befunde**: Level-Placement verschiebt Mitglieder nicht (Koordinaten dokumentglobal); Ausrichtung Left einer +X-Basis liegt auf -Y; Fehler in Mutationen melden `state=rolled_back`.
**Tests**: Host 80/80 (inkl. Toolset-Gating per Subprozess); native Suite FreeCAD 1.1.4 eigene GUI **85/85** (neu `test_stage14a_bim_native`); MCP-Gate `tests/stage14a_bim.py` (eigene GUI Port 9987, raw_python=false) bestanden: Default 194/ohne bim, `all,bim` 197, BA1-Teilmenge (4 Waende 6000x4000, V gegen Soll), Fehlerfaelle, Edit Hoehe/Breite, Undo/Redo, Fremddokument, Reopen + zweite Aenderung. **Offen**: `--stage12-only` nicht neu gelaufen; Batch-Rollback mit zwei Dokumenten fuer `bim_create_wall`; B02 (`bim_set_containment`); nicht committet.

## 2026-12-02 - Stufe 15a (FEM) Vertrag und Laufzeitprobe (teilweise; Commit/Tag offen)

- **Neu:** `docs/FEM.md` (Matrix, Referenzaufgaben, Grenzen: nur linear-statisch, CalculiX + Gmsh, opt-in Toolset `fem`, keine Festigkeitszusage). `get_capabilities` meldet `fem_runtime` (FEM-Modul, ccx/gmsh Pfad und Version, Probleme). Keine neuen Tools, Toolzahl unveraendert.
- **Befund:** `ConstraintForce.Force` ohne Einheit = mN (1000-fach zu klein); Kraefte immer als Quantity uebergeben. ccx Exit-Code 0 auch bei `*ERROR`.
- **Tests:** `tests/fem_native_feasibility.py` nativ auf FreeCAD 1.1.4: Kragbalken 0.19113 mm vs. 0.19048 mm (0.34 %), `FEM15A_PASS`. Hosttests 78/78.
- **Offen:** Live-/MCP-Gate, `--stage12-only`, Addon-Neuinstallation; 15b-15e nicht begonnen.

## 2026-12-02 - Stufe 14 (BIM/Arch) aktiviert: Abdeckungsmatrix und Abnahmevertrag (nur Doku, nichts implementiert)

**Doku**: neu [docs/BIM.md](docs/BIM.de.md) (Matrix B01-B43, Referenzaufgaben BA1-BA3, Abnahmekriterien, Entscheidungen E1-E4 zur Bestaetigung). Kein Code-, Tool- oder Vertragsaenderung; Toolzahl 194 unveraendert.
**Tests (Ist-Probe, headless `freecadcmd` 1.1.4, getrennter Prozess, Wegwerfdokumente)**: `Arch` mit 38 `make*`-Funktionen, IfcOpenShell 0.8.4; Wand 4000x200x2800 -> V=2.24e9 mm^3 exakt; IFC4-Export 2520 Byte (IfcProject/Building/BuildingStorey/Wall); **Legacy-IFC-Import fehlerhaft auch unter 1.1.4** (`'Settings' object has no attribute 'USE_BREP_DATA'`); NativeIFC-Import-Pfad ungeprueft. Offen: Benutzerbestaetigung E1-E4, danach 14a.

## 2026-11-27 - README: Clones-Badge

**Neu**: `scripts/collect_traffic.py` schreibt `badge-clones.json` (shields.io-Endpoint, Summe der gesammelten Clones) in den Branch `traffic-data`; README.md/README.de.md zeigen das Badge `clones`. **Tests**: Skript-Syntax geprueft; Workflow-Lauf und Badge-Anzeige auf GitHub noch offen (Workflow einmal manuell starten).

## 2026-11-27 - README: Badges fuer Release, Downloads und Lizenz

**Doku**: README.md und README.de.md um shields.io-Badges (Release, Downloads, MIT-Lizenz) ergaenzt. Nur Dokumentation, kein Code- oder Vertragsaenderung; Anzeige auf GitHub noch nicht geprueft (Repo muss oeffentlich sein, Downloads/Release brauchen ein GitHub-Release).

## 2026-11-22 - Release 1.1.2 vorbereitet: offene Linux-Punkte geklaert, Windows-Gegenprobe, README Linux

- **Version:** Paket 1.1.2 (`pyproject.toml`; Server-/Addon-Code unveraendert, Addon-Hash `5e70b47e7bc971af`, Bridge 0.11.0). Wheel + Sdist in `%TEMP%/w7dist` gebaut (`twine check` PASSED; sauberes venv: `doctor` meldet 1.1.2, mcp 2.3.0), `SHA256SUMS.txt` dort. Nicht im Repo, nicht getaggt/gepusht/hochgeladen.
- **Tests Linux (WSL2 Ubuntu 24.04, FreeCAD 1.1.4 AppImage):** `stage12c_operations.py --phase all` 3/3 Phasen (110 s); `--stage10a-only --stage10a-render` Exit 0; Headless auf Xvfb (`DISPLAY=:99`, Software-GL): contracts, 4a, 6, 9, 10a-render, 11a, 11bc je Exit 0.
- **Tests Windows (isolierte GUI Port 9990, TEMP-Konfig):** `--stage12-only` mit den geaenderten Tests **50/50**, Exit 0, 194 Tools, raw_python=false, 104 min (Report `%TEMP%/freecad-stage12-mcp-6h5zl3vi/report.json`, SHA-256 efbed8ffcf4b9745); `stage12c_operations.py --phase all` 3/3 Phasen (234 s).
- **Behoben (nur Tests, `tests/stage12c_operations.py`):** (1) Test-Wheel enthielt `README.md` nicht (seit 1.1.1 von `pyproject.toml` referenziert) -> Install-Phase brach ab; (2) alter Referenz-Host braucht `mcp<2` (`FREECAD_12C_OLD_PYTHON`, vorher unter mcp 2.x nicht lauffaehig); Rollback-Schritt U5 nutzt den bereits aktualisierten Host (kein alter Python); (3) portabel: `FREECAD_TEST_EXE`, Linux-Mod-Pfad, Prozessgruppe statt Einzel-PID beenden.
- **Befund Headless:** Qt `offscreen` ungeeignet (kein OpenGL-Kontext -> 3D-Ansicht/Screenshots), `AppRun` erzwingt `QT_QPA_PLATFORM=xcb`; Xvfb funktioniert. Ohne sudo musste Xvfb aus `.deb` entpackt und auf einer Kopie der `xkbcomp`-Pfad gepatcht werden (nur lokal, nicht Teil des Projekts).
- **Doku:** README EN/DE: Windows-/Linux-Badges oben rechts, neuer Abschnitt "Linux" (AppImage, Headless, Tests, Solver-Unterschied), korrigierte Linux-Pfade (`~/.local/share/FreeCAD/v1-1/Mod`); `docs/releases/RELEASE_1.1.2.md` (Release-Beschreibung, Asset-Liste).
- **Offen:** native Linux-Maschine (nur WSL2 getestet), Flatpak, Distributionspakete und macOS ausdruecklich nicht geprueft/zugesagt; einmaliger nicht reproduzierbarer `transaction_conflict` (siehe Eintrag unten); Tag/Push/PyPI- und GitHub-Upload durch den Benutzer; `doctor` meldet, dass die regulaere Benutzer-Installation des Addons (`%APPDATA%`) vom gepackten Addon abweicht (nicht veraendert).

## 2026-11-21 - Linux: `--stage12-only` 50/50 (WSL2 Ubuntu-24.04, FreeCAD 1.1.4 AppImage); Testportabilitaet

- **Ergebnis:** `--stage12-only` unter Linux **bestanden**: 50/50 Gates (2 Durchlaeufe x 25), Exit 0, success=true, 194 Tools, raw_python=false, Bridge 0.11.0, FreeCAD 1.1.4 (AppImage, Git 4fd3bf320), Python 3.12.3, mcp 2.3.0, Port 9875, Laufzeit 1 h 02 min (19:43-20:45), Report `/tmp/freecad-stage12-mcp-rv6m1w5g/report.json` in WSL (SHA-256 ae8f51209f3d9c40). Ersetzt den Teilbefund vom 2026-11-20 (Assembly-Abbruch).
- **Behoben (nur Tests, `tests/mcp_smoke.py`):** (1) Stage 3 `file_write_failed`: Windows-Dateisperre (`ctypes.WinDLL`) nur unter Windows; POSIX setzt Datei 0444/Ordner 0555 (nicht als root). (2) `stage12b_assembly`, `offset2_rotation=[90,0,0]`: Test erwartete fest +90 deg/`[15,5,0]`.
  **Ursache:** exakt +-90 deg ist ein Tie des nativen Assembly-Solvers zwischen zwei gespiegelten gueltigen Loesungen (+90: `[15,5,0]`, -90: `[5,5,0]`); den Gewinner bestimmt die Rundung (Windows +90, Linux -90). Isoliert verifiziert: Flaechen-Koordinatensysteme der Boxen sind auf Linux/Windows identisch; fuer 30/60/85/89,9/90,1/95/120/150/-30 deg liefern beide Plattformen identische Posen. Pruefung akzeptiert jetzt beide Zweige (Rotation +-90 deg um Z mit zugehoeriger Position); Geometrie nicht gelockert. Windows-Lauf des Assembly-Gates danach Exit 0 (isolierte GUI Port 9990, TEMP-Konfig).
- **Verhalten (Solver, kein Bridge-Code geaendert):** Nach Offset-Rotationen kann der Solver je nach Plattform/Vorzustand auf der geflippten Orientierungs-Branch landen (z. B. Reset auf `[10,10,0]`/180 deg Z auf Windows). Bekannt im Testkommentar; nicht als Bridge-Fehler eingestuft.
- **Ungeklaert:** Ein einmaliger Abbruch in einem fruehen Lauf (Gate 41, `stage12b_sketcher`, Durchlauf 2: `transaction_conflict`/"open transaction owned by another caller" am ersten `undo`) liess sich nicht reproduzieren (5/5 Sketcher-Laeufe gruen, auch direkt nach dem Mesh-Gate; Neulauf 50/50). Moegliche Ursache: Eingriff in die sichtbare FreeCAD-GUI waehrend des Laufs (unbewiesen).
- **Weitere Linux-Tests (2026-11-20/21):** `doctor` OK; `install-addon` ohne `--target` OK; Host 78/78; Gates contracts/3/4a/5/6/7/8/9/10a-basic/11a/11bc je Exit 0. Voraussetzung `pymupdf==1.28.2` im venv (Gate `techdraw_pages`).
- **Offen:** 12c-Operationen, `--stage10a-render`, Flatpak/Systempaket, macOS, Headless (Xvfb); README-Linux-Abschnitt. (Stage-3-Portabilitaet bereits in f3d7fd1.)

## 2026-11-21 - Abhaengigkeits-Audit und Lockfile mit Hashes

- **Audit:** `pip-audit` (isolierte Temp-venv, OSV/PyPI) ueber die 47 Pakete der `.venv`: 9 Pakete mit bekannten Schwachstellen (pyjwt, setuptools, starlette, cryptography, python-multipart, pip, anyio, certifi, pydantic-settings). Keine Malware-Meldung (`pip-audit` erkennt nur bekannte Faelle).
- **Aktualisiert (nur lokale `.venv`, `pyproject.toml` unveraendert):** pyjwt 2.15.1, starlette 1.7.0, cryptography 50.0.2, python-multipart 0.0.32, anyio 4.16.0, certifi 2026.11.20, pydantic-settings 2.15.0, setuptools 84.2.1, pip 26.3. Erneutes Audit: keine bekannten Schwachstellen; `pip check` sauber.
- **Geprueft:** `httpx2`/`httpcore2` (Abhaengigkeit von mcp 2.3.0) stammen aus `pydantic/httpx2` (Tom Christie, BSD-3), PyPI-Installation, keine `.pth`, im Code nur normale Socket-Nutzung (Stichprobe, kein Voll-Review).
- **Neu:** `requirements.lock` (uv, `--universal --generate-hashes`, Python >= 3.10, 49 Pakete). Audit des Lockfiles ohne Befunde; frische venv per `pip install --require-hashes -r requirements.lock` bestand `test_tool_contracts.py` (34).
- **Tests:** Host-Tests in der aktualisierten `.venv`: tool_contracts 34, batch 8, cli 10, connection_security 12, gui_executor 12 jeweils OK. MCP-Gates gegen eigene isolierte GUI (FreeCAD 1.1.4, Port 9981, Config in TEMP): `--contracts-only`, `--stage3-only`, `--stage4a-only`, `--stage5-only`, `--stage6-only`, `--stage7-only` je Exit 0; `--stage12-security-only` Exit 0, 2/2 Gates (`success=true`, Report `%TEMP%/freecad-stage12-mcp-n0b4y6we/report.json`).
- **Bewusst nicht gelaufen:** vollstaendiges `--stage12-only` (Auswahl reicht fuer ein reines Paket-Update; Stufe-12-Freigabe gilt weiter fuer die alten Paketversionen, nicht erneut nachgewiesen).
- **Doku:** README-Abschnitt zum Lockfile. Kein Code geaendert.

## 2026-11-20 - Linux-Lauf (WSL2 Ubuntu-24.04, FreeCAD 1.1.4 AppImage) - Teilnachweis

- **Umgebung:** WSL2 `Ubuntu-24.04` (Kernel 6.18.58.1, WSLg-Display, kein sudo/Xvfb noetig), FreeCAD 1.1.4 AppImage entpackt (`--appimage-extract`, kein FUSE), venv mit mcp 2.3.0, Paket 1.1.1 aus Kopie des Repos (`~/repo`). Keine Repo-Aenderung am Code.
- **Tests (alle unter Linux, GUI-Instanz Port 9875):** `getUserAppDataDir()` = `~/.local/share/FreeCAD/v1-1/` (bestaetigt die CLI-Annahme); `freecad-mcp install-addon` ohne `--target` installiert dort (Hash verifiziert); `doctor` komplett OK (Bridge 0.11.0, raw_python aus);
  Host-Tests 78/78 (cli 10, batch 8, connection 12, gui_executor 12, tool_contracts 34, techdraw 2); MCP-Gates `--contracts-only`, `--stage4a`, `5`, `6`, `7`, `8`, `9`, `10a-basic`, `11a`, `11bc` je success=true (194 Tools).
- **Geaendert (nur Test):** `tests/mcp_smoke.py` Stage 3 `file_write_failed`-Pruefung portabel: Windows unveraendert (`ctypes.WinDLL`-Dateisperre), POSIX setzt Datei 0444 und Ordner 0555 (nicht als root). Danach `--stage3-only` unter Linux success=true. (Windows-Lauf des geaenderten Tests nicht wiederholt.)
- **`--stage12-only` unter Linux: NICHT bestanden.** Durchlauf 1: Gates 1-19 bestanden (normal_mode ... stage12b_part), Gate 20 `stage12b_assembly` scheitert reproduzierbar (3/3 frische GUI) bei `offset2_rotation=[90,0,0]` (mcp_smoke.py ~6896): Ist Position `[5,5,0]`, Rotation -90 deg um Z; erwartet `[15,5,0]`, +90 deg. Ursache nicht abschliessend geklaert: gueltige gespiegelte Loesung des Fixed-Joints (andere Orientierungs-Branch des nativen Solvers, im Testkommentar als bekannt erwaehnt); auf Windows 1.1.4 derselbe Gate 50/50 gruen. Test nicht abgeschwaecht.
- **12b-Gates einzeln auf frischer GUI (Linux), je Exit 0:** draft (316 s), mesh (199 s), legacy (65 s), techdraw (194 s), core (92 s). Das vollstaendige `--stage12-only` (2 Durchlaeufe) wurde wegen des Assembly-Abbruchs nicht zu Ende gefahren.
- **Hinweis:** `pymupdf==1.28.2` ist fuer das Gate `techdraw_pages` noetig (ohne: ModuleNotFoundError).
- **Offen:** Ursache Assembly-Branch (Solver-Unterschied Linux/Windows oder echte Schwaeche), danach `--stage12-only` komplett; `--stage10a-render`, 12c-Operationen, 8-a1/a2/a3, Audit nicht gelaufen. Nicht geprueft: Flatpak/Systempaket, macOS, Headless (Xvfb).

## 2026-11-20 - Linux-Machbarkeitsanalyse und CLI-Standardpfade Linux/macOS (statisch, ohne Linux-Lauf)

- **Ergebnis:** Linux-Lauf **nicht geprueft** (WSL2 `Ubuntu-24.04` startet nicht: HCS_E_HYPERV_NOT_INSTALLED; Docker-Daemon nicht aktiv). Aussagen unten stammen aus statischer Analyse und Quellen, nicht aus einem Linux-Test.
- **Geaendert (nur Host-CLI, keine Tool-Schemas/Bridge-Aenderung):** `cli.default_mod_dir()` liefert unter Linux/macOS einen Standard-Mod-Ordner nur, wenn genau ein Kandidat-Ordner `.../FreeCAD/v1-1` bereits existiert
  (`FREECAD_USER_DATA/Mod`, `$XDG_DATA_HOME|~/.local/share`, Flatpak `~/.var/app/org.freecad.FreeCAD/data`, macOS `~/Library/Application Support`); sonst weiterhin `--target` Pflicht. Windows unveraendert.
  Die Linux-/macOS-Pfade sind aus FreeCADs `ApplicationDirectories.cpp` (main) und XDG-Regeln abgeleitet, **nicht** auf diesen Systemen verifiziert; die Wiki-Seiten waren nicht lesbar.
- **Tests:** Host 76/76 OK (`test_cli` +2: POSIX-Pfade mit gepatchtem `sys.platform`/HOME, Prozesserkennung per `ps`-Attrappe; `test_tool_contracts`, `test_batch`, `test_connection_security`, `test_gui_executor`).
- **Befunde (nur Analyse):** Addon nutzt `FreeCAD.getUserAppDataDir()`/`getResourceDir()`, Qt-QTimer-Executor, XML-RPC auf Loopback, `saveImage` (braucht laufende GUI; headless nur mit Xvfb) - keine Windows-APIs. Windows-spezifisch nur in Tests/Betrieb: `tests/mcp_smoke.py` (`ctypes.WinDLL`, ca. Zeile 340), `tests/stage12c_operations.py` (`C:\Program Files\FreeCAD 1.1in\FreeCAD.exe`, `%APPDATA%`), Skripte `.venv\Scripts`.

## 2026-11-20 - Release v1.1.1: Flanschwellen-GIF und PyPI-Metadaten

- **Neu:** `docs/media/flange-shaft.gif` (184 KB): detaillierte Flanschwelle per MCP-Tools (Profil, Revolution, Verrundungen/Fasen per Geometrieauswahl, Nut, Passfedernut, Senkbohrung + Polarmuster, Farbe, vier Ansichten); in README EN/DE eingebunden.
  Modell auf eigener GUI (FreeCAD 1.1.4, Port 9951, ohne freie Python-Ausfuehrung): Volumen 68 518 mm³; Bohrungsabzug je 355 mm³ passt zur Rechnung.
- **Geaendert:** `readme = "README.md"` in `pyproject.toml` (PyPI-Beschreibung; Twine-Warnung behoben); Paketversion 1.1.0 -> 1.1.1. Keine Code-, Schema- oder Bridge-Aenderung (Bridge-API 0.11.0, 194 Tools).
  Tag v1.1.0 blieb unveraendert (bereits gepusht); v1.1.1 ist der Stand mit GIF und Metadaten.
- **Tests:** Host `tests.test_cli` OK; Sdist+Wheel in TEMP gebaut, `twine check` ohne Warnung.
- **Offen:** PyPI-Upload durch den Benutzer. GIFs zeigen auf PyPI nur mit absoluten URLs (relative Pfade in der README).

## 2026-11-20 - W6: Einzeiler-Installation (`freecad-mcp` CLI) und README-GIFs (Version 1.1.0, nicht getaggt)

- **Neu:** `src/freecad_mcp/cli.py`, Konsolenskript `freecad-mcp` (jetzt `freecad_mcp.cli:main`): ohne Argumente (oder `serve`) startet der stdio-Server unveraendert;
  `install-addon` (`--target` = Mod-Ordner, Default Windows `%APPDATA%\FreeCAD1-1\Mod`, `--dry-run`, `--force`; ersetzt Altkopie, meldet SHA-256 alt/neu, prueft die Kopie,
  warnt bei laufendem FreeCAD), `doctor` (Paket/mcp/Bridge-API, Hash mitgeliefert vs. installiert vs. geladen, Bridge-Verbindung, FreeCAD-Version, Raw-Python-Flag; `--json`),
  `print-config` (`--uvx`, `--exe`). Hash identisch zu `get_capabilities.bridge_install`.
- **Geaendert:** Wheel enthaelt das Addon als Paketdaten unter `freecad_mcp/_addon` (hatch `force-include`, ohne `__pycache__`); Paketversion 1.0.0 -> 1.1.0, Bridge-API 0.11.0 und alle 194 Tool-Schemas unveraendert.
  `tests/stage12c_operations.py`: Wheel-Pruefung erwartet jetzt das gebuendelte Addon (kein Top-Level-`freecad_ai_bridge`).
- **Doku:** README EN/DE: Schnellinstallation (`pipx install freecad-mcp-server`, `install-addon`, `doctor`, `print-config`), manueller Weg als Alternative; vier Demo-GIFs (`docs/media/`, 53-96 KB, per MCP-Tools erzeugt, ohne Python-Ausfuehrung).
- **Tests:** Host `tests.test_cli` 8/8 (neu), `test_tool_contracts` 34, `test_batch` 8, `test_connection_security` 12, `test_gui_executor` 12 OK. Wheel in TEMP gebaut, frisches venv, Install: 194 Tools per stdio-Client,
  `install-addon --target <TEMP>` (dry-run/install/up_to_date/--force), Hash der Kopie = Quelle; `doctor` gegen eigene GUI (Port 9951, FreeCAD 1.1.4): alle Checks OK, geladene Bridge 0.11.0 Hash gleich.
- **Offen:** PyPI-Upload und Tag v1.1.0 durch den Benutzer. Name `freecad-mcp-server` ist auf PyPI frei (404, 2026-11-20); `freecad-mcp` ist belegt (anderes Projekt, 0.1.32) - das Konsolenskript heisst trotzdem `freecad-mcp`
  (kann bei gleichzeitiger Installation beider Pakete in derselben Umgebung kollidieren; pipx isoliert). `stage12c_operations.py --phase install` ist mit mcp 2.x nicht mehr lauffaehig (Alt-Host aus `OLD_REF`
  importiert `mcp.server.fastmcp`; seit W3, unabhaengig von dieser Aenderung); nur der Wheel-Build-Teil wurde erreicht und bestanden.
  Linux/macOS-Standardpfad nicht geprueft (dort `--target` Pflicht).

## 2026-11-20 - Traffic-Historie per GitHub Action

- **Neu:** `scripts/collect_traffic.py` (nur Standardbibliothek) und `.github/workflows/traffic.yml` (taeglich 03:17 UTC + manuell): sichern GitHub-Traffic
  (Clones, Views, Referrer, Pfade, Release-Downloads) ueber die 14-Tage-Grenze hinaus im Branch `traffic-data` (oeffentlich lesbar, `TRAFFIC.md`).
  Voraussetzung: Repo-Secret `TRAFFIC_TOKEN` (fine-grained PAT, Administration: read-only).
- **Tests:** Merge-Logik und Markdown-Ausgabe mit Testdaten OK. Erster manueller Workflow-Lauf auf GitHub erfolgreich (14 s, grün): Branch `traffic-data`
  mit clones/views/referrers/paths/releases.json und `TRAFFIC.md` angelegt (Clones seit 2026-11-06 erfasst). Release-Tabelle bis zum ersten Release leer.
- Kein Produktcode geaendert; Release v1.0.0 (Tag auf c102027) bleibt unveraendert.

## 2026-11-19 - Release v1.0.0

- **Geaendert:** Paketversion `0.1.0` -> `1.0.0` (`pyproject.toml`); Bridge-API bleibt 0.11.0. `mcp_server_version` meldet 1.0.0 (Editable-Install im Host-Venv aktualisiert).
  README (EN/DE): Release-Hinweis angepasst.
- **Inhalt:** Stand nach Stufe-12-Freigabe und W3/W5 (mcp 2.3.0, 194 Tools, Referenzlaufzeit FreeCAD 1.1.4). Grenzen: W4 (FreeCAD 26.3) offen, FEM/CAM/BIM ausgeschlossen.
- **Tests:** Host-Unittests test_tool_contracts 34, test_batch 8, test_connection_security 12, test_gui_executor 12 = OK; Version per importlib.metadata = 1.0.0.
  Keine erneuten Live-Gates (kein Codepfad geaendert; letzter `--stage12-only` 50/50 siehe W3-Eintrag).
- Tag `v1.0.0` (annotiert, lokal); Push und GitHub-Release durch den Benutzer.

## 2026-11-19 - W3 MCP-SDK 2.x, W5 optionale Toolsets, W4 offen (Commit bd07242)

- **Geaendert (Migration, W3):** Host-Paket benoetigt `mcp[cli]>=2.3.0,<3` (vorher `>=1.30.0,<2`); SDK 1.x wird nicht mehr unterstuetzt.
  `FastMCP` -> `MCPServer` (`mcp.server.mcpserver`), Server meldet `version`; Bestandsupdate: `pip install -e .` im Host-Venv, MCP-Client neu starten.
  Vertrag fuer Clients unveraendert: 194 Tool-Schemas byte-identisch zu 1.30.0 (Diff 0), Image+Text-Ergebnis von `capture_view` unveraendert.
- **Behoben/angepasst:** SDK 2.x fuehrt sync-Handler in Worker-Threads aus (1.x: nacheinander auf dem Event-Loop) und blendet Text unerwarteter
  Ausnahmen aus ("Error executing tool X"); `SchemaMCP` serialisiert Tool-Aufrufe per Lock (XML-RPC-Verbindung nicht thread-sicher) und reicht
  Ausnahmetexte als `ToolError` durch. Ursache entdeckt durch `check_stage12_security` ("Raw Python is disabled" fehlte in der Meldung).
- **Neu (W5):** Optional `FREECAD_MCP_TOOLSETS` (`core` + `sketch,part,partdesign,assembly,techdraw,draft,mesh`); Standard leer/`all` = alle 194 Tools,
  keine Migration. `core` allein 69 Tools (Schema ca. 0,19 MB statt 0,53 MB); unbekannter Name -> `ValueError` beim Start.
- **Tests:** Host 68/68 auf mcp 2.3.0 (+2: Toolsets, Ausnahmetext); stdio-Test mit `FREECAD_MCP_TOOLSETS=core,mesh` -> 74 Tools; Harness auf snake_case
  (`structured_content`, `is_error`, `input_schema`, ...); `--stage12-only` **50/50 PASS** (eigene GUI FreeCAD 1.1.4, Port 9998, Raw-Python=0, 194 Tools, 3 h 03 min),
  Report `%TEMP%/freecad-stage12-mcp-g6tm51bi/report.json` (SHA-256 80fc70a893dd345e). Davor ein Lauf, der bei Gate 23 (`stage12b_legacy`, Bildseitenverhaeltnis
  6,38 statt 5,67 bei Toleranz 0,7) abbrach; Einzelgate danach 2x PASS und Neulauf komplett gruen (GUI-Zustandsschwankung, nicht SDK-spezifisch, nicht weiter ergruendet).
  `--stage12-only` zeigt jetzt Fortschritt (Zeit, n/50, Dauer je Gate). Native Suite nicht neu gelaufen (Addon-Code unveraendert).
- **Offen (W4):** FreeCAD 26.3: am 2026-11-19 nur 26.3rc1/rc2 (GitHub), kein finales Release; nichts geprueft, keine Zusage.
- **Hinweis:** Produktives `.venv` steht weiter auf mcp 1.30.0 und muss vor Nutzung des geaenderten Codes mit `pip install -e .` auf 2.x gebracht werden.

## 2026-11-19 - README zweisprachig (Tag `readme-bilingual-2026-11-19`)

- **Doku:** `README.md` ist jetzt die englische Fassung, die bisherige deutsche Fassung liegt als `README.de.md`; Sprachlinks am Anfang beider Dateien. Reine Dokumentationsaenderung, keine Tests. Keine Codeaenderung; uebrige Arbeitskopie-Aenderungen nicht Teil dieses Commits. Kein Push.

## 2026-11-19 - Stufe 12 freigegeben (Tag `stage12-freigabe-2026-11-19`)

- Endnachweis auf Stand 3976c82: Host 66/66, native Suite 84/84, `--stage12-only` 50/50 (Exit 0, 4 h 55 min, 194 Tools). Benutzerfreigabe erteilt; akzeptierte Restgrenzen siehe memory.md. Kein Push.

## 2026-11-19 - 12d: Snapshots je Zustand, K3-Negativtests, Fehlerhinweis, Installationsprobe (noch ohne Commit)

- **Behoben:** `set_color` auf `App::Link` und `set_color`/`set_transparency` auf Spreadsheet lieferten einen rohen AttributeError (ungeprueftes `ShapeColor`/`Transparency` am
  ViewObject); jetzt `ValueError` mit Hinweis auf das Quellobjekt (Fehler war es schon vorher, nur die Meldung ist neu). Tests: Snippet in eigener GUI, Legacy-/Mesh-Gate je 2x PASS;
  neuer nativer Unittest-Fall nicht ausgefuehrt.
- **Geaendert:** `server._call` ergaenzt bei `rpc_not_allowed` einen Hinweis auf ein zu altes Addon (Fehlercode unveraendert; keine Migration).
- **Tests:** A1-A3 vergleichen Vollzustand nach Undo/Redo (`full_state`); Sicherheits-Gate +7 RPC-Negativziele und `bridge_install`-Stabilitaet; Hosttest +1 (66/66);
  README-Installation Schritte 1-3 auf frischer Kopie (194 Tools, `match`). `--stage12-only` Endstand 50/50, Exit 0, ca. 4 h; `stage12c_operations.py --phase all` Exit 0.
  Stufe 12 weiterhin nicht abgeschlossen (Benutzerfreigabe offen).

## 2026-11-18 - Wartung nach 12c: Laufzeitdiagnose, Joint-ViewProvider-Migration, 12d-Audit (noch ohne Commit/Tag)

194 Tools, Bridge 0.11.0 (unveraendert). Keine bisher akzeptierte Eingabe abgelehnt.

- **Behoben:** Assembly-Gelenke aus Dokumenten ohne GUI-Proxy (Altstand vor f1ca258) lieferten nach Reopen in frischer GUI
  `'int' object has no attribute 'redrawJointPlacements'` (ViewObject.Proxy war 0). Ursache: Joint/GroundedJoint ohne ViewProvider-Proxy.
- **Geaendert (Migration, additiv):** `_migrate_joint_viewproviders` in `open_document`, `recompute_document` und `_assembly`;
  `open_document` meldet `migrated_joint_viewproviders` nur bei Treffern; `assembly_set_grounded` legt den GroundedJoint-ViewProvider an.
  Vertrag: CONTRACTS "Assembly-Joint-ViewProvider-Migration".
- **Diagnose:** Langsamkeit von `--stage12b-core-only` war lastabhaengig (100-Schritt-Batch > 30-s-GUI-Executor-Limit); auf ruhiger frischer GUI
  2x PASS in 136 s. Kein Code-/Vertragswechsel. Parallele Laeufe auf derselben GUI verfaelschen Ergebnisse.
- **Tests:** `--stage12-only` 50/50 PASS (Addon vor Migration, Report freecad-stage12-mcp-fyzfcnx6); mit Migrationscode `--stage9-only` Exit 0,
  `--stage12b-assembly-only` 2/2 PASS, native Suite 84/84 (inkl. `test_stage12d_joint_viewprovider_migration_after_reopen`), Host 65/65.
- **Tests A3:** Gate-Geometrie erweitert (Spindel x=0..85, 1360 pi, beide Bohrungen); `--stage8-a3-only` 2x PASS. Nur Testgeometrie, kein Serververtrag; `--stage12-only` damit nicht neu gelaufen.
- **Tests Pflichtvarianten:** neue MCP-Faelle `--stage12b-part-only` (3D-Pfad Frenet/Standard, S-Spline Frenet abgelehnt, Bowtie-Face abgelehnt, STEP offene Schale/
  geheilter Vertex), 2x PASS; `--stage12b-mesh-only` Farbpalette 5 Komponenten AP214/AP242, 2x PASS. Gestrichen (Benutzer): 3D-Offset `tangent`, Sketcher-Ausnahmen,
  Assembly-Limits-Erzwingung; als Grenzen in ACCEPTANCE/README/COVERAGE. Offen/Befund: `set_color` auf Link liefert rohen Attributfehler.
- **Doku:** 12d-Kriterienaudit (Notizordner der Sitzung); Stufe 12 bleibt NICHT abgeschlossen, keine Freigabe.

- **Tests (Gesamtlauf):** `--stage12-only` auf dem Endstand (Basis 17bff9a: Migration, A3 x=0..85, neue 12b-part/mesh-Faelle): **50/50 Gates PASS in 2 Laeufen, Exit 0**, `success=true`, 194 Tools, frische eigene GUI (Port 9990, Raw-Python=0, keine parallele Last), ca. 1 h 31 min, Report `%TEMP%/freecad-stage12-mcp-u7a6p15j/report.json`, Log `%TEMP%/w15-stage12.log`; keine Fehlschlaege, keine Timeouts. Stufe 12 damit weiterhin **nicht** abgeschlossen (12d offen).

## 2026-11-18 - Stufe 12c: Installation, Update, Betrieb und Prozessverlust (noch ohne Commit/Tag)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert), FreeCAD 1.1.4. Alle Aenderungen additiv, keine bisher akzeptierte Eingabe abgelehnt.

- **Neu:** `get_capabilities.bridge_install` (Pfad, Dateizahl, SHA-256 des geladenen Addons) und `compatibility` (`match`/`mismatch` mit
  Warnung, Host erwartet Bridge 0.11.0); `FREECAD_MCP_TIMEOUT_SECONDS` (0,1..3600, Default 30 s; ungueltig = Startfehler);
  Gate `tests/stage12c_operations.py` (`--phase install|loss|timeout|all`).
- **Geaendert:** `Init.py`/`InitGui.py` suchen den Addon-Ordner in `sys.path` (auch `--module-path`) statt immer den Benutzer-Mod-Pfad
  voranzustellen; Fallback unveraendert.
- **Tests:** Host 65/65; nativ 83/83; `stage12c_operations.py --phase all` 2x PASS: isolierter TEMP-Zyklus Wheel (nur Hostpaket) +
  Addon-Kopie, nativer Autostart, Update Altpaar 0.10.0 -> Neupaar (Hash/Pfad/Version), altes FCStd oeffnet/aendert, Mischzustand-
  Warnung, Rueckrollen, AutoStart aus/Port belegt, MCP-Neustart ohne Doppelmutation, Transport-Timeout ohne verdeckten Retry (Bridge-
  Attrappe zaehlt 1 Aufruf), harter GUI-Prozessverlust (`transport_error`, Job-IDs `unknown`, gespeicherte Datei intakt).
- **Offen/nicht gruen:** `--stage12-only` nicht komplett neu gelaufen (Lauf 1: 15 Basisgates + sketcher PASS, dann abgebrochen wegen Dauer);
  `--stage12b-core-only` scheitert derzeit an der 100-Schritt-Batch-Pruefung (`execution_timeout` >30 s), identisch auf unveraendertem
  HEAD a7094d0 (Maschinenlast). Joint-ViewProvider-Migration nicht bearbeitet; 12d offen.
- **Doku:** ACCEPTANCE (Zuordnung 12c), COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stufe 12b Abschluss: 12b-Gates in `--stage12-only` aufgenommen (noch ohne Commit/Tag)

**Geaendert (nur Tests):** `--stage12-only` enthaelt jetzt 25 Gates je Lauf (15 bisherige + 10 12b-Gates: sketcher, partdesign-a/-b,
part, assembly, draft, mesh, legacy, techdraw, core), 2 Laeufe = 50 Gate-Laeufe.
**Behoben (Test):** `stage12b_legacy` pruefte `queued` des Folgejobs gegen einen 40-Schritt-Batch, der auf warmer GUI schon
fertig sein konnte (Race im ersten Gesamtlauf). Der Batch hat jetzt 100 Schritte (Serverobergrenze).
**Tests:** `--stage12-only` auf frischer GUI (FreeCAD 1.1.4): 50/50 PASS, `success: true`
(`%TEMP%/freecad-stage12-mcp-4f7a1vpy/report.json`); `--stage12b-legacy-only` 2x PASS. Der erste Gesamtlauf
(22 PASS) brach am genannten Race ab. Hinweis: Restrisiko, dass der 100-Schritt-Batch auf sehr schneller Hardware
ebenfalls zu frueh fertig wird, ist nicht ausgeschlossen.

## 2026-11-17 - Stufe 12b-5 Rest: Kriterienzuordnung A4 und N01-N07, Ausdruecke/Auswahl-Vertragsschaerfung (Commit db7b80b, Tag stage-12b5rest-2026-11-17)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). FreeCAD 1.1.4. Benutzerentscheidungen (ask_user): Formelsyntax ablehnen,
Ausdruckseinheit/Endlichkeit ablehnen, Filterkoordinaten begrenzen (Placement-/Vektorgrenze gleichartig angewendet).

- **Neu:** Zuordnungstabellen A4.1-A4.V und N01.1-N07.3 in [docs/archive/ACCEPTANCE.md](docs/archive/ACCEPTANCE.md); Gate `--stage12b-core-only`.
- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** `set_spreadsheet_cells` lehnt Formeln mit Syntaxfehler ab
  (vorher stilles Textfeld); `set_expression` prueft Endlichkeit und Einheit des Ergebnisses vor dem Binden; Filterkoordinaten
  und Richtungen |v| <= 1e9; Placement-/Vektorposition |x| <= 1e9 mm; `set_container_members` meldet ein Mitglied einer anderen
  Gruppe als `dependency_conflict` (vorher `operation_failed`). Details: CONTRACTS "12b-5 Rest".
- **Behoben:** ein abgelehnter Ausdruck mit falscher Einheit (`Length = 5 deg`) hinterliess nach dem Rollback eine Eigenschaft
  mit der falschen Einheit (`10 deg`); Ausdruecke wie `1/0 mm` liessen die Laenge still auf 0 fallen; `1e300` in
  Auswahlfiltern lieferte `operation_failed`.
- **Tests:** Host 62/62, nativ 83/83, `--stage12b-core-only` 2x je 666 Aufrufe, `--stage9-only` (A4) 2x je 297 Aufrufe mit
  neuen Orakeln (Armgeometrie, Placements nach Reopen, STEP-BBox), `--stage12-only` frische GUI 2x 30/30, alle 12b-Gates
  (sketcher, partdesign-a/-b, part, assembly, draft, mesh, legacy, techdraw) 2x PASS. Das alte Gate `normal_mode` erwartet
  `=import os` jetzt als `invalid_expression`.
- **Doku:** ACCEPTANCE, COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stufe 12b-5 (Teil): Kriterienzuordnung A1-A3, A5/N19 und TechDraw-Variantenaudit (Commit 23c3fc8, Tag `stage-12b5-2026-11-17`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4. Benutzerentscheidungen (ask_user):
Nullmasse, Leerschnitte und Zahlengrenzen ablehnen/begrenzen. Nicht erledigt: Zuordnung A4/N01-N07 (12b-5 Rest).

- **Neu:** Zuordnungstabellen A1.1-A3.5, A5.1-A5.7 und N19-Variantenaudit in [docs/archive/ACCEPTANCE.md](docs/archive/ACCEPTANCE.md); neues Gate
  `--stage12b-techdraw-only`.
- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** `techdraw_create_dimension` lehnt Nullwerte und
  entartete Auswahlen ab (`length` genau eine Kante, `distance*` zwei verschiedene Subelemente oder eine Kante);
  `techdraw_create_section` lehnt eine Schnittebene ab, die das Modell nicht trifft; Massstab 0,001..1000 (Ansicht, Gruppe,
  Schnitt, Detail, Seite), Texthoehe 0,1..100 mm, Leader-Punkte +-1000 mm. Details: CONTRACTS "12b-5".
- **Behoben:** Projektionsgruppe mit Front +-X war nativ undefiniert (`XDirection` parallel zur Blickrichtung);
  Richtungsvektoren werden normiert (1e-11 wurde still durch die Standardrichtung ersetzt, 1e300 scheiterte);
  `set_layout(rotation)` klemmte 370 still auf 360 (jetzt modulo 360); Detail meldete die Standardrichtung statt der
  Basisrichtung; `measure.bounding_box` untertrieb in der GUI gekruemmte Koerper (Flansch z 59,88 statt 60) und ist jetzt BRep-exakt.
- **Tests:** neue Gate-Orakel in A1 (Wand-/Bodenflaechen, Innenmasse, Tip/Objektzustand, STL/STEP-Pruefung), A2 (Hole-Kanten,
  Achse, BBox, Lochzentren, mehrdeutige/veraltete Auswahl), A3 (Innenflaechenabstand, Spindel, STEP je Teil, STL je Teil, Bildtest je Teil),
  A5 (Ansichts-BBox, Texte). Host 61/61, nativ 82/82, `--stage12b-techdraw-only` 2x je 921 Aufrufe, `--stage12-only` 2x 30/30
  (A1-A5 inklusive); Regression nach `measure`-Aenderung: `--stage12b-part-only`, `-partdesign-a-only`, `-partdesign-b-only` je 2x PASS.
- **Doku:** ACCEPTANCE (Zuordnung), COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stufe 12b-4d Altpfade: save/close/screenshot/set_view/fit_view/cancel_job/scrub_edges (Tag `stage-12b4d-2026-11-17`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4. Benutzerentscheidung: Absichern wie `*_safe`.

- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** `save_document` nur absoluter `.FCStd`-Pfad in vorhandenem
  Ordner, neues `overwrite=false` (fremde Dateien werden nicht mehr still ersetzt); `close_document` mit
  `discard_changes=false` (ungespeicherte Aenderungen/Fremdverknuepfungen werden abgelehnt); `screenshot` 1..4096 px je Seite
  und nur kleingeschriebene `view`-Presets; `set_view` als Enum.
- **Neu (additiv):** `set_view(doc_name)` und `fit_view(doc_name)`; Ergebnisse nennen `document`.
- **Behoben:** `screenshot` mit 20000x20000 px beendete FreeCAD; `save_document` legte `x.txt.FCStd`, relative Dateien im
  FreeCAD-Arbeitsverzeichnis und Dateien in fehlenden Ordnern an; `set_view` kehrte vor Ende der Navigationsanimation
  zurueck (Kamera noch im Zwischenzustand); `set_view`/`fit_view` ohne aktives Dokument/3D-Ansicht gaben `AttributeError`.
- **Tests:** neues Gate `--stage12b-legacy-only` (2x je ca. 276 Aufrufe; Speichern/Schliessen mit Dateiorakeln, Kamera-
  und Bildseitenverhaeltnis-Orakel je Ansicht, PNG-Groessen bis 4096x4096, cancel_job-Zustaende, Scrub-Varianten, Reopen);
  ein neuer nativer und ein neuer Hosttest. Host 60/60, nativ 81/81, `--stage12-only` 2x 30/30.
- **Doku:** CONTRACTS "12b-4d", ACCEPTANCE, README-Checkliste, AGENTS, memory.

## 2026-11-17 - Stufe 12b-4c Mesh/Austausch: Grenzen, Triangulation, SVG-Einheiten, degenerierte Kanten (Tag `stage-12b4c-2026-11-17`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4.

- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** Mesh-Koordinaten <= 1e6 mm; `linear_deflection`
  1e-3..1e6 mm und >= 1e-4 der Bounding-Box-Diagonale, `angular_deflection` 0,05..pi (auch STL/OBJ-Export);
  `mesh_to_shape.tolerance` 1e-6..100 mm; `area_tolerance` <= 1e12; SVG-Import nur mit mm/cm/in-Breite und `viewBox`
  (Inkscape-Dateien `unsupported_feature`). Schema: `MeshCoordinate/MeshLinear/MeshAngle/MeshSewing/MeshAreaTolerance`.
- **Behoben:** Koordinaten ab 1e8 mm loesten eine Access Violation im Mesh-Kern aus; `linear_deflection` 1e-6 blockierte die
  GUI; SVG ohne absolute Einheit oeffnete einen modalen Dialog (GUI blockiert); `mesh_from_shape` meldete bei sehr groben
  Toleranzen Erfolg mit defektem Netz (jetzt `triangulation_failed`); STEP-Import von Kugeln scheiterte an degenerierten
  Kanten (`undefined curve type`, jetzt Kurventyp `degenerated`).
- **Tests:** neues Gate `--stage12b-mesh-only` (2x je 772 Aufrufe, 35 Netze; Defekt-/Reparatur-/Triangulationsorakel,
  STEP AP214/AP242, STL/OBJ-Facettenorakel, DXF/SVG, Reopen + zweiter Edit); ein neuer nativer und ein neuer Hosttest.
  Host 59/59, nativ 80/80, `--stage12-only` 2x 30/30.
- **Doku:** CONTRACTS "12b-4c", COVERAGE N21, ACCEPTANCE, README-Checkliste, AGENTS, memory.

## 2026-11-17 - Stufe 12b-4b Draft: Platzierung, Grenzen, Bogen, Arrays (Tag `stage-12b4b-2026-11-17`, Commit `3882ca8`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4.

- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** Draft-Groessen 1e-6..1e8 mm, Textgroesse bis
  1e6 mm, Koordinaten/Spacing/Center/Label-Ziel je Komponente <= 1e9 mm; Bogen-Sweep >= 0,001 Grad. Schema:
  `DraftPoint`/`DraftLength`/`DraftTextSize` (Mesh unveraendert).
- **Behoben:** `draft_create_element` `wire` ignorierte `position`/`quaternion` (Ursache: `Draft.make_wire` wendet die
  inverse Platzierung auf globale Punkte an); Bogen mit Sweep nahe 0 wurde Nulllaenge/Vollkreis; Radius 1e300
  scheiterte erst bei der JSON-Ausgabe, Position 1e300 meldete Erfolg; Bogen-Endwinkel 360 wurde als 0 gelesen.
- **Tests:** neues Gate `--stage12b-draft-only` (2x je 1767 Aufrufe, 50 Elemente, 17 Polar-/13 Ortho-Orakelfaelle,
  Undo/Redo, Reopen + zweiter Edit); ein neuer nativer und ein neuer Hosttest. Host 58/58, nativ 79/79,
  `--stage12-only` 30/30.
- **Doku:** CONTRACTS "12b-4b", COVERAGE N20, ACCEPTANCE, README-Checkliste, AGENTS, memory.

## 2026-11-17 - Stufe 12b-4a Assembly-Gelenkvarianten (Tag `stage-12b4a-2026-11-17`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4. 12b-4 in 4a-4d geteilt.

- **Neu (additiv):** `assembly_set_joint.clear_limits` entfernt einzelne Limits (`length_min`, `length_max`,
  `angle_min`, `angle_max`); bisher war ein gesetztes Limit nicht mehr entfernbar.
- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** `subelement1/2`, `vertex1/2` nur leer oder
  `FaceN`/`EdgeN`/`VertexN` (N>=1); Positionen/Offsets mit Betrag > 1e6 mm abgelehnt.
- **Behoben:** Muellname (`Foo`) wurde als Connector akzeptiert; Offset 1e300 meldete Erfolg ohne Wirkung.
- **Dokumentiert (nativ, unveraendert):** Solver erzwingt Limits nicht; Orientierungszweig bleibt erhalten
  (gespiegelte gueltige Loesung nach grossen Offset-Rotationen moeglich).
- **Tests:** neues Gate `--stage12b-assembly-only` (2x je 1598 Aufrufe, 21 Assemblies, Orakel fuer Offsets,
  Undo/Redo, Reopen); ein neuer nativer und ein neuer Hosttest. Host 57/57, nativ 78/78, `--stage12-only` 30/30.
- **Doku:** CONTRACTS "12b-4a", COVERAGE N18, ACCEPTANCE, README-Checkliste, AGENTS, memory.

## 2026-11-13 - Stufe 12b-3 Part: Primitive, Booleans, Dress-ups, Transformationen, N14/N15 (Tag `stage-12b3-2026-11-13`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4. Lokal committet und getaggt, Push durch den Benutzer.

- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben; Benutzerentscheidung 2026-11-13):**
  Primitive nur mit Masse > 0 (Zylinder `0 < angle <= 360`, Torus `radius2 <= radius1`, Kegel nicht beide
  Radien 0); Booleans mit >= 2 verschiedenen Operanden, leere Ergebnisse (cut verbraucht Basis, common ohne
  Volumen) mit Rollback abgelehnt; `part_fillet`/`part_chamfer` nur revisionsgepruefte Kanten ohne Duplikate
  (Batch-Schritte unveraendert), Radius/Fase > 0; `rotate_object` Nullachse, `mirror_object` unbekannte
  Ebene und `scale_object` Faktor <= 0 oder > 1e6 abgelehnt; `part_shell` nur eine zusammenhaengende Shell,
  `part_loft` `closed` ab 3 Sektionen, Nullvolumen-/Nullflaechen-Ergebnisse abgelehnt; `part_sweep`
  `transformed` nur fuer tangentenstetige Pfade; `part_offset_shape` `join=tangent` mit `unsupported_feature`
  (nativ nie ausfuehrbar, Schema bleibt).
- **Geaendert (Migration, Ergebnis aendert sich):** `part_sweep` `round`/`right_corner` waren vertauscht;
  jetzt `right_corner` = Gehrung (20 pi), `round` = Rundecke (20 pi - (4-pi)/3).
- **Behoben:** Primitive mit Height/Angle <= 0 meldeten Erfolg mit Standardform (fehlgeschlagener Recompute
  "Invalid" behaelt alte Shape; `_shape_result` prueft jetzt den Status), Angle 361 wurde still gekappt;
  `part_split` scheiterte bei schraeger Ebene (Schneidblatt nicht um `plane_origin` zentriert);
  `part_repair` meldete `changed=true` fuer unveraenderte Shapes; native Fehler ohne Ursache
  ("BRep_API: command not done") nennen jetzt die Ursache.
- **Neu (additiv):** Ergebnisfelder `position`/`quaternion` (set_placement, rotate_object), `part_volumes`
  (part_split), `native_fix_reported` (part_repair); Schema-Grenzen mit Einheit; Capabilities `part_modeling`.
- **Tests:** neues MCP-Gate `tests/mcp_smoke.py --stage12b-part-only` (je Lauf 5290 Aufrufe, 152 Negativfaelle,
  352 Objekte, analytische Orakel, Undo/Redo je Mutation, FCStd-Reopen + zweite Aenderung); sechs neue native
  Tests `test_stage12b_part_*`, ein neuer Hosttest. Ergebnis auf frischen GUIs: Host 56/56, nativ 77/77,
  `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x, `--stage12b-partdesign-a-only` 2x,
  `--stage12b-partdesign-b-only` 2x, `--stage12b-part-only` 2x. Offen/nur nativ: Frenet gegen Standard auf
  verdrilltem 3D-Pfad und ungueltige BRep fuer `part_validate`.
- **Doku:** CONTRACTS "12b-3", COVERAGE I27-I31/N14-N15, ACCEPTANCE, README-Checkliste, AGENTS-Kurzstatus, memory.

## 2026-11-12 - Stufe 12b-2b PartDesign Hole/Dress-ups/Muster/MultiTransform/edit_feature (Tag `stage-12b2b-2026-11-12`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4. Lokal committet und getaggt, Push durch den Benutzer.

- **Geaendert (Migration, Ergebnis aendert sich):** `partdesign_thickness` `direction` war
  invertiert; jetzt `inside` = Wand nach innen (Aussenmass unveraendert), `outside` = nach aussen.
- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** Fillet/Chamfer/Thickness/Draft
  nur revisionsgepruefte Auswahlen (keine nackten `EdgeN`/`FaceN`), keine Duplikate, Basis muss der
  Body-Tip sein, Features ohne Volumenwirkung werden abgelehnt; Draft `0 < |angle| < 90`, Pull-
  Richtung nur Kante, Neutralebene planare Flaeche/Datumebene; Hole braucht ein Solid, `thread_type`
  nur ISO/UTS, `thread_pitch` nur ISO; Pattern `occurrences` 2..100 und MultiTransform <= 100
  Instanzen; MultiTransform-Schritte mit Pflichtfeldern je Typ, fremde Felder abgelehnt;
  `edit_feature` lehnt modusfremde Parameter ab und rollt bei ungueltigem Folgefeature/Tip zurueck.
- **Behoben:** Gewindeloch ueberschrieb `diameter` mit dem Kernloch der Gewindegroesse; Draft mit
  `pull_selection` scheiterte stets (Aufloesung nach der Mutation); `occurrences=1000` stuerzte die
  GUI ab, 200 ueberlappende Kopien blockierten sie; `edit_feature` meldete Erfolg bei ungueltigem
  Folgefeature, Profilwechsel von Revolution/Groove behielt die Achse der alten Skizze;
  `second_length` griff bei LinearPattern; Schema-Dekorator ergaenzte Einheit/Beschreibung nicht
  fuer Parameter mit Grenzen.
- **Neu (additiv):** `partdesign_draft` `plane_selection`; `edit_feature` Parameter `value`
  (Thickness); Ergebnisfelder `diameter`/`depth`/`depth_type`/`cut_type`/`thread` (Hole) und
  `originals`/`occurrences` (Muster); Schema-Grenzen (`gt=0`, `ge=2`, `le=100`) mit Einheit;
  Ursachen in Fehlermeldungen ("radius ... may be too large"); Capabilities-Felder.
- **Tests:** neues MCP-Gate `tests/mcp_smoke.py --stage12b-partdesign-b-only` (je Lauf 7018 Aufrufe,
  216 Negativfaelle, 41 Bodies, analytische Orakel, Undo/Redo je Mutation, FCStd-Reopen +
  zweite Aenderung); vier neue native Tests `test_stage12b_partdesign_*`, drei Alttests angepasst.
  Ergebnis: Host 55/55, nativ 71/71, `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x,
  `--stage12b-partdesign-a-only` 2x, `--stage12b-partdesign-b-only` 2x (je 7018 Aufrufe).
- **Doku:** CONTRACTS "12b-2b", COVERAGE I23-I26/N11-N13, ACCEPTANCE, README-Checkliste,
  AGENTS-Kurzstatus, memory.
## 2026-11-11 - Stufe 12b-2a PartDesign Datum/Extrusion/Rotation/Loft/Pipe (Tag `stage-12b2a-2026-11-11`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4.

- **Behoben:** `partdesign_datum` mit Support: Achse auf Zylinderflaeche/Gerade und Punkt auf
  Vertex meldeten Erfolg, waren nativ aber ungueltig (falsche MapModes). Jetzt `TwoPointLine`,
  `AxisOfCurvature` an einer Kreisrandkante (auch Teilzylinder) bzw. `Vertex`; nicht
  berechenbare Datums werden abgelehnt.
- **Behoben:** Pocket, Groove und Subtractive Loft erzeugten ohne Basis-Solid Material;
  Revolution um Achse N lieferte ein Volumen-0-Solid als Erfolg; `transformed` an Pfaden mit
  Knick fegte still nur das erste Segment; doppelte `path_edges` ergaben Volumen ~0;
  `angle + second_angle > 360` ergab ein falsches Teilvolumen.
- **Behoben:** `measure` liefert `center_of_mass` auch fuer generische Shapes (z. B. Pocket).
- **Geaendert (Migration, Ablehnung bisher akzeptierter Eingaben):** Subtraktive Features
  ohne Basis-Solid; Winkelsumme > 360; `axis_name` aus fremdem Body; Loft `closed` mit
  2 Profilen sowie `closed`+`ruled`; Pocket `through_all` mit abweichendem `end_condition`;
  `second_length` ohne `two_lengths`; `transformed` bei Knick; doppelte `path_edges`; Profile
  ausserhalb eines PartDesign Bodys oder Nicht-Skizzen. Achse `N` bleibt formal, scheitert an
  der neuen Werkzeugvolumenpruefung. Details: CONTRACTS "12b-2a".
- **Neu (additiv):** `partdesign_datum` meldet `attachment` (map_mode, subelements);
  `path_edges` nimmt revisionsgepruefte Kantenauswahlen; klarere Fehlermeldungen
  ("produced invalid BRep geometry", up_to_face-Ziel muss Flaeche sein, Datum-Support-Dokument).
- **Tests:** neues MCP-Gate `tests/mcp_smoke.py --stage12b-partdesign-a-only` (zweimal je
  3259 Aufrufe, 70 Negativfaelle, 51 Bodies, Undo/Redo je Mutation, FCStd-Reopen + zweite
  Aenderung); vier native Tests `test_stage12b_partdesign_*`, Stufe-6-Datumtest korrigiert.
  Ergebnis: Host 55/55, nativ 67/67, `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x,
  12b-2a-Gate 2x bestanden.
- **Doku:** CONTRACTS "12b-2a", COVERAGE I19-I22/N10-N11, ACCEPTANCE, README-Checkliste,
  AGENTS-Kurzstatus, memory.

## 2026-11-11 - Stufe 12b-1 Sketcher, W1, W2 (Tag `stage-12b1-2026-11-11`)

194 Tools, Bridge 0.11.0, Paket 0.1.0 (unveraendert). Referenzlaufzeit FreeCAD 1.1.4.

### 12b-1 Sketcher-Einzelvarianten-Audit (2026-11-11)

- **Neu:** `sketch_info` liefert zusaetzlich `point` (Punktgeometrie), `parameter_range`
  (Boegen, rad), `major_radius`/`minor_radius`/`major_axis` (Ellipse), `degree`/`poles`/
  `periodic` (B-Spline), `external_geometries` (Index -3.., Typ, Koordinaten) und
  `attachment.placement`.
- **Geaendert (Migration):** `conflicting/redundant/partially_redundant_constraint_indices`
  sind jetzt 0-basiert wie alle anderen Constraint-Indizes (vorher FreeCAD-1-basiert).
- **Geaendert:** Alle Sketch-Erzeuger, Constraints und Bearbeitungen validieren Werte,
  Geometrietypen und Punktpositionen **vor** der Mutation und melden die Ursache
  (vorher teils stilles Annehmen oder Rollback mit "solver status -5"). Neu abgelehnt:
  Kreis/Bogen r<=0, Bogen-Sweep ausserhalb (0, 2*pi) bzw. umgekehrte Winkel, Ellipse
  minor>=major, Punkt-Punkt-Abstand <=0, Tangent mit nur einem point_idx, Wert setzen auf
  Referenz-Constraints, `driving` fuer Nicht-Mass-Constraints, Equal fuer Ellipsenpaare.
- **Geaendert:** `sketch_trim` verlangt einen Pick-Punkt auf der Kurve (<=0,001 mm);
  `sketch_extend` interpretiert das Inkrement auch bei Boegen als Laenge in mm.
- **Geaendert (dokumentiert, keine Migration):** `create_sketch` XZ/YZ-Orientierung bleibt
  (XZ: lokal y=-Z, Normale +Y; YZ: lokal x=-Z, y=+Y, Normale +X).
- **Behoben:** `sketch_set_attachment(support_name=Datum)` wirkte nicht - FreeCAD verwarf
  den Support mit leerer Unterelementliste still.
- **Behoben:** `sketch_info` machte ausgegebene Subelement-Auswahlen ungueltig, weil
  `Sketch.solve()` das Flag `FullyConstrained` schreibt; der Revisionszaehler in
  `geometry_ops` ignoriert dieses Solver-Flag.
- **Behoben:** Externer Index bei mehreren Kanten desselben Quellobjekts falsch; Loeschen
  gueltiger externer Geometrie wurde abgelehnt.
- **Behoben:** Undo/Redo nach `sketch_extend` an Boegen wirkungslos bzw. falsch (natives
  In-place-Aendern); extend/trim/fillet sichern die Geometrie jetzt in der Transaktion.
- **Behoben:** Trim mit Pick-Punkt neben der Kurve fuehrte zu C++-Ausnahme bzw. Absturz.
- **Tests:** neues MCP-Gate `tests/mcp_smoke.py --stage12b-sketcher-only` (zweimal je
  1153 Aufrufe, 82 Negativfaelle, 23 Skizzen, Undo/Redo je Variante, FCStd-Reopen);
  drei native Tests `test_stage12b_sketcher_*`. Ergebnis: Host 55/55, nativ 63/63,
  `--stage12-only` 30/30, 12b-Gate 2x bestanden.
- **Doku:** 12b-Plan (Teilstufen 12b-1..12b-5) in memory; CONTRACTS "12b-1",
  COVERAGE/ACCEPTANCE/README-Checkliste; CHANGELOG eingefuehrt.

### W2 FreeCAD 1.1.4 als Referenzlaufzeit (2026-11-10/11)

- **Geaendert:** Nur FreeCAD 1.1.4 zugesagt, 1.1.1 "frueher geprueft"; Capabilities fuer
  Draft/Mesh/Austausch/STEP-Schema/TechDraw aus `operations.TESTED_PATCH_VERSIONS`
  ("1.1.1", "1.1.4").
- **Neu:** `undo`/`redo` melden additiv `draft_wire_endpoint_repairs`; `capture_view`
  meldet `active_document_before`/`active_document`.
- **Behoben:** Draft-Wire-Endpunkt verschob sich nach Undo/Redo/Rollback (ungeordnete
  Property-Wiederherstellung in `Wire.onChanged`); gezielte Reparatur in `transactions`.
- **Geaendert:** Aktivdokument gilt als GUI-eigener Zustand (keine Fokus-Eingriffe).
- **Tests:** nativ 2x 60/60, `--stage12-only` 30/30 auf frischen 1.1.4-GUIs.

### W1 MCP-SDK abgesichert (2026-11-10)

- **Geaendert:** `pyproject.toml` `mcp[cli]>=1.30.0,<2` (SDK 2.x entfernt FastMCP-Pfad).
- **Tests:** 194 Schemas identisch zu 1.27.1, Host 55/55, `--stage12-only` 30/30.

## 2026-10-10 - Stufe 12a (Commit `f1ca258`)

- **Geaendert:** Normalmodus ohne freie Codeausfuehrung (`raw_python_disabled`,
  `rpc_not_allowed`); Entwickler-Opt-in nur `FREECAD_MCP_ALLOW_RAW_PYTHON=1`.
- **Behoben:** `capture_view` veraenderte Kamera/Aktivierung fremder Dokumente;
  Assembly-Gelenke ohne nativen `ViewProviderJoint` (Fehler nach FCStd-Reopen).
- **Tests:** `--stage12-only` (15 Gates je Durchlauf, zweimal), 113 Normalmodus-
  Negativchecks; Host 55/55, nativ 59/59.

## 2026-10-09 - Stufen 10 und 11 (Commit `c465e93`, Tag `stage-11-2026-10-09`)

- **Neu 10 TechDraw:** `techdraw_list_templates`, `techdraw_create_page`,
  `techdraw_create_view`, `techdraw_set_layout`, `techdraw_update_page`,
  `techdraw_inspect_page`, `techdraw_export_page` (PDF/SVG), `techdraw_create_projection_group`,
  `techdraw_create_section`, `techdraw_create_detail`, `techdraw_create_dimension`
  (length/distance/distance_x/distance_y/diameter/radius/angle), `techdraw_create_annotation`,
  `techdraw_create_leader`, `techdraw_list_geometry` (182 Tools).
- **Neu 11a Draft:** `draft_create_element`, `draft_edit_element` (Linie, Wire, Rechteck,
  Kreis, Bogen, Text, Label), `draft_create_array`, `draft_edit_array` (Ortho/Polar),
  `draft_inspect` (187 Tools).
- **Neu 11b/11c Mesh/Austausch:** `mesh_create`, `mesh_inspect`, `mesh_repair`,
  `mesh_from_shape`, `mesh_to_shape`, `exchange_export`, `exchange_import`
  (STEP AP214/AP242, STL ASCII/binaer, OBJ, DXF, SVG) (194 Tools).

## 2026-10-09 - Versionsaudit FreeCAD 1.1.4 (Commit `762d4dc`, Tag `bridge-v0.11.0`)

- **Neu:** `techdraw_scrub_edges` (168 Tools), Bridge 0.11.0.
- **Geaendert:** Freie Python-Ausfuehrung standardmaessig gesperrt; Repository bereinigt.

## 2026-10-01 - Stufen 8 und 9 (Commit `730aa0f`)

- **Neu 8a Jobs:** `start_batch_job`, `get_job`, `cancel_job`, `list_objects_page`
  (Bridge 0.9.0, 159 Tools); A1-A3-Gesamtworkflows per MCP abgenommen.
- **Neu 9 Assembly:** `assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
  `assembly_create_joint` (fixed/revolute/slider/cylindrical/ball), `assembly_set_joint`,
  `assembly_set_component_pose`, `assembly_inspect`, `assembly_check_collisions`
  (Bridge 0.10.0, 167 Tools).

## 2026-09-29 - Stufen 6 und 7 (Commits `bbf292a`, `3307fff`)

- **Neu 6 PartDesign:** `partdesign_datum`, `partdesign_multi_transform`,
  `partdesign_edit_feature`; Pad/Pocket-Endbedingungen, Revolution/Groove-Achsen und
  zwei Winkel, Pipe-Modi, Hole-Senkungen/Gewindemetadaten, Chamfer zwei Abstaende,
  Thickness/Draft-Optionen (Bridge 0.7.0, 139 Tools).
- **Neu 7 Part:** `part_wire`, `part_face`, `part_shell`, `part_solid`, `part_extrude`,
  `part_revolve`, `part_loft`, `part_sweep`, `part_validate`, `part_section`,
  `part_split`, `part_offset_2d`, `part_offset_shape`, `part_refine`, `part_sew`,
  `part_repair` (Bridge 0.8.0, 155 Tools).

## 2026-09-16/17 - Stufen 1 bis 5 (Commit `2d3d1cf`)

- **Stufe 1:** Abdeckungsmatrix `docs/archive/COVERAGE.md` und Abnahmevertrag `docs/archive/ACCEPTANCE.md`
  (Ausgangsbasis 82 Tools).
- **Neu 2:** `get_capabilities`, `resolve_reference`, `execute_batch`; einheitliche
  `ContractResponse`, Transaktionen, Vorschau (Bridge 0.3.0, 85 Tools).
- **Neu 3:** `inspect_document`, `activate_document`, `recompute_document`,
  `save_document_safe`, `close_document_safe`, `create_container`, `set_container_members`,
  `set_body_tip`, `get_properties`, `set_properties`, `get_expressions`, `set_expression`,
  `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`,
  `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`,
  `delete_objects` (Bridge 0.4.0, 107 Tools).
- **Neu 4:** `list_subelements`, `select_subelement`, `resolve_subelement`,
  `measure_distance`, `measure_angle`, `check_interference`, `highlight_subelements`,
  `get_view_state`, `capture_view` (Bridge 0.5.0, 116 Tools).
- **Neu 5:** `sketch_move_point`, `sketch_set_construction`, `sketch_delete_geometry`,
  `sketch_add_external`, `sketch_delete_external`, `sketch_set_attachment`, `sketch_trim`,
  `sketch_extend`, `sketch_fillet`, `sketch_copy`, `sketch_mirror`,
  `sketch_constrain_length`, `sketch_constrain_distance_x_between`,
  `sketch_constrain_distance_y_between`, `sketch_constrain_angle_to_axis`,
  `sketch_constrain_diameter`, `sketch_constrain_point_on_object`,
  `sketch_set_constraint_value`, `sketch_set_constraint_mode`, `sketch_delete_constraint`
  (Bridge 0.6.0, 136 Tools).

## 2026-05-24 - Erstveroeffentlichung (Commits `0f4293b`..`ab2cfb1`)

- Ausgangsbasis: MCP-Tools fuer Dokumente, Sketcher, PartDesign, Part, Ansicht/Export und
  `execute_python`, FreeCAD-Addon-Bridge per XML-RPC, README mit Installation und
  Copilot-Einrichtung (im Audit vom 2026-09-15 mit 82 Tools inventarisiert).
