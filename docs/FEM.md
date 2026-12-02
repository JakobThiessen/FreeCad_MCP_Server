# FEM: Abdeckungsmatrix und Abnahmevertrag (Stufe 15)

Stand: 2026-12-02. **Status: Stufe 15a (Vertrag + Laufzeitprobe) umgesetzt; 15b-15e nicht begonnen.
Jede Matrixzeile ist `fehlt`, bis eine Teilstufe sie abnimmt.**
Benutzerentscheidungen (2026-12-02): FEM als **opt-in Toolset `fem`**, **nur Gmsh** (kein Netgen).
Grundlage: [AGENTS.md](../AGENTS.md), [BIM.md](BIM.md) (Toolset-Muster), [CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Grenzen

- Plattform wie der Kern: FreeCAD 1.1.4, Windows, GUI-Bridge, echter MCP-stdio-Transport. Kein `execute_python`.
- **Nur linear-statische Analyse** mit CalculiX (ccx 2.22), Netz mit Gmsh 4.15, Volumenkoerper (Tet10).
  Ausgeschlossen: nichtlinear, Kontakt, Dynamik/Eigenfrequenz, Thermik, Buckling, CFD, Elmer/Z88/Mystran, Netgen,
  Balken-/Schalenelemente (spaeter gesondert), freie Solver-Decks und freie ccx-Argumente.
- **Keine Festigkeitszusage.** Ergebnisse sind Solver-Beobachtungen zu dem modellierten Lastfall; jede Antwort
  traegt einen Warnhinweis (kein Nachweis, Netz-/Randbedingungsabhaengig). Einheiten: mm, N, MPa, t/mm^3.
- Wiederverwendung: Geometrieauswahl (`resolve_subelement`, `select_subelement`), Jobs (`start_batch_job`, `get_job`,
  `cancel_job`), Eigenschaften, Undo/Redo, Speichern. Neue Werkzeuge nur fuer FEM-Semantik.

## Ist-Nachweis Laufzeit (2026-12-02, headless `freecadcmd` 1.1.4, eigener Prozess, Temp-Verzeichnis)

| Pruefung | Ergebnis |
|---|---|
| `ccx.exe` | `C:\Program Files\FreeCAD 1.1\bin\ccx.EXE`, Version 2.22, von `femsolver.settings` gefunden |
| `gmsh.exe` | `...\bin\gmsh.exe`, Version 4.15.0; FreeCAD-Einstellung `gmshBinaryPath` ist leer (Pfad wird aufgeloest, nicht gesetzt) |
| FEM-Module | `Fem`, `ObjectsFem`, `femtools.ccxtools`, `femmesh.gmshtools` importierbar |
| Kragbalken 1000x100x100, E=210000 MPa, F=1000 N | 25 237 Tet10, 40 455 Knoten; Verschiebung 0.19113 mm vs. analytisch FL^3/(3EI)=0.19048 mm, **Abweichung 0.34 %** (`tests/fem_native_feasibility.py`, `FEM15A_PASS`) |
| Spannung (Information) | von-Mises max 7.0 MPa (Einspannstelle, Singularitaet) vs. Biegespannung 6.0 MPa am Balken; Maximum nahe Einspannung ist netzabhaengig |

**Befunde fuer den Vertrag**

1. **Einheitenfalle:** `ConstraintForce.Force = 1000` (Zahl ohne Einheit) wird in FreeCAD-Basiseinheiten (mN) gelesen:
   Ergebnis 1000-fach zu klein (0.00019 mm). Server uebergibt Groessen immer als Quantity (`"1000 N"`); Tests pruefen das.
2. ccx liefert Exit-Code 0 auch bei `*ERROR`; Erfolg wird aus `.frd`/`.dat`/Konsolenausgabe beurteilt (15d).
3. Kraftrichtung braucht eine Richtungsreferenz (Kante/Flaeche); ohne sie gilt die Flaechennormale (Zug statt Biegung).
4. Gmsh-Pfad wird in `_probe_runtime` aus Einstellung, FreeCAD-`bin` und PATH aufgeloest (15a, nur lesend).

## Architektur

- Addon: `freecad_ai_bridge/fem_ops.py`; `import Fem/ObjectsFem` nur lazy. 15a liefert nur `_probe_runtime()`
  (in `get_capabilities` als `fem_runtime`: `usable`, `fem_module`, `ccx`/`gmsh` Pfad und Version, `problems`).
- Server: Werkzeuge mit Praefix `fem_`, Toolset `fem` **opt-in** (nicht im Default der 194 Tools), aktivierbar ueber
  `FREECAD_MCP_TOOLSETS=all,fem`. **Abhaengigkeit:** Der generische opt-in-Mechanismus entsteht in 14a (BIM, E1); 15b
  nutzt ihn wieder und fuegt nur `fem` hinzu. Bis dahin sind keine `fem_`-Tools registriert (Toolzahl unveraendert).
- Prozesse: ccx und Gmsh laufen als externe Prozesse im Arbeitsverzeichnis unter Temp, mit Timeout und Abbruch;
  keine frei waehlbaren Argumente, keine Skripte, kein beliebiger Dateipfad fuer Decks.

## Matrix

Zielstufen: 15a Vertrag/Laufzeit, 15b Analyse aufbauen, 15c Netz, 15d Solver-Job, 15e Ergebnisse und Gesamtabnahme.
Werkzeugnamen sind Vorschlaege. Art: R lesen, W Dokument aendern, J Job/externer Prozess.

| ID | Funktion | Quelle | Tool (Vorschlag) | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| M01 | Laufzeit melden (FEM-Modul, ccx, gmsh, Versionen, Probleme) | `_probe_runtime` | `get_capabilities.fem_runtime` | R | getestet (Host) | 15a | Fehlende Teile werden strukturiert gemeldet, kein Absturz; Versionen 2.22 / 4.15.0 |
| M02 | Native Machbarkeit Gmsh+ccx | FEM-API | `tests/fem_native_feasibility.py` | J | getestet (nativ) | 15a | Abweichung <= 3 % gegen FL^3/(3EI) (gemessen 0.34 %) |
| M10 | Analyse anlegen (Container, Solver static/linear) | makeAnalysis/makeSolverCalculiXCcxTools | `fem_create_analysis` | W | fehlt | 15b | Analyse lesbar, Undo/Redo, Speichern/Reopen; zweite Analyse im selben Dokument isoliert |
| M11 | Material setzen (Stahl/Alu/frei: E, nu, Dichte) | makeMaterialSolid | `fem_set_material` | W | fehlt | 15b | E/nu gegen Eingabe; Einheiten MPa/kg/m^3; nu<=0 oder >=0.5, E<=0 abgelehnt |
| M12 | Einspannung (fest, Verschiebung gesperrt) | makeConstraintFixed | `fem_add_constraint` (`kind`) | W | fehlt | 15b | Referenz per revisionsgeprueftem Flaechenverweis; veraltete Referenz -> Fehler |
| M13 | Kraft (Betrag, Richtung per Kante/Flaeche/Vektor), Druck, Gravitation | makeConstraintForce/Pressure/SelfWeight | `fem_add_constraint` | W | fehlt | 15b | Quantity-Pflicht (N, MPa); Zahl ohne Einheit abgelehnt oder als N dokumentiert; Richtung gegen Soll |
| M14 | Constraints/Material lesen, aendern, loeschen | Properties | `fem_inspect`, `fem_edit_constraint` | R/W | fehlt | 15b | begrenzte Antwort; Aenderung wirkt im naechsten Lauf; Referenz auf nicht vorhandene Geometrie -> Fehler |
| M20 | Gmsh-Netz erzeugen (max/min Elementgroesse, Ordnung 1/2) | makeMeshGmsh/GmshTools | `fem_create_mesh` | W/J | fehlt | 15c | Netz auf Quader/Zylinder; Elementzahl plausibel; Limit (z. B. 500 000 Elemente) -> Ablehnung vor Start |
| M21 | Netzinfo und Qualitaet (Knoten, Elemente, Seitenverhaeltnis) | FemMesh | `fem_mesh_info` | R | fehlt | 15c | Zahlen gegen Einzelzaehlung; leeres Netz -> Fehler |
| M30 | Lauf vorbereiten und pruefen (fehlende Einspannung, Material, Netz, Last) | `check_prerequisites` | `fem_check` | R | fehlt | 15d | Negativfaelle liefern verwertbare Liste; keine Dateien geschrieben |
| M31 | Solver als Job (Start, Status, Abbruch) | ccxtools/Jobs | `fem_solve` + `get_job`/`cancel_job` | J | fehlt | 15d | ccx-`*ERROR`/singulaer/Timeout als strukturierter Fehler; kein Teilzustand; Wiederholung nach Timeout nicht blind dupliziert |
| M40 | Ergebnisse (max. Verschiebung/von-Mises + Ort, Reaktionskraefte) | FemResultObject | `fem_get_results` | R | fehlt | 15e | Kragbalken gegen FL^3/(3EI) <= 3 %; Summe Reaktionskraefte = Last; Warnhinweis je Antwort |
| M41 | Ergebnisansicht (Verformung/Spannung einfaerben) und Screenshot | Result view | vorhandenes `capture_view` + Option | R | fehlt | 15e | optional (GUI); nur wenn headless-sicher |
| M42 | Konvergenz: zwei Netzgroessen vergleichen | -- | zwei `fem_solve`-Laeufe | R | fehlt | 15e | feineres Netz naeher an Analytik; Hinweis bei grosser Abweichung |

## Referenzaufgaben

- **FA1 Kragbalken (15e):** 1000x100x100 mm Stahl (E=210000 MPa, nu=0.3), Flaeche x=0 fest, Querkraft 1000 N auf x=L.
  Soll: delta = F L^3 / (3 E I) = 0.1905 mm (Toleranz 3 %); Reaktionskraft 1000 N; Netzverfeinerung nicht weiter weg.
  Bearbeiten: Kraft auf 2000 N -> doppelte Verschiebung; Material Alu -> Verschiebung ~ E-Verhaeltnis. Undo/Redo, Reopen.
- **FA2 Negativfaelle:** nicht eingespannt (singulaer), Material fehlt, veraltete Flaechenreferenz, Netz zu fein,
  Timeout/Abbruch -> jeweils strukturierter Fehler, kein Teilmodell.
- **FA3 Bauteil aus dem Kern (optional):** Flansch aus PartDesign, Last auf Bohrungsflaeche; nur Plausibilitaet
  (Reaktionskraefte, Richtung), keine Nachweiszusage.

## Abnahmekriterien (zusaetzlich zu G)

- FA1/FA2 ohne `execute_python` ueber den echten MCP-Transport, `raw_python=false`.
- Toolset-Gating `fem` (Default unveraendert 194 Tools), Schema-/Vertragstests, Capabilities melden ccx/gmsh/Version.
- Fremddokument-Isolation und Rollback; Jobabbruch beendet ccx/gmsh-Prozess; Temp-Verzeichnis wird aufgeraeumt.
- Jede Ergebnisantwort enthaelt den Hinweis "Solver-Beobachtung, keine Festigkeitsfreigabe".
- Regression: `--stage12-only` bleibt gruen.

## Offene Entscheidungen

- **F1 Referenzfreigabe der Toolzahl:** Zahl der FEM-Tools nach 15b-15e (ca. 10-12) und ob sie spaeter in den
  Default aufgenommen werden; Vorschlag: opt-in bleibt bis nach 15e.
- **F2 Netzlimit:** Standard-Obergrenze der Elementzahl (Vorschlag 500 000) und Job-Timeout (Vorschlag 600 s).
- **F3 Arbeitsverzeichnis:** Ergebnisdateien (`.frd`/`.inp`) nur im Temp-Verzeichnis, nicht im Dokumentordner.
  Soll eine Ausgabe ins Dokumentverzeichnis moeglich sein (Export-Pfad wie in Stufe 11)?
- **F4 Zusammenfuehrung:** `get_capabilities`/Toolset-Mechanik werden parallel in der BIM-Session (14a) angefasst;
  vor 15b Merge-Reihenfolge klaeren.

## Nachweisstatus

15a: Laufzeitprobe (`_probe_runtime`) und natives Gate `tests/fem_native_feasibility.py` bestanden (siehe oben).
Nicht gelaufen: Live-/MCP-Gate gegen die Benutzer-GUI (Addon dort noch nicht neu installiert, `fem_ops.py` neu),
`--stage12-only`. Keine `fem_`-Tools registriert. Naechster Einstieg: F1-F4 klaeren, dann 15b.
