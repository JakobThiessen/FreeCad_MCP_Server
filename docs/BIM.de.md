# BIM/Arch: Abdeckungsmatrix und Abnahmevertrag (Stufe 14)

[English](BIM.md) | **Deutsch**


Stand: 2026-12-03. **Status: Kern 14a-14e geprueft (Gesamtabnahme 2026-12-03, siehe CHANGELOG/memory.md).
B16-B18 sind seit 2026-12-16 als `bim_create_element` umgesetzt (siehe Zeilen), B19 und Zaun (makeFence) sind seit 2026-12-27 als `bim_create_specialist` umgesetzt. Die Zeilenstatus unten gelten je Teilstufe.**
Entwurf: Umfang und die offenen Entscheidungen (Abschnitt "Zur Bestaetigung") muss der
Benutzer bestaetigen, bevor 14a beginnt (analog Stufe 1).
Grundlage: [AGENTS.md](../AGENTS.de.md), [COVERAGE.md](archive/COVERAGE.md), [ACCEPTANCE.md](archive/ACCEPTANCE.md)
(gemeinsame Regeln G, Austausch X), [CONTRACTS.de.md](CONTRACTS.de.md), [memory.md](../memory.de.md).

## Leseregeln und Grenzen

- Plattform wie der Kern: FreeCAD 1.1.4 (Referenz), Windows, GUI-Bridge, echter MCP-stdio-Transport.
  Keine freie Python-Ausfuehrung als Ausweg; `execute_python` zaehlt nicht als Abnahme.
- Statuswerte wie in COVERAGE: `vorhanden`, `teilweise`, `fehlt`, `getestet`, `ausgeschlossen`.
- Kennzeichen: R = lesen, W = Dokument aendern, F = Datei-I/O.
- Alle Laengen in mm, Winkel in Grad (Kernkonvention). Hoehenlage ueber Level-Placement in mm.
- **Ausgeschlossen:** Tragwerksnachweis, Bauordnungs-/Normkonformitaet, FEM, Kosten/Zeitplanung (4D/5D),
  Bonsai/Blender-Kompatibilitaet, Drittanbieter-BIM-Workbenches. Gueltige Arch-Geometrie ist keine
  Fachzusage (AGENTS: keine Sicherheits-/Festigkeitszusagen).
- Bestehende Kernwerkzeuge (`set_properties`, `set_placement`, `delete_objects`, `measure`,
  `create_sketch`, `draft_create_element`, `exchange_export`, `capture_view`, `techdraw_*`) werden
  wiederverwendet statt neu gebaut; BIM-Werkzeuge nur fuer Arch-spezifische Semantik.

## Ist-Nachweis Laufzeit (2026-12-02, headless `freecadcmd` 1.1.4, eigener Prozess, Wegwerf-Dokumente in TEMP)

| Pruefung | Ergebnis |
|---|---|
| FreeCAD | 1.1.4 (Build 20260928) |
| `Arch`-Modul | importierbar; 38 `make*`-Funktionen (Liste unten) |
| IfcOpenShell | **0.8.4** gebuendelt |
| Wand aus Draft-Linie 4000 mm, Breite 200, Hoehe 2800 | Volumen 2 240 000 000 mm^3 = 4000*200*2800 (exakt), `IfcType=Wall` |
| Level (`makeFloor`) + Building (`makeBuilding`) | erzeugt |
| IFC-Export (`importers.exportIFC.export`) | 2520 Byte, Schema **IFC4**, enthaelt IfcProject, IfcBuilding, IfcBuildingStorey, IfcWall (kein IfcSite) |
| IFC-Import (`importers.importIFC.insert`) | **schlaegt fehl:** `'Settings' object has no attribute 'USE_BREP_DATA'` (gleiche Ursache wie FreeCAD-Issue 33854; also auch unter 1.1.4, nicht nur 1.1.1) |
| NativeIFC (`nativeifc.ifc_tools`) | vorhanden (`create_document`, `convert_document`, `save`, `get_ifcfile`); Import-Pfad **nicht** geprueft |

`Arch.make*`-Funktionen in 1.1.4: make2DDrawing, makeAxis, makeAxisSystem, makeBuilding, makeBuildingPart,
makeComponent, makeCompoundFromSelected, makeCurtainWall, makeEquipment, makeFace, makeFence, makeFloor,
makeFrame, makeGrid, makeIfcSpreadsheet, makeMaterial, makeMultiMaterial, makePanel, makePanelCut,
makePanelSheet, makePipe, makePipeConnector, makeProfile, makeProject, makeRailing, makeRebar,
makeReference, makeRoof, makeSchedule, makeSectionPlane, makeSite, makeSpace, makeStairs,
makeStructuralSystem, makeStructure, makeTruss, makeWall, makeWindow, makeWindowPreset.

Konsequenz: IFC-**Export** ist auf 1.1.4 tragfaehig; IFC-**Import** ueber den Legacy-Importer ist es nicht.
Das Roundtrip-Kriterium (X-Vertrag) darf daher nicht auf dem Legacy-Import aufbauen (Entscheidung E3).

## Architektur (Vorschlag, mit Entscheidungen E1/E2)

- Addon: neues Modul `freecad_ai_bridge/bim_ops.py`; `import Arch` nur lazy innerhalb der Operationen, damit
  FreeCAD ohne Arch/BIM-Workbench unveraendert laeuft. Capabilities melden Arch- und IfcOpenShell-Version.
- Server: Werkzeuge mit Praefix `bim_`, eigenes Toolset `bim` in `OPTIONAL_TOOLSETS`
  ([schema.py](../src/freecad_mcp/schema.py)).
- **Migration (E1):** Der Default von `FREECAD_MCP_TOOLSETS` ist heute "alle Tools". Ein neues Toolset `bim` wuerde
  die Standard-Toolliste (194) still vergroessern. Vorschlag: `bim` ist **nicht** Teil des Defaults, nur mit
  `FREECAD_MCP_TOOLSETS=all,bim` bzw. `...,bim` aktivierbar, bis Stufe 14 abgenommen ist; `get_capabilities`
  nennt das Toolset. Danach neue Entscheidung ueber Default.
- Batch (`execute_batch`): nur Operationen erlaubt, die im Vertrag stehen; BIM-Erzeuger wie bestehende Erzeuger
  mit Ergebnisreferenzen und Rollback. Referenzen per Names (wie Draft), keine stillschweigende Neuzuordnung.

## Matrix

Zielstufen: 14a Struktur und Waende, 14b Oeffnungen, Platten, Dach, Treppen, 14c Raeume, Mengen, Bearbeiten,
Auswertung, 14d IFC-Export/Inspektion/Roundtrip, 14e Gesamtabnahme. Optionale Bauteile gesondert (14x).
Werkzeugnamen sind Vorschlaege; Gruppierung folgt `draft_create_element` (eine Familie mit `kind`).

### Gebaeudestruktur

| ID | Funktion | Arch-Quelle | Tool (Vorschlag) | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| B01 | Projekt, Site, Building, Level anlegen, Hierarchie | makeProject/makeSite/makeBuilding/makeFloor/makeBuildingPart | `bim_create_structure` | W | getestet (14a, 2026-12-02) | 14a | Hierarchie Project>Site>Building>Level lesbar; Level-Hoehen 0/3000 mm; Containment per Inspect |
| B02 | Elemente einem Level/Building zuordnen und loesen | Group/`Additions` | `bim_set_containment` | W | getestet (14a, 2026-12-02) | 14a | Zuordnung, Umhaengen, Undo/Redo; Ziel ist kein Level -> strukturierter Fehler |
| B03 | Achsen, Achssysteme, Raster | makeAxis/makeAxisSystem/makeGrid | `bim_create_axes` | W | getestet (14b-2 Achsen, 14b-3 Achssystem `bim_create_axis_system` und Raster `bim_create_grid` inkl. ungleiche Zellen `row_sizes`/`column_sizes`, 14c-4) | 14b | Achsabstaende gegen Sollmass; Wand daran ausrichtbar |
| B04 | Hierarchie lesen/inspizieren | Arch-Objekte | `bim_inspect` | R | getestet (14a, 2026-12-02) | 14a | begrenzte Antwort (kein Vollabzug): Typ, IfcType, Level, Host, Material, Mengen |

### Bauteile

| ID | Funktion | Arch-Quelle | Tool | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| B10 | Wand: aus Linie/Skizze/Draft-Wire (Mitte/links/rechts), aus zwei Punkten, aus Volumen | makeWall | `bim_create_wall` | W | getestet (14a; Ausrichtung Left einer +X-Basis liegt auf -Y) | 14a | gerade Wand 4000x200x2800 -> V=2.24e9 mm^3 (im Ist-Nachweis bestaetigt); Ausrichtung links/Mitte/rechts verschiebt Mittellinie um t/2 |
| B11 | Wandparameter nachtraeglich aendern (Breite, Hoehe, Ausrichtung, Basislinie) | Wall-Properties | `bim_edit_element` | W | getestet (14c-1: Wand/Struktur; Level-Edit offen) | 14c | Hoehe 2800->3000 -> V=2.4e9; Undo/Redo; schreibgeschuetzte/ungueltige Werte abgelehnt |
| B12 | Fenster/Tuer inkl. Preset und Wand-Host | makeWindow/makeWindowPreset | `bim_create_opening` | W | getestet (14b-1) | 14b | Oeffnung 1000x1200 in Wand t=200 reduziert V um 2.4e8 (Soll, in 14b zu verifizieren); Fenster ausserhalb Wand -> Fehler |
| B13 | Stuetze/Balken/Platte als Structure mit IfcType-Preset | makeStructure/makeProfile | `bim_create_structure_element` | W | getestet (14b-1) | 14b | Stuetze 300x300x3000 -> V=2.7e8; Platte 6000x4000x300 -> V=7.2e9 |
| B14 | Dach (aus Profil/Wire, Neigung) | makeRoof | `bim_create_roof` | W | getestet (14b-2/14b-3; Steigung ueber Rise run*tan(angle), je Kante inkl. Giebel 90 Grad) | 14b | Neigung 30 Grad: Flaechennormale gegen Soll; ungueltiges Profil -> Fehler |
| B15 | Treppe (Laenge, Breite, Stufenzahl) | makeStairs | `bim_create_stairs` | W | getestet (14b-2/14b-3; gerade und U-Treppe mit Zwischenpodest; Eck-/Wendeltreppen bietet Arch nativ nicht an = Grenze) | 14b | Stufenzahl/Hoehe gegen Level-Differenz; Steigung/Auftritt gemeldet |
| B16 | Gelaender (an Treppe), Zaun | makeRailing/makeFence | `bim_create_element` (`kind=railing`), `bim_create_specialist` (`kind=fence`) | W | getestet (1.1.4, 26.3.0) | 14x | Zaunvolumen exakt (Abschnitte um die Pfostenbreite gekuerzt), 3 Abschnitte / 4 Pfosten |
| B17 | Fassade/Vorhangwand, Panel, Frame | makeCurtainWall/makePanel/makeFrame | `bim_create_element` (`kind=curtain_wall|panel|frame`) | W | getestet (1.1.4, 26.3.0) | 14x | Panelvolumen exakt, Vorhangwand/Frame Ausdehnung und Volumen > 0 |
| B18 | Ausstattung, Equipment | makeEquipment | `bim_create_element` (`kind=equipment`) | W | getestet (1.1.4, 26.3.0) | 14x | Quadervolumen und Ausdehnung exakt |
| B19 | Fachbauteile: Truss, Pipe/PipeConnector, Rebar, StructuralSystem, PanelCut/PanelSheet | je make* | `bim_create_specialist` | W | getestet (MCP, 1.1.4, 26.3.0) | 14x | Rohr, Hohlrohr, Bewehrung, Tragwerk Sollvolumen exakt; Verbinder kuerzt Rohre; Binder Hoehe; Zuschnitt/Platte Masse und Fuellgrad; Fehlerfall ohne Reste; Undo/Redo |

### Raeume, Material, Bearbeitung

| ID | Funktion | Arch-Quelle | Tool | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| B20 | Raum aus Begrenzungen (Space) | makeSpace | `bim_create_space` | W | getestet (14c-2: Wandring/Solid; offener Ring -> Fehler) | 14c | Raum 5800x3800 innen -> Flaeche 22.04 m^2 gegen Soll; offene Begrenzung -> Fehler |
| B21 | Material und Mehrschichtmaterial zuweisen | makeMaterial/makeMultiMaterial | `bim_set_material` | W | getestet (14c-1) | 14c | Schichtdicken summieren auf Wandbreite; unbekanntes Material -> Fehler |
| B22 | IFC-Typ und IFC-Properties setzen/lesen | IfcType/IfcProperties | `bim_set_ifc` | W/R | getestet (14c-1; Wirkung im Export 14d offen) | 14c | IfcType-Aenderung wirkt im Export (14d); ungueltiger IfcType -> Fehler mit Auswahlliste |
| B23 | Host/Oeffnungs-Beziehungen verwalten (Additions/Subtractions) | Component | `bim_set_hosting` | W | getestet (14b-1) | 14b | Fenster loesen -> Wandvolumen wieder voll |
| B24 | Elemente loeschen mit Abhaengigkeiten (Fenster beim Loeschen der Wand) | -- | vorhandenes `delete_objects` + Vorschau | W | getestet (14c-2: BIM-Container zaehlen nicht als Abhaengigkeit, Wandbasis geht mit) | 14c | Vorschau nennt Folgeobjekte; Rollback bei Fehler |

### Auswertung und Ausgabe

| ID | Funktion | Arch-Quelle | Tool | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| B30 | Mengen (Flaeche, Volumen, Laenge, Anzahl) je Element/Level/Building | Shape/Component | `bim_quantities` | R | getestet (14c-1) | 14c | Summe Wandvolumen gegen Einzelvolumen; Soll analytisch |
| B31 | Schedule/Auswertung als Spreadsheet | makeSchedule | `bim_create_schedule` | W/R | getestet (14c-2: count/volume/length/area gegen B30; 14c-4: Zeilenfilter `kind`/`ifc_type`/`material`; IFC-Eigenschaften als Spalten nativ nicht moeglich = Grenze) | 14c | Zeilenzahl/Summen gegen Mengen B30 |
| B32 | Schnittebene und 2D-Ansicht | makeSectionPlane + TechDraw | `bim_create_section_plane`, `bim_create_section_view`, vorhandene `techdraw_*` | W | getestet (14c-2: Schnittregionen/-breite; 14c-4: `bim_create_section_view` = DrawViewArch auf TechDraw-Seite, nur in GUI-Sitzung gerendert) | 14c | Schnitt durch Wand zeigt Wandbreite 200; PDF/SVG ueber vorhandenen Export |
| B33 | Ansichten/Screenshot | vorhanden | `capture_view`, `set_view` | R | vorhanden | -- | Kern, keine Neuarbeit |

### IFC

| ID | Funktion | Quelle | Tool | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| B40 | IFC-Export (IFC4) | `importers.exportIFC` | `bim_export_ifc` | F | getestet (14d: IFC4, Hierarchie, Typen, Volumen gegen Modell, No-Clobber/Overwrite, Fehlerfaelle) | 14d | im Ist-Nachweis 2520 Byte/IFC4; Zielstufe: Entitaetenzahl je Typ gegen Modell, Hierarchie, Mengen; No-Clobber/Overwrite wie X |
| B41 | IFC-Datei inspizieren (ohne FreeCAD-Import): Schema, Entitaeten je Typ, Hierarchie, Mengen | IfcOpenShell (lesend) | `bim_inspect_ifc` | R/F | getestet (14d: Schema, Entitaeten je Typ, Struktur, Volumen; defekte Datei -> `invalid_ifc`) | 14d | Export aus B40 wird gelesen; defekte/fremde Datei -> strukturierter Fehler |
| B42 | IFC-Import in ein Dokument | Legacy-Importer defekt, NativeIFC ungeprueft | `bim_import_ifc` (NativeIFC, E3-Spike bestanden) | F | getestet (14d: geometry-only Projektobjekt, Volumen gegen IFC; Verlustliste im Ergebnis) | 14d | siehe E3; unzulaessige Konvertierung/Informationsverlust explizit melden (X) |
| B43 | IFC-Roundtrip (Export -> Inspect/Import -> Vergleich) | B40+B41(+B42) | `bim_export_ifc` + `bim_inspect_ifc` + `bim_import_ifc` | F | getestet (14d: Export -> Inspect -> Import, Volumen auf 0.5 % gleich; Import nur geometrisch) | 14d/14e | Entitaeten- und Mengenvergleich, Einheiten mm, Verlustliste |

## Referenzaufgaben

- **BA1 Raum mit Oeffnungen (14a-14c):** Level 0 (z=0) und 1 (z=3000); vier Waende t=200, h=2800 an
  einem Rechteck von 6000x4000 (Mittellinie), Platte 6000x4000x300, ein Fenster 1000x1200 und eine
  Tuer 900x2100 in verschiedenen Waenden. Soll: Einzelwand 4000 lang V=2.24e9 mm^3; Fenster-/Tueroeffnungen
  mit Void 1000*1200*200=2.4e8 bzw. 900*2100*200=3.78e8 mm^3 (in 14b gegen reale Arch-Booleans zu verifizieren,
  sonst Soll mit Begruendung korrigieren). Bearbeiten: Wandhoehe 2800->3000, Fenster verschieben.
- **BA2 Zweigeschoss (14b/14c):** BA1 plus Obergeschoss, Treppe, Dach, Raum je Level, Schedule.
- **BA3 IFC-Export/Inspektion (14d):** BA1/BA2 nach IFC4, Entitaeten und Mengen ueber `bim_inspect_ifc`
  gegen das Modell vergleichen, Datei erneut inspizieren.

## Abnahmekriterien (gelten zusaetzlich zu G)

- Alle BA ohne `execute_python` ueber den echten MCP-Transport, `raw_python=false`.
- Erstellen, Bearbeiten, Fehlerfaelle (ungueltige Referenz, falscher Typ, Wand ohne Basis, Fenster ohne
  Host, Raum ohne geschlossene Begrenzung), Undo/Redo, Rollback ohne Teilmodelle, Speichern, FCStd-Reopen,
  zweite Aenderung nach Reopen (wie A1-A3).
- Analytische Soll-Volumina/-Flaechen/-Hoehen mit Toleranzen aus G; Mengen B30 stimmen mit Einzelmessung.
- Fremddokument-Isolation und Batch-Rollback mit zwei Dokumenten fuer mindestens `bim_create_wall`.
- Toolschema-/Vertragstests (Pflichtfelder, Argumentweitergabe, Toolset-Gating `bim`), `get_capabilities`
  meldet Arch/IfcOpenShell-Version und fehlende Module als strukturierte Antwort statt Absturz.
- IFC: Export gueltig (IfcOpenShell oeffnet, Schema IFC4), Hierarchie/Typen/Mengen gegen Modell, Verlust-
  und Versionsgrenzen in CONTRACTS dokumentiert. Roundtrip-Zusage nur im Umfang, den E3 festlegt.
- Regression: bestehende Gates (`--stage12-only` 50/50) bleiben unveraendert gruen; Toolzahl im Default
  bleibt 194 (E1).

## Zur Bestaetigung (offene Entscheidungen)

- **E1 Toolset/Default: BESTAETIGT (2026-12-02, Benutzer): `bim` ist opt-in und nicht im Default.** `all` bleibt
  "alle bisherigen Sets" (194 Tools); BIM nur ueber `all,bim` oder `bim`. Umsetzung als erster Schritt von 14a in einem neuen Chat.
  Hinweis: Ein paralleler Chat prueft, ob FEM ebenfalls als opt-in Toolset integriert werden kann; die Toolset-Mechanik
  (`enabled_toolsets`, Bedeutung von `all`) sollte dann einheitlich fuer opt-in Sets (bim, ggf. fem) entschieden werden.
- **E2 BESTAETIGT (2026-12-02):** 14a-14e im Kern (B01-B04, B10-B15, B20-B23, B30-B32, B40-B43); B16-B19 als 14x
  spaeter/optional, Rebar/Pipe/Truss nicht im Kern.
- **E3 BESTAETIGT (2026-12-02): NativeIFC-Spike in 14d.** Legacy-Importer ist auf 1.1.4 defekt. Spike prueft den
  NativeIFC-Importpfad; sein Ergebnis entscheidet ueber die Import-Zusage. Rueckfall: nur Export plus lesende
  `bim_inspect_ifc`, Import ausdruecklich nicht zugesagt. Eigener IfcOpenShell-Reader (c) nicht geplant.
- **E4 BESTAETIGT (2026-12-02): IFC4.** IFC2x3/IFC4.3 nicht zugesagt.
- **Alle Entscheidungen E1-E4 sind bestaetigt; 14a kann in einem neuen Chat starten.**

## Nachweisstatus

Nur Plan und Ist-Probe. Nichts implementiert, keine Tools registriert, kein MCP-Gate, keine Aenderung an
Server oder Addon. Die Probe lief in einem getrennten `freecadcmd`-Prozess; die Benutzer-GUI-Sitzung wurde
nicht beruehrt. Naechster Einstieg: Entscheidungen E1-E4 klaeren, dann 14a (B01, B04, B10).
