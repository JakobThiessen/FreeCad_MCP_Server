# FEM: Abdeckungsmatrix und Abnahmevertrag (Stufe 15)

[English](FEM.md) | **Deutsch**


Stand: 2026-12-03. **Status: Stufe 15a (Vertrag + Laufzeitprobe) abgenommen; 15b-15e umgesetzt und geprueft (15d/15e am 2026-12-04); Stage-12-Gesamtlauf auf dem 15e-Stand 50/50 bestanden (2026-12-04).
Jede Matrixzeile ist `fehlt`, bis eine Teilstufe sie abnimmt.**
Benutzerentscheidungen (2026-12-02): FEM als **opt-in Toolset `fem`**, **nur Gmsh** (kein Netgen).
Grundlage: [AGENTS.md](../AGENTS.de.md), [BIM.de.md](BIM.de.md) (Toolset-Muster), [CONTRACTS.de.md](CONTRACTS.de.md), [memory.md](../memory.de.md).

## Grenzen

- Plattform wie der Kern: FreeCAD 1.1.4, Windows, GUI-Bridge, echter MCP-stdio-Transport. Kein `execute_python`.
- Stand der Stufe 15: **linear-statische Analyse** (spaetere Erweiterungen siehe unten) mit CalculiX (ccx 2.22), Netz mit Gmsh 4.15, Volumenkoerper (Tet10).
  Ausgeschlossen (Stand Stufe 15, Kontakt seit 2026-12-30 siehe unten): nichtlinear, Kontakt, Dynamik/Eigenfrequenz, Thermik, Buckling, CFD, Elmer/Z88/Mystran, Netgen,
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
  `FREECAD_MCP_TOOLSETS=all,fem`. Der generische Mechanismus (`OPT_IN_TOOLSETS` in `schema.py`) stammt aus 14a; 15b fuegt nur
  `fem` hinzu. 15b: 5 Tools, 15c: 2, 15d/15e: 5 weitere (12 Tools; `all,fem` = 206, `all,bim,fem` = 229), keine Batch-Schritte. `bridge_api_version` bleibt 0.11.0
  (rein additiv, opt-in).
- 15b-Eigenheiten (FreeCAD 1.1.4): Selbstgewicht ist ein Python-Feature (`TypeId Fem::ConstraintPython`, Proxy-Typ
  `Fem::ConstraintSelfWeight`, Beschleunigung `GravityAcceleration`, Richtung -Z); Kraftrichtung nur ueber gerade Kante oder
  ebene Flaeche (kein freier Vektor); Material gilt fuer das ganze Modell (ein Material je Analyse); Loeschen eines Constraints
  geht ueber `preview_delete`/`delete_objects` (Analysemitgliedschaft zaehlt wie BIM-Containment nicht als Abhaengigkeit).
- Prozesse: ccx und Gmsh laufen als externe Prozesse im Arbeitsverzeichnis unter Temp, mit Timeout und Abbruch;
  keine frei waehlbaren Argumente, keine Skripte, kein beliebiger Dateipfad fuer Decks.

## Matrix

Zielstufen: 15a Vertrag/Laufzeit, 15b Analyse aufbauen, 15c Netz, 15d Solver-Job, 15e Ergebnisse und Gesamtabnahme.
Werkzeugnamen sind Vorschlaege. Art: R lesen, W Dokument aendern, J Job/externer Prozess.

| ID | Funktion | Quelle | Tool (Vorschlag) | Art | Status | Stufe | Pruefkriterium |
|---|---|---|---|---|---|---|---|
| M01 | Laufzeit melden (FEM-Modul, ccx, gmsh, Versionen, Probleme) | `_probe_runtime` | `get_capabilities.fem_runtime` | R | getestet (Host) | 15a | Fehlende Teile werden strukturiert gemeldet, kein Absturz; Versionen 2.22 / 4.15.0 |
| M02 | Native Machbarkeit Gmsh+ccx | FEM-API | `tests/fem_native_feasibility.py` | J | getestet (nativ) | 15a | Abweichung <= 3 % gegen FL^3/(3EI) (gemessen 0.34 %) |
| M10 | Analyse anlegen (Container, Solver static/linear) | makeAnalysis/makeSolverCalculiXCcxTools | `fem_create_analysis` | W | getestet (nativ, MCP) | 15b | Analyse lesbar, Undo/Redo, Speichern/Reopen; zweite Analyse im selben Dokument isoliert |
| M11 | Material setzen (Stahl/Alu/frei: E, nu, Dichte) | makeMaterialSolid | `fem_set_material` | W | getestet (nativ, MCP) | 15b | E/nu gegen Eingabe; Einheiten MPa/kg/m^3; nu<=0 oder >=0.5, E<=0 abgelehnt |
| M12 | Einspannung (fest, Verschiebung gesperrt) | makeConstraintFixed | `fem_add_constraint` (`kind`) | W | getestet (nativ, MCP) | 15b | Referenz per revisionsgeprueftem Flaechenverweis; veraltete Referenz -> Fehler |
| M13 | Kraft (Betrag, Richtung per Kante/Flaeche/Vektor), Druck, Gravitation | makeConstraintForce/Pressure/SelfWeight | `fem_add_constraint` | W | getestet (nativ, MCP) | 15b | Quantity-Pflicht (N, MPa); Zahl ohne Einheit abgelehnt oder als N dokumentiert; Richtung gegen Soll |
| M14 | Constraints/Material lesen, aendern, loeschen | Properties | `fem_inspect`, `fem_edit_constraint` | R/W | getestet (nativ, MCP) | 15b | begrenzte Antwort; Aenderung wirkt im naechsten Lauf; Referenz auf nicht vorhandene Geometrie -> Fehler |
| M20 | Gmsh-Netz erzeugen (max/min Elementgroesse, Ordnung 1/2) | makeMeshGmsh/GmshTools | `fem_create_mesh` | W/J | getestet (nativ, MCP) | 15c | Netz auf Quader/Zylinder; Elementzahl plausibel; Limit (z. B. 500 000 Elemente) -> Ablehnung vor Start |
| M21 | Netzinfo und Qualitaet (Knoten, Elemente, Seitenverhaeltnis) | FemMesh | `fem_mesh_info` | R | getestet (nativ, MCP) | 15c | Zahlen gegen Einzelzaehlung; leeres Netz -> Fehler |
| M30 | Lauf vorbereiten und pruefen (fehlende Einspannung, Material, Netz, Last) | `check_prerequisites` | `fem_check` | R | getestet (nativ, MCP) | 15d | Negativfaelle liefern verwertbare Liste; keine Dateien geschrieben |
| M31 | Solver als Job (Start, Status, Abbruch) | ccxtools/Jobs | `fem_solve`, `fem_solve_status`, `fem_cancel_solve` (eigene Job-Verwaltung statt `get_job`/`cancel_job`: ccx ist ein externer Prozess, kein Batch-Auftrag) | J | getestet (nativ, MCP) | 15d | ccx-`*ERROR`/singulaer/Timeout als strukturierter Fehler; kein Teilzustand; Wiederholung nach Timeout nicht blind dupliziert |
| M40 | Ergebnisse (max. Verschiebung/von-Mises + Ort, Reaktionskraefte) | FemResultObject | `fem_get_results` | R | getestet (nativ, MCP) | 15e | Kragbalken gegen FL^3/(3EI) <= 3 %; Summe Reaktionskraefte = Last; Warnhinweis je Antwort |
| M41 | Ergebnisansicht (Verformung/Spannung einfaerben) und Screenshot | Result view | `fem_show_results` | R | getestet (MCP, 1.1.4, 26.3.0) | 15f | Bild zeigt die ganze Skala blau-gruen-rot; Legende gegen `fem_get_results`; verformt und unverformt verschieden; Sichtbarkeit und Dokument unveraendert; `keep_visible` |
| M42 | Konvergenz: zwei Netzgroessen vergleichen | -- | zwei `fem_solve`-Laeufe | R | getestet (MCP) | 15e | beide Netze (50/25 mm) innerhalb 3 % der Analytik und untereinander < 1 %; Monotonie wird nicht zugesagt (grobes Netz lag zufaellig naeher: 0.09 % gegen 0.26 %) |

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

- **F1 Toolzahl (entschieden 2026-12-03):** opt-in bleibt bis nach 15e (ca. 10-12 Tools); 15b liefert 5, 15c 2, 15d/15e 5 (12). **Endgueltig entschieden 2026-12-04: `fem` bleibt dauerhaft opt-in (`FREECAD_MCP_TOOLSETS=all,fem`), keine Default-Aufnahme.**
- **F2 Limits (entschieden 2026-12-03):** Netz hoechstens 500 000 Elemente (15c: Schaetzung `V / (0.1179 h^3)` vor dem Start, tatsaechliche Zahl danach), Gmsh-Timeout 600 s (15c); Solver-Job-Timeout 600 s ab 15d.
- **F3 Arbeitsverzeichnis (entschieden 2026-12-03):** Ergebnisdateien (`.frd`/`.inp`) nur im Temp-Verzeichnis, nicht im
  Dokumentordner (wirksam ab 15d).
- **F4 Zusammenfuehrung (erledigt 2026-12-03):** BIM-Kern ist in `main`; `OPT_IN_TOOLSETS` existiert, 15b fuegt nur `fem` hinzu.

## Nachweisstatus

15b (2026-12-03, Stand main ba6341d + 15b, FreeCAD 1.1.4): Host 87/87; native Suite 93/93 inkl.
`test_stage15b_fem_analysis_setup_native` (Analyse, Material, Constraints, Fehlerfaelle mit Rollback, Undo/Redo, Loeschen,
Speichern/Reopen, Fremddokument-Isolation); MCP-Gate `tests/live_fem_setup.py` auf eigener GUI Exit 0 (194 / 199 / 222
Tools, `raw_python=false`, Gating, Fehlercodes, Undo/Redo, Loeschen, Reopen); `mcp_smoke --contracts-only` Exit 0 (194).
15c (2026-12-03, FreeCAD 1.1.4, gmsh 4.15.0): Host 87/87; native Suite in eigener GUI 94/94 inkl. `test_live_fem_mesh_native` (Zaehlungen, Volumen gegen Formvolumen < 1e-4, Seitenverhaeltnis, Neuerzeugen, Limits, Timeout, Temp-Aufraeumen, Undo/Redo, Reopen); MCP-Gate `tests/live_fem_mesh.py` Exit 0 (201 Tools); `stage15a`/`stage15b`-Gates und `mcp_smoke --contracts-only` Exit 0. Kein `--stage12-only` auf dem 15c-Stand.
15d/15e (2026-12-04, FreeCAD 1.1.4, ccx 2.22, gmsh 4.15.0): Host 87/87; native Suite in eigener GUI 95/95 inkl. `test_live_fem_solve_native` (Check, Job, FA1 Kragbalken, Bearbeiten/stale, solver_failed, Abbruch, Timeout, Reopen); MCP-Gate `tests/live_fem_solve.py` (Port 9993, `raw_python=false`, 206 Tools) Exit 0: FA1 0.19097 mm gegen 0.19048 mm (0.26 %), Kraft x2 -> Verschiebung x2 (<1 %), Aluminium x3 (<1 %), Reaktionssumme = Last (<1 N), `job_running`, Abbruch, `stale_selection`, Reopen; Gates 15a/15b/15c und `mcp_smoke --contracts-only` erneut Exit 0. FA3 (2026-12-04, Gate `live_fem_solve.py`): Flansch aus PartDesign (Scheibe R50 x 10, Bohrung R10, Netz aus dem Body, 3710 Elemente), Aussenrand fest, 1000 N axial auf der Bohrungsflaeche -> Reaktionssumme (0, 0, 998.06) N, Maximalverschiebung an der Bohrung (0.0032 mm), nur Plausibilitaet. Ausstiegs-Hook (`atexit`) stoppt laufende ccx-Prozesse und raeumt Temp-Verzeichnisse auf (nativ getestet ueber `_cleanup_solves`).
Stage-12-Gesamtlauf auf dem 15e-Stand (2026-12-04, FreeCAD 1.1.4, Port 9993, raw_python=0, 194 Default-Tools): **50/50 bestanden** (Report `freecad-stage12-mcp-i2x08kdg`). Frueher auf dem 15b-Stand: **nicht bestanden** (A1-Redo-Flake in Durchlauf 2, Gate 33; A1 allein ok; siehe memory.md).
15a abgenommen (2026-12-03): Laufzeitprobe (`_probe_runtime`), natives Gate `tests/fem_native_feasibility.py` und
MCP-Live-Gate `tests/live_fem_runtime.py` (eigene isolierte GUI, Default 194 Tools, `fem_runtime` usable,
ccx 2.22, gmsh 4.15.0) bestanden. Nicht separat auf diesem Stand gelaufen: `--stage12-only` (50/50 auf dem BIM-Stand,
der den 15a-Code enthaelt); 15a selbst registrierte keine `fem_`-Tools. F4 erledigt (Mechanik in `main`).
Naechster Einstieg: keiner offen; `fem` bleibt dauerhaft opt-in (F1, 2026-12-04). Weitere FEM-Arbeit nur auf Auftrag.

## Grosse Verformungen, Waerme und Waermespannung (2026-12-28, auf Benutzerauftrag ueber "nur linear-statisch" hinaus)

- `nonlinear_geometry=true` (static, thermomech): CalculiX `NLGEOM`. Das Material bleibt dabei linear-elastisch, solange keine `yield_curve` gesetzt ist (siehe Plastizitaet unten). Nicht zusammen mit Kontakt.
- `analysis_type="thermomech"`: stationaer, gekoppelt. `initial_temperature_c` (Default 20) ist die spannungsfreie Ausgangstemperatur und zugleich
  Bezugstemperatur der Waermedehnung im Material. Mechanische Lasten sind zusaetzlich moeglich, aber nicht noetig.
- Randbedingungen nur in thermomech: `temperature` (`temperature_c`), `heat_flux` (`heat_flux_w_m2`, positiv ins Bauteil), `convection`
  (`film_coefficient_w_m2k`, `ambient_temperature_c`). Mindestens `temperature` oder `convection` und ein `fixed` sind Pflicht.
- Material: Presets enthalten die thermischen Werte; eigene Werte nur alle drei zusammen. Nach einem Addon-Update muss das Material einer alten
  Analyse fuer thermomech nicht geaendert werden, eine neue thermomech-Analyse braucht aber `fem_set_material`.
- Instationaer siehe unten. Nicht umgesetzt: Strahlung, Waermequelle im Volumen.
- Gepruefte Referenzen (`tests/live_fem_thermal.py`, 1.1.4 und 26.3.0, Windows): Kragblech 200x10x1 mm mit 8 N: 97,34 mm (Elastica 97,82 mm,
  linear 121,1 mm); Stab 100x10x10 mm, +100 K: freie Dehnung 0,12 mm, beidseitig gehalten 25,99 kN (einachsig E*alpha*dT*A = 25,2 kN, Querdehnung
  an den Enden behindert); Waermestrom 10 kW/m^2: 40,0 Grad; Konvektion 500 W/(m^2 K): 60,0 Grad.

## Eigenfrequenzen und lineares Beulen (2026-12-28, auf Benutzerauftrag ueber "nur linear-statisch" hinaus)

- `fem_create_analysis(..., analysis_type="static"|"frequency"|"buckling", mode_count?)`; `mode_count` 1..50 (Vorgabe 6 bzw. 3).
- `frequency`: Lasten und Lager nicht erforderlich; ohne Lager erscheinen Starrkoerpermoden nahe 0 Hz. `buckling`: Lager und Last wie statisch.
- `fem_get_results` liefert `modes[].frequency_hz` bzw. `buckling_factors` (aus der `.dat`); keine Ergebnisobjekte und keine Bilder,
  weil der FreeCAD-Import der `.frd` bei gleichen Frequenzen abbricht ("Values need to be unique", 1.1.4). Gespeichert als
  `McpSolveInfo` an der Analyse; `stale` wie bei statisch.
- Gepruefte Referenz (Kragbalken 200x10x10 mm, Stahl): erste Frequenz 209,1 Hz (analytisch 208,9 Hz), Beulfaktor 10,8 bei 1 kN (Euler 10,8).

## Plastizitaet, instationaere Waerme, verklebte Teile (2026-12-28, auf Benutzerauftrag)

Drei Erweiterungen ohne neue Werkzeuge, nur neue Parameter. Alle Ergebnisse sind Solver-Beobachtungen, keine Festigkeitsfreigabe.

### Plastizitaet

`fem_set_material(..., yield_curve=[[Spannung_MPa, plastische Dehnung], ...])` in Analysen `static` und `thermomech`.

**Die Kurve**

- 1 bis 20 Punkte. Der erste Punkt ist die Streckgrenze bei plastischer Dehnung 0. Dehnungen steigen, Spannungen fallen nicht.
- Spannung = wahre Spannung in MPa, Dehnung = **plastische** logarithmische Dehnung (ohne den elastischen Anteil), als Zahl, nicht in Prozent.
- Die Presets `steel` und `aluminium` enthalten keine Fliesskurve. Die Werte kommen aus dem Werkstoffzeugnis oder der Norm.
  Normwerte sind Mindestwerte; das Ergebnis ist damit nicht "das Verhalten dieses Bauteils".
- Ein Punkt `[[235, 0]]` rechnet ideal plastisch (ohne Verfestigung). Das findet schlecht ein Gleichgewicht, sobald ein ganzer
  Querschnitt fliesst; eine flache Verfestigung ist meist die bessere Eingabe.
- Jeder Aufruf von `fem_set_material` beschreibt das Material vollstaendig: **ohne `yield_curve` wird die Kurve wieder entfernt.**

**Umrechnung aus einem Zugversuch** (technische Werte `s`, `e`; gilt nur bis zur Einschnuerung, also bis zur Gleichmassdehnung):

```text
wahre Spannung        = s * (1 + e)
plastische Dehnung    = ln(1 + e) - wahre Spannung / E
```

Rechenbeispiel mit angenommenen Werten (Streckgrenze 235, Zugfestigkeit 360 MPa bei 18 % Gleichmassdehnung, E = 210000):
wahre Spannung 360 * 1,18 = 425 MPa, plastische Dehnung ln(1,18) - 425/210000 = 0,163, also `[[235, 0], [425, 0.163]]`.
Die Bruchdehnung A aus dem Datenblatt ist **nicht** die Gleichmassdehnung und gehoert nicht in diese Formel.

**Aufruf**

```text
fem_set_material(doc, analysis, preset="steel", yield_curve=[[235, 0], [335, 0.1]])
fem_solve(...)  ->  fem_solve_status(...)  ->  fem_get_results(...)
```

**Ergebnis lesen**

| Feld | Bedeutung |
|---|---|
| `yielded` | `true`, sobald irgendwo plastische Dehnung auftritt |
| `max_equivalent_plastic_strain` | groesste plastische Vergleichsdehnung mit Knoten und Ort |
| `max_von_mises_mpa` | nahe an der Fliesskurve; sie ist keine Sicherheit mehr |
| `max_displacement_mm` | Verschiebung **unter Last**, nicht die bleibende Verformung |

- Ist die Last groesser als das, was das Material tragen kann, endet der Lauf mit `solver_failed` (kein Gleichgewicht). Das ist eine
  Aussage zur Eingabe (Last, Kurve, Lagerung), kein gemessenes Bruchverhalten.
- Die Last wird in Schritten aufgebracht; gespeichert wird nur der Zustand bei voller Last. Die Rechnung dauert laenger als linear.
- An scharfen Innenecken und an festen Lagern waechst die plastische Dehnung mit feinerem Netz weiter. Ecken ausrunden, mit zwei
  Netzgroessen vergleichen und den Spitzenwert dort nicht als Ergebnis nehmen.
- Biegung braucht Elemente 2. Ordnung (Vorgabe) und mehrere Elemente ueber die Dicke, sonst wird das Fliessen der Randfaser verfehlt.
- Grosse Verformungen zusaetzlich mit `nonlinear_geometry=true` rechnen.

**Nicht enthalten:** Entlastung, Rueckfederung, Eigenspannungen nach der Last, Wechselbelastung, Ermuedung, Kriechen, Bruch oder
Schaedigung, richtungsabhaengiges Material, temperaturabhaengige Kurven. Fuer Umformen (Biegen, Praegen) ist die Rechnung nicht gedacht.

### Instationaere Waerme

`fem_create_analysis(..., analysis_type="thermomech", initial_temperature_c, duration_s, time_step_s)`

- `duration_s` und `time_step_s` immer zusammen; `duration_s` muss 1 bis 100 ganze Schritte ergeben. Feste Schrittweite.
- `initial_temperature_c` ist die Temperatur bei t = 0 und zugleich die spannungsfreie Temperatur.
- Randbedingungen wie stationaer (`temperature`, `heat_flux`, `convection`); sie gelten ab t = 0 konstant, ohne Zeitkurven.
  Instationaer genuegt auch ein Waermestrom allein.
- Das Material braucht Waermeleitfaehigkeit, Waermedehnung und spezifische Waerme (Presets enthalten sie) und die Dichte.
- `fem_get_results` liefert den letzten Zeitpunkt und `history`: je Schritt `time_s`, kleinste und groesste Temperatur,
  groesste Verschiebung und Vergleichsspannung.
- Das Laden vieler Zeitschritte kann laenger als die 30 s Wartezeit dauern: `fem_solve_status` meldet dann `execution_timeout`,
  FreeCAD laedt aber weiter. Dieselbe `job_id` erneut abfragen, den Lauf nicht neu starten.
- Schrittweite pruefen: einmal mit halber Schrittweite rechnen. Aendert sich das Ergebnis deutlich, war der Schritt zu gross.
  Ein sehr kurzer erster Schritt bei grobem Netz kann ueberschwingen (Temperaturen ausserhalb der Randwerte).

**Nicht enthalten:** Strahlung, Waermequelle im Volumen, Zeitkurven fuer Randbedingungen, temperaturabhaengige Werkstoffwerte,
Massentraegheit in der Mechanik. Mechanische Lasten in einer instationaeren Rechnung sind nicht geprueft.

### Verklebte Teile

`fem_create_mesh(..., shape_names=["TeilA", "TeilB"], max_element_size_mm=...)`, dann `fem_set_material(..., parts=["TeilB"])`

1. 2 bis 20 Objekte mit je genau einem Volumenkoerper. Sie muessen sich **flaechig beruehren** (kein Spalt) und duerfen sich nicht
   ueberlappen, sonst `invalid_geometry`. Alle Teile muessen zusammenhaengen.
2. Daraus entsteht ein Objekt `Bonded` mit gemeinsamen Flaechen und Netzknoten. **Lager und Lasten danach auf `data.shape` legen.**
   Seine Flaechenliste enthaelt auch die Klebeflaechen: Endflaechen nach ihrer Position auswaehlen, nicht nur nach der Normalen.
3. `fem_set_material` ohne `parts` ist das Material aller Teile ohne eigenes; mit `parts` nur fuer die genannten.
   `fem_check` meldet `material_missing`, wenn ein Teil keines hat.

**Was "verklebt" hier heisst:** die Teile sind ideal starr verbunden. Die Fuge gibt nicht nach, hat keine Festigkeit und kann sich
nicht loesen, egal ob Klebung, Schweissnaht oder Pressung gemeint ist. Eine nachgiebige Klebschicht als eigenen duennen Koerper mit
eigenem Material modellieren (dann noetige Netzfeinheit beachten). Spannungen direkt an der Grenze zweier Materialien werden an den
Knoten gemittelt und sind dort nicht belastbar. Teile, die nur aufliegen oder gleiten, brauchen Kontakt (siehe unten).

### Lokale Verfeinerung und Ergebnisse je Teil

`fem_create_mesh(..., refine=[{"references": [...], "element_size_mm": 1}])` macht das Netz nur an den genannten Flaechen
feiner (z. B. Uebergaenge, Loecher). Bei verklebten Teilen liefert `fem_get_results` zusaetzlich `parts` mit der groessten
Spannung und Verschiebung je Teil. Knoten in der Klebefuge gehoeren zu beiden Teilen.

### Gepruefte Referenzen

`tests/live_fem_advanced.py` auf FreeCAD 1.1.4 und 26.3.0, Windows und Linux/WSL2:

| Fall | Ergebnis | Vergleich |
|---|---|---|
| Zugstab 100x10x10, 200 MPa | 0,0949 mm, `yielded=false` | 0,0952 mm (elastisch) |
| Zugstab, 275 MPa, Kurve `[[235,0],[335,0.1]]` | 4,00 mm | 4,13 mm (einachsig, die Einspannung behindert die Querdehnung) |
| Zugstab, 400 MPa | `solver_failed` | Kurve endet bei 335 MPa |
| Stahlwuerfel 10 mm, 100 Grad, Konvektion, nach 60 s | 50,4 bis 50,9 Grad C | 50,15 Grad C (Blockkapazitaet) |
| Kragbalken aus zwei verklebten Lagen | wie aus einem Stueck (1,91 mm) | Abweichung unter 1 % |
| Zugstab halb Stahl, halb Aluminium | 0,0950 mm | 0,0952 mm |
| Bimetallstreifen +100 K | 4,09 mm | 3,95 mm (Timoshenko) |

**Kombinationen (2026-12-29):** Plastizitaet mit verklebten Teilen ist geprueft. Plastizitaet in einer instationaeren Waermerechnung
wird mit `unsupported_feature` abgelehnt (CalculiX konvergiert nicht, auch bei elastischer Last).
**Nicht geprueft:** Plastizitaet zusammen mit Waermespannung; Plastizitaet unter Biegung
gegen eine Handrechnung.

## Kontakt zwischen Teilen (2026-12-30, auf Benutzerauftrag)

Teile, die sich beruehren und dabei abheben oder gleiten duerfen. Keine neuen Werkzeuge. Ergebnisse sind Solver-Beobachtungen,
keine Festigkeitsfreigabe.

### Aufruf

```text
fem_create_mesh(..., shape_names=["Unten", "Oben"], joint="separate", max_element_size_mm=5)
   -> data.shape, data.interfaces (Paare sich beruehrender Flaechen)
fem_add_constraint(kind="contact", references=[slave_flaeche, master_flaeche], friction_coefficient=0.2)
fem_add_constraint(...)   # Lager und Lasten auf freien Flaechen von data.shape
fem_check -> fem_solve -> fem_solve_status -> fem_get_results
```

- `joint="separate"` laesst jedem Teil eigene Netzknoten (`joint="bonded"`, die Vorgabe, verklebt wie bisher).
- `contact` nimmt genau zwei ebene, deckungsgleich aufliegende Flaechen verschiedener Teile: erste = Slave, zweite = Master.
  Als Slave die kleinere Flaeche nehmen. `friction_coefficient` 0..1 (0 = reibungsfrei), `contact_stiffness_mpa_per_mm` optional.
- Material je Teil ueber `parts` wie bei verklebten Teilen. `fem_get_results` liefert `parts` und `contacts` (Steifigkeit, Reibung).

### Bedingungen (`fem_check` bzw. Fehlercode beim Aufruf)

| Bedingung | Meldung |
|---|---|
| Jede beruehrende Flaechenpaarung braucht einen Kontakt, sonst wuerden sich die Teile durchdringen | `contact_missing` |
| Teil ohne `fixed` braucht Reibung an allen seinen Kontakten (und muss durch die Last angedrueckt werden) | `contact_part_unsupported` |
| Lager und Lasten nur auf freien Flaechen von `data.shape`, nicht auf Beruehrflaechen | `contact_reference` |
| Nur `static`; ohne `nonlinear_geometry`, `yield_curve`, Eigengewicht; Elemente 2. Ordnung; Druck nur auf ebenen Flaechen | `unsupported_feature` |
| Kein Spalt und keine Ueberlappung zwischen den Teilen | `invalid_geometry` |

Nicht moeglich: Anfangsspalt oder Presspassung, gekruemmte Kontaktflaechen (Bolzen im Loch), Selbstkontakt, Last auf einer
nur teilweise ueberdeckten Flaeche (z. B. die Oberseite einer Grundplatte, auf der ein kleineres Teil steht).

### Was der Server an FreeCADs CalculiX-Eingabe aendert

FreeCAD 1.1.4 und 26.3.0 liefern fuer beruehrende Teile keine brauchbare Kontaktrechnung; der Server korrigiert die Datei:

- Die Flaechen- und Knotensuche ist geometrisch: Slave und Master enthielten die Flaechen **beider** Teile, Lager nahmen
  Knoten des Nachbarteils mit. Der Server behaelt je Menge nur das eigene Teil.
- `SURFACE TO SURFACE` ergab eine Loesung, deren Auflagerkraefte nicht zur Last passten (rund 330 N bei 200 N Last).
  Gerechnet wird `NODE TO SURFACE`, lineare Penalty.
- Mit den CalculiX-Vorgaben uebertraegt ein offener Kontakt bis 3 MPa Zug (wirkt wie verklebt). Der Server setzt die
  Zugspannung auf 0,05 * Last / Beruehrflaeche, die Steifigkeit auf 0,1 * E / maximale Elementgroesse.
- Nur der Zustand bei voller Last wird gespeichert.
- Die Auflagerkraefte (`reaction_sum_n`) enthalten, wie auch ohne Kontakt, keine Lastanteile, die direkt auf eingespannten
  Knoten liegen (Lastflaeche grenzt an die Einspannflaeche). Die Gleichgewichtspruefung rechnet diese Anteile heraus.
- Passt die Summe der Auflagerkraefte nicht auf 2 % zur Last, wird `solver_failed` gemeldet und nichts geladen.

### Genauigkeit und Grenzen

- Die Teile durchdringen sich um etwa Kontaktdruck / Steifigkeit (Stahl, 3 mm Elemente, 10 MPa: 0,0014 mm). Bei reiner
  Druckverformung kann das groesser sein als die elastische Verformung; Spannungen sind davon kaum betroffen. Eine hoehere
  `contact_stiffness_mpa_per_mm` verkleinert es, konvergiert aber schlechter.
- **Abheben konvergiert langsam und mit feinem Netz schwerer:** zwei Kragbalken brauchen bei 5 mm Elementen etwa 20 s,
  bei 3 mm etwa 100 s, bei 2,5 mm mehrere Minuten (Zeitlimit 600 s). Mit hoeherer Steifigkeit (0,2 * E / h) konvergierte
  der 2,5-mm-Fall nicht. Bei `solver_failed` groeber vernetzen (nur am Kontakt verfeinern) oder die Steifigkeit senken.
- Reibung ist Coulomb mit Haftsteifigkeit (Steifigkeit / 10), nur unter der gegebenen Last, ohne Lastgeschichte.
- Spannungen an Kontaktkanten sind netzabhaengig. Kontaktdruckverteilung und Kontaktkraft je Paar werden nicht ausgegeben.

### Gepruefte Referenzen

`tests/live_fem_contact.py`, Windows, FreeCAD 1.1.4 und 26.3.0:

| Fall | Ergebnis (1.1.4 / 26.3.0) | Vergleich |
|---|---|---|
| Zwei Kragbalken 100x10x5 uebereinander, 200 N nach unten | 1,510 / 1,509 mm, Auflager je ~100 N | P L^3/(6 E I) = 1,524 mm |
| Derselbe Aufbau, 200 N nach oben | oben 3,024 mm, unten 0,000 mm, Auflager 0 / 200 N | P L^3/(3 E I) = 3,048 mm; keine Lastuebertragung |
| Dasselbe nach unten mit Reibung 0,3 | 1,492 mm | zwischen reibungsfrei (1,51) und verklebt (0,38) |
| Stahlbalken auf Aluminiumbalken | 2,258 / 2,259 mm | P L^3/(3 I (E1+E2)) = 2,286 mm |
| Wuerfel 10 mm auf Wuerfel, Reibung 0,3, 1000 N | 0,00244 mm, Spitze oben 10,1 MPa | F L/(E A) + p/k = 0,00238 mm, F/A = 10 MPa |
| Zusaetzlich 100 N seitlich / 500 N seitlich | Auflager 100 N / `solver_failed` | Haftgrenze 0,3 * 1000 N |
| Auflage nach oben gezogen | `solver_failed` | nichts haelt das lose Teil |
| 10 MPa Druck auf den oberen Wuerfel | Auflager 1000 N | p * A |

Zusaetzlich einmalig (nicht Teil des Tests) ueber die Addon-Funktionen auf 1.1.4: Aluminium, Modellmassstab 0,2 bis 5,
Lasten von 1 % bis 500 % des Balkenfalls und 1 N bis 100 kN beim Wuerfel.

