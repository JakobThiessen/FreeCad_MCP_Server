# Maschinenelemente und Werkstatt-Toolsets

[English](WORKSHOP.md) | **Deutsch**

Opt-in-Toolsets fuer typische Aufgaben aus Technik und Handwerk. Sie werden in `FREECAD_MCP_TOOLSETS` genannt, zum Beispiel
`all,drivetrain,gear` oder `all,woodwork,laser`. Die Standard-Toolzahl (233) aendert sich nicht. Alle folgen demselben
Muster: auslegen, erzeugen, pruefen, Fertigungsdaten. Zahnraeder haben eine eigene Anleitung: [GEARS.de.md](GEARS.de.md).

## `drivetrain` (6 Tools): Wellen auf zwei Lagern

`shaft_design` (Lagerkraefte, Durchbiegung, Sicherheit, Lebensdauer), `bearing_select`, `shaft_create`, `shaft_mount`
(Lager, Sicherungsringe, Passfedern, Zahnraeder), `shaft_check`, `shaft_data_table`. Die Sicherheit folgt vereinfacht dem
Vorgehen der DIN 743, die Lebensdauer der ISO 281 (Grundlebensdauer).

## `springs` (4 Tools), `valve` (3), `emotor` (4), `engine` (7)

| Toolset | Tools |
|---|---|
| `springs` | `spring_design`, `spring_create` (Druck, Zug, Schenkel), `seal_design`, `seal_groove_create` (O-Ring) |
| `valve` | `valve_design`, `valve_create` (Teller oder Kugel), `valve_set_opening` |
| `emotor` | `motor_data`, `motor_create` (NEMA 14-34, IEC 56-80), `motor_mount_create`, `coupling_create` |
| `engine` | `crank_design`, `crank_create`, `crank_inline_create` (2 bis 12 Zylinder), `crank_set_angle`, `camshaft_design`, `camshaft_create`, `piston_valve_check` |

Die Motorteile sind Modelle fuer Anordnung und Bewegung, keine Festigkeitsauslegung.

## `woodwork` (7 Tools): Moebelkorpus

`cabinet_design` (Plattenliste, Gewicht, Durchbiegung der Boeden), `cabinet_create` (einzelne Platten, Rueckwandnut,
Lochreihen System 32), `wood_joint` (Duebel, Exzenterbohrungen, Zapfen, Schwalbenschwanz, Lamello Nr. 0/20),
`cabinet_check` (Kollisionen, auch mit offenen Tueren und ausgezogenen Schubladen, und Lochabstaende zum Rand, zu anderen
Bohrungen und zur Gegenflaeche), `wood_cut_list`, `wood_nesting`, `wood_milling_create`. Platten beschriftet
`laser_engrave` aus dem Toolset `laser`.

`wood_milling_create` legt die Platten einer Dicke (oder beliebige ebene Platten) auf eine Rohplatte und erzeugt den
CAM-Auftrag fuer eine 3-Achs-Fraese: Bohrungen, Topfbohrungen, Nuten, dann die Aussenkonturen mit Haltestegen; die
Oberseite der Platte ist z = 0. Nicht gefraest und in `warnings` genannt: Bohrungen in Plattenkanten, Merkmale auf der
Unterseite, gewoelbte Lamello-Gruende, nicht runde Innenausschnitte. Pruefen, simulieren und ausgeben mit den
`cam`-Tools.

## `carpentry` (9 Tools): Treppe, Dach, Grundriss

`stair_design` (Berechnung), `stair_create` (gerade, viertel- oder halbgewendelt mit Podest oder Wendelstufen, Holz oder
massiv; meldet Treppenloch und Kopfhoehe), `roof_frame_create` (Sattel-, Pult-, Walm-, Krueppelwalm-, Mansard- oder
Flachdach; Kehlbalken; wahlweise beide Giebelwaende), `roof_window_create`, `roof_dormer_create` (Schlepp- oder
Giebelgaube), `roof_covering_create` (Konterlatten, Latten, Daemmung, Abdichtung beim Flachdach, Mengenliste),
`timber_check`, `timber_list`, `floor_plan_create` (BIM-Waende, Tueren, Fenster und Raeume aus Rechtecken).

Grenzen beim Dach: Fenster und Gauben vor dem Dachaufbau anlegen; Gauben nur auf den Laengsseiten geneigter Daecher;
Gaubendaecher und -wangen werden nicht eingedeckt; Daemmung beim Walmdach nur auf den Laengsseiten; die
Brechpfetten des Mansarddachs brauchen Stuetzen oder Waende, die nicht gebaut werden.

## `steelwork` (6 Tools): Stahlbau

`steel_profile_create` (IPE, HEA, HEB, UPN, SHS, RHS, CHS, Winkel, Flach), `steel_end_plate` (Fuss- oder Kopfplatte),
`steel_splice`, `steel_gusset`, `steel_check` (Loch- und Randabstaende, Platz fuer die Schraube, Kollisionen),
`steel_cut_list`.

## `printing` (7 Tools): 3D-Druck

`print_profile`, `print_check` (Ueberhang, Bruecken, duenne Waende, kleine Bohrungen, Bauraum), `print_orient`, `print_fit`,
`print_feature` (Einschmelzmutter, Muttertasche, Schnapphaken, Filmscharnier, Bettfase, Opferschicht), `print_split`
(Duebel oder Schiebe-Schwalbenschwanz), `print_calibration`.

## `laser` (7 Tools): Laserzuschnitt

`laser_profile`, `laser_check`, `laser_box_create` (Fingerzinken), `laser_tabs`, `laser_engrave` (Text, auch auf Holz),
`laser_export` (DXF oder SVG, um die halbe Schnittfuge korrigiert, auf Tafeln verteilt, Gravur auf eigener Ebene),
`laser_test_coupon`. Leistung und Geschwindigkeit stellt die Lasersoftware ein; PVC wird nicht angeboten.

## Grenzen

- Alle Festigkeits-, Last- und Lebensdauerwerte sind Schaetzungen zur Auslegung und **kein Nachweis**; Bauwerke brauchen
  einen Tragwerksplaner.
- Profil-, Lager- und aehnliche Tabellen sind uebliche Katalogwerte, nicht gegen die Normblaetter geprueft.
- Spiel und Schnittfuge stimmen erst nach einem Pruefstueck auf der eigenen Maschine.
- Kein Slicer und keine Maschinensteuerung. Fraesauftraege und ihre Schnittwerte sind Startwerte: vor dem Fraesen
  simulieren und pruefen.

## Nachweis

`tests/live_drivetrain.py` und `tests/live_machine_parts.py` bedienen die Tools ueber den echten MCP-Transport unter
Windows.

Gegenprobe der Wellendurchbiegung (abgesetzte Welle 30/40 mm, 200 mm, 5 kN in der Mitte): Formel 0,0231 mm, CalculiX
(Halbmodell, Netz 4 mm, FreeCAD 1.1.4) 0,0260 mm. Die Balkenformel laesst die Schubverformung weg (hier etwa 0,0025 mm);
bei kurzen dicken Wellen ist die berechnete Durchbiegung also etwas zu klein.
