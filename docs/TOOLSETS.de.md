# Toolsets: welche Tools die KI sieht

[English](TOOLSETS.md) | **Deutsch**


## Empfehlung: kleinere Toolliste mit `basic`

Wer vor allem normale Teile baut, sollte **`FREECAD_MCP_TOOLSETS=basic`** setzen: Die KI bekommt 45 Tools (rund 0,10 MB Schema) statt 233 (rund
0,56 MB). Clients, die alle Tools vorab laden (z. B. Claude Desktop), verbrauchen dann deutlich weniger Kontext und finden leichter das passende Tool.
Clients, die Schemas erst bei Bedarf laden, gewinnen wenig. In den Server-Eintrag aufnehmen und den MCP-Client neu starten:

```json
"env": { "FREECAD_MCP_TOOLSETS": "basic" }
```

Standard bleibt "alle Tools". Dabei bleiben oder Sets ergaenzen (`basic,sketch`, `basic,assembly`, `basic,techdraw`), wenn gebraucht wird, was in
`basic` fehlt: Part-Modellierung, Baugruppen, Zeichnungen, Draft, Mesh, Spreadsheet und Variablen, Expressions, Messen. Die Auswahl gilt ab dem Start
des MCP-Servers, nicht mitten im Gespraech; der Server sagt der KI, welche Tools nicht geladen sind.

### Suchmodus: `search`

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
`bim_create_specialist` Zaun, Binder, Rohre, Bewehrung und Plattenteile). Details und Abnahme: [docs/BIM.md](BIM.de.md).
`FREECAD_MCP_TOOLSETS=all,fem` fuegt 13 FEM-Tools hinzu (246 insgesamt; `all,bim,fem` = 271): Analyseaufbau, Gmsh-Vernetzung, CalculiX-Solver-Job und
Ergebnisauswertung fuer statische Analysen (auch grosse Verformungen und Plastizitaet), Eigenfrequenzen, lineares Beulen, stationaere und instationaere Waerme mit Waermespannung, verklebte Teile (FreeCAD FEM, Einheiten mm/N/MPa). Ergebnisse sind Solver-Beobachtungen, keine Festigkeitsfreigabe.
Details und Abnahme: [docs/FEM.md](FEM.de.md).
`FREECAD_MCP_TOOLSETS=all,procurement` fuegt 3 Beschaffungs-Tools zu den 233 hinzu (236 insgesamt; `procurement` allein = 85 Tools: `core` plus 3; alle Opt-in-Sets zusammen `all,bim,fem,procurement` = 274):
Stuecklistenpruefung, Summen und Kopie in ein Spreadsheet (siehe "Eigenschaften und Stueckliste" unten, [docs/BOM.md](BOM.de.md)).
`FREECAD_MCP_TOOLSETS=all,coordination` fuegt 4 Koordinations-Tools hinzu: Dokumentsperren und Aktivitaetsprotokoll (237 insgesamt; siehe "Mehrere Agenten auf einer FreeCAD-Instanz"). Die Opt-in-Sets (`all,bim,fem,procurement,cam,coordination`) ergeben zusammen 291 Tools.
`FREECAD_MCP_TOOLSETS=all,cam` fuegt 13 CAM-Tools hinzu (246 insgesamt; `cam` allein = 95 Tools; alle Opt-in-Sets zusammen `all,bim,fem,procurement,cam` = 287): Fraes-Jobs mit Aufspannungen (G54-G59), Werkzeugcontroller, 2.5D-Operationen (Profil, Tasche, Planen, Bohren, Helix, Adaptiv, Nut, V-Carve, Entgraten, Gewindefraesen, Gravur) plus 3D-Oberflaeche mit Kugelfraeser, Dressups (Haltestege, Rampe, An-/Abfahren, Dogbone, Boundary, ...), Pruefung und G-Code-Export fuer GRBL. Je FreeCAD-Version verifizierte Postprozessoren stehen in `get_capabilities` (`cam_runtime.verified_postprocessors`); andere Posts exportieren mit Warnung. Waterline (Konturen konstanter Z-Hoehe, `kind: waterline`, OpenCAMLib liegt FreeCAD bei) seit 2026-12-21. Gewindebohren (`kind: tapping`) nur auf FreeCAD 1.1 mit den Posts `linuxcnc` oder `fanuc` (GRBL hat keine Festzyklen; die Posts von FreeCAD 26.3.0 schreiben einen falschen Vorschub). Abtragssimulation: `cam_check` mit `simulate` (Hoehenfeld, nicht an der Maschine geprueft). Nicht umgesetzt: mehrachsig, Maschinenanbindung. Erzeugter G-Code ist **nicht maschinengeprueft**. Details und Abnahme: [docs/CAM.md](CAM.de.md).
`FREECAD_MCP_TOOLSETS=all,gear` fuegt 7 Zahnrad-Tools hinzu (240 insgesamt; alle Opt-in-Sets = 310): Berechnung eines Rads oder Radpaars (Durchmesser, Achsabstand, Profilverschiebung, Ueberdeckung, Unterschnitt, Zahnweite und Zweikugelmass, Kraefte und eine geschaetzte Sicherheit), Stirnrad, Innenrad und Zahnstange mit exakter Evolvente (gerade, schraeg, pfeilverzahnt; Bohrung, Passfedernut, Nabe), eingreifende Radpaare und Planetensaetze, eine Kollisionspruefung beim Abwaelzen, eine Datentabelle fuer die Zeichnung, Kettenraeder, Zahnriemenscheiben und Evolventen-Keilwellen. Anleitung mit Formeln und Grenzen: [docs/GEARS.de.md](GEARS.de.md).

`all,drivetrain,springs,valve,emotor,engine,woodwork,carpentry,steelwork,printing,laser` fuegen Wellen und Lager (6),
Federn und Dichtungen (4), Ventile (3), Elektromotoren (4), Kurbel- und Nockentrieb (7), Moebelkorpus mit Fraesauftrag (7), Treppe, Dach
und Grundriss (9), Stahlanschluesse (6), 3D-Druck (7) und Laserzuschnitt (7) hinzu, jedes fuer sich (alle Opt-in-Sets
= 370). Anleitung: [docs/WORKSHOP.de.md](WORKSHOP.de.md).

`FREECAD_MCP_TOOLSETS=all,sheetmetal` fuegt 12 Blech-Tools hinzu (245 insgesamt; alle Opt-in-Sets samt `sheetmetal` = 303): Praegungen aus einem Werkzeugkoerper, eine Biegetabelle mit Winkel, Radius, Richtung, Zuschlag und CSV-Export, Grundblech oder Kantprofil aus einer Skizze, fertige Grundformen (L, U, Wanne, Hut, Kasten), Umwandlung eines Volumenkoerpers in ein Blechteil, Aufreissen, Eckfreischnitt, Ausschnitte ueber die Biegung, Laschen (mit Gehrung und Freischnitt), Umschlaege (flach, offen, Tropfen, gerollt), Kanten an einer Skizzenlinie und die Abwicklung mit DXF-Export (k-Faktor oder Materialtabelle). Sie rufen die fremde [SheetMetal-Workbench](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1) auf, die du einmal ueber FreeCADs Addon-Manager installierst; automatisch wird nichts geladen. Geprueft mit SheetMetal 0.8.31. Das Zuschnittmass haengt vom k-Faktor ab: beim Biegebetrieb erfragen. Bei einer Materialtabelle rechnet die Workbench nur mit installiertem `networkx` zwischen den Zeilen; sonst (FreeCAD wie ausgeliefert unter Windows) nimmt sie die naechsthoehere Zeile, ausgewiesen als `table_rule`. Anleitung mit Formeln und Grenzen: [docs/SHEETMETAL.md](SHEETMETAL.de.md).
`FREECAD_MCP_TIMEOUT_SECONDS` (0,1..3600, Standard 30) setzt das Transport-Timeout des MCP-Prozesses; nach einem Timeout ist der
Ausgang unbekannt (kein automatischer Retry), nach GUI-Verlust sind alte Job-IDs `unknown`.

Reproduzierbarer Teiltest gegen eine eigene leere GUI aus
[tests/start_bridge.FCMacro](../tests/start_bridge.FCMacro): expliziten freien
`FREECAD_TEST_PORT` fuer Makro und Host setzen, Raw-Python deaktivieren, getrennte
TEMP-Konfigurationen/Ready-Datei verwenden und
`.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only` ausfuehren.
Berichte, CAD-Dateien und Bilder entstehen unter TEMP; `success=true` dieses
Runners bedeutet nur dessen 15 Gates, nicht alle Varianten V. Neue Chats pruefen
Prozess, Port und Interpreter neu. Details und offene Gates: [memory.md](../memory.de.md). Einrichtung, Client-Konfigurationen (Claude Desktop, Claude Code, VS Code, Cursor, uvx) und Beispielablaeufe: [docs/USER_GUIDE.md](USER_GUIDE.de.md).

**Schnellerer Gesamtlauf (parallele Instanzen):** `python tests/run_stage12_parallel.py --freecad <Pfad zur FreeCAD-GUI> [--workers 3] [--passes 2]`
startet N isolierte FreeCAD-GUI-Instanzen (eigenes Profil, eigener Port, eigene Ready-Datei, Raw-Python aus, Popup-Benachrichtigungen aus) und verteilt die
25 Gates x 2 Durchgaenge nach gemessener Dauer darauf (`--gates a,b` fuer eine Teilmenge, `--passes 1` fuer Zwischenpruefungen, `--weights report.json` verfeinert die
Verteilung). Jeder Worker fuehrt `mcp_smoke.py --stage12-only --stage12-tasks=1:gate,2:gate,...` aus und schliesst vor jedem Gate uebrig gebliebene Dokumente; der Treiber fuehrt die Berichte
zusammen, Exit-Code 0 nur bei 50 bestandenen Aufgaben. Gemessen mit 3 Workern auf einem 4-Kern-Laptop: FreeCAD 26.3.0 etwa 32 min, Linux/WSL2 1.1.4 etwa 23 min
(seriell: 90-160 min). Zwischenpruefungen duerfen mit einem Durchgang laufen; die Freigabepruefung behaelt beide Durchgaenge. Der Bericht nennt Sekunden je Gate und je Tool.
