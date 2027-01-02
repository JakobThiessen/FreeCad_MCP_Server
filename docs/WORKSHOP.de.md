# Maschinenelemente und Werkstatt-Toolsets

[English](WORKSHOP.md) | **Deutsch**

Opt-in-Toolsets fuer typische Aufgaben aus Technik und Handwerk. Sie werden in `FREECAD_MCP_TOOLSETS` genannt, zum Beispiel
`all,drivetrain,gear` oder `all,woodwork,laser`. Die Standard-Toolzahl (233) aendert sich nicht. Alle folgen demselben
Muster: auslegen, erzeugen, pruefen, Fertigungsdaten. Zahnraeder haben eine eigene Anleitung: [GEARS.de.md](GEARS.de.md).

## `drivetrain` (6 Tools): Wellen auf zwei Lagern

`shaft_design` (Lagerkraefte, Durchbiegung, Sicherheit, Lebensdauer), `bearing_select`, `shaft_create`, `shaft_mount`
(Lager, Sicherungsringe, Passfedern, Zahnraeder), `shaft_check`, `shaft_data_table`. Die Sicherheit folgt vereinfacht dem
Vorgehen der DIN 743, die Lebensdauer der ISO 281 (Grundlebensdauer).

## `springs` (4 Tools), `valve` (3), `emotor` (4), `engine` (6)

| Toolset | Tools |
|---|---|
| `springs` | `spring_design`, `spring_create` (Druck, Zug, Schenkel), `seal_design`, `seal_groove_create` (O-Ring) |
| `valve` | `valve_design`, `valve_create` (Teller oder Kugel), `valve_set_opening` |
| `emotor` | `motor_data`, `motor_create` (NEMA 14-34, IEC 56-80), `motor_mount_create`, `coupling_create` |
| `engine` | `crank_design`, `crank_create`, `crank_set_angle`, `camshaft_design`, `camshaft_create`, `piston_valve_check` |

Die Motorteile sind Modelle fuer Anordnung und Bewegung, keine Festigkeitsauslegung.

## `woodwork` (6 Tools): Moebelkorpus

`cabinet_design` (Plattenliste, Gewicht, Durchbiegung der Boeden), `cabinet_create` (einzelne Platten, Rueckwandnut,
Lochreihen System 32), `wood_joint` (Duebel, Exzenterbohrungen, Zapfen, Schwalbenschwanz), `cabinet_check` (auch mit offenen
Tueren und ausgezogenen Schubladen), `wood_cut_list`, `wood_nesting`. Platten beschriftet `laser_engrave` aus dem Toolset
`laser`.

## `carpentry` (5 Tools): Treppe, Dach, Grundriss

`stair_design`, `roof_frame_create` (Fusspfetten, Firstpfette, gekerbte Sparren, wahlweise beide Giebelwaende), `timber_check`, `timber_list`,
`floor_plan_create` (BIM-Waende, Tueren, Fenster und Raeume aus Rechtecken).

## `steelwork` (6 Tools): Stahlbau

`steel_profile_create` (IPE, HEA, HEB, UPN, SHS, RHS, CHS, Winkel, Flach), `steel_end_plate` (Fuss- oder Kopfplatte),
`steel_splice`, `steel_gusset`, `steel_check` (Loch- und Randabstaende, Platz fuer die Schraube, Kollisionen),
`steel_cut_list`.

## `printing` (7 Tools): 3D-Druck

`print_profile`, `print_check` (Ueberhang, Bruecken, duenne Waende, kleine Bohrungen, Bauraum), `print_orient`, `print_fit`,
`print_feature` (Einschmelzmutter, Muttertasche, Schnapphaken, Filmscharnier, Bettfase, Opferschicht), `print_split`
(Duebel), `print_calibration`.

## `laser` (7 Tools): Laserzuschnitt

`laser_profile`, `laser_check`, `laser_box_create` (Fingerzinken), `laser_tabs`, `laser_engrave` (Text, auch auf Holz),
`laser_export` (DXF oder SVG, um die halbe Schnittfuge korrigiert, auf Tafeln verteilt, Gravur auf eigener Ebene),
`laser_test_coupon`. Leistung und Geschwindigkeit stellt die Lasersoftware ein; PVC wird nicht angeboten.

## Grenzen

- Alle Festigkeits-, Last- und Lebensdauerwerte sind Schaetzungen zur Auslegung und **kein Nachweis**; Bauwerke brauchen
  einen Tragwerksplaner.
- Profil-, Lager- und aehnliche Tabellen sind uebliche Katalogwerte, nicht gegen die Normblaetter geprueft.
- Spiel und Schnittfuge stimmen erst nach einem Pruefstueck auf der eigenen Maschine.
- Geteilte Teile bekommen nur Duebel (keinen Schwalbenschwanz); kein Slicer, keine Maschinensteuerung.

## Nachweis

`tests/live_drivetrain.py` und `tests/live_machine_parts.py` bedienen die Tools ueber den echten MCP-Transport unter
Windows.

Gegenprobe der Wellendurchbiegung (abgesetzte Welle 30/40 mm, 200 mm, 5 kN in der Mitte): Formel 0,0231 mm, CalculiX
(Halbmodell, Netz 4 mm, FreeCAD 1.1.4) 0,0260 mm. Die Balkenformel laesst die Schubverformung weg (hier etwa 0,0025 mm);
bei kurzen dicken Wellen ist die berechnete Durchbiegung also etwas zu klein.
