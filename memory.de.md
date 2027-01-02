# Projektgedaechtnis: FreeCAD MCP

[English](memory.md) | **Deutsch**

Zuletzt aktualisiert: 2026-11-22 (Release 1.1.2 vorbereitet, Linux getestet; W4 offen).
Plan und Arbeitsregeln: [AGENTS.md](AGENTS.de.md). Bisheriger Audit: [docs/archive/AUDIT.md](docs/archive/AUDIT.md).

## Demos 09-20 und dabei gefundene Werkzeugfehler (2027-01-02)

Demos 09-20 von einer zweiten Session geschrieben, jede auf FreeCAD 1.1.4 (Windows) gelaufen. Offene Werkzeugfehler
laut dieser Session (noch nicht nachgestellt oder behoben):
1. `steel_gusset` wendet die Transformation doppelt an (kein Knotenblech in Demo 13).
2. `timber_list` kuerzt "Wall plate" zu "Wall" und uebernimmt bei zusammengefassten Zeilen Namen wie "Rafter 4 left".
3. `laser_engrave` setzt die Gravur an den Ursprung (fehlt in Demo 19).
4. `laser_tabs` geht bei parametrischen Objekten verloren (Trennwand mit Laschen fehlt in Demo 19).
5. `roof_covering_create` bricht mit "Null shape" ab, wenn Gaube und Dachfenster auf derselben Dachseite liegen.
Naechster Schritt: nachstellen und beheben, dann Demo 13 und 19 ergaenzen; Linux-Lauf, Release-Pruefung.

## Dachausbauten, gewendelte Treppen, Fraes-Bruecke (2027-01-02): umgesetzt und gepusht, nicht veroeffentlicht

Neu: `roof_ops.py` (Sattel, Pult, Walm, Krueppelwalm, Mansarde, Flachdach; Kehlbalken; Dachfenster; Gauben; Dachaufbau),
`stair_create`, Lamello und Lochabstandspruefung, Teilen mit Schwalbenschwanz, `crank_inline_create`, `mill_ops.py`
(`wood_milling_create`). 370 Tools mit allen Opt-in-Sets, Standard 233. Behoben: `bim_ops.create_wall` baut im
angefragten Dokument. Geprueft: 228 Hosttests OK (2 uebersprungen); `tests/live_machine_parts.py` alle Schritte auf
FreeCAD 26.3.0 und die Schritte engine, woodwork, carpentry, printing auf 1.1.4; `tests/live_bim.py` auf 1.1.4;
Ueberschneidungsproben ohne Oberflaeche fuer alle Dachformen, Treppenvarianten und Reihenmotoren mit 2 bis 8 Zylindern.
Der Fraesauftrag besteht `cam_check` und gibt GRBL-G-Code aus; keine Maschine, keine Simulation. Ruff 0.17.8 vor dem Push sauber. Offen: Linux-Lauf,
Release-Pruefung, Demos zu den neuen Werkzeugen.

## Toolsets fuer Maschinenelemente und Werkstatt (2027-01-02): umgesetzt und gepusht, nicht veroeffentlicht

Opt-in `drivetrain`, `springs`, `valve`, `emotor`, `engine`, `woodwork`, `carpentry`, `steelwork`, `printing`, `laser`
(docs/WORKSHOP.de.md; Standard 233, 364 mit allen Opt-in-Sets). Muster: `<x>_math.py`, `<x>_ops.py`, `tools/<x>.py`;
Werkzeug-Namensanfaenge, die vom Toolset-Namen abweichen, muessen in `schema.PREFIX_TOOLSETS` stehen, sonst sind sie
standardmaessig sichtbar. Geprueft: 228 Hosttests OK (2 uebersprungen); `tests/live_drivetrain.py` und
`tests/live_machine_parts.py` gruen unter Windows, FreeCAD 1.1.4 und 26.3.0; Wellendurchbiegung Formel 0,0231 mm gegen
CalculiX 0,0260 mm (Schub fehlt in der Formel). API-Snapshots erneuert. Auftrag: alles umsetzen, zwischendurch committen;
Push und Release nicht beauftragt. Demos ab 09 schreibt eine eigene Session (noch nicht committet unter `demos/`). Offen:
Linux-Lauf, voller Release-Check; vom Nutzer angefragt: weitere Dachformen und Dachausbauten (Gauben, Dachfenster,
Kehlbalken) - nicht begonnen.

## Zahnrad-Toolset (2027-01-02): umgesetzt und gepusht, nicht veröffentlicht

Opt-in `gear` (7 Werkzeuge): `gear_math.py` (reine Berechnung, `tests/test_gear_math.py`), `gear_ops.py`,
`tools/gears.py`, Gate `tests/live_gears.py` (Windows, 1.1.4 und 26.3.0 grün; Hosttests 221 OK; Bild geprüft). Auftrag des Nutzers: "Setze alles um
und committe zwischendurch"; Push und Release nicht beauftragt. Offen: Linux-Lauf, voller Release-Check, Kegel- und
Schneckenräder, Baugruppengelenke werden von Hand angelegt (Skill `gears`), `gear_check` bei Schrägrädern dauert
Dutzende Sekunden.

## Demo 8 Getriebe (2027-01-01): umgesetzt und committet

`demos/08_two_speed_gearbox` und eine Tabellenzeile in `demos/README*.md`; mit Tag v2.10.0 unter Windows, FreeCAD 1.1.4
geprueft (siehe CHANGELOG). Offen: Modellvereinfachungen stehen in der Demo-README.

## Release 2.10.1 (2027-01-01): veroeffentlicht

Windows 86/1 (FEM-Netztest ueberschrieb das alte Modul; behoben in 7fecf1c, FEM-Tests gruen wiederholt), Linux 85/2,
Stage 12 ueberall 66/66. Linux 26.3.0: `live_agents_locks`/`_token` rot, weil die FreeCAD-Instanz etwa 25 s nach dem Start
abstuerzt (Exit -11). Mit Addon: 1 von 3 Starts (2.10.1), 2 von 3 (2.10.0); ohne Addon 0 von 3. Keine Regression; Ursache
unbekannt. Der Benutzer hat die Veroeffentlichung mit dem Absturz als bekannter Grenze freigegeben. Tag v2.10.1 auf d489098;
PyPI, MCP-Registry und Release-Dateien nachgeprueft. Naechster Einstieg nur auf Auftrag: Absturz suchen (gdb).

## Release 2.9.0 (2026-12-31): veroeffentlicht

Windows und Linux/WSL2, 1.1.4 und 26.3.0, zwei Stage-12-Durchgaenge; Ergebnisse in `docs/releases/RELEASE_2.9.0.md`. Einzeln
wiederholt: `stagea2_locks` (Windows 1.1.4; Linux 26.3.0), `stagea3_token` (Linux 26.3.0). Bei Wiederholung offen
untersuchen, warum eine als bereit gemeldete Instanz unter Linux keine Verbindung annahm. Benutzerfreigabe zur
Veroeffentlichung: "wenn alles gruen ist". Tag v2.9.0 auf 678f607; PyPI, MCP-Registry und Release-Dateien
nachgeprueft. Naechster Einstieg nur auf Auftrag: Plan fuer Flaechen und Blech (unten).

## Release 2.10.0 (2027-01-01)

Release-Check 1.1.4/26.3.0: Windows 87/0 (Ruff uebersprungen, in GitHub gruen), Linux 86/1: `stagea3_token` 26.3.0, danach
8/8. Offen: warum unter Linux eine als bereit gemeldete Instanz die erste Verbindung ablehnt (auch bei 2.9.0). Naechster
Schritt laut Benutzer: Wartbarkeit und Dokumentation. Zurueckgestellt: Normblatt-Abgleich, echte Linux/macOS-Rechner.

## Wartbarkeit Schritte 1-5 (2027-01-01): umgesetzt, nicht veroeffentlicht

Verbindungsgrund in Fehlern; `tests/freecad_instance.py`; Live-Pruefungen heissen `tests/live_*.py` (Zuordnung in
`tests/README.md`); Doku in `docs/README.md` sortiert, Release-Notizen in `docs/releases/`; README gekuerzt;
`docs/TOOLS.md` wird erzeugt (`scripts/generate_tool_docs.py`). Geprueft: 209 Hosttests, ausgewaehlte Live-Pruefungen
auf 1.1.4, Schnelltest auf beiden Versionen. Nicht gelaufen: alle 40 Gates nach dem Umbenennen, Linux. Offen aus dem
Plan: Schritt 6 (grosse Module teilen), Schritt 7 (Linux-Schnelltest auf GitHub); beides nur auf Auftrag.

### Linux-Fehler `stagea3_token` untersucht (2027-01-01): Ursache nicht belegt

`stagea2_locks` + `stagea3_token` achtmal im Wechsel auf WSL/26.3.0: 0 Fehler, 32/32 Serverstarts erfolgreich. Der
Fehllauf dauerte 93 s statt 41 s: vermutlich Zeitueberschreitung beim ersten `ping` statt Ablehnung (Schluss, nicht
belegt; `connect()` verschluckt den Grund). Testschwaeche laut Code: `start_bridge.FCMacro` meldet auch dann bereit,
wenn der Server nicht starten konnte. Naechster Schritt nur auf Auftrag: Grund melden, bereit erst nach `ping`.

## Plan fuer 2.10.0: grosse Erweiterung (Benutzerauftrag 2027-01-01, umgesetzt und als 2.10.0 veroeffentlicht)

Alle Vorschlaege umsetzen; danach Wartbarkeit und Dokumentation, erst dann Release 2.10.0 (nur auf Auftrag).
1. Zeichnungspruefung: fehlende Bohrungs-/Featurepositionen, doppelte/ueberbestimmte Masse, Langloecher, Fasen, Winkel,
   ueberlappende Masstexte, Gewindeangaben; Heuristiken als solche kennzeichnen.
2. GD&T: Toleranzrahmen folgt der Ansicht, Oberflaechenzeichen, Materialbedingungen, Bezugspruefung.
3. Bewegung mit dem FreeCAD-Loeser (Kurbeltrieb, Viergelenk), kleinster Abstand und Bahnkurve; Machbarkeit zuerst.
4. Flaechenfarben bleiben bei neuem Feature erhalten.
5. Laufenden Aufruf abbrechen; Machbarkeit zuerst.
6. Skills (10): Zeichnung pruefen, Tolerieren, Schweissbaugruppe, Montageanleitung, Bewegungsstudie, Laserteile/DXF,
   fraesgerecht Konstruieren, Schraubverbindungen, Uebergabe an den Fertiger, Nachbau aus Scan/Foto.
Zurueckgestellt (Benutzer 2027-01-01): Normteile gegen Normblaetter (keine Normtabellen vorhanden, Benutzer schaut,
was moeglich ist); Test auf echtem Linux und macOS (keine Geraete).
Danach: Wartbarkeit und Dokumentation.

## Flaechen und Blech (Benutzerauftrag 2026-12-31, umgesetzt am 2027-01-01, noch nicht veroeffentlicht)

Alle am 2026-12-31 genannten Luecken aufgenommen. Umsetzung nur auf Auftrag. Reihenfolge ist ein Vorschlag:
1. Trim: bei mehrteiligen Flaechen alle zusammenhaengenden Stuecke behalten (laut Code bleibt nur eine Teilflaeche,
   zuerst mit einem Test nachstellen).
2. Trim mit projizierter Skizze/Kurve (Richtung waehlbar).
3. Gegenseitiges Trimmen zweier Flaechen mit Vernaehen.
4. Tangentiale Fuellflaeche nicht mehr nur als feste Kopie (`part_regenerate`).
5. Blend an geschlossenen Kanten (z.B. runder Zapfen auf Platte); Stand der Grenze (aus 2.7.0) zuerst pruefen.
6. Blend bei rechtwinkligem Uebergang; Erfolg mit dem CAD-Kern unsicher.
7. Editierbarer Text auf Freiformflaechen (bisher zurueckgestellt); Machbarkeit zuerst pruefen.
8. Blech: Pressenkollision zur Biegereihenfolge (Reihenfolge selbst gibt es seit 2.8.0 als Faustregel).
Nicht aufnehmbar: G3 und hoeher lehnt der CAD-Kern ab.

Ergebnis: Punkte 1-6 und 8 umgesetzt, 7 ueber `part_regenerate` statt nativ aenderbar; Grenzen im CHANGELOG.
Geprueft (Windows): Host 204 (2 uebersprungen), nativ 155/155 und Smoke 9/9 auf 1.1.4 und 26.3.0, neue Gates
`stagef_shaping`, `stagef_freeform_text`, `stagef_press` auf beiden (Agentenlaeufe bzw. Schlusslauf),
`stagef_surfaces`/`stagef_options`/`stagef_text`/`stagef_sheetmetal` auf den betroffenen Versionen.
Nicht gelaufen: Linux, Stage 12, Sichtkontrolle der Bilder.

## Text/Gravur, Freiform, Flaechenwerkzeuge und Skill-Luecken (2026-12-31, committet und auf main gepusht, noch nicht veroeffentlicht)

Umgesetzt wie im CHANGELOG-Eintrag (233 Standard-Tools, 19 Skills). Gesamtlauf `release_check.py --passes 1`:
- Windows 1.1.4 und 26.3.0: Host 204 (2 uebersprungen), nativ 155/155, alle Gates, Smoke 9/9; Stage 12 je 33/33.
  Zwei Fehlschlaege auf 1.1.4 waren Testfehler (gemeinsames Testprofil in Stage 12, alte Werkzeugzahl im BOM-Gate),
  korrigiert und einzeln wiederholt.
- Linux/WSL2 (nur Gates und Smoke, 1.1.4 und 26.3.0): 67 bestanden. `stagef_cam_sim` 1.1.4 lief in die 30-s-Frist
  (auch mit dem letzten Commit); `cam_ops.create_operation/edit_operation` jetzt in `LONG_CALLS`, Gate danach auf beiden
  Linux-Runtimes einzeln gruen.
Nicht gelaufen: stage12c (braucht Umgebung mit mcp 1.30.0), native Suite unter Linux, zweiter Stage-12-Durchgang, ruff
lokal (prueft CI). Text nicht geprueft bei Handaenderungen in der GUI und in Zwischenstaenden von Parameterstudien.
Naechster Einstieg: Release nur auf Auftrag (dann mit zwei Stage-12-Durchgaengen).

## Luecken aus dem Skill-Durchlauf (2026-12-31, im Eintrag oben enthalten)

Sieben Punkte behoben (CHANGELOG), Gate `tests/stagef_bugfixes.py` auf 1.1.4 und 26.3.0. Offen: ein laufender GUI-Aufruf ist
nicht abbrechbar (weitere Aufrufe warten; die langen Blockaden kamen von ueberlappenden Zaehnen, je Schritt sehr teuer);
Flaechenfarben gehen bei neuem Feature verloren (nur Objektfarbe bleibt); Poses/Antriebe halten Grenzen nicht ein (nur Meldung).

## Skills und Parametrik (2026-12-31, committet und auf main gepusht, noch nicht veroeffentlicht)

Umgesetzt wie im CHANGELOG-Eintrag (`get_skill`, `manage_configurations`, `manage_parameters`, Ausdruecke beim Erzeugen;
232 Standard-Tools). Gates `stagef_parameters`, `stagef_expressions`, `stagef_options` auf 1.1.4 und 26.3.0, Host-Tests 204, Stage-12-PartDesign/Draft/Mesh 7/7 (1.1.4). Nicht geprueft: Linux, Headless;
neue Werkzeuge unter Dokumentsperren/Freigabedialog; Skills nicht als Ablauf in FreeCAD
durchgespielt (Zahnrad-Aufbau und Phasenregel nur rechnerisch; 3D-Druck-Masse sind Erfahrungswerte); echte Excel-XLSX;
die neuen Werkzeuge sind keine `execute_batch`-Schritte. Gesamtlauf offen. Commit/Push/Release nur auf Auftrag.

## Biegeradien, Normteile (L6), Punktwolke, Gerber, MJCF (2026-12-31, committet und auf main gepusht, noch nicht veroeffentlicht)

Umgesetzt wie im CHANGELOG-Eintrag. Geprueft auf FreeCAD 1.1.4 (Windows): Host-Tests 203 OK (2 uebersprungen), Gates
`stagef_options`, `stagef_sheetmetal` (mit Workbench), `stagef_assembly_motion`, Stage 12 `mesh_exchange` und `draft`;
API-Snapshots 1.1.4/26.3.0 neu. Nicht geprueft: die neuen Funktionen auf 26.3.0 und Linux, Gesamtlauf; Gerber nicht in
einem Leiterplattenprogramm, MJCF nicht in MuJoCo geoeffnet. `from_solid` hat weiter einen Radius. Naechster Einstieg:
Commit/Push und Release nur auf Auftrag; dann L1.

## Release 2.8.0 veroeffentlicht (2026-12-30)

Tag v2.8.0 auf 4667e68; PyPI, MCP-Registry und Release-Dateien nachgeprueft. Naechster Einstieg: nur auf Auftrag
(L1, L6, L9, L10, Docker, Punktwolke; Biegeradien je Biegung beim Formblech-Erzeugen).

## Release 2.8.0 (2026-12-30)

Umgesetzt: L2-L5, L7, L8, L11, L12, L13 (USD, Rhino). Offen: L1 (zurueckgestellt), L6, L9, L10, Docker, Punktwolke.
Gesamtlauf Windows und Linux wie in docs/releases/RELEASE_2.8.0.md; Mausgate nicht wiederholt. Release folgt auf den Commit
dieses Eintrags.

## Lueckenplan 2.8.0 (Benutzerauftrag 2026-12-30)

- Umsetzen: L2 Haerten, L3 Zeichnungspruefung, L4 neu erzeugen, L5 Biegereihenfolge, L7 Tool-Suche messen, L8 Freiform,
  L12 FEM-Kontakt, L11 Abtragssimulation (Hoehenfeld), aus L13 nur USD und Rhino. L1 zurueckgestellt.
- Je Punkt nur noetige Tests, Commit, Push; Tabelle/Plan in docs/Vergleich_MCP_2026-12-30.md (lokal) abhaken. Am Ende
  vollstaendiger Lauf, dann Release vorbereiten und veroeffentlichen. Mehrere Agenten erlaubt.

## Plan vor Release 2.7.0 (Benutzerauftrag 2026-12-29)

- Je Block: nur noetige Tests auf 1.1.4 und 26.3.0, Commit und Push. Kein Release ohne neuen Auftrag. Gruendlichkeit vor Tempo.
- A (Maengel): Platzhalter im Schriftfeld; Abmasse zu klein; Einzelheit ohne Schraffur; FEM Spannung je Teil und lokale
  Netzverfeinerung; Helix Richtung/Aufmass; `stale_selection`/`geometry_not_ready` erst nachstellen.
- B (Grenzen): gekoppelte Teile drehen mit; Werkzeug "neu erzeugen" fuer Text, getrimmte Flaechen, Rahmen; Tool-Suche ohne KI messen.
- C (Extras): Normteile aus eigenen Masstabellen (nur offene, bekannte Masse; keine fremden Dateien); Schweissnaehte als Koerper
  mit Nahtliste; Freiform (Uebergangsflaechen G1/G2, Untrim).
- Naechstes Release danach: Biegereihenfolge/-radien. Nur auf Anfrage: weitere Formate, Docker. Hinten: CAM-Abtragsimulation,
  FEM-Kontakt. Rendering entfaellt (glTF-Export fuer Blender vorhanden).

## Release 2.7.0 veroeffentlicht (2026-12-30)

- GitHub `v2.7.0` (3f81e85), PyPI und MCP-Registry geprueft. Naechster Einstieg nur auf Auftrag: Biegereihenfolge/-radien.

## Abschlusspruefung Release 2.7.0 (2026-12-30)

- 6ac58e1: Windows 56/56, Linux 55 gruen + 1 uebersprungen (ruff), je 1.1.4/26.3.0, echtes Blech-Gate viermal gruen;
  `freecad-smoke` (GitHub, Lauf 52712499818) gruen. Naechster Schritt: Tag, GitHub-Release, PyPI, Registry (beauftragt).

## Normteilmasse abgeglichen (2026-12-30)

- Gegen oeffentliche Tabellen (nicht die Normen) geprueft, alle passen; Senkschrauben-Sechskanttiefe korrigiert.
  Quellen und Luecken in CHANGELOG. Naechster Einstieg: Release 2.7.0 nur auf Auftrag.

## Gesamtlauf nach Block A-C (2026-12-30)

- Windows 56/56 (1.1.4, 26.3.0). Linux 53 gruen, 2 auf 26.3.0 (`stagea2_locks`, `stagea3_token`, "Connection refused")
  bei Wiederholung 2x gruen, Ursache offen. Ruff unter Linux nicht installiert.
- Echtes Blech-Gate (SHEETMETAL_DIR) gruen auf allen vier Kombinationen; dabei Zeitlimit-Fehler gefunden und behoben
  (sheetmetal_* jetzt 600 s). Windows+26.3.0: Hat/Box rund 30 s im Add-on, Gate 18 min.
- Naechster Einstieg: Release 2.7.0 nur auf Auftrag. Vormerken: Biegeradien/Reihenfolge; Normmasse gegen Normblaetter
  pruefen; `blend` nur an ebenen Flaechen geprueft.

## Block C erledigt (2026-12-30)

- `part_standard` (`standard_ops.py`, eigene Nennmass-Tabellen), `part_weld` (`weld_ops.py`), `part_surface` blend/untrim/G2.
  Default 229 Tools. G2 braucht fuenftgradige Seitenkurven mit der Flaechenkruemmung, sonst lehnt 26.3 knapp ab.
- Naechster Einstieg: Gesamtlauf Windows und Linux, Bericht. Kein Release ohne Auftrag.

## Block B erledigt (2026-12-30)

- `part_regenerate` (`recipes.py`, Rezept in `MCPRecipe`), Mitbewegung gekoppelter Teile in der Bewegungspruefung,
  bessere `find_tools`-Treffer (`scripts/measure_tool_search.py`, `tests/test_tool_search.py`). Default 227 Tools.
- Naechster Einstieg: Block C (Normteile aus eigenen Tabellen, Schweissnaehte mit Nahtliste, Freiform G1/G2 und Untrim).

## Block A erledigt (2026-12-30)

- Umgesetzt: Schriftfeld, einzeilige Abmasse, Schraffur der Einzelheit, sichtbare Mittellinien, FEM `refine` und `parts`,
  Helix `direction`, `allowance_mm` (profile/helix), Auswahlen bleiben nach abgelehnten Aufrufen gueltig, klarere Meldungen.
- Befunde: 1.1.4 zeichnet kosmetische Linien mit `LineNumber` (kein Setter; Umschreiben vergibt neue Tags); 26.3 nennt die
  Netzverfeinerungen `MeshRefinementList`; Helix 1.1 addiert das Aufmass auch auf den Innenradius.
- Nachweis: siehe CHANGELOG 2026-12-29 (Block A). Offen: Linux und Stage 12 im Gesamtlauf.
- Naechster Einstieg: Block B.

## Gesamtlauf auf Stand b9acc4a (2026-12-29)

- Release-Check `--passes 2` mit 1.1.4 und 26.3.0: Windows 55 PASS; Linux/WSL2 54 PASS, `stagea3_token` 26.3.0 nur im Gesamtlauf
  rot (Errno 111, bekannt wackelig unter WSL), zweimal einzeln gruen. Ruff (CI-Ordner) sauber. Das schliesst die "nicht gelaufen"
  Punkte zu Passungen/Demo 7 (native Suite, Stage 12, Linux, Ruff).
- Kein Release: PyPI bleibt 2.6.0 ohne die Aenderungen seit 21b24e9.

## Passungen und Demo 7 Zykloidgetriebe (2026-12-29)

- Umgesetzt laut CHANGELOG. Zweimal unabhaengig gegengelesen (nur Unterlagen); gefundene Montagefehler behoben. Die Kollisionspruefung sah
  nur die Endlage, deshalb prueft die Demo auch die Montagewege (`assembly.py`, `blocked_ways`).
- Letzte Laeufe: `run.py` komplett Exit 0 (Motor 9/47/200 Grad ohne Ueberschneidung, 10 Montageschritte frei); CAM Platte/Ring/Scheibe
  ohne Befund; Flansch-FEM Betrieb 0,0212 mm / 118 MPa, Huellfall 0,0266 mm / 159 MPa (keine Festigkeitsfreigabe).
- Tests: siehe CHANGELOG. Auf dem Endstand 1.1.4 und 26.3.0 je 24 native Tests und vier Gates PASS.
- Maengel im Server (offen): `cam_create_operation(kind="helix", direction)` wirkt nicht (nur StartSide); kein Aufmassfeld fuer
  Profil/Helix; Helix mit OffsetExtra fehlerhaft (FreeCAD); `fem_get_results` ohne Spannung je Teil, `fem_create_mesh` ohne
  lokale Verfeinerung; Einzelheit ohne Schraffur; Abmasse sehr klein gedruckt; vereinzelt `stale_selection`/`geometry_not_ready`.
- Mit committet, aber schon vor Demo 7 entstanden: parametrischer Lochkreis (`assist_ops.py`, `partdesign.py`), freie Lage der
  Durchmessermasse und Blattrand-Warnung (`techdraw_ops.py`, `techdraw.py`). `docs/Analyse_*` nie committen.
- Lochkreis mit Variablen: nativer Test und `stagef_options` PASS auf 1.1.4 und 26.3.0. Nach einem zurueckgerollten Aufruf sind
  Flaechenauswahlen veraltet (`stale_selection`): neu abfragen.
- Naechster Einstieg: Push nur auf Auftrag; vor einem Release Release-Check und `freecad-smoke` (neue Tool-Optionen).

## Demos, Vergleichslauf, Registry (2026-12-29)

- Demo 5 (Bewegung) und 6 (Schritte) auf 1.1.4 gelaufen; GIF in Demo 6 nur mit Pillow (FreeCADs Python hat es, die venv nicht).
- Registry: 2.6.0 seit 2026-12-29 gelistet (`io.github.JakobThiessen/freecad-mcp-server`, a105f32); kuenftig nach jedem PyPI-Upload automatisch.
- Vergleich mit SolidCraft (lokal in der Analysedatei). Offene Maengel: Projektionsgruppe legt Ansicht ausserhalb des Blatts ohne
  Warnung an; Lochkreis inzwischen parametrisch (Test vom 2026-12-29); Lage der Durchmessermasse.

## Release 2.6.0 (2026-12-29, veroeffentlicht)

- GitHub-Release v2.6.0 (4602656) und PyPI 2.6.0; der Release-Ausloeser von `publish.yml` funktioniert.
- Release-Dateien aus dem Workflow-Artefakt `dist` anhaengen (gleiche Bytes wie PyPI).
- Release-Check `--passes 2`: Windows und Linux/WSL2 je 55 PASS, 0 FAIL, 1 SKIP (Ruff, separat gruen).

## PyPI (2026-12-29)

- 2.5.0 ist auf PyPI (Trusted Publishing, `publish.yml`, Environment `pypi`); kuenftige GitHub-Releases laden automatisch hoch.
  Ein veroeffentlichtes Release ist damit sofort auch auf PyPI: Release weiterhin nur auf Benutzerauftrag.

## Stufen A, B, C aus dem Vergleich (2026-12-29, committet und gepusht)

- Umgesetzt laut CHANGELOG; Plan in `docs/Analyse_Plan_Ausbau_2026-12-28.md` Abschnitt 9/10 (lokal, nie committen).
  Gelenkgrenzen und verdeckte Kanten/Schriftfeld gab es schon; Chat im CAD gestrichen; Freiform/Rendering nur Vorschlag.
- Befunde: natives Surface::Filling kann nicht tangential (OCC `BRepOffsetAPI.MakeFilling` genutzt); Fuehrungslinien-
  WayPoints zaehlen Y nach unten; DrawWeldSymbol liess die Seitenpruefung alle Folgeaufrufe ablehnen (behoben).
- Gesamtlauf Windows 1.1.4 (`--passes 1`): 26 PASS, Stage12 zuerst wegen veralteter Testerwartung (Bemassung mit 3 Auswahlen)
  rot. Danach Stage12 16/33: frisch angelegte Testordner unter %TEMP% verschwanden mitten im Lauf (Ursache unbekannt, C:
  nur 14 GB frei). Nachlauf der 17 fehlenden Teiltests 17/17; kein einzelner Lauf mit 33/33.
- 26.3.0: `stagef_options`, `stagef_assembly_motion`, `stage13e_cam_reference` PASS. Linux/WSL nicht geprueft.
- Offen: Freiform/Rendering nur auf Auftrag.

## Ausbauplan P3-P7 und Release 2.5.0 (2026-12-29)

- Umgesetzt und gepusht: P4, P3, P5, P6, P7 (Teil: `cam_gcode.py`, `bim_ifc.py`), Version 2.5.0, `docs/releases/RELEASE_2.5.0.md` (CHANGELOG).
- Nicht umgesetzt: Punkt 20 (Tools zusammenfassen, Trefferquote nicht messbar), Punkt 29 (Blech, nur bei Bedarf), 27c/32/33.
- Befunde: Kopplungsgelenke fuehren beim statischen Loesen das zweite Teil nicht mit; Addon-Proben mit `-M` laden zusaetzlich das
  installierte Addon des Benutzers (Mod-Ordner).
- Gesamtlauf (Release-Stand): Windows 52 PASS + `stage12c` einzeln auf beiden Versionen; Linux/WSL2 50 PASS, 3 Gates (26.3.0:
  a2_locks, a3_token, sheetmetal) erst im Einzellauf gruen (Verbindung abgelehnt / 30-s-Timeout). Stage12 je 66/66, nativ 152.
- Alte SDK-Umgebung fuer `stage12c`: WSL `~/venv-old`; Windows nur eine venv im Temp-Ordner einer alten Sitzung (kann verschwinden).
- Maus-Gate `stagec7d_mouse` PASS (Windows 1.1.4, 2026-12-29, Klicks per Computer-Use; Hintergrundklick geht bei Qt-Dialogen nicht,
  Vollbildsteuerung noetig; `FREECAD_TEST_VISIBLE=1`).
- Release 2.5.0 am 2026-12-29 auf Auftrag veroeffentlicht (Tag v2.5.0, GitHub-Release); PyPI laedt der Benutzer hoch.
  Offen: Punkte 20, 29, Rest von P7.

## Ausbauplan P1/P2 (2026-12-29)

- P1 und P2 umgesetzt (CHANGELOG). Neues Gate `tests/stagef_batch_check.py` (in release_check).
- Lehre: Testausgaben nicht kuerzen; P1 wurde mit roten Host-Tests gepusht, in P2 behoben.

## Ausbauplan P0 (2026-12-29)

- Benutzerauftrag: Ausbauplan P0..P7 (ohne HTTP, FEM-Kontakt, CAM-Abtragsimulation), je Paket pushen, am Ende Gesamtlauf und Release vorbereiten.
- P0: unbekannte Argumente abgelehnt, `set_placement` behaelt Werte, 600 s fuer FEM-Ergebnisaufrufe, Fliesskurve instationaer abgelehnt.
- Geprueft: Host 195 OK, `stagef_fem_advanced` 1.1.4 Windows. Nativer Test `set_placement` erweitert, laeuft erst im Gesamtlauf.
  Ladezeit grosser FEM-Ergebnisse ohne Last weiterhin nicht gemessen (Limit angehoben statt gemessen).

## FEM Verformung und Waerme (2026-12-28)

- Umgesetzt ohne neue Tools: `nonlinear_geometry`, `analysis_type="thermomech"` mit `temperature`/`heat_flux`/`convection` und thermischem Material.
- 26.3 benennt um: GeometricalNonlinearity ist bool; DistributedHeatFlux statt DFlux; InitialTemperature statt initialTemperature.
- Geprueft: `tests/stagef_fem_thermal.py` 1.1.4 und 26.3.0; Gates 15b/15d beide, 15c 1.1.4; Hosttests 193 OK (2 skip); ruff sauber.
- Offen: Linux, Gesamtlauf; Gate noch nicht in release_check.

## FEM Plastizitaet, instationaer, verklebt (2026-12-28)

- Umgesetzt ohne neue Tools: `yield_curve`, `duration_s`/`time_step_s`, `shape_names`/`parts` (Details docs/FEM.md). Kontakt zurueckgestellt.
- Geprueft: `tests/stagef_fem_advanced.py`, thermal, 15b/15c/15d auf 1.1.4 und 26.3.0 unter Linux/WSL2; advanced auch unter Windows.
- Offen: Gesamtlauf; Kombinationen Plastizitaet+instationaer/verklebt ungeprueft.

## Blech (2026-12-28)

- Benutzer: "SheetMetal ok" (Download fuer Entwicklung/Tests). Klon liegt ausserhalb des Repos (Scratchpad `smdl/SheetMetal`, 0.8.31, e0812b2);
  Gate braucht `SHEETMETAL_DIR`. Benutzer-Mod-Ordner nicht veraendert. Nicht in release_check.py aufgenommen.
- Offen: nur drei Werkzeuge (kein Fold/Sketch-on-Bend/Relief-Optionen, keine k-Faktor-Tabelle).
- Stufe 1 (2026-12-28): Umschlag, Falten an Linie, Gehrung/Freischnitt, Materialtabelle (5 Tools, `all,sheetmetal` = 232); Gate auf beiden Runtimes, Windows und Linux gruen. Stufe 2 umgesetzt (create_shape, from_solid, rip, corner_relief, cutout; `all,sheetmetal` = 238), Gate beide Runtimes, Windows und Linux gruen; offen dort: Abwicklung aufgerissener Teile, Hat/Box, weitere Eckformen. Stufe 3 umgesetzt (add_forming, bend_table; `all,sheetmetal` = 240), Gate beide Runtimes, Windows und Linux gruen; Grenzen 2026-12-28 geprueft (Rundung, offen, Drehung, Zuschnitt), Gates in release_check. Offen: Biegereihenfolge/Pressenkollision. Alle drei Blech-Stufen (Praegungen, Biegetabelle); Tabellenregel mit networkx ungeprueft.
- Linux/WSL2 (2026-12-28): `tests/stagef_sheetmetal.py` mit und ohne Addon auf 1.1.4 und 26.3.0 gruen, gleiche Werte wie Windows.

## Vier Fehler aus dem Demobau (2026-12-28)

- Benutzerauftrag: Ansichten verkippt, linuxcnc-Post 26.3, XZ-Skizze, Bahnen in Bildern beheben; committen und pushen, **Gesamtlauf und Release erst einmalig am Schluss**.
- Umgesetzt und gezielt geprueft (siehe CHANGELOG). Kein Gesamtlauf, kein Linux.
- Offen: Live-Fenster zeigt neue CAM-Bahnen nicht/teilweise (erst nach Speichern + Oeffnen; Neuzeichnen-Versuche wirkungslos).
- Zurueckgestellt vom Benutzer: CAM-Abtragsimulation; Getriebe/Bewegung, Auffindbarkeit, Wartbarkeit (braucht erst mehr Kontext).
- Zu entscheiden: GRBL-Werkzeugwechsel (erklaert, noch nicht umgesetzt), SheetMetal, FEM-Ausbau (welche Teile).

## Demos (2026-12-28)

- `demos/01_enclosure` .. `05_vise`, Helfer `demos/_demo.py` (nur MCP-Tools, neue Dokumente, Ausgaben in temporaeren Ordner). Auf 1.1.4 und 26.3.0
  (Windows) gelaufen; Linux nicht.
- Dabei gefunden, nicht geaendert: `capture_view` mit `objects`/`section` zeigt die isometrische Ansicht verkippt (render.py `setViewDirection`
  ohne Hochachse); CAM-Export fuer GRBL warnt nicht, dass ein Werkzeugwechsel nur als Kommentar `(M6)` im Programm steht; Bildausgabe zeigt keine Fraesbahnen.

## Release 2.4.0 (2026-12-28)

- **Veroeffentlicht:** Tag `v2.4.0` (ca92636), GitHub-Release mit Wheel, sdist, SHA256SUMS (aus `git archive`); `test`, `codeql` und
  `freecad-smoke` (Lauf 52367379117, 1.1.4 und 26.3.0 je 9/9) erfolgreich. PyPI nicht veroeffentlicht.
- Release-Pruefung: Windows und Linux/WSL2, je 1.1.4/26.3.0: Stage12 66/66, nativ 152, 20 Gates, Smoke 9/9, Host-Tests und Ruff (Windows).
  Erster Host-Test rot (CHANGELOG-Eintrag fehlte). Unter Linux 7 Gates und 1 nativer Test erst im Einzellauf gruen: Zeitueberschreitungen
  bei zwei parallelen Gesamtlaeufen (Ursache angenommen, weil einzeln gruen) und zu enge Frequenztoleranz (jetzt 0,1 %).
- Nicht gelaufen: Maus-Gate `stagec7d_mouse`. Offen: Laden grosser transienter FEM-Ergebnisse kann ueber dem 30-s-GUI-Limit liegen
  (Dauer ohne Last nicht gemessen); Kontakt zurueckgestellt; CAM-Simulation und echte Maschine.
- `docs/Analyse_*` bleibt lokal (nie committen, kein `git add -A`).

## Release 2.3.0 (2026-12-28)

- **Veroeffentlicht:** Tag `v2.3.0` (870218e), GitHub-Release mit Wheel, sdist, SHA256SUMS; `codeql`, `test` und der
  `freecad-smoke`-Workflow (Lauf 52264544490; auch der zu 2.2.0) erfolgreich. PyPI nicht veroeffentlicht.
- Nachtauftrag Punkt 4 erledigt und gepusht: Headless (a320d79), Absichts-Tools (360db0d), FEM Frequenz/Beulen (c41d1b2), Mesh/Draft (76acb97),
  IFC-Einzelelemente (e318859), CAM-Gewindebohren (dd462db), Vorbereitung 6cebbc6. 227 Default-Tools.
- Release-Pruefung (6cebbc6 + Testanpassung 5df006a): Windows und Linux/WSL2, je 1.1.4/26.3.0: Stage12 66/66, nativ 150/150, 17 Gates,
  Smoke 9/9; Host-Tests und Ruff ohne Befund. Vier Gates hatten veraltete Tool-Zahlen.
- Offen: Blech (braucht fremdes Addon SheetMetal, Zustimmung fehlt), CAM-Simulation und echte Maschine, FEM nichtlinear/thermisch/Kontakt,
  IFC-Elemente nicht parametrisch, Gewindebohren auf 26.x gesperrt. PyPI nicht veroeffentlicht.
- Gesehen, nicht geaendert: `create_job(post="linuxcnc")` wirft auf 26.3.0 ValueError; XZ-Skizze hat V nach globalem -Z.

## Release 2.2.0 (2026-12-28)

- **Veroeffentlicht:** Tag `v2.2.0` (910aeb1), GitHub-Release mit Wheel, sdist, SHA256SUMS. Pakete aus `git archive` gebaut; sdist schliesst
  `docs/Analyse_*` aus (lokale Datei). PyPI nicht veroeffentlicht.
- Version 2.2.0, Release-Text `docs/releases/RELEASE_2.2.0.md`. Nachpruefung nach 3212fb1: Host, nativ 145, Smoke (Windows/Linux), Stage12 1 Durchlauf 33/33 (Windows);
  veralteter Test (Farbe auf `App::Link`) angepasst (9fc2023). Gates nicht erneut gelaufen.

## Release-Pruefung (2026-12-28, Stand e4571f7)

- Windows (1.1.4, 26.3.0) und Linux/WSL2 (beide): je 39 PASS (Host, nativ 144, 16 Gates, Stage12 66/66, Smoke); Ruff separat ohne Befund.
- Danach (nur gezielt nativ auf Windows geprueft): `set_layout` hidden_lines/center_marks, Link-Farben, README gekuerzt.

## Nachtauftrag (Benutzer, 2026-12-27 spaet) - ohne Rueckfragen abarbeiten

1. Release-Pruefung Windows (1.1.4, 26.3.0) und Linux; committen, pushen.
2. Kleine offene Punkte: TechDraw Mittellinien/verdeckte Kanten; `set_color` auf `App::Link`; README kuerzen (mit Beispiel).
3. Release 2.2.0 (GitHub-Release ist vom Benutzer beauftragt; PyPI NICHT).
4. Analyse-Tabelle "Noch nicht umgesetzt": alles "mittel" und "niedrig" und "Absichts-Tools", der Reihe nach, je testen, committen, pushen:
   PartDesign (Helix, Grundkoerper, Gewinde), Betrieb ohne GUI, Blech (SheetMetal NUR mit ausdruecklichem "SheetMetal ok": fremder Code),
   FEM, CAM (Gewindebohren, Simulation; echte Maschine geht nicht), BIM (IFC-Import), Mesh, Draft, Absichts-Tools (Lochbild auf Flaeche u.a.).
   Nicht beauftragt: Getriebe/Bewegungssimulation (hoch), Auffindbarkeit, Wartbarkeit.
5. Release 2.3.0, dann Demo-Vorschlaege. Keine `claude`-CLI-Laeufe. Analysedatei nie committen.

## Schritt 5 Normteile (2026-12-27)

- Benutzerentscheidung: kein Modul und keine mitgelieferten Teile, nur Anleitung `docs/PART_LIBRARY.md` (eigene Bibliothek mit vorhandenen Tools).
- Lizenzstand falls doch gewuenscht: Fasteners-Workbench LGPL-2.1+, FreeCAD-library CC-BY 3.0, Projekt MIT.
- Alle fuenf Schritte der Analyse sind erledigt; offen vor einem Release: Stage 12, Linux, volle Suite auf 26.3.0 mit dem Stand ab Schritt 4.

## Schritt 4 Absichts-Tools (2026-12-27)

- `freecad_addon/freecad_ai_bridge/assist_ops.py`, Host in `tools/partdesign.py`; Modul in `security.py` und `gui_executor.py` (mutates).
- Maschinenmasse (DIN/ISO-Ueblichwerte) stehen in `assist_ops.SCREWS`; Profil-Masse erlauben keine Funktionen, min/max als abgeleitete VarSet-Werte.
- Offen: Schraubenkoerper (Schritt 5, Lizenz klaeren), Deckel ohne Rastung, Gehaeuse ohne Ausschnitte.

## Schritt 3 Assembly-Gelenke (2026-12-27)

- `distance`, `parallel`, `angle` in `assembly_ops.py` (`_orient`, `_apply_value`, `_require_satisfied`) und `tools/assembly.py`;
  Vertrag in docs/CONTRACTS.md. Gearbox-/Riemen-/Schraubgelenke und `perpendicular` (= angle 90) nicht umgesetzt.
- Geprueft: nativ 1.1.4 und 26.3.0, Hosttests, Ruff, Aufgaben-Selbsttest 15/15, KI-Aufgabe `joints` auf 1.1.4. Stage 12 und Linux offen.
- Offen: `set_color` auf `App::Link` geht nicht; naechstes waere Schritt 4 (Absichts-Tools), nur auf Auftrag.

## Schritt 2 Aufgabensammlung (2026-12-27)

- Gebaut: `scripts/task_eval.py`, `task_defs.py` (14 Aufgaben), `task_check.py`, `docs/TASKS.md`. Selbsttest 14/14 auf 1.1.4 und 26.3.0.
- KI-Lauf 2026-12-27: 14/14 (Details und Befunde in `docs/TASKS.md`), seit dem CLI-Login des Benutzers (Pro-Abo, keine Zusatznutzung) aus der App lauffaehig.
- Behoben: Hinweis gegen `execute_python` (app.py `USAGE_NOTES`), Batch-Pocket ohne `length`. Offen: keine Mittellinien/verdeckten Kanten,
  schwerere Aufgaben mit Wiederholungen. Naechstes: Schritt 3 Assembly-Gelenke.
- Test-FreeCAD laeuft unsichtbar (`tests/freecad_process.py`, eigener Desktop); die `mcp__freecad__*`-Tools der Sitzung zeigen auf die FreeCAD-Instanz des
  Benutzers und werden nicht fuer Tests benutzt.

## Release-Pruefung c06b9e7 (2026-12-27, Windows)

- `release_check.py` mit 1.1.4 und 26.3.0: 39 PASS, 0 FAIL, 1 SKIP (Ruff nicht in der venv, separat ohne Befund). Stage 12 je 66/66, native je 140, Smoke je 9/9.
- WSL-Wrapper noch nie ausgefuehrt.

## Nach 2.1.0, Schritt 1 "Sehen" (2026-12-27)

- Reihenfolge 1 Sehen, 2 Aufgabensammlung, 3 Assembly-Gelenke, 4 Absichts-Tools, 5 Normteile (Benutzer bestaetigt). Immer gegen
  `docs/Analyse_FreeCAD_MCP_2026-12-27.md` (nur lokal, nie committen) pruefen, was offen ist.
- `capture_view`: `direction`, `section`, `objects`, `page_name` (Zeichnen in `freecad_ai_bridge/render.py`). Erkenntnisse: Flaechenfarben als 3-Tupel
  (Alpha 0 ist in 1.1 durchsichtig); Zeichnungsrahmen nur bei geoeffneter Seitenansicht; Ursprungsebenen aus `App::Part` sind "sichtbar" und unendlich.
- Geprueft (Windows): Hosttests, Ruff, native Suite je 141 auf 1.1.4 und 26.3.0. Stage 12 und Linux/WSL mit diesem Stand nicht gelaufen.
- Naechstes: Schritt 2 Aufgabensammlung.

## Nach 2.1.0: Analyse, Release-Skript, Aufteilung (2026-12-27)

- Analyse (Staerken/Schwaechen/Nutzung) an den Benutzer geliefert (ausserhalb des Repos). Auftrag: Punkte 1 (Release-Skript), 2 (Objektarten-Test), 5 (Entschlacken).
- Umgesetzt, siehe CHANGELOG. Neue Tools kuenftig in `src/freecad_mcp/tools/<bereich>.py`; `server.py` reicht alle Namen durch.
- `.gitattributes` (LF fuer `*.sh`) auf Benutzerfreigabe angelegt.

## Nach 2.0.0: FEM-Ergebnisansicht (2026-12-27, Branch `v2`, nicht committet)

- `fem_show_results` (M41) umgesetzt; `stage15b/c/d` auf 1.1.4 und 26.3.0 (Windows) gruen. Offen: Linux, Stage 12, Release (vermutlich 2.1.0, nur auf Auftrag).
- Gefunden und behoben: `list_objects`/`list_objects_page` scheiterten bei Dokumenten mit FEM-Netz (auch 2.0.0). Kandidat fuer ein Patch-Release.
- **Veroeffentlicht:** 2.1.0 (2f8a007, Tag `v2.1.0`), GitHub-Release mit Wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` gruen. Offen: PyPI (Benutzer).
- Release 2.1.0: Windows und Linux/WSL2, 1.1.4 und 26.3.0 gruen (Stage 12 66/66, native 139/139, 16 Gates, Smoke 9/9 Windows).
- Regressionslauf 2026-12-27: Windows, 1.1.4 und 26.3.0: native Suite 139/139, Stage 12 parallel 33/33 (1 Durchlauf), 16 Gates gruen (stage15b nach Korrektur der erwarteten Toolzahl im Gate), Smoke 9/9, Hosttests 193, Ruff. Linux nicht gelaufen.
- Lokale Installation am 2026-12-27 auf 2.0.0 (d9f8554, Addon 1.0.0 in v1-1 und v26-3; altes Addon in `%USERPROFILE%\FreecadAIBridge-0.12.0-Backup`).
- BIM B16-Zaun und B19 als `bim_create_specialist` umgesetzt, `stage14a` 1.1.4/26.3.0 gruen.
- Auftrag 2026-12-27: erst FEM, dann BIM (Zaun, B19), danach alles noch auf 1.x Stehende auf 2.0 umstellen.

## Version 2.0, V2e: Release 2.0.0 (2026-12-27)

- **Veroeffentlicht:** `main` auf 0200d4f, Tag `v2.0.0`, GitHub-Release mit Wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` auf 0200d4f gruen.
  Offen: PyPI (Benutzer; vorher `twine check`, hier nicht installiert). Lokales `main` im Hauptordner steht noch auf 4d5d0f9: `git pull` erst zusammen mit dem Addon-Update.
- Version 2.0.0, Migrationsanleitung (README EN/DE, `docs/releases/RELEASE_2.0.0.md`), `docs/CONTRACTS.md`/`USER_GUIDE.md` auf 2.0; README-Beispiel auf 1.1.4 und 26.3.0 durchgespielt.
- Pruefung: Windows und Linux/WSL2, je 1.1.4/26.3.0: Stage 12 (2 Durchgaenge) 66/66, native 139/139, 16 Gates; Windows `freecad-smoke` lokal 9/9. Nicht gelaufen: `stagec7d_mouse`.
- Korrektur zu V2d: die native Suite dort lief gegen das installierte 0.12.0-Addon. Ein eigenes Testmakro muss die beim FreeCAD-Start geladenen `freecad_ai_bridge`-Module
  entfernen (wie `tests/start_bridge.FCMacro`) und den Ladepfad pruefen.
- Testfehler nach dem Release behoben (2026-12-27): `tests/freecad_process.py` beendet unter Linux die ganze Prozessgruppe (vorher blieb FreeCAD 1.1.4 hinter `AppRun` auf dem Port).
  Neue Laeufer, die FreeCAD starten, `freecad_process.start`/`stop` verwenden. Naechstes laut Benutzer: BIM, FEM usw., danach Worktree/Branch `v2` entfernen.
- Benutzerentscheidung 2026-12-26: BIM, FEM und die uebrigen offenen Punkte sowie das Loeschen von Worktree/Branch `v2` erst nach Release 2.0.0.

## Version 2.0, V2d: Pflicht-Dokument, Bridge-API 1.0.0 (2026-12-26, Branch `v2`, umgesetzt und unter Windows geprueft, nicht freigegeben)

- Host: `doc_name` ueberall Pflicht (`server.py`, `schema.py`), `save_document`/`close_document` uebersetzen auf `name`. Addon: `gui_executor.py` lehnt fehlendes Dokument mit `document_required` ab; `contracts.py` 2.0/1.0.0.
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0, Windows):** Ruff sauber, Hosttests gruen; native Suite 139/139; Stage 12 `--passes 1` 33/33 (24 im Hauptlauf, 9 nachgeholt, nachdem zwei Gates ihre
  absichtlichen Aufrufe ohne Dokument mit `document_omitted` kennzeichnen); 16 weitere Gates; `ci_freecad_smoke` 9/9; Mischpaare 1.x-Host/neues Addon und neuer Host/0.12.0-Addon (eigenes Probeskript, nicht im Repository).
- **Nicht gelaufen:** `stagec7d_mouse` (braucht Bedienung), Linux, zweiter Durchgang.
- **Naechster Einstieg (nur auf Auftrag):** V2d committen, dann V2e (Doku, READMEs, Release 2.0.0).

## Version 2.0, V2c: einheitliches Ergebnisformat (2026-12-26, Branch `v2`, umgesetzt und unter Windows geprueft, nicht freigegeben)

- Neu `src/freecad_mcp/contracts.py` (Umschlag 2.0, `success`, `contract_failure`, `tool_result`); `server.py` und `schema.py` umgestellt, Addon und Bridge-API 0.12.0 unveraendert.
  `tests/test_deprecation_v2a.py` heisst jetzt `tests/test_envelope.py`. Neue Umgebungsvariable `FREECAD_GATE_FIELD_LOG` (protokolliert die Antwortfelder).
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0, Windows):** Ruff sauber, Hosttests gruen; Stage 12 `--workers 3 --passes 1` je 33/33, 16 weitere Gates je Version PASS.
  Feldabgleich: 115 von 117 Tools live gesehen; nicht gesehen `export_obj`, `part_surface`, `partdesign_shapebinder`.
- **Nicht gelaufen:** native Suite (Addon unveraendert), `stagec7d_mouse`, Linux, `freecad-smoke`, zweiter Durchgang.
- V2c und V2d werden nur zusammen freigegeben; `main` bleibt bis dahin auf 1.x. Gearbeitet wird in `.claude/worktrees/v2` (`PYTHONPATH` auf dessen `src` setzen, die venv zeigt auf `main`).
- **Naechster Einstieg:** V2d auf Branch `v2`.

## Version 2.0, V2b: Testgates vorbereitet (2026-12-26, umgesetzt und unter Windows geprueft, nur Tests)

- Neu `tests/gate_client.py` (Lesen beider Formate, `GateSession` verweigert Aufrufe ohne Dokument, `document_omitted`, `FREECAD_GATE_SIMULATE_V2=1`) und `tests/test_gate_client.py`;
  umgestellt: `mcp_smoke.py`, `stage12c_operations.py` (gemeinsamer Client `Mcp`), Opt-in-Gates, `stagea1`-`a3`, `stagec7d_approval`, `test_tool_contracts.py`, eine Zeile in `freecad_integration.py`.
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0):** Host 182/182, Ruff sauber; Stage 12 `--workers 3 --passes 1` 33/33 (1573 s / 2269 s), danach wegen einer Testkorrektur
  `draft` und `stage12b_draft` je Version wiederholt; native Suite 139/139 (auf 1.1.4 vor der letzten Zeilenaenderung, der geaenderte Test einzeln wiederholt);
  elf Opt-in-Gates, `stagea1`-`a3`, `stagec7d_approval`, `stage12c_operations` gruen.
- Nachgebildetes 2.0-Format auf 1.1.4: Stage 12 33/33 (29 im Gesamtlauf, die uebrigen nach der Korrektur), 14 von 15 weiteren Gates; `stagea2_locks` erwartet den echten Code `document_locked`.
- **Nicht gelaufen:** `stagec7d_mouse` (braucht Bedienung), Linux, `freecad-smoke`, zweiter Durchgang.
- `stage12c_operations` braucht `FREECAD_12C_OLD_PYTHON` (venv mit `mcp<2`, geprueft mit 1.30.0). Kein `FREECAD_MCP_PORT` in der Umgebung setzen: Es ueberschreibt den Port jeder Testinstanz.
  Eigene MCP-Proben immer mit eigenem Port starten; ohne Angabe gilt 9875, also die Sitzung des Benutzers.
- **Naechster Einstieg (nur auf Auftrag):** V2c auf eigenem Branch (Restliste in docs/archive/V2_CONTRACT.md, "Stand V2b") oder Release 1.11.0.

## Version 2.0, V2a: Warnung bei fehlendem Dokument (2026-12-26, umgesetzt und unter Windows geprueft, keine Versionsaenderung)

- Code nur im Host: `schema.py` (`DOCUMENT_FALLBACK_TOOLS`, `with_deprecation_warning`, `deprecations_report`, Aufruf in `_serialized`), `get_capabilities.deprecations` in `server.py`.
  120 Tools; `list_objects` und `screenshot` warnen in einem zweiten Textblock. Vertrag: docs/CONTRACTS.md. Addon und Bridge-API 0.12.0 unveraendert.
- **Nachweis (eigene Instanzen):** Host 174/174 (neu `tests/test_deprecation_v2a.py`), Ruff 0.17.8 sauber; Stage 12 `--workers 2 --passes 1`, beide Versionen gleichzeitig:
  1.1.4 33/33 (2115 s), 26.3.0 33/33 (2897 s); MCP-Probe der Warnung (Objekt, Liste, Bild, Speichern, Fehler) auf beiden.
- **Nicht gelaufen:** native Suite (Addon unveraendert), Opt-in-Gates, Linux, `freecad-smoke`, zweiter Durchgang.
- 1.11.0 ist nicht vorbereitet; die Texte nennen `since: 1.11.0`. Wird die Version anders vergeben, `deprecations_report` anpassen.
- `inspect_object` gibt fuer manche Eigenschaften Text mit Speicheradressen aus (`<Solid object at ...>`): beim Vergleich 1.x gegen 2.0 in V2c maskieren.
- **Naechster Einstieg (nur auf Auftrag):** V2b (Gates: gemeinsame Hilfsfunktion, `doc_name` ueberall) oder Release 1.11.0.

## Version 2.0: Vertrag bestaetigt (2026-12-26, nur Planung)

- Vertrag [docs/archive/V2_CONTRACT.md](docs/archive/V2_CONTRACT.md): einheitliches Ergebnisformat und Pflicht-`doc_name`, Brueche je Tool, Migration, Teilstufen V2a-V2e. **Entscheidungen V1-V10 am 2026-12-26 vom Benutzer wie empfohlen bestaetigt.**
- Neu gezaehlt auf `86a41e9` aus der Tool-Registrierung (Regel und Skript im Vertrag): 275 Tools, 127 nicht strukturiert, bei 119 davon darf `doc_name` fehlen
  (dazu `save_document` mit `name`, also 120). Alle liegen in core, sketch, part und partdesign. Die alte Zahl 126 war schon am 2026-12-24 um eins zu niedrig.
- Wichtigster Befund: Die 127 Tools melden Fehler mit `isError=true` ohne Code, die 148 strukturierten mit `isError=false`. Entscheidung V1: ueberall `isError=true` und Umschlag.
- Offene Pull Requests und Issues am 2026-12-26: keine. Nicht geprueft: die Feldlisten je Tool gegen echte Antworten (aus dem Quelltext abgeleitet, Abnahme in V2c); FreeCAD lief nicht.

## Aeltere Eintraege

Stand bis 2.0 (Releases bis 1.10.1, Stufenprotokolle 1-15, Modellauftraege): [docs/archive/memory_bis_2026-12-25.md](docs/archive/memory_bis_2026-12-25.md). Neue Eintraege kommen weiter hierher, oben.

## Umgebung und Installation

- Workspace: `D:/Proj/FreeCad/FreeCad_MCP_Server`.
- Verifiziert mit FreeCAD 1.1 unter Windows und MCP-Host Python 3.10.
- FreeCAD-Programm: `C:/Program Files/FreeCAD 1.1/bin/freecad.exe` (seit 2026-11-10
  Version 1.1.4; 1.1.1 deinstalliert). MCP-SDK venv 1.30.0, pyproject `>=1.30.0,<2`.
- Installiertes Addon beim letzten Abgleich:
  `%APPDATA%/FreeCAD/v1-1/Mod/FreecadAIBridge`.
- Vor Update wurde gesichert nach:
  `%APPDATA%/FreeCAD/v1-1/FreecadAIBridge_Backup_20260915_231952`.
- Alle elf installierten Python-Dateien stimmten beim letzten Hashvergleich
  mit dem Workspace ueberein. Kein Nachweis fuer den aktuellen geladenen Code.
- `tests/start_bridge.FCMacro` startet eine workspace-basierte Bridge auf
  Port 9876 in einer separaten FreeCAD-Instanz. Standardinstallation: Port 9875.
- Letzte Arbeitsinstanz enthielt das Schraubstockmodell. Prozess-IDs,
  Verbindungen und offene Dokumente sind nicht chatuebergreifend verlaesslich.
- Addon-Aenderungen erfordern Reload/Neustart; MCP-Schemaaenderungen erfordern
  MCP-Neustart. Benutzersitzung nicht ungefragt beenden oder ueberschreiben.
- Viele bestehende Codeaenderungen sind noch uncommitted. Aktuellen Git-Status
  pruefen und alle vorhandenen Aenderungen erhalten; keine automatischen Commits.

## Relevante Dateien und Modell

- `src/freecad_mcp/server.py`: MCP-Werkzeugregistrierung und Weiterleitung.
- `src/freecad_mcp/connection.py`: XML-RPC-Client.
- `freecad_addon/freecad_ai_bridge/`: Executor, Sicherheit und CAD-Operationen.
- `tests/test_*.py`: lokale Regressionen und Werkzeugvertraege.
- `tests/freecad_integration.py`: Live-Geometrietests.
- `tests/mcp_smoke.py`: echter MCP-stdio-End-to-End-Test.
- `tests/verify_model.py`: gespeichertes Beispiel und Exporte pruefen.
- `models/praezisions_schraubstock.py`: reproduzierbarer Demoaufbau in Etappen.
- `examples/Praezisions_Schraubstock_MCP.FCStd` sowie `.step`, `.stl`, `.png`:
  Schraubstock mit 17 Koerpern, 133 Baumobjekten, 18 bestimmten Skizzen.
- Modell hat vereinfachtes Gewinde, keine zertifizierte Belastbarkeit und keine
  vollstaendige globale Parameterverknuepfung. Bisher per Python aufgebaut;
  daher noch kein Beweis fuer den neuen Workflow ohne Python-Ausweichweg.

## Verifizierte technische Stolperstellen

- `Sketch.solve()` liefert Solverstatus, nicht Freiheitsgrade; `DoF` und
  `FullyConstrained` verwenden. Kein `Sketcher.Constraint("Lock", ...)`.
- FreeCAD 1.1 Pad: `SideType`; aelterer Fallback: `Midplane`.
- PartDesign-Loft/Pipe haben keine `Solid`-Eigenschaft. Shell-Anforderungen
  gehoeren zu Part und werden bisher fuer PartDesign abgelehnt.
- Musterreferenzen sind LinkSub-Verweise auf Body-OriginFeatures nach `Role`.
- Hole muss vor Zuweisung von `Depth` im Body sein. ISO-Groessen heissen
  beispielsweise `M6x1.0`, nicht einfach `M6`.
- GUI vor `fitAll()` aktualisieren; nach Mesh-Export vor Bildausgabe erneut
  aktualisieren/einpassen. Sonst kann die Vorschau abgeschnitten erscheinen.
- Roh-Python ist keine Sandbox. Loopback ohne Authentifizierung ist nur fuer
  vertrauenswuerdige lokale Clients geeignet; keine Portweiterleitung.
- Bereits laufende CAD-Berechnungen koennen nach Timeout noch fertig werden.
- Pylance-MCP benoetigt hier explizit `workspaceRoot`. `rg` war nicht verfuegbar.

## Pflege bei jeder Uebergabe

Folgenden Block pro bearbeiteter Stufe ergaenzen und oben Status/Naechsten
Schritt aktualisieren. Wiederkehrende Basisinformationen nicht duplizieren.
Zusaetzlich je abgeschlossenem Schritt einen datierten Kurzeintrag oben in
[CHANGELOG.md](CHANGELOG.de.md) ergaenzen (Neu/Geaendert/Behoben/Tests/Doku).

```text
Datum / Stufe / Status:
Umgesetzt (konkrete Funktionen und Varianten):
Betroffene Dateien und API-Aenderungen:
Tests (Befehl, Umgebung, Ergebnis; nicht ausgefuehrte Tests mit Grund):
Abnahmekriterien (erfuellt / offen):
Entscheidungen und begruendete Planabweichungen:
Blocker oder verbleibende Teilaufgaben:
Installation / geladener Code / offene Testdokumente:
Konkreter Startauftrag fuer den naechsten Chat:
```
