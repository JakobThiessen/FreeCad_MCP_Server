# Aufbau

[English](ARCHITECTURE.md) | **Deutsch**


Zwei Teile in zwei Prozessen:

```
MCP-Client  <-- stdio oder HTTP -->  Server (src/freecad_mcp)  <-- XML-RPC, 127.0.0.1:9875 -->  Addon in FreeCAD
                                                                                               (freecad_addon/freecad_ai_bridge)
```

Der Server kennt FreeCAD nicht und enthält keine Geometrie: Er prüft Parameter, ruft im Addon eine benannte Funktion auf und
verpackt das Ergebnis immer gleich. Alles, was FreeCAD anfasst, steht im Addon.

## Weg eines Aufrufs

1. Ein Tool in `tools/*.py` oder `server.py` nimmt die Parameter an.
2. `connection.py` ruft `execute_function(modul, funktion, argumente)` im Addon auf.
3. `rpc_server.py` prüft Token, Dokumentsperren und die Liste erlaubter Module und stellt den Aufruf in die Warteschlange.
4. `gui_executor.py` führt ihn im GUI-Thread von FreeCAD aus, Änderungen in einer Transaktion (`transactions.py`, ein
   Undo-Schritt).
5. Die Antwort geht als einheitlicher Umschlag zurück (`contracts.py`): Status, Daten, Verweise, Warnungen, Fehlercode.

FreeCAD-Arbeit läuft immer nacheinander im GUI-Thread. Der RPC-Server selbst nimmt Anfragen in Threads an, damit
`cancel_job` auch während eines langen Laufs ankommt. Abbrechen wirkt nur zwischen zwei Arbeitsschritten (`cancel.py`).

## Server (`src/freecad_mcp`)

| Datei | Aufgabe |
|---|---|
| `app.py`, `server.py` | gemeinsames Serverobjekt, Kern-Tools, Toolsets, Skills |
| `tools/` | Tools je Bereich |
| `connection.py` | Verbindung, Zeitgrenzen, lange Aufrufe |
| `contracts.py`, `schema.py` | Ergebnisformat, Parameterbeschreibungen |
| `annotations.py`, `vocabulary.py` | Tool-Hinweise, Suchwörter |
| `cli.py`, `http_transport.py` | Kommandozeile (Installation, Diagnose), HTTP-Zugang |
| `skills/<name>/SKILL.md` | abrufbare Arbeitsanleitungen (`get_skill`) |

## Addon (`freecad_addon/freecad_ai_bridge`)

| Gruppe | Module |
|---|---|
| Brücke | `rpc_server`, `gui_executor`, `transactions`, `batch`, `contracts`, `endpoint`, `headless`, `headless_start` |
| Schutz | `security`, `auth`, `locks`, `approval`, `activity`, `cancel` |
| Modellieren | `sketcher_ops`, `sketch_profiles`, `partdesign_ops`, `part_ops`, `assist_ops`, `face_forms`, `frame_ops`, `weld_ops`, `standard_ops`, `surface_tools`, `freeform_forms`, `freeform_text`, `network_surface`, `lettering_guard`, `recipes` |
| Dokument | `operations`, `document_ops`, `parameter_ops`, `geometry_ops`, `lint_ops`, `view_ops`, `render`, `face_colors` |
| Baugruppe, Zeichnung | `assembly_ops`, `motion_study`, `urdf_export`, `techdraw_ops`, `gdt_symbols`, `drawing_check`, `iso_fits` |
| Fertigung, Analyse | `cam_ops`, `cam_gcode`, `cam_gouge`, `cam_sim`, `fem_ops`, `bim_ops`, `bim_ifc`, `sheetmetal_ops`, `press_brake` |
| Austausch | `exchange_ops`, `file_formats`, `scene_exchange`, `mesh_ops`, `draft_ops` |

Die großen Module `<bereich>_ops` enthalten die öffentlichen Operationen, ihre internen Helfer stehen in
`<bereich>_support`. Der Fernaufruf erlaubt nur Funktionen, die im aufgerufenen Modul selbst definiert sind;
öffentliche Operationen bleiben deshalb in `_ops`.

## Regeln, die man beim Ändern kennen muss

- Jeder Aufruf nennt Dokument und Objekte ausdrücklich; es gibt kein "aktives Dokument" als Ersatz.
- Kein freier Python-Code von außen: Das Addon ruft nur öffentliche Funktionen freigegebener Module auf.
- Lange Aufrufe stehen in **beiden** Listen: `connection.LONG_CALLS` und `rpc_server.LONG_CALLS`.
- Ein Fehler darf kein halbes Modell zurücklassen.
- Nach neuen oder geänderten Tools `python scripts/generate_tool_docs.py` ausführen (ein Hosttest prüft das).
- Vorgaben und Abnahmeregeln: [AGENTS.md](../AGENTS.de.md).
