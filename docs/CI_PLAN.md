# Plan: Test-CI und Testqualitaet (Vorschlag)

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
  Diagnose. Teilweise durch vorhandene Sketch-Diagnose abgedeckt; erst Luecken gegen `docs/COVERAGE.md`
  pruefen, dann entscheiden.
- Umgesetzt 2026-12-19: Luecken waren offene Profile, einzelne Punkte, degenerierte Geometrie, ungueltige oder
  ungenutzte Objekte, Body-Zustaende (DoF/Konflikte deckte `sketch_info` ab). Entscheidung: ein lesendes Tool
  `lint_document` im Kern-Toolset (Modul `lint_ops.py`), Befund-Codes siehe CHANGELOG. Abnahme: erreicht
  (Host 117/117, nativ gruen auf 1.1.4 und 26.3.0). Bridge-API-Anhebung folgt mit dem Release.

### C7 Hygiene und Produktfunktionen (Plan 2026-12-19, noch nichts umgesetzt)
Der Benutzer hat C7 am 2026-12-19 zur Planung freigegeben. Zerlegung in Teilstufen, einzeln abnehmbar, jede nur auf Auftrag.
Ausgangslage: Workflows `test`, `freecad-smoke`, `traffic`; keine CodeQL-, Dependabot-, pre-commit-, Ruff- oder
Docker-Konfiguration; `freecadcmd` reicht fuer den Addon-Executor nicht (C4-Befund), Linux laeuft ueber Xvfb/WSLg.

**C7a Statische Analyse und Abhaengigkeitspflege (klein, ohne Produktaenderung)**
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

**C7c Headless-Betrieb fuer Nutzer (nur Dokumentation und Startskript)**
- Echter Headless-Modus ist wegen der GUI-Ereignisschleife nicht moeglich. Machbar und bereits nachgewiesen: Xvfb.
  Ergebnis: Abschnitt in README (Linux, Xvfb, Port, Umgebungsvariablen, Timeouts) und `scripts/run_headless_linux.sh`;
  optional Linux-Runner-Job in `freecad-smoke` (nur `workflow_dispatch`).
- Abnahme: Skript startet FreeCAD unter Xvfb, `mcp_smoke --contracts-only` gruen auf Linux 1.1.4 und 26.3.0.

**C7d Freigabedialoge im Addon (Produktfunktion, Vertragsaenderung)**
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

**C7e Raeumliche Kommentare (Spatial Comments, Konzept offen)**
- Meine Lesart des Stichworts aus dem Wettbewerbsvergleich (Quelle nicht erneut geprueft): eine Funktion, bei der der Benutzer im Modell an einer Stelle, Flaeche oder Kante
  einen Kommentar hinterlaesst, den der Assistent lesen und darauf antworten kann. Das ist eine Produktfunktion mit
  eigener Datenablage im Dokument (z. B. eigenes Objekt mit Referenz auf Objekt/Subelement/Punkt) und GUI-Bedienung.
- Offene Fragen an den Benutzer: Soll es ueberhaupt kommen? GUI-Bedienung oder nur per Werkzeug (`add_comment`,
  `list_comments`, `resolve_comment`)? Persistenz in der FCStd-Datei (Format-Nebenwirkung auf Fremdnutzer)? Ohne
  Antwort nicht beginnen; bei Zustimmung eigenes Konzeptdokument vor jeder Implementierung.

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
