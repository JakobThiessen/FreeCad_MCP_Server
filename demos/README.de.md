# Demos

Zwanzig Demos: kleine Beispiele, zwei große und mindestens eine je Fach-Toolgruppe. Jedes Skript spricht mit FreeCAD nur über die MCP-Tools, so wie ein KI-Assistent. English: [README.md](README.md).

| # | Demo | Zeigt | Zusätzliche Tool-Gruppe |
|---|---|---|---|
| 1 | [Parametrisches Gehäuse](01_enclosure/) | Variablen, PartDesign, Zeichnung, STL/STEP | keine |
| 2 | [Halter mit FEM-Vergleich](02_bracket_fem/) | Spannung, Durchbiegung, Eigenfrequenz | `fem` |
| 3 | [Frästeil](03_cam_plate/) | CAM-Job bis zum GRBL-G-Code | `cam` |
| 4 | [Gartenhaus](04_bim_room/) | BIM-Bauteile, IFC-Export und -Import | `bim` |
| 5 | [Schraubstock](05_vise/) | Baugruppe, Gelenke, bewegte Backe, Kollisionen, Stückliste | keine |
| 6 | [Flansch Schritt für Schritt](06_step_by_step/) | ein Bild je Modellierschritt, Animation | keine |
| 7 | [Zykloidgetriebe 19:1](07_cycloidal_drive/) | 71 Bauteile, Passungen, Zeichnungen, Stückliste, Explosionsbild, Fräsen, FEM | `cam`, `fem` (nur für `cam.py`, `fem.py`) |
| 8 | [Zweigang-Getriebe](08_two_speed_gearbox/) | schrägverzahnte Evolventenräder, Wellen, Lager, Zahnfuß-FEM | `fem` (nur für `fem.py`) |
| 9 | [Zahnradwellen](09_gear_shaft/) | Wellen und Zahnräder auslegen, Lager, Prüfung, Zeichnung | `gear`, `drivetrain` |
| 10 | [Planetensatz und Antriebsräder](10_planetary_and_wheels/) | Planetenräder, Kettenrad, Riemenscheiben, Keilwelle, Zahnstange | `gear` |
| 11 | [Möbel](11_furniture/) | Schränke, Verbindungen, Zuschnittliste, Plattenaufteilung | `woodwork`, `cam` |
| 12 | [Haus](12_house/) | Grundriss, Treppe, Dachstuhl, IFC | `carpentry`, `bim` |
| 13 | [Stahlvordach](13_steel_canopy/) | Profile, Platten, Laschenstöße, Sägeliste | `steelwork` |
| 14 | [Vierzylindermotor](14_inline_four/) | Kurbeltriebe, Nockenwelle, Freigangprüfung | `engine` |
| 15 | [Teller- und Kugelventil](15_valves/) | Auslegung, Schnitte bei drei Öffnungen | `valve` |
| 16 | [Motorantrieb](16_motor_drive/) | NEMA- und IEC-Motoren, Kupplung, Lager | `emotor`, `drivetrain`, `gear` |
| 17 | [Federn und Dichtungen](17_springs_and_seals/) | drei Federarten, O-Ring-Nuten | `springs` |
| 18 | [3D-Druck](18_3d_printing/) | Druckprüfung, Lage, Passungen, Teilen, Prüfkörper | `printing` |
| 19 | [Lasergeschnittene Kiste](19_laser_cut_box/) | Fingerzinken, DXF/SVG, Schnittfugentest | `laser` |
| 20 | [Dachformen und Treppen](20_roofs_and_stairs/) | sechs Dachformen, drei Treppen | `carpentry` |

## Starten

1. Paket und Addon installieren, FreeCAD 1.1 oder 26.3 starten (siehe [README](../README.de.md)).
2. Im Projektordner mit dem Python, in dem `freecad-mcp-server` installiert ist:

```powershell
python demos/01_enclosure/run.py
```

Optionen: `--port` (Standard 9875) und `--out <Ordner>` (Standard: neuer temporärer Ordner, der Pfad steht am Ende der Ausgabe).

Jede Demo legt neue Dokumente an und lässt sie offen. Andere Dokumente werden nicht verändert.

Die Demos 9 bis 20 brauchen Server und Addon aus diesem Repository-Stand (ihre Toolgruppen sind noch nicht veröffentlicht) und sind nur
mit FreeCAD 1.1.4 unter Windows 11 getestet. Die Seiten der einzelnen Demos sind englisch.

## Zum Vorführen mit einem KI-Assistenten

Statt des Skripts kann man den Auftrag in eigenen Worten geben. Die Texte sind nicht mit einem KI-Modell getestet; das Modell baut die
Teile eventuell anders als das Skript.

1. „Entwirf ein Elektronikgehäuse 100 x 60 x 30 mm mit 2 mm Wand, runden Ecken, vier Schraubdomen, Kabelöffnung vorn und passendem
   Deckel. Lege die Maße in einem VarSet ab. Mach es dann 130 mm lang und 40 mm hoch, erstelle eine Zeichnung und exportiere STL.“
2. „Baue einen L-förmigen Regalhalter (Arm 80 mm, Schenkel 60 mm, 30 mm breit), spanne die Rückseite ein und belaste den Arm mit 200 N
   nach unten. Vergleiche 4 mm und 8 mm Stahl nach Durchbiegung, Spannung, Masse und erster Eigenfrequenz.“
3. „Erzeuge eine Platte 100 x 60 x 10 mm mit vier 6-mm-Löchern und einer 4 mm tiefen Tasche. Erstelle das Fräsprogramm für GRBL mit
   5-mm-Fräser, 6-mm-Bohrer und Haltestegen und prüfe es.“
4. „Modelliere ein Gartenhaus 5 x 3,5 m: Bodenplatte, vier Wände 24 cm dick und 2,6 m hoch, eine Tür, zwei Fenster und ein Satteldach
   mit 30 Grad. Nenne mir das Wandvolumen und exportiere als IFC.“
5. „Baue einen kleinen Schraubstock aus Grundkörper mit fester Backe, beweglicher Backe, Spindel und Griff als Baugruppe. Zeige ihn offen
   und geschlossen, prüfe auf Kollisionen und gib mir eine Explosionsansicht und eine Stückliste.“

## Grenzen

- FEM-Ergebnisse sind Rechenbeispiele, **kein Festigkeitsnachweis**.
- Der G-Code ist **nicht an einer Maschine geprüft**. Er nutzt zwei Werkzeuge, GRBL kennt keinen Werkzeugwechsel: Die Datei vermerkt ihn
  nur als Kommentar, die Maschine hält nicht an. Pause (`M0`) einfügen oder die Datei teilen.
- Aus IFC gelesene Elemente sind nicht parametrisch. Die Spindel im Schraubstock hat kein Gewinde.
