# Testvergleich mit blwfish/freecad-mcp (Plan H, 2026-12-20)

Zweck: Einordnen, wie die Tests dieses Projekts im Vergleich zu `blwfish/freecad-mcp` aufgebaut sind, und welche Ideen noch uebernommen
werden koennten. **Methode und Grenzen:** Gelesen wurden die oeffentliche Dateiliste (Stand 2026-12-20, letzter Push 2026-12-16), die Workflows,
`assert_tests_ran.py`, `DEFERRED_TESTS.md` und `SPEC-fc-suite-derived-integration-tests.md`. Die Tests von blwfish wurden **nicht ausgefuehrt**
(sie pruefen deren eigenen Code und sind mit unseren nicht austauschbar); Zahlen unserer Seite sind gemessen, Zahlen von blwfish stammen aus
dem Repo-Baum oder deren README. Kein Urteil ueber Qualitaet, nur Vergleich der Vorgehensweise.

## Kennzahlen

| | dieses Projekt | blwfish/freecad-mcp |
|---|---|---|
| Tools | 210 Standard (bis 262+ mit Opt-in-Toolsets) | 32 (Angabe der README) |
| Testdateien ohne FreeCAD | 15 `tests/test_*.py`, 156 Tests (unittest) | 79 Dateien `tests/unit/` (pytest, mit FreeCAD-Mocks) |
| Tests mit echtem FreeCAD | `freecad_integration.py` 119 native Tests (GUI-Instanz); `mcp_smoke.py` 25 Gates x 2 Durchgaenge = 50 Aufgaben ueber den echten MCP-Transport | 26 Dateien `tests/integration/` (headless `FreeCADCmd`, pytest) |
| Laufzeit des Gesamtlaufs | seriell 92-158 min, parallel (F) 23-32 min | Integrationsjob mit 5 min Timeout je Slot |
| CI | `test.yml`: Host-Tests Python 3.10/3.12/3.13 (Ubuntu) und 3.10 (Windows), neuestes `mcp` 2.x, Ruff, CodeQL, `freecad-smoke` auf Abruf (9 native Tests, 1.1.4 und 26.3.0, Windows) | `tests.yml`: Unit-Tests Ubuntu und macOS, Python 3.11-3.14, Ruff; `integration-tests.yml`: Linux-AppImage 1.1.4 und Weekly-Dev-Build; `windows-tests.yml` (beratend) |
| Plattformen mit Gesamtlauf | Windows und Linux/WSL2, FreeCAD 1.1.4 und 26.3.0 | Linux-AppImage in CI, macOS lokal |
| Freier Python-Pfad | im Normalbetrieb aus; Abnahme ohne `execute_python` | `execute_python` ist Teil der Tools und der Tests (`test_execute_python_ops.py`) |

## Schon uebernommen (aus dem Vergleich vom 2026-12-18, `docs/CI_PLAN.md`)
- Konsistenztests Version/Toolzahl/README (C2), API-Surface-Snapshot je FreeCAD-Version (C3), Lint-Idee fuer Modelle (`lint_document`, 1.6.0), Ruff-Gate, Matrix mit neuestem SDK, Robustheitstests (C5).
- Bruecken-Token (A3): blwfish nennt einen Token fuer den TCP-Pfad unter Windows; hier jetzt als opt-in `FREECAD_MCP_TOKEN`.

## Unterschiede, die bleiben (bewusst)
- **Transportnaehe:** Unsere Abnahme laeuft ueber den echten MCP-Stdio-Transport gegen eine GUI-Instanz; blwfish testet Handler direkt headless. Beides findet andere Fehler (unserer: GUI-Executor, Undo/Redo mit Qt-Ereignisschleife, Screenshots, TechDraw-Rendering; deren: schnellere Rueckmeldung ohne GUI).
- **Gate-Tiefe:** Unsere Gates pruefen Geometrie, Masse, Undo/Redo, Speichern/Oeffnen und Austausch je Variante (Matrix in `docs/COVERAGE.md`); blwfish nennt Lauf-Szenarien (`docs/scenario-*.md`), keine Variantenmatrix.
- **Unit-Tests mit Mocks:** blwfish hat 79 Mock-Dateien (`_freecad_mocks.py`). Hier gibt es bewusst nur wenige FreeCAD-freie Tests fuer Regeln (Sperren, Token, Endpunkte, Konsistenz); alles Geometrische laeuft gegen echtes FreeCAD, damit Mocks nicht von FreeCAD abdriften.

## Kandidaten zum Uebernehmen (noch nicht umgesetzt, jeweils eigener Schritt)
1. **"Nichts lief"-Wache** (`assert_tests_ran.py`): CI faellt, wenn ein Lauf formal gruen ist, aber null Tests bestanden hat. Bei uns: `freecad-smoke` und `test.yml` pruefen die Zahl bestandener Tests (z. B. "9/9", Mindestzahl Host-Tests). Aufwand klein, Nutzen: kaputte Einrichtung sieht nicht gruen aus.
2. **Weekly-Dev-Slot** fuer FreeCAD (blwfish: `weekly-2026.12.09`): fruehe Warnung vor API-Drift. Bei uns: der API-Snapshot (C3) kann gegen den Weekly-Build laufen (nur `freecadcmd`, kein Gate), nicht das Stundenpaket.
3. **FreeCADs eigene Testmodule als Last** (Tier 2 aus deren SPEC: `TestCAMApp` u. a. als langer Job): wuerde unser Job-/Timeout-Verhalten mit fremder Last pruefen. Achtung Locale: ohne `PYTHONIOENCODING=utf-8` und UTF-8-`LANG` bricht der FreeCAD-Testlauf bei nicht-ASCII-Namen ab (von blwfish beschrieben, hier nicht nachgestellt).
4. **Windows-Tier-1** (`windows_safe`-markierte Unit-Tests): bei uns bereits Host-Tests auf Windows-Runner (3.10); kein Handlungsbedarf.
5. **macOS in der Host-Matrix:** kostet wenig, deckt Pfad- und Locale-Annahmen auf; die FreeCAD-Laeufe unter macOS bleiben ungetestet (siehe `README` Linux-Abschnitt, Plan E).
6. **Gelernte Lektion aus deren `DEFERRED_TESTS.md`:** Ein vermeintlicher Produktfehler (PartDesign-Revolution mit Nullvolumen) war eine geometrisch unmoegliche Testannahme. Fuer unsere Gates heisst das: Negativ- und Grenzfaelle immer gegen die geometrische Erwartung pruefen, nicht nur gegen "Fehler/kein Fehler". Kein Codeschritt, aber Reviewhinweis.

## Empfehlung
Kandidat 1 (klein, schnell) und Kandidat 2 (nur Snapshot) lohnen sich vor allem; Kandidat 3 erst nach Plan G (CAM-Luecken), weil er CAM-Last braucht; macOS (5) gehoert zu Plan E. Nichts davon ist umgesetzt oder getestet.
