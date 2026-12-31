# FreeCAD MCP Server

<p align="center">
  <a href="https://x.com/JakobThiessen"><img src="https://img.shields.io/badge/X-Follow-000000?style=for-the-badge&logo=x&logoColor=white" alt="X"></a>
  <a href="https://www.linkedin.com/in/jakob-thie%C3%9Fen-06369038a"><img src="https://img.shields.io/badge/LinkedIn-Profile-blue?style=for-the-badge" alt="LinkedIn"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases/latest"><img src="https://img.shields.io/github/v/release/JakobThiessen/FreeCad_MCP_Server?sort=semver&label=release&style=for-the-badge" alt="Release"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases"><img src="https://img.shields.io/github/downloads/JakobThiessen/FreeCad_MCP_Server/total?style=for-the-badge" alt="Downloads"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJakobThiessen/FreeCad_MCP_Server%2Ftraffic-data%2Fbadge-clones.json&style=for-the-badge" alt="Clones"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/JakobThiessen/FreeCad_MCP_Server?style=for-the-badge" alt="MIT license"></a>
  <a href="#freecad-versionen"><img src="https://img.shields.io/badge/Windows-Referenz-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows"></a>
  <a href="#linux"><img src="https://img.shields.io/badge/Linux-getestet%20(WSL2%20%2F%20Ubuntu%2024.04)-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"></a>
</p>

[English](README.md) | **Deutsch**

Ein MCP Server der Claude (und andere AI-Assistenten) direkt mit einer laufenden FreeCAD-Instanz verbindet: 233 Werkzeuge fuer Dokumente, Parameter, Geometrieauswahl, Messung, Sketcher, Part, PartDesign, native Assembly, TechDraw, Draft, Mesh und Austausch. Die vereinbarten CAD-Aufgaben lassen sich ueber strukturierte Werkzeuge erledigen, ohne Python zu schreiben. Er deckt den vereinbarten Kernumfang ab, nicht saemtliche Workbenches oder Funktionen.

<p align="center"><img src="docs/media/flange-shaft.gif" alt="Flanschwelle Schritt fuer Schritt per MCP-Aufruf aufgebaut: Profil, Revolution, Verrundungen, Fasen, Sicherungsringnut, Passfedernut, Senkbohrungen, Polarmuster" width="640"></p>
<p align="center"><sub><b>Flanschwelle</b> (118 mm, Flansch Ø60), ausschliesslich mit MCP-Werkzeugen gebaut: Profilskizze, Revolution, Verrundungen/Fasen, Nut, Passfedernut, Senkbohrungen und Polarmuster.</sub></p>

<table>
  <tr>
    <td><img src="docs/media/build-housing.gif" alt="Skizze, Pad, Pocket und Bohrungen per MCP-Aufruf erzeugt" width="420"></td>
    <td><img src="docs/media/parametric-edit.gif" alt="Aenderung von Tabellenparametern aktualisiert das PartDesign-Modell" width="420"></td>
  </tr>
  <tr>
    <td><img src="docs/media/techdraw-views.gif" alt="TechDraw-Seite mit Drauf-, Vorder-, Seitenansicht und Schnitt aus dem Modell" width="420"></td>
    <td><img src="docs/media/assembly-joints.gif" alt="Native Assembly mit Drehgelenk und Schubgelenk in Bewegung" width="420"></td>
  </tr>
</table>

<sub>Alle vier Demos entstanden ausschliesslich mit den strukturierten MCP-Werkzeugen (keine Python-Ausfuehrung): Gehaeuseaufbau, Parameteraenderung, TechDraw-Ansichten, Baugruppengelenke. Frames stammen aus `capture_view` und `techdraw_export_page`; siehe [docs/media/README.md](docs/media/README.md).</sub>

**Wichtig zu wissen**

- Batches: `execute_batch` fuehrt 1..100 Schritte aus 27 erlaubten Operationen (ein ganzes PartDesign-Teil: Variablen, Body, Bezugselemente, Skizze, `sketch_add_profile`, Pad, Pocket, Revolution, Groove, Hole, Loft, Muster) aus; atomar in einem Dokument, mit explizitem Teilstatus ueber mehrere Dokumente. `get_capabilities` meldet Versionen und Funktionen.
- Speichern und Loeschen: `save_document_safe` / `close_document_safe` verwenden (bestehende Dateien verlangen `overwrite=true`). `delete_object` lehnt referenzierte Objekte ab; dafuer `preview_delete` und `delete_objects` mit bestaetigter Menge nutzen.
- Die geometrische Auswahl ist revisionsgeprueft. Nach Modellaenderungen Auswahlen, Supports und Zielflaechen neu abfragen; bei `stale_selection` erneut geometrisch suchen. Alte EdgeN/FaceN-Strings haben keinen Revisionsschutz.
- Sketch-Koordinaten sind lokal XY. Part-Ableitungen (Offset, Schnitte usw.) sind statisch und werden bei Quellaenderungen nicht parametrisch nachgerechnet.
- Kollisions- und Kontaktpruefungen sind statisch; es gibt keine kontinuierliche Kollisions- oder Sicherheitszusage. Gueltige CAD-Geometrie sagt nichts ueber Festigkeit oder Fertigbarkeit aus.
- Freie Python-Ausfuehrung ist im Normalmodus deaktiviert.

## Ausprobieren

Nach dem Verbinden zum Beispiel:

> Konstruiere ein Gehaeuse 100 x 70 x 40 mm mit verschraubtem Deckel (M3), setze ein 12-mm-Kabelloch in eine Seitenwand, zeige mir einen Schnitt und speichere es.

Die KI nutzt `partdesign_enclosure`, eine Skizze mit Pocket, `capture_view` mit `section` und `save_document_safe`.
Alle Masse bleiben in einem VarSet: "mach es 20 mm laenger" aendert Unterteil und Deckel gemeinsam.

**Demos:** sieben ausführbare Beispiele (Gehäuse, FEM-Vergleich, Fräsen, BIM, Schraubstock, Schritt für Schritt, Zykloidgetriebe) liegen in [demos](demos/README.de.md).

<p align="center"><img src="demos/07_cycloidal_drive/preview.gif" width="560" alt="Ein Zykloidgetriebe 19:1 aus 71 Bauteilen wird montiert und dreht sich, gebaut über MCP-Tools"></p>
<p align="center"><b>Zykloidgetriebe 19:1 für NEMA 23:</b> 71 Bauteile, auf Kollisionen und freie Montagewege geprüft, mit neun
Fertigungszeichnungen, Stückliste, Fräsprogrammen und Festigkeitsrechnung. Noch nicht gebaut. <a href="demos/07_cycloidal_drive/README.md">Zur Demo (Englisch)</a></p>

<p align="center"><img src="demos/06_step_by_step/preview.gif" width="400" alt="Ein Flansch entsteht Schritt für Schritt über MCP-Tools">
<img src="demos/05_vise/motion.gif" width="426" alt="Eine Schraubstock-Baugruppe schließt sich, auf Kollisionen geprüft"></p>

**Stand:** Version 2.8.0 (Bridge-API 1.0.0), Referenzlaufzeit FreeCAD 1.1.4; FreeCAD 26.3.0 ist ebenfalls geprueft (Windows und Linux/WSL2). Neu in 2.8.0: Zeichnungsprüfung, Freiformfläche aus Punkten, CAM-Abtragssimulation, FEM-Kontakt, Vorschlag zur Biegereihenfolge, USD- und Rhino-Netzaustausch (229 Standard-Tools; siehe [Release-Text](docs/RELEASE_2.8.0.md)). Auf `main`, noch nicht veröffentlicht: abrufbare Skills, Konfigurationen und Parameter, Ausdrücke beim Erzeugen, änderbarer Text, Freiform-Kurvennetze und Führungskurven, Flächen ändern, Scan-Anpassung und Krümmungsanalyse (233 Standard-Tools). Versionsverlauf: [CHANGELOG.md](CHANGELOG.md) und die Release-Texte in [docs](docs/); Umstieg von 1.x siehe [Umstieg von 1.x](#umstieg-von-1x).
Details: [CHANGELOG.md](CHANGELOG.md), [docs/CONTRACTS.md](docs/CONTRACTS.md), [docs/COVERAGE.md](docs/COVERAGE.md), [memory.md](memory.md); verbleibende Grenzen: [Offene Punkte](#offene-punkte-und-roadmap).

## Umstieg von 1.x

1. Addon und Host-Paket gemeinsam aktualisieren, danach FreeCAD und den MCP-Client neu starten.
2. Bei jedem Aufruf, der an einem Dokument arbeitet, `doc_name` angeben (der Name aus der Antwort von `create_document` / `open_document`). Ersatzweise wird nie das aktive Dokument genommen. `save_document` und `close_document` nehmen `doc_name` statt `name`.
3. Ergebnisse aus `structuredContent.data` lesen. Jedes Tool liefert `contract_version` `2.0`, `status`, `data`, `references`, `warnings` und `error`; der erste Textblock enthält dasselbe JSON, Bilder folgen danach. `list_objects` liefert `data.objects`.
4. Fehler an `isError` erkennen, die Ursache steht in `error.code`.

Einzelheiten und Felder je Tool: [docs/V2_CONTRACT.md](docs/V2_CONTRACT.md).

## FreeCAD-Versionen

**FreeCAD 26.3.0 (finales Release 2026-12-03) ist seit 1.2.0 ebenfalls geprueft:** mit 2.2.0 besteht der parallele Stage-12-Lauf 66/66 und die native Suite 145/145 auf 26.3.0 und 1.1.4, jeweils unter Windows und Linux (WSL2); BIM-/FEM-/CAM-Gates und Vertraege bestehen auf beiden. Patch-Releases wie 26.3.1 sind erst nach eigener Pruefung abgedeckt.

Referenz- und Ziel-Laufzeit ist **FreeCAD 1.1.4** (Sicherheitsfixes fuer
FCStd-Dateien); seit Wartungsschritt W2 (2026-11-11) ist dies die einzige
zugesagte Version. FreeCAD 1.1.1 ist **frueher geprueft** (Stufen 1-12a bis
2026-10-10), wird aber nicht mehr zugesagt oder nachgetestet. Die Capabilities
melden die Draft-/Mesh-/Austausch-/TechDraw-Zeichnungsfunktionen weiter fuer beide
Patches (`tested_versions` 1.1.1 und 1.1.4), andere Patches melden `false`.

| Funktion | 1.1.4 (zugesagt) | 1.1.1 (frueher geprueft) |
|---|---|---|
| `techdraw_scrub_edges` | geprueft | **geht nicht** (`unsupported_feature`, native API fehlt) |
| TechDraw (uebrige 14 Tools) | geprueft | geprueft |
| Draft, Mesh, Austausch (12 Tools), STEP-Schemawahl | geprueft (W2) | geprueft |
| Alle uebrigen Tools | geprueft (W2: native 60/60, `--stage12-only` 30/30) | geprueft |

Legende: **geht nicht** = Funktion auf dieser Version nicht verfuegbar.
Bekannte 1.1.4-Eigenheiten (W2): Undo/Redo/Rollback korrigieren eine native
Endpunktverschiebung von Draft-Wires; das aktive Dokument ist GUI-eigener
Zustand und kann nach kurz inaktivem Hauptfenster zurueckspringen. Details in
[docs/CONTRACTS.md](docs/CONTRACTS.md).

## Linux

**Status:** getestet unter Ubuntu 24.04 in WSL2 mit dem FreeCAD-1.1.4-AppImage (Python 3.12, `mcp` 2.3.0). Windows bleibt die Referenzplattform; eine native Linux-Maschine, Flatpak, Distributionspakete und macOS wurden **nicht** getestet.

| Prüfung unter Linux | Ergebnis |
|---|---|
| `--stage12-only` (alle 50 Gates, Normalmodus, echter MCP-Transport) | bestanden (1 h 02 min) |
| `stage12c_operations.py` (Installation/Update, Prozessverlust, Timeout) | bestanden (3 Phasen) |
| `--stage10a-render` (PDF/SVG-Render-Prüfungen) | bestanden |
| Headless auf virtuellem Display (Xvfb): contracts, 4a, 6, 9, 10a-render, 11a, 11bc | bestanden |
| `freecad-mcp doctor`, `install-addon` (Standardpfad gefunden), Host-Tests | bestanden (78/78) |

```bash
# AppImage ohne FUSE: einmal entpacken, dann die GUI starten (das Addon startet die Bridge auf Port 9875)
./FreeCAD_1.1.4-Linux-x86_64-py311.AppImage --appimage-extract
./squashfs-root/AppRun &            # FreeCAD einmal starten, damit ~/.local/share/FreeCAD/v1-1 existiert

pipx install .                      # oder: pip install -e . in einer venv
freecad-mcp install-addon           # -> ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge (oder --target)
freecad-mcp doctor
```

- **Addon-Ordner:** `FreeCAD.getUserAppDataDir()` lieferte `~/.local/share/FreeCAD/v1-1/`. `install-addon` nutzt ihn automatisch, wenn genau ein Ordner `FreeCAD/v1-1` existiert; sonst `--target` angeben.
- **Ohne Display (Server, CI):** virtuelles Display starten und FreeCAD darauf ausführen, z. B. `Xvfb :99 -screen 0 1280x1024x24 +extension GLX &` und `DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ./squashfs-root/AppRun`. Qts Plattform `offscreen` ist **nicht** geeignet: Sie hat keinen OpenGL-Kontext, Screenshots und 3D-Ansichten schlagen fehl (zudem erzwingt `AppRun` des AppImage `QT_QPA_PLATFORM=xcb`).
- **Tests unter Linux:** `pip install pymupdf==1.28.2` (TechDraw-Render-Gate). `stage12c_operations.py` braucht `FREECAD_TEST_EXE` (z. B. `squashfs-root/AppRun`) und `FREECAD_12C_OLD_PYTHON` (venv mit `mcp[cli]==1.30.0` für den alten Referenz-Host) und darf nicht als root laufen. Jeden `--stage12-only`-Lauf auf einer frischen FreeCAD-GUI starten und deren Fenster während der Tests nicht bedienen.
- **Plattformunterschied (Solver):** Der native Assembly-Solver entscheidet bei genau +-90 Grad Offset-Rotation den Gleichstand unterschiedlich (Windows +90, Linux -90, beides gültige gespiegelte Lösungen); der Test akzeptiert beide, andere Winkel sind identisch.

## Betrieb ohne Fenster

```bash
freecad-mcp headless                                   # sucht freecadcmd, Port 9875
freecad-mcp headless --freecad <Pfad zu freecadcmd oder AppRun> --port 9876
```

Der Befehl laesst die Bridge in `freecadcmd` laufen, bis er mit Strg+C beendet wird; MCP-Server und Client wie gewohnt. Modellieren,
Dokumente, Messen, TechDraw-Seiten und Masse, FEM, CAM und Datei-Export funktionieren. Alles, was ein Fenster braucht, wird mit
`gui_required` abgelehnt: Bilder und 3D-Ansicht, Farben und Transparenz, TechDraw-Export, Berichtsansicht. STEP wird ohne Farben
geschrieben und gelesen, Freigabedialoge (`FREECAD_MCP_CONFIRM`) gelten immer als abgelehnt, das CAM-Dressup Lead-in/out und die
Groesse von Draft-Texten sind nicht verfuegbar. Geprueft mit FreeCAD 1.1.4 und 26.3.0 unter Windows und Linux.

## Normaler Betrieb

Freie Python-Ausfuehrung ist standardmaessig gesperrt, auch fuer direkte RPC-
`execute`-Aufrufe. `execute_python` bleibt als kompatibler Toolname registriert,
ist aber kein CAD-Ausweg. Strukturierte Tools laufen ueber die GUI-Queue und
die Modul-/Funktionsallowlist. Loopback ist keine Authentifizierung oder Sandbox;
nur vertrauenswuerdige lokale Clients und Dokumente verwenden.

Entwicklermodus verlangt vor dem Start der FreeCAD-Bridge exakt
`FREECAD_MCP_ALLOW_RAW_PYTHON=1`; fehlend, `0` oder `true` schalten ihn nicht ein.
Das ist freie Codeausfuehrung mit Prozessrechten, keine Sandbox. Fuer normalen
Betrieb Variable entfernen oder `0` setzen und `get_capabilities` pruefen:
`features.raw_python_enabled=false`, `options.normal_mode.raw_python_disabled=true`.
Eine bestehende Benutzersitzung nicht ungefragt neu starten.

Addon und Hostpaket nur nach Zustimmung gemeinsam aktualisieren, anschliessend
einen neuen MCP-Prozess starten und Capabilities sowie geladene Pfade/Hashes
pruefen: `get_capabilities` liefert `bridge_install` (Pfad, SHA-256 des geladenen Addons) und
`compatibility` (`match`/`mismatch` mit Warnung, wenn Host und Addon verschiedene Bridge-Versionen haben).
Der Zyklus (Wheel + Addon-Kopie in einem TEMP-Mod-Ordner, nativer Autostart, Update, Rueckrollen, MCP-Neustart,
Timeout, GUI-Prozessverlust) ist mit `.venv\Scripts\python.exe -B tests\stage12c_operations.py` reproduzierbar (nur TEMP,
eigene GUI-Prozesse). Keine automatische Installation. Update: FreeCAD schliessen, Addon-Ordner ersetzen
(alte Kopie loeschen, neue kopieren), Host mit `pip install --upgrade` aktualisieren, FreeCAD und MCP-Client neu starten.
### Die KI kontrolliert ihre Arbeit

`capture_view` liefert Bilder, die die KI ansehen kann: beliebige Blickrichtung, Schnitt mit farbigen Schnittflaechen (`section`), einzelne Objekte
(`objects`) und eine TechDraw-Seite mit Rahmen und Schriftfeld (`page_name`). Einfach verlangen, z. B. "zeig mir einen Schnitt durch die Mitte".

### Empfehlung: kleinere Toolliste mit `basic`

Wer vor allem normale Teile baut, sollte **`FREECAD_MCP_TOOLSETS=basic`** setzen: Die KI bekommt 45 Tools (rund 0,10 MB Schema) statt 233 (rund
0,56 MB). Clients, die alle Tools vorab laden (z. B. Claude Desktop), verbrauchen dann deutlich weniger Kontext und finden leichter das passende Tool.
Clients, die Schemas erst bei Bedarf laden, gewinnen wenig. In den Server-Eintrag aufnehmen und den MCP-Client neu starten:

```json
"env": { "FREECAD_MCP_TOOLSETS": "basic" }
```

Standard bleibt "alle Tools". Dabei bleiben oder Sets ergaenzen (`basic,sketch`, `basic,assembly`, `basic,techdraw`), wenn gebraucht wird, was in
`basic` fehlt: Part-Modellierung, Baugruppen, Zeichnungen, Draft, Mesh, Spreadsheet und Variablen, Expressions, Messen. Die Auswahl gilt ab dem Start
des MCP-Servers, nicht mitten im Gespraech; der Server sagt der KI, welche Tools nicht geladen sind.

#### Suchmodus: `search`

`FREECAD_MCP_TOOLSETS=search` (auch `search,bim`, `search,fem,cam`) listet etwa 60 Tools (0,13 MB statt 0,40 MB Schema): die
`basic`-Auswahl, alle Tools, die löschen oder überschreiben, sowie `find_tools` und `call_tool`. Alle übrigen Standard-Tools und die
genannten Opt-in-Sets bleiben nutzbar: Die KI findet sie mit `find_tools` und startet sie mit `call_tool`, mit denselben
Argumentprüfungen wie beim direkten Aufruf. Löschende Tools laufen nie über `call_tool`, die Rückfrage des Clients nennt sie also
immer beim Namen. Ob ein Modell damit genauso treffsicher das richtige Tool findet, ist nicht gemessen; der Standard bleibt gleich.

`FREECAD_MCP_TOOLSETS` (optional, Umgebung des MCP-Prozesses) begrenzt die angebotene Toolliste, z.B. `core,sketch,partdesign`
(Toolsets: `core` immer, `sketch`, `part`, `partdesign`, `assembly`, `techdraw`, `draft`, `mesh`; unbekannter Name -> Startfehler; Standard
leer/`all` = alle 233 Tools). Die vollstaendige Toolliste ist ca. 0,5 MB Schema; `core` allein sind 82 Tools.
`FREECAD_MCP_TOOLSETS=basic` laedt eine Auswahl von 45 Tools fuer normale Teile (Dokumente, Stapel, Profilskizzen, PartDesign, Auswahl, STEP/STL) ohne `core`;
ganze Sets lassen sich ergaenzen (`basic,sketch`, `basic,assembly`). Ist nur ein Teil der Standard-Tools geladen, sagt der Server der KI in den MCP-Instructions und in
`get_capabilities` (`host_toolsets.not_loaded`), was fehlt und wie man es dazuschaltet; dafuer muss der MCP-Server neu starten. `execute_batch` nimmt weiterhin seine
Part-Operationen an.
Opt-in-Toolsets gehoeren nie zum Standard oder zu `all`; sie werden ausdruecklich genannt: `FREECAD_MCP_TOOLSETS=all,bim` fuegt die
25 BIM/Arch-Tools zu den 233 hinzu (258 insgesamt; Praefix `bim_`: Struktur, Waende, Oeffnungen, Dach, Treppen, Achsen/Raster, Raeume, Mengen, Liste,
Schnittebene/-ansicht, IFC-Typ/Eigenschaften, Materialien, IFC4-Export/-Inspektion/-Import; IFC-Import als ein Geometrieobjekt oder mit `separate_elements` je Element (nicht parametrisch); `bim_create_element` liefert Vorhangfassaden, Gelaender, Paneele, Rahmen und Ausstattung,
`bim_create_specialist` Zaun, Binder, Rohre, Bewehrung und Plattenteile). Details und Abnahme: [docs/BIM.md](docs/BIM.md).
`FREECAD_MCP_TOOLSETS=all,fem` fuegt 13 FEM-Tools hinzu (246 insgesamt; `all,bim,fem` = 271): Analyseaufbau, Gmsh-Vernetzung, CalculiX-Solver-Job und
Ergebnisauswertung fuer statische Analysen (auch grosse Verformungen und Plastizitaet), Eigenfrequenzen, lineares Beulen, stationaere und instationaere Waerme mit Waermespannung, verklebte Teile (FreeCAD FEM, Einheiten mm/N/MPa). Ergebnisse sind Solver-Beobachtungen, keine Festigkeitsfreigabe.
Details und Abnahme: [docs/FEM.md](docs/FEM.md).
`FREECAD_MCP_TOOLSETS=all,procurement` fuegt 3 Beschaffungs-Tools zu den 233 hinzu (236 insgesamt; `procurement` allein = 85 Tools: `core` plus 3; alle Opt-in-Sets zusammen `all,bim,fem,procurement` = 274):
Stuecklistenpruefung, Summen und Kopie in ein Spreadsheet (siehe "Eigenschaften und Stueckliste" unten, [docs/BOM.md](docs/BOM.md)).
`FREECAD_MCP_TOOLSETS=all,coordination` fuegt 4 Koordinations-Tools hinzu: Dokumentsperren und Aktivitaetsprotokoll (234 insgesamt; siehe "Mehrere Agenten auf einer FreeCAD-Instanz"). Alle fuenf Opt-in-Sets zusammen (`all,bim,fem,procurement,cam,coordination`) ergeben 287 Tools.
`FREECAD_MCP_TOOLSETS=all,cam` fuegt 13 CAM-Tools hinzu (246 insgesamt; `cam` allein = 95 Tools; alle Opt-in-Sets zusammen `all,bim,fem,procurement,cam` = 287): Fraes-Jobs mit Aufspannungen (G54-G59), Werkzeugcontroller, 2.5D-Operationen (Profil, Tasche, Planen, Bohren, Helix, Adaptiv, Nut, V-Carve, Entgraten, Gewindefraesen, Gravur) plus 3D-Oberflaeche mit Kugelfraeser, Dressups (Haltestege, Rampe, An-/Abfahren, Dogbone, Boundary, ...), Pruefung und G-Code-Export fuer GRBL. Je FreeCAD-Version verifizierte Postprozessoren stehen in `get_capabilities` (`cam_runtime.verified_postprocessors`); andere Posts exportieren mit Warnung. Waterline (Konturen konstanter Z-Hoehe, `kind: waterline`, OpenCAMLib liegt FreeCAD bei) seit 2026-12-21. Gewindebohren (`kind: tapping`) nur auf FreeCAD 1.1 mit den Posts `linuxcnc` oder `fanuc` (GRBL hat keine Festzyklen; die Posts von FreeCAD 26.3.0 schreiben einen falschen Vorschub). Abtragssimulation: `cam_check` mit `simulate` (Hoehenfeld, nicht an der Maschine geprueft). Nicht umgesetzt: mehrachsig, Maschinenanbindung. Erzeugter G-Code ist **nicht maschinengeprueft**. Details und Abnahme: [docs/CAM.md](docs/CAM.md).
`FREECAD_MCP_TOOLSETS=all,sheetmetal` fuegt 12 Blech-Tools hinzu (239 insgesamt): Praegungen aus einem Werkzeugkoerper, eine Biegetabelle mit Winkel, Radius, Richtung, Zuschlag und CSV-Export, Grundblech oder Kantprofil aus einer Skizze, fertige Grundformen (L, U, Wanne, Hut, Kasten), Umwandlung eines Volumenkoerpers in ein Blechteil, Aufreissen, Eckfreischnitt, Ausschnitte ueber die Biegung, Laschen (mit Gehrung und Freischnitt), Umschlaege (flach, offen, Tropfen, gerollt), Kanten an einer Skizzenlinie und die Abwicklung mit DXF-Export (k-Faktor oder Materialtabelle). Sie rufen die fremde [SheetMetal-Workbench](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1) auf, die du einmal ueber FreeCADs Addon-Manager installierst; automatisch wird nichts geladen. Geprueft mit SheetMetal 0.8.31. Das Zuschnittmass haengt vom k-Faktor ab: beim Biegebetrieb erfragen. Bei einer Materialtabelle rechnet die Workbench nur mit installiertem `networkx` zwischen den Zeilen; sonst (FreeCAD wie ausgeliefert unter Windows) nimmt sie die naechsthoehere Zeile, ausgewiesen als `table_rule`. Anleitung mit Formeln und Grenzen: [docs/SHEETMETAL.md](docs/SHEETMETAL.md).
`FREECAD_MCP_TIMEOUT_SECONDS` (0,1..3600, Standard 30) setzt das Transport-Timeout des MCP-Prozesses; nach einem Timeout ist der
Ausgang unbekannt (kein automatischer Retry), nach GUI-Verlust sind alte Job-IDs `unknown`.

Reproduzierbarer Teiltest gegen eine eigene leere GUI aus
[tests/start_bridge.FCMacro](tests/start_bridge.FCMacro): expliziten freien
`FREECAD_TEST_PORT` fuer Makro und Host setzen, Raw-Python deaktivieren, getrennte
TEMP-Konfigurationen/Ready-Datei verwenden und
`.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only` ausfuehren.
Berichte, CAD-Dateien und Bilder entstehen unter TEMP; `success=true` dieses
Runners bedeutet nur dessen 15 Gates, nicht alle Varianten V. Neue Chats pruefen
Prozess, Port und Interpreter neu. Details und offene Gates: [memory.md](memory.md). Einrichtung, Client-Konfigurationen (Claude Desktop, Claude Code, VS Code, Cursor, uvx) und Beispielablaeufe: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

**Schnellerer Gesamtlauf (parallele Instanzen):** `python tests/run_stage12_parallel.py --freecad <Pfad zur FreeCAD-GUI> [--workers 3] [--passes 2]`
startet N isolierte FreeCAD-GUI-Instanzen (eigenes Profil, eigener Port, eigene Ready-Datei, Raw-Python aus, Popup-Benachrichtigungen aus) und verteilt die
25 Gates x 2 Durchgaenge nach gemessener Dauer darauf (`--gates a,b` fuer eine Teilmenge, `--passes 1` fuer Zwischenpruefungen, `--weights report.json` verfeinert die
Verteilung). Jeder Worker fuehrt `mcp_smoke.py --stage12-only --stage12-tasks=1:gate,2:gate,...` aus und schliesst vor jedem Gate uebrig gebliebene Dokumente; der Treiber fuehrt die Berichte
zusammen, Exit-Code 0 nur bei 50 bestandenen Aufgaben. Gemessen mit 3 Workern auf einem 4-Kern-Laptop: FreeCAD 26.3.0 etwa 32 min, Linux/WSL2 1.1.4 etwa 23 min
(seriell: 90-160 min). Zwischenpruefungen duerfen mit einem Durchgang laufen; die Freigabepruefung behaelt beide Durchgaenge. Der Bericht nennt Sekunden je Gate und je Tool.

## Architektur

```
Claude (VS Code / Desktop)
    │ stdio (JSON-RPC / MCP Protocol)
    ▼
MCP Server (Python, MCP SDK 2.x)         ← src/freecad_mcp/
    │ XML-RPC (localhost:9875)
    ▼
FreeCAD Addon (Workbench)            ← freecad_addon/
    │ Queue → GUI Thread (QTimer)
    ▼
FreeCAD GUI (Live Updates!)
```

## Installation

### Schnellinstallation (ohne Repo-Klon)

Voraussetzung: Python 3.10+ und [pipx](https://pipx.pypa.io/) (oder [uv](https://docs.astral.sh/uv/)). FreeCAD vorher schließen.

```bash
pipx install freecad-mcp-server      # installiert den Host (stdio-MCP-Server)
freecad-mcp install-addon            # kopiert das FreeCAD-Addon in den Mod-Ordner
freecad-mcp doctor                   # prüft Addon-Hash, Versionen und Bridge-Verbindung
freecad-mcp setup claude-desktop     # trägt den Server in den Client ein (auch: claude-code, cursor, vscode)
freecad-mcp print-config             # oder Eintrag ausgeben und selbst einfügen
```

> Auf [PyPI](https://pypi.org/project/freecad-mcp-server/) liegt das letzte Release. Den neueren Stand von `main` installiert
> `pipx install .` in einem Klon; danach auch `freecad-mcp install-addon` erneut ausführen.

- `install-addon` schreibt nach `%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge` (Windows, FreeCAD 1.1); unter Linux nach `~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge`, wenn genau ein Ordner `FreeCAD/v1-1` existiert (mit dem AppImage geprüft, siehe [Linux](#linux); macOS-Pfade ungeprüft), sonst `--target` angeben. Mit `--target <Mod-Ordner>` anderer Ort, `--dry-run` zeigt nur an, `--force` installiert eine identische Kopie neu oder ersetzt einen fremden Ordner. Eine vorhandene Kopie wird ersetzt; SHA-256 von alter und neuer Kopie werden gemeldet und die Kopie geprüft. Läuft FreeCAD, erscheint eine Warnung; danach FreeCAD neu starten.
- `doctor` vergleicht das mitgelieferte Addon, die installierte Kopie und (bei laufendem FreeCAD) die geladene Bridge (`get_capabilities.bridge_install`) und meldet Bridge-API 1.0.0, `mcp`-SDK und FreeCAD-Version. Optionen: `--target`, `--host`, `--port`, `--json`. Exit-Code 1 bei Abweichung oder fehlendem Addon; fehlende Bridge-Verbindung ist nur eine Warnung.
- `print-config` gibt den MCP-Client-Eintrag mit dem installierten Starter aus; `print-config --uvx` liefert stattdessen einen Eintrag mit `uvx --from freecad-mcp-server freecad-mcp` (Addon dann mit `uvx --from freecad-mcp-server freecad-mcp install-addon`).
- `setup <Client>` schreibt den Eintrag `freecad` in die Benutzerkonfiguration von Claude Desktop, Cursor oder VS Code (andere Einträge bleiben, die alte Datei bleibt als `.bak`, ein abweichender Eintrag braucht `--force`, `--dry-run` zeigt nur an). Für Claude Code wird der Befehl `claude mcp add` ausgegeben.
- **Addon ohne Host-Paket:** Das Repository enthält eine `package.xml` und kann im FreeCAD-Addon-Manager als eigenes Repository eingetragen werden (Einstellungen > Addon-Manager > Benutzerdefinierte Repositorys, Branch `main`). Entweder so oder mit `install-addon`, nicht beides.
- `freecad-mcp` ohne Argumente (oder `freecad-mcp serve`) startet den stdio-Server unverändert.
- Update: `pipx upgrade freecad-mcp-server`, dann `freecad-mcp install-addon`, dann FreeCAD und MCP-Client neu starten. Host und Addon immer zusammen aktualisieren.

### Manuelle Installation (aus einem Klon)

Die Schritte 1-4 unten sind die Alternative zur Schnellinstallation.

### 1. FreeCAD Addon installieren

Kopiere den `freecad_addon` Ordner nach FreeCAD's Mod-Verzeichnis:

Den tatsächlich verwendeten Benutzerpfad zeigt `FreeCAD.getUserAppDataDir()` in der FreeCAD-Python-Konsole. Bei FreeCAD 1.1 unter Windows ist er beispielsweise `%APPDATA%\FreeCAD\v1-1\`; ältere Installationen können den unversionierten Pfad verwenden.

```bat
:: Windows (CMD)
xcopy /E /I /Y freecad_addon "%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge"
```

```bash
# Linux
mkdir -p ~/.local/share/FreeCAD/v1-1/Mod
cp -r freecad_addon ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge

# macOS
cp -r freecad_addon ~/Library/Preferences/FreeCAD/Mod/FreecadAIBridge
```

### 2. MCP Server installieren

Im geklonten Root-Verzeichnis des Repos:

```bash
# Virtuelle Umgebung erstellen und aktivieren
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# Abhängigkeiten installieren
pip install -e .
```

### 3. Claude Desktop konfigurieren

Füge in `claude_desktop_config.json` hinzu (siehe `claude_desktop_config.example.json`):

Die Datei befindet sich unter:
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "freecad": {
      "command": "python",
      "args": ["-m", "freecad_mcp.server"],
      "env": {
        "PYTHONPATH": "C:\\Users\\<DeinName>\\FreeCad_MCP_Server\\src"
      }
    }
  }
}
```

> **Hinweis:** Passe den `PYTHONPATH` auf den absoluten Pfad zum `src`-Verzeichnis deines geklonten Repos an. Wenn du eine virtuelle Umgebung nutzt, trage statt `python` den vollen Pfad zur Python-Binary ein (z.B. `C:\\Users\\<DeinName>\\FreeCad_MCP_Server\\.venv\\Scripts\\python.exe`).

### 4. VS Code konfigurieren

Die `.vscode/mcp.json` ist bereits im Projekt enthalten — beim Öffnen des Repo-Ordners in VS Code wird der MCP-Server automatisch erkannt. Der `PYTHONPATH` zeigt relativ auf `src/` im Repo.

## Verwendung

1. **FreeCAD starten** — Das Addon startet automatisch den RPC-Server auf Port 9875
2. **Claude verwenden** — Die MCP Tools sind automatisch verfügbar
3. **Erstes Tool aufrufen**: `connect` um die Verbindung herzustellen

### Beispiel-Workflow

```
User: "Erstelle einen Würfel 20x20x20mm mit 2mm Fillet auf allen Kanten"

Claude ruft auf:
1. connect()
2. create_document("MyPart")
3. partdesign_body("MyPart", "Body")
4. create_sketch("MyPart", "Sketch", plane="XY", body_name="Body")
5. sketch_add_rectangle("MyPart", "Sketch", 0, 0, 20, 20)
6. partdesign_pad("MyPart", "Sketch", length=20)
7. partdesign_fillet("MyPart", "Pad", radius=2, edge_filter={"filters": {"convexity": "convex"}, "expected_count": 12})
8. screenshot("MyPart", view="isometric")
```

### HTTP statt stdio

Für Clients, die keinen Prozess starten können: `freecad-mcp serve --http` hört auf `http://127.0.0.1:8765/mcp` und verlangt
das Geheimnis aus `FREECAD_MCP_HTTP_TOKEN` (mindestens 16 Zeichen) als `Authorization: Bearer ...`. Andere Schnittstellen
sind nicht möglich; für einen entfernten Rechner einen SSH-Tunnel verwenden.

## Verfügbare Tools (233; +25 BIM mit `FREECAD_MCP_TOOLSETS=all,bim`; +13 FEM mit `all,fem`; +3 Beschaffung mit `all,procurement`; +13 CAM mit `all,cam`; +4 Koordination mit `all,coordination`)

### Eigenschaften und Stueckliste (6 + 3 opt-in)

- `add_properties` (typisierte benutzerdefinierte Properties string/bool/integer/float/enumeration, optional Preset `procurement` mit
  PartNumber, Manufacturer, Material, Supplier, UnitCost, ...), `remove_properties`; Werte setzt `set_properties`, bei vielen Objekten atomar
  `set_properties_bulk`
- `assembly_create_bom`, `assembly_get_bom`, `assembly_export_bom`: natives `Assembly::BomObject`; Spalten mit fuehrendem `.` lesen diese
  Property jedes Teils; Zeilen kommen strukturiert mit Seitenbegrenzung; CSV mit Komma/Semikolon/Tab und utf-8/utf-8-sig, ohne Ueberschreiben,
  atomar; `format=json` schreibt JSON. Die BOM ist ein Snapshot: `get_bom`/`export_bom` aktualisieren sie aus dem aktuellen Modell (`refresh=true`, Standard).
- Opt-in-Toolset `procurement` (`FREECAD_MCP_TOOLSETS=all,procurement`, +3 Tools): `procurement_check_bom` (fehlende Werte, doppelte Teilenummern,
  Mengen), `procurement_summarize_bom` (Menge x Wert, z. B. Kosten je Waehrung; ohne Umrechnung), `procurement_bom_to_spreadsheet`.
  Idee und Grundcode aus Pull Request 3 von calebcsimmons; Details in [docs/BOM.md](docs/BOM.md) und [docs/CONTRACTS.md](docs/CONTRACTS.md).

### TechDraw (18)

- `techdraw_list_templates`, `techdraw_create_page`, `techdraw_create_view`,
  `techdraw_create_projection_group`, `techdraw_create_section`, `techdraw_create_detail`
- `techdraw_create_dimension`, `techdraw_create_annotation`, `techdraw_create_leader`,
  `techdraw_list_geometry`, `techdraw_set_layout`
- `techdraw_inspect_page`, `techdraw_update_page`, `techdraw_export_page` (PDF/SVG)
- `techdraw_create_bom_table`: native Tabelle eines `Assembly::BomObject` (oder eines Spreadsheets) auf der Seite, an die Quelle gebunden;
  Massstab ueber die gedruckte Zeilenhoehe (Standard 7 mm), Mitte bei x/y, muss aufs Papier passen; vorher BOM-Refresh (`refresh=true`).
  BOM-Spalten sind gleich breit (FreeCAD setzt Breiten beim Refresh zurueck).
- `techdraw_create_balloons`: native Positionsnummern (Text = BOM-Index; `level="detail"` auch Unterbaugruppen-Zeilen wie `3.1`) an den projizierten Bauteilmitten einer Baugruppenansicht;
  Blasen automatisch auf einem Rahmen um die Ansicht (oder je Index); ein Undo-Schritt ([docs/BOM.md](docs/BOM.md)).
- `techdraw_update_bom_annotations`: aktualisiert BOM und Tabellen, fuehrt MCP-Positionsnummern nach/nummeriert neu; Blasen bleiben
  (`relayout` optional), entfallene Zeilen werden als `orphaned` gemeldet.
- `techdraw_scrub_edges` **(nur FreeCAD 1.1.4, nicht 1.1.1)**: 1..256 revisionsgepruefte Kanten; bereinigt Flaechenraender
  ueber die native API. Ergebnis ist ein statischer Part-Compound, Quellen bleiben
  unveraendert; ohne native API folgt `unsupported_feature`.

### Draft, Mesh und Austausch (13)

- Draft (5): `draft_create_element`, `draft_edit_element`, `draft_create_array`,
  `draft_edit_array`, `draft_inspect`; Polygon und Ellipse, Arrays entlang eines Pfads
- Mesh (6): `mesh_create`, `mesh_inspect`, `mesh_repair`, `mesh_modify`, `mesh_from_shape`, `mesh_to_shape`
- Austausch (2): `exchange_export`, `exchange_import` (STEP AP214/AP242, IGES, STL ASCII/binaer,
  OBJ, 3MF, planares DXF/SVG; Informationsverluste werden gemeldet)

### Auftraege und Dokumentuebersicht

- `start_batch_job`, `get_job`, `cancel_job` (prozesslokal, nur wartende Auftraege abbrechbar)
- `list_objects_page` (begrenzte Dokumentuebersicht)

### Geometrieauswahl und Analyse (Stufe 4a/4b)

- `list_subelements`, `select_subelement`, `resolve_subelement`: kombinierte
  Typ-/Lage-/Richtungs-/Radius-/Groessenfilter, explizite Dokumente, mm/Grad,
  konservative Revisionspruefung statt stiller Kantenneuzuordnung.
- `get_mass_properties`: Volumen, Flaeche, Schwerpunkt, Masse, Traegheitstensor und Hauptmomente geschlossener Solids (optional Dichte, Dichte je Objekt, Gesamtwert per Steinerschem Satz).
- `run_parameter_study`: Varianten/Parameterstudie ueber Spreadsheet-Zellen/Aliase oder Objekteigenschaften (grid oder zip), liest je Lauf Formmasse oder numerische Eigenschaften; das Dokument wird danach wiederhergestellt (optional `apply_run`).
- `manage_configurations`: benannte Varianten speichern, anwenden, als STEP/STL je Variante exportieren, aus CSV/XLSX einlesen. `manage_parameters`: alle Maße auflisten, feste Maße zu Variablen machen, Wertebereiche setzen und prüfen. PartDesign-Maße nehmen beim Erzeugen auch `{"expression": ...}` an.
- `get_skill`: 17 Anleitungen (Modellieren, Blech, Zeichnung, Baugruppe, 3D-Druck, Parametrik, Zahnräder, Gehäuse, CAM, FEM, BIM u. a.).
- `measure_distance`, `measure_angle`, `check_interference`: endliche BReps,
  Linien-/Ebenenwinkel und getrennte Kennwerte fuer Abstand/Schnittvolumen.
- `highlight_subelements`, `get_view_state`, `capture_view`: GUI-Auswahl,
  Darstellungswerte und sieben gezielte Ansichten als native MCP-PNGs.
  Markierung und PNG-Inhalt sind getrennt; saveImage kann Hervorhebung ausblenden.
- Part-/PartDesign-Dress-ups akzeptieren ausgegebene Auswahlobjekte direkt
  in edges/faces; Batches behalten ihre bisherige begrenzte API.

### Dokumentbearbeitung und Parameter (Stufe 3)

- `inspect_document`, `activate_document`, `recompute_document`, `save_document_safe`, `close_document_safe`
- `compare_document_state`: lesende Regressionspruefung einer gespeicherten `.FCStd` gegen das offene Dokument (je Objekt Volumen, Flaeche, optional Masse, Bounding-Box, Schwerpunkt, Solid-/Flaechen-/Kantenzahl und Objektliste, mit Toleranzen; die Datei wird als Archiv gelesen, nichts wird geoeffnet, neu berechnet oder geschrieben)
- `create_container`, `set_container_members`, `set_body_tip`
- `get_properties`, `set_properties`, `get_expressions`, `set_expression`
- VarSet-Entwurfsvariablen (FreeCAD 1.1 `App::VarSet`): `create_varset`, `edit_varset` (Variablen atomar hinzufuegen, setzen, entfernen), `inspect_varset` (Werte, Einheiten und nutzende Ausdruecke); Objekteigenschaften per `set_expression` binden, z. B. `Variables.Width * 2`. Typen: string, bool, integer, float, enumeration, length, angle, area, volume
- `get_console_log`: lesender Zugriff auf das Ende der Berichtsansicht (Fehler, Warnungen, Tracebacks) mit Anzahl, abgeleiteter Stufe, Cursor und Zeitfilter; es wird nichts ausgefuehrt oder eingegeben
- `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`
- `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`, `delete_objects`

Neue Werkzeuge verlangen explizite Dokumentnamen und liefern `ContractResponse`;
immer `status` pruefen. MCP-Abnahme: `python tests/mcp_smoke.py --stage3-only`
gegen eine leere isolierte Workspace-Bridge mit `FREECAD_TEST_PORT`.

### Verbindung & Dokumente (12)

- `connect`, `get_status`, `get_capabilities`, `resolve_reference`
- `execute_batch` (mit `preview=true` fuer nichtmutierende Vorschau)
- `create_document`, `open_document`, `save_document`, `close_document`
- `list_objects`, `inspect_object`, `delete_object`

### Sketcher Geometrie und Bearbeitung (23)
- `create_sketch`
- `sketch_add_line`, `sketch_add_rectangle`, `sketch_add_circle`
- `sketch_add_arc`, `sketch_add_ellipse`, `sketch_add_bspline`
- `sketch_add_point`, `sketch_add_polygon`, `sketch_add_slot`
- `sketch_add_profile` (voll bestimmtes Rechteck, Langloch, Kreis, Lochraster, Lochkreis oder Vieleck; siehe [docs/SKETCH_PROFILES.md](docs/SKETCH_PROFILES.md))
- `sketch_move_point`, `sketch_set_construction`, `sketch_delete_geometry`
- `sketch_add_external`, `sketch_delete_external`, `sketch_set_attachment`
- `sketch_trim`, `sketch_extend`, `sketch_fillet`, `sketch_copy`, `sketch_mirror`
- `sketch_info`

### Sketcher Constraints (24)
- `sketch_constrain_coincident`, `sketch_constrain_tangent`
- `sketch_constrain_perpendicular`, `sketch_constrain_parallel`
- `sketch_constrain_equal`, `sketch_constrain_symmetric`
- `sketch_constrain_horizontal`, `sketch_constrain_vertical`
- `sketch_constrain_lock`, `sketch_constrain_block`
- `sketch_constrain_distance`, `sketch_constrain_distance_x`, `sketch_constrain_distance_y`
- `sketch_constrain_angle`, `sketch_constrain_radius`
- `sketch_constrain_length`, `sketch_constrain_distance_x_between`, `sketch_constrain_distance_y_between`
- `sketch_constrain_angle_to_axis`, `sketch_constrain_diameter`, `sketch_constrain_point_on_object`
- `sketch_set_constraint_value`, `sketch_set_constraint_mode`, `sketch_delete_constraint`

### PartDesign Features (25)
- `partdesign_body`, `partdesign_datum`, `partdesign_pad`, `partdesign_pocket`
- `partdesign_revolution`, `partdesign_groove`
- `partdesign_loft`, `partdesign_sweep`
- `partdesign_subtractive_loft`, `partdesign_subtractive_pipe`
- `partdesign_hole` (Gewinde als Angabe oder mit `modeled_thread` echt geschnitten)
- `partdesign_helix` (Feder, Schnecke, Wendelnut), `partdesign_primitive` (Quader, Zylinder, Kugel, Kegel, Torus, Prisma)
- `partdesign_external_thread`: modelliertes metrisches ISO-Gewinde auf Welle oder Bolzen
- `partdesign_fillet`, `partdesign_chamfer`
- `partdesign_thickness`, `partdesign_draft`
- `partdesign_linear_pattern`, `partdesign_polar_pattern`, `partdesign_mirrored`
- `partdesign_multi_transform`, `partdesign_edit_feature`
- `partdesign_hole_pattern`: Lochbild auf einer Flaeche (einzeln, Raster, vier Ecken, Lochkreis) in einem Aufruf
- `partdesign_face_feature`: Ausschnitt, Vertiefung oder Zapfen auf einer Flaeche in einem Aufruf
- `partdesign_enclosure`: Gehaeuse mit passendem Deckel (optional mit Schraubdomen) in einem Aufruf, parametrisch ueber VarSet
- `partdesign_screw_connection`: Durchgangsloecher mit Kopfsenkung und Gewindekernloecher fuer zwei Teile in einem Aufruf

Normteile und eigene Teile als Bibliothek: siehe [docs/PART_LIBRARY.md](docs/PART_LIBRARY.md).

### Part Primitives, Boolean & Kanten (13)
- `part_box`, `part_cylinder` (Teilwinkel 0 < angle <= 360), `part_sphere`, `part_cone`, `part_torus` (Masse > 0)
- `part_wedge` (Part::Wedge: Grund- und Deckrechteck, 10 Pflichtwerte in mm, Deckflaeche darf zu Grat oder Spitze werden), `part_helix` (Draht: Steigung, Hoehe, Radius, Kegelwinkel -80..80 Grad, linksgaengig, hoechstens 1000 Windungen; Ergebnis mit Laenge und Windungen), `part_shapestring` (Draft-ShapeString-Schrift als ebene Flaechen; Schrift = die mit FreeCAD gelieferte oder ein von Ihnen genannter absoluter `.ttf`/`.otf`/`.ttc`-Pfad, keine Schriftsuche; `part_extrude` macht daraus Volumenbuchstaben)
- `boolean_fuse`, `boolean_cut`, `boolean_common` (verschiedene Operanden, leere Ergebnisse abgelehnt)
- `part_fillet`, `part_chamfer` (revisionsgepruefte Kanten, parametrisch)

### Part- und Flaechenmodellierung (16)
- `part_wire`, `part_face`, `part_shell`, `part_solid`
- `part_extrude`, `part_revolve`, `part_loft`, `part_sweep` (`right_corner` = Gehrung, `round` = Rundecke)
- `part_validate`, `part_section`, `part_split`
- `part_offset_2d`, `part_offset_shape` (3D nur `arc`/`intersection`), `part_refine`, `part_sew`, `part_repair`

### Transform (5)
- `set_placement`, `move_object`, `rotate_object` (um den Objektursprung), `scale_object` (0 < Faktor <= 1e6, um den globalen Ursprung), `mirror_object` (XY/XZ/YZ)

### Native Assembly (8)

- `assembly_create`, `assembly_add_component`, `assembly_set_grounded`
- `assembly_create_joint`, `assembly_set_joint`, `assembly_set_component_pose`
- `part_surface`: Flaechen der Surface-Workbench (filling, geom_fill mit Stretched/Curved/Coons, sections, extend); offene Flaechen, fehlgeschlagene Neuberechnung hinterlaesst kein Feature.
- `part_standard`: Schrauben (ISO 4762, ISO 4017, DIN 7991, ISO 7380-1, ISO 4026), Muttern, Scheiben, Kugellager, Passfedern, Stifte; an einer Bohrungskante (`seat`) waehlt es Groesse und Schraubenlaenge; aus eingebauten Nennmassen (keine fremden Dateien; Gewinde nicht modelliert; mit oeffentlichen Haendlertabellen verglichen, nicht mit den Normen)
- `part_weld`: Kehlnaehte als Koerper an der Ecke zweier Teile, mit Nahtliste (auf Wunsch als Spreadsheet)
- `part_surface` auch: `blend` (Uebergangsflaeche G1/G2 zwischen zwei Flaechen) und `untrim`
- `part_regenerate`: Rahmen, Schrift auf Flaechen oder getrimmte Flaeche aus den heutigen Quellen neu bauen, im selben Objekt
- `partdesign_shapebinder`: SubShapeBinder in einem Body, der ganze Objekte oder Flaechen/Kanten/Ecken fremder Objekte referenziert (Synchronized/Frozen/Detached).
- MCP-Prompts `freecad_workflow`, `review_model` und Ressourcen `freecad://guide/{workflows,errors,toolsets}` (statische Hinweise, keine Tools).
- `assembly_inspect`, `assembly_check_collisions`
- `assembly_create_exploded_view`, `assembly_update_exploded_view`: Explosionsansicht (radial / entlang einer Achse / manuelle Offsets) als statischer Part-Snapshot, als TechDraw-Quelle nutzbar (Positionsnummern folgen den Explosionspositionen); die Baugruppe bleibt unveraendert.

### View & Visualisierung (6)
- `screenshot`, `set_view`, `fit_view`
- `set_visibility`, `set_color`, `set_transparency`

### Export/Import (5)
- `export_step`, `export_stl`, `export_obj`, `import_step`, `import_stl`

### Utilities (4)
- `measure`, `undo`, `redo`, `execute_python`

## Konfiguration

Das Addon kann über FreeCAD-Preferences konfiguriert werden:

- **Port**: Standard 9875 (änderbar in `User parameter:BaseApp/Preferences/Mod/FreecadAIBridge`)
- **Host**: Standard 127.0.0.1 (nur lokal)
- **AutoStart**: Standard True

### Mehrere Agenten gleichzeitig (eine FreeCAD-Instanz je Agent)

Alle Agenten teilen den Zustand der FreeCAD-Instanz, mit der sie sprechen: aktives Dokument, Undo-Verlauf, Auswahl und Jobs; die
Bridge arbeitet Anfragen nacheinander ab. Zwei Agenten auf einer Instanz können sich daher Dokumente umschalten oder gegenseitig
rückgängig machen. Sicher ist **eine FreeCAD-Instanz pro Agent, jede auf eigenem Port**:

1. Jede FreeCAD-Instanz mit eigenem Port starten: `FREECAD_MCP_PORT=9875` für die erste, `FREECAD_MCP_PORT=9876` für die zweite
   (Variable vor dem Start von FreeCAD setzen; sie überschreibt die gespeicherte Port-Einstellung; `FREECAD_MCP_HOST` ebenso, nur Loopback).
   Bei Start von der Kommandozeile je Instanz ein eigenes Profil verwenden (`freecad -u user2.cfg -s system2.cfg`).
2. Den MCP-Server jedes Agenten mit derselben Variable starten, z. B. im `env`-Block seiner MCP-Konfiguration
   (`"env": {"FREECAD_MCP_PORT": "9876"}`), dann `connect` ohne Argumente aufrufen; unveränderte Standardwerte folgen der Variable.
3. Dokumente dürfen in verschiedenen Instanzen sogar gleich heißen; nichts wird geteilt. Ein ungültiger `FREECAD_MCP_PORT` ist ein
   Fehler und kein stiller Rückfall. Ist ein Port belegt, meldet die FreeCAD-Konsole das und nennt die Variable.

Geprüft durch `tests/stagea1_multi_instance.py` (zwei Instanzen, zwei MCP-Server, gleichzeitige Änderungen, Undo/Löschen in einer
Instanz lässt die andere unberührt): FreeCAD 1.1.4 und 26.3.0 unter Windows und Linux/WSL2. Eine Instanz von mehreren Agenten zu
teilen bleibt möglich, ist aber ohne die opt-in Dokumentsperren unten nicht isoliert.

### Mehrere Agenten auf einer FreeCAD-Instanz (opt-in Dokumentsperren)

Müssen sich zwei Agenten eine Instanz teilen (z. B. einer baut, einer prüft), FreeCAD mit `FREECAD_MCP_LOCKS=1` und die MCP-Server mit
`FREECAD_MCP_TOOLSETS=all,coordination` starten (4 weitere Tools: `claim_document`, `release_document`, `get_document_locks`, `get_activity_log`; 233
insgesamt). Jeder MCP-Server nennt sich über `FREECAD_MCP_AGENT_ID` (1..64 Zeichen aus Buchstaben, Ziffern, `.`, `_`, `-`; Standard: eine
zufällige `agent-...`-ID je Serverprozess).

- Ein Agent **beansprucht** ein Dokument (`claim_document`, Standard 15 Minuten, höchstens 4 Stunden; erneuter Aufruf verlängert).
  **Lesen** dürfen weiterhin alle; jede **Änderung** eines anderen Agenten (einzelnes Tool, `execute_batch`, `start_batch_job`,
  Undo/Redo, Speichern, Schließen, Löschen) endet mit `document_locked`. Der Fehler nennt Eigentümer, `since` und `expires_at` in
  `diagnostics`; das Modell bleibt unverändert.
- Nicht beanspruchte Dokumente bleiben für alle schreibbar, bestehende Abläufe blockieren also nicht plötzlich. `create_document`,
  `open_document`, `activate_document` und Ansichtsänderungen sind immer erlaubt; jedes Modellier-Tool nennt sein Dokument mit
  `doc_name`, das Aktivieren eines Dokuments lenkt Schreibzugriffe anderer Agenten also nicht um.
- Es gibt keinen Heartbeat: Ein verschwundener Agent hält seine Sperre bis `expires_at`. Ein Neustart von FreeCAD löscht alle Sperren.
  Früh freigeben mit `release_document`.
- Seit 2.0.0 nennt jeder ändernde Aufruf sein Dokument und lässt sich damit immer gegen die Sperren prüfen; ein Aufruf ohne Dokument wird mit `document_required` abgewiesen.
- Die Granularität ist das **Dokument**, nicht Objekt oder Body (Undo, Recompute und Transaktionen gelten in FreeCAD je Dokument).
  Sollen zwei Agenten gleichzeitig ein Produkt bauen, bekommt jedes Teil ein eigenes Dokument; zusammengefügt wird in einer Assembly.
- Sperren sind **Schutz vor Versehen, keine Sicherheit**: Die Agenten-ID ist ein Etikett, die Bridge hat keine Authentifizierung
  (siehe Sicherheit), und der reine Entwicklerpfad `execute` ist nicht abgedeckt. Ohne `FREECAD_MCP_LOCKS=1` meldet `claim_document`
  `locks_disabled` und nichts wird blockiert; `get_capabilities` zeigt `document_locks.enabled`.

**Wer hat was geändert (`get_activity_log`):** Die Bridge hält die letzten 500 ändernden Aufrufe im Speicher (Zeit, Agenten-ID, Operation wie `part_ops.make_box`, Dokumente, Status `ok`, ein Fehlercode wie `document_locked` oder `queued` mit `job_id` bei Batch-Jobs). Lesende Aufrufe werden nicht protokolliert, Argumente nicht gespeichert. Filter mit `agent`. Job-Einträge (`get_job`) tragen `submitted_by`. Ein abgewiesener Schreibzugriff nennt den Anfragenden in `diagnostics.requested_by`. Das Protokoll geht beim Neustart verloren; Agenten-IDs sind Etiketten, kein Beweis.

Geprüft durch `tests/stagea2_locks.py` (eine gesperrte und eine normale Instanz, zwei MCP-Server mit verschiedenen Agenten-IDs:
Beanspruchen, fremder Schreibzugriff/Batch/Job abgewiesen, Eigentümer und freie Dokumente schreibbar, Freigabe, Ablauf,
`locks_disabled`) und `tests/test_locks.py` (Host: Regeln, Ablauf, Einstufung jeder Bridge-Operation als lesend, Sitzung oder schreibend mit `doc_name`).


## Sicherheit

- Der RPC-Server erzwingt eine lokale Loopback-Adresse und hat keine Authentifizierung. Nur vertrauenswürdige lokale Clients zulassen; den Port nicht weiterleiten.
- **Optionales Bruecken-Token (`FREECAD_MCP_TOKEN`):** denselben Wert (16..512 druckbare Zeichen, keine Leerzeichen; z. B. `python -c "import secrets; print(secrets.token_urlsafe(24))"`)
  in der Umgebung von FreeCAD **und** jedes MCP-Servers setzen (z. B. im `env`-Block der Client-Konfiguration). Die Bruecke beantwortet dann jede Anfrage ohne
  `Authorization: Bearer <Token>` mit HTTP 401, bevor etwas verarbeitet wird (zeitkonstanter Vergleich); `connect` nennt die Ursache, und das Token steht nie in Logs, Fehlern oder
  Tool-Ergebnissen (`get_capabilities` meldet nur `authentication.token_required`). Nicht gesetzt = unveraendert (keine Authentisierung); ein gesetztes, aber fehlerhaftes Token
  stoppt den Start von Bruecke und MCP-Server mit klarer Meldung statt still offen zu laufen. Das haelt andere lokale Prozesse und Webseiten vom Port fern; es ist **keine**
  Verschluesselung (einfaches HTTP auf Loopback) und kein Schutz vor einem boesartigen Prozess desselben Benutzers, der die Umgebung lesen kann.
  Geprueft durch `tests/stagea3_token.py` und `tests/test_auth.py`.
- Funktionsaufrufe sind auf öffentliche, im Addon definierte Operationen beschränkt. Fremde Module und private Hilfsfunktionen sind gesperrt.
- `execute_python` und der XML-RPC-Pfad `execute` sind standardmaessig gesperrt
  (`raw_python_disabled`). Nur fuer vertrauenswuerdige Entwickler:
  `FREECAD_MCP_ALLOW_RAW_PYTHON=1` vor dem Start von FreeCAD setzen.
  Das Tool bleibt zur API-Kompatibilitaet registriert. Der Textfilter im
  Entwicklermodus ist **keine Sandbox**; Code hat die Rechte von FreeCAD.
- Öffnen, Speichern und Exportieren dürfen lokale Dateien lesen beziehungsweise überschreiben. Pfade vor dem Aufruf prüfen.
- Optionale Freigabedialoge (standardmäßig aus): `FREECAD_MCP_CONFIRM=destructive` vor dem Start von FreeCAD setzen, dann
  fragt FreeCAD vor dem Löschen von Objekten, Verwerfen ungespeicherter Änderungen, Überschreiben vorhandener Dateien und
  Code im Entwicklermodus; `all` fragt vor jedem ändernden Aufruf. Ablehnen liefert `approval_denied`, keine Antwort innerhalb
  `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` (Standard 20 s, unter dem GUI-Timeout) liefert `approval_timeout`; das Modell bleibt
  unverändert. Der Dialog blockiert den GUI-Executor bis zur Antwort. Das ist ein Sicherheitsnetz für einen Benutzer, der
  FreeCAD beobachtet, keine Zugriffskontrolle; `get_capabilities` meldet es unter `approval`.

## Bekannte Einschränkungen

- FreeCAD muss laufen. Ohne Fenster: `freecad-mcp headless` (siehe [Betrieb ohne Fenster](#betrieb-ohne-fenster)).
  Bilder und Farben brauchen die GUI; unter Linux ohne Desktop laeuft die GUI auf einem virtuellen Display
  (`scripts/run_headless_linux.sh <FreeCAD AppRun|freecad> [Port] [--smoke]`).
- Topology Naming Problem: Edge/Face-Namen können sich nach Recompute ändern
- Thread-Safety wird durch Queue-Pattern sichergestellt (kein direkter Zugriff)
- FEM: statisch (auch grosse Verformungen), Eigenfrequenzen, lineares Beulen und stationaere Waerme mit Waermespannung (opt-in Toolset `fem`); Plastizitaet nur fuer Belastung (eigene Fliesskurve), instationaer nur fuer Waerme, verklebte Teile nur als beruehrende Koerper mit idealer Fuge; kein Kontakt, keine Dynamik; Ergebnisbilder nur fuer statische und thermomech-Analysen
- Assembly setzt FreeCAD 1.1 voraus. Exakte DoF werden nur fuer einen vollstaendig
  verbundenen, azyklischen Gelenkbaum mit genau einer Fixierung ausgegeben.
  Bewegung ist diskret, Kollision statisch; keine Dynamik- oder Sicherheitszusage.
- PartDesign-Loft/-Sweep erzeugen Volumenkörper; `solid=False` wird ausdrücklich abgelehnt.
- Neue Part-Bildungs-/Offset-/Reparaturwerkzeuge erzeugen statische Shape-Ableitungen mit `SourceNames`; spaetere Quellaenderungen recomputen sie nicht parametrisch.
- Part-Reparatur ist auf explizite Toleranzen bis 1 mm begrenzt und keine universelle Heilungszusage; Sewing schliesst in FreeCAD 1.1 nur nachweislich koinzidente Flaechen.
- Pipe unterstuetzt konstante Profile sowie Standard/Frenet und transformed/right/round; keine variablen Mehrprofil-Pipes.
- `partdesign_draft` benötigt `plane_name`, etwa `Pad.Face6` oder den Namen einer Bezugsebene.
- Muster akzeptieren Origin- oder Datumachsen/-ebenen; MultiTransform ist auf Linear/Polar/Mirrored begrenzt.
- RPC-Modellieroperationen in bestehenden Dokumenten unterstützen Undo/Redo und Rollback bei Fehlern. Freie Python-Skripte müssen ihre Transaktionen selbst verwalten.
- Bei Zeitüberschreitungen werden noch nicht gestartete Aufträge verworfen. Bereits laufende CAD-Berechnungen können weiterlaufen; vor Wiederholung den Dokumentzustand prüfen.
- Standardexport: sichtbare Endergebnisse, keine ausgeblendeten Zwischenfeatures oder doppelten Body-Tips. `obj_names=[]` ist eine leere Auswahl und ergibt einen Fehler.
- `screenshot` liefert nativen MCP-Bildinhalt. `set_placement(rx, ry, rz)` verwendet X-/Y-/Z-Winkel, angewandt in dieser Reihenfolge.

## Tests und Prüfstand

Geprüft mit FreeCAD 1.1 unter Windows. Befunde, Änderungen und Grenzen stehen im [Prüfbericht](docs/AUDIT.md).

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Für isolierte Live-Tests eine zusätzliche FreeCAD-Instanz mit [tests/start_bridge.FCMacro](tests/start_bridge.FCMacro) öffnen. Diese lädt das Addon direkt aus dem Workspace und lauscht auf Port **9876**. Danach:

```powershell
python tests/mcp_smoke.py
```

Die CAD-Tests laufen intern in der isolierten Testinstanz, ohne den gesperrten
oeffentlichen Python-Pfad. Vor dem Start der Testinstanz setzen:

```powershell
$env:FREECAD_TEST_PORT = "9876"
$env:FREECAD_INTEGRATION_REPORT = "$env:TEMP\freecad-native-tests.json"
$env:FREECAD_INTEGRATION_PATTERN = "test_*"
```

Danach FreeCAD mit dem Testmakro starten. `FREECAD_INTEGRATION_PATTERN="test_export*"`
begrenzt den Lauf. Die Tests legen eigene Dokumente an und schliessen sie wieder.
`python tests/mcp_smoke.py --audit-only` prueft Normalmodus und API-Grenzen
ueber echten MCP-stdio-Transport gegen eine leere isolierte Workspace-Bridge.

Nach Addon-Updates FreeCAD neu starten; nach Änderungen am MCP-Werkzeugangebot auch den MCP-Server im Client neu starten.

## Mit Gemini verwenden (Gemini CLI und Antigravity)

Der Server ist ein gewöhnlicher stdio-MCP-Server und lässt sich in Googles Kommandozeilen-Agenten eintragen. Laut Google
wurde die Gemini CLI für kostenlose und Google-One-Konten am 18. Juni 2026 durch die **Antigravity CLI** (`agy`) ersetzt;
beide Wege stehen hier. Die Angaben folgen der Dokumentation von Google (Stand Dezember 2026). **Mit Gemini selbst wurde
der Server noch nicht getestet.**

Zuerst wie oben installieren (Host, Addon, `freecad-mcp doctor`) und FreeCAD starten.

### Antigravity (CLI, IDE, App)

```powershell
agy mcp add freecad -- freecad-mcp
```

Oder von Hand in `~/.gemini/config/mcp_config.json` (`~` = Benutzerordner) bzw. für nur ein Projekt in
`.agents/mcp_config.json`:

```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "env": { "FREECAD_MCP_TOOLSETS": "basic" }
    }
  }
}
```

Prüfen: `agy mcp list` oder in der CLI `/mcp`.

### Gemini CLI

```powershell
gemini mcp add -s user freecad freecad-mcp
```

Ohne `-s user` gilt der Eintrag nur für das aktuelle Projekt. Von Hand steht derselbe Block wie oben in
`~/.gemini/settings.json` (Projekt: `.gemini/settings.json`). Prüfen: `gemini mcp list` oder `/mcp`. Zeigt ein stdio-Server
„Disconnected“, dem Ordner mit `gemini trust` vertrauen.

### Hinweise

- Findet der Client `freecad-mcp` nicht, den vollen Pfad als `command` eintragen; `freecad-mcp print-config` gibt ihn aus.
- Die volle Toolliste ist groß. `basic` (wie im Beispiel) oder `search` sparen Kontext, siehe
  [kleinere Toolliste](#empfehlung-kleinere-toolliste-mit-basic). Für alle Tools den `env`-Block weglassen.
- `"trust": true` (Gemini CLI) schaltet alle Rückfragen ab, auch beim Löschen und Überschreiben. Besser weglassen.
- Statt stdio geht auch [HTTP](#http-statt-stdio): Antigravity erwartet die Adresse in `serverUrl`, die Gemini CLI in
  `httpUrl` (dort bedeutet `url` das ältere SSE), jeweils mit `"headers": { "Authorization": "Bearer <Token>" }`.
- Die Gemini-Web- und Handy-App ist hier nicht abgedeckt.

## GitHub Copilot verwenden

Das Projekt lässt sich auch direkt mit **GitHub Copilot** (VS Code) nutzen. Die `.vscode/mcp.json` ist bereits im Repo enthalten und registriert den FreeCAD-MCP-Server automatisch.

### Voraussetzungen

- VS Code mit der Erweiterung **GitHub Copilot** (≥ v1.99) oder **GitHub Copilot Chat**
- MCP-Unterstützung ist in VS Code ab Version 1.99 integriert (Agent Mode)

### Einrichtung

1. Repo in VS Code öffnen
2. Virtualenv aktivieren und `pip install -e .` ausführen (siehe [Installation](#installation))
3. FreeCAD starten (Addon muss geladen sein, RPC-Server auf Port 9875)
4. In VS Code den **Copilot Chat** öffnen und in den **Agent Mode** wechseln (Dropdown oben im Chat-Fenster → „Agent")
5. Die FreeCAD-Tools erscheinen automatisch — einfach loslegen:

```
@workspace Erstelle in FreeCAD einen Zylinder mit Durchmesser 30mm und Höhe 50mm
```

> **Hinweis:** `mcp.json` setzt `PYTHONPATH` automatisch auf `${workspaceFolder}/src`, es ist kein manueller Eintrag nötig.

## Vergleich mit anderen CAD-MCP-Servern

Die Übersicht dient **nur zur Orientierung** und soll kein Projekt schlechter darstellen. Die Projekte haben unterschiedliche Ziele und Stärken, und jedes davon ist gute Arbeit. Stand 2026-12-31 (unser Stand auf `main`; veröffentlicht ist Version 2.8.0 mit 229 Tools). Wir haben sie selbst zusammengestellt; die Angaben zu anderen stammen überwiegend aus deren Dokumentation, nicht aus eigenen Tests, und können veraltet oder falsch sein. Korrekturen nehmen wir gern als [Issue](https://github.com/JakobThiessen/FreeCad_MCP_Server/issues) entgegen.

„Andere FreeCAD“ fasst zusammen, was mindestens ein anderer FreeCAD-Server kann. SolidWorks meint Community-Server. Produktnamen gehören ihren Inhabern; es besteht keine Verbindung zu den genannten Anbietern.

<details>
<summary>Tabellen anzeigen</summary>

✅ vorhanden (bei anderen: laut Projektangabe) · ◐ teilweise · – nicht gefunden · **S** über selbst geschriebenes Skript · **?** nicht belegt · **Cloud-Beta**: Autodesks Cloud-Server in öffentlicher Beta

### Arbeitsweise der KI

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Strukturierte CAD-Tools | ✅ 233 | ✅ 2–283 | ✅ Kern-Tools + Katalog | ✅ Cloud-Beta; lokal Proxy + Skript | ✅ 72–228 |
| Tool-Suche statt aller Tools | ◐ zuschaltbar | ◐ freecad-ai, AnkusDrive | ✅ | ✅ | ✅ |
| Stapel mit Rollback und Prüfwerten | ✅ | ◐ freecad-ai, spkane | ✅ | – | ◐ Rollback je Feature |
| Volumen-Differenz je Schritt | ✅ | ◐ spkane | ✅ | S | ✅ |
| Checkpoints | ✅ | ✅ blwfish | ✅ | ? | – |
| Benutzerauswahl kommt mit | ◐ zuschaltbar | ✅ freecad-ai | ✅ | S | ◐ |
| Ohne freien Code nutzbar | ✅ Standard | ✅ AnkusDrive | ✅ | ✅ Cloud-Beta | ✅ |
| Freies Skript | ◐ Entwicklermodus | ✅ | ✅ | ✅ | ✅ VBA |
| Screenshots | ✅ | ✅ | ✅ | ✅ | ✅ |
| Chat im CAD | – | ✅ freecad-ai | ✅ | ✅ Autodesk Assistant | – |
| HTTP-Transport | ✅ lokal, Token | ✅ | ✅ lokal, Token | ✅ | ✅ lokal, Token |
| Ohne Fenster (lokal) | ◐ ohne Bilder und Farben | ✅ AnkusDrive | ✅ | – | ◐ Fenster versteckt |
| In der Cloud, ohne Installation | – | – | ◐ Browser-App | ✅ Beta | – |
| Mehrere Instanzen | ✅ | ✅ blwfish | ✅ | ✅ | ◐ |
| Token, Freigaben, Sperren | ✅ | ✅ spkane | ✅ | ◐ Autodesk-Anmeldung (Cloud) | ✅ |
| Docker | – | ✅ neka-nat, spkane | ◐ nur Web-App | – | – |
| Skills für die KI | ✅ 19 (ab nächstem Release) | ✅ freecad-ai | ✅ 6 | ◐ Assistant-Skills | ✅ |

### Modellieren

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Skizze mit Abhängigkeiten | ✅ | ✅ | ✅ | ✅ Cloud-Beta | ✅ |
| Extrusion, Rotation, Muster, Bohrung | ✅ | ✅ | ✅ | ✅ Cloud-Beta | ✅ |
| Loft, Sweep | ✅ | ✅ | ✅ | S | ✅ |
| Parametrik | ✅ Tabelle, Variablen, Studie, Konfigurationen (ab nächstem Release) | ✅ | ✅ | S | ✅ Gleichungen, Konfigurationen |
| Variable Verrundung | ✅ | – | ✅ auch G2 | S | ✅ |
| Rippe, Dom, Press-Pull | ✅ | ◐ Rippe | ✅ | S | ✅ |
| Schraubdom, Schnapphaken | ✅ | ◐ freecad-ai | ✅ | S Schraubdom | – |
| Text/Gravur auf Flächen | ✅ änderbar auf Ebene/Zylinder (ab nächstem Release) | ✅ | ✅ | S | ✅ |
| Flächen: Füllen, Blend, Trim | ◐ bis G2 | ◐ Grundumfang | ✅ bis G4, Freiform | S | ◐ |
| Freiform aus Punkten / Führungskurven | ✅ inkl. Kurvennetz (ab nächstem Release) | – | ✅ Forms | S | ✅ |
| Blech | ◐ braucht Add-on | ✅ AnkusDrive | ✅ | S | ✅ |
| Schweißnähte | ◐ Kehlnaht + Liste | – | ✅ | ? | ✅ |
| Rahmen mit Zuschnittliste | ✅ | – | ◐ noch ohne Zuschnittliste | ◐ Vorschau | ✅ |
| Normteile | ◐ 12 Arten, Größe und Länge aus der Bohrung; nicht gegen Normblätter geprüft | ✅ Teilebibliothek: neka-nat, spkane | ✅ | ◐ Befestiger-Bibliothek | ✅ soheil |

### Baugruppe und Zeichnung

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Gelenke, Getriebe, Riemen | ✅ | ✅ blwfish | ✅ auch Kurvenscheibe | ✅ Cloud-Beta | ◐ ohne Riemen |
| Bewegung, Kollision, Animation | ◐ Schrittfolge, GIF | ◐ | ✅ Studien | S | ◐ Studien, Kollision |
| Explosion, Stückliste | ✅ | ◐ Stückliste | ✅ | S | ✅ |
| Ansichten, Schnitt, Detail, Maße | ✅ | ◐ | ✅ | ◐ | ✅ |
| Ketten-/Koordinatenmaße | ✅ | – | ✅ | S | ◐ |
| GD&T, Schweißzeichen | ✅ feste Symbole | ◐ GD&T | ◐ Schweißdaten am Modell | S | ✅ |
| Zeichnungsprüfung „was fehlt“ | ✅ teils Heuristik | ✅ AnkusDrive | ✅ | – | ◐ |

### Fertigung, Simulation, Austausch

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| CAM und G-Code | ✅ 2,5D + Oberfläche | ✅ spkane, blwfish | – | ✅ Cloud-Beta | ✅ |
| CAM-Abtragssimulation | ◐ Höhenfeld | ◐ spkane | – | ? | ◐ |
| FEM Statik, Frequenz, Beulen, Wärme | ✅ | ✅ | – | ? | ✅ |
| FEM-Kontakt | ◐ ebene Flächen | ✅ AnkusDrive | – | ? | ✅ |
| BIM / IFC | ✅ | ✅ sergiudanstan | – | – (Revit hat eigenen Server) | – |
| Mesh bearbeiten, Draft | ✅ | ✅ | ◐ Netze | S | – |
| STEP, STL, 3MF, DXF | ✅ | ◐ | ✅ | ✅ | ✅ |
| URDF (Robotik) | ✅ | – | ✅ | ? | ✅ |
| USD, Rhino, Punktwolke, Gerber | ◐ USD-Export, Rhino-Netze, Punktwolken, Gerber-Umriss (ab nächstem Release) | – | ✅ | S USD | – |
| Rendering | – glTF für Blender | ✅ AnkusDrive | ✅ | S | ◐ |

Quellen: [neka-nat](https://github.com/neka-nat/freecad-mcp), [spkane](https://github.com/spkane/freecad-addon-robust-mcp-server), [blwfish](https://github.com/blwfish/freecad-mcp), [freecad-ai](https://github.com/ghbalf/freecad-ai), [bonninr](https://github.com/bonninr/freecad_mcp), [contextform](https://github.com/contextform/freecad-mcp), [SolidCraft](https://github.com/tangency-labs/solidcraft), [Autodesk Fusion MCP](https://help.autodesk.com/view/ADSKMCP/ENU/), [soheil](https://github.com/soheil-mp/solidworks-mcp), [rockandsalt](https://github.com/rockandsalt/solidworks_mcp), [Eduardof0nt](https://github.com/Eduardof0nt/Solidworks-MCP-Server), [AnkusDrive](https://github.com/gchen19/AnkusDrive), [sergiudanstan](https://github.com/sergiudanstan/freecad-mcp), [andrewbartels1](https://github.com/andrewbartels1/SolidworksMCP-python), [hjbaard](https://github.com/hjbaard/SolidWorks-MCP), [wzyn20051216](https://github.com/wzyn20051216/solidworks-automation-skill), [rdolan5](https://github.com/rdolan5/solidworks-mcp-2), [yunylll](https://github.com/yunylll/solidworks-urdf-tool), [Haitang47](https://github.com/Haitang47/sw-ai-toolkit)

</details>

## Mitwirkende

- **Caleb C Simmons** ([@calebcsimmons](https://github.com/calebcsimmons)): Idee, Eingabepruefung und Grundstruktur von `add_properties`, `create_bom` und `export_bom` (Pull Request 3, in Release 1.3.0 neu umgesetzt und erweitert).

## Lizenz

MIT License — Copyright (c) 2026 JakobThiessen

Siehe [LICENSE](LICENSE) für den vollständigen Lizenztext.

## Offene Punkte und Roadmap

Stufen 1-12, BIM (14), FEM linear-statisch (15) und CAM Fraesen (13) sind umgesetzt; der Fortschritt steht in
[CHANGELOG.md](CHANGELOG.md), Regeln und Verlauf in [AGENTS.md](AGENTS.md) und [memory.md](memory.md).

### Bekannte Luecken im umgesetzten Umfang

- Austausch: Farben je Flaeche/Link sind ungetestet; externe Link-Identitaet, Parametrik, Constraints und Gelenke gehen verloren;
  STL/OBJ ohne Einheit, Material, Farbe und Struktur; DXF/SVG ohne Splines, CSS, Text, Bilder und 3D.
- Part-3D-Offset `tangent`, Sketcher-Trimmen gegen Achsen/Ellipsen und beliebige Spline-Bearbeitung werden nicht unterstuetzt.
- Assembly-Gelenkgrenzen werden gespeichert, aber nicht vom Solver erzwungen; Bewegung ist diskret, Kollisionspruefung statisch.
- Netze mit Nicht-Mannigfaltigkeit, Ungueltigkeit oder Selbstschnitt sind nicht reparierbar. Part-Ableitungen sind statisch.
- Jobs sind prozesslokal; laufende CAD-Berechnungen koennen nicht abgebrochen werden.
