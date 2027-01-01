# Blech (opt-in Toolset `sheetmetal`)

[English](SHEETMETAL.md) | **Deutsch**


12 Werkzeuge fuer Blechteile: anlegen, biegen, ausschneiden, praegen, Biegetabelle und Abwicklung mit DXF.
Ergebnisse sind CAD-Geometrie, keine Fertigungsfreigabe.

## Einrichtung

1. In FreeCAD **einmal** die Workbench [SheetMetal](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1) installieren:
   Werkzeuge > Addon-Manager > SheetMetal, dann FreeCAD neu starten. Der MCP-Server laedt nichts selbst herunter.
   Fehlt sie, melden die Werkzeuge `unsupported_feature`.
2. Toolset einschalten: `FREECAD_MCP_TOOLSETS=all,sheetmetal` (245 Werkzeuge).

Geprueft mit SheetMetal 0.8.31. Die Ergebnisse bleiben in FreeCAD als SheetMetal-Features bearbeitbar. Ein gespeichertes
Dokument braucht die Workbench auch zum Neuberechnen.

## Werkzeuge

| Werkzeug | Zweck |
|---|---|
| `sheetmetal_create_base` | Grundblech aus geschlossener Skizze oder Kantprofil aus offenem Linienzug |
| `sheetmetal_create_shape` | fertige Form `Flat`, `L-Shape`, `U-Shape`, `Tub`, `Hat`, `Box` (Aussenmasse) |
| `sheetmetal_from_solid` | Volumenkoerper zu Blechteil: gewaehlte Flaechen entfallen, gewaehlte Kanten werden aufgetrennt |
| `sheetmetal_rip` | Ecken eines duennwandigen Koerpers aufschneiden |
| `sheetmetal_add_flange` | Lasche an Kanten, mit Winkel, Radius, Gehrung und Freischnitt |
| `sheetmetal_add_hem` | Umschlag `Flat`, `Open`, `Teardrop`, `Rolled` |
| `sheetmetal_fold` | ebenes Blech an einer Skizzenlinie biegen |
| `sheetmetal_corner_relief` | Eckfreischnitt, wo zwei Biegungen zusammentreffen |
| `sheetmetal_cutout` | Loecher und Ausschnitte, auch ueber die Biegung |
| `sheetmetal_add_forming` | Praegung mit einem Werkzeugkoerper |
| `sheetmetal_bend_table` | alle Biegungen mit Richtung, Winkel, Radius, Laenge, Zuschlag, Lage im Zuschnitt, Reihenfolge; CSV |
| `sheetmetal_unfold` | Abwicklung mit Zuschnittmass und DXF |

Nach jedem Schritt aendern sich Kanten- und Flaechennummern: neu auswaehlen (`list_subelements`, `select_subelement`).
In einem PartDesign Body gilt die Auswahl am Tip.

## Typischer Ablauf

1. Form anlegen (`create_shape`, `create_base` oder `from_solid`).
2. Laschen, Umschlaege, Ausschnitte, Praegungen.
3. `sheetmetal_bend_table` mit der Flaeche, die oben liegt, und dem k-Faktor des Biegebetriebs.
4. `sheetmetal_unfold` mit derselben Basisflaeche, `dxf_path` fuer den Zuschnitt.

## Masse

- `create_shape`: `length_mm`, `width_mm`, `height_mm` sind Aussenmasse. Jede Biegung braucht Radius + Dicke an Platz.
- `add_flange`: `length_spec` legt fest, was `length_mm` misst. `Leg` (Vorgabe) ist nur das gerade Stueck hinter der Biegung,
  `Outer Sharp` und `Inner Sharp` messen bis zum theoretischen Schnittpunkt der Aussen- bzw. Innenflaechen.
- `radius_mm` ist immer der **Innenradius**.

## k-Faktor und Zuschnitt

Die neutrale Faser liegt bei `k * Dicke` ueber der Innenseite. Je Biegung (Winkel in Bogenmass):

```text
Zuschlag (bend allowance)  = (Radius + k * Dicke) * Winkel
Abzug (bend deduction)     = 2 * (Radius + Dicke) * tan(Winkel / 2) - Zuschlag
Zuschnitt                  = Summe der Aussenmasse - Summe der Abzuege
```

Beispiel: Dicke 1, Radius 2, 90 Grad, k = 0,4: Zuschlag 3,77 mm, Abzug 2,23 mm. Ein Winkel mit 50 und 30 mm Aussenmass
braucht damit 77,77 mm Zuschnitt.

- k liegt oft zwischen 0,3 und 0,5 und haengt von Werkstoff, Dicke, Radius und Werkzeug ab. **Beim Biegebetrieb erfragen**
  oder mit einer Probebiegung bestimmen.
- Statt `k_factor` geht eine Materialtabelle (`material_sheet`): Spreadsheet mit A1 genau `Radius / Thickness`,
  B1 `K-factor (ANSI)` oder `K-factor (DIN)`, darunter aufsteigend Radius/Dicke in Spalte A und k in Spalte B.
  DIN-Werte sind doppelt so gross wie ANSI-Werte; die Biegetabelle gibt immer ANSI aus.
- Zwischen zwei Tabellenzeilen wird nur mit installiertem `networkx` interpoliert. FreeCAD unter Windows bringt es nicht mit,
  dann gilt die naechsthoehere Zeile. Das Ergebnis nennt die Regel als `table_rule`.

## Biegetabelle

`direction` ist `up` oder `down`, gesehen mit der gewaehlten Flaeche oben. `pieces` > 1 heisst: eine Biegelinie ist durch
Ausschnitte unterbrochen. `flange_length_mm` ist das gerade Stueck direkt hinter der Biegung, quer zur Biegelinie. Die Tabelle
wird aus der Geometrie gelesen und aendert nichts. CSV mit Semikolon.

Mit `k_factor` oder `material_sheet` kommen `flat_size_mm` und je Biegung `flat_line_mm` (Mittellinie der Biegezone) dazu.
Koordinaten: Blick auf die gewaehlte Flaeche, x entlang global X (global Y, wenn die Flaeche quer zu X steht), Ursprung links
unten am Zuschnitt. Die Lage im DXF von `sheetmetal_unfold` kann davon abweichen.

### Biegereihenfolge (Vorschlag)

`bend_order` nennt je Schritt Biegung und Grund (CSV-Spalte `step`). Regeln:

1. Biegungen, die weiter von der gewaehlten Flaeche entfernt sind, zuerst: ein Schenkel wird gekantet, solange er noch flach
   aufliegt.
2. Bei gleichem Abstand: gleiche Richtung zusammen, kuerzerer Schenkel, dann kuerzere Biegelinie.
3. Hinweise, wenn das Blech gewendet werden muss, neben der Linie schon Waende stehen oder der Winkel ueber 150 Grad liegt.

**Die Reihenfolge ist eine Faustregel aus der Geometrie.** Ohne `press_brake` wird nichts auf Kollision geprueft. Kein
Vorschlag bei ringfoermig geschlossenen Waenden und bei Teilen mit Praegungen (dort auch keine Zuschnittlinien).

### Kollisionspruefung (`press_brake`)

`press_brake={}` prueft jeden Schritt beim Freibiegen als 2D-Profil quer zu den Biegelinien, in 9 Stellungen von flach bis
zum Endwinkel, mit dem Blech von beiden Seiten eingelegt. Alle Angaben sind optional (mm, Grad):

| Feld | Vorgabe |
|---|---|
| `die_opening_mm`, `die_angle_deg` | 8 x Blechdicke, 86 |
| `die_width_mm`, `die_height_mm`, `table_width_mm` | max(60, V + 20), 80, 100 |
| `punch`, `punch_angle_deg`, `punch_width_mm`, `punch_height_mm` | `straight`, 86, 20, 120 |
| `gooseneck_depth_mm` (bei `punch="gooseneck"`) | 30 |
| `punch_profile_mm` | eigener Stempelumriss `[[x, z], ...]`, Spitze bei `[0, 0]`, ersetzt `punch` |
| `beam_width_mm` (Oberwange) | 100 |

Ergebnis: `press_brake.status` = `ok`, `collision` oder `not_checked`, je Schritt `status`, `with` (`punch`, `beam`, `die`,
`table`, `die_support` = Schenkel zu kurz fuer die Matrize) und `at_angle_deg`. Bei Kollision wird eine andere Reihenfolge
gesucht (`order_search`: `found` mit `collision_free_order`, `none_exists` mit diesen Werkzeugen, `stopped` nach 20 s).
Ohne `k_factor` wird die flache Biegezone mit k = 0,44 angesetzt (`assumed_k_factor`).

`not_checked` heisst nicht kollisionsfrei: nicht parallele Biegelinien, ringfoermige Waende, Praegungen, ungleiche Dicke,
Material ausserhalb des gelesenen Blechprofils; einzelne Schritte mit Winkel ueber 150 Grad (Umschlag). Nicht geprueft
werden ausserdem Einlegen und Entnehmen, Hinteranschlag, Seitenstaender, Maschinenlaenge und Presskraft, segmentierte
Werkzeuge (Stempel und Matrize gelten als so lang wie das Teil) und Rueckfederung. Die Freigabe bleibt beim Biegebetrieb.
Gate: `tests/live_sheetmetal_press.py`.

### Eigener Radius je Lasche

`radius_mm` gilt je Aufruf von `add_flange` (auch `add_hem`, `fold`): fuer verschiedene Radien nacheinander aufrufen, dazwischen
die Kante neu waehlen. Abwicklung und Biegetabelle rechnen je Biegung mit ihrem Radius.

`create_shape` nimmt mit `radii_mm` je Biegung einen eigenen Radius: Waende `plus_y`, `minus_y`, `plus_x`, `minus_x`, obere
Laschen von `Hat`/`Box` `flange_*`; nicht genannte Biegungen bekommen `radius_mm`. Weicht ein Radius ab, entsteht die Form als
Grundplatte (`Flat`) plus Laschen-Features statt als ein SheetMetal-Formfeature: die Aussenmasse bleiben gleich, Ecken zwischen
Waenden verschiedener Features bleiben offen, die oberen Laschen einer `Box` stehen je Ende 1 mm zurueck (sonst wickelt die
Workbench nicht ab), und geaenderte Aussenmasse brauchen eine neue Form. `from_solid` hat weiter einen Radius fuer alle
Biegungen.

## Praegungen

Werkzeug = eigener Volumenkoerper. `tool_selections`: zuerst seine ebene Auflageflaeche, danach Flaechen, die in der Praegung
offen bleiben sollen (z. B. Lueftungsschlitz). Position: Versatz von der Flaechenmitte oder eine Skizze mit Punkten
bzw. Kreisen (ein Stempel je Stelle), `angle_deg` dreht das Werkzeug.

**Was das CAD-Modell nicht zeigt:** im Modell bleibt die Blechdicke in der Praegung gleich. Wirkliches Blech behaelt sein
Volumen und wird dort duenner. Deshalb liefert das Werkzeug

- `stretch_percent`: mittlere Streckung = zusaetzliches Volumen / (Dicke * Auflageflaeche des Werkzeugs),
- `mean_thickness_mm`: geschaetzte mittlere Restdicke = Dicke / (1 + Streckung),
- eine Warnung ab 25 % Streckung.

Das ist ein **Mittelwert**, keine Umformsimulation: oertlich, etwa an scharfen Kanten, ist das Blech deutlich duenner. Eine
Praegung ohne Warnung kann trotzdem reissen. Werkzeuge ausrunden, mit der Bruchdehnung des Werkstoffs vergleichen und ein
Muster praegen lassen.

Die Abwicklung eines Teils mit Praegung zeigt den **glatten Zuschnitt** (die Praegung entsteht durch Strecken) und warnt je
Praegung. Rueckfederung und Verzug sind nicht beruecksichtigt.

## Geprueft

`tests/live_sheetmetal.py` auf FreeCAD 1.1.4 und 26.3.0, Windows und Linux/WSL2, SheetMetal 0.8.31:

- Grundformen mit den angegebenen Aussenmassen; Biegerichtungen an L, Wanne, Hut und Kasten; Winkel 45 und 135 Grad.
- Laschen mit Radius 1, 4 und 2 an einem Teil: Zuschnitt und Lage der Biegelinien wie gerechnet und wie `sheetmetal_unfold`;
  Reihenfolge bei Lippe und Hut.
- U-Profil: Abwicklung 115,54 x 100 mm, auch mit Ausschnitt; Biegezuschlag 3,77 mm.
- Materialtabelle nach DIN, Tropfenumschlag, zwei Praegestempel.
- Praegen mit gerundetem und rundem Werkzeug, offener Flaeche, um 90 Grad gedreht und versetzt; ein gebogenes und
  gepraegtes Teil ergibt denselben Zuschnitt 100 x 84,084 mm wie ohne Praegung.

**Nicht geprueft:** Abwicklung eines aufgerissenen Teils (`rip`), Abwicklung von `Hat` und `Box`, andere Eckfreischnitte als
`Circle`, konische Biegungen, sehr kleine Radien. Kein Zuschnitt wurde an einem gebogenen Werkstueck nachgemessen.

Ausfuehren: `SHEETMETAL_DIR=<Ordner des Addons> python tests/live_sheetmetal.py`. Ohne die Variable prueft das Gate
(auch im Release-Check) nur die Meldung bei fehlender Workbench.
