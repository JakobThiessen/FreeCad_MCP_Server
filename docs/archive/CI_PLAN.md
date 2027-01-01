# Plan: Test-CI und Testqualitaet (Vorschlag)

> **Release-Pruefung (seit 2026-12-27):** `python scripts/release_check.py --freecad <exe> [--freecad <exe2>] --old-python <mcp-1.30-venv>/python`
> fuehrt Hosttests, Ruff, native Suite, Stage 12 (beide Durchlaeufe), 16 Opt-in-/Agenten-Gates und den Smoke-Test aus; unter WSL ueber
> `bash scripts/release_check_wsl.sh ...`. Der Maus-Gate `live_agents_mouse` ist nicht enthalten.

Stand: 2026-12-18. Status: **Vorschlag, nichts umgesetzt.** Anlass: Vergleich mit neka-nat/freecad-mcp,
spkane/freecad-addon-robust-mcp-server und blwfish/freecad-mcp (Repo-Struktur, README und CI-Workflows
gelesen; deren Tests nicht ausgefuehrt, Zahlen sind Eigenangaben der READMEs).

Das ist keine Roadmap-Stufe aus AGENTS.md. Beginn nur auf Benutzerauftrag; jede Teilstufe einzeln
abschliessen und in `memory.md` und `CHANGELOG.md` festhalten.

## Ausgangslage (geprueft 2026-12-18)

- `.github/workflows/` enthaelt nur `traffic.yml`. Es laeuft **keine** Test-CI.
- Tests ohne laufendes FreeCAD: `tests/test_*.py` (ca. 100 Tests). Der Hauptteil liegt in
  `freecad_integration.py` (116 Tests, braucht FreeCAD) und `mcp_smoke.py` (9.661 Zeilen, braucht Bridge).
- `python -m unittest discover` hing am Probelauf an der Umgebung: mit System-Python 3.10 und altem `mcp`
  schlagen 5 Module beim Import fehl (`mcp.server.mcpserver` fehlt); ohne `PYTHONPATH=src` wurde sogar ein
  anderes Checkout (`D:\Proj\FreeCad\AI_Server`) importiert. Die Testumgebung ist also nicht reproduzierbar
  festgelegt. Genau das soll CI absichern.
- Offene PRs/Issues: keine (geprueft 2026-12-18).

## Teilstufen

### C1 Reproduzierbare Host-Tests in CI (zuerst)
- Workflow `test.yml`: Python 3.10 (Untergrenze), 3.12 und 3.13 auf ubuntu-latest, zusaetzlich 3.10 auf
  windows-latest (Referenzplattform). `requires-python >=3.10` bleibt (`mcp` 2.3.0 verlangt ebenfalls >=3.10).
- Schritte: Installation aus `requirements.lock`, `python -m compileall src freecad_addon`,
  `python -m unittest discover -s tests -p "test_*.py"`, `python -m build` plus Wheel-Smoke
  (`freecad-mcp --help` aus dem installierten Wheel; prueft `force-include` des Addons).
- Abnahme: Workflow gruen auf `main`; absichtlich gebrochener Import macht ihn rot.

### C2 SDK-Matrix und Konsistenztests (umgesetzt 2026-12-18, lokal 102/102)
- Matrixlauf `mcp` an der unteren Grenze (2.3.0) und aktueller 2.x-Version (Obergrenze `<3` bleibt).
- Neue Host-Tests (Muster blwfish): Versionsgleichheit `pyproject`/Addon/README/CHANGELOG, Tool-Anzahl
  gegen README-Zahlen (Default 209 usw.), Toolset-Zaehlung je `FREECAD_MCP_TOOLSETS`, Schema-Paritaet
  Server <-> Addon-Operationen, Enum-Paritaet.
- Umgesetzt in `tests/test_consistency.py`: Version (pyproject, README EN/DE, CHANGELOG, RELEASE-Datei),
  Bridge-API (Host, Addon, READMEs), alle Toolzahlen der READMEs gegen die echte Registry. Schema-/Operations-
  Paritaet Host <-> Addon deckt schon `test_all_rpc_targets_exist_and_accept_forwarded_arguments` und
  `test_all_public_operations_have_tools` ab. Die SDK-Matrix liegt seit C1 im Workflow (Lauf auf GitHub offen).
- Abnahme: Test schlug vor der Korrektur an 4 echten Fehlern an (README: +23 statt +24 BIM-Tools, `all,bim,fem,procurement` = 241 statt 248, BIM-Ueberschrift 23).

### C3 API-Surface-Snapshot je FreeCAD-Version (umgesetzt 2026-12-18)
- Skript, das in `FreeCADCmd` die von uns benutzten FreeCAD-Klassen/Methoden/Properties einsammelt
  (Sketcher, PartDesign, Part, Assembly, TechDraw, CAM, FEM, BIM) und als JSON ablegt; Diff-Test zwischen
  1.1.4 und 26.3.x.
- Nutzen: FreeCAD-Updates (wie W4) werden zuerst als Diff sichtbar, bevor ein Stundenlauf startet.
- Umgesetzt: `scripts/freecad_api_snapshot.py` (laeuft in `freecadcmd`, liest aus dem Addon-Quelltext die
  benutzten 78 Objekttypen mit Properties/Typen/Enum-Auswahl und die benutzten Modulattribute),
  `scripts/api_surface_lib.py` (FreeCAD-frei: `scan_source`, `compare`), `scripts/compare_api_snapshots.py`,
  `tests/api_surface/freecad-{1.1.4,26.3.0}.json`, `accepted_differences.json` und `tests/test_api_surface.py` (6 Tests).
  Neue FreeCAD-Version: Snapshot schreiben, vergleichen, jeden Unterschied pruefen und mit Begruendung eintragen.
- Abnahme: erreicht. Echter Fund 1.1.4 -> 26.3.0: `Groove/Revolution.Type` verliert `TwoAngles` (jetzt `?TwoAngles`,
  vom Addon schon behandelt) und die interne Sketch-Property `_ExternalGeoVersion`; beides begruendet akzeptiert.
  Absichtlich entfernte Property/Typ/Attribut wird vom Vergleich erkannt (Gegenprobe).

### C4 FreeCAD-Smoke (Windows, echte GUI; nur auf Abruf) (umgesetzt 2026-12-18, lokal geprueft)
- Ergebnis der Machbarkeitsprobe: **`freecadcmd` reicht nicht**, der Addon-Executor braucht die GUI-Ereignisschleife
  (QTimer, FreeCADGui). Stattdessen startet `scripts/ci_freecad_smoke.py` `freecad.exe` mit eigenem Profil und
  `tests/start_bridge.FCMacro`, wartet auf den Report der nativen Suite und beendet nur den selbst gestarteten Prozess.
  Auf GitHubs Windows-Runnern gibt es einen interaktiven Desktop; dort lief es nach drei Korrekturen (siehe unten).
- Umfang: 9 native Tests (Pad, Sketch-Profile, Datums, Part/Surface, Muster, Dokument/Dateien, Undo/Redo,
  STEP-Roundtrip, Geometrieauswahl); `FREECAD_INTEGRATION_PATTERN` akzeptiert jetzt kommagetrennte Globs.
  Ein Host-Test stellt sicher, dass umbenannte Tests nicht still aus dem Smoke fallen.
- Workflow `.github/workflows/freecad-smoke.yml`: nur `workflow_dispatch`, FreeCAD 1.1.4 mit SHA256-Pruefung
  (Matrix 1.1.4 und 26.3.0; URL und SHA256 sind die offiziellen Release-Digests von GitHub, 1.1.4 deckt sich
  mit dem Hash von neka-nat).
- Lokal: 9/9 auf FreeCAD 1.1.4 (22 s Tests, 48 s gesamt) und auf 26.3.0 (28 s, 48 s gesamt), keine Prozessreste.
- GitHub-Lauf (2026-12-18/19, Run 50406684342): **9/9 gruen auf FreeCAD 1.1.4**, SHA256 des Archivs bestaetigt. Drei Fehlversuche
  davor: (1) der Archivstamm enthaelt einen Launcher `FreeCAD.exe`, der sofort mit Code 0 endet; der Workflow nimmt jetzt
  `bin\freecad.exe`; (2)+(3) der Runner hat keine GPU (OpenGL 1.1, FreeCAD bricht ab): `QT_OPENGL=software` und
  `opengl32sw.dll` als `opengl32.dll` neben die Exe. Welche der beiden Software-OpenGL-Massnahmen noetig ist, wurde nicht
  einzeln geprueft.
- Matrix-Lauf (2026-12-19, Run 50407683464): FreeCAD 1.1.4 und 26.3.0 beide gruen.
- Abnahme: erreicht (lokal und GitHub, beide Versionen). Regel in AGENTS.md: vor Releases mit wichtigen Aenderungen ausfuehren.

### C5 Robustheitstests (umgesetzt 2026-12-18)
- Timeout und Wiederholung ohne Dublette, Verbindungsabbruch/Reconnect, GUI-Executor-Thread-Sicherheit,
  Antworten mit Sonderzeichen/grossen Payloads, Shutdown waehrend laufendem Job. Vorhandene Basis:
  `test_gui_executor.py`, `test_connection_security.py`, `job_process_loss.py`.
- Umgesetzt in `tests/test_connection_robustness.py` (8 Tests, echter XML-RPC-Server als Fake-Bridge):
  Sonderzeichen und 1-MB-Payload, Timeout genau ein Request (kein Retry) und danach wieder nutzbar,
  Bridge nicht erreichbar, Neustart auf gleichem Port, Verbindungsabbruch mitten im Request, Nicht-JSON-
  Antwort, strukturierter Fehler, 8 parallele Aufrufer.
- Abnahme: erreicht. **Fund**: parallele Aufrufer scheiterten mit `ConnectionError`, weil alle Threads einen
  gemeinsamen `ServerProxy` nutzten. Behoben mit einem Proxy je Thread in `connection.py`.

### C6 Modellqualitaet als Werkzeug-Pruefung (optional)
- Lint-Idee von blwfish: offene Wires, isolierte Sketch-Punkte, unterbestimmte Skizzen als strukturierte
  Diagnose. Teilweise durch vorhandene Sketch-Diagnose abgedeckt; erst Luecken gegen `docs/archive/COVERAGE.md`
  pruefen, dann entscheiden.
- Umgesetzt 2026-12-19: Luecken waren offene Profile, einzelne Punkte, degenerierte Geometrie, ungueltige oder
  ungenutzte Objekte, Body-Zustaende (DoF/Konflikte deckte `sketch_info` ab). Entscheidung: ein lesendes Tool
  `lint_document` im Kern-Toolset (Modul `lint_ops.py`), Befund-Codes siehe CHANGELOG. Abnahme: erreicht
  (Host 117/117, nativ gruen auf 1.1.4 und 26.3.0). Bridge-API-Anhebung folgt mit dem Release.

### C7 Hygiene und Produktfunktionen (Plan 2026-12-19, noch nichts umgesetzt)
Der Benutzer hat C7 am 2026-12-19 zur Planung freigegeben. Zerlegung in Teilstufen, einzeln abnehmbar, jede nur auf Auftrag.
Ausgangslage: Workflows `test`, `freecad-smoke`, `traffic`; keine CodeQL-, Dependabot-, pre-commit-, Ruff- oder
Docker-Konfiguration; `freecadcmd` reicht fuer den Addon-Executor nicht (C4-Befund), Linux laeuft ueber Xvfb/WSLg.

**C7a Statische Analyse und Abhaengigkeitspflege (klein, ohne Produktaenderung)** - umgesetzt 2026-12-19, GitHub-Lauf offen
- CodeQL-Workflow (Python, `push`/`pull_request` auf `main` plus woechentlich) und `dependabot.yml` fuer
  `github-actions` (pip nur Benachrichtigung, weil `requirements.lock` hash-gesperrt und von Hand erzeugt ist).
- pre-commit mit Ruff nur als **Lint** (Fehler-Regeln E9/F), kein Autoformat, damit kein Massen-Diff entsteht;
  dieselbe Pruefung als Job im `test`-Workflow.
- Abnahme: Workflows gruen auf `main`; erste CodeQL-Befunde gesichtet und je entschieden (beheben oder begruendet
  ausnehmen); Host-Tests unveraendert. Risiko: CodeQL meldet bei `rpc_server`/Executor vermutlich `exec`-Treffer
  (gewollter Entwicklermodus, hinter `FREECAD_MCP_ALLOW_RAW_PYTHON`), diese brauchen eine dokumentierte Ausnahme.

**C7b Docker-Image (Entscheidung Benutzer 2026-12-19: entfaellt)**
- Ein Image des MCP-Servers allein nuetzt wenig: FreeCAD (GUI) laeuft beim Benutzer, der Server braucht nur Zugriff
  auf dessen Bridge-Port. Sinnvoll waere hoechstens ein **CI-Image** (FreeCAD + Xvfb + Python) fuer die Linux-Gates.
  Die laufen bereits ueber WSL2-Skripte und koennen als Job in `freecad-smoke` kommen (Linux-Runner), ohne eigenes Image.
- Entschieden: Verzicht. Reihenfolge laut Benutzer: C7a, C7c, C7d; C7e wird zuerst geprueft.

**C7c Headless-Betrieb fuer Nutzer (nur Dokumentation und Startskript)** - umgesetzt 2026-12-19 (Skript ohne Linux-Runner-Job)
- Echter Headless-Modus ist wegen der GUI-Ereignisschleife nicht moeglich. Machbar und bereits nachgewiesen: Xvfb.
  Ergebnis: Abschnitt in README (Linux, Xvfb, Port, Umgebungsvariablen, Timeouts) und `scripts/run_headless_linux.sh`;
  optional Linux-Runner-Job in `freecad-smoke` (nur `workflow_dispatch`).
- Abnahme: Skript startet FreeCAD unter Xvfb, `mcp_smoke --contracts-only` gruen auf Linux 1.1.4 und 26.3.0.

**C7d Freigabedialoge im Addon (Produktfunktion, Vertragsaenderung)** - umgesetzt 2026-12-19
- Idee: riskante Operationen (Dokument loeschen/schliessen ohne Speichern, Datei ueberschreiben, Export, `delete_*`,
  Entwicklermodus) zeigen im FreeCAD-Fenster einen Bestaetigungsdialog; der Benutzer sieht, was der Assistent tut.
- Entwurf: opt-in ueber `FREECAD_MCP_CONFIRM=off|destructive|all` (Default `off`, keine Migration noetig); Dialog wird im
  GUI-Executor aufgerufen, Zeitlimit (Default 60 s, dann `approval_timeout`); Ablehnung liefert strukturierten Fehler
  `approval_denied` ohne Aenderung; `get_capabilities` meldet den Modus. Tests: Testhaken `FREECAD_TEST_CONFIRM=allow|deny`
  (nie als Benutzer-Schalter), Host-Tests fuer die Entscheidungslogik, nativer Test fuer Ablehnung ohne Teilmodell.
- Risiken: blockiert den GUI-Thread bis zur Antwort (Timeouts der Aufrufer, Jobs), Headless/Xvfb ohne Benutzer;
  deshalb nur opt-in und Timeout-Verhalten explizit testen. Neuer Fehlercode = Vertragserweiterung (CONTRACTS.md).
- Entscheidung noetig: Welche Operationen sind `destructive`? Vorschlag: `delete_object(s)`, `close_document*` mit
  Verwerfen, `save_*` mit `overwrite`, `exchange_export`/`export_*` auf bestehende Datei, `execute_python`.

**C7e Raeumliche Kommentare (Spatial Comments, Konzept offen; Quelle geprueft 2026-12-19)**
- Quelle: `neka-nat/freecad-mcp` (docs/tools.md, `addon/FreeCADMCP/rpc_server/comment_store.py`, `examples/spatial_comments.py`).
  Der Benutzer waehlt in FreeCAD ein Objekt, eine Flaeche, Kante oder einen Punkt und legt per Addon-Befehl einen Kommentar
  an ("Make the top face more oval", Art z. B. `edit_request`). Der Assistent liest die offenen Kommentare, aendert das
  Modell und **schlaegt** eine Erledigung vor (`resolution_proposed`, Markierung orange -> gruen). Erst der Benutzer
  bestaetigt in FreeCAD ("Confirm Comment Resolution"); der Assistent schliesst nie selbst ab.
- Werkzeuge dort: `create_spatial_comment`, `list_spatial_comments`, `propose_spatial_comment_resolution`,
  `delete_spatial_comment`, `get_current_selection_anchor`; Anker = Punkt, Objekt oder Subelement (+ Position).
- Ablage dort: Sidecar-Datei `<modell>.FCStd.comments.json` (Version 1, Dokument-UID, atomares Schreiben, Save-As kopiert,
  vor dem ersten Speichern Ablage im FreeCAD-Benutzerverzeichnis); Markierungen sind nummerierte Annotationen ohne
  Festkoerper-Geometrie, "Sync" stellt sie aus der Datei wieder her. Dort nur im "trusted mode" verfuegbar.
- Nutzen fuer uns: Der Benutzer zeigt dem Assistenten *wo* etwas zu aendern ist, ohne Namen wie `Face6` zu kennen
  (loest das Auswahlproblem aus Stufe 4 von der Benutzerseite). Pflicht bei uns: Anker nach Topologieaenderung als
  veraltet melden (kein stilles Neuzuordnen, AGENTS.md), `get_current_selection_anchor` ohne GUI-Auswahl-Mehrdeutigkeit.
- Aufwand und Risiko: gross. Benoetigt GUI-Bedienelemente im Addon (Befehle/Workbench), Sidecar-Persistenz mit Save-As-
  Randfaellen, neue Tools (4-5), neues Toolset `comments` (opt-in) und Vertragstext. Eine Sidecar-Datei ist kein FCStd-
  Formatbruch, muss aber mit dem Modell mitkopiert werden (Nutzerfalle).
- Offene Fragen an den Benutzer: Soll es kommen? GUI-Bedienung im Addon zwingend oder reicht ein Werkzeug (ohne GUI-
  Kommentieren fehlt der Hauptnutzen)? Sidecar-Datei oder im Dokument (z. B. eigenes Objekt)? Ohne Antwort nicht
  beginnen; bei Zustimmung zuerst ein Konzeptdokument.

**Empfohlene Reihenfolge:** C7a -> C7c (nur Doku/Skript) -> C7d -> C7e nach Entscheidung; C7b entfaellt. Aufwand grob:
C7a ein Arbeitsgang, C7c klein, C7d mittel (Vertrag, Tests), C7e gross.
**Entscheidungen offen:** (1) C7a/C7c freigeben; (2) C7b Verzicht bestaetigen; (3) C7d Umfang der `destructive`-Liste;
(4) C7e ob und in welcher Form.

## Reihenfolge und Aufwand (grob)
C1 -> C2 -> C3 -> C5 -> C4 (so umgesetzt) -> C6/C7. C1 und C2 sind klein und liefern den meisten Nutzen; C4 ist
unsicher (Headless-Machbarkeit).

## Entscheidungen (Benutzer, 2026-12-18)
1. Kosten: oeffentliches Repo, Standard-Runner sind kostenlos; CI darf Minuten verbrauchen. Bei privatem
   Repo neu bewerten (Windows-Minuten zaehlen doppelt).
2. Python-Untergrenze bleibt 3.10; CI-Matrix 3.10/3.12/3.13. Anhebung nur bei konkretem Anlass.
3. C4 laeuft **nur auf Abruf** (`workflow_dispatch`), dafuer Pflichtregel in AGENTS.md: vor jedem Release mit
   wichtigen Aenderungen ausfuehren.

### C7 Umsetzungsstand (2026-12-19)
- **C7a:** `pyproject.toml` `[tool.ruff]` (nur E9/F63/F7/F82, heute 0 Befunde; weitere F-Regeln melden 36 Treffer, bewusst nicht im
  Gate), `.pre-commit-config.yaml` (ruff-check, Ruff v0.17.8), Job `lint` in `test.yml`, `.github/workflows/codeql.yml`
  (Python, push/PR/woechentlich), `.github/dependabot.yml` (nur github-actions). Lokal geprueft: Ruff sauber, YAML parsebar.
  **Offen:** erster GitHub-Lauf von `lint` und `codeql` und Sichtung der CodeQL-Befunde (erst nach Push moeglich).
- **C7c:** `scripts/run_headless_linux.sh <AppRun|freecad> [port] [--smoke]` startet Xvfb und die Bridge; README-Hinweis. Geprueft auf
  Linux/WSL2: `--smoke` (`mcp_smoke --contracts-only`, 210 Tools) gruen auf FreeCAD 1.1.4 und 26.3.0, keine Prozessreste.
- **C7d:** neues Addon-Modul `approval.py`, Hook in `gui_executor._execute_function` (deckt Batch-Schritte ab) und `_execute_code`,
  `get_capabilities.approval`, Fehler `approval_denied`/`approval_timeout`, Vertrag in `docs/CONTRACTS.md`. Geprueft: Host-Test
  `tests/test_approval.py` (8), nativer Test `test_c7d_approval_dialogs` inkl. echtem Qt-Dialog mit Zeitablauf (gruen auf
  FreeCAD 1.1.4 und 26.3.0, Windows und Linux/WSL2), MCP-Gate `tests/live_agents_approval.py` (deny/allow/off, Batch-Rollback,
  Ueberschreiben, Verwerfen; gruen auf 1.1.4 und 26.3.0 unter Windows). Nicht geprueft: Dialog mit echter Mausbedienung
  (nur Zeitablauf), Modus `all` per MCP-Gate (nur Host-Test), Linux-MCP-Gate.
- **C7e:** Entscheidung Benutzer 2026-12-19: nur Erweiterungswunsch, eventuell demnaechst; nichts begonnen, kein Konzept noetig vor Auftrag.

## Wartungsschritt S12-Laufzeit (geplant, 2026-12-20, nach Release 1.6.0)
Anlass: Der Stage-12-Gesamtlauf (`--stage12-only`, 25 Gates x 2 Durchgaenge, alle in einer GUI-Instanz nacheinander)
braucht ca. 90 Minuten und ist auf einem gesperrten oder schlafenden Rechner nicht belastbar. Beobachtet (Lauf 2026-12-19/20,
FreeCAD 1.1.4): `stage12b_partdesign_b` ca. 1000 s, `stage12b_partdesign_a` ca. 340-585 s, die ersten 15 Gates zusammen ca. 5 min.
Ziel: kuerzere Laufzeit ohne Verlust an Pruefumfang. Nur auf Benutzerauftrag, nicht Teil des Releases.
1. **Messung zuerst:** Zeit je Tool-Aufruf aus den Transkripten auswerten (Screenshots, Recomputes, Speichern/Oeffnen); erst danach Code aendern.
2. **Lange Gates teilen:** `stage12b_partdesign_b` (und ggf. `_a`) in zwei Gates, damit der Engpass sinkt.
3. **Parallele Instanzen:** Gates auf mehrere FreeCAD-GUI-Instanzen mit eigenem Port und eigenem Ready-File verteilen
   (Durchgang 1 und 2 getrennt); Ergebnisbericht zusammenfuehren. Voraussetzung: Gates teilen keine Dateien/Dokumente.
4. **Durchgangszahl:** Zwischenlaeufe mit einem Durchgang, Vollpruefung mit zwei nur vor Freigaben (Regel in AGENTS.md abstimmen).
5. **Zielgerichtete Laeufe:** Kern (Gates 1-15, ca. 5 min) plus nur das betroffene Gate bei Aenderungen in einem Bereich.
Abnahme: Gesamtlaufzeit gemessen (Ziel grob unter 40 min), Ergebnisse gleichwertig zu einem seriellen Lauf (50/50 auf 1.1.4 und 26.3.0).

## Folgeplan nach Release 1.6.0 (Benutzer, 2026-12-20)
Reihenfolge wird Schritt fuer Schritt abgearbeitet; jeder Schritt einzeln auf Benutzerauftrag, mit Abnahme, `memory.md`- und
CHANGELOG-Eintrag. C7e (Kommentieren im Modell) ist bewusst **nicht** enthalten. Der Wartungsschritt "S12-Laufzeit" (oben) gehoert
dazu (Schritt F).

**Mehr-Agenten-Betrieb (A1-A4)**. Ist-Stand: je Agent ein eigener MCP-Prozess, alle an derselben Bruecke (`127.0.0.1:9875`);
Ausfuehrung seriell im GUI-Thread; aktives Dokument, Undo-Verlauf, Auswahl und Jobs sind gemeinsamer Zustand; keine Anmeldung.
- **A1 Eine FreeCAD-Instanz je Agent (Doku + Test) - umgesetzt 2026-12-20, geprueft:** Port-Wahl (`connect`, Startskript), Anleitung in README/`docs/`, Test mit zwei
  Instanzen und zwei MCP-Prozessen gleichzeitig (keine Kreuzwirkung). Klein. Abnahme: Doku + Gate gruen auf Windows und Linux.
- **A2 Dokument-Eigentuemer/Sperren (Vertrag) - umgesetzt 2026-12-20 nach Konzeptfreigabe (E1 je Dokument; E2-E4 Empfehlungen), geprueft:** Agent beansprucht ein Dokument, andere duerfen lesen, Schreibzugriffe liefern einen
  strukturierten Fehler (z. B. `document_locked`); Freigabe, Zeitablauf, Verhalten bei Verbindungsverlust. Zuerst Konzept und
  Vertrag in `docs/CONTRACTS.md`, dann Umsetzung. Ohne Zustimmung zum Konzept nicht beginnen. Gross.
- **A3 Token fuer die Bruecke (opt-in) - umgesetzt 2026-12-20, geprueft:** gemeinsames Geheimnis zwischen MCP-Server und Addon, ohne es in Logs oder Antworten zu
  zeigen; Standard bleibt aus (Rueckwaertskompatibilitaet). Mittel.
- **A4 Agentenkennung im Protokoll - umgesetzt 2026-12-20, geprueft:** Aufrufer-ID in Auftragsprotokoll/Fehlern, damit nachvollziehbar ist, wer was geaendert hat. Klein bis mittel.

**Weitere Schritte**
- **B Nutzerdoku - umgesetzt 2026-12-20 (`docs/USER_GUIDE.md`, Host-Test):** Beispiel-Workflows, fertige Konfigurationen fuer Claude Desktop und weitere Clients.
- **C Lint schaerfen - umgesetzt 2026-12-21, geprueft (Gate jetzt `E9` + alle `F`-Regeln):** die 36 Treffer der weiteren Ruff-F-Regeln beheben, Regeln schrittweise ins Gate aufnehmen.
- **D Freigabedialoge - umgesetzt 2026-12-21, geprueft:** Modus `all` per MCP-Gate (`tests/live_agents_approval.py`, Phasen `all_deny`/`all_allow`), Gate gruen auf Windows 1.1.4 und 26.3.0 sowie Linux/WSL2 1.1.4 und 26.3.0; echter Dialog mit Mausbedienung durch den Benutzer (`tests/live_agents_mouse.py`: Nein -> unveraendert, Ja -> geloescht). Computer-Use-Zugriff lehnte der Benutzer ab, daher klickte er selbst. Beobachtung: im Modus `all` fragt `create_document` nicht (es aendert kein vorhandenes Dokument).
- **E Plattformen - bearbeitet 2026-12-21: nicht pruefbar (kein Mac, kein natives Linux, WSL2 ohne `sudo` fuer Flatpak); Ergebnis `docs/PLATFORMS.md` (Status-Tabelle und Pruefablauf fuer Dritte, Pfadlogik per Host-Test).** native Linux-Rechner, Flatpak, macOS pruefen, soweit Hardware/Zugang vorhanden; sonst als ungeprueft ausweisen.
- **F Stage-12-Laufzeit (S12-Laufzeit, siehe oben) - umgesetzt 2026-12-20, geprueft (Ergebnisse unten).**
- **G CAM-Luecken - bearbeitet 2026-12-21: Waterline umgesetzt (13m), Tapping fuer Ziel GRBL nicht sinnvoll, Simulation ausgeschlossen (siehe `docs/CAM.md` 13m).** Waterline (braucht opencamlib, Machbarkeit zuerst pruefen), Tapping, Simulation; jeweils erst Machbarkeitsprobe.
- **H Testvergleich - 2026-12-20 durchgefuehrt, Bericht auf Wunsch des Benutzers nicht im Repo; Kandidaten nicht umgesetzt.**
Vorschlag fuer die Reihenfolge: A1 -> F -> A3 -> A4 -> A2 -> D -> C -> B -> E -> G -> H (F frueh, weil sie jeden weiteren Schritt beschleunigt).

**A1 Stand (2026-12-20):** `FREECAD_MCP_HOST`/`FREECAD_MCP_PORT` (Addon: ueberschreibt die Port-Einstellung, `endpoint.py`; Server:
`default_endpoint()`, `connect` ohne Argumente folgt der Variable; ungueltiger Port = Fehler; Portkonflikt nennt die Variable). Gate
`tests/live_agents_instances.py --freecad <exe> [--ports a,b]` startet zwei isolierte GUIs und zwei MCP-Server, beide Agenten legen
gleichnamige Dokumente an und aendern gleichzeitig; Undo/Loeschen in einer Instanz laesst die andere unberuehrt. Gruen auf FreeCAD 1.1.4
und 26.3.0, Windows und Linux/WSL2; Host `tests/test_endpoint.py` (3). README (EN/DE) Abschnitt "Several agents". Nicht geprueft: mehr als
zwei Instanzen, Instanzen unter verschiedenen Benutzerkonten, gemeinsame Instanz (A2). Beobachtung: `get_status` meldet vor `connect`
"Not connected", obwohl andere Tools selbst verbinden (bestehendes Verhalten, nicht geaendert).

## A2 Konzeptentwurf: Dokument-Eigentuemer und Sperren (2026-12-20, NICHT umgesetzt, wartet auf Zustimmung)

Ausgangslage (geprueft im Code): Die Bruecke kennt keine Aufrufer-Identitaet; `execute_function(module, function, args_json)` laeuft seriell im
GUI-Thread. Es gibt keine Klassifizierung "lesend/aendernd" je Tool (nur die Texte von `property_read_only`-Fehlern). Aktives Dokument, Undo-Verlauf
und Auswahl sind pro Instanz gemeinsam; Undo/Redo wirkt auf das aktive Dokument, ein zweiter Agent kann also den Verlauf des ersten veraendern.

**Ziel:** mehrere Agenten teilen eine Instanz (z. B. gleiche GUI, ein Agent baut, einer prueft), ohne sich still zu ueberschreiben. Kein
Sicherheitsmerkmal gegen boesartige Clients (dafuer A3), sondern Schutz vor Versehen.

**Vorschlag (opt-in, Default aus, `FREECAD_MCP_LOCKS=1` im Addon; ohne Schalter bleibt alles wie heute):**
1. *Identitaet:* Der MCP-Server erhaelt eine Agenten-ID (`FREECAD_MCP_AGENT_ID`, sonst zufaellige UUID je Prozess) und sendet sie bei jedem
   Aufruf als zusaetzlichen Wert. Weg: neue RPC-Methode `execute_function_as(agent, module, function, args_json)`; die alte Methode zaehlt als
   anonymer Agent `unknown`. Die ID ist eine Kennung, kein Beweis (siehe A3/A4).
2. *Klassifizierung:* Eine zentrale Tabelle `OPERATION_ACCESS` (Modul.Funktion -> `read` | `write` | `session`) im Addon; ein Host-Test
   erzwingt, dass jedes registrierte Tool eingetragen ist (so wie der Smoke-Test umbenannte Tests erkennt). Unbekannte Funktionen gelten als `write`.
3. *Sperrtabelle:* je Dokumentname ein Eintrag `{owner, since, expires_at}`; nur im Speicher der Instanz. Neue Tools (opt-in, Toolset `coordination`):
   `claim_document(document, ttl_seconds=900)`, `release_document(document)`, `get_document_locks()`. Wiederholtes Beanspruchen durch denselben Agenten
   verlaengert; `force=true` ist nicht vorgesehen.
4. *Durchsetzung:* `write` auf ein Dokument mit fremdem Eigentuemer -> `document_locked` (Felder `owner`, `since`, `expires_at`, `document`), nichts
   geaendert. `read` bleibt erlaubt. Ein nicht beanspruchtes Dokument ist frei: der erste schreibende Agent bekommt es nicht automatisch, damit
   bestehende Ablaeufe nicht ploetzlich blockieren. Undo/Redo/Speichern/Schliessen zaehlen als `write` auf das betroffene Dokument; `create_document`
   und `open_document` als `session`.
5. *Ablauf und Verbindungsverlust:* Zeitablauf (Default 15 min, Obergrenze 4 h) gibt frei. Es gibt keinen Heartbeat und keinen Verbindungsabbruch-
   Hook im XML-RPC; ein toter Agent haelt die Sperre also hoechstens bis `expires_at`. Neustart von FreeCAD loescht alle Sperren.
6. *Aktives Dokument:* Tools ohne `document`-Argument wirken auf das aktive Dokument. Das ist der groesste Stolperstein: Agent B kann per
   `activate_document` das aktive Dokument von Agent A wechseln. Vorschlag: bei aktiven Sperren verlangt ein `write` ohne explizites `document`
   einen Treffer auf ein eigenes beanspruchtes Dokument, sonst Fehler `document_required` (nur im Sperrmodus, kein Eingriff in den Default).

**Offene Entscheidungen (bitte klaeren):**
- E1: Reicht eine Sperre je Dokument, oder sind Sperren je Objekt/Body gewuenscht? (Empfehlung: je Dokument; Objektebene waere gross und fehleranfaellig.)
- E2: Soll ein Schreibzugriff auf ein nicht beanspruchtes Dokument im Sperrmodus erlaubt bleiben (Empfehlung: ja) oder Beanspruchen Pflicht sein?
- E3: Neue Tools in einem opt-in Toolset `coordination` (Default bleibt 210 Tools) oder immer sichtbar? (Empfehlung: opt-in.)
- E4: Reihenfolge: A2 erst nach A3 (Token) und A4 (Agenten-ID im Log), weil beide die Identitaet liefern (Empfehlung: A4 vor A2, wie im Plan).

**Abnahme (Entwurf):** Host-Tests fuer Tabelle/Klassifizierung/Ablauf; Live-Gate mit einer Instanz und zwei MCP-Prozessen: A beansprucht, B liest
(ok), B schreibt (`document_locked`, Modell unveraendert), A gibt frei, B schreibt (ok), Ablauf nach kurzer TTL, `document_required`, Undo von B
trifft nicht das Dokument von A. Windows und Linux, 1.1.4 und 26.3.0; Default-Verhalten ohne Schalter unveraendert (Toolzahl, Schemas, Stage-12).
**Nicht Teil:** Benutzerkonten, Netzwerk-Authentisierung, Sperren auf Dateiebene, Schutz vor absichtlichem Umgehen.

**A2 Stand (2026-12-20):** Umgesetzt wie im Konzept freigegeben (E1 je Dokument, E2-E4 Empfehlungen): opt-in `FREECAD_MCP_LOCKS=1` im Addon plus Toolset `coordination`,
Agenten-ID per HTTP-Header `X-FreeCAD-MCP-Agent`, Einstufung lesend/Sitzung/schreibend in `locks.py` (Host-Test erzwingt sie), Durchsetzung in `execute_function` und
`start_job`. Abweichungen vom Entwurf: kein Fehler `document_required` (jede schreibende Operation verlangt ohnehin `doc_name`); Eigentuemer und Ablauf stehen in
`diagnostics` (`references` kennt nur Standardfelder). Vertrag: `docs/CONTRACTS.md` "Dokumentsperren"; Doku: README EN/DE. Gate `tests/live_agents_locks.py --freecad <exe>` gruen auf
FreeCAD 1.1.4 und 26.3.0, Windows und Linux/WSL2; Host `tests/test_locks.py` (12), gesamt 141/141; A1-Gate danach gruen (1.1.4/Windows). Nicht geprueft: Stage-12-Gesamtlauf und
native Suite nach A2 (Standardpfad nur durch den Header und einen Aufruf von `locks.enforce` beruehrt), mehr als zwei Agenten, ruff lokal (nicht installiert; CI prueft).
A4 (Agenten-ID im Log) bleibt offen, kann aber die jetzt vorhandene Identitaet nutzen.

**A4 Stand (2026-12-20):** `get_activity_log` (Toolset `coordination`, jetzt 4 Tools / 214), Ring von 500 aendernden Aufrufen mit Agenten-ID, Status und `job_id`; `get_job.submitted_by`;
`document_locked.diagnostics.requested_by`. Beim Live-Gate fiel eine A2-Luecke auf: Schreibzugriffe ohne `doc_name` (Standard = aktives Dokument, z. B. `undo`) umgingen die Sperre;
jetzt `document_required`, solange ein anderer Agent eine gueltige Sperre haelt. Gate `tests/live_agents_locks.py` gruen auf 1.1.4 und 26.3.0, Windows und Linux/WSL2; Host 146 Tests (zuletzt die drei betroffenen Module erneut gruen).
Nicht geprueft: Stage-12-Gesamtlauf und native Suite nach A2/A4. Naechster Schritt auf Benutzerwunsch: F (Stage-12-Laufzeit) vor A3.

**F Stand (2026-12-20, S12-Laufzeit):** (1) *Messung:* `mcp_smoke.py` schreibt je Gate Sekunden je Tool in den Report (`tool_seconds`). Befund: Ein Aufruf kostet mindestens ca. 18 ms (Ping + Aufruf, je neue TCP-Verbindung)
und der GUI-Executor wartete im 50-ms-Takt; teuerste Posten im Gate `stage12b_draft` waren `draft_inspect` (596 Aufrufe, ca. 0,4-0,95 s) und `list_objects`, im Gate `stage12b_partdesign_b` `list_objects`/`get_properties`/`measure`.
(2) *Executor:* sofortige Weckung der GUI statt 50-ms-Polling (`gui_executor._make_waker`, queued Signal; Timer bleibt Sicherheitsnetz; keine Verschachtelung waehrend `updateGui`). Einzelgate ohne Last:
`stage12b_draft` 806 s -> 541 s, `stage12b_partdesign_b` 720 s -> 551 s. (3) *Parallele Instanzen:* `tests/run_stage12_parallel.py` (`--workers N`, `--passes 1|2`, `--gates`, `--weights`), Aufgaben `--stage12-tasks=1:gate,...` in `mcp_smoke.py`;
LPT-Verteilung nach gemessener Dauer, je Worker eine isolierte GUI (Profil, Port, Ready-Datei, Popups aus), vor jedem Gate werden uebrig gebliebene Dokumente geschlossen (A4 verlangt eine leere Instanz; in der ersten Linux-Verteilung brach A4 deshalb ab),
Bericht wird zusammengefuehrt, Exit 0 nur bei allen 50 Aufgaben. Host `tests/test_stage12_parallel.py` haelt die Gate-Liste synchron. (4) *Durchgaenge:* Zwischenlaeufe duerfen `--passes 1`, Freigabepruefung behaelt beide (AGENTS.md). (5) *Gezielt:* `--gates`.
*Umgesetzt 2026-12-21:* die beiden laengsten Gates sind geteilt (`stage12b_draft` -> `stage12b_draft` + `stage12b_draft_arrays`; `stage12b_partdesign_b` -> `_b` (features) + `_b_patterns` + `_b_edits`; je ein Rumpf mit `scope`-Parameter in `mcp_smoke.py`, Einzelschalter `--stage12b-draft-arrays-only`, `--stage12b-partdesign-b-patterns-only`, `--stage12b-partdesign-b-edits-only`). Gemessen (Windows 1.1.4): draft 430 s + arrays 240 s statt ca. 800 s, partdesign_b 87 s + 103 s + 154 s statt ca. 300-550 s; 28 Gates, 56 Aufgaben.
*Nicht umgesetzt:* Ping je Aufruf sparen (verworfen: bricht den Robustheitsvertrag `ConnectionError` nach Bruecken-Neustart; `test_connection_robustness`), `draft_inspect`/`list_objects` beschleunigen.
*Gemessen (3 Worker, 4-Kern-Laptop, beide Durchgaenge, 50/50):* Windows 1.1.4 2941-2974 s (mit Last durch Videowiedergabe, Popups an), 2549 s auf dem A3-Stand, Windows 26.3.0 1899 s, Linux/WSL2 1.1.4 1384 s, Linux/WSL2 26.3.0 1711 s (seriell: 92-158 min). Ziel unter 40 min erreicht (ausser Windows 1.1.4 unter Last).
Hinweis: WSL2 teilt `localhost` mit Windows; gleichzeitige Laeufe duerfen keine Ports teilen (Treiber ab 9960, A-Gates 99xx).
