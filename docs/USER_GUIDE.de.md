# Benutzerhandbuch: Einrichtung, Client-Konfigurationen, Beispiel-Workflows (Plan B, 2026-12-20)

[English](USER_GUIDE.md) | **Deutsch**


Kurzfassung der Installation steht in der [README](../README.de.md); hier stehen fertige Konfigurationen je Client, die
Umgebungsvariablen an einer Stelle und fuenf Arbeitsablaeufe zum Nachmachen. Alle JSON-Bloecke werden von
`tests/test_user_guide.py` auf gueltiges JSON und auf bekannte Umgebungsvariablen geprueft; die Arbeitsablaeufe sind
**Vorlagen fuer Gespraeche mit dem Assistenten**, keine automatisch ausgefuehrten Tests (die geprueften Abnahmeablaeufe liegen in
`tests/mcp_smoke.py`, Matrix in [COVERAGE.md](archive/COVERAGE.md)).

## 1. Voraussetzungen und Installation in drei Schritten

1. **FreeCAD 1.1.4** (oder 26.3.0) installieren; das Addon in den FreeCAD-Modulordner kopieren:
   ```
   freecad-mcp install-addon --dry-run     # zeigt Ziel und Aenderungen
   freecad-mcp install-addon               # kopiert das Addon, legt eine Sicherung an
   ```
2. **MCP-Server** installieren: `pip install freecad-mcp-server` (oder aus dem Quellbaum `pip install -e . --no-deps` nach
   `pip install --require-hashes -r requirements.lock`). Alternative ohne Installation: `uvx --from freecad-mcp-server freecad-mcp`.
3. **FreeCAD starten**, dann den Client starten und das Werkzeug `connect` aufrufen. `freecad-mcp doctor` prueft Port, Addon und
   Version vorab (`--json` fuer Skripte).

`freecad-mcp print-config` (`--uvx`, `--exe <Pfad>`) gibt den passenden `mcpServers`-Eintrag aus.

## 2. Client-Konfigurationen

Der Server spricht MCP ueber **stdio**; jeder Client, der einen lokalen stdio-Server starten kann, funktioniert. Die Beispiele
verwenden den installierten Befehl `freecad-mcp`. Bei einer virtuellen Umgebung den vollstaendigen Pfad eintragen
(Windows `C:\\...\\.venv\\Scripts\\freecad-mcp.exe`, sonst `.../.venv/bin/freecad-mcp`).

### Claude Desktop (`claude_desktop_config.json`)
Windows `%APPDATA%\Claude\`, macOS `~/Library/Application Support/Claude/`, Linux `~/.config/Claude/`. Danach Claude Desktop neu starten.

```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "args": []
    }
  }
}
```

### Claude Code (CLI)
```
claude mcp add freecad -- freecad-mcp
claude mcp add freecad --env FREECAD_MCP_TOOLSETS=all,cam -- freecad-mcp
```

### VS Code (`.vscode/mcp.json`, im Repository bereits enthalten)
```json
{
  "servers": {
    "freecad": {
      "type": "stdio",
      "command": "freecad-mcp",
      "args": []
    }
  }
}
```

### Cursor, Windsurf, Cline und andere Clients mit `mcpServers`
Gleicher Block wie bei Claude Desktop; Speicherort je Client (z. B. Cursor `~/.cursor/mcp.json`). Clients ohne Umgebungsvariablen-Block
koennen die Variablen aus Abschnitt 3 im Betriebssystem setzen.

### Ohne Installation (uvx)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "uvx",
      "args": ["--from", "freecad-mcp-server", "freecad-mcp"]
    }
  }
}
```

### Aus dem Quellbaum (Entwicklung)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "C:\\Pfad\\zu\\FreeCad_MCP_Server\\.venv\\Scripts\\python.exe",
      "args": ["-m", "freecad_mcp.server"],
      "env": { "PYTHONPATH": "C:\\Pfad\\zu\\FreeCad_MCP_Server\\src" }
    }
  }
}
```

### Mehrere Agenten, abgesicherte Bruecke, mehr Werkzeuge (Beispiel mit allen Optionen)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "args": [],
      "env": {
        "FREECAD_MCP_PORT": "9876",
        "FREECAD_MCP_AGENT_ID": "agent-a",
        "FREECAD_MCP_TOKEN": "<mindestens 16 Zeichen, gleicher Wert wie in FreeCAD>",
        "FREECAD_MCP_TOOLSETS": "all,coordination,cam"
      }
    }
  }
}
```
Das Token steht im Klartext in der Konfigurationsdatei: Datei nur fuer den eigenen Benutzer lesbar halten und nicht einchecken.

## 3. Umgebungsvariablen

| Variable | Wo | Wirkung | Standard |
|---|---|---|---|
| `FREECAD_MCP_PORT`, `FREECAD_MCP_HOST` | FreeCAD **und** MCP-Server | Port/Adresse der Bruecke (nur Loopback). Je Agent eine Instanz mit eigenem Port. | 9875, 127.0.0.1 |
| `FREECAD_MCP_TOKEN` | FreeCAD **und** MCP-Server (gleicher Wert) | Gemeinsames Geheimnis (16..512 Zeichen); ohne passendes Token antwortet die Bruecke mit 401. | aus |
| `FREECAD_MCP_TOOLSETS` | MCP-Server | Eingeschraenkte oder erweiterte Werkzeugliste, z. B. `core,sketch,partdesign` oder `all,bim,fem,cam,procurement,coordination`. | `all` (233 Werkzeuge) |
| `FREECAD_MCP_LOCKS` | FreeCAD | `1` schaltet die Dokumentsperren ein (Werkzeuge im Toolset `coordination`). | aus |
| `FREECAD_MCP_AGENT_ID` | MCP-Server | Kennung des Agenten fuer Sperren und `get_activity_log`. | zufaellig je Prozess |
| `FREECAD_MCP_CONFIRM` | FreeCAD | Freigabedialog vor aendernden/zerstoerenden Aufrufen (`destructive`, `all`). | aus |
| `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` | FreeCAD | Wartezeit des Dialogs, danach Ablehnung. | siehe README |
| `FREECAD_MCP_TIMEOUT_SECONDS`, `FREECAD_MCP_GUI_TIMEOUT_SECONDS` | MCP-Server / FreeCAD | Zeitgrenzen fuer Aufrufe bzw. die GUI-Ausfuehrung (lange Berechnungen als Auftrag starten). | siehe README |
| `FREECAD_MCP_ALLOW_RAW_PYTHON` | FreeCAD | Entwicklermodus fuer `execute_python`; im Normalbetrieb **aus** lassen. Damit das Tool auch in der Liste erscheint, dieselbe Variable beim MCP-Server setzen. | aus |

**Empfehlung:** Fuer normale Teile `FREECAD_MCP_TOOLSETS=basic` setzen (45 statt 233 Werkzeuge). Das spart Kontext bei Clients, die alle Werkzeuge
vorab laden. Es fehlen dann unter anderem Part, Baugruppen, Zeichnungen, Variablen und Messen; bei Bedarf Sets ergaenzen (`basic,assembly`) oder die
Variable weglassen. Der Standard bleibt "alle Werkzeuge".

Genaue Regeln und Grenzen: [CONTRACTS.de.md](CONTRACTS.de.md) und der Abschnitt "Security" der README.

## 4. Beispiel-Workflows

Jeder Ablauf beginnt mit `connect`. Jeder weitere Aufruf nennt sein Dokument mit `doc_name` (Name aus der Antwort von `create_document` oder
`open_document`); die Nutzdaten stehen in `structuredContent.data`, Fehler erkennt man an `isError` und `error.code`. Werte sind Beispiele; Einheiten sind mm und Grad. Zur Kontrolle jeweils `get_mass_properties`,
`measure` oder `screenshot` verwenden und das Ergebnis mit der eigenen Erwartung vergleichen (Volumen, Bounding Box).

Varianten eines Teils: `manage_configurations` (speichern, anwenden, je Variante exportieren). Vorhandene feste Maße
werden mit `manage_parameters(action="promote")` zu Variablen. Anleitungen für die KI liefert `get_skill`.

### 4.1 Parametrisches Gehaeuse mit Tabelle
1. "Lege ein Dokument 'Gehaeuse' an und eine Tabelle mit den Aliasen `laenge=80`, `breite=50`, `hoehe=30`, `wand=2`."
   (`create_document`, `create_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`)
2. "Skizziere ein Rechteck auf XY und bemasse es ueber die Tabellenwerte" (`partdesign_body`, `create_sketch`, `sketch_add_profile`
   mit an die Tabelle gebundenen Massen; fuer andere Formen `sketch_add_*`, `sketch_constrain_*`, `set_expression`), danach `partdesign_pad` und `partdesign_thickness` fuer die Wand.
3. "Aendere `hoehe` auf 40 und pruefe das Volumen." (`set_spreadsheet_cells`, `recompute_document`, `get_mass_properties`)
4. `save_document_safe`, anschliessend `lint_document` fuer Hinweise auf unbestimmte Skizzen oder lose Objekte.
5. Statt einer Tabelle geht auch ein VarSet mit Einheiten: `create_varset` (Variablen `Laenge` als length, `Winkel` als angle), Objekte per `set_expression`
   binden (`Variables.Laenge * 2`), Werte spaeter mit `edit_varset` aendern, Nutzung mit `inspect_varset` pruefen.
6. Regressionskontrolle: nach `save_document_safe` und weiteren Aenderungen vergleicht `compare_document_state` (Pfad der gespeicherten `.FCStd`)
   je Objekt Volumen, Flaeche, Bounding-Box, Schwerpunkt und Objektliste mit dem offenen Dokument und nennt Abweichungen samt Toleranz;
   die Datei wird nur gelesen, das Dokument nicht veraendert oder neu berechnet.

### 4.2 Welle mit Flansch und Bohrbild
`create_sketch` (Profil), `partdesign_revolution`, zweite Skizze auf der Flanschflaeche, `partdesign_pad`, `partdesign_hole` mit
`partdesign_polar_pattern` (z. B. 6 Bohrungen), `partdesign_fillet` auf Kanten, die ueber `list_subelements`/`resolve_subelement`
gefunden werden (keine festen Kantennummern annehmen). Pruefen: `get_mass_properties`, `screenshot`.

Weitere Part-Primitive: `part_wedge` (Keil/Pyramidenstumpf aus Grund- und Deckrechteck), `part_helix` (Schraubenlinie als Draht, z. B. als Pfad
fuer `part_sweep`) und `part_shapestring` (Text als ebene Flaechen; ohne `font_file` wird die mit FreeCAD gelieferte Schrift benutzt, sonst nur
der von Ihnen genannte absolute Pfad einer `.ttf`/`.otf`/`.ttc`-Datei; mit `part_extrude` entstehen daraus Volumenbuchstaben).

Text auf Teile (graviert oder erhaben, mehrzeilig, auf Ebenen und Aussenzylindern aenderbar): `part_shapestring` mit `face_selection`,
siehe Skill `lettering`. Freiformen aus Punkten, mit Fuehrungskurven oder als Kurvennetz (`part_spline`, `part_loft`, `part_sweep`,
`part_surface`): Skill `freeform`.

### 4.3 Baugruppe mit Gelenk und Stueckliste
Zwei Bauteil-Dokumente speichern, in der Baugruppe `assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
`assembly_create_joint` (z. B. Drehgelenk), Bewegung ueber `assembly_set_joint`, `assembly_check_collisions`. Eigenschaften je Bauteil mit
`add_properties` setzen (Zeichnungsnummer, Material), `assembly_get_bom` / `assembly_export_bom`, optional `assembly_create_exploded_view`.
Details und Grenzen: [BOM.de.md](BOM.de.md).

### 4.4 Technische Zeichnung mit Schnitt und Massen
`techdraw_list_templates`, `techdraw_create_page`, `techdraw_create_projection_group` (Vorder-, Seiten-, Draufsicht), `techdraw_create_section`,
`techdraw_create_dimension`, bei Baugruppen `techdraw_create_bom_table` und `techdraw_create_balloons`, dann `techdraw_export_page` (PDF/SVG).
Passungen und Toleranzen: `techdraw_create_dimension` mit `tolerance={"fit":"H7"}` oder `upper`/`lower`, `count=6` fuer `6x`.
Nach Modellaenderungen `techdraw_update_page`.

### 4.5 Austausch und Netze
`exchange_export` (STEP, IGES, STL, OBJ, 3MF, DXF, SVG, ASCII-USD, Rhino `.3dm` nur als Netz und mit optionalem `rhino3dm`, Punktwolken XYZ/PLY/PCD, Gerber-Platinenumriss, MJCF einer Baugruppe; `mesh_inspect` mit `compare_to` misst die Abweichung eines Scans vom Modell) und `exchange_import` (USD nicht; Details in [CONTRACTS.de.md](CONTRACTS.de.md)); Netze mit `mesh_inspect`, `mesh_repair`, `mesh_to_shape`.
Verluste bei der Konvertierung (Einheiten, Farben, Struktur) meldet der Server in den Warnungen des Ergebnisses; nicht stillschweigend davon ausgehen,
dass alles erhalten bleibt.

### Weitere Toolsets (opt-in, `FREECAD_MCP_TOOLSETS=all,<name>`)
`bim` (Bauelemente, IFC), `fem` (linear-statisch, Eigenfrequenz, Beulen; CalculiX/Gmsh; Ergebnisse sind Solver-Beobachtungen, keine Festigkeitsfreigabe), `cam`
(Fraesen, GRBL-Ziel; G-Code ist nicht maschinengeprueft), `procurement` (Beschaffungsdaten), `coordination` (Sperren, Aktivitaetsprotokoll).

Eigene Teile und Normteile als Bibliothek: [PART_LIBRARY.de.md](PART_LIBRARY.de.md).

## Skills: fertige Arbeitsanleitungen

Der Server bringt 32 Anleitungen mit, die die KI bei Bedarf abruft (`get_skill`). Man muss sie nicht kennen; es hilft aber,
die Aufgabe beim Namen zu nennen, z. B. "prüfe die Zeichnung" oder "mach eine Bewegungsstudie".

| Aufgabe | Skill |
|---|---|
| Konstruieren, ändern, prüfen | `design`, `modeling`, `changing`, `checking`, `parametric` |
| Besondere Formen | `freeform`, `lettering`, `gears`, `enclosure`, `sheetmetal` |
| Baugruppe und Bewegung | `mechanisms`, `motion-study`, `screw-joints`, `standard-parts`, `assembly-instructions` |
| Zeichnung | `drawing`, `drawing-review`, `tolerancing` |
| Fertigung | `printing`, `milling-design`, `laser-cutting`, `weldment`, `cam`, `manufacturing-handover` |
| Weitere | `bim`, `fem`, `import-repair`, `scan-rebuild`, `reporting` |

## Neu seit 2.10.0

- **Bewegung mit Löser:** "Bewege den Kurbeltrieb und zeig die Bahn des Bolzens" (Gelenkketten; bleibt am ersten nicht lösbaren
  Schritt stehen).
- **Zeichnungsprüfung:** "Prüfe, was auf der Zeichnung fehlt." Die Prüfung ist eine Hilfe und ersetzt nicht den Blick auf das Blatt.
- **Abbrechen:** Lange Läufe (Stapel, Kollisionsfahrt, Studien, Export) halten zwischen zwei Schritten an; ein einzelner
  Rechenschritt von FreeCAD läuft zu Ende.
- **Verbindungsfehler** nennen den Grund: nichts lauscht auf dem Port, oder FreeCAD antwortet nicht rechtzeitig.

## 5. Haeufige Probleme

| Meldung / Symptom | Ursache und Abhilfe |
|---|---|
| `Failed to connect ... Is FreeCAD running` | FreeCAD nicht gestartet, Addon nicht installiert oder anderer Port; `freecad-mcp doctor`. |
| `the bridge requires a token` | FreeCAD hat `FREECAD_MCP_TOKEN` gesetzt, der MCP-Server nicht (oder anderer Wert). Beide Seiten gleich setzen und neu starten. |
| `document_locked` | Ein anderer Agent hat das Dokument beansprucht (`get_document_locks`); freigeben lassen oder warten. |
| Unklarer Fehler, der im Antworttext fehlt | `get_console_log` (lesend) zeigt die letzten Zeilen der Berichtsansicht, mit `level="error"` nur Fehler und Tracebacks. |
| `document_required` | Der Aufruf nennt kein Dokument. Seit 2.0 ist `doc_name` Pflicht; das aktive Dokument wird nie ersatzweise genommen. |
| Zeitueberschreitung bei langer Operation | Mit `start_batch_job` bzw. Auftraegen arbeiten, `get_job` abfragen; den Aufruf nicht blind wiederholen. |
| Werkzeug fehlt in der Liste | Toolset nicht aktiv: `FREECAD_MCP_TOOLSETS` pruefen (Opt-in-Sets stehen nicht in `all`). |
| Mehrere Agenten stoeren sich | Je Agent eine FreeCAD-Instanz mit eigenem `FREECAD_MCP_PORT` (siehe README "Several agents on one FreeCAD instance"). |
