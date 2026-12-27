# Projektgedaechtnis: FreeCAD MCP

Zuletzt aktualisiert: 2026-11-22 (Release 1.1.2 vorbereitet, Linux getestet; W4 offen).
Plan und Arbeitsregeln: [AGENTS.md](AGENTS.md). Bisheriger Audit: [docs/AUDIT.md](docs/AUDIT.md).

## Nach 2.0.0: FEM-Ergebnisansicht (2026-12-27, Branch `v2`, nicht committet)

- `fem_show_results` (M41) umgesetzt; `stage15b/c/d` auf 1.1.4 und 26.3.0 (Windows) gruen. Offen: Linux, Stage 12, Release (vermutlich 2.1.0, nur auf Auftrag).
- Gefunden und behoben: `list_objects`/`list_objects_page` scheiterten bei Dokumenten mit FEM-Netz (auch 2.0.0). Kandidat fuer ein Patch-Release.
- **Veroeffentlicht:** 2.1.0 (2f8a007, Tag `v2.1.0`), GitHub-Release mit Wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` gruen. Offen: PyPI (Benutzer).
- Release 2.1.0: Windows und Linux/WSL2, 1.1.4 und 26.3.0 gruen (Stage 12 66/66, native 139/139, 16 Gates, Smoke 9/9 Windows).
- Regressionslauf 2026-12-27: Windows, 1.1.4 und 26.3.0: native Suite 139/139, Stage 12 parallel 33/33 (1 Durchlauf), 16 Gates gruen (stage15b nach Korrektur der erwarteten Toolzahl im Gate), Smoke 9/9, Hosttests 193, Ruff. Linux nicht gelaufen.
- Lokale Installation am 2026-12-27 auf 2.0.0 (d9f8554, Addon 1.0.0 in v1-1 und v26-3; altes Addon in `%USERPROFILE%\FreecadAIBridge-0.12.0-Backup`).
- BIM B16-Zaun und B19 als `bim_create_specialist` umgesetzt, `stage14a` 1.1.4/26.3.0 gruen.
- Auftrag 2026-12-27: erst FEM, dann BIM (Zaun, B19), danach alles noch auf 1.x Stehende auf 2.0 umstellen.

## Version 2.0, V2e: Release 2.0.0 (2026-12-27)

- **Veroeffentlicht:** `main` auf 0200d4f, Tag `v2.0.0`, GitHub-Release mit Wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` auf 0200d4f gruen.
  Offen: PyPI (Benutzer; vorher `twine check`, hier nicht installiert). Lokales `main` im Hauptordner steht noch auf 4d5d0f9: `git pull` erst zusammen mit dem Addon-Update.
- Version 2.0.0, Migrationsanleitung (README EN/DE, `docs/RELEASE_2.0.0.md`), `docs/CONTRACTS.md`/`USER_GUIDE.md` auf 2.0; README-Beispiel auf 1.1.4 und 26.3.0 durchgespielt.
- Pruefung: Windows und Linux/WSL2, je 1.1.4/26.3.0: Stage 12 (2 Durchgaenge) 66/66, native 139/139, 16 Gates; Windows `freecad-smoke` lokal 9/9. Nicht gelaufen: `stagec7d_mouse`.
- Korrektur zu V2d: die native Suite dort lief gegen das installierte 0.12.0-Addon. Ein eigenes Testmakro muss die beim FreeCAD-Start geladenen `freecad_ai_bridge`-Module
  entfernen (wie `tests/start_bridge.FCMacro`) und den Ladepfad pruefen.
- Testfehler nach dem Release behoben (2026-12-27): `tests/freecad_process.py` beendet unter Linux die ganze Prozessgruppe (vorher blieb FreeCAD 1.1.4 hinter `AppRun` auf dem Port).
  Neue Laeufer, die FreeCAD starten, `freecad_process.start`/`stop` verwenden. Naechstes laut Benutzer: BIM, FEM usw., danach Worktree/Branch `v2` entfernen.
- Benutzerentscheidung 2026-12-26: BIM, FEM und die uebrigen offenen Punkte sowie das Loeschen von Worktree/Branch `v2` erst nach Release 2.0.0.

## Version 2.0, V2d: Pflicht-Dokument, Bridge-API 1.0.0 (2026-12-26, Branch `v2`, umgesetzt und unter Windows geprueft, nicht freigegeben)

- Host: `doc_name` ueberall Pflicht (`server.py`, `schema.py`), `save_document`/`close_document` uebersetzen auf `name`. Addon: `gui_executor.py` lehnt fehlendes Dokument mit `document_required` ab; `contracts.py` 2.0/1.0.0.
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0, Windows):** Ruff sauber, Hosttests gruen; native Suite 139/139; Stage 12 `--passes 1` 33/33 (24 im Hauptlauf, 9 nachgeholt, nachdem zwei Gates ihre
  absichtlichen Aufrufe ohne Dokument mit `document_omitted` kennzeichnen); 16 weitere Gates; `ci_freecad_smoke` 9/9; Mischpaare 1.x-Host/neues Addon und neuer Host/0.12.0-Addon (eigenes Probeskript, nicht im Repository).
- **Nicht gelaufen:** `stagec7d_mouse` (braucht Bedienung), Linux, zweiter Durchgang.
- **Naechster Einstieg (nur auf Auftrag):** V2d committen, dann V2e (Doku, READMEs, Release 2.0.0).

## Version 2.0, V2c: einheitliches Ergebnisformat (2026-12-26, Branch `v2`, umgesetzt und unter Windows geprueft, nicht freigegeben)

- Neu `src/freecad_mcp/contracts.py` (Umschlag 2.0, `success`, `contract_failure`, `tool_result`); `server.py` und `schema.py` umgestellt, Addon und Bridge-API 0.12.0 unveraendert.
  `tests/test_deprecation_v2a.py` heisst jetzt `tests/test_envelope.py`. Neue Umgebungsvariable `FREECAD_GATE_FIELD_LOG` (protokolliert die Antwortfelder).
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0, Windows):** Ruff sauber, Hosttests gruen; Stage 12 `--workers 3 --passes 1` je 33/33, 16 weitere Gates je Version PASS.
  Feldabgleich: 115 von 117 Tools live gesehen; nicht gesehen `export_obj`, `part_surface`, `partdesign_shapebinder`.
- **Nicht gelaufen:** native Suite (Addon unveraendert), `stagec7d_mouse`, Linux, `freecad-smoke`, zweiter Durchgang.
- V2c und V2d werden nur zusammen freigegeben; `main` bleibt bis dahin auf 1.x. Gearbeitet wird in `.claude/worktrees/v2` (`PYTHONPATH` auf dessen `src` setzen, die venv zeigt auf `main`).
- **Naechster Einstieg:** V2d auf Branch `v2`.

## Version 2.0, V2b: Testgates vorbereitet (2026-12-26, umgesetzt und unter Windows geprueft, nur Tests)

- Neu `tests/gate_client.py` (Lesen beider Formate, `GateSession` verweigert Aufrufe ohne Dokument, `document_omitted`, `FREECAD_GATE_SIMULATE_V2=1`) und `tests/test_gate_client.py`;
  umgestellt: `mcp_smoke.py`, `stage12c_operations.py` (gemeinsamer Client `Mcp`), Opt-in-Gates, `stagea1`-`a3`, `stagec7d_approval`, `test_tool_contracts.py`, eine Zeile in `freecad_integration.py`.
- **Nachweis (eigene Instanzen, 1.1.4 und 26.3.0):** Host 182/182, Ruff sauber; Stage 12 `--workers 3 --passes 1` 33/33 (1573 s / 2269 s), danach wegen einer Testkorrektur
  `draft` und `stage12b_draft` je Version wiederholt; native Suite 139/139 (auf 1.1.4 vor der letzten Zeilenaenderung, der geaenderte Test einzeln wiederholt);
  elf Opt-in-Gates, `stagea1`-`a3`, `stagec7d_approval`, `stage12c_operations` gruen.
- Nachgebildetes 2.0-Format auf 1.1.4: Stage 12 33/33 (29 im Gesamtlauf, die uebrigen nach der Korrektur), 14 von 15 weiteren Gates; `stagea2_locks` erwartet den echten Code `document_locked`.
- **Nicht gelaufen:** `stagec7d_mouse` (braucht Bedienung), Linux, `freecad-smoke`, zweiter Durchgang.
- `stage12c_operations` braucht `FREECAD_12C_OLD_PYTHON` (venv mit `mcp<2`, geprueft mit 1.30.0). Kein `FREECAD_MCP_PORT` in der Umgebung setzen: Es ueberschreibt den Port jeder Testinstanz.
  Eigene MCP-Proben immer mit eigenem Port starten; ohne Angabe gilt 9875, also die Sitzung des Benutzers.
- **Naechster Einstieg (nur auf Auftrag):** V2c auf eigenem Branch (Restliste in docs/V2_CONTRACT.md, "Stand V2b") oder Release 1.11.0.

## Version 2.0, V2a: Warnung bei fehlendem Dokument (2026-12-26, umgesetzt und unter Windows geprueft, keine Versionsaenderung)

- Code nur im Host: `schema.py` (`DOCUMENT_FALLBACK_TOOLS`, `with_deprecation_warning`, `deprecations_report`, Aufruf in `_serialized`), `get_capabilities.deprecations` in `server.py`.
  120 Tools; `list_objects` und `screenshot` warnen in einem zweiten Textblock. Vertrag: docs/CONTRACTS.md. Addon und Bridge-API 0.12.0 unveraendert.
- **Nachweis (eigene Instanzen):** Host 174/174 (neu `tests/test_deprecation_v2a.py`), Ruff 0.17.8 sauber; Stage 12 `--workers 2 --passes 1`, beide Versionen gleichzeitig:
  1.1.4 33/33 (2115 s), 26.3.0 33/33 (2897 s); MCP-Probe der Warnung (Objekt, Liste, Bild, Speichern, Fehler) auf beiden.
- **Nicht gelaufen:** native Suite (Addon unveraendert), Opt-in-Gates, Linux, `freecad-smoke`, zweiter Durchgang.
- 1.11.0 ist nicht vorbereitet; die Texte nennen `since: 1.11.0`. Wird die Version anders vergeben, `deprecations_report` anpassen.
- `inspect_object` gibt fuer manche Eigenschaften Text mit Speicheradressen aus (`<Solid object at ...>`): beim Vergleich 1.x gegen 2.0 in V2c maskieren.
- **Naechster Einstieg (nur auf Auftrag):** V2b (Gates: gemeinsame Hilfsfunktion, `doc_name` ueberall) oder Release 1.11.0.

## Version 2.0: Vertrag bestaetigt (2026-12-26, nur Planung)

- Vertrag [docs/V2_CONTRACT.md](docs/V2_CONTRACT.md): einheitliches Ergebnisformat und Pflicht-`doc_name`, Brueche je Tool, Migration, Teilstufen V2a-V2e. **Entscheidungen V1-V10 am 2026-12-26 vom Benutzer wie empfohlen bestaetigt.**
- Neu gezaehlt auf `86a41e9` aus der Tool-Registrierung (Regel und Skript im Vertrag): 275 Tools, 127 nicht strukturiert, bei 119 davon darf `doc_name` fehlen
  (dazu `save_document` mit `name`, also 120). Alle liegen in core, sketch, part und partdesign. Die alte Zahl 126 war schon am 2026-12-24 um eins zu niedrig.
- Wichtigster Befund: Die 127 Tools melden Fehler mit `isError=true` ohne Code, die 148 strukturierten mit `isError=false`. Entscheidung V1: ueberall `isError=true` und Umschlag.
- Offene Pull Requests und Issues am 2026-12-26: keine. Nicht geprueft: die Feldlisten je Tool gegen echte Antworten (aus dem Quelltext abgeleitet, Abnahme in V2c); FreeCAD lief nicht.

## Release 1.10.1 (2026-12-25, Tag v1.10.1)

- Inhalt: nur die Korrektur unten (525e3f2). 219 Standard-Tools, Bridge-API 0.12.0.
- Stage 12 `--workers 3 --passes 2`: Windows 1.1.4 66/66 (1327 s), 26.3.0 66/66 (2197 s); Linux/WSL2 1.1.4 66/66 (1498 s), 26.3.0 66/66 (1705 s).
- Native Suite 139/139 je Version unter Windows und Linux; Hosttests 169/169; Ruff sauber; Windows: Opt-in-Gates (BOM, CAM 13a/13b/13e/13f, BIM 14a, FEM 15a-15d) und `ci_freecad_smoke` 9/9 je Version.
- Offen: Opt-in-Gates unter Linux nicht gelaufen; PyPI nicht hochgeladen (kein Auftrag).

## Falscher Erfolg bei Skizzenmassen behoben (2026-12-25, nach 1.10.0)

- `sketcher_ops.set_constraint_value` prueft nach dem Neuberechnen auf neu ungueltige Objekte und bricht mit `recompute_failed` ab (Rollback durch die Transaktion); vorher Erfolg trotz `Invalid`-Verrundung.
- Geprueft (Windows, 1.1.4 und 26.3.0): Ruff, Host 169/169, native Suite 139/139, Stage 12 `--passes 1` 33/33. Nicht gelaufen: Opt-in-Gates, Linux, `freecad-smoke`.
- Offen: andere Skizzenaenderungen und `sketch_set_constraint_mode` pruefen Folgefeatures nicht (bewusst nicht geaendert). Keine Versionsaenderung.

## Release 1.10.0 (2026-12-25, Tag v1.10.0)

- Inhalt: Volumenaenderung und Aussenmasse in PartDesign-Ergebnissen, Toolset `basic` mit Hinweis, Quellpaket ohne `.claude`. 219 Standard-Tools, Bridge-API 0.12.0.
- Stage 12 `--workers 3 --passes 2`: Windows 1.1.4 66/66 (2564 s), 26.3.0 66/66 (3589 s); Linux/WSL2 1.1.4 66/66 (1889 s), 26.3.0 66/66 (2098 s).
- Native Suite 138/138 je Version unter Windows und Linux; Hosttests 169/169; Ruff sauber; Windows: Opt-in-Gates (BOM, CAM 13a/13b/13e/13f, BIM 14a, FEM 15a-15d) und `ci_freecad_smoke` 9/9 je Version.
- Offen: Opt-in-Gates unter Linux nicht gelaufen; PyPI nicht hochgeladen (kein Auftrag).
- Hinweis: Ein erster Linux-Lauf brach beim Standby des Laptops (Deckel zu) ab; er wurde vollstaendig neu gestartet.

## Verbesserungspunkte 3 und 5 (2026-12-25, fuer 1.10.0)

**Punkt 3 umgesetzt:** `volume_change`/`bounding_box` in PartDesign-Ergebnissen (`partdesign_ops._feature_result`). Host 168/168, nativ 138/138, Stage 12 33/33 je 1.1.4 und
26.3.0 (Windows). Opt-in-Gates und Linux nicht gelaufen.
**Punkt 5 umgesetzt:** waehlbares Set `basic` (44 Tools, `schema.BASIC_TOOLS`) samt Hinweis bei verkleinerter Liste (Instructions, `get_capabilities`, Toolsets-Resource).
Host 169/169, Stage 12 33/33 je 1.1.4 und 26.3.0, MCP-Probe mit `basic` auf beiden; native Suite nicht erneut (Addon unveraendert). Kein Release; Version bleibt 1.9.0.
Punkt 4 (einheitliche Antworten) bleibt fuer 2.0.

## Release 1.9.0 (2026-12-25, Tag v1.9.0)

Version 1.9.0 (`pyproject.toml`, README EN/DE, `docs/RELEASE_1.9.0.md`, `docs/PLATFORMS.md`, CHANGELOG). Standard 219 Tools, alle sechs Sets 275, Bridge-API 0.12.0.
**Nachweis:** Stage 12 zwei Durchgaenge 66/66 und nativ 137/137 auf 1.1.4 und 26.3.0, Windows und Linux/WSL2 (Kopie `~/repo190`, Skript `~/linux190.sh`, Ausgaben `~/s12keep190`, `~/s12keep190b`);
Opt-in-Gates samt `stage13e/13f` und lokaler Smoke auf beiden Versionen (Windows). **Nicht gelaufen:** Opt-in-Gates unter Linux, `freecad-smoke` auf GitHub.
Commit 0ffa670, GitHub-Release mit Wheel, sdist und SHA256SUMS veroeffentlicht. Release-Pakete aus `git archive HEAD` bauen, sonst koennen nicht versionierte lokale Dateien
ins sdist geraten; `.claude` ist seit 2026-12-25 in `pyproject.toml` ausgeschlossen (nach 1.9.0). Das sdist im Release 1.8.0 (70 solche Eintraege) wurde am 2026-12-25 aus dem Tag neu gebaut und samt SHA256SUMS ersetzt. **Offen:** PyPI-Upload (Benutzer). Weitere Arbeit nur auf Auftrag.

## Kantenfilter K2: Part und Stapel (2026-12-24, Commit b2a601e, umgesetzt und unter Windows geprueft)

Code: `part_ops._dressup_edges`, `batch.py` (`_validate_dressup`, `_DRESSUPS`, `_DRESSUP_BASES`), `geometry_ops._edge_filter` (Pruefung ohne Dokument).
**Nachweis (eigene Instanzen):** Host 167/167; nativ 137/137, Stage 12 `--workers 3 --passes 2` 66/66, neun Opt-in-Gates und lokaler `ci_freecad_smoke` 9/9 auf 1.1.4 und 26.3.0.
**Nicht gelaufen:** Linux, `freecad-smoke` auf GitHub, `stage13e/13f`. 

## Kantenfilter K1 und Kantenverlust F1 (2026-12-24, Commit 25bc693, umgesetzt und unter Windows geprueft)

Vertrag [docs/EDGE_FILTER.md](docs/EDGE_FILTER.md), E1-E6 wie empfohlen bestaetigt. Code: `geometry_ops` (`_EdgeNeighbours`, `_matching`, `_edges_by_filter`),
`partdesign_ops` (`_dressup_selection`, `_settle_element_names`), Schema `EdgeFilter` in `server.py`.
**Nachweis (eigene Instanzen):** Host 166/166; nativ 136/136, Stage 12 `--workers 3 --passes 1` 33/33 und neun Opt-in-Gates auf 1.1.4 und 26.3.0.
**Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Durchgang, `stage13e/13f`.
**Testumgebung:** Die Windows-Speicheroptimierung loescht bei knappem Platz auf C: laufende Testordner in `%TEMP%` (Lauf 12:26:59 zerstoerte Stage 12). Dann `TEMP`/`TMP` auf ein
eigenes Verzeichnis auf D: setzen. **Offen:** `sketch_set_constraint_value` meldet Erfolg, auch wenn ein spaeteres Feature dadurch ungueltig wird; vor dieser Korrektur angelegte
Verrundungen in 1.1.4-Modellen bleiben betroffen. 

## Flaechen des eigenen Body, Befund Verrundung 1.1.4 (2026-12-24, Commit ef92607, umgesetzt und unter Windows geprueft)

`geometry_ops._feature_support` leitet Auswahlen am eigenen Body auf den Tip um (Skizze, Bezugselement, "bis Flaeche"). Nicht geprueft: `partdesign_draft` mit einer Flaeche
des eigenen Body als Neutralebene. `sketch_add_external` lehnt eigene Body-Kanten schon in FreeCAD ab.
**Nachweis:** Host 166/166; nativ 135/135 und Stage 12 32/32 auf 1.1.4 und 26.3.0; neun Opt-in-Gates je Version. `stage15d` (Gate und nativ) vergleicht `%TEMP%/fcfem1[5]*`:
native Suite beider Versionen nicht gleichzeitig bei `test_stage15*`. **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Durchgang, `stage13e/13f`.

**Befund F1 (nur 1.1.4, behoben, siehe oben):** Nach Fillet/Chamfer an senkrechten Pad-Kanten scheitert die erste Aenderung von Pad oder Skizze (`Invalid edge link`);
`sketch_set_constraint_value` meldet dabei Erfolg. Details: [docs/EDGE_FILTER.md](docs/EDGE_FILTER.md).

## Stapelaufruf Q2: Variablen, Bezugselemente, Muster, Lofts (2026-12-24, Commit 88f76e4, umgesetzt und unter Windows geprueft)

Code: `batch.py` (`_check_reference`, `_check_list_references`, `_resolve_references`), Operationsliste in `server.py`; zusammen 27 Operationen.
**Nachweis (Windows, eigene Instanzen):** Host 166/166, Ruff sauber; nativ 134/134 auf 1.1.4 und 26.3.0; Stage 12 `--workers 3 --passes 1` 32/32 auf beiden;
neun Opt-in-Gates je Version. **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

## Skizze/PartDesign im Stapelaufruf, Q1 (Commit 6ff48a3, 2026-12-24, umgesetzt und unter Windows geprueft, keine Versionsaenderung)

Vertrag [docs/BATCH_MODELING.md](docs/BATCH_MODELING.md), D1-D5 wie empfohlen bestaetigt. Code: `batch.py` (Schritte, `REFERENCE_SOURCES`),
`transactions.rebind_restored_expressions` (aufgerufen in `view_ops.undo/redo` und beim Rollback), Operationsliste in `server.py`.
Erweiterung zu D1: Bindungsverlust betrifft jeden Objekttyp und auch Undo einer Loeschung und Rollback, nicht nur Skizzen nach Redo.

**Nachweis (Windows, eigene Instanzen):** Host 165/165, Ruff sauber; nativ 133/133 auf 1.1.4 und 26.3.0; Stage 12 `--workers 4 --passes 1` 32/32 auf
beiden; neun Opt-in-Gates je Version. **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

Hinweis fuer eigene Makros: FreeCAD laedt trotz `-u` das installierte Addon; Module `freecad_ai_bridge*` vor dem Import aus `sys.modules` entfernen (macht `start_bridge.FCMacro`).

## Skizzenprofile P1-P3 (2026-12-24, umgesetzt und unter Windows geprueft, nach 1.8.0, keine Versionsaenderung)

Vertrag [docs/SKETCH_PROFILES.md](docs/SKETCH_PROFILES.md). Code: `sketch_profiles.py` (neu), `sketcher_ops.add_profile`, `batch.py`, Schema in `server.py`.
P1 Rechteck/Langloch/Kreis und Namen, P2 Lochraster/Lochkreis/Vieleck, P3 `execute_batch` und `expression_driven` (Migration S6).
Entscheidung: Profilnamen sind je Skizze eindeutig, auch zwischen verschiedenen Arten. Toolzahlen: Standard 219, alle sechs Sets 275.

**Nachweis (Windows, eigene Instanzen):** Host 164/164, Ruff 0.17.8 sauber; native Suite 131/131 auf 1.1.4 und 26.3.0; Stage 12 `--workers 3 --passes 1`
31/31 auf 1.1.4 (1391 s) und 26.3.0 (1681 s); Opt-in-Gates `bom_*`, `stage13a/13b`, `stage14a`, `stage15a-15d` auf beiden gruen.
`stage15d` scheiterte auf 1.1.4 zuerst, weil es `%TEMP%/fcfem1[5]*` vergleicht und der 26.3-Lauf gleichzeitig dort schrieb; einzeln gruen.
FEM-Gates also nicht parallel starten. **Nicht gelaufen:** Linux, `freecad-smoke`, zweiter Stage-12-Durchgang, `stage13e/13f`.

**Offene Befunde an bestehendem Verhalten (S7, eigener Auftrag):** Variablen-/VarSet-Namen, die Einheiten sind (W, A, Pa, ...), sind nicht bindbar;
Redo eines samt Expression neu angelegten Objekts verliert die Bindung bis zum Neusetzen oder Neuoeffnen; `set_expression` prueft bei `Constraints.*` keine Einheit.

**Naechster Einstieg (Benutzer 2026-12-24, je eigener Vertrag):** (1) Skizze/PartDesign in `execute_batch`, (2) Kantenfilter mit erwarteter
Anzahl direkt in Fillet/Chamfer, (3) Volumenaenderung und Aussenmasse in Feature-Ergebnissen, (4) einheitliches Ergebnisformat und
Pflicht-`doc_name`, (5) kleines Kern-Toolset. Vorschlag Kompatibilitaet: 1, 2, 3, 5 additiv (Default unveraendert); 4 bricht bestehende
Aufrufer und gehoert als Migration in eine Hauptversion 2.0.

## Stage 12 nach C und G unter Linux (2026-12-21)

Linux/WSL2: 1.1.4 50/50 (1490 s), 26.3.0 50/50 (1814 s) nach Korrektur des A4-Aufraeumens (nachgeladene Dokumente `base`/`slider`,
vorher 40/50). Stage 12 ist damit nach C und G auf Windows und Linux, beide Versionen, gruen. Nicht gelaufen: `freecad-smoke`.
Hinweis: WSL leert `/tmp` zwischen Laeufen; fuer Diagnose `TMPDIR=/home/jthiessen/s12keep` setzen (`s12gates_linux.sh`).

## Stage 12 nach C und G auf 26.3.0 (2026-12-21)

Windows 26.3.0, `run_stage12_parallel.py --workers 3 --passes 2`: 50/50 in 2850 s. Nicht gelaufen: Linux nach C und G, `freecad-smoke`.

## Stage 12 nach C und G (2026-12-21)

Windows 1.1.4, `run_stage12_parallel.py --workers 3 --passes 2`: 50/50 in 2982 s. Vorlaeufe ungueltig:
41/50 (A4-Abbruch, nicht reproduziert; Diagnose in `mcp_smoke.py` ergaenzt) und 0/50 (Temp-Ordner
der Worker extern geloescht, Ursache ungeklaert). Nicht gelaufen: 26.3.0/Linux nach C und G, `freecad-smoke`.

**2026-12-21 Ruff-Regeln (E402/E702/E731/B006) und Gate-Aufteilung (nicht auf Linux/26.3.0 gelaufen):** `pyproject.toml` `select = ["E9","F","E402","E702","E731","B006"]`, 35 Treffer behoben (siehe CHANGELOG). Gates geteilt: `stage12b_draft` (Elemente, 430 s) + `stage12b_draft_arrays` (240 s); `stage12b_partdesign_b` (87 s) + `_patterns` (103 s) + `_edits` (154 s) auf Windows 1.1.4; `GATE_SECONDS` in `tests/run_stage12_parallel.py` entsprechend, `test_stage12_parallel` erwartet 28 Gates. Befund: erste Teilung 0/3 wegen bereichsuebergreifender Namen im Abschnitt nach dem Wiederoeffnen und bei `prismatoid`; jetzt je Bereich getrennt, per AST-Skript geprueft. Nachweis: Host 159/159; native Suite 1.1.4 120/120 (175 s, eigene GUI Port 9971, per PID beendet); `run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4 **56/56 in 1649 s** (vorher 2982 s). Zwei Vorlaeufe scheiterten an vollem C: (`Errno 28`, nicht am Code). Nicht gelaufen: 26.3.0, Linux, `freecad-smoke`. Naechster Einstieg: Stage 12 auf 26.3.0/Linux mit der neuen Aufteilung, vor Release `freecad-smoke`.

**2026-12-22 Release 1.7.0 vorbereitet:** Stage 12 mit der neuen Gate-Aufteilung (`--workers 3 --passes 2`, 56 Aufgaben): Windows 1.1.4 56/56 in 1649 s, Windows 26.3.0 56/56 in 1443 s, Linux/WSL2 1.1.4 56/56 in 1310 s, Linux 26.3.0 56/56 in 1668 s. `freecad-smoke`: lokal 9/9 auf 1.1.4 und 26.3.0, GitHub Actions Run 50995329651 success (beide Versionen). Host 159/159, native Suite 1.1.4 120/120 (26.3.0/Linux nativ nicht neu). Version 1.7.0 (pyproject, README EN/DE, `docs/RELEASE_1.7.0.md`, CHANGELOG), Standard 210 Tools, Bridge-API 0.12.0 unveraendert. Befund: `tests/test_consistency.py` verlangt die README-Form `(Bridge API 0.12.0)` exakt. C: war zeitweise voll (Errno 28), Laeufe wiederholt. Tag/GitHub-Release/Assets nach Commit und gruener CI; PyPI-Upload macht der Benutzer. Nicht umgesetzt: Tapping, CAM-Simulation, echte Maschine, FEM-Ergebnisansicht, B19.

**2026-12-22 Native Suite nach 1.7.0:** Windows 26.3.0 120/120 (184 s, eigene GUI Port 9972, per PID beendet), Linux/WSL2 26.3.0 und 1.1.4 je 120/120 (`~/native150_linux.sh`, Ergebnis `~/native150.log`). Lehre: ein per `wsl -- bash -c '...<<EOF'` geschriebenes Skript expandierte alle Variablen leer (`rsync -a / /`, sofort gestoppt, kein `--delete`, Laufwerke schreibgeschuetzt, keine Aenderung); Skripte fuer WSL mit dem Write-Werkzeug auf der Windows-Seite schreiben, nach `~` kopieren und vor dem Start pruefen.

**2026-12-22 Part-Wedge/-Helix/-ShapeString und `compare_document_state` (nach 1.7.0, nicht committet, keine Versionsaenderung):** Details in CHANGELOG und `docs/CONTRACTS.md` (Abschnitt 2026-12-22). Neu `part_wedge`, `part_helix`, `part_shapestring` (`part_ops.py`; Schrift nur die mitgelieferte osifont oder ein genannter absoluter `.ttf/.otf/.ttc`-Pfad; Draft legt den internen Namen fest, `name` = Label), `compare_document_state` (`lint_ops.py`, Toolset `core`, liest die FCStd als Archiv, oeffnet nichts), `part_extrude` nimmt Compounds aus Flaechen. **Toolzahlen:** Standard 218, `core` 80, alle sechs Sets 274. **Nachweis:** Host 162/162, Ruff sauber; native Suite 125/125 auf 1.1.4 und 26.3.0 (Windows, eigene Instanzen Ports 9963/9964); Gate `part_additions` (30. Stage-12-Gate, `--part-additions-only`) 2x gruen auf 1.1.4 und 26.3.0; `--contracts-only` 1.1.4 gruen; Stage 12 `--workers 3 --passes 2` Windows 1.1.4 **60/60 in 1589,9 s** (Vorlauf 40/60 durch `WinError 10055` in einem Worker, Umgebung). **Nicht gelaufen:** Stage 12 auf 26.3.0/Linux, native Suite auf Linux, `freecad-smoke`, Zaehler-Gates `bom_*`/`stage13*`/`stage14a`/`stage15*` (nur Zahlen angepasst). **Befund:** `test_parameter_study_native` hinterlaesst eine offene Anwendungs-Transaktion; Ursache offen, die neuen Tests umgehen es. **Offen:** Fehlende Glyphen in ShapeString nicht untersucht; Vergleich nur nach Objektname.

**2026-12-22 Tool-Annotationen, VarSet, Berichtsansicht, 3MF/IGES (nach 1.7.0, nicht committet, keine Versionsaenderung):** vier Verbesserungen auf Benutzerauftrag, Details in CHANGELOG und `docs/CONTRACTS.md` (Abschnitt 2026-12-22). (1) `src/freecad_mcp/annotations.py` + `SchemaMCP.tool`: jedes Tool hat MCP-Annotationen. (2) `create_varset`/`edit_varset`/`inspect_varset` (Toolset `core`, `document_ops.py`; Entscheidung: kein Opt-in, da `App::VarSet` Kern von FreeCAD 1.1 ist und `add_properties` keine Einheitstypen kann). (3) `get_console_log` (`view_ops.py`, nur ueber GUI-Executor, Stufe aus Text abgeleitet; kein Pfad am Executor vorbei, weil Qt nur im GUI-Thread lesbar ist). (4) `exchange_*` um 3mf/iges; IGES-Import ueber `Part.read` (`ImportGui.insert` liefert in der GUI keine Objekte). **Toolzahlen:** Standard 214, `all,bim,fem,procurement,cam` 266, mit allen sechs Sets 270; README EN/DE, Test-Literale und Gate-Skripte nachgezogen. **Nachweis:** Host 161/161 (159 + `test_every_tool_has_annotations`, mcp_smoke-Importtest); Ruff sauber (0.17.8 aus lokalem Wheel); native Suite 123/123 auf 1.1.4 (165 s) und 26.3.0 (176 s), eigene Instanzen Ports 9965/9966, per PID beendet; `mcp_smoke --contracts-only` gruen (214 Tools); neues Gate `tool_additions` (29. Stage-12-Gate, `--tool-additions-only`) 2x gruen auf 1.1.4 und 26.3.0; Stage 12 `run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4 **58/58 in 1531,5 s** (TEMP im Scratchpad, C: 49 GB frei); API-Snapshots 1.1.4/26.3.0 neu (nur Ergaenzungen). **Nicht gelaufen:** Stage 12 vollstaendig auf 26.3.0 und Linux/WSL2, native Suite auf Linux, `freecad-smoke`. **Offen/Grenzen:** `get_console_log` ohne echte Stufen und ohne Datum (Cursor statt Zeitstempel empfohlen); Bridge-API/Version nicht angehoben (Benutzerentscheidung); 3MF-Import nimmt mm an. Vorfall: Beim Pruefen der Berichtsansicht startete eine Probe-Instanz mit Standardport 9875 (Autostart des Addons); sie wurde sofort beendet, die FreeCAD-Sitzung des Benutzers (PID 83448) blieb unberuehrt.

**2026-12-22 Nachpruefung Annotationen/VarSet/Konsole/3MF-IGES (nicht committet):** Stage 12 (`--workers 3 --passes 2`, 58 Aufgaben, 29 Gates) mit den Aenderungen dieses Eintrags: Windows 1.1.4 58/58 (1531 s), Windows 26.3.0 58/58 (1980 s), Linux/WSL2 1.1.4 58/58 (1407 s), Linux/WSL2 26.3.0 58/58 (1742 s); native Suite unter Linux 123/123 auf 26.3.0 und 1.1.4. Nicht gelaufen: `freecad-smoke`. README: FreeCAD-26.3-Angaben aktualisiert (W4 abgehakt). Offen: Commit/Push, `freecad-smoke`.

**2026-12-22 Nachpruefung Wedge/Helix/ShapeString/compare_document_state:** Nachpruefung auf Stand e79fcd1 (Stage 12, `--workers 3 --passes 2`, 60 Aufgaben, 30 Gates): Windows 26.3.0 60/60 (2311 s), Linux/WSL2 1.1.4 60/60 (1366 s), Linux/WSL2 26.3.0 60/60 (1703 s); native Suite unter Linux 125/125 auf 26.3.0 und 1.1.4. Zusammen mit Windows 1.1.4 60/60 und nativer Suite 125/125 (Windows, beide Versionen) ist Stage 12 auf allen vier Kombinationen nachgewiesen. Nicht gelaufen: `freecad-smoke`, Zaehler-Gates `bom_*`/`stage13*`/`stage14a`/`stage15*` (nur Toolzahlen angepasst).

**2026-12-22 Zaehler-Gates und Transaktionsbefund:** Zaehler-Gates (`bom_m1_m2`, `bom_m4_techdraw`, `stage13a/13b/13e`, `stage13f` grbl+linuxcnc, `stage14a`, `stage15a-15d`) auf Windows 1.1.4 und 26.3.0: 24/24 Exit 0 (nur Exit-Code ausgewertet). Befund 'offene Transaktion' geklaert: kein Produktfehler. `run_parameter_study` hinterlaesst keine Anwendungstransaktion (neue Pruefung `FreeCAD.getActiveTransaction()` nach dem Lauf besteht); Ursache war der Test selbst: seine 'foreign'-Transaktion wurde nur per `doc.abortTransaction()` beendet, die Anwendungstransaktion blieb offen. Behoben in `tests/freecad_integration.py` (schliesst sie mit `closeActiveTransaction`, prueft danach leer); native Suite 125/125 auf 1.1.4 (160 s) und 26.3.0 (201 s), nicht committet. Offen: `freecad-smoke`.

**2026-12-22 Release 1.8.0 vorbereitet (nicht committet):** Version 1.8.0 (`pyproject.toml`, README EN/DE, `docs/RELEASE_1.8.0.md`, `docs/PLATFORMS.md`, CHANGELOG-Ueberschrift), Standard 218 Tools, alle sechs Sets 274, Bridge-API 0.12.0 unveraendert. Nachweis siehe vorherige Eintraege (Stage 12 60/60 auf Windows und Linux, beide Laufzeiten; native Suite 125/125; Zaehler-Gates 24/24; GitHub `test`, `codeql`, `freecad-smoke` gruen auf 528626a; Host 162/162). Wheel/sdist/SHA256SUMS im Scratchpad gebaut. Offen: Commit, Tag v1.8.0, GitHub-Release, PyPI-Upload (Benutzer). Zaehler-Gates nicht unter Linux gelaufen.

## Aktuelle Uebergabe

### 2026-12-21 E und G bearbeitet
- G: Waterline umgesetzt (13m, nativ + MCP-Gate gruen auf 4 Runtimes), Tapping bewusst nicht (GRBL ohne Festzyklus), Simulation ausgeschlossen. E: nicht pruefbar, `docs/PLATFORMS.md`. Offen: Stage 12 und `freecad-smoke` vor einem Release, kein Release geschnitten.

### 2026-12-21 C erledigt
- Ruff-Gate = `E9` + alle `F`-Regeln; 37 Treffer behoben, Host 159/159, native Suite 119/119 (1.1.4, Windows). Nicht gelaufen: Stage 12 danach. Naechster Schritt laut Plan: E (Plattformen) und G (CAM-Luecken, erst Machbarkeitsprobe).

### 2026-12-21 D erledigt
- Gate `stagec7d_approval.py` um Modus `all` erweitert (gruen auf 4 Runtimes), echter Dialog vom Benutzer bedient (`stagec7d_mouse.py`). Naechster Schritt: C (Ruff), dann E/G.

### 2026-12-20 F, A3, B, H erledigt (Stand fuer morgen)
- **F** (Stage-12-Laufzeit): `tests/run_stage12_parallel.py`, sofortige GUI-Weckung im Executor, `mcp_smoke --stage12-tasks`; paralleler Gesamtlauf 50/50: Windows 26.3.0 1899 s, Linux 1.1.4 1384 s, Linux 26.3.0 1711 s, Windows 1.1.4 2549-2974 s (zuletzt 2549 s auf dem A3-Stand, 50/50). Popups in Testinstanzen aus (vom Benutzer bestaetigt). Offen: Gates `stage12b_draft`/`partdesign_b` teilen, native Suite nach dem Executor-Umbau.
- **A3** Bruecken-Token `FREECAD_MCP_TOKEN` (opt-in): `auth.py`, 401 in `do_POST`, Client-Header, Fehlerhinweis; Host 156/156, Gate `tests/stagea3_token.py` gruen auf Windows und Linux, 1.1.4 und 26.3.0. Vertrag in `docs/CONTRACTS.md`.
- **B** `docs/USER_GUIDE.md` + `tests/test_user_guide.py`; **H** Testvergleich durchgefuehrt, Bericht nicht im Repo (Wunsch des Benutzers), Kandidaten nicht umgesetzt.
- Kein Release: Version bleibt 1.6.0 plus ungeschnittene A1/A2/A3/A4/F/B/H; vor Release `freecad-smoke` und native Suite (nach Executor-Umbau noch nicht gelaufen) pflichtig.
- **Morgen (Benutzerauftrag):** D (Freigabedialoge: echte Maus, Modus `all` per MCP-Gate, Linux-Gate), C (Ruff: 36 Treffer weiterer F-Regeln), danach E (native Linux/Flatpak/macOS) und G (CAM-Luecken, erst Machbarkeitsprobe). C7e ausgeschlossen. Jeweils committen und pushen ohne Rueckfrage, vorher offene PRs/Issues pruefen.


### 2026-12-20 A4 umgesetzt: Aktivitaetsprotokoll (nicht committet)
- `activity.py` (neu), `rpc_server.py` (Protokoll in `execute_function`/`start_job`, RPC `get_activity_log`, `submitted_by` im Job-Record), `locks.py` (`is_write`, `check_explicit_document`, `requested_by`), Tool `get_activity_log` (Toolset `coordination`, 214 mit `all,coordination`, Default 210).
- Luecke aus A2 behoben: Schreibzugriff ohne `doc_name` umging die Sperre; jetzt `document_required` bei fremder Sperre.
- Tests: Host 146 (4 neue in `tests/test_activity.py`; Consistency/Locks/Activity nach den README-Aenderungen erneut gruen); Gate `tests/stagea2_locks.py` gruen auf 1.1.4 und 26.3.0, Windows und Linux/WSL2. Nicht gelaufen: Stage 12 und native Suite.
- Benutzer-Entscheidung: als Naechstes F (Stage-12-Laufzeit optimieren), erst danach A3.


### 2026-12-20 A2 umgesetzt: Dokumentsperren (nicht committet)
- Nach Freigabe des Konzepts (E1 je Dokument): `freecad_addon/freecad_ai_bridge/locks.py` (neu), `rpc_server.py` (Header `X-FreeCAD-MCP-Agent`, `locks.enforce` in `execute_function`/`start_job`, RPC `claim_document`/`release_document`/`get_document_locks`), `connection.py` (`agent_id()`, Header im Transport), `schema.py` (opt-in Toolset `coordination`), `server.py` (3 Tools), `operations.py` (`get_capabilities.document_locks`). Default 210 Tools, mit `all,coordination` 213.
- Tests: `tests/test_locks.py` (12, Host), Host gesamt 141/141; Live-Gate `tests/stagea2_locks.py --freecad <exe> [--ports a,b]` gruen auf 1.1.4 und 26.3.0, Windows und Linux/WSL2 (`~/a2_linux.sh <fc|fc263> <ports>`); A1-Gate nach der Aenderung gruen (1.1.4/Windows).
- Nicht geprueft: Stage-12-Gesamtlauf, native Suite, ruff lokal. Vertrag `docs/CONTRACTS.md`, README EN/DE, `docs/CI_PLAN.md` ("A2 Stand") aktualisiert. Naechster Schritt laut Plan: A4 (Agenten-ID im Log), dann D.


### 2026-12-20 A1 committet (f517c71), A2 nur als Konzept
- A1 committet und gepusht (f517c71); keine offenen PRs/Issues.
- A2: Konzeptentwurf in `docs/CI_PLAN.md` (Abschnitt "A2 Konzeptentwurf"), nichts implementiert. Wartet auf Entscheidungen E1-E4 des Benutzers; Empfehlung: A4 vor A2.


**2026-12-20 A1 (eine FreeCAD-Instanz je Agent) umgesetzt und geprueft, nicht committet:** `FREECAD_MCP_HOST/PORT` fuer Addon und Server, Modul `endpoint.py`, Gate `tests/stagea1_multi_instance.py` (PASS 1.1.4 und 26.3.0 auf Windows und Linux/WSL2), Host 129/129, README EN/DE, Plan in `docs/CI_PLAN.md`. **Vorfall:** `wsl -- bash -c 'rsync --delete ... $REPO/'` mit leerer Variable synchronisierte gegen `/` und loeschte Dateien auf `D:` (`USB_STICK_ARBEIT\_Studium\BPP\source...`, 5 Ordner; `D:\Vaults` ist leer, war nur Obsidian-Test); der Benutzer gleicht mit seiner Sicherung ab. Gegenmassnahme: WSL-Laufwerke schreibgeschuetzt (`/etc/wsl.conf`, Sicherung `wsl.conf.bak-20261220`), nur Skripte im WSL-Home. Naechster Einstieg: A1 committen/pushen auf Auftrag; danach laut Folgeplan F (Stage-12-Laufzeit), A3, A4, A2.


**2026-12-20 Release 1.6.0 vorbereitet (nicht committet):** Version 1.6.0, Bridge-API 0.12.0, Default 210 Tools. Draft-Undo-Fix `transactions.draft_wire_restore_guard` (Proxy-Tausch waehrend undo/redo; Klassen-/Instanz-Patch von `onChanged` wirkt nicht, FreeCAD liest `obj.Proxy` je Aufruf). Ursache des Draft-Flakes: `Wire.onChanged` baut Points bei Start/End/Length-Wiederherstellung mit zufaellig gueltiger Platzierung neu; trat im Gesamtlauf nach den Part-/Assembly-Gates in 3 von 5 Laeufen auf, im Einzellauf nie. Nachweis auf dem Stand mit Fix: `--stage12-only` 50/50 auf Windows 1.1.4 (Dauer ca. 9450 s), Windows 26.3.0, Linux/WSL2 1.1.4 und Linux/WSL2 26.3.0 (Skript `~/run_linux_s12.sh`, Ports 9993/9994); native Suite 119/119 auf 1.1.4 und 26.3.0 (Windows); Host 126/126 (ausser Konsistenztest bis Release-Dateien da waren). Ein Lauf brach durch Standby ab (Keep-awake anfordern, Rechner entsperrt lassen). Gesamtlauf-Laufzeit ist hoch: Plan "S12-Laufzeit" in docs/CI_PLAN.md (nur auf Auftrag). Noch offen bis Release: Commit/Push, `test`/`codeql`/`freecad-smoke` auf dem Release-Stand gruen, Tag v1.6.0, GitHub-Release mit Wheel/sdist/SHA256SUMS. PyPI nur durch den Benutzer. Danach: blwfish-Testvergleich (zurueckgestellt), C7e (nur Wunsch), S12-Laufzeit.


**2026-12-19 C7a, C7c, C7d umgesetzt (nicht committet), Docker entfaellt (Benutzer), C7e wartet auf Entscheidung:** Plan und Stand in [docs/CI_PLAN.md](docs/CI_PLAN.md) (Abschnitt C7). C7a: Ruff-Lint (E9/F63/F7/F82, `pyproject.toml`), `.pre-commit-config.yaml`, Job `lint` in `test.yml`, `codeql.yml`, `dependabot.yml` (nur Actions); lokal Ruff sauber, YAML parsebar, **GitHub-Lauf offen**. C7c: `scripts/run_headless_linux.sh` (Xvfb + Bridge, `--smoke`), gruen auf Linux/WSL2 mit 1.1.4 und 26.3.0 (`--contracts-only`, 210 Tools). C7d: `approval.py`, opt-in `FREECAD_MCP_CONFIRM=off|destructive|all`, Fehler `approval_denied`/`approval_timeout`, `get_capabilities.approval`, Vertrag in docs/CONTRACTS.md; Host 126/126 (`tests/test_approval.py` 8), nativ `test_c7d_approval_dialogs` (mit echtem Qt-Dialog, Zeitablauf) gruen auf 1.1.4 und 26.3.0 unter Windows und Linux/WSL2, MCP-Gate `tests/stagec7d_approval.py` gruen auf 1.1.4 und 26.3.0 (Windows). Nebenbei: veraltete Toolzahlen (+1 durch C6) in 9 Stage-Gate-Skripten angehoben (`stage13a/13b/14a/15a-d`, `bom_m1_m2`, `bom_m4`); nur `stage15a` danach ausgefuehrt (gruen), die uebrigen nicht neu gelaufen. Nicht geprueft: Dialog mit echter Mausbedienung, Modus `all` per MCP, Linux-MCP-Gate. C7e (Spatial Comments, Quelle neka-nat/freecad-mcp) nur erklaert, nichts begonnen. Bridge-API-Anhebung (0.12.0) beim Release, da `approval` und neue Fehlercodes Vertragserweiterungen sind.

**2026-12-19 Stage-12-Gesamtlauf auf dem C6-Stand (`--stage12-only`, FreeCAD 1.1.4, raw=0, 210 Tools, isolierte Instanz Port 9899, MCP/GUI-Timeout 600 s): 50/50 PASS** (Bericht `%TEMP%/freecad-stage12-mcp-ap515ksn/report.json`, success=true, Dauer ca. 5500 s). Vorher drei Fehlschlaege: (1)+(2) `get_status` lieferte "Not connected to FreeCAD" mitten im Lauf (Gate-Ende `partdesign_a`/`partdesign_b`). **Ursache (Regress durch meinen Proxy-Fix, thread-lokale Proxys):** `get_status` fragt `is_connected` direkt, ohne `ensure_connected`; lief es in einem anderen Worker-Thread als `connect`, gab es dort keinen Proxy -> "nicht verbunden". Behoben in `src/freecad_mcp/connection.py` (`is_connected` legt den Thread-Proxy an, wenn die Verbindung besteht); neuer Test `test_connected_state_is_visible_from_other_threads` (scheitert ohne Fix, besteht mit Fix), Host 118/118. `tests/mcp_smoke.py` meldet jetzt unlesbare `get_status`-Antworten mit Rohtext (Diagnose). (3) Draft-Gate: `Line001.bbox_mm.min[0]` nach Undo -6,19 statt -1,0 in `draft_edit_element`; nicht reproduziert (Draft-Gate einzeln 3x2 Durchgaenge PASS, danach Gesamtlauf 50/50), Ursache **ungeklaert**, passt zur bekannten Draft-Undo-Instabilitaet. Hinweis: bei gesperrtem Windows-Rechner war FreeCAD stark gedrosselt (Aufrufe 5-30 s statt 1-2 s); Laeufe nur bei entsperrtem Rechner. Nicht gelaufen: Linux, 26.3.0, Bridge-API-Anhebung (0.12.0 beim Release), `freecad-smoke` nach C6. Nicht committet.

**2026-12-19 Core-Gate (`--stage12b-core-only`, je 2 Durchlaeufe, Stand d36e726, 210 Tools) auf weiteren Laufzeiten gruen:** Windows/FreeCAD 26.3.0 PASS (106 s und 186 s, MCP-Timeout 600 s, GUI-Timeout 600 s); Linux/WSL2 26.3.0 PASS (65 s und 137 s) und Linux/WSL2 1.1.4 PASS (Lauf 2 nach 116 s), beide mit den Skript-Timeouts 180 s (`~/run_linux_s12.sh`, Ubuntu 24.04, Xvfb/WSLg :0). Damit ist das Gate auf Windows 1.1.4 und 26.3.0 sowie Linux 1.1.4 und 26.3.0 gruen. Nicht gelaufen: Stage-12-Gesamtlauf auf dem C6-Stand. Hinweis: `run_linux_s12.sh` meldet am Ende ein harmloses `cp: cannot stat /smoke.log`.

**2026-12-19 Core-Gate mit 600 s gruen (Stand 1ce9621, FreeCAD 1.1.4, isolierte Instanz Port 9899):** `mcp_smoke --stage12b-core-only` mit `FREECAD_MCP_TIMEOUT_SECONDS=600` (MCP) und `FREECAD_MCP_GUI_TIMEOUT_SECONDS=600` (FreeCAD-Prozess): beide Durchlaeufe PASS (Lauf 1 1000 s, Lauf 2 1450 s inkl. Toolzaehlung 210), `report.json` success=true, `registered_tools` 210. Die vorherigen Fehlschlaege waren damit reine Timeouts (30 s/180 s zu knapp fuer den 100-Schritte-Batch auf dieser Maschine), kein Regress durch C6. Offen: 26.3.0 und Linux fuer dieses Gate nicht gelaufen.

**2026-12-19 C6 Nachpruefung gegen live FreeCAD 1.1.4 (isolierte Instanz, Port 9899):** `mcp_smoke --contracts-only` gruen, `registered_tools` 210 (Schemas, Batch, Job-Reconnect, Cleanup). `mcp_smoke.py` Zaehler in `check_stage12b_core` auf 210 angehoben. `--stage12b-core-only`: Toolzaehlung 210 bestanden, danach scheiterte der 100-Schritte-Batch an Timeouts (30 s Standard; auch mit `FREECAD_MCP_TIMEOUT_SECONDS=180` und GUI-Timeout 180 nicht fertig); Core-Gate damit auf dieser Maschine nicht gruen, nicht als Regress bewertet (bekannte Timeout-Empfindlichkeit, siehe 2026-12-03), aber nicht erneut mit hoeherem Timeout wiederholt. Der Proxy-Fix lief dabei mit echten MCP-Aufrufen gegen FreeCAD ohne Fehler, parallele Aufrufe wurden dabei nicht erzeugt.

**2026-12-19 C6 (Modell-Lint) umgesetzt, nicht committet:** neues Tool `lint_document` (`freecad_addon/freecad_ai_bridge/lint_ops.py`, Server `lint_document`/`_lint_call`, Allowlist in `security.py`, lesend in `gui_executor.py`). Standard 210 Tools. Host 117/117; nativ `test_c6_lint_document` gruen auf 1.1.4 und 26.3.0. Bridge-API/Version nicht angehoben (beim naechsten Release mit 0.12.0 anheben). Offen: Linux-Lauf, Stage-12-Gesamtlauf, `mcp_smoke` gegen die neue Toolzahl, Proxy-Fix live gegen FreeCAD.

**2026-12-18 C4 (FreeCAD-Smoke auf Abruf) umgesetzt:** `scripts/ci_freecad_smoke.py` + `freecad-smoke.yml`; lokal 9/9 auf 1.1.4 und 26.3.0; GitHub-Lauf gruen (Run 50406684342, 1.1.4, 9/9; Hash bestaetigt; Launcher/Software-OpenGL korrigiert); `test`-Workflow gruen (6 Jobs). Seit 2026-12-19 Matrix 1.1.4 und 26.3.0, beide gruen (Run 50407683464); Hashes sind die offiziellen Release-Digests. Headless via `freecadcmd` nicht moeglich (QTimer/GUI-Executor). Naechster Einstieg: Push nur auf Auftrag, dann `test`-Workflow und `freecad-smoke` einmal anstossen und Fehler korrigieren; C6/C7 nur auf Auftrag.

**2026-12-18 C5 (Robustheit) umgesetzt:** `tests/test_connection_robustness.py` (Fake-Bridge) fand, dass parallele Aufrufe die gemeinsame XML-RPC-Verbindung zerstoerten; Fix: Proxy je Thread in `connection.py`. Host 116/116. Nicht live gegen FreeCAD geprueft.

**2026-12-18 C3 (API-Snapshot) umgesetzt:** Snapshots 1.1.4/26.3.0 in `tests/api_surface/`, Test `tests/test_api_surface.py`, Skripte unter `scripts/`. Befund: `TwoAngles` -> `?TwoAngles` in 26.3 (Addon behandelt es), `_ExternalGeoVersion` entfernt. Host 108/108. Reihenfolge laut Benutzer: C5 (Robustheit) vor C4 (FreeCAD-Smoke auf Abruf).

**2026-12-18 C2 (Konsistenztests) umgesetzt, C1 als 0f8f5d8 committet (nicht gepusht):** `tests/test_consistency.py` prueft Versionen, Bridge-API und alle README-Toolzahlen gegen die Registry; fand 3 falsche Zahlen in README EN/DE (korrigiert: +24 BIM, 248). Host 102/102 auf Windows `.venv`. Nicht gelaufen: Linux, GitHub-Runner. Naechster Einstieg: Push nur auf Auftrag und ersten Actions-Lauf auswerten; danach C3 (API-Snapshot) oder C5.

**2026-12-18 Test-CI C1 angelegt (nicht committet, Workflow noch nie auf GitHub gelaufen):** Auf Benutzerauftrag nach Vergleich mit neka-nat, spkane, blwfish. Neu `.github/workflows/test.yml`, `docs/CI_PLAN.md` (C1-C7), AGENTS.md-Regel "vor Release mit wichtigen Aenderungen FreeCAD-Smoke C4 auf Abruf ausfuehren". Entscheidungen: kostenlos (oeffentliches Repo), Python 3.10 bleibt, C4 nur `workflow_dispatch`. Lokal: Host 97/97 (Windows .venv 3.10, 118 s; WSL2 Ubuntu 3.12, 45 s), Wheel-Smoke ok. Hinweis: ohne `PYTHONPATH=src` importierte System-Python ein anderes Checkout (`D:\Proj\FreeCad\AI_Server`); `.venv` des Projekts nutzen. Naechster Einstieg: Commit/Push nur auf Auftrag, danach ersten Actions-Lauf pruefen (ggf. Python 3.13/ungepinntes mcp korrigieren), dann C2.

**2026-12-16 Release 1.5.0 veroeffentlicht (Commit a3f2691, Tag `v1.5.0`, GitHub-Release mit Wheel/sdist/SHA256SUMS):** Version 1.5.0, README, `docs/RELEASE_1.5.0.md`, CHANGELOG. Stage 12 (`--stage12-only`) auf Stand b3a7d0c 50/50 auf Windows 1.1.4, Windows 26.3.0, Linux 1.1.4 und Linux 26.3.0. Offen: nichts am Release; nicht umgesetzt bleiben Waterline, Tapping, Simulation, FEM M41, Zaun/B19.

**2026-12-16 BOM-XLSX (M10) und BIM B16-B18 umgesetzt:** `assembly_export_bom(format="xlsx")` (Standardbibliothek) und `bim_create_element` (panel/curtain_wall/frame/equipment/railing, opt-in `bim`, Batch). Nativ gruen auf 1.1.4 und 26.3.0, Host 97 gruen; Zahlen: Default 209, `all,bim` 233, `bim` allein 98, `all,fem,bim` 245, alle Opt-ins 261. Offen/nicht umgesetzt: Waterline (kein opencamlib), Tapping (GRBL ohne G84), Simulation C33, FEM M41 (GUI), Zaun und B19, externe Addons. Stage 12 nicht neu gelaufen (Default-Toolumfang unveraendert, nur Opt-in und XLSX-Option).

**2026-12-16 Stage 12 Gesamtlauf (Stand dd4520a + Testkorrekturen):** `--stage12-only` 50/50 auf Windows 1.1.4 und 26.3.0 sowie Linux/WSL2 26.3.0 (alle mit den Korrekturen); Linux 1.1.4 ebenfalls 50/50 (2026-12-16 14:20). Korrekturen nur im Testcode (Rundung der Snapshots, Draft-Bounding-Box). Einmaliger nicht reproduzierter FreeCAD-Absturz im Gate geometry (Windows 1.1.4). Nicht gelaufen: nativer Gesamtlauf der Suite (nur Einzeltests der neuen Funktionen).

**2026-12-16 Surface, ShapeBinder, MCP-Prompts/Ressourcen (Default 209 Tools):** `part_surface`, `partdesign_shapebinder`, Prompts/Ressourcen. Nativ gruen auf 1.1.4/26.3.0, Host 97 gruen; Gates (1.1.4): 14a (beim Parallellauf mit nativem Test durchgefallen wegen Cache-Kopie, einzeln gruen), 15b, 15c, 15d, 13b, 13a, 15a, bom_m1_m2, bom_m4 und `mcp_smoke --contracts-only` gruen. Bewusst offen: Sheet Metal/Gears/Fasteners (keine nativen Module), BOM M10 XLSX (openpyxl), BIM B16-B19, FEM M41, CAM Waterline/Tapping/Simulation. Stage 12 weiterhin zurueckgestellt.

**2026-12-15 Massenkennwerte, Explosionsansicht, Parameterstudie umgesetzt und kurz geprueft (committet am Ende dieses Auftrags):** Neu `get_mass_properties`, `assembly_create_exploded_view`, `assembly_update_exploded_view`, `run_parameter_study` (Default 207 Tools). Nachweis: native Tests je Feature gruen auf 1.1.4 und 26.3.0, Host 96/96; Stage 12 nicht gelaufen (vom Benutzer zurueckgestellt). Offen: Waterline etc. siehe AGENTS.md; Explosionsansicht ist ein statischer Snapshot (kein natives `Assembly::ExplodedView`-Objekt); Parameterstudie ohne Undo-Transaktion pro Lauf (Rollback am Ende).

**2026-12-15 BOM M11 Nachtrag `level=detail` umgesetzt und geprueft (nicht committet):** Verschachtelte Balloons (`3.1`) in `create_balloons`/`update_bom_annotations` (`_row_point`, verkettete Link-Platzierungen). Nachweis: nativ M4b-Test auf 1.1.4 und 26.3.0, Gate mit Unterbaugruppe auf beiden, Host-Gesamtlauf siehe unten. Hinweis: GUI-Aufrufe dauerten in dieser Sitzung gleichmaessig 4-5 s (Umgebung), native M4b-Tests ca. 112 s statt 8 s. Nicht gelaufen: Linux-Nachlauf, Gesamtsuite, `--stage12-only`. Offen: Mehrfachinstanzen je Index. M11 damit funktional komplett.

**2026-12-15 BOM M4c abgeschlossen (nicht committet):** Bildkontrolle der Zeichnung (Edge-Render des SVG) ohne Befund; Linux/WSL2 `bom_m4_techdraw_gate` und native `test_m4*` gruen auf 1.1.4 und 26.3.0 (Skript `~/run_linux_m4.sh`, Kopie ~/repo140; WSL beendet Hintergrundprozesse, deshalb im Vordergrund einer Hintergrundaufgabe starten). `--stage12-only` auf Benutzerwunsch abgebrochen/zurueckgestellt: erst nach weiteren Funktionen, bis dahin Kurztests. Grenzen: nahe Anker -> dichte/gekreuzte Leader, keine Verdeckungspruefung. Offen: M11 fertig; Release nur auf Auftrag; naechste Funktionen nach Benutzerwahl.

**2026-12-15 BOM M4b (Positionsnummern) umgesetzt und geprueft (nicht committet; M4a liegt als bd2da2e auf main):** Auf Benutzerauftrag "M4b starten". Neu `techdraw_create_balloons` und `techdraw_update_bom_annotations` (`techdraw_ops`, beide im Executor nicht `mutates`, eigene Transaktion nach BOM-Refresh); `inspect_page` liefert `balloons`, `_validate_page` meldet verlorenen Balloon-Quellbezug (`drawing_reference_lost`), `_model_views` ueberspringt Balloons. Default 203 Tools (alle Zaehler +2 in Host-Tests, Gates, README EN/DE). Anker = projizierter BoundBox-Mittelpunkt des Links relativ zu `projectPoint(getGeometricCenter())`, als `OriginX/Y`; Papier = Ansichtsmitte + R(Rotation)*Massstab*Origin, Blase X/Y nur skaliert. Auto-Layout auf Rahmen um die Geometrie (Radius 6,28 mm konservativ; 26.3.0 zeichnet nur ca. 8,7-9 mm, 1.1.4 ca. 12,6 mm). Fix: BOM-Refresh beruehrt die Baugruppe, danach `document.recompute()` (sonst `geometry_not_ready`; gilt auch fuer `create_bom_table`). Nachweis: Host 95/95; nativ `test_m4b_techdraw_balloons_native` auf 1.1.4 und 26.3.0 gruen (Anker analytisch bei Massstab 1/0,5 und Rotation 0/90 per GUI-SVG-Export, Fehler ohne Reste, fremde Transaktion, Undo/Redo, Update folgt Modell, orphaned/renumbered, Roundtrip, verlorener Quellbezug); native Gesamtsuite 111/111 auf 1.1.4 (143 s); Gate `tests/bom_m4_techdraw_gate.py` (m4a+m4b) auf 1.1.4 und 26.3.0 Exit 0; `mcp_smoke --contracts-only` und Zaehl-Gates bom_m1_m2, stage14a, stage15a, stage15b, stage13a, stage13b auf 1.1.4 Exit 0. Test-Hinweis: nach direktem `doc.undo()/redo()`/Umbenennen in der GUI eine Transaktion pendent -> `settle()` im Test; `doc.removeObject` auf 26.3.0 liess eine Transaktion offen, deshalb Umbenennung statt Loeschen. Nicht gelaufen: stage15c/15d, `--stage12-only`, Linux/WSL2, Gesamtsuite auf 26.3.0. Offene PRs/Issues: keine. Naechster Einstieg: M4c (Bildkontrolle, Linux, `--stage12-only`, Release) nur auf Auftrag; Commit nur auf Auftrag.

**2026-12-15 BOM M4a (TechDraw-Stuecklistentabelle) umgesetzt und geprueft (nicht committet):** Benutzer hat D1-D5 wie vorgeschlagen bestaetigt ("M4a starten"). Neu `techdraw_create_bom_table` (`techdraw_ops.create_bom_table`, eigene Transaktion nach BOM-Refresh ausserhalb des Undo-Verlaufs, im Executor nicht `mutates`); `inspect_page` liefert `tables`, `set_layout` verschiebt/skaliert Tabellen, `_validate_page` erkennt verlorene Tabellenquelle (`MCPTableSource`). Default 201 Tools (alle Zaehler +1 in Host-Tests, Gates und README EN/DE). Befunde: Tabelleneinheiten = 96-dpi-Pixel (Groesse = Einheiten x Scale x 25,4/96 mm), X/Y = Mitte (GUI-SVG-Export), BOM-Refresh setzt Spaltenbreiten/Zeilenhoehen zurueck, leeres Sheet ohne gueltigen Bereich. Nachweis: Host 94/94; nativ `test_m4a_techdraw_bom_table_native` 1.1.4 und 26.3.0 (`C:\FreeCAD_26.3`), native Gesamtsuite 110/110 auf 1.1.4 (154 s); Gate `tests/bom_m4_techdraw_gate.py` Exit 0 auf 1.1.4 (Port 9984) und 26.3.0 (`FREECAD_TEST_EXE`, Port 9985); `mcp_smoke --contracts-only` Exit 0 (eigene GUI per `start_bridge.FCMacro` auf Port 9876, Raw-Python 0); Zaehler-Gates auf 1.1.4 Exit 0: `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`, `stage15b`, `stage13a`, `stage13b` (15c/15d nur Zahl geaendert, nicht gelaufen). Native Tests: `FREECAD_TEST_PORT`, `FREECAD_INTEGRATION_REPORT`, `FREECAD_INTEGRATION_PATTERN` + `freecad.exe tests\start_bridge.FCMacro`, GUI danach per eigener PID beendet. Nicht gelaufen: `--stage12-only`, native Gesamtsuite auf 26.3.0, Linux/WSL2. Naechster Einstieg: M4b (Positionsnummern: `techdraw_create_balloons`, `techdraw_update_bom_annotations`; Anker ueber `DrawViewPart.projectPoint`, Massstab/Rotation pruefen) nur auf Auftrag; davor ggf. Commit auf Auftrag.

**2026-12-15 Plan BOM M4 / M11 TechDraw-Stueckliste (nur Doku, kein Code, nichts committet):** Auf Benutzerauftrag Plan in [docs/BOM.md](docs/BOM.md) (Abschnitt "M4: TechDraw-Stueckliste (M11)"): Tools `techdraw_create_bom_table`, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, Teilstufen M4a (Tabelle), M4b (Positionsnummern), M4c (Abnahme), Kriterien 1-8, Entscheidungen D1-D5 offen. Laufzeitprobe headless mit `freecadcmd` 1.1.4 (Wegwerfdokument im Scratchpad, Benutzer-GUI unberuehrt): `Assembly::BomObject` ist ein `Spreadsheet::Sheet`, `TechDraw::DrawViewSpreadsheet` rendert es als native Tabelle (Umlaute ok), `DrawViewBalloon` (OriginX/Y = Anker, X/Y = Blase) und `DrawViewPart.projectPoint` vorhanden, Speichern/Oeffnen erhaelt alles. Nicht geprueft: 26.3.0, Linux, GUI, Massstab/Rotation beim Anker, Baugruppe mit Links als Ansichtsquelle. Ausserdem Matrixstatus M01-M10 in BOM.md auf den geprueften Stand korrigiert (stand noch auf `fehlt`). Offene PRs/Issues geprueft: keine. Naechster Einstieg: Benutzer entscheidet D1-D5, dann M4a nur auf Auftrag (`techdraw_ops.py`, Refresh aus `assembly_ops._refresh_bom`).

**2026-12-11 Release 1.4.0 VEROEFFENTLICHT (Tag v1.4.0 auf 1cc5eb5, GitHub-Release mit Wheel, sdist, SHA256SUMS):** Version, README EN/DE, `docs/RELEASE_1.4.0.md`; Host 93/93, Wheel baut. Linux-Rest gruen (nativ 109/109 auf 1.1.4 und 26.3.0, alle verifizierten Posts, Stand 4216972). `--stage12-only` unter Linux 50/50 auf 1.1.4 und 26.3.0. Offen: Commit/Tag/Release nur auf Benutzerauftrag; Stage 12 laut Benutzer nach der Vorbereitung.

**2026-12-11 Gesamtlaeufe (Stand 539899f):** `--stage12-only` Windows/FreeCAD 1.1.4 bestanden: 48/50 Gates im Gesamtlauf (Zeitlimit 3 h erreicht, kein Fehlschlag; 50 Gates dauern >3 h), die zwei fehlenden Gates (Durchgang 2: `stage12b_techdraw`, `stage12b_core`) einzeln mit `--stage12b-techdraw-only` und `--stage12b-core-only` je zweimal in frischer GUI bestanden. Linux/WSL2: 13a, 13b, 13e, 13f grbl und linuxcnc Exit 0 auf 1.1.4 und 26.3.0 (Stand 539899f, inkl. 13i-13l). Nativer Gesamtlauf 109/109 auf 1.1.4 und 26.3.0 bestanden. Stage 12 auf 26.3.0 nicht neu gelaufen (Lauf nach 9 gruenen Gates gestoppt; zuletzt Release 1.2.x; Stage-12-Gates nutzen `cam` nicht). 13e damit abgeschlossen bis auf C33 (Simulation/echte Maschine, ausgeschlossen).

**2026-12-11 Stufe 13l:** Mehr-Job-Fehler in `create_operation` behoben (`parentJob`); Setups = ein Job je Aufspannung. Alle von der Benutzerliste erledigt. Offen: Gesamtlaeufe (`--stage12-only` 1.1.4, nativer Gesamtlauf beide, Linux-Nachlauf 13i-13l), 13e abschliessen.

**2026-12-11 Stufe 13j/13k:** Posts je Version verifiziert (26.x: +generic, marlin, haas, masso_g3); `cam_edit_dressup` neu (213 Tools mit `all,cam`). Offen: Operationen je Aufspannung, Gesamtlaeufe, Linux-Nachlauf fuer surface/edit_dressup.

**2026-12-11 Stufe 13i (3D surface) umgesetzt und geprueft** (1.1.4/26.3.0, Windows). Waterline/Tapping/Simulation bewusst nicht. Naechste Punkte laut Benutzer: haas/masso_g3 einstufen, Dressups bearbeiten, Operationen je Aufspannung; danach Gesamtlaeufe, Linux-Nachlauf fuer surface.

**2026-12-11 Stufe 13h (Linux/WSL2):** CAM-Gates 13a/13b/13e/13f gruen auf beiden Versionen (`~/repo130`, Skript `~/run_cam_linux.sh <squashfs-root> <label>`). Offen: `--stage12-only` komplett (Windows 1.1.4), nativer Gesamtlauf, 13e abschliessen.

**2026-12-11 Stufe 13g (Aufspannung/Fixtures) umgesetzt und geprueft** (1.1.4 und 26.3.0). Offen: Linux/WSL2, am Ende `--stage12-only` komplett + nativer Gesamtlauf, 13e abschliessen.

**2026-12-11 Stufe 13f (Postprozessoren) geprueft:** 6 Posts verifiziert (siehe docs/CAM.md); Rest mit Warnung. Offen: Aufspannung/Setups, Linux/WSL2, am Ende `--stage12-only` komplett + nativer Gesamtlauf.

**2026-12-11 Stufe 13c Teil 7 (Boundary-Dressup) umgesetzt und geprueft** auf 1.1.4 und 26.3.0. Noch offen von der Liste: weitere Posts, Aufspannung/Setups, Linux; am Ende `--stage12-only` komplett.

**2026-12-11 Stufe 13c Teil 6 (Gewindefraesen thread_mill) umgesetzt und geprueft** auf 1.1.4 und 26.3.0. Noch offen von der Liste: weitere Posts, Boundary, Aufspannung/Setups, Linux; am Ende `--stage12-only` komplett.

**2026-12-11 Stufe 13c Teil 5 (V-Carve, Deburr, v-bit/chamfer) umgesetzt und geprueft** auf 1.1.4 und 26.3.0. Noch offen von der Liste: Gewinde/Tapping, weitere Posts, Boundary, Aufspannung/Setups, Linux; am Ende `--stage12-only` komplett.

**2026-12-11 Stufe 13c Teil 4 (Werkzeug aendern, Adaptive Profiling) umgesetzt und geprueft:** `cam_edit_tool_controller` (`diameter_mm`, `flutes`) und `operation_type`; gruen (nativ 4/4, MCP-Gate, Host) auf 1.1.4 und 26.3.0. Native Gesamtsuite zuvor 103/103 auf beiden. `--stage12-only` nach 12/50 abgebrochen (Benutzerwunsch), steht am Ende aus. Naechste Wunschliste (Benutzer): V-Carve/Deburr, Gewinde/Tapping, weitere Posts, Boundary, Aufspannung, Linux. Details in [docs/CAM.md](docs/CAM.md).

**2026-12-11 Stufe 13c Teil 3 (C3: Helix, Adaptive, Slot) umgesetzt und geprueft:** in `cam_create_operation`/`cam_edit_operation`, gruen (nativ + MCP-Gate `c3`) auf 1.1.4 und 26.3.0. Offen: Boundary-Dressup, `--stage12-only` am Ende, nativer Gesamtlauf, Linux, 13e abschliessen. Details in [docs/CAM.md](docs/CAM.md).

**2026-12-11 Stufe 13e (CAM Referenzaufgaben) teilweise geprueft:** `tests/stage13e_cam_reference.py` (CA1/CA2) gruen auf 1.1.4 und 26.3.0, Host 93/93; Fix Mehrfach-Controller in `cam_create_operation`. CA3 (Flansch) gruen auf beiden; Fix Bogen-Bounding-Box. `--stage12-only` bewusst erst am Ende der Implementierung (frueherer Lauf bis 20/50 gruen, durch Ruhezustand abgebrochen). Naechster Einstieg: Implementierungsluecken (C3 Adaptive/Helix/Slot, Boundary), dann Gesamtlauf, nativer Gesamtlauf, Linux, 13e abschliessen. Details in [docs/CAM.md](docs/CAM.md).

**2026-12-11 Stufe 13d (CAM Check, G-Code-Export grbl, G-Code-Analyse) umgesetzt und geprueft:** `cam_check`, `cam_export_gcode`, `cam_analyze_gcode`; `all,cam` = 212 Tools, alle 250. Befunde (Editor-Hang im GUI, Doppelausgabe umhuellter Operationen) und Nachweise in [docs/CAM.md](docs/CAM.md). Simulation (C33) ausgeschlossen. Naechster Einstieg: 13e (Referenzaufgaben CA1-CA3 ueber MCP, `--stage12-only`, Linux, native Gesamtsuite).

**2026-12-11 Stufe 13c Teil 2 (Engrave, Dressups tags/ramp_entry/lead_in_out/dogbone) umgesetzt und geprueft:** `cam_add_dressup`, Engrave in `cam_create_operation`; `all,cam` = 209 Tools, alle 247. Nachweise/Befunde in [docs/CAM.md](docs/CAM.md). 13c damit bis auf Boundary und C3-Operationen (Adaptive/Helix/Slot) abgedeckt. Naechster Einstieg: 13d (Check, Post/G-Code, Analyse); offen ausserdem native Gesamtsuite, `--stage12-only`, Linux.

**2026-12-10 Stufe 13c Teil 1 (CAM Operationen Profile/Pocket/Face/Drilling) umgesetzt und geprueft (nicht committet):** `cam_create_operation`, `cam_edit_operation` (`all,cam` = 208 Tools, alle Toolsets 246), `cam_delete` fuer Operationen, Toolpath-Kennzahlen in `cam_inspect`. Nachweise und Befunde in [docs/CAM.md](docs/CAM.md). Offen in 13c: Engrave, Dressups, C3-Entscheidung; ausserdem native Gesamtsuite, `--stage12-only`, Linux. Naechster Einstieg: 13c Teil 2.

**2026-12-10 Stufe 13b (CAM Job/Stock/Controller) umgesetzt und geprueft:** Details, Befunde und Nachweise in [docs/CAM.md](docs/CAM.md) (Abschnitt Nachweisstatus 13b) und [CHANGELOG.md](CHANGELOG.md). Toolset `cam` 6 Tools (`all,cam` = 206). Natives Gate und `tests/stage13b_cam_job.py` gruen auf 1.1.4 und 26.3.0, Host 93/93. Offen: native Gesamtsuite, `--stage12-only`, Linux. Naechster Einstieg 13c (Operationen/Dressups), C3/C5/C6 zu bestaetigen.

**2026-12-10 Stufe 13a (CAM Laufzeitprobe) umgesetzt und geprueft (nicht committet):** C2 = GRBL (Benutzer). Neu: `freecad_addon/freecad_ai_bridge/cam_ops.py` (`_probe_runtime`, privat, lazy `import Path/CAM`; `get_capabilities.cam_runtime`, Stage `13a`), `tests/cam_native_feasibility.py`, `tests/stage13a_cam_runtime.py`; keine `cam_`-Tools, Default 200, Bridge-API 0.11.0. Nachweis (Windows, FreeCAD 1.1.4 `C:\Program Files\FreeCAD 1.1` und 26.3.0 `C:\FreeCAD_26.3`): natives Gate `CAM13A_PASS` auf beiden (Job + Profil + GRBL-Post headless, G-Code-BBox = Block +/- Werkzeugradius); MCP-Gate Exit 0 auf beiden (`FREECAD_TEST_EXE` fuer 26.3.0), 17/33 (1.1.4) bzw. 21/41 (26.3.0) Operationsmodule/Postprozessoren; Host 90/90; `stage15a` und `mcp_smoke --contracts-only` Exit 0. Befund: Kernstrecke laeuft auf beiden Versionen mit demselben Code (Fremdangabe "nur Dev-Build" trifft dafuer nicht zu); C1 endgueltig erst nach 13b/13c; Tiefen werden bei Recompute aus der Basis neu gesetzt (Boden- statt Oberflaeche waehlen); `grbl` auf 26.3.0 ist die neue Implementierung. Nicht gelaufen: native Gesamtsuite, `--stage12-only`, Linux/WSL2. Naechster Einstieg: 13b nur auf Auftrag (C3/C5/C6 bestaetigen); Details in [docs/CAM.md](docs/CAM.md).

**2026-12-10 Stufe 13 (CAM) aktiviert, nur Plan (nur Doku, kein Code, nichts getestet):** Benutzer hat CAM am 2026-12-10 aktiviert (Fraesen 2.5D, opt-in Toolset `cam`). [docs/CAM.md](docs/CAM.md) haelt Grenzen, Risiken, Teilstufen 13a-13e, Matrix C01-C33 (alle `fehlt`), Referenzaufgaben CA1-CA3 und offene Entscheidungen C1-C6 fest. AGENTS.md angepasst (CAM aktiviert). Offene PRs/Issues geprueft: keine. Marktblick (nur Doku gelesen, nicht verifiziert): `blwfish/freecad-mcp` hat 3 CAM-Dispatcher-Tools, nutzt `execute_python`, nennt Weekly-Dev-Build fuer CAM (Path-API 1.1 -> 26.x inkompatibel), Linux-SIGSEGV bei `import FreeCADGui` headless. Offen vor 13a: C2 (Zielsteuerung/Postprozessor, echte Maschine?) vom Benutzer; C1 (Referenzlaufzeit 1.1.4 vs. 26.3.0) entscheidet 13a. Nicht committet. Naechster Einstieg: 13a nur auf Auftrag (`cam_ops._probe_runtime`, `tests/cam_native_feasibility.py`, `tests/stage13a_cam_runtime.py`).

**2026-12-08 BOM M1/M2 + Punkt 1-5 umgesetzt (FreeCAD 1.1.4, Windows, nicht committet):** Default 200 Tools (+`add_properties` mit Preset `procurement`, `remove_properties`, `set_properties_bulk`, `assembly_create_bom`, `assembly_get_bom`, `assembly_export_bom` csv/json), opt-in Toolset `procurement` (`procurement_check_bom`, `procurement_summarize_bom`, `procurement_bom_to_spreadsheet`); Zahlen 200/223/212/235, `all,procurement` 203, alle 238; Bridge-API bleibt 0.11.0. Nachbau der Idee aus PR 3 (calebcsimmons, Co-Autor vorsehen); PR 3 bleibt offen, nur der Benutzer schliesst/kommentiert/merged ihn. Befunde: BOM ist Snapshot (Refresh = `touch` + `recompute([bom])`, ausserhalb des Undo-Verlaufs); `exportFile` quotet nicht, Zellen direkt lesen; fehlende Properties = lokalisierter Platzhalter ("N/A"/"Keine Angaben"); Text mit `=` wird als Formel ausgewertet; geleertes Spreadsheet bleibt nach Undo leer, daher Ueberschreiben = Objekt ersetzen; `assembly_add_component` mit Baugruppe behoben (`LinkTransform` nur wenn vorhanden, `AssemblyLink` als Komponente). Nicht umgesetzt: M11 TechDraw-BOM, XLSX, Masse aus Dichte x Volumen. Nachweis (Endstand): Host 90/90, native Suite 98/98, Gates `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`-`15d` Exit 0, `mcp_smoke --contracts-only` Exit 0; `mcp_smoke --stage12-only` auf dem Endstand 50/50 Exit 0 (2026-12-09, Wiederholung nach Standby-Abbruch in der Nacht bei Gate 43). Native Suite/Gates: eigene GUI (`FREECAD_MCP_ALLOW_RAW_PYTHON=1`, `FREECAD_MCP_GUI_TIMEOUT_SECONDS=1500`), dort `runpy.run_path(tests/freecad_integration.py)['run_tests']()` per XML-RPC `execute`. 26.3.0/Windows (2026-12-09): native Suite 98/98, `bom_m1_m2_gate`, 14a, 15a-15d, `--contracts-only` je Exit 0, kein `--stage12-only`. Linux/WSL2 1.1.4 (2026-12-09, Arbeitsbaum nach `~/repo130`): native Suite 98/98, `bom_m1_m2_gate`, 14a, 15a-15d je Exit 0 (Skript `run130.sh`, Ergebnisse `~/lin130.log`). Offen: Release 1.3.0 nur auf Auftrag, M3/M4/M11 nicht begonnen. Naechster Einstieg: offene PRs/Issues pruefen, dann auf Benutzerauftrag Commit mit `Co-authored-by` fuer Caleb, Release 1.3.0 (Version, README-Statuszeile, Release-Text), PR 3 durch den Benutzer schliessen/kommentieren.

**2026-12-05 BIM/FEM-Gates nachgewiesen:** `stage14a_bim`, `stage15a-d` Exit 0 auf Windows/1.1.4, Linux(WSL2)/26.3.0 und Linux/1.1.4 (Windows/26.3.0 zuvor). README korrigiert (Stufe 15 abgehakt, DE-README BIM/FEM). Linux-Skripte: `~/run_linux_gates.sh <squashfs-root> <label>`, `~/run_linux_smoke.sh`. 12c auf Linux (26.3.0 und 1.1.4) je 3/3 Phasen bestanden (Klon `~/repo121` mit Verlauf, `~/run_linux_12c.sh`). Native Suite auf Linux 95/95 auf 26.3.0 und 1.1.4 (`~/run_linux_native.sh`). Offen: native Linux-Maschine, Flatpak, macOS. Nicht committet/gepusht (Stand: Arbeitsbaum mit README, CHANGELOG, memory, docs/BOM.md, RELEASE_1.2.1).

**2026-12-05 Vorschlag BOM/Properties (nur Doku):** [docs/BOM.md](docs/BOM.md) haelt Matrix M01-M12, Abnahmekriterien M1/M2, Toolset-Entscheidung und offene Entscheidungen E1-E5 fest (Anlass PR 3 von calebcsimmons; Benutzer hat geantwortet, wartet auf Rueckmeldung; sonst Uebernahme mit Erwaehnung des Autors). Nicht aktiviert, kein Code, keine Gates. Ziel 1.3.0 nur auf Auftrag.

**2026-12-05 Release 1.2.1 (Linux nachgewiesen):** Linux/WSL2 `--stage12-only` 50/50 auf FreeCAD 1.1.4 und 26.3.0 (Stand `4982459`; erster 26.3-Lauf A1-Redo-Flake, A1 allein und Wiederholung gruen). Tag `v1.2.1`, Text `docs/RELEASE_1.2.1.md`. Neue Regel in AGENTS.md: offene PRs vor Aenderungen pruefen; PR 3 (calebcsimmons, `add_properties`/BOM, bridge 0.12.0) offen, vorgesehen fuer 1.3.0 nach Ueberarbeitung (kein API-Bump, Tests, Doku). Linux-Startskript `~/run_linux_smoke.sh <squashfs-root> <label> <flag> [port]`, Repo-Kopie `~/repo120`. GitHub-Release v1.2.1 am 2026-12-05 angelegt (3 Assets: Wheel, Sdist, SHA256SUMS.txt, nicht Draft/Prerelease; `v1.2.0` hat kein eigenes Release). Offen: PyPI (Benutzer), 12c/14a/15x auf Linux.

**2026-12-05 Release 1.2.0 (Windows) / W4:** FreeCAD 26.3.0 geprueft, 1.1.4 bleibt Referenz. Nachweise: Host 87/87; `--stage12-only` 50/50 auf 26.3.0 und 1.1.4; native Suite 95/95 auf beiden; auf 26.3.0 `--contracts-only`, `--stage10b-only`, `stage14a_bim`, `stage15a-d` Exit 0. Paket 1.2.0, Tag `v1.2.0`, Text `docs/RELEASE_1.2.0.md`. Offen: Linux-Lauf (WSL, 26.3 und 1.1.4) mit dem 1.2.0-Stand, GitHub-Release-Assets, PyPI (Benutzer). Naechster Einstieg: `~/repo263` synchronisieren, `--stage12-only` auf WSL.

**2026-12-03 Stufe 14e (Kern 14a-14e) geprueft:** Host 84/84, nativ 92/92, contracts-only success (194 Default), stage14a_bim Exit 0 (217), stage12 50/50. 14x (B16-B19) offen/nicht umgesetzt. Naechster Schritt: FEM-Session (Konflikte schema.py TOOLSETS, Bridge-API-Version gemeinsam entscheiden); kein Push/Tag ohne Auftrag.

**2026-12-03 Stage-12 Gesamtlauf Stand a6ba008: 50/50 PASS** (131,5 min, mit beiden Timeout-Overrides 180 s; A1-Ausfall aus Lauf 1 nicht wieder aufgetreten, Ursache ungeklaert). Offen fuer 14e: native Gesamtsuite auf Endstand, `mcp_smoke --contracts-only`, Abhaken der Matrix.

**2026-12-03 Stage-12 Einzelgates 22-25 (Stand 14d):** mesh, legacy, techdraw, core je 2 Durchlaeufe PASS (mesh/core nur mit `FREECAD_MCP_TIMEOUT_SECONDS=180` bzw. neu `FREECAD_MCP_GUI_TIMEOUT_SECONDS=180`; ohne: 30-s-Timeouts auf diesem Rechner). Offen: durchgehender 50/50-Lauf, Gate-8-A1-Redo-Ausfall (nicht reproduziert). Details: CHANGELOG 2026-12-03.

### Stufe 14c-3 (Level-Edit, nicht-konvexe Raeume): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- `edit_element` fuer Level (elevation via Placement z, height); `create_space` nicht-konvex (Solid-Snapshot mit Warnung). Verifiziert: Host 83/83, nativ `test_stage14*` 7/7, MCP-Gate Exit 0.
- Stage-12-Einzelgates (schnelles System, Stand 1bfc289/63c1172): mesh, core, legacy, techdraw alle Exit 0 (techdraw 51.9 min, 2 Laeufe x ~655 Aufrufe; fruehere Timeouts = zu kurzes Hilfsskript-Limit bzw. langsame Umgebung); voller `--stage12-only` (50 Gates) nicht wiederholt.
- Offen: Schedule-Filter/IFC-Spalten, TechDraw-Ansicht aus Schnittebene, Raster-Unterteilungen, Eck-/Wendeltreppen (Arch kann nur gerade/U), CONTRACTS-Zeilen. 14d (IFC) nur auf Auftrag.

### Stufe 14c-2 (B20 Raum, B31 Schedule, B32 Schnittebene, B24 Loeschvorschau): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- Neu in `bim_ops.py`: `create_space`, `create_schedule`, `create_section_plane`; Tools `bim_create_space/_schedule/_section_plane` (213 mit `all,bim`), Batch; `document_ops._deletion_set`: BIM-Container sind keine Abhaengigkeit, generierte Wandbasis geht mit der Wand.
- Verifiziert (FreeCAD 1.1.4, eigene GUIs): Host 83/83, native Suite 91/91 (63 s), MCP-Gate `stage14a_bim.py` Exit 0. Messwerte: Raum 5800x3800 = 22.04 m^2; Schedule 4 Waende V 11.2 m^3, L 20 m, A 56 m^2; Schnitt yz: 2 Waende je 200 breit.
- Die native Suite lief jetzt wieder schnell (63 s statt 804 s): die frueheren Verlangsamungen/Timeouts waren offenbar umgebungsbedingt; Stage-12-Gates auf diesem Stand noch nicht neu gelaufen.
- Offen: Raeume nur konvexe Wandringe; TechDraw-Ansicht aus Schnittebene; Schedule-Filter. 14d (IFC) nur auf Auftrag.

### Stufe 14b-3 (Rest 14b: Dach je Kante, U-Treppe, Achssystem, Raster): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- `create_roof(..., edges=...)`, `create_stairs(flight, landing)`, `create_axis_system`, `create_grid`; Tools `bim_create_axis_system`, `bim_create_grid` (210 mit `all,bim`). Signatur `create_roof`: `thickness` vor `angle` (Migration, siehe CHANGELOG).
- Verifiziert: Host 83/83, nativ `test_stage14b*` 3 Tests, MCP-Gate Exit 0. Volle native Suite / Stage-12 nicht neu gelaufen.
- Offen in 14b: Eckpodest-/Wendeltreppen, Raster-Unterteilungen. Naechster Einstieg: 14c-2 (B20 Raum, B31 Schedule, B32 Schnittebene, B24).

### Stufe 14c-1 (B11 Bearbeiten, B22 IFC, B21 Material, B30 Mengen): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- Neu in `bim_ops.py`: `edit_element`, `set_ifc`, `set_material`, `quantities`; Tools `bim_edit_element/_set_ifc/_set_material/_quantities` (208 mit `all,bim`), Batch fuer die drei schreibenden; `options.bim.stage` "14c-1".
- Verifiziert (FreeCAD 1.1.4, eigene GUIs): Host 83/83, nativ `test_stage14*` 5/5, MCP-Gate Exit 0. Messwerte: Wand 6000x200: h 2800->3000 V 3.36e9->3.6e9; Mehrschicht (150+50 = 200) 2 Solids, V unveraendert; Mengensumme = Summe der Einzelvolumina.
- Offen (14c-2): B20 Raum (Probe: `makeSpace` aus Rechteck-Face mit Placement lieferte Flaeche 0 -> Randbedingungen klaeren), B31 Schedule, B32 Schnittebene, B24 Loeschvorschau; Level-Edit; Volle native Suite/Stage-12 auf diesem Stand nicht neu gelaufen.

### Stufe 14b-2 (B14 Dach, B15 Treppe, B03 Achsen): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- Neu in `bim_ops.py`: `create_roof`, `create_stairs`, `create_axes` (+ `_kind` "axis"), Tools `bim_create_roof/_stairs/_axes`, Batchschritte, `options.bim.stage` "14b-2". 204 Tools mit `all,bim`.
- Verifiziert (FreeCAD 1.1.4, eigene GUIs): Host 83/83, nativ `test_stage14*` 4/4, MCP-Gate `stage14a_bim.py` Exit 0. Messwerte: Dach 6000x4000, 30 Grad, run 2000 -> Rise 1154.7, Hoehe = Rise + 200/cos30; Treppe 4000x1000x3000/17 -> Steighoehe 176.47, Auftritt 250; Achsen 0/3000/6000/9000.
- Nicht neu gelaufen: volle native Suite und Stage-12-Gates auf diesem Stand. Offen: Achssystem/Raster, Dach je Kante, Podest-/Wendeltreppen; 14c nur auf Auftrag.

### Stufe 14b-1 (B13 Struktur-Elemente, B12 Fenster/Tueren, B23 Hosting): umgesetzt und geprueft 2026-12-03 (nicht gepusht)
- Stand: im Worktree (`bim_ops.py`, `batch.py`, `operations.py`, `server.py`, Tests); `options.bim.stage` = "14b-1".
- Neue Tools: `bim_create_structure_element` (column/beam/slab), `bim_create_opening` (native Fenster-/Tuer-Presets in geraden Wandsegmenten), `bim_set_hosting`; auch als Batchschritte (`host`/`level` als `$ref`). 201 Tools mit `all,bim`, 194 Default.
- Verifiziert im Worktree (FreeCAD 1.1.4, eigene GUIs, Benutzer-GUI unberuehrt): Host 82/82, native Suite 87/87 (804 s), MCP-Gate `stage14a_bim.py` Exit 0 (194 Default / 201 mit `all,bim`). Messwerte: Fenster 1000x1200 in t=200 -> Void 2.4e8; Tuer 900x2100 -> 3.78e8 (unabhaengig von Left/Center/Right, Diagonale, z-Versatz); Saeule 300x300x3000 2.7e8; Platte 6000x4000x300 7.2e9. Befunde: Arch-Strukturbox je nach IfcType verankert (Saeule/Platte XY-zentriert ab z; Balken ab x=0, y/z zentriert); Fenster ausserhalb der Wand schneidet nichts (Fehler muss vorher geprueft werden); Fensterueberstand schneidet nur teilweise -> Bereichspruefung.
- Stage-12-Teilgates 2026-12-03: legacy bestanden; mesh/core Transport-Timeouts (core identisch auf main 7277d21 -> nicht BIM), techdraw lief ins 1500-s-Limit; Ursache der Verlangsamung offen (native Suite 804 s statt ~150 s).
- Offen in 14b: B14 Dach, B15 Treppe, B03 Achsen (14b-2); Docs CONTRACTS/README.

### Stufe 14a BIM umgesetzt (2026-12-02, ungetaggt, nicht committet)

- Geaendert/neu: `freecad_addon/freecad_ai_bridge/bim_ops.py` (neu), `security.py` (ALLOWED_MODULES), `gui_executor.py` (bim_ops: mutiert ausser `inspect`, explizites Dokument, `_active`), `operations.py` (`options.bim`), `src/freecad_mcp/schema.py` (`OPT_IN_TOOLSETS`, `DEFAULT_TOOLSETS`, generisch fuer spaeter `fem`), `server.py` (3 `bim_`-Tools, `host_toolsets` in `get_capabilities`), `tests/test_tool_contracts.py`, `tests/freecad_integration.py` (+`test_stage14a_bim_native`), `tests/stage14a_bim.py` (neu, MCP-Gate), docs/BIM.md/CHANGELOG.
- Verifiziert: Host 80/80; native Suite (FreeCAD 1.1.4, eigene GUI) 85/85; `tests/stage14a_bim.py` Exit 0 (Port 9987, 194 Default / 197 mit `all,bim`, Arch verfuegbar, IfcOpenShell 0.8.4, 39 make*). Benutzer-GUI nicht beruehrt.
- Entscheidungen/Befunde: Bridge-API 0.11.0 unveraendert (nur additive Operationen; Bump gemeinsam mit FEM-Session entscheiden). Level traegt Elevation, verschiebt Mitglieder nicht (Koordinaten global). Left/Right-Ausrichtung gemessen: Left einer +X-Basis -> y in [-t,0].
- **Rest 14a (2026-12-02):** B02 `bim_set_containment` und BIM-Batchschritte (`bim_create_structure/wall/set_containment`, `$ref` fuer parent/container/spec.level/spec.base.name) umgesetzt; Host 82/82, nativ 2/2 (`test_stage14a*`), MCP-Gate `tests/stage14a_bim.py` bestanden (198 Tools mit `all,bim`). `--stage12-only` auf diesem Stand: Lauf gestartet, Ergebnis siehe unten/CHANGELOG (nur eintragen, wenn Exit 0 verifiziert).
- Offen: `mcp_smoke --contracts-only` nicht neu gelaufen; Doku-Zeilen in CONTRACTS/COVERAGE/README fuer bim nicht ergaenzt; Merge-Konflikte mit FEM-Session in `schema.py` (TOOLSETS-Zeilen) erwartbar.
- Naechster Einstieg: Rest 14a (B02, Batch-Rollback, Docs, `--stage12-only`), danach 14b (Oeffnungen, Platten, Dach, Treppe) nur auf Auftrag.

### Stufe 15a FEM: Vertrag und Laufzeitprobe (2026-12-02, teilweise; 15b-15e nicht begonnen)

- Benutzer hat FEM aktiviert (Entscheidungen: opt-in Toolset `fem`, nur Gmsh, kein Netgen, nur linear-statisch/CalculiX). Vertrag: [docs/FEM.md](docs/FEM.md) (Matrix M01-M42, FA1-FA3, F1-F4 offen).
- Neu: `freecad_addon/freecad_ai_bridge/fem_ops.py` (`_probe_runtime`, privat, lazy `import Fem`; meldet FEM-Modul, ccx/gmsh Pfad+Version, Probleme), eingebunden als `get_capabilities()["fem_runtime"]`. Keine `fem_`-Tools, Toolzahl unveraendert. Neues natives Gate `tests/fem_native_feasibility.py`.
- Befund: `ConstraintForce.Force` ohne Einheit wird als mN gelesen (1000-fach zu klein) -> immer Quantity `"1000 N"`; ccx liefert Exit 0 auch bei `*ERROR`.
- Verifiziert (FreeCAD 1.1.4, ccx 2.22, gmsh 4.15.0): `freecadcmd tests/fem_native_feasibility.py` -> `FEM15A_PASS`, 25 237 Tet10, Verschiebung 0.19113 mm vs. analytisch 0.19048 mm (0.34 %). Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"` mit `PYTHONPATH=src;freecad_addon`: 78/78. `get_capabilities` headless: `fem_runtime.usable=true`.
- Behoben waehrend 15a: `test_tool_contracts` (oeffentliche Funktion in `*_ops` ohne Tool) und `test_gui_executor` (Stub ohne `getHomePath`) -> Probe privat und fehlertolerant.
- **15a abgenommen (2026-12-03, Stand main `ba6341d`, BIM-Kern gemergt):** Host 84/84; natives Gate `FEM15A_PASS` (0.19113 vs. 0.19048 mm, 0.34 %); neues MCP-Live-Gate `.venv\Scripts\python.exe -B tests\stage15a_fem_runtime.py` (eigene isolierte GUI Port 9989, `raw_python_enabled=false`, Timeouts 180 s) Exit 0: Default 194 Tools ohne `fem_`-Tool, `get_capabilities.fem_runtime` usable, ccx 2.22, gmsh 4.15.0, keine Probleme. Benutzerinstallation des Addons nicht aktualisiert, Benutzer-GUI nicht angefasst.
- Nicht separat auf `ba6341d` gelaufen: `--stage12-only` (50/50 liegt auf BIM-Stand `a6ba008`, der den 15a-Code per Merge enthaelt; siehe CHANGELOG 2026-12-03).
- Abhaengigkeit: opt-in-Toolset-Mechanik aus 14a (`OPT_IN_TOOLSETS` in `schema.py`) ist in `main`; 15b nutzt sie wieder. F4 (Merge-Reihenfolge) ist damit erledigt.
- Naechster Einstieg: F1-F3 klaeren, dann 15b (`fem_create_analysis`, Material, Constraints) nur auf Auftrag.

### Stufe 15d/15e FEM: Check, Solver-Job, Ergebnisse (2026-12-04, umgesetzt und geprueft; Stage-12-Gesamtlauf 50/50 bestanden)

- Neu (opt-in `fem`, jetzt 12 Tools; `all,fem` 206, `all,bim,fem` 229, Default 194): `fem_check`, `fem_solve`, `fem_solve_status`, `fem_cancel_solve`, `fem_get_results`. Probe meldet Stage `15e`.
- Entwurf: eigene Job-Verwaltung in `fem_ops` (`_SOLVES`, prozesslokal) statt `start_batch_job`/`get_job`: ccx laeuft per `Popen` im privaten `fcfem15d_*`-Temp-Verzeichnis (Log in Datei), Watchdog-`Timer` 600 s, Ergebnis wird beim Abfragen einmalig ausgewertet (`*ERROR`, Exit-Code, `.frd`), dann `FemToolsCcx.purge_results` + `load_results_ccxfrd` in eigener Transaktion; Reaktionskraefte aus `.dat` (`total force ... for set FIXED`) und Eingabe-Signatur in der Result-Property `McpSolveInfo` (Signatur ohne Dokumentnamen, sonst `stale` nach Save As). Executor: diese Funktionen sind nicht-mutierend (keine Transaktion/Recompute), die Ergebnisuebernahme transagiert selbst.
- Befunde: ccx 2.22 loest den Kragbalken (25 mm, Tet10) in ca. 1 s; 10-mm-Netz so lang, dass Abbruch sicher greift. Fehlerpfad `solver_failed` wird nativ mit `ping.exe -i name` als Pseudo-ccx getestet (Windows). Grobes Netz (50 mm) lag zufaellig naeher an der Analytik als 25 mm (0.09 % gegen 0.26 %): M42 daher ohne Monotoniezusage. Job-IDs muessen UUID4-Muster haben (Schema `JobId`). Verwaiste ccx-Prozesse nach GUI-Absturz werden nicht aufgeraeumt.
- Tests: Host 87/87; native Suite in eigener GUI 95/95; `tests/stage15d_fem_solve.py` Exit 0 (FA1 0.19097 mm vs 0.19048 mm, 0.26 %); Gates 15a/15b/15c und `mcp_smoke --contracts-only` Exit 0.
- Nachtrag 2026-12-04: FA3 (Flansch aus PartDesign, Rand fest, 1000 N axial auf Bohrung) im Gate `stage15d_fem_solve.py` bestanden (Reaktionssumme 998.06 N axial, quer < 1e-10 N); `atexit`-Cleanup laufender ccx-Prozesse (`_cleanup_solves`, mit `wait`, sonst blieb das Verzeichnis unter Windows gesperrt), nativ getestet; Gate und native 15d-Test nach den Aenderungen erneut Exit 0 / ok (volle native Suite zuletzt vor dem Nachtrag 95/95).
- **Stage-12-Gesamtlauf auf dem 15e-Stand (2026-12-04, FreeCAD 1.1.4, eigene GUI Port 9993, Timeouts 180 s, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`, Default-Toolset 194 Tools): 50/50 bestanden, Exit 0, Summe der Gate-Zeiten 6576 s (`%TEMP%/freecad-stage12-mcp-i2x08kdg/report.json`).** Vorlaeufe: Lauf 1 (Port 9993) fiel sporadisch bei Gate 23 `stage12b_legacy` aus (`aspect after set_view front`, 6.38 gegen 5.67, Toleranz 0.7); `--stage12b-legacy-only` bestand danach zweimal. Lauf 2 wurde bei Gate 19 abgebrochen: **Ursache der extremen Laufzeit war die gesperrte Windows-Sitzung (`LogonUI` aktiv)** - der GUI-Thread blockierte dann ca. 5 s pro Stillstand (Messung mit Trace/Watchdog: A1 allein 238 s gesperrt gegen 31 s entsperrt, 0 Stillstaende). CPU/RAM/Netz/Dateisystem unauffaellig. Der A1-Redo-Flake aus dem 15b-Lauf trat nicht auf (A1 in beiden Durchlaeufen bestanden), ist aber nicht erklaert. Hinweis fuer kuenftige Gesamtlaeufe: Rechner entsperrt lassen und Bildschirm nicht sperren; der Lauf dauerte ca. 1 h 50 min.
- Offen: M41 bewusst nicht umgesetzt; F1 endgueltig: `fem` bleibt dauerhaft opt-in (Benutzer, 2026-12-04). 15d/15e committet (af38f8c), Nachtrag nicht committet, nichts gepusht.
- Naechster Einstieg: keine offene FEM-Entscheidung (F1 entschieden); A1-Redo-Flake nur bei erneutem Auftreten analysieren.

### Stufe 15c FEM: Gmsh-Netz (2026-12-03, umgesetzt und geprueft; kein Stage-12-Lauf auf diesem Stand)

- Neu (opt-in `fem`, jetzt 7 Tools; `all,fem` 201, `all,bim,fem` 224, Default 194): `fem_create_mesh` (Gmsh-Tetraeder, `1st`/`2nd`, eine Netz je Analyse, erneuter Aufruf aktualisiert) und `fem_mesh_info` (Knoten, Elemente, Volumen gegen Formvolumen, Kantenverhaeltnis max/mittel, gesampelt ab 100 000 Elementen); `fem_inspect` meldet `mesh`.
- Umsetzung: `GmshTools` wird nur zur Geo-Erzeugung genutzt (`update_mesh_data`, `get_tmp_file_paths(param_working_dir)`, `write_gmsh_input_files`); Gmsh selbst laeuft ueber `subprocess.run` mit Timeout 600 s in privatem `fcfem15c_*`-Temp-Verzeichnis (danach entfernt, F3), Binary aus `_find_gmsh()`. Vorab-Schaetzung `V/(0.1179 h^3)` > 500 000 -> `limit_exceeded` (Schaetzung ist ~1,7x konservativ), danach Pruefung der tatsaechlichen Zahl. Fehler: `timeout`, `operation_failed`, `mesh_missing`, `invalid_reference` (FEM-Objekt/ohne Solid), `geometry_not_ready`. Warnung, wenn Constraints andere Objekte referenzieren als die vernetzte Form.
- Befunde: Netzobjekt hat TypeId `Fem::FemMeshShapeBaseObjectPython`, Erkennung ueber Proxy-Typ `Fem::FemMeshGmsh`; der Aufruf blockiert den GUI-Thread (Gmsh ist synchron) und kann bei feinen Netzen das GUI-Wartelimit (30 s, `FREECAD_MCP_GUI_TIMEOUT_SECONDS`) reissen; Netz ueberlebt Recompute, Undo/Redo und Speichern/Reopen.
- Tests: Host 87/87; native Suite in eigener GUI 94/94 (`test_stage15c_fem_mesh_native`); `tests/stage15c_fem_mesh.py` Exit 0 (Port 9991, 25 mm 2nd: Volumenabweichung < 1e-4, Seitenverhaeltnis max 2,84; 15 mm 1st: 15 035 Elemente / 3 717 Knoten); `stage15a`/`stage15b`-Gates und `mcp_smoke --contracts-only` Exit 0.
- Offen: Stage-12-Gesamtlauf gruen (A1-Redo-Flake, siehe 15b); 15d (`fem_check`, `fem_solve` als Job mit `get_job`/`cancel_job`, ccx-Fehlerauswertung), 15e (Ergebnisse, FA1-FA3) nicht begonnen. Nichts gepusht, 15c nicht committet.
- Naechster Einstieg: 15d nur auf Auftrag.

### Stufe 15b FEM: Analyse, Material, Constraints (2026-12-03, umgesetzt und geprueft; Stage-12-Gesamtlauf siehe unten)

- Benutzerentscheidungen: F1 opt-in bleibt bis nach 15e; F2 Netz <= 500 000 Elemente, Job-Timeout 600 s (wirksam ab 15c/15d); F3 Ergebnisdateien nur Temp. Lokales `main` auf `origin/main` (`ba6341d`, BIM gemergt) vorgespult; 15a lag schon darin.
- Neu: 5 Tools im opt-in Toolset `fem` (`OPT_IN_TOOLSETS = ("bim", "fem")`): `fem_create_analysis`, `fem_set_material`, `fem_add_constraint` (fixed/force/pressure/gravity), `fem_edit_constraint`, `fem_inspect`; Addon `fem_ops.py` (`create_analysis`, `set_material`, `add_constraint`, `edit_constraint`, `inspect_analysis`); `security.py`/`gui_executor.py` kennen `fem_ops` (mutiert ausser `inspect_analysis`, explizite Dokumentreferenz, `analysis_name` wird geprueft); `document_ops._is_bim_container_of` behandelt `Fem::FemAnalysis` wie BIM-Container (Constraint loeschen zieht die Analyse nicht mit). `get_capabilities.fem_runtime`: Stage 15b, `operations`. Default 194, `all,fem` 199, `all,bim,fem` 222; keine Batch-Schritte; `bridge_api_version` bleibt 0.11.0 (additiv).
- Befunde: Selbstgewicht ist `Fem::ConstraintPython` (Proxy `Fem::ConstraintSelfWeight`), Eigenschaft `GravityAcceleration`; `Material.getValueAs` liefert Quantity (7850.000000000001 -> auf 9 signifikante Stellen gerundet); Schema-Ebene lehnt `preset="copper"`, nu >= 0.5, E <= 0, `force_n` als String/0/bool schon als Protokollfehler ab.
- Tests: Host `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"` mit `PYTHONPATH=src;freecad_addon` 87/87 (+Toolset-/Vertragstests `test_fem_*`); native Suite in isolierter GUI (`start_bridge.FCMacro`, Port 9992, eigene PID beendet) 93/93 inkl. `test_stage15b_fem_analysis_setup_native`; MCP-Gate `.venv\Scripts\python.exe -B tests\stage15b_fem_setup.py` (Port 9990, Timeouts 180 s) Exit 0 (194/199/222); `stage15a_fem_runtime.py` Exit 0; `mcp_smoke --contracts-only` Exit 0. Headless `freecadcmd` reicht fuer die volle native Suite nicht (29 GUI-abhaengige Fehler), nur fuer `test_stage15b*`.
- **Stage-12-Gesamtlauf auf 15b-Stand `42d1510`-Vorstufe (2026-12-03, eigene GUI Port 9994, Timeouts 180 s): NICHT bestanden.** Durchlauf 1 alle 25 Gates ok; Durchlauf 2: Gates 26-32 ok, **Gate 33 (A1) ausgefallen: `Redo must restore the complete post-edit state`** (`mcp_smoke.py:1053`, Report `%TEMP%/freecad-stage12-mcp-wy9337sk/report.json`), Gates 34-50 nicht gelaufen. A1 allein (`--stage8-a1-only`) besteht (Exit 0). Derselbe Fehler trat schon einmal im BIM-Lauf (vor 15b) auf, zwei weitere Gesamtlaeufe (BIM) bestanden 50/50: sporadisch, Ursache ungeklaert, nicht auf 15b zurueckfuehrbar (A1 beruehrt kein FEM), aber auch nicht ausgeschlossen. Hinweis: gemeinsamer Code (`gui_executor`, `document_ops._is_bim_container_of`) wurde in 15b minimal angefasst.
- Offen: Stage-12-Gesamtlauf gruen (A1-Redo-Flake untersuchen); 15c Gmsh-Netz, 15d Solver-Job, 15e Ergebnisse/FA1-FA3 nicht begonnen; M20-M42 `fehlt`. Nichts committet/gepusht.
- Naechster Einstieg: Ergebnis des Stage-12-Laufs eintragen und committen (auf Auftrag); 15c (`fem_create_mesh`, `fem_mesh_info`, Netzlimit 500 000) nur auf Auftrag.

### Stufe 14 BIM aktiviert: Matrix angelegt (2026-12-02, nur Doku, nichts implementiert)

- Benutzer hat Stufe 14 gestartet (Anlass: Vergleich mit Open-Source-FreeCAD-MCPs; BIM dort nur duenn, 9-36 Erzeugungstools ohne Abnahme/Bearbeitung). Ergebnis: [docs/BIM.md](docs/BIM.md) (Matrix B01-B43, BA1-BA3, Kriterien, E1-E4). Keine Code-/Toolaenderung (194 Tools), keine Gates gelaufen, Benutzer-GUI nicht beruehrt.
- Ist-Probe (headless `freecadcmd` 1.1.4, getrennter Prozess): Arch 38 make*-Funktionen, IfcOpenShell 0.8.4, Wand V=2.24e9 exakt, IFC4-Export ok, **Legacy-IFC-Import defekt (USE_BREP_DATA)**, NativeIFC-Import ungeprueft. Probe-Skripte nur im Session-Scratchpad.
- Wichtig: `FREECAD_MCP_TOOLSETS` Default ist "alle"; neues Toolset `bim` wuerde den Default vergroessern -> Entscheidung E1 (Vorschlag: opt-in, nicht im Default).
- **Entscheidung 2026-12-02:** E1 bestaetigt (`bim` opt-in, nicht im Default). Arbeitsweise: jede Stufe/Teilstufe nach Abnahme bei Bedarf in einem neuen Chat. 14a (zuerst E1-Mechanik in `schema.py` + Tests) startet in einem neuen Chat. Parallel prueft der Benutzer in einem zweiten Chat, ob FEM als opt-in Toolset integrierbar ist (FEM bleibt laut AGENTS bis dahin ausgeschlossen); Toolset-Mechanik fuer opt-in Sets danach abgleichen. **E2 (Kernumfang), E3 (NativeIFC-Spike in 14d, Rueckfall nur Export + lesende Inspektion) und E4 (IFC4) am 2026-12-02 bestaetigt; E1-E4 komplett.**
- Naechster Einstieg: 14a (`bim_ops.py` lazy `import Arch`, B01 Struktur, B04 Inspect, B10 Wand) mit Hosttests, Live-Test auf eigener GUI, Gate vor 14b.

### Release 1.1.2 vorbereitet (2026-11-22, ungetaggt, nicht hochgeladen)

- Paket 1.1.2 (nur Version/README/Tests; Server- und Addon-Code unveraendert). Wheel/Sdist/`SHA256SUMS.txt` in `%TEMP%/w7dist` (twine PASSED), Release-Text `docs/RELEASE_1.1.2.md`. Details: CHANGELOG 2026-11-22.
- Nachweise: Linux (WSL2) `--stage12-only` 50/50, 12c 3/3, 10a-render, Xvfb-Headless 7 Gates; Windows `--stage12-only` 50/50 (104 min) und 12c 3/3 mit den geaenderten Tests. Linux nur unter WSL2 getestet.
- Offen/Naechster Einstieg: auf Benutzerauftrag committen, `v1.1.2` taggen/pushen, GitHub-Release mit 3 Assets, PyPI-Upload (Benutzer); native Linux-Maschine, Flatpak, macOS nicht geprueft; W4 (FreeCAD 26.3 final), Stufen 13/14 nur auf Auftrag. Aufraeumen: WSL-GUI/Xvfb (`~/fc`, `~/xvfb`, Port 9875, Display :99) ggf. beenden.

### Abhaengigkeits-Audit + Lockfile (2026-11-21, verifiziert)

- `pip-audit`: 9 verwundbare transitive Pakete in der `.venv`, aktualisiert; danach keine bekannten Schwachstellen, Host-Tests 76/76 (tool_contracts 34, batch 8, cli 10, connection 12, gui_executor 12). MCP-Gates danach auf eigener GUI (1.1.4, Port 9981): contracts, 3, 4a, 5, 6, 7 und `--stage12-security-only` je Exit 0 (Report `freecad-stage12-mcp-n0b4y6we`). Vollstaendiges `--stage12-only` bewusst nicht wiederholt.
- `requirements.lock` (uv, universal, Hashes) neu; `pyproject.toml` weiter nur `mcp[cli]>=2.3.0,<3` (Mindestversionen der transitiven Pakete bewusst nicht eingetragen). `httpx2`/`httpcore2` = legitime mcp-2.x-Abhaengigkeit (pydantic/httpx2).
- Naechster Einstieg: nur bei Bedarf vollstaendiges `--stage12-only` mit den neuen Paketen (vor naechstem Release).

### Linux-Lauf (2026-11-20, WSL2 Ubuntu-24.04, FreeCAD 1.1.4 AppImage; Teilnachweis)

- WSL lief nach Neustart (VM-Plattform aktiv). FreeCAD-AppImage in `~/fc/squashfs-root` (`AppRun` startet GUI via WSLg, `usr/bin/freecadcmd` headless), venv `~/venv`, Repo-Kopie `~/repo` (nicht mit Windows-Arbeitsbaum synchron). GUI-Instanz ggf. noch aktiv (Port 9875).
- **Stand 2026-11-21: Linux `--stage12-only` 50/50 bestanden** (1 h 02 min, Exit 0, 194 Tools, raw_python=false, FreeCAD 1.1.4 AppImage, mcp 2.3.0, Report `/tmp/freecad-stage12-mcp-rv6m1w5g/report.json` in WSL, SHA-256 ae8f51209f3d9c40). Details: CHANGELOG 2026-11-21 Linux.
- Test-Aenderungen in `tests/mcp_smoke.py` (Stage 3 portabel bereits in f3d7fd1, Assembly-Test im Linux-Commit): Stage-3-Schreibfehlerpruefung portabel (POSIX chmod); Assembly-Test bei `offset2_rotation=[90,0,0]` akzeptiert beide gueltigen Solver-Zweige (+-90 deg Tie, Windows +, Linux -; Ursache isoliert, Windows-Gate danach Exit 0). Kein Bridge-Code geaendert.
- Offen: einmaliger, nicht reproduzierbarer `transaction_conflict` (Gate 41 eines frueheren Laufs; vermutlich GUI-Eingriff, unbewiesen). Inzwischen erledigt (2026-11-22): 12c, `--stage10a-render`, Xvfb-Headless, README-Linux-Abschnitt, Windows-Vollauf 50/50. Flatpak/macOS bewusst ausgenommen.

### Linux-Machbarkeit (2026-11-20, lokal committet, nicht gepusht)

- Statische Analyse + Recherche; **kein Linux-Lauf** (WSL2: Hyper-V fehlt, Docker aus). `cli.default_mod_dir` hat Linux/macOS-Kandidaten nur bei genau einem existierenden `FreeCAD/v1-1`-Ordner (sonst `--target`); Pfade aus FreeCAD-Quelltext abgeleitet, unverifiziert. Host 76/76 OK.
- Naechster Einstieg: echter Linux-Test (Maschine/VM mit FreeCAD 1.1.x AppImage/Flatpak + Xvfb): `getUserAppDataDir()` pruefen, Addon laden, `doctor`, `--stage12-only` (Tests Windows-Pfade in `mcp_smoke.py`/`stage12c_operations.py` anpassen). Bericht: Notizordner `linux-machbarkeit.md`.

### Release v1.1.1 (2026-11-20, getaggt und gepusht)

- v1.1.0 (Tag auf 09f2b13) blieb unveraendert; v1.1.1 = + `docs/media/flange-shaft.gif` (README EN/DE) + `readme` in `pyproject.toml`. Sdist/Wheel in `%TEMP%/w6dist2/dist` (twine check PASSED), nicht im Repo. PyPI-Upload offen (Benutzer).

### W6 Einzeiler-Installation + README-GIFs (2026-11-20, lokal committet, nicht gepusht/getaggt)

- Status: W6 umgesetzt und geprueft (Details: CHANGELOG 2026-11-20 W6). Paket 1.1.0, Bridge-API 0.11.0. Keine Aenderung an der Benutzer-FreeCAD-Installation/-Sitzung.
- Neu: `src/freecad_mcp/cli.py` (`freecad-mcp`: serve/install-addon/doctor/print-config), Addon im Wheel unter `freecad_mcp/_addon`, `tests/test_cli.py`, `docs/media/*.gif` + `docs/media/README.md`.
- Nachweise: siehe CHANGELOG (Host 8+34+8+12+12 OK; TEMP-Wheel/venv; doctor gegen eigene GUI Port 9951, beendet per PID). GIF-Rohdaten/Treiber nur in TEMP (`%TEMP%/w6gif`, Treiber im Session-Scratchpad, nicht im Repo).
- Offen: PyPI-Upload/Tag v1.1.0 durch den Benutzer; `.venv` ist Editable-Install mit alter Metadaten-Version (1.0.0 bis Neuinstallation); `stage12c_operations.py --phase install` unter mcp 2.x nicht lauffaehig
  (Alt-Host fastmcp, vor W3 gruen) - bei Bedarf Alt-Referenz auf mcp<2 venv umstellen; Linux/macOS-Pfad ungeprueft; W4 (26.3), 13/14 weiter offen.

### W3/W5 Fortschritt, W4 offen (2026-11-19, committet als bd07242)

- W3 bestanden: mcp 2.3.0 (TEMP-venv `%TEMP%/w3venv`, zusaetzlich `pymupdf==1.28.2`), Aenderungen `schema.py`, `server.py`, `pyproject.toml`, Tests (snake_case). Host 68/68,
  194 Schemas identisch zu 1.30.0, `--stage12-only` 50/50 (`%TEMP%/freecad-stage12-mcp-g6tm51bi/report.json`, SHA-256 80fc70a893dd345e, Port 9998, 3 h 03 min).
  Befunde: Worker-Threads (Lock), versteckte Ausnahmetexte (`ToolError`), Gate 23 einmal knapp ausserhalb Toleranz (Neulauf gruen).
- W5 umgesetzt (Benutzerentscheidung: opt-in Env-Variable): `FREECAD_MCP_TOOLSETS`, Default unveraendert. W4 offen: nur 26.3rc2 (2026-10-18) verfuegbar.
- Erledigt (geprueft 2026-11-19): `.venv` laeuft auf mcp 2.3.0; Commit `bd07242`, Arbeitsbaum clean. Einziger offener W-Punkt: W4 (26.3 final abwarten).

### 12d Fortschritt (2026-11-19, Basis e324de4 + ungecommittete Aenderungen)

- Status: 12d **nicht** abgeschlossen, keine Benutzerfreigabe, Stufe 12 nicht abgeschlossen.
- Neu: `full_state`/`state_diff` in `tests/mcp_smoke.py` (objects, list_objects ohne BBox, alle Properties inkl. Placement, `measure`-Kennwerte, `sketch_info`-Solverstatus);
  A1 (Undo/Redo A1 80->100), A2 (Undo/Redo Tabellenwert 50 mm) und A3 (Undo/Redo Gap 45) vergleichen den Vollzustand je Schritt. Befund: list_objects-BBox gekruemmter
  Formen driftet nach Undo (z 29,94 vs 30) und ist daher ausgenommen; exakte Boxen kommen aus `measure`.
  K3: `check_stage12_security` +7 RPC-Negativziele (`_bridge_install_identity`, `os.environ`, `os.getenv`, `sys.path`, ...) und Stabilitaetspruefung `bridge_install`.
  B7: `server._call` haengt bei `rpc_not_allowed` einen Hinweis auf zu altes Addon an (Code unveraendert); Hosttest +1 (66/66).
  K6: README-Schritte 1-3 auf frischer Kopie ausgefuehrt (xcopy, `python -m venv`, `pip install -e .`, Client mit README-Konfiguration, `connect` auf eigene GUI):
  194 Tools, Bridge 0.11.0, `compatibility=match`, Addon aus Kopie geladen. Schritt 4 (VS Code) nicht geprueft.
- Tests (eigene GUIs, Raw-Python=0): `--stage8-a1/a3-only` und `--stage12-security-only` je Exit 0; `--stage8-a2-only` Exit 0 (nach Korrektur der Snapshot-Position);
  **`--stage12-only` auf Endstand: 50/50 PASS, Exit 0**, ca. 4 h (00:37-04:37), Report `%TEMP%/freecad-stage12-mcp-ct4n4lv3/report.json` (SHA-256 c3b74960aec1df31);
  `stage12c_operations.py --phase all` Exit 0 (`%TEMP%/freecad-12c-cj87mc5t/report.json`); Host 66/66. Native Suite nicht neu gelaufen (Addon-Code unveraendert).
- `set_color`-Befund geklaert (2026-11-19): Ursache war ein ungeprueftes `ViewObject.ShapeColor` in `view_ops.set_color`/`set_transparency`; `App::Link` hat keine
  `ShapeColor` (Transparency geht), Spreadsheet hat keins von beiden. Neu: `_require_view_property` (hasattr; PropertiesList taugt nicht, ShapeColor fehlt dort in 1.1.4)
  -> `ValueError` mit Hinweis, an der Quelle zu setzen; Erfolgsfaelle unveraendert. Geprueft per Roh-GUI-Snippet (Link/Sheet/Box, eigene GUI Port 9995): Link set_color,
  Sheet beide -> ValueError, Box/Link-Transparency OK; Host 66/66; `--stage12b-legacy-only` und `--stage12b-mesh-only` je 2x PASS (Port 9996). Nativer Test (+Faelle in
  `test_stage4b_measurements_and_view`) als Unittest **nicht** gelaufen (Einzelaufruf per execute lief in 30-s-Limit); native Suite nicht neu gelaufen.
- Endnachweis (2026-11-19, Stand 3976c82): native Suite **84/84** (`%TEMP%/freecad-w18-native/native.json`, SHA-256 4c25619c9d368a44, inkl. neuer `set_color`-Faelle); `--stage12-only`
  **50/50 PASS, Exit 0, success=true, 194 Tools**, 4 h 55 min (08:39-13:34, eigene GUI Port 9998, Raw-Python=0), Report `%TEMP%/freecad-stage12-mcp-ilxjb3z7/report.json` (SHA-256 485387ea0aa6a150).
- **Freigabe Stufe 12 (Benutzerentscheidung 2026-11-19): erteilt**, nachdem der Endlauf sauber war. Als abgeschlossen akzeptiert (Benutzer): README-Schritt 4 (VS Code) nur als Konfiguration geprueft,
  README-Notiz "GUIs verschwanden" nicht reproduzierbar, nur-nativ pruefbare Restgrenzen (`brep_invalid`, Frenet auf verdrilltem 3D-Spline, Per-Face-/Link-Override-Farben).
  Stufe 12 damit **abgeschlossen**; 12d, W3-W5, 13/14 weiter nur auf Auftrag. Commit + Tag `stage12-freigabe-2026-11-19`, kein Push.

### Nacharbeiten nach 12c: Laufzeit, Joint-Migration, 12d-Audit (2026-11-18, Ergebnisse verifiziert)

- Status: Basis HEAD ec54267, **nichts committet**. 12d nicht abgeschlossen, Stufe 12 **nicht** abgeschlossen, keine Freigabe.
- Punkt 1 Langsamkeit: Ursache nicht dauerhaft. Auf frischer eigener GUI (Port 9981, ruhige Maschine, CPU ~9 %, AC) laeuft
  `--stage12b-core-only` 2x PASS in 136 s (ca. 10 Aufrufe/s; 100-Schritt-Batch einzeln 3 s) - der `execution_timeout` (30 s) war
  lastabhaengig (frueher ca. 0,9 Aufrufe/s), nicht reproduzierbar. Gate/Produktvertrag nicht geaendert. Hinweis: zwei parallel gestartete
  Gesamtlaeufe auf derselben GUI verfaelschen Ergebnisse (ein doppelt gestarteter Lauf wurde gezielt per PID beendet, GUI neu).
  `--stage12-only` (frische GUI 9981, Addon-Kopie VOR der Migration, Basis ec54267): **50/50 PASS, Exit 0**, Report
  `%TEMP%/freecad-stage12-mcp-fyzfcnx6/report.json`, Log `%TEMP%/w12-stage12b.log` (keine parallele Last).
- Punkt 2 Joint-ViewProvider: reproduziert (Addon vor f1ca258, frische GUI nach Reopen: `recompute_document` ->
  `'int' object has no attribute 'redrawJointPlacements'`; im selben GUI-Prozess kein Fehler). Migration `_migrate_joint_viewproviders`
  (`assembly_ops.py`; Aufruf in `open_document`, `recompute_document`, `_assembly`; `attach` noetig, sonst `switch_JCS1`-Fehler;
  `assembly_set_grounded` legt GroundedJoint-ViewProvider an; `open_document` meldet additiv `migrated_joint_viewproviders`).
  Tests: Altstand-FCStd in frischer GUI mit neuem Addon: open/recompute/`set_joint`/Pose OK, zweites Reopen ohne Migration; neuer nativer Test
  `test_stage12d_joint_viewprovider_migration_after_reopen` PASS, `test_stage9*` und `test_stage12b_assembly*` PASS (je einzeln, Port 9984);
  Host 65/65. Mit Migrationscode (frische GUI, Raw-Python=0): `--stage9-only` Exit 0 (Port 9982); `--stage12b-assembly-only` 2/2 PASS (Report
  `%TEMP%/freecad-stage12b-assembly-mcp-ii9cqowq/report.json`); native Suite **84/84 OK** (601 s, Port 9983, inkl. Migrationstest); Host 65/65.
  **Gesamtlauf (2026-11-18, nach Migration/A3):** `--stage12-only` auf dem Endstand (Basis 17bff9a: Migration, A3 x=0..85, neue 12b-part/mesh-Faelle): **50/50 Gates PASS in 2 Laeufen, Exit 0**, `success=true`, 194 Tools, frische eigene GUI (Port 9990, Raw-Python=0, keine parallele Last), ca. 1 h 31 min, Report `%TEMP%/freecad-stage12-mcp-u7a6p15j/report.json`, Log `%TEMP%/w15-stage12.log`; keine Fehlschlaege, keine Timeouts. Stufe 12 damit weiterhin **nicht** abgeschlossen (12d offen).
  Doku: CONTRACTS "Assembly-Joint-ViewProvider-Migration". COVERAGE/ACCEPTANCE/README-Texte "Migration offen" nachgetragen.
- Punkt 3 12d-Kriterienaudit: vollstaendige Liste in `C:\Users\jakob\AppData\Roaming\Claude\side-session-notes\local_51ec6f45-edcc-4e70-8723-2f9b66219fc6\12d-kriterienaudit.md`.
  Hauptluecken: Gesamtlauf auf finalem Code; blockierte/ausgenommene Pflichtvarianten (3D-Offset `tangent`, nur-native Part-Faelle,
  Sketcher-Ausnahmen, Assembly-Limits) ohne dokumentierte Benutzerentscheidung; A3 unscharf; Snapshots nicht je Zustand; veraltete
  Statuszeilen in COVERAGE/ACCEPTANCE/README; Legacy-`open_document` ohne Fehlercode; README-Installationsschritte nicht wortgetreu geprueft.
- Benutzerentscheidungen (2026-11-18, AskUserQuestion): (1) Blockierte/ausgenommene Pflichtvarianten: **keine Praeferenz geaeussert -> bleibt
  offen**, nichts gestrichen; Stufe 12 bleibt dadurch mit sichtbaren Luecken. (2) A3: **Geometrie erweitern** (Spindel auch an die feste
  Backe) - **noch nicht umgesetzt**, benoetigt Aenderung der A3-Fixture/des Gates und Neulauf. (3) Legacy-`open_document`: **unveraendert lassen,
  als Grenze dokumentieren** (kein stabiler Fehlercode im Altpfad).
- Pflichtvarianten-Umsetzung (2026-11-18, Benutzerentscheidung): gestrichen+als Grenze dokumentiert: 3D-Offset `tangent`, Sketcher-Ausnahmen, Assembly-Limits
  (ACCEPTANCE "Entscheidungen zu Pflichtvarianten", README, COVERAGE). Umgesetzt: neue MCP-Faelle in `check_stage12b_part` (3D-Viertelkreispfad Frenet=Standard,
  S-Spline Frenet abgelehnt/Standard gueltig, Bowtie-Face abgelehnt, STEP ohne Flaeche -> `open_shell`, STEP mit verschobenem Vertex geheilt;
  Reopen-Vergleich nimmt TwistS/TwistSPath/TwistSStandard von der BBox-Pruefung aus, Spline-BBox driftet ~0,2 mm) und in `check_stage12b_mesh`
  (Palette mit 5 Komponentenfarben AP214/AP242). `--stage12b-part-only` 2x PASS (Port 9989), `--stage12b-mesh-only` 2x PASS (Port 9987).
  Restgrenzen: `brep_invalid` und Frenet-Unterschied auf verdrilltem 3D-Spline nur nativ; per-Face-/Link-Override-Farben per MCP nicht erzeugbar;
  `set_color` auf Link liefert rohen AttributeError statt strukturiertem Fehler (offen).
- A3 erweitert (2026-11-18): Spindel x=0..85 (Laenge 85, 1360 pi, Summe 117000+912.5 pi), durchquert beide Backenbohrungen. `--stage8-a3-only` 2x Exit 0 (frische GUI Port 9984, Raw-Python=0). ACCEPTANCE/CONTRACTS angepasst. Gesamtlauf `--stage12-only` danach 50/50 PASS (siehe Punkt 2).
- Beweisindex (2026-11-19; SHA-256 der report.json, erste 16 Hex; Dateien liegen nur in `%TEMP%`, Stand sichtbar am 2026-11-19):
  `--stage12-only` Stand 17bff9a: `freecad-stage12-mcp-u7a6p15j` 15f35aaea618f91b; davor (ec54267-Basis) `freecad-stage12-mcp-fyzfcnx6` 4bdab4c26a0326e5;
  12b-Abschluss `freecad-stage12-mcp-4f7a1vpy` c3042e05b08a95ea; Assembly nach Migration `freecad-stage12b-assembly-mcp-ii9cqowq` aac2f846f39b47ec;
  12c `freecad-12c-9h750k8n` a798eed64a6bd9c5 und `freecad-12c-unkiynq5` b84fbf99e9ec954e.
- Eigene TEMP-GUIs: Basis `%TEMP%/freecad-w12-*`/`w13-*`/`w14-*` (alle per PID beendet), `freecad-w12old-*`/`-new-*`/`-nat-*` (Repro, beendet).

### 12c Installation/Update/Betrieb/Prozessverlust (2026-11-18)

- Status: **12c bestanden** (Gate `tests/stage12c_operations.py` zweimal PASS). 12d, W3-W5, 13/14 nicht begonnen. Nichts committet,
  kein Push/Tag (Basis HEAD a7094d0). Kriterienzuordnung I1-I4/U1-U5/P1-P5/T4: ACCEPTANCE "Kriterienzuordnung 12c".
- Geaendert/neu: `freecad_addon/Init.py` + `InitGui.py` (Addon-Ordner aus `sys.path`, Fallback Benutzer-Mod), `operations.py`
  (`get_capabilities.bridge_install`: Pfad/Dateizahl/SHA-256), `src/freecad_mcp/server.py` (`EXPECTED_BRIDGE_API_VERSION`,
  `compatibility` + Warnung), `src/freecad_mcp/connection.py` (`FREECAD_MCP_TIMEOUT_SECONDS`, 0,1..3600, Default 30 unveraendert),
  `tests/stage12c_operations.py` (neu), `tests/test_connection_security.py` (+3 Tests), `tests/mcp_smoke.py` (nur Assert-Meldung im
  100-Schritt-Batch), ACCEPTANCE/COVERAGE/CONTRACTS ("Installation, Update und Betrieb (12c)")/README/AGENTS/CHANGELOG. Keine
  bisher akzeptierte Eingabe abgelehnt, daher keine Benutzerfrage/Migration noetig.
- Verifizierte Befunde: (1) Ein `-M`-Modul laedt vor der Benutzerkopie; die alte hartcodierte Pfadlogik haette aber bei einer
  zweiten Kopie die falsche vorangestellt (Fix). (2) `FREECAD_USER_DATA`/`FREECAD_USER_HOME`/`APPDATA` aendern `UserAppData` unter
  Windows nicht; Isolation daher per `FreeCAD.exe -u/-s -M <TEMP>\Mod\FreecadAIBridge`, der echte Benutzer-Mod wird nur per Hash
  vor/nach gelesen (unveraendert). (3) Altpaar 0.10.0 hat Raw-Python aktiv; Update schaltet ab. (4) Neuer Host + altes Addon: `mismatch`-
  Warnung; Neutool liefert nur `rpc_not_allowed` des alten Addons (nicht als Versionsfehler beschriftet). (5) xmlrpc-Transport wiederholt
  nach Timeout nicht: Bridge-Attrappe sieht genau 1 Aufruf. (6) Nach GUI-Verlust: Vertragstools `transport_error`, Legacy-Tools MCP-Fehler,
  alte Job-IDs `unknown`, ungespeichertes Dokument weg, gespeicherte Datei intakt.
- Tests (finaler Code): Host **65/65**; native Suite (eigene GUI, Port 9972) **83/83** (608 s)
  `%TEMP%/freecad-12c-native-1201/native.json`; `tests\stage12c_operations.py --phase all` zweimal Exit 0 (je ca. 5-6 min, 6 GUI-Starts,
  `%TEMP%/freecad-12c-9h750k8n/report.json`, `...-unkiynq5/report.json`); Einzelphasen vorher je PASS. Befehl:
  `.venv\Scripts\python.exe -B tests\stage12c_operations.py --phase all` (Windows-Python; legt `%TEMP%reecad-12c-*` an; beendet nur
  eigene GUI-PIDs; braucht Netz oder pip-Cache fuer `pip wheel` Build-Isolation/hatchling).
- **Nicht gruen/nicht abgeschlossen:** `--stage12-only` konnte nicht erneut vollstaendig laufen. Lauf 1 auf frischer GUI (9971): 15
  Basisgates + `stage12b_sketcher` PASS (`%TEMP%/freecad-stage12-mcp-7s2kp1zl/report.json`), dann nach ca. 2 h wegen
  Gesamtdauer (~0,9 Aufrufe/s, 12b-Gates tausende Aufrufe) von mir abgebrochen; 50/50 daher **nicht** neu belegt. Ausserdem scheitert
  `--stage12b-core-only` aktuell an der 100-Schritt-Batch-Pruefung (`execution_timeout`: GUI-Ausfuehrung >30 s) - **gleichermassen auf
  unveraendertem HEAD a7094d0** (A/B mit `git archive HEAD` in TEMP, Port 9974), also kein Folgefehler dieser Aenderung, sondern
  Laufzeit/Lastabhaengigkeit dieser Maschine (frueher bestanden). Naechster Chat: Maschinenlast pruefen, `--stage12-only` und
  `--stage12b-core-only` auf frischer GUI neu laufen lassen; ggf. Batchgroesse/GUI-Timeout in der Gate-Pruefung entkoppeln.
- Luecken: Migration alter Assembly-Joint-ViewProvider nicht bearbeitet; Installation bleibt manuell (kein Installer); Mischzustand
  meldet Neutools nur ueber alte Meldung; keine Abnahme anderer FreeCAD-Versionen als 1.1.4; Windows-Pfade, Host Python 3.10.11.
- **Startauftrag naechster Chat:** erst die zwei offenen Regressionslaeufe (siehe oben) gruen bekommen, dann 12d (Kriterienaudit aller
  Pflichtkriterien + getrennte Benutzerfreigabe) nur auf Auftrag.

### 12b Abschluss: 12b-Gates in `--stage12-only` (2026-11-17)
Status: bestanden. `--stage12-only` fuehrt 25 Gates x 2 Laeufe aus (15 alte + 10 12b-Gates). Frische GUI (FreeCAD 1.1.4, Port 9961,
Roh-Python aus): 50/50 PASS, Report `%TEMP%/freecad-stage12-mcp-4f7a1vpy/report.json`. Erster Gesamtlauf scheiterte nach 22 PASS in
`check_stage12b_legacy` (Race: 40-Schritt-Batch vor der `queued`-Pruefung fertig); Batch auf 100 Schritte (Maximum) erhoeht,
`--stage12b-legacy-only` 2x PASS. Geaenderte Datei: tests/mcp_smoke.py. Offen: 12c, 12d (nur auf Auftrag). Nicht committet.

### 12b-5 Rest Kriterienzuordnung A4, N01-N07 bestanden (2026-11-17)

- Status: **12b-5 Rest bestanden** (mit dem Teil davor ist 12b-5 komplett). Nichts committet, kein Push/Tag seit 23c3fc8
  (Tag `stage-12b5-2026-11-17`, gepusht inkl. 12b4a-4d-Tags). **Offen:** 12b-Gates in `--stage12-only` aufnehmen (Abschluss 12b), 12c, 12d.
- Geaendert: `document_ops.py` (Formelsyntax, Ausdruckseinheit vor dem Binden, `_position` 1e9, Gruppenwechsel `dependency_conflict`),
  `src/freecad_mcp/server.py` (`CoordinateVector` +-1e9), `tests/mcp_smoke.py` (`check_stage12b_core`, `--stage12b-core-only`, A4-Orakel,
  normal_mode-Erwartung `=import os`), `tests/freecad_integration.py` (+`test_stage12b_core_expression_units_...`),
  `tests/test_tool_contracts.py` (+`test_stage12b_core_geometry_filter_coordinates_are_bounded`), ACCEPTANCE (A4/N01-N07-Tabellen), COVERAGE,
  CONTRACTS "12b-5 Rest", README, AGENTS, CHANGELOG.
- Benutzerentscheidungen (ask_user): Formelsyntax ablehnen, Ausdruckseinheit/Endlichkeit ablehnen, Filterkoordinaten begrenzen. Die
  gleichartige Grenze fuer Placement/Vektor in `set_properties` habe ich ohne eigene Frage angewendet (im Bericht ausgewiesen).
- Verifizierte Befunde (behoben): stilles Textfeld bei Formelsyntaxfehler; `Length = 5 deg`/`5 mm*3 mm`/`1/0 mm` akzeptiert und -
  schlimmer - nach Rollback blieb die Eigenschaft mit falscher Einheit (`10 deg`); 1e300 in Filtern `operation_failed`; Placement 1e308 akzeptiert;
  `operation_failed` bei Gruppenwechsel. A4-Luecken: Armgeometrie nach Edit, Placements nach Reopen, STEP-Placements (jetzt Assertions).
- Hinweise: nach jedem Rollback steigt die Dokumentrevision (Auswahlen neu holen); Gates auf langlaufender GUI (alle 12b-Gates in einer
  Kette) liefen einmal in `mesh` (Timeout `mesh_to_shape`) und `legacy` (cancel_job-Rennen) durch GUI-Last auf Fehler, beide auf frischer GUI
  PASS - `--stage12-only` und 12b-Gates daher je auf frischer GUI starten.
- Tests (finaler Code): Host **62/62**; native Suite (Port 9972) **83/83** `%TEMP%/freecad-12b5-native-788662cc/native.json`;
  `--stage12b-core-only` 2x PASS (je 666 Aufrufe) `%TEMP%/freecad-stage12b-core-mcp-hcoqowt0/report.json`; `--stage9-only` 2x (je 297 Aufrufe)
  `%TEMP%/freecad-stage9-mcp-l0rkvm5s`; `--stage12-only` frische GUI 9971 Exit 0 **2x 15 = 30/30**
  `%TEMP%/freecad-stage12-mcp-mh5zg22n/report.json`; 12b-Regression (je 2x PASS): techdraw, sketcher, partdesign-a, partdesign-b, part,
  assembly, draft; mesh und legacy auf frischer GUI (`...mesh-mcp-q8id86bk`, `...legacy-mcp-l0q98fu2`).
- **Startauftrag naechster Chat:** 12b-Gates (sketcher, partdesign-a/-b, part, assembly, draft, mesh, legacy, techdraw, core) in
  `--stage12-only` aufnehmen und Gesamtlauf auf frischer GUI; danach 12c; nur nach Benutzerfreigabe.

### 12b-5 (Teil) Kriterienzuordnung A1-A3, A5/N19 bestanden (2026-11-17)

- Status: **12b-5 Teil bestanden** (nur N19/A5 und A1-A3 laut Auftrag). **Offen: 12b-5 Rest** (Zuordnung A4, N01-N07, 12b-Gates in
  `--stage12-only`), 12c, 12d. Nichts committet, kein Push/Tag. Basis HEAD f83d3f5.
- Geaendert: `freecad_addon/freecad_ai_bridge/techdraw_ops.py`, `view_ops.py` (`measure_object`), `src/freecad_mcp/server.py`
  (Schemagrenzen), `tests/mcp_smoke.py` (`check_stage12b_techdraw`, `--stage12b-techdraw-only`, `verify_stl_component`, Zusatzorakel
  in A1/A2/A3/A5), `tests/freecad_integration.py` (+`test_stage12b_techdraw_variant_fixes_native`), `tests/test_tool_contracts.py`
  (+`test_stage12b_techdraw_bounds_schemas`), ACCEPTANCE (Tabellen A1.1-A3.5, A5.1-A5.7, N19-Variantenaudit), COVERAGE, CONTRACTS
  "12b-5", README, AGENTS, CHANGELOG. Befundliste: Notizordner `12b-5-findings`.
- Benutzerentscheidungen (ask_user 2026-11-17): Nullmasse ablehnen, Leerschnitt ablehnen, Zahlengrenzen (Massstab 0,001..1000,
  Texthoehe 0,1..100, Leader +-1000). Details/Migration: CONTRACTS 12b-5.
- Verifizierte Befunde (alle behoben): +-X-Projektionsgruppe nativ undefiniert; Richtung 1e-11 still ersetzt / 1e300 scheitert;
  unbegrenzte Skalen/Texthoehe/Leader; Nullwert-Masse; Schnittebene neben dem Modell; Rotation 370 -> 360; Detail-Richtung;
  `measure.bounding_box` untertrieb in der GUI (Flansch z 59,88 statt 60; jetzt `optimalBoundingBox`). Dokumentierte Grenzen: Legacy-
  `export_stl` verfehlt bei r=4 das 0,5-%-Volumenkriterium (A3 nutzt `exchange_export` mit 0,02 mm); A3-Spindel begann bei x=15
  (seit 2026-11-18 x=0..85, beide Bohrungen); PDF-Text/Layout nur visuell (Sichtkontrolle des finalen Renderings 2026-11-17 manuell).
- Tests (finaler Code): Host **61/61**; native Suite (eigene GUI, Port 9972) **82/82**,
  `%TEMP%/freecad-12b5-native-a38af408/native.json`; `--stage12b-techdraw-only` Exit 0, **2x PASS** (je 921 Aufrufe),
  `%TEMP%/freecad-stage12b-techdraw-mcp-d5dd9a76/report.json`; `--stage12-only` frische GUI 9971 Exit 0, **2x 15 = 30/30**,
  `%TEMP%/freecad-stage12-mcp-j2ypcj75/report.json`; Regression wegen `measure`-Aenderung (GUI 9971): `--stage12b-part-only` 2x PASS
  (`...-part-mcp-jm00fvih`), `--stage12b-partdesign-a-only` 2x PASS (`...-a-mcp-z0wqniwe`), `--stage12b-partdesign-b-only` 2x PASS
  (`...-b-mcp-dkjsi__l`). Nicht neu gelaufen: sketcher, assembly, draft, mesh, legacy (nutzen `measure.bounding_box` nicht bzw. nicht geaendert).
- Hinweise: `list_subelements`-Selektionen werden nach jedem Rollback ungueltig (Revision steigt) - Gates holen sie je Fall neu;
  nicht-endliche Floats serialisiert der Client als `null` (keine Schematests mit inf/nan).
- **Startauftrag naechster Chat: 12b-5 Rest** (Kriterienzuordnung A4 und N01-N07, danach 12b-Gates in `--stage12-only`); nur nach Benutzerfreigabe.

### 12b-4d Altpfade bestanden (2026-11-17)

- Status: **12b-4d bestanden**. Nur 4d bearbeitet; 12b-5, 12c/12d nicht begonnen. Nichts committet, kein Push/Tag.
- Basis: HEAD 29ff2e2 (12b-4c, Tag `stage-12b4c-2026-11-17`). Benutzerentscheidung: Altpfade wie `*_safe` absichern.
  Geaendert: `freecad_addon/freecad_ai_bridge/operations.py` (`save_document`/`close_document` delegieren an die
  `*_safe`-Funktionen), `view_ops.py` (Bildgrenzen, `_view`, `_apply_direction`, `doc_name` fuer `set_view`/`fit_all`),
  `src/freecad_mcp/server.py` (Schemas, `ViewDirection`), `tests/mcp_smoke.py` (`check_stage12b_legacy`,
  `--stage12b-legacy-only`; Aufraeumaufrufe `close_document(..., discard_changes=True)`), `tests/freecad_integration.py`
  (`test_stage12b_legacy_save_close_view_and_screenshot_bounds`), `tests/test_tool_contracts.py`
  (`test_stage12b_legacy_tool_schemas_bound_images_and_forward_protection_flags`), CONTRACTS, ACCEPTANCE, README, AGENTS, CHANGELOG.
- Verifizierte Befunde (Sondierung auf FreeCAD 1.1.4): (1) `save_document` ersetzte fremde Dateien still, akzeptierte
  relative Pfade (Datei landete im Repo-Verzeichnis = FreeCAD-Arbeitsverzeichnis), haengte `.FCStd` an falsche Endungen
  und akzeptierte fehlende Ordner/Ordnerpfade; (2) `close_document` verwarf ungespeicherte Aenderungen; (3) `screenshot`
  20000x20000 beendete FreeCAD (4096x4096 geht, ca. 4 s); (4) `set_view` kehrte vor Ende der Navigationsanimation zurueck
  (Kamera-Quaternion kurz danach Zwischenwert; Bilder blieben korrekt); (5) `set_view`/`fit_all` ohne Dokument: AttributeError.
  `cancel_job` und `techdraw_scrub_edges` zeigten keine Fehler (nur im Gate abgedeckt).
- Gate-Hinweise: Kamera-Orakel je Ansicht per `get_view_state` (Quaternion bis auf Vorzeichen), Bildorakel ueber eigenen
  PNG-Decoder (Seitenverhaeltnis der Vordergrundbox eines 30x10x5-Quaders: top 2,93, front 5,67, left 1,93, isometrisch 1,38);
  PNG-Bytes sind nicht deterministisch (Vergleiche nur ueber Pixel); `cancel_job`-Test nutzt einen 40-Schritt-Torus-Job
  (ca. 8 s) und wartet auf `running`, bevor er einen zweiten Job einreiht.
- Tests (finaler Code): Host **60/60**; native Suite frische GUI Port 9972 **81/81**; `--stage12b-legacy-only` Exit 0,
  **2x PASS** (276/277 Aufrufe), `%TEMP%/freecad-stage12b-legacy-mcp-imuih4b5/report.json`;
  `--stage12-only` auf frischer GUI 9971 Exit 0, **2x 30/30**, `%TEMP%/freecad-stage12-mcp-nqgb2zml/report.json`.
- Offen (nicht 4d): 12b-5 Kriterienzuordnung (N19/A5, A1-A3), 12c, 12d; origin/main fehlt 12b-2b bis 12b-4c samt Tags.
- **Startauftrag naechster Chat: 12b-5 Kriterienzuordnung** (kriterienweise V-Zuordnung N19/A5 und A1-A3 gegen
  `docs/ACCEPTANCE.md`/`COVERAGE.md`); nur nach Benutzerfreigabe.

### 12b-4c Mesh/Austausch bestanden (2026-11-17)

- Status: **12b-4c bestanden**. Nur 4c bearbeitet; 4d/12b-5, 12c/12d nicht begonnen. Nichts committet, kein Push/Tag.
- Basis: HEAD 3882ca8 (12b-4b). Geaendert: `freecad_addon/freecad_ai_bridge/mesh_ops.py`, `exchange_ops.py`,
  `src/freecad_mcp/server.py` (Mesh-Schematypen), `tests/mcp_smoke.py` (`check_stage12b_mesh`, `--stage12b-mesh-only`),
  `tests/freecad_integration.py` (`test_stage12b_mesh_exchange_...`), `tests/test_tool_contracts.py`
  (`test_stage12b_mesh_exchange_schemas_...`), CONTRACTS, COVERAGE, ACCEPTANCE, README, AGENTS, CHANGELOG.
- Verifizierte Befunde (Sondierung auf FreeCAD 1.1.4): (1) `mesh_create`-Koordinaten ab 1e8 mm -> Access Violation,
  1e6 ok (float32-Punkte); (2) `mesh_from_shape` linear 1e-6 blockiert die GUI (Executor-Timeout, GUI nur per Neustart
  erholt), 0,02 rad 10 s; (3) grobe Toleranzen liefern Erfolg mit offenem nichtmannigfaltigem Netz; (4) SVG ohne
  mm/cm/in-Breite -> modaler DPI-Dialog in `importSVG` (GUI blockiert), ohne viewBox Splines; (5) STEP-Import einer
  Kugel scheitert in `_objects` (`edge.Curve` bei degenerierten Kanten); (6) `mesh_to_shape` tolerance 1e300 irrefuehrend.
  Fixes/Grenzen siehe CONTRACTS "12b-4c".
- Gate-Fehler beim Fertigstellen (nur Test): Repair-Helfer muss den Zustand fuer den naechsten Fall per Undo
  wiederherstellen; Open-/Inward-Meshes liefern bei `mesh_to_shape` `mesh_not_solid` (nicht `invalid_mesh`); Kegelspitze
  erscheint nicht als `degenerated`; STEP-Mehrobjektimport erzeugt Container `MCP_Exchange` samt Origin-Objekten;
  handgeschriebene ASCII-STL im Gate wurden nativ nicht gelesen (Datei jetzt aus echtem Export abgeleitet).
- Tests (finaler Code): Host **59/59**; native Suite frische GUI Port 9972 **80/80**; `--stage12b-mesh-only` Exit 0,
  **2x PASS** (je 772 Aufrufe, 35 Netze), `%TEMP%/freecad-stage12b-mesh-mcp-hepjbh6h/report.json`;
  `--stage12-only` auf frischer GUI 9971 Exit 0, **2x 30/30** (inkl. altem `mesh_exchange`),
  `%TEMP%/freecad-stage12-mcp-m1ask9rz/report.json`.
- Offen (nicht 4c): 4d Altpfade, 12b-5, 12c, 12d; origin/main fehlt 12b-2b/12b-3/12b-4a/12b-4b.
- **Startauftrag naechster Chat: 12b-4d Altpfade** (`close_document`, `save_document`, `screenshot`, `set_view`,
  `fit_view`, `cancel_job`, `techdraw_scrub_edges`), Gate `--stage12b-legacy-only`; nur nach Benutzerfreigabe.

### 12b-4b Draft bestanden (2026-11-17)

- Status: **12b-4b bestanden**. Nur 4b bearbeitet; 4c/4d/12b-5, 12c/12d nicht begonnen. Nichts committet, kein Push/Tag.
- Basis: HEAD b2387c7 (12b-4a, Tag `stage-12b4a-2026-11-17`). Geaendert: `freecad_addon/freecad_ai_bridge/draft_ops.py`,
  `src/freecad_mcp/server.py`, `tests/mcp_smoke.py` (`check_stage12b_draft`, `--stage12b-draft-only`),
  `tests/freecad_integration.py` (`test_stage12b_draft_wire_placement_bounds_and_arc_sweep`),
  `tests/test_tool_contracts.py` (`test_stage12b_draft_schemas_bound_sizes_and_coordinates`), CONTRACTS, COVERAGE,
  ACCEPTANCE, README, AGENTS, CHANGELOG.
- Verifizierte Befunde (per Sondierung auf FreeCAD 1.1.4): (1) `draft_create_element` kind=wire ignorierte
  position/quaternion in der Geometrie (`Draft.make_wire` erwartet globale Punkte, wendet inverse Placement an;
  edit_element setzte lokale Punkte korrekt) -> Fix: erst Identitaet erzeugen, dann `obj.Placement` setzen.
  (2) Bogen mit Sweep < 0,001 Grad wurde Nulllaenge/Vollkreis -> Mindestsweep 0,001 Grad (mit 1e-9 Toleranz),
  Laengenpruefung `r*Sweep`; Inspect meldet Endwinkel 360 statt nativ 0. (3) Unbegrenzte Werte: Radius 1e300 ->
  JSON-Fehler nach Erzeugung (Rollback ok), Position 1e300 Erfolg, Kreis r=1e9 meldet closed=False -> Grenzen:
  Groessen 1e-6..1e8 mm, Koordinaten/Spacing/Center/Target je +-1e9, Textgroesse 1e-6..1e6 (neue Schematypen
  `DraftPoint/DraftLength/DraftTextSize`, Mesh bleibt unberuehrt; Addon-seitig `MAX_COORDINATE/MAX_LENGTH/...`).
  Nativ ok und nur zu dokumentieren: Polarwinkel < 360 teilt in count-1 Schritte (letzte Instanz bei `angle`),
  360 in count Schritte; Achse nicht normiert erlaubt; Ortho-Spacing der Achsen mit Count 1 wird ignoriert;
  Array aus Array/Part-Solid ok, Text/Label als Quelle `invalid_geometry`; geschlossener kollinearer Wire und
  selbstschneidender Wire werden akzeptiert (kein Face).
- Gate-Fehler beim Fertigstellen (alle im Test, nicht im Server): Ortho-Edit `counts=[3,2,1]` mit `spacing=[5,0,0]`
  (Server lehnt zu Recht ab; jetzt `[5,4,0]`); nach Reopen heisst das Dokument wie die Datei, Snapshot-Vergleich
  ignoriert daher rekursiv `document`-Felder.
- Tests (finaler Code): Host **58/58**; native Suite frische GUI Port 9972 **79/79** (`%TEMP%/fc12b4-native-9972/native.json`,
  alte Wire-Tests blieben gruen); `--stage12b-draft-only` Exit 0, **2x PASS** (je 1767 Aufrufe, 50 Elemente),
  `%TEMP%/freecad-stage12b-draft-mcp-zbmzlxo1/report.json`; `--stage12-only` auf frischer GUI 9971 **30/30**
  (inkl. altem Gate `draft`), `%TEMP%/freecad-stage12-mcp-2qg3670p/report.json`.
- Offen (nicht 4b): 4c Mesh/Austausch, 4d Altpfade, 12b-5, 12c, 12d; origin/main fehlt 12b-2b/12b-3/12b-4a.
- Startauftrag 12b-4c: erledigt, siehe Abschnitt 12b-4c oben.

### 12b-4a Assembly-Gelenkvarianten bestanden (2026-11-17)

- Status: **12b-4a bestanden**. 12b-4 in Teilstufen geteilt (Benutzerentscheidung): 4a Assembly, 4b Draft,
  4c Mesh/Austausch, 4d Altpfade (`close_document`, `save_document`, `screenshot`, `set_view`, `fit_view`,
  `cancel_job`, `techdraw_scrub_edges`). Nur 4a bearbeitet. Nichts committet, kein Push/Tag.
- Laufzeit: FreeCAD 1.1.4 Build 20260928, .venv Python 3.10.11, mcp 1.30.0, 194 Tools. Eigene GUIs Ports 9971-9973
  (TEMP `--user-cfg/--system-cfg`, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`), nur per PID beendet; Hilfsskripte im Scratchpad.
- Benutzerentscheidung: Limit-Entfernen ueber `assembly_set_joint.clear_limits` (additiv).
- Fixes: (1) Subelement-Namen muessen leer oder `Face|Edge|VertexN` (N>=1) sein (`Foo` wurde akzeptiert);
  (2) Positionen > 1e6 mm abgelehnt (1e300 Erfolg ohne Wirkung); (3) neues `clear_limits`.
  Native Semantik dokumentiert (CONTRACTS 12b-4a): Offsets im Connector-Frame, Solve behaelt Orientierungszweig
  (gespiegelte gueltige Loesung nach grossen Rotationen moeglich), Limits werden nicht erzwungen.
- Geaendert: `freecad_addon/freecad_ai_bridge/assembly_ops.py`, `src/freecad_mcp/server.py`, `tests/mcp_smoke.py`
  (`check_stage12b_assembly`, Option `--stage12b-assembly-only`), `tests/freecad_integration.py` (1 neuer Test),
  `tests/test_tool_contracts.py` (1 neuer Test), CONTRACTS, COVERAGE, ACCEPTANCE, README, AGENTS, CHANGELOG.
- Tests (finaler Code): Host `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"` **57/57**;
  native Suite frische GUI Port 9973 **78/78** (`%TEMP%/fc12b4-native-9973/native.json`);
  `--stage12b-assembly-only` Exit 0, **2x PASS** (je 1598 Aufrufe, 21 Assemblies),
  `%TEMP%/freecad-stage12b-assembly-mcp-lejsm3a4/report.json`; `--stage12-only` auf frischer GUI 9971 Exit 0,
  **30/30**, `%TEMP%/freecad-stage12-mcp-vaumvxz6/report.json`.
- Gate-Inhalt: fuenf Typen x Face/Edge/Vertex/ganze Komponente (DoF, Connector-Koinzidenz), Offsets mit
  Orakel (Position/Rotation, beide Seiten), Limits setzen/einseitig/entfernen/Ablehnungen (Fixed/Ball, Typfremd,
  min>max, Setzen+Entfernen), Referenz-Negativfaelle (44 Formate, Bereich, Fremdkomponente), Suppress/Grounding,
  Undo/Redo je Mutation, Save/Reopen + zweiter Edit. Quaternion-Vorzeichen in Snapshots normalisiert.
- Offen (nicht 4a): 4b-4d, 12b-5, 12c, 12d; Migration alter Joint-ViewProvider; origin/main fehlt 12b-2b/12b-3.
- **Startauftrag naechster Chat: 12b-4b Draft** (Enums, Achsen, Grenzen, Quaternion je Elementart) mit Gate
  `--stage12b-draft-only` nach dem Muster von `check_stage12b_assembly`; nur nach Benutzerfreigabe.

### 12b-3 Part bestanden (2026-11-13)

- Status: **12b-3 bestanden**. Nur 12b-3 bearbeitet; 12b-4/12b-5, 12c/12d, W3-W5, 13/14 nicht begonnen.
  Stufe 12 offen. Auf Benutzerauftrag lokal committet und annotierter Tag `stage-12b3-2026-11-13` gesetzt; Push (main + Tag) macht der Benutzer.
- Git zu Beginn: HEAD = bc59982 (12b-2b), Tag `stage-12b2b-2026-11-12` lokal; **origin/main = 6264a11**
  (12b-2a), Tag stage-12b2b und Commit bc59982 lagen noch nicht auf origin (nur gemeldet, nicht gepusht).
- Laufzeit: FreeCAD 1.1.4 Build 20260928, Host .venv Python 3.10.11, mcp 1.30.0, 194 Tools. Eigene GUIs ueber
  `tests/start_bridge.FCMacro` mit TEMP `--user-cfg/--system-cfg`, Ports 9971-9982, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`,
  `FREECAD_TEST_READY`; Hilfsskripte (start/stop/probe/dev_gate/assemble, Probes p1-p20) nur im Session-Ordner
  `c7fb1478-.../files`. freecadcmd-Diagnosen in `%TEMP%/freecad-12b3-diag` (diag1.py, diag2.py).
- Benutzerentscheidungen 2026-11-13 (ask_user, alle Empfehlungen): Primitive/Booleans/Dress-ups/Transformationen/
  N14-Degeneriertes/Sweep-Zuordnung wie in CONTRACTS "12b-3" (Migration); 3D-Offset `tangent` klar ablehnen,
  Schema behalten.
- Produktionsfixes (Ursachen nativ verifiziert, Details CONTRACTS "12b-3"): (1) fehlgeschlagener Recompute von
  Part::Cylinder/Cone ("Invalid") behaelt Standardform -> Erfolg trotz Height/Angle <= 0; (2) `part_sweep`
  round/right_corner vertauscht (OCC 1 = Gehrung, 2 = Rundecke) und `transformed` fegt bei Knick nur Segment 1;
  (3) `part_split` schraege Ebene: `Part.makePlane` waehlt eigene Achsen -> Blatt nicht zentriert; (4) leere
  Booleans, Nullachse, unbekannte Spiegelebene, Faktor -1/1e9, unverbundene Shell, closed-Loft mit 2 Sektionen,
  Nullvolumen-Solids als Erfolg; (5) `part_repair` `changed` immer true. Falsche Annahmen bei der Sondierung
  (kein Fehler): Chamfer-Volumen aller zwoelf Kanten folgt nicht der Drei-Ebenen-Schnitt-Formel (Gate nutzt nur
  Schranken), MultiFuse verfeinert standardmaessig (Refine=False im Gate), Fillet-Volumen an Kreiskante per Pappus.
- Geaendert: `freecad_addon/freecad_ai_bridge/part_ops.py`, `operations.py`, `src/freecad_mcp/server.py`,
  `schema.py`, `tests/mcp_smoke.py` (`check_stage12b_part`, Option `--stage12b-part-only`),
  `tests/freecad_integration.py` (6 neue `test_stage12b_part_*`), `tests/test_tool_contracts.py` (1 Test),
  CONTRACTS, COVERAGE (I27-I31, N14-N15), ACCEPTANCE, README, AGENTS, CHANGELOG.
- Tests (finaler Code): Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`: 56/56.
  Native Suite (frische GUI Port 9980, Pattern test_*): **77/77** (80 s),
  `%TEMP%/freecad-12b3-native-03f608d6d1904a89884be790805e2082/native.json`.
  Frische GUI PID 23980/9981, raw aus: `--stage12-only` Exit 0, **30/30** (1076 s),
  `%TEMP%/freecad-stage12-mcp-lqoj1vgb/report.json`; `--stage12b-sketcher-only` Exit 0, 2x PASS,
  `%TEMP%/freecad-stage12b-sketcher-mcp-njc97m7c/report.json`; **`--stage12b-part-only` Exit 0, 2x PASS**
  (je 5290 Aufrufe, 152 Negativfaelle, 352 Objekte, 1109 s), `%TEMP%/freecad-stage12b-part-mcp-2vcscv1t/report.json`.
  Frische GUI PID 16316/9982: `--stage12b-partdesign-a-only` Exit 0, 2x PASS,
  `%TEMP%/freecad-stage12b-partdesign-a-mcp-p1nvg6sy/report.json`; `--stage12b-partdesign-b-only` Exit 0, 2x PASS
  (1854 s), `%TEMP%/freecad-stage12b-partdesign-b-mcp-vpnfsk_t/report.json`
  (Beide GUIs liefen parallel; frueherer Einzellauf des Part-Gates auf Entwicklungs-GUI 9974: 2x PASS, 1311 s,
  `%TEMP%/freecad-stage12b-part-mcp-lzhu9iza/report.json`).
- Gate-Inhalt (`check_stage12b_part`): Primitive (Box, Zylinder 1/45/90/180/270/360 Grad, Kugel, Kegel spitz/invers/
  Stumpf/zylindrisch, Torus/Horntorus) mit Volumen/BBox/Schwerpunkt; fuse/cut/common (2-3 Operanden, Beruehrung,
  disjunkt, Bohrung, parametrische Operandenaenderung); fillet/chamfer (Kante, vier parallele, alle zwoelf, Kreiskante,
  Kette, parametrisch); set_placement (10 Posen), move, rotate (8 Schritte kumulativ), scale, mirror (5 Ebenen live);
  wire/face (Loecher, 9 Ablehnungen)/extrude/revolve (Pappus, Sektoren, Versatzachse, Flaechen)/loft (ruled, glatt
  quadratisch 552 mm^3, Ausbauchung, Flaeche, geschlossen, Placement)/sweep (Stab, Bogen, Gehrung, Rundecke, Blatt,
  Flaeche)/shell/solid; section/split (exakte `part_volumes`, schraege Ebenen)/offset 2D+3D/validate/refine/repair/sew.
  Jede Ablehnung prueft Objektliste, Sichtbarkeit und Masse, jede Mutation Undo/Redo; am Ende Save/Close/Reopen aller 352
  Objekte, zweite Aenderung, Resave. BBox-Vergleich gekruemmter Flaechen mit 0,05 mm (Tessellations-Drift).
- Cleanup: eigene GUIs (Ports 9971-9982) beendet; zuletzt Status leer (keine Dokumente) vor dem Stopp, keine FreeCAD-Prozesse mehr.
- Offene Punkte (nicht 12b-3): 12b-4, 12b-5; Frenet-vs-Standard nur nativ (keine nichtplanare Kurvenquelle per MCP);
  ungueltige BRep fuer `part_validate` nur nativ; 3D-Offset tangent nativ unmoeglich; origin/main fehlt 12b-2b.
- **Startauftrag naechster Chat: 12b-4** (Assembly-Gelenk-Offset-/Limit-/Referenzvarianten, Draft-Enums/Achsen/Grenzen,
  Mesh-/Austauschoptionen, Altpfade `close_document`/`save_document`/`screenshot`/`set_view`/`fit_view`/`cancel_job`/
  `techdraw_scrub_edges`) nur nach Benutzerfreigabe; Gate `--stage12b-misc-only` im gemeinsamen 12b-Runner (gates12b) in
  `tests/mcp_smoke.py`, Helfer aus `check_stage12b_part` (invoke/snap/reject/mutate/make/select/listing) wiederverwenden.
  Hinweis: Auswahlen nach jeder Ablehnung neu holen; bei Mehrfach-Gates parallele GUIs verlangsamen Laeufe um ca. 1,5x.

### 12b-2b PartDesign Hole/Dress-ups/Muster/MultiTransform/edit_feature bestanden (2026-11-12)

- Status: **12b-2b bestanden**. Nur 12b-2b bearbeitet; 12b-3..12b-5, 12c/12d, W3-W5, 13/14 nicht
  begonnen. Stufe 12 weiterhin offen. Auf Benutzerzustimmung lokal committet und annotierter Tag `stage-12b2b-2026-11-12` gesetzt; Push (main + Tag) macht der Benutzer.
- Git zu Beginn: `main` = origin/main = 6264a11, Tags `stage-12b1-2026-11-11` und
  `stage-12b2a-2026-11-11` liegen auf origin. Die Arbeitskopie von `memory.md` war eine alte Fassung
  (2026-10-03); auf Benutzerwunsch aus HEAD wiederhergestellt (Sicherung der alten Kopie im
  Session-Ordner `44828c79-.../files/memory.worktree-backup.md`).
- Laufzeit frisch: FreeCAD 1.1.4 Build 20260928 (4fd3bf320d95...), Host .venv Python 3.10.11, mcp 1.30.0,
  194 Tools, raw_python_enabled=false. Eigene GUIs ueber `tests/start_bridge.FCMacro` mit TEMP-
  `--user-cfg/--system-cfg`, eigenen Ports 9981-9996, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`,
  `FREECAD_TEST_READY`; Hilfsskripte (`start_gui.ps1`, `probe.py`, `dev_gate.py`, `assemble.py`, Probes
  p1-p10) nur im Session-Ordner, nicht im Repo. freecadcmd-Diagnosen in
  `%TEMP%/freecad-12b2b-diag-3f35fa203bf5456699ab819795e04350` (diag1-3.py).
- Benutzerentscheidungen 2026-11-12 (ask_user, alle Empfehlungen angenommen): Thickness `direction`
  korrigieren (Migration); Gewindeloch `diameter` gewinnt; ISO Regel/Fein ueber `thread_pitch`, UTS=UNC,
  fremde `thread_type`/`thread_pitch` bei UTS abgelehnt; Dress-ups nur revisionsgepruefte Auswahlen,
  keine Duplikate, Tip-Basis; Pattern 2..100, MultiTransform <=100 Instanzen (Mirrored zaehlt 2);
  Draft 0<|angle|<90; edit_feature modusfremde Parameter ablehnen + Rollback; MultiTransform-Schema strikt.
- Produktionsfixes (Ursachen nativ verifiziert, Details CONTRACTS "12b-2b"):
  1. Thickness `direction` invertiert (`Reversed=False` waechst nach aussen).
  2. Hole: Setzen von `ThreadSize` ueberschreibt `Diameter` mit dem Kernloch; `thread_pitch` nur ueber
     Feingewinde-Typ moeglich; unbekannte `thread_type` roh durchgereicht.
  3. Draft `pull_selection` scheiterte immer ("Document changed"): Aufloesung nach der Mutation. Face als
     Pull-Richtung lehnt FreeCAD nativ ab.
  4. Patterns ohne Obergrenze: `occurrences=1000` stuerzte die GUI ab, 200 ueberlappende Kopien
     blockierten > 30 s (nicht ueberlappend 100 Kopien ~1 s).
  5. `edit_feature`: Erfolg trotz ungueltigem Folgefeature; Profilwechsel Revolution/Groove liess
     `ReferenceAxis` (V_Axis) auf der alten Skizze; `second_length` griff bei LinearPattern (`Length2`).
  6. Draft angle 0 No-op, |angle|>=90 leere Meldung; Thickness mit allen Flaechen offen und Hole
     ausserhalb des Koerpers lieferten Erfolg ohne Wirkung; native Meldung "BRep_API: command not done"
     ohne Ursache.
  7. Schema-Dekorator ueberging annotierte Parameter (Einheit/Beschreibung fehlte bei `Field(gt=0)`).
  Falsche Annahmen waehrend der Sondierung (kein Fehler): Fillet r=10/10,5 an einer 20er Kante ist
  gueltig (Grenze = Flaechenbreite, r=25 scheitert); FreeCAD-Draft verjuengt Querschnitt in +Z bei
  positivem Winkel (Neutralebene unten wie oben); Grenzwinkel 26 Grad gueltig, 27 ungueltig.
- Geaendert: `freecad_addon/freecad_ai_bridge/partdesign_ops.py`, `operations.py`,
  `src/freecad_mcp/server.py`, `schema.py`, `tests/freecad_integration.py` (4 neue
  `test_stage12b_partdesign_*`, 3 Altests auf revisionsgepruefte Auswahlen/neue Thickness-Semantik),
  `tests/mcp_smoke.py` (`check_stage12b_partdesign_b`, Option `--stage12b-partdesign-b-only`), CONTRACTS
  (Abschnitt 12b-2b), COVERAGE (I23-I26, N11-N13), ACCEPTANCE, README, AGENTS, CHANGELOG.
- Tests (finaler Code):
  - Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`: **55/55**.
  - Native Suite (FREECAD_INTEGRATION_REPORT, Pattern test_*), frische GUI PID 11484/9993: **71/71**
    (466 s), `%TEMP%/freecad-12b2b-native-4a83e97cfb3f4fd7b367fac316bd1735/native-full.json`.
  - Frische GUI PID 26536/9995, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`:
    `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`: Exit 0, **30/30** (1095 s),
    `%TEMP%/freecad-stage12-mcp-y3iu038c/report.json`; `--stage12b-sketcher-only`: Exit 0, 2x PASS (266 s),
    `%TEMP%/freecad-stage12b-sketcher-mcp-67oau0cl/report.json`; `--stage12b-partdesign-a-only`: Exit 0,
    2x PASS (1031 s), `%TEMP%/freecad-stage12b-partdesign-a-mcp-8fgmfmmf/report.json`.
  - `--stage12b-partdesign-b-only` (neues Gate): Exit 0, **2x PASS** (je 7018 Aufrufe, 216 Negativfaelle, 41 Bodies, 1814 s), GUI PID 4712/9994 (frisch gestartet; davor lief dort ein abgebrochener `--stage12-only`), Code seither unveraendert (Quelldateien zuletzt 20:02 geaendert, Lauf 22:41), `%TEMP%/freecad-stage12b-partdesign-b-mcp-cw8hgqon/report.json`. Wiederholung auf GUI 26536: Lauf 1 PASS (`...-o44os0na/report.json`), Lauf 2 durch Verlust der GUI abgebrochen; dritte Wiederholung auf GUI 15812 nach ca. 1 h bei ~1 Aufruf/s (Maschine/GUI stark gedrosselt, 3500 von 7018 Aufrufen) vom Agenten abgebrochen, kein Fehler.
  - Nicht als Nachweis zaehlend: Entwicklungslaeufe des Gates ohne Fehlerfreiheit; ein erster
    `--stage12-only`-Lauf (GUI 4712) brach in A4 ab (`close_document_safe assembly` ohne Ergebnis,
    danach ein Dokument offen) und war nicht reproduzierbar (Wiederholung auf frischer GUI 30/30; die
    Maschine lief in diesem Lauf ca. 2x langsamer); ein Gate-B-Lauf auf GUI 26536 verlor in Lauf 2 die
    GUI (Prozess weg, WinError 10061 auf `measure`, kein Eintrag im Ereignisprotokoll) - Lauf 1 war
    PASS; passt zum offenen Punkt "Test-GUIs verschwanden".
- Gate-Inhalt (`check_stage12b_partdesign_b`, je Lauf 7018 Aufrufe, 216 Negativfaelle, 41 Bodies):
  Hole simple/counterbore/countersink 60/90/120 Grad, blind/durchgehend, ISO Regel (M6, M6x1.0)/Fein
  (M6+0,75, M8x1.0)/UTS 1/4, mehrere Mittelpunkte per Kreise/Punkte, Orakel = Zylinder + Senkung/
  Senkkegel + 118-Grad-Spitze (Volumen, BBox, Schwerpunkt); Fillet ein/gegenueberliegende/benachbarte/
  vier Kanten, Oberkante, Schlaufe der vier Oberkanten (Ueberlappungsformel), Radius = halbe Breite;
  Chamfer gleich/zwei Abstaende (Normalen- und Flaechenorakel, Reihenfolge der Abstaende); Thickness
  innen/aussen x arc/intersection ein/zwei offene Flaechen, 9,5 mm Randfall; Draft Neutralebene
  Flaeche/Selektion/Datum unten/Mitte, beide Vorzeichen, Pull-Kante, Einzelflaeche, 26 Grad Randfall;
  Linear X/Y/Datum-X/Datum-Y/Z-Saeule, Polar Z 360/180/Teilwinkel 90 mit 4 Kopien, X, Y, Datumachse,
  Mirrored XY/XZ/YZ/Datumebene, mehrere Originale, 100 Kopien; MultiTransform Reihenfolge polar<->linear,
  Spiegel+linear, Spiegel+Spiegel, 3 Schritte, Datumachse/-ebene, zwei Originale; edit_feature je
  Parameter und Featuretyp (Pad, Pad zwei Laengen, Pocket, Pocket zwei Laengen, Pocket durch alles,
  Revolution, Zwei-Winkel, Groove, Hole, Hole durch alles, Fillet, Chamfer gleich/zwei, Thickness, Draft,
  Linear/Polar/Mirrored/MultiTransform), Profilwechsel Pad/Pocket/Revolution/Groove/Hole/Loft (2 und 3
  Profile), Nicht-Tip-Edit mit unveraendertem Tip, Ablehnung bei ungueltigem Folgefeature (Rollback),
  Save/Close/Reopen aller 41 Bodies (Hole-ReadOnly-Flags/ThreadFit/ThreadClass sind GUI-/Enum-Zustand und
  werden nicht verglichen), zweite Aenderung (Fillet-Radius, Polar-Winkel, Hole, Thickness) + Resave.
  Jede Ablehnung prueft Objektliste/Tip/Tip-Eigenschaften/Masse unveraendert, jede Mutation Undo/Redo;
  Kanten/Flaechen nur ueber select_subelement/list_subelements, vor jedem Aufruf neu geholt.
- Cleanup: alle eigenen GUIs (Ports 9981-9996) nach leerem Dokumentstatus beendet; keine FreeCAD-Prozesse mehr. Die Test-Dokumente der abgebrochenen letzten Gate-Wiederholung wurden vorab per `close_document_safe` (discard) geschlossen.
- Offene Punkte (nicht 12b-2b): 12b-3..12b-5; Ursache verschwundener Test-GUIs und der einmalige
  A4-Abbruch ungeklaert; Pattern-Kopien ausserhalb des Materials entfallen weiterhin still
  (FreeCAD-Semantik); Gewinde ohne Helix; Richtungsvorzeichen Zylinder-Datumachse nicht zugesagt;
  Tag stage-12b2b-2026-11-12 noch nicht auf origin (nach Benutzer-Push pruefen).
- **Startauftrag naechster Chat: 12b-3 Part** (Primitive Box/Zylinder/Kugel/Kegel/Torus mit analytischen
  Volumen+BBox+Negativ, Teilzylinder; Booleans fuse/cut/common; part_fillet/part_chamfer revisions-
  geprueft; rotate/scale/mirror XY/XZ/YZ; N14 wire/face/extrude/revolve/loft/sweep/shell/solid; N15
  section/split/offset/validate/refine/repair/sew) nur nach Benutzerfreigabe. Gate
  `--stage12b-part-only` im gemeinsamen 12b-Runner in `tests/mcp_smoke.py` ergaenzen; Helfer aus
  `check_stage12b_partdesign_b` (invoke/snap/reject/mutate/feature/span/near/same/select/listing)
  wiederverwenden. Hinweis: nach jeder Ablehnung ist eine vorher geholte Auswahl veraltet
  (Rollback-Recompute) - Auswahl direkt vor dem Aufruf holen; Fehlermeldungen unterscheiden sich je nach
  Pfad ("Object 'X' not found" bei `_get_object`, "is not in" bei RPC-Vorpruefung von `*_name`).
### 12b-2a PartDesign Datum/Pad/Pocket/Revolution/Groove/Loft/Pipe bestanden (2026-11-11)

- Status: **12b-2a bestanden**. Nur 12b-2a bearbeitet; 12b-2b (Hole/Dress-up/Muster/Edit),
  12b-3..12b-5, 12c/12d, W3-W5, 13/14 nicht begonnen. Stufe 12 weiterhin offen. Auf Benutzerauftrag lokal
  committet und annotierter Tag `stage-12b2a-2026-11-11` gesetzt; Push (main + beide 12b-Tags) macht der Benutzer.
- Git zu Beginn: `main` = origin/main = a0710e9 (vom Benutzer gepusht); Tag
  `stage-12b1-2026-11-11` existiert **nur lokal**, nicht auf origin (`git ls-remote --tags origin`).
- Laufzeit frisch: FreeCAD 1.1.4 Build 20260928 (4fd3bf320d95...), Host .venv Python 3.10.11,
  mcp 1.30.0, 194 Tools, raw_python_enabled=false.
- Sondierung: MCP-Probeskripte gegen eigene GUI (Port 9961) und freecadcmd-Diagnosen in
  `%TEMP%/freecad-12b2a-diag-b58c5f0008f7413f9329a045e25e351e` (diag1-8.py).
- Benutzerentscheidungen 2026-11-11 (ask_user): D1 Subtraktive ohne Basis ablehnen; D2 Achse N
  formal behalten, nur ueber Volumen-0-Pruefung scheitern; D3 Winkelsumme > 360 ablehnen; D4
  Datumachse nur desselben Bodys; D5 closed mit 2 Profilen ablehnen; D6 through_all-Konflikt
  ablehnen; D7 second_length ohne two_lengths ablehnen; D8 transformed bei Knick ablehnen;
  D9 doppelte path_edges ablehnen; D10 Profil muss Body-Skizze sein. Unveraendert: up_to_face-
  Ziel ausserhalb des Bodys, Pad/Pocket ohne Materialaenderung.
- Produktionsfixes (Ursachen nativ verifiziert):
  1. Datum-Supports: Achse auf Zylinderflaeche/Gerade und Punkt auf Vertex waren nativ
     `Invalid` (MapMode `Concentric`/`Translate` fuer Linien-/Punkt-Attacher "not implemented"),
     `create_datum` meldete trotzdem Erfolg; der Stufe-6-Test pruefte nur MapMode. Jetzt
     TwoPointLine/AxisOfCurvature an Kreisrandkante/Vertex + Zustandspruefung. FreeCAD 1.1
     schlaegt fuer Zylinderflaechen nur Traegheitsachsen vor (proportionsabhaengig, falsch bei
     Teilzylindern), daher die Kreisrandkante.
  2. Pocket/Groove/Subtractive Loft ohne Basis erzeugten nativ Material (Pocket 80 mm^3).
  3. Revolution N lieferte Volumen-0-Solid als Erfolg; Werkzeugvolumenpruefung `AddSubShape`.
  4. transformed an Knickpfad: OCC liefert ungueltige Shell, PartDesign still nur Segment 1.
  5. Doppelte path_edges -> Volumen ~0; Winkelsumme 450 -> falsches 90-Grad-Volumen;
     closed+2 Profile/second_length/through_all-Konflikt still ignoriert.
  6. Meldungen: "failed: Valid" -> "produced invalid BRep geometry"/"produced no shape";
     Kante als up_to_face-Ziel; Datum-Support aus fremdem Dokument.
  7. `measure` lieferte fuer Pocket-Ergebnisse (generische TopoShape) kein `center_of_mass`.
  Additiv: `partdesign_datum`-Ergebnis `attachment`; `path_edges` nimmt Kantenauswahlen.
  Kein Fehler: Ring-Loft "Failed to get shape of Section" in einer Probe kam vom `undo` im
  Probeskript nach einem abgelehnten Aufruf (machte das letzte Rechteck rueckgaengig).
- Geaendert: `freecad_addon/freecad_ai_bridge/partdesign_ops.py`, `view_ops.py`
  (`measure_object`), `src/freecad_mcp/server.py` (nur Docstrings), `tests/freecad_integration.py`
  (4 neue `test_stage12b_partdesign_*`, Stufe-6-Datumtest korrigiert), `tests/mcp_smoke.py`
  (`check_stage12b_partdesign_a`, Option `--stage12b-partdesign-a-only`, gemeinsamer 12b-Runner),
  CONTRACTS (Abschnitt 12b-2a), COVERAGE (I18-I26-Zeile, I19-I22, N10-N11), ACCEPTANCE, README,
  AGENTS (Aktueller Stand), CHANGELOG.
- Tests (finaler Code, je eigene frische GUI, TEMP-Konfig, raw=0, start_bridge.FCMacro;
  Hilfsskripte `files/start_gui.ps1`/`stop_gui.ps1`/`probe.py` im Session-Ordner
  `32c955a2-6a6d-4fb8-bcee-dc903c8529ad`, nicht im Repo):
  - Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`:
    **55/55**, Exit 0.
  - Native Suite (FREECAD_INTEGRATION_REPORT, Pattern test_*), GUI PID17100/9967: **67/67**
    (75,6 s), `%TEMP%/freecad-12b2a-native-a06a99a6f6a04269ad55d40e2bc5ab44/native.json`.
  - Frische GUI PID25152/9968, `$env:FREECAD_TEST_PORT='9968'; $env:FREECAD_MCP_ALLOW_RAW_PYTHON='0'`:
    `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`: Exit 0, **30/30**, 814 s,
    `%TEMP%/freecad-stage12-mcp-gevorlgy/report.json`; danach `--stage12b-sketcher-only`: Exit 0,
    2x PASS (je 1153 Aufrufe/82 Negativ), 169 s, `%TEMP%/freecad-stage12b-sketcher-mcp-ch_5mvil/report.json`;
    danach `--stage12b-partdesign-a-only`: Exit 0, **2x PASS** (je 3259 Aufrufe, 70 Negativfaelle,
    51 Bodies), 1157 s, `%TEMP%/freecad-stage12b-partdesign-a-mcp-kda_v3l8/report.json`.
  - Fruehere Laeufe in diesem Chat (nativ 63/66 wegen nicht recomputeter Spine in Alttests;
    Gate-Entwicklungslaeufe mit Testfehlern) zaehlen nicht als Nachweis. Ein Entwicklungslauf
    `freecad-stage12b-partdesign-a-mcp-7yh7n2dj` bestand bereits 2x mit schwaecheren Meldungs-
    erwartungen.
- Gate-Inhalt: Datum explizit (Ebene/Achse/Punkt mit Normalen-/Lage-Orakel), Supports auf
  Body-Features (Deckflaeche +Offset, Bohrungszylinder, Kante, Ecke +Offset, Teilzylinder einer
  90-Grad-Revolution) mit Undo/Redo und Negativfaellen; Pad 6 Seitenvarianten (Volumen+BBox),
  up_to_first, up_to_face (Pad-Flaeche, Datumebene, geneigte Datumebene 1250-250*tan20),
  Negativfaelle; Pocket 8 Varianten mit Boden-/Deckflaechenorakel, Bruecke up_to_first 4720
  vs through_all 4640, up_to_face Datumebene, Negativfaelle; Revolution 7 Varianten + H +
  Datumachse mit Pappus-Volumen und Sektorschwerpunkt, Negativfaelle; Groove 5 Varianten + H +
  Datumachse mit Verbundschwerpunkt, Negativfaelle; Loft 2/ruled/glatt, Ring offen ruled 450
  und geschlossen (Invarianten), Subtractive Loft 2/ruled analytisch, Negativfaelle; Sweep
  Gerade/Bogen je standard/frenet (Volumen+Schwerpunkt), Knick right/round, Teilpfad per
  Auswahl/Namen, Negativfaelle; Subtractive Pipe Gerade/frenet/Bogen/right/round, Negativfaelle;
  Save/Close/Reopen (51 Bodies identisch inkl. Tip-Eigenschaften, Datums geometrisch gleich),
  zweite Aenderung (Durchbruch, Wandflaechen) + Resave. Kanten/Flaechen nur ueber
  select_subelement/list_subelements. Negativfaelle je Lauf (Transkript Lauf 1): datum 7, pad 15,
  pocket 6, revolution 13, groove 4, loft 7, subtractive_loft 3, sweep 12, subtractive_pipe 3
  (= 70); 172 undo-Aufrufe. Jede Ablehnung prueft Objektliste/Tip/Tip-Eigenschaften/
  Masse unveraendert, jede Mutation Undo/Redo.
- Cleanup: eigene GUIs 12144, 28812, 15816, 23132, 25572, 17100, 25152 mit leeren Dokumenten
  beendet. **Auffaellig:** eigene GUI PID 320 (Port 9964, gestartet 2026-11-11 ~22:5x) zeigte
  direkt nach Start ein fremdes leeres Dokument "Unnamed" (nicht von mir angelegt) und war spaeter
  ohne mein Zutun beendet - passt zum offenen README-Punkt "Test-GUIs verschwanden". Danach
  keine FreeCAD-Prozesse, keine Listener 9960-9970. `git diff --check` sauber.
- Offene Punkte (nicht 12b-2a): 12b-2b; Zylinder-Datumachse ohne Kreisrandkante bleibt
  abgelehnt; Richtungsvorzeichen der Zylinderachse nicht zugesagt; Ursache "Unnamed"/
  verschwundene GUI weiter ungeklaert; Tag stage-12b1 auf origin fehlt.
- **Startauftrag naechster Chat: 12b-2b PartDesign** (Hole simple/counterbore/countersink/
  threaded ISO/UTS/Pitch/through_all + Negativ; Fillet/Chamfer gleich/zwei Abstaende; Thickness
  innen/aussen x arc/intersection; Draft Neutralebene/Pull; Linear/Polar/Mirrored alle Achsen/
  Ebenen/Datumreferenzen/Mehrfachoriginale; MultiTransform-Ketten; edit_feature Parameter- und
  Profilwechsel + ungueltige Parameter) nur nach Benutzerfreigabe. Gate
  `--stage12b-partdesign-b-only` im gemeinsamen 12b-Runner in `tests/mcp_smoke.py` ergaenzen,
  Helfer aus `check_stage12b_partdesign_a` (snap/reject/mutate/feature/span) wiederverwenden.
  Hinweis: nach jeder Ablehnung ist eine vorher geholte Auswahl veraltet (Rollback-Recompute) -
  Auswahl direkt vor dem Aufruf holen. `_feature_result` prueft Werkzeugvolumen nur fuer die acht
  12b-2a-Typen; fuer Dress-ups/Muster vorher nativ pruefen.

### 12b-1 Sketcher bestanden (2026-11-11)

- Status: **12b-1 bestanden**. Nur 12b-1 bearbeitet; 12b-2..12b-5, 12c/12d, W3-W5, 13/14 nicht
  begonnen. Stufe 12 weiterhin offen. Auf Benutzerauftrag (2026-11-11 22:00) `CHANGELOG.md`
  angelegt (Historie seit Erstveroeffentlichung, Regel in AGENTS), W1+W2+12b-1 gemeinsam
  lokal committet und mit annotiertem Tag `stage-12b1-2026-11-11` versehen. Push aus dem
  Agentenkontext nicht moeglich (interaktive Git-Anmeldung per GCM_INTERACTIVE=Never
  gesperrt, kein nutzbares Token); Push von `main` und Tag fuehrt der Benutzer aus.
- Benutzerentscheidungen 2026-11-11: XZ/YZ-Orientierung **beibehalten** und dokumentieren;
  Konflikt-/Redundanz-IDs **auf 0-basiert** (Migration in CONTRACTS); Punkt-Punkt-Abstand 0
  **ablehnen** (Coincident verwenden).
- Laufzeit frisch: FreeCAD 1.1.4 Build 20260928 (4fd3bf32...), Host .venv Python 3.10.11,
  mcp 1.30.0, 194 Tools, Bridge 0.11.0/Paket 0.1.0, raw_python_enabled=false.
- Produktionsfixes (Ursachen nativ mit freecadcmd in
  `%TEMP%/freecad-12b1-diag-b98f54edf23e4db6a590b261b2f57c4e` verifiziert):
  1. ObjectXY-Attachment an Datum: `AttachmentSupport=[(datum, [])]` wird von FreeCAD 1.1
     still verworfen -> `[""]`; Pruefung, dass Support gesetzt ist.
  2. Solver-IDs 0-basiert (`ConflictingConstraints` usw. sind 1-basiert).
  3. `geometry_ops._Revisions` ignoriert `FullyConstrained` an Sketches: `solve()` in
     `sketch_info` schrieb das Flag und machte jede ausgegebene Auswahl "stale".
  4. Externer Index: `len(ExternalGeometry)` zaehlt Quellobjekte, nicht Kanten ->
     `_external_count`; vorher falscher `external_index` und abgelehntes Loeschen.
  5. `SketchObject.extend` aendert Boegen in place ohne Undo-Eintrag (Undo wirkungslos, Redo
     wendete aeltere Aenderung an) -> `_record_geometry` (Geometry neu zuweisen) vor
     extend/trim/fillet.
  6. Bogen-extend nativ in rad -> Umrechnung mm/Radius gemaess Vertrag.
  7. Vorvalidierung aller Erzeuger/Constraints/Edits vor Mutation (Liste in CONTRACTS
     "12b-1"); Trim-Pick muss auf Kurve liegen (entfernter Pick: C++-Ausnahme/Absturz).
  Additiv `sketch_info`: point, parameter_range, Ellipsenachsen, B-Spline-Pole,
  external_geometries, attachment.placement. MCP-Docstrings angepasst.
- Geaendert: `freecad_addon/freecad_ai_bridge/sketcher_ops.py`, `geometry_ops.py`
  (_Revisions), `src/freecad_mcp/server.py` (nur Docstrings), `tests/freecad_integration.py`
  (3 neue `test_stage12b_sketcher_*`), `tests/mcp_smoke.py` (`check_stage12b_sketcher`,
  Option `--stage12b-sketcher-only`), CONTRACTS/COVERAGE/ACCEPTANCE/README/AGENTS.
- Tests (finaler Code, je eigene frische GUI, TEMP-Konfig, raw=0, start_bridge.FCMacro;
  Hilfsskripte `files/start_gui.ps1`/`stop_gui.ps1` im Session-Ordner, nicht im Repo):
  - Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`:
    **55/55**, Exit 0.
  - Native Suite (FREECAD_INTEGRATION_REPORT, Pattern test_*), GUI PID3876/9968:
    **63/63** (37,4 s), `%TEMP%/freecad-12b1-native-0bd0130cfe9e4e7091573670de8193d6/native.json`.
  - `$env:FREECAD_TEST_PORT=<port>; $env:FREECAD_MCP_ALLOW_RAW_PYTHON='0';
    .venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12b-sketcher-only`:
    GUI PID27076/9967 Exit0, 2x PASS, `%TEMP%/freecad-stage12b-sketcher-mcp-y4hkztul/report.json`
    (je Lauf 1153 Aufrufe, 82 Negativfaelle, 23 Skizzen); erneut auf GUI PID27488/9969
    nach `--stage12-only`: Exit0, 2x PASS, `%TEMP%/freecad-stage12b-sketcher-mcp-61s_xxz7/report.json`.
  - `--stage12-only` GUI PID27488/9969 (frisch): Exit0, **30/30**, 363 s,
    `%TEMP%/freecad-stage12-mcp-j43nqsr9/report.json`.
  - Fruehere Gate-Laeufe in diesem Chat scheiterten an Testfehlern (Sortierung/Toleranz
    1e-9 statt Solverkonvergenz ~2e-9) bzw. deckten Fixes 3-6 auf; nicht als Nachweis zaehlen.
- Gate-Inhalt: Ebenen XY/XZ/YZ+Offset mit globalen Vertex-Orakeln und Undo/Redo der
  Erzeugung; alle 11 Geometrie-Varianten (inkl. construction, offen/geschlossen) mit Orakel
  und Undo/Redo; 17 Geometrie-Negativfaelle; Edit (move/construction/delete/value/mode/
  delete_constraint); jede Constraint-Variante eigene Skizze mit DoF-Delta und
  Geometrieorakel (Tangent Kante/Endpunkt, Perpendicular Linie/Kreis, Equal Linie/Kreis-Bogen,
  Symmetric Linie/Punkt, Lock Ursprung/Achse/frei, Radius Kreis/Bogen, Diameter,
  PointOnObject Kreis/Achse/Linie, Abstaende inkl. vorzeichenbehafteter between);
  Diagnose conflicting=[0, 1]/redundant=[1], inaktiv/reaktivieren; External plain/defining/
  intersection, stale Auswahl, Flaeche abgelehnt; FlatFace/ObjectXY/Detach mit Orakel;
  Trim Linie/Kreis, Extend Linie/Bogen, Fillet 3 Modi + Linie-Bogen, Copy/Clone, Mirror
  Achse/Punkt; Profil DoF0 ohne Block; Save/Close/Reopen (22 Skizzen identisch) und
  zweite Aenderung + Resave. Jede Ablehnung prueft Objektliste und sketch_info unveraendert.
- Cleanup: alle eigenen GUIs (23200, 20088, 10584, 17828, 25988, 28048, 27076, 3876, 27488)
  mit leeren Dokumenten beendet; keine FreeCAD-Prozesse, keine Listener 9960-9970.
  `git diff --check` sauber. Fremde Prozesse nicht angefasst (keine liefen).
- Offene Punkte (nicht 12b-1): Ellipsen-Equal, beliebige Spline-Bearbeitung, Trim gegen
  Achsen ausserhalb Vertrag; 12b-Gates erst in 12b-5 in `--stage12-only` aufnehmen.
- **Startauftrag naechster Chat: 12b-2a PartDesign** (Datum/Pad/Pocket/Revolution/Groove/
  Loft/Pipe) nur nach Benutzerfreigabe; Variantenliste im Plan-Eintrag unten. Laufzeit frisch
  pruefen, eigene GUI (Port != 9875/9876), Gate `--stage12b-partdesign-a-only` analog zu
  `check_stage12b_sketcher` (reject/mutate/same-Helfer wiederverwenden).

### Stufe 12b Einzelvarianten-Audit: Plan (12b-1 umgesetzt, Rest offen) (2026-11-11)

- Status: **nur Plan**, dem Benutzer vorgelegt; keine Code-/Doku-Aenderung ausser
  diesem Eintrag, keine GUI gestartet, kein Commit. 12c/12d/W3-W5/13/14 nicht begonnen.
- Methode (reproduzierbar, nur lesend): Schemas aus `server.mcp.list_tools()` (194 Tools,
  Enums/Literal/Discriminator) gegen alle Transkripte des letzten gruenen
  `--stage12-only`-Laufs `%TEMP%/freecad-stage12-mcp-1zq1ors5/1/<gate>/mcp-transcript.json`
  (W2, FreeCAD 1.1.4) ausgewertet; String-"Enums" aus Addon-Code
  (`partdesign_ops._EXTRUSION_TYPES`/`_configure_rotation_axis`/`_configure_pipe`/`hole`/
  `thickness`, `part_ops.sweep/offset_2d/mirror_object`, `assembly_ops.JOINT_TYPES`).
  Contracts-Gate (mcp_smoke.py:24-226) hat kein Transkript und wurde per Code gelesen.
- Kernbefund: **60 von 194 Tools werden in keinem aktuellen MCP-Gate aufgerufen**
  (davon `execute_python` nur als Normalmodus-Negativtest). Fach-Gates sketcher/
  partdesign/part (mcp_smoke.py:558/658/753) enthalten **kein Undo/Redo**; Save/Reopen ja.
  Contracts-Batch erzeugt Kegel/Torus/Part-Chamfer nur mit `isValid`/`volume>0` und
  fest codierten `Edge1`/`1` -> zaehlt nicht als V-Nachweis.
- Legende: J = MCP-Beleg (Gate), T = teilweise (nur positiv bzw. ohne Edit/Negativ),
  F = fehlt per MCP (ggf. nur nativ). Fuer V braucht jede Variante positiv +
  ungueltig/Grenze + (bei Mutation) Edit/Rollback; Undo/Redo und Save/Reopen je Gate.

Variantenliste und Ist-Abdeckung je Gruppe:

- **Sketcher I05-I17/N08-N09** (Gate `sketcher` + Profile A1/A2/A5):
  - create_sketch: XY T (default), XZ T (A2/A5), Offset T (10/30/48), **YZ F**, Body-Container T,
    ungueltige Ebene F.
  - Geometrie: line T, rectangle T, circle T, polygon close=True T; **polygon offen, arc,
    ellipse, bspline, point, slot F**; construction=True F; Negativ (r<=0, degeneriertes
    Rechteck, <2 Punkte, Slotlaenge 0) F.
  - Bearbeitung: set_constraint_value T; **move_point, set_construction, delete_geometry,
    delete_constraint, set_constraint_mode (driving/active) F**.
  - Constraints: horizontal J (inkl. Duplikat-Negativ mit exaktem Rollback), vertical T,
    lock T (Punkt 1/3), length T+Edit, distance_x/_y T (A1/A2), radius T;
    **coincident, tangent (ohne/mit Punkten; nur ein point_idx = Fehler), perpendicular,
    parallel, equal (Linie/Radius), symmetric (Linie/Punkt), block, distance,
    distance_x/y_between, angle, angle_to_axis, diameter, point_on_object F**.
  - Referenzen/Zeichnen: add_external T (Kante), defining/intersection F, delete_external T,
    set_attachment FlatFace T, **ObjectXY/support_name F**, trim F, extend T, fillet T
    (trim/create_corner nur Default), copy T (clone=True F), mirror T (Linie; Punkt F).
  - Diagnose: Konflikt-Rollback J; Redundanz-/Teilredundanz-IDs per MCP F; Undo/Redo F.
- **PartDesign I19-I26/N10-N13** (Gate `partdesign` + A1/A2/A5):
  - datum: plane explizit T; **axis, point, Supports (Ebene/Zylinderflaeche/Linie/Vertex),
    ungueltige Art/Support F**.
  - pad: dimension T; **symmetric, reversed, two_lengths, up_to_first, up_to_face F**;
    Negativ (Laenge<=0, symmetric+up_to_*, fehlendes/fremdes Ziel) F.
  - pocket: dimension T (A1); **through_all, up_to_first, up_to_face, two_lengths,
    symmetric, reversed F**.
  - revolution: V/360 T + Winkel-Edit; **H, N, Datumachse, reversed, symmetric,
    second_angle, Negativ F**. groove: **alle Varianten F**.
  - loft/subtractive_loft: **alle F** (ruled, closed, solid=False-Ablehnung, <2 Profile).
  - sweep/subtractive_pipe: **alle F** (standard/frenet, transformed/right/round, path_edges).
  - hole: counterbore T, through_all T; **simple, countersink, threaded ISO/UTS/Pitch,
    Negativ F**.
  - fillet: nur Negativ (stale Face999, A2); **Positiv F**; chamfer gleich/zwei Abstaende F;
    thickness inside/outside x arc/intersection F; draft Neutralebene/Pull F.
  - Muster: polar Y/360 T + Anzahl-0-Negativ (A2); **X/Z, Datumachse, Teilwinkel,
    Mehrfachoriginale F**; linear_pattern F; mirrored F; multi_transform mirrored XZ +
    linear X T + Laenge-0-Negativ; **polar-Schritt, uebrige Achsen/Ebenen F**.
  - edit_feature: Parameter depth/angle T; **Profilwechsel, ungueltiger Parameter F**.
- **Part I27-I31/N14-N15** (Gate `part` + contracts/geometry/A3):
  - Primitive: box J, cylinder T (Teilwinkel F), sphere T, **cone/torus nur Batch-isValid**;
    analytische Volumen + Negativ (Mass<=0) F.
  - Booleans: fuse T, cut T, **common F**; leere/ungueltige Ergebnisdiagnose zu pruefen.
  - part_fillet T (revisionsgepruefte Kante), **part_chamfer F** (nur Batch Edge1).
  - Transform: set_placement T, move_object T (Batch); **rotate_object X/Y/Z/kombiniert,
    scale_object, mirror_object XY/XZ/YZ + ungueltige Ebene F**.
  - N14: wire closed T (offen F), face T (Loecher F), extrude Flaeche->Solid T
    (Draht->Flaeche F), **revolve F**, loft solid T (**ruled/closed/solid=False F**),
    **sweep (frenet, 3 Transitions) F, shell F, solid F (sechs Flaechen; offene Shell
    Negativ)**.
  - N15: section T, split Ebene T + Negativ ausserhalb J (**Schneidkoerper F**),
    offset_2d/offset_shape nur join=arc T (**tangent/intersection/fill F**),
    validate/refine/repair T, **sew F** (0,005-Gap bei 0,001 offen / 0,01 Solid).
- **Assembly-Gelenkvarianten N18** (A4, 2x267): alle fuenf Typen J (DoF 0/1/1/2/3,
  geometrische Connectoren, Reopen/Edit); Limits revolute/slider/cylindrical J,
  set_joint min>max-Negativ J, suppressed J, offset*_rotation T;
  **offset*_position, set_joint-Offset-Edit, Limits an Fixed/Ball (Ablehnung),
  einseitige Limits F**. Migration alter ViewProvider bleibt separater offener Punkt.
- **Draft N20** (Gate `draft`, 2x182): sieben Elementarten J (create/edit, Negativ,
  Undo/Redo, Reopen); ortho J; polar Achse Z J, Null-Achse-Negativ J;
  **polar X/Y/schraeg, Teilwinkel, count-Grenzen 1/1000, ortho-Gesamtgrenze 1000,
  Quaternion je Elementart T/F** (je Art zu verifizieren).
- **Mesh/Austausch N21/I34-I35** (Gate `mesh_exchange`, 2x142): create/inspect/repair/
  from_shape/to_shape(shape/solid) J; STEP AP214/AP242 J, AP203-Negativ J, STL ascii/
  binary J, OBJ/DXF/SVG Export+Import J; **mesh_repair Flags=false, area_tolerance,
  from_shape Deflection-Grenzen, to_shape tolerance F**; Legacy `export_obj` F.
- **Weitere nie aufgerufene Matrix-Tools** (nicht in obigen Gruppen): `close_document`/
  `save_document` (I02 Altpfad), `screenshot`/`set_view`/`fit_view` (I32 Altpfad),
  `cancel_job` (N16), `techdraw_scrub_edges`. Zuordnung in 12b-4/12b-5.
- **Kriterienzuordnung**: N19/A5 und A1-A3 (plus A4/N01-N07) werden bisher nur
  pauschal je Gate belegt. Ziel: jede Bullet-Anforderung aus ACCEPTANCE A1-A5 und
  jede N01-N07-Pruefzeile auf konkrete Assertion (mcp_smoke Zeile) + Transkriptschritt
  abbilden; Luecken als Testergaenzung.

Feste Teilstufen (je eigenes Gate, je Lauf zweimal, eigene GUI, raw aus,
Transkript + Snapshot-Rollbackvergleich, Undo/Redo, Save/Reopen + zweiter Edit,
Kanten/Flaechen nur via select_subelement/list_subelements):

- **12b-1 Sketcher** `--stage12b-sketcher-only` (`check_stage12b_sketcher`).
- **12b-2a PartDesign Datum/Extrusion/Rotation/Loft/Pipe** `--stage12b-partdesign-a-only`.
- **12b-2b PartDesign Hole/Dress-up/Muster/Edit** `--stage12b-partdesign-b-only`.
- **12b-3 Part** `--stage12b-part-only` (Primitive/Booleans/Transform + N14/N15).
- **12b-4 Assembly/Draft/Mesh/Austausch/Altpfade** `--stage12b-misc-only`.
- **12b-5 Kriterienzuordnung** A1-A5/N19/N01-N07 als Tabelle in COVERAGE/ACCEPTANCE,
  Luecken in bestehende Gates; danach alle 12b-Gates in `--stage12-only` aufnehmen
  und Gesamtlauf auf frischer GUI.
- Abbruchregel: Fehlt eine Pflichtvariante in FreeCAD 1.1.4 nativ, Zeile blockiert
  melden und Benutzerentscheidung einholen, nicht streichen.
- Startauftrag (historisch): 12b-1 wurde freigegeben und ist bestanden (Eintrag oben).

### W2 abgeschlossen: FreeCAD 1.1.4 ist Referenzlaufzeit (2026-11-11)

- Status: **W2 bestanden**, README-Checkliste abgehakt. Kein Commit/Push/Tag.
  Fortsetzung des Eintrags darunter (Implementierung/Befunde vom 2026-11-10).
- Frisch ermittelt 2026-11-11: FreeCAD 1.1.4 Build 20260928 (einzige Installation,
  1.1.1 deinstalliert), venv mcp 1.30.0, Host Python 3.10.11, 194 Tools,
  Bridge 0.11.0, Paket 0.1.0, raw_python_enabled=false.
- Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`:
  **55/55**, Exit 0.
- Abschlusslauf finaler Code, je neue eigene GUI mit TEMP-Konfig, raw=0, sofort
  nach ready.json: `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`
  Root `%TEMP%/freecad-w2-close-cf9681f325ec454399a0c05afa26c8b2/gui1|gui2`:
  - GUI PID2952/9991: Exit0 **30/30**, 1152 s (Maschine belastet),
    `%TEMP%/freecad-stage12-mcp-ibjehdxy/report.json`.
  - GUI PID20060/9992: Exit0 **30/30**, 298 s, `%TEMP%/freecad-stage12-mcp-1zq1ors5/report.json`.
  Capabilities in beiden: draft_modeling/mesh_editing/structured_exchange/
  step.schema_selection=true, tested_versions [1.1.1, 1.1.4]. Aufrufe je Lauf
  Dokument121 Geometrie112 Sketcher52 PartDesign29 Part29 A1=64 A2=65 A3=104
  A4=267 TechDraw10a46 A5=125 Draft182 MeshEx142; einmal A3=105 durch einen
  zusaetzlichen get_job-Poll (zeitabhaengige Warteschleife mcp_smoke.py:1261).
- Zusammen mit 2026-11-10: native Suite finaler Code 2x 60/60, 11a/11bc einzeln
  bestanden, 3+2 frische GUIs `--stage12-only` je 30/30 (drei vor, zwei nach der
  Capability-Aenderung). Fresh-GUI-Erstlauf jetzt stabil.
- Entscheidung W2: nur FreeCAD 1.1.4 zugesagt; 1.1.1 "frueher geprueft", nicht
  mehr nachgetestet. Capabilities melden technisch weiter fuer beide Patches
  (TESTED_PATCH_VERSIONS), andere Patches false.
- Doku: README Versionstabelle (1.1.4 zugesagt), Roadmap-Kopf, Checkliste W2;
  COVERAGE-Kopf; ACCEPTANCE Stufe 11 auf 1.1.4; CONTRACTS (2026-11-10);
  AGENTS Kurzstatus.
- Cleanup: beide eigenen GUIs mit leeren Dokumenten via CloseMainWindow beendet.
  Eine Benutzer-GUI (PID10616, Port 9875, gestartet 07:32) war waehrend des Laufs
  offen und wurde nicht angefasst. Keine eigenen Listener 9940-9999 uebrig.
- **Startauftrag naechster Chat: Stufe 12b** (Einzelvarianten-Audit) laut AGENTS-
  Reihenfolge W1 -> W2 -> 12b -> 12c -> 12d, nur auf ausdruecklichen Auftrag.
  Laufzeit FreeCAD 1.1.4. Offene Hinweise: Migration bereits fehlerhaft gespeicherter
  Assembly-Joint-ViewProvider (12a), Addon-Installation/Update (12c).

### W2 FreeCAD 1.1.4 Referenzlaufzeit - implementiert, Abschlusslauf offen (2026-11-10)

- Status (historisch): pausiert, am 2026-11-11 abgeschlossen (siehe oben).
  Laufzeit: FreeCAD 1.1.4 Build 20260928 (Commit 4fd3bf32...), venv mcp 1.30.0.
- Befund 1 Draft-Wire-Undo (Ursache verifiziert in `Mod/Draft/draftobjects/wire.py`):
  `Wire.onChanged` setzt bei Start/End `Points[0|-1] = Placement^-1 * Start|End`
  mit dem gerade gueltigen Placement; Undo/Redo/Abort stellen Properties in
  unbestimmter Reihenfolge wieder her -> Endpunkt um Placement-Delta verschoben.
  Fix: `transactions.draft_wire_snapshot`/`repair_draft_wire_endpoints` (nur exakte
  Signatur: Placement UND Endpunkt durch Restore geaendert, Punkt == altes
  Placement^-1*Endpunkt), eingesetzt vor recompute in `view_ops.undo/redo` und im
  Rollback von `document_transaction`. undo/redo melden additiv
  `draft_wire_endpoint_repairs`. Reparatur griff real in 3 von 6 frischen Laeufen.
- Befund 2 Aktivdokument springt (Ursache verifiziert per Trace-Makro und Qt-Messung):
  Ist das Hauptfenster kurz inaktiv (Fortschrittsdialog bei open/save in frischer
  Vordergrund-GUI), sperrt Qt MDI-Umschaltung (`currentSubWindow` bleibt, alle
  APIs inkl. setActiveWindow/setActiveSubWindow wirkungslos); bei Reaktivierung
  setzt FreeCAD ActiveDocument asynchron auf das alte Tab. Benutzerentscheidung
  **Variante B**: Aktivdokument = GUI-eigener Zustand, keine Fokus-Eingriffe.
  `capture_view` liefert additiv `active_document_before`/`active_document`;
  mcp_smoke geometry prueft before==after statt spaeterem inspect_document
  (geometry jetzt 112 statt 113 Aufrufe); Draft-Gate vergleicht Fremddokument
  ohne Feld `active`. Beleg: in einem Lauf 7/14 Captures mit Main schon vor Aufruf.
- Capabilities: `operations.TESTED_PATCH_VERSIONS=("1.1.1","1.1.4")`; draft_modeling,
  mesh_editing, structured_exchange, step.schema_selection, techdraw_drawings und
  tested_versions draft/mesh/exchange/techdraw_pages daraus. Native Test prueft das.
  Entscheidung (AGENTS-Default): nur 1.1.4 zusagen, 1.1.1 "frueher geprueft"
  (lokal deinstalliert, nicht nachtestbar) - README-Tabelle noch NICHT umgestellt.
- Geaendert: transactions.py, view_ops.py, geometry_ops.py, operations.py,
  tests/freecad_integration.py (neuer Test test_w2_draft_wire_unordered_restore_repair
  + Capability-Asserts), tests/mcp_smoke.py, docs/CONTRACTS.md (capture_view,
  Draft-Repair, 11a/11b/11c auf 1.1.1+1.1.4). Versionen unveraendert 194/0.11.0/0.1.0.
- Tests (alle eigene frische GUIs, TEMP-Konfig, raw=0, start_bridge.FCMacro):
  - Hosttests `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"`:
    55/55 (zuletzt nach Capability-Aenderung).
  - Native Suite finaler Code 2x **60/60** (141 s/119 s), Root
    `%TEMP%/freecad-w2-native-final-f65990eb4e094a4d92ea4a6a1b1706e4/run1|run2/native.json`.
  - `--stage12-only` vor Capability-Aenderung, Code mit before/after: 3 frische GUIs
    je **30/30** direkt nach ready (`freecad-stage12-mcp-r6f9w3hg`, `-7bx6xynz`,
    `-qzzp5i1m`; 352/511/735 s, Maschine zuletzt langsamer).
  - Finaler Code, frische GUI PID23912/9985 (`%TEMP%/freecad-w2-mcp-final-f2451f6493e740fa86cab584562a7600`):
    `--stage11a-only` Exit0 success, `--stage11bc-only` Exit0 success
    (`freecad-stage11bc-mcp-lhitjrtr`), Capability-Asserts auf 1.1.4 bestanden.
    `--stage12-only` bei 19/30 PASS ohne Fehler **abgebrochen** (Pause).
- Cleanup: Lauf gestoppt, GUI 23912 mit Prozessbaum beendet (Testdokumente nur
  in dieser TEMP-GUI, ungespeichert verworfen). Keine FreeCAD-Prozesse/Listener.
  Diagnose-Artefakte: `%TEMP%/freecad-w2-trace-c11865b518454f5cbf5ad0d1196702cc`
  (diag_bridge.FCMacro, trace.jsonl), `%TEMP%/freecad-w2-diag-*`.
- **Startauftrag (Fortsetzung W2):** AGENTS/memory lesen, Laufzeit frisch pruefen.
  1) Hosttests. 2) Frische GUI (raw=0, eigener Port) und `--stage12-only` mit
  finalem Code komplett 30/30 (ggf. 2 GUIs). 3) README-Versionstabelle: 1.1.4
  Referenz/zugesagt, 1.1.1 "frueher geprueft"; README Z.423 und COVERAGE Kopf
  (Stufe 11 jetzt auch 1.1.4); Checkliste W2 abhaken. 4) memory abschliessen,
  Startauftrag 12b. Keine Rueckfrage noetig ausser bei neuen Fehlern.

### W1 MCP-SDK abgesichert, abgeschlossen (2026-11-10)

- Status: W1 bestanden (Benutzerentscheidung nach Befundvorlage). Nur W1 bearbeitet,
  kein W2/Stufe 12. Kein Commit/Push/Tag. Basis HEAD f1ca258.
- Aenderungen: pyproject `mcp[cli]>=1.30.0,<2` (vorher `>=1.27.1` ohne Obergrenze).
  Projekt-venv `.venv\Scripts\python.exe -m pip install "mcp[cli]==1.30.0"`: nur
  mcp 1.27.1->1.30.0 geaendert (pip-freeze-Diff), uebrige Pakete gleich (pydantic
  2.13.4, anyio 4.13.0, starlette 1.0.1, httpx 0.28.1). Keine globale Installation.
  Kein Produktionscode geaendert. Doku: README-Checkliste W1, CONTRACTS SDK-Anforderung,
  AGENTS Kurzstatus. Hinweis: venv enthaelt ein altes editable `freecad-mcp-server`
  auf `d:\proj\freecad\ai_server`; Server/Harness laufen ueber PYTHONPATH=src.
- Changelog 1.27.2/1.28.0/1.28.1/1.29.0/1.29.1/1.30.0 (GitHub Releases) geprueft:
  Brueche nur HTTP/SSE-Redirects, Streamable-HTTP-Idle-Sessions, OAuth-Issuer,
  Deprecations WebSocket/experimental tasks - alles hier ungenutzt (stdio, FastMCP,
  Image, structured_output). Relevant waren #3086 Toolnamen, #3352 Settings,
  #3377/#3396 Output-Schema-$ref: Nachweis durch Schemavergleich: alle 194 Tools
  (Description/Input/Output/Annotations) unter 1.27.1 und 1.30.0 byteidentisch,
  SHA256 685F2389...712C (`schemas-1.27.1.json` = `schemas-1.30.0.json`).
- Hosttests: `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py" -v`
  **55/55, 4,121 s, Exit 0**, keine Warnungen.
- Laufzeit frisch ermittelt: FreeCAD **1.1.4** Build 20260928, Commit
  4fd3bf320d9566a27e60069fc8387448aaa3a094, native Python 3.11.14, Pfad
  `C:/Program Files/FreeCAD 1.1/bin/freecad.exe`. **1.1.1 ist lokal deinstalliert**
  (Registry nur noch FreeCAD 1.1.4) - 1.1.1 kann hier nicht mehr nachgeprueft werden.
  Host Python 3.10.11, Windows 10.0.26200. Bridge 0.11.0, Paket 0.1.0, 194 Tools.
- GUI-Start (je eigene neue TEMP-Konfiguration, ohne INTEGRATION_*):
  `FREECAD_TEST_PORT=<port>`, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`,
  `FREECAD_TEST_READY=<R>\ready.json`, `freecad.exe --user-cfg <R>\user.cfg
  --system-cfg <R>\system.cfg tests\start_bridge.FCMacro`; ready.json bestaetigt
  PID/Port/1.1.4/Workspace-Addon. MCP: `$env:FREECAD_TEST_PORT=<port>;
  $env:FREECAD_MCP_ALLOW_RAW_PYTHON='0'; .venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`.
- Ergebnisse `--stage12-only` (alle Berichte `%TEMP%/freecad-stage12-mcp-<id>/report.json`):
  - GUI#1 PID18316/9956 (R1 `%TEMP%/freecad-w1-gui-c9c3f2c4a3ad4c829e643d8ca62d0f9e`):
    a) 1.30.0 Erstlauf: Exit1, run1 13 Gates ok, **draft** fail (`sd6k7hp1`):
       nach undo nur letzter Wire-Punkt um -(Placement-Delta 3,3,3) verschoben,
       (10,5,0)->(7,2,-3), Laenge 14,690 statt 15.
    b) 1.27.1 (TEMP-venv, exakt alte freeze): Exit0 **30/30** (`9svppey5`).
    c) 1.30.0 Wiederholung: Exit0 **30/30**, 5:37 (`ro93_t1j`) - **W1-Abnahmelauf**.
       mcp_sdk_version 1.30.0, raw_python_enabled=false, Aufrufe je Lauf
       normal_mode/contracts ok, Dokument121 Geometrie113 Sketcher52 PartDesign29
       Part29 A1=64 A2=65 A3=104 A4=267 TechDraw10a46 A5=125 Draft182 MeshEx142
       (identisch zu 12a). Capabilities draft/mesh/exchange weiter false (W2).
  - GUI#2 PID8052/9957 frisch, 1.30.0: Exit1 nach 3 Gates, **geometry**
    mcp_smoke.py:533 Fremddokument nach 7x capture_view nicht mehr aktiv (`sh9qo5ki`).
  - GUI#3 PID10936/9958 frisch, **1.27.1**: identischer Fehler Z.533 (`d_663qwq`).
  Bewertung: Erstlauf auf frisch gestarteter 1.1.4-GUI instabil, **SDK-unabhaengig**
  (1.27.1 gleich). Vermutung: verspaetete Qt/MDI-Aktivierung ueberschreibt die
  Aktivdokument-Wiederherstellung in geometry_ops.capture_view; Draft-Wire-Undo
  End/Placement-Reihenfolge. Nicht behoben, Eingangsbefund fuer W2.
- Evidenz D=`%TEMP%/freecad-w1-e0b6262cd6934eb28dd4d51ff743202d`: pip-freeze-before/
  after, schemas-*.json, dump_schemas.py, hosttests.txt; Logs stage12*.log in R1-R3.
  TEMP-venv mit 1.27.1 nach Vergleich geloescht.
- Cleanup: alle drei eigenen GUIs vor Stopp per get_document_state leer
  (documents={}), dann per CloseMainWindow beendet; danach keine FreeCAD-Prozesse,
  keine Listener 9950-9960. Fremde Prozesse: Benutzer-Installation von 1.1.4 war
  durch dotPeek (CWD im alten bin) blockiert; nur PID25596 mit Zustimmung beendet.
- **Startauftrag W2:** AGENTS/memory lesen; FreeCAD 1.1.4 frisch ermitteln.
  Zuerst Fresh-GUI-Erstlauf-Befund klaeren (geometry Z.533 capture_view-Aktivierung,
  draft Wire-Undo) mit mehreren frisch gestarteten GUIs; danach native Suite und
  alle MCP-Gates inkl. 11a-11c auf 1.1.4 doppelt, dann Capabilities/tested_versions.
  1.1.1-Zusage entscheiden (lokal nicht mehr installiert).

### Wartungsplan W1-W5 angelegt, nichts implementiert (2026-11-10)

- Plan in AGENTS.md (Abschnitt Wartungsplan W). Git sauber, HEAD f1ca258.
- Frisch ermittelt: PyPI mcp 2.3.0 aktuell, letzte 1.x 1.30.0; venv 1.27.1;
  pyproject `mcp[cli]>=1.27.1` ohne Obergrenze (Bruchrisiko). FreeCAD 1.1.4
  (2026-09-28) letzter 1.1.x-Patch mit FCStd-Sicherheitsfixes; 26.3 RC2,
  Final fuer November geplant. Lokal nur `C:/Program Files/FreeCAD 1.1`;
  Benutzer installiert 1.1.4 gerade.
- Code-Fakten: nur `techdraw_scrub_edges` braucht 1.1.4-API (scrubEdges);
  Capabilities draft_modeling/mesh_editing/structured_exchange/step
  schema_selection melden nur auf exakt 1.1.1 true (operations.py, reine
  Anzeige, keine Sperre). README markiert dies jetzt.
- Startauftrag: W1, danach W2. Keine Laufzeit/Verbindung voraussetzen.

### Stufe 12a implementiert/geprueft; Gesamtabnahme offen (2026-10-10)

- Auftrag: Stufe 12 implementieren und pruefen, nicht nur planen. Feste Teilgates:
  12a Normalmodus/Referenzregression/konkrete Restoreluecken; 12b vollstaendiger
  V-Einzelvarianten-Audit samt Doppel-MCP; 12c isolierte Addoninstallation/Update/
  Neustart und kontrollierter Prozessverlust; 12d Kriterienaudit/Gesamtfreigabe.
  12a-Nachweise unten bestanden; 12b-12d offen, **Stufe 12 nicht abgeschlossen**.
  Kein FEM/CAM/BIM, kein Commit/Push/Tag/Release, keine Benutzerinstallation geaendert.
- Produktionsfixes: geometry_ops.capture_view sichert Fremddokumentkamera,
  pausiert deren Animation und restauriert Kamera/Aktivierung nach GUI-Updates.
  Der kombinierte Lauf hatte erst Aktivdokument-, dann Fremdkameraaenderungen
  gezeigt; fokussiert zweimal113 und danach mehrere komplette Doppelruns bestanden.
  assembly_ops.create_joint instanziiert jetzt den nativen ViewProviderJoint.
  Neue V-Fixtures fanden nach FCStd-Reopen/Recompute den vorherigen Fehler
  "'int' object has no attribute 'redrawJointPlacements'". Native Joint-Erzeugung
  ohne GUI-Proxy war Ursache. Fix am Erzeuger, keine FreeCAD-Installation editiert.
  Migration bereits fehlerhaft gespeicherter Gelenke bleibt offen.
- Harness: mcp_smoke --stage12-only fuehrt 15 vorhandene Gates zweimal aus,
  mit checkpoint-report/failure und Host-/Serverprovenienz; security-only
  ermoeglicht zwei Normalmoduslaeufe aus einem TEMP-installierten Hostpaket.
  --stage9-only erzeugt jetzt wirklich alle fuenf Joint-Fixtures; die alte
  feste Ergebnisliste war kein MCP-Nachweis. Geometrische Connectorauswahl,
  DoF/Referenzen/Kollision/Suppression/Undo/Redo/ungueltige unveraenderte
  Mutationen/Save/Reopen/zweiter Edit/Recompute/Resave, zweimal267 Fachaufrufe.
  A4-Rollback-Placementvergleich allein 1e-12 abs/0 rel statt exakter Floats,
  alle anderen Felder exakt. Beobachtetes Rauschen ca.4,4e-15; G/X unveraendert.
  test_connection_security exakter Opt-in; freecad_integration native ViewProvider-
  Regression. start_bridge meldet Python/PID/Pfade/Hashes, optional TEMP-Addonpfad.
- Beruehrt: assembly_ops.py, geometry_ops.py, test_connection_security.py,
  freecad_integration.py, mcp_smoke.py, start_bridge.FCMacro, README, CONTRACTS,
  COVERAGE, ACCEPTANCE, memory. Versionen unveraendert:194 Tools/Bridge0.11.0/Paket0.1.0.
- Frisch ermittelt: Windows10.0.26200; FreeCAD1.1.1 Build20260414/Commit
  0108fd4b4850cc46e625b60e53cea7a7bbe69f8d, native Python3.11.14; Host
  D:/Proj/FreeCad/FreeCad_MCP_Server/.venv/Scripts/python.exe, Python3.10.11,
  MCP1.27.1. Eigene GUIs mit TEMP-user/system-cfg, ports9950..9955, raw=0.
  Eine fremde GUI PID29592/9875 wurde nicht veraendert/gestoppt. Mehrere eigene
  GUIs verschwanden zwischen Laeufen ohne geklaerte Ursache; zuletzt 3744/9953.
  Kein bestandener Prozessverlusttest daraus abgeleitet. Keine alte PID voraussetzen.
- Aktuelle Hostregression: `.venv\Scripts\python.exe -B -m unittest discover
  -s tests -p 'test_*.py' -v`:55/55,2,913s,Exit0. Editor keine Fehler in fuenf
  geprueften Pythondateien; abschliessendes diff-check siehe weiteren Eintrag.
- Native nach beiden Produktionsfixes: Makro mit FREECAD_INTEGRATION_PATTERN=test_*
  und TEMP-report,59/59,25,915s,Exit0; loaded-module-Pfade/Hashes enthalten.
  Root R=`%TEMP%/freecad-stage12-34e1d64b195946908877e8697550cb76/`;
  `R/native-final.json`, `R/native-final-ready.json`, own PID22176/9954.
  Vorheriger native-full.json59/59 ist Vor-Fix-Beleg, nicht finales Ergebnis.
- Finaler aktueller MCP-Doppelrun: neue reine GUI PID26388/9955, raw=false,
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`:Exit0,
  **30/30 vorhandene Gates**, Bericht `%TEMP%/freecad-stage12-mcp-pkp8l8di/report.json`.
  Je Lauf:normal_mode113 Negativchecks; contracts inkl.Batch/Jobs; Dokument121,
  Geometrie113,Sketcher52,PartDesign29,Part29,A1=64,A2=65,A3=104,A4=267,
  TechDraw10a46,A5=125,Draft182,Mesh/Exchange142. Transkripte/FCStd/Exports/
  Renderreports in 1/2-Gateordnern. Keine freie Codeausfuehrung als CAD-Ausweg.
  Voriger erfolgreicher Gesamtbericht `%TEMP%/freecad-stage12-mcp-aefqmbk2/`
  nutzt dieselben Produktionsfixes, A4 noch247 mit festen Connectoren. Dessen
  vier A5-PDF/SVG-PNGs, beide A3-PNGs,10a-PDF,Geometrieiso/top direkt angesehen:
  nicht leer, Pflichtangaben/Ansichten/Masse im Blatt lesbar. Finaler Runner
  rendert und prueft numerisch erneut; keine visuelle Vollpruefung aller V-Assets.
  Fokussiert final Gelenke `%TEMP%/freecad-stage9-mcp-qrqvvike/report.json`,2x267.
- Normalmodus: pro Lauf113 negative Checks auf MCP execute_python, direkten
  RPC execute, alle zulaessigen Module mit exec/eval/compile/__import__/private/
  importierten Namen, fremde Module, Jobziele, Batch/Expressions/Spreadsheet.
  Raw deaktiviert, Volumen/Objektzustand erhalten. Spreadsheet `=import os`
  wird nativ als maskierter Literaltext akzeptiert, nicht ausgefuehrt, danach
  geloescht. Ausfuehrbare Funktionsausdruecke abgewiesen. Entwicklerflag nur
  exakt1, keine Sandbox. Kein Anspruch auf boesartige FCStd-/Proxy-Sandbox.
- Installationsteil: `pip wheel --no-deps --no-cache-dir --wheel-dir R/wheels .`
  erfolgreich; wheel0.1.0,size43803,SHA256
  ba88a9db99fecb12cd8f7e934fddbf6d8259f0691266e2fcd03e0e807bbd2072.
  `pip install --no-deps --no-compile --target R/installed-host R/wheels/...whl`
  erfolgreich, keine regulaere Installation editiert. FREECAD_TEST_SERVER_PATH
  auf installed-host und --stage12-security-only startet neuen MCP-stdio-Prozess:
  `%TEMP%/freecad-stage12-mcp-54xvo0nf/report.json`,2x113 erfolgreich,Provenienz.
  Wheel enthaelt nur Hostpaket, nicht Addonfixes. Addoninstallation/Update/Autoload
  offen. CLI --set-config UserAppData, FREECAD_USER_HOME und prozesslokales APPDATA
  aenderten --get-config UserAppData nicht (weiter regulaeres Roaming/v1-1).
  Kein regulaerer Mod-Ordner veraendert. Naechst `--module-path` plus InitGui-
  Pfadauflosung oder echte native Benutzerpfadkonfiguration isoliert verifizieren.
- Auditrest: V fordert fuer JEDE Matrixfunktion/Enum positiv,ungueltig/Grenze,
  Mutation/Edit/Rollback. Bestehende MCP-Gates52/29/29 decken nicht alle Sketch-
  Constraints/Geometrien, PartDesign-End-/Hole-/Pipe-/Transformoptionen und Part-
  Primitiven/Achsen/Spiegel-/Shell-/Repairvarianten ab. Native59 ersetzt V nicht.
  Neue aktuelle Zuordnung in COVERAGE zeigt explizit offene Gruppen; keine
  stillschweigende Umfangsreduzierung. N18 alle5 jetzt MCP-geprueft, Limits/
  Offsets vollstaendig zuordnen; N19/20/21 Variantenweise Audit noch offen.
  Neuer kontrollierter Timeout/Prozessverlustlauf via echtem MCP ebenfalls offen.
- Cleanup: letzte eigene Ports9954/9955 frisch via get_document_state beide
  documents={} und active=null, dann nur PIDs22176/26388 mit passender R-
  Kommandozeile gestoppt. Keine CAD-Dokumente verbleiben; TEMP-Evidenz erhalten.
  Nachkontrolle: keine FreeCAD.exe-Prozesse und keine Listener9950..9955.
  `git diff --check` ohne Ausgabe/Exit0;11 beruehrte Dateien, keine Commitaktion.
  Eine neue Sitzung darf keine Verbindung annehmen.
- Konkreter Startauftrag naechster Chat: Stufe12b an I05-I17/N08-N09 beginnen,
  V-Variantentabelle aus Schemas/Abnahmevertrag mit genauem Fixture/Orakel erstellen,
  bestehende check_stage5 erweitern und sofort doppelt auf neuer eigener GUI pruefen.
  Dann N10-N15 usw.; parallel keine neue Roadmapstufe. 12c danach isoliertes
  installiertes Host/Addon-Paar inklusive Update/Neustart/Hashes und Prozessverlust.
  Gesamtabnahme erst alle Pflichtkriterien; Benutzerfreigabe weiterhin separat.

### Stufe 11b/11c geprueft, Stufe 12 offen (2026-10-09)

- Neuester Auftrag nach Rechnerabsturz: Arbeit an 11b/11c fortsetzen und
  implementieren/pruefen. 11a-Bestand und Dirty-Worktree erhalten. **11b Mesh
  und 11c X-Austausch auf GUI 1.1.1 geprueft; keine Variante entfernt.**
  Kein Start Stufe 12, CAM, BIM, FEM; keine Installation/Commit/Push/Tag.
- Fuenf Mesh-Tools mesh_create/inspect/from_shape/repair/to_shape, zwei
  exchange_export/import; **194 registrierte Tools**, Bridge 0.11.0/Paket
  0.1.0 unveraendert. Explizite Dokumente/Names, strict finite Werte und
  diskriminierte extra-forbid Formatoptionen, GUI-Executor, eigene Undo-
  Transaktionen fuer Dokumentmutationen, keine neue Batchoperation und kein
  execute_python. Additives error.diagnostics erhaelt native Defektursachen.
- Mesh: Facetten/Punkte/Komponenten, globale BBox/Flaeche/Volumen/Abschluss/
  Orientierung und Defekte; Duplikate/degenerierte Facetten entfernen,
  Normalen harmonisieren/nach aussen richten, native fillupHoles mit 0..10000
  Kanten (0 aus), Diagnose vor/nach. Nonmanifold/invalid/self-intersecting
  ausserhalb Reparatur. Solid nur eine geschlossene outward-Komponente,
  target shape ebenfalls vorhanden; static BRep statt Reverse Engineering.
  Absolute Shape-Triangulation mm/rad, Relative=False; max 100000 Facetten.
- Austausch: STEP explizit AP214IS/AP242DIS/mm samt tatsaechlichem Header;
  Praeferenzen restauriert, kein Downgrade. Uniforme geerbte RGB, Labels,
  einfache App::Part-/Dokumentgruppen-/Linkhierarchie und globale Geometrie
  geprueft; externe Linkidentitaet/Parametrik/Constraints/Gelenke verloren,
  per-Face-/Link-Override-Paletten ungeprueft. STL ASCII/binaer, OBJ Import/
  Export, absolute mm/rad-Deflections; Einheit explizite mm-Annahme und
  Materialien/Farben/Struktur verloren. DXF/SVG globales XY Z=0, Linie/
  offener/geschlossener Wire/Kreis/Bogen; native DXF-Kantensortierung fuer
  static Wires, Segmentierung/Labels verloren. SVG native Pfadgeometrie mit
  XML-normalisierter globaler mm-Huelle; kein CSS/Text/Bild/3D/Splinevertrag.
- Absolute passende Pfade, Auswahl 1..100 eindeutige Names, Import max
  64 MiB/1000 neue Objekte. Export in staged TEMP-Verzeichnis am Ziel,
  atomare No-Clobber-Publikation oder explizites Replace. Quelle unveraendert,
  fremde Dokument-/App-Transaktion blockiert; App/GUI-Aktivdokument/Auswahl
  restauriert. Fehlerhafte Imports eigene Transaktion rolled_back. Datei-
  Operationen sind nicht per Undo rueckgaengig. Alt-Wrapper kompatibel;
  Optionen via exchange_export/import. Capabilities nur gepruefte GUI 1.1.1.
- Beruehrt: neue mesh_ops.py (vor Absturz begonnen) und exchange_ops.py;
  contracts.py, gui_executor.py, security.py, operations.py, server.py,
  test_tool_contracts.py, freecad_integration.py, mcp_smoke.py; CONTRACTS,
  COVERAGE, ACCEPTANCE, Notice und diese Uebergabe. Vorhandene 11a-/TechDraw-
  Aenderungen nicht zurueckgesetzt; start_bridge.FCMacro unveraendert weiterverwendet.
- Laufzeit nach Absturz frisch bestaetigt: zuerst keine FreeCAD-Prozesse,
  Port 9945 frei. Eigene FreeCAD.exe aus C:/Program Files/FreeCAD 1.1/bin,
  **1.1.1 Build 20260414**, Commit 0108fd4b4850cc46e625b60e53cea7a7bbe69f8d,
  native Python 3.11.14; Host .venv/Scripts/python.exe Python 3.10.11/MCP
  1.27.1. Workspace-Makro mit TEMP-Konfiguration/Ready-Signal, keine alte
  Verbindung/Installation vorausgesetzt. FREECAD_MCP_ALLOW_RAW_PYTHON=0.
- Host: `.venv\Scripts\python.exe -B -m unittest discover -s tests
  -p 'test_*.py' -v`: **54/54, 3,051 s, Exitcode 0**, inklusive 25 Tool-
  Vertragstests (Schema/Forwarding/Allowlist). Vollausgabe
  `%TEMP%/freecad-stage11bc-resume-9f33d6860515458f9c447b9099d3a65a/host-full-final.txt`.
  Nachfolgende Addon-/Harness-Fixes ohne Host-Serveraenderung. Beruehrte
  Python-Editordiagnosen keine Fehler.
- Native finales Gesamtgate: Makro mit FREECAD_INTEGRATION_PATTERN=test_*
  und FREECAD_INTEGRATION_REPORT unter TEMP, **59/59, 27,033 s**, vier neue
  Tests plus alle Bestandsregressionen, native Quellpfade/Hashes im Report.
  `%TEMP%/freecad-stage11bc-resume-9f33d6860515458f9c447b9099d3a65a/full-final-after-export.json`.
  Belegt gruppierte Shape/Mesh-Koordinaten, Defekte/Reparatur/Solid, beide
  echten STEP-Schemas/Farben/Struktur/Praeferenzen und alle Formate.
- **Finaler echter MCP-Doppelrun:** alle nativen Test-/Tracevariablen entfernt,
  neue reine GUI ohne Testvorlauf, Ready-PID **28820**, Port 9945, Version
  1.1.1, mesh_editing/structured_exchange/schema_selection=true und raw=false.
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage11bc-only`:
  **zweimal 142 protokollierte Fachaufrufe plus je elf Cleanup-Aufrufe,
  Exitcode 0**; beide Transkripte je 153 Eintraege, 194 Tools.
  Report `%TEMP%/freecad-stage11bc-mcp-iyc0kc7w/report.json`, Dokumente/Exporte/
  Transkripte je Unterordner 1/2. Ready/isolierte Konfiguration
  `%TEMP%/freecad-stage11bc-final-gui-0584705e9a7c4aa5a3afbcde55ae8e25/ready.json`.
  Orakel: offene Facette/ganze Wand und zu kleine Lochgrenzen; Duplikate,
  kollinear degeneriert, inward/inkonsistent, nonmanifold/Mehrkomponenten-
  Solid-Ablehnung; Undo/Redo/Fehlerrollback; Box8000, feinere Kugel mit
  analytischem Volumen nach G; AP214/AP242 zwei RGB-Links bei X0/60, Labels,
  je8000/BBox/ein Container zwei Kinder; ASCII/binaer-STL/OBJ Abschluss/
  Orientierung/Volumen/BBox; Rechteck40x20/KreisR5/Line/openWire/90GradArc,
  Gesamtkontur/Abschluss/Radius/globalBBox fuer DXF/SVG. No-Clobber/Overwrite,
  malformed SVG rolled_back, falsches Schema/fehlende Datei/nichtplanar,
  zweites leeres Fremddokument unveraendert. FCStd save/close/reopen, zweiter
  Placementedit/repair/resave/reexport/reimport mit BBox[9,10,11]..[49,30,21].
  Snapshotnumerik 1e-6 abs/rel, Struktur exakt, analytische G-Gates unveraendert.
- Gefundene/reparierte Fehler: fehlende MCP-Parameterbeschreibungen nach
  Absturz; _object verlangt Dokument-Name; BridgeError um Diagnose erweitert.
  Native Mesh.Volume unsigned; removeFacets liess Defektindices zurueck,
  native Rekonstruktion aus verbliebenen Facetten. Harmonize/Komponenten
  verloren Placement; speichern/restaurieren. Mesh.Topology enthaelt eigenes
  Placement, Konvertierung addiert nur Parent. STEP Linkfarben aus linked
  source, leeres GetContents None. DXF Writer zerlegt Konturen, native
  sortEdges/Wire rekonstruiert. SVG Bogen erscheint als gleichachsige Ellipse;
  native Export-Gruppen verschieben Spiegelung/Lage, XML-Huelle normalisiert;
  default SVG-Namespace statt vom Importer abgelehntem ns0. Reexportcheck
  fand verlorene Mesh-Placement beim Zusammenfuehren; die erste lokale
  Korrektur verschob das Zusammenfuehren versehentlich in den Shape-else.
  Auch diesen Patchfehler unmittelbar erkannt/repariert; beide Arten
  uebernehmen jetzt die globale numerische Topologie.
  Vorherige gescheiterte Kandidaten/Transkripte bleiben TEMP, nicht als
  erfolgreiche Abnahme ausgegeben. Gekuerzter Select-Object-First-Ausgabelauf
  hatte Exitcode1 trotz Report; finales Gate ohne abschneidende Pipeline.
- Cleanup: vor jedem eigenen Neustart frisch leerer RPC-Bestand; finale native
  RPC-Uebersicht `{documents: {}, active_document: None}`. Nur letzte eigene
  **PID16980** nach leerem Bestand beendet; danach **0 FreeCAD-Prozesse,
  0 Listener9945**, TEMP-Nachweise erhalten. Benutzerdateien unveraendert.
- **Naechster Einstieg:** Stufe11 im vereinbarten Umfang auf GUI1.1.1 geprueft.
  Stufe12 offen und nur nach Benutzerauftrag beginnen: Gesamtabnahme A1-A5,
  Installation/Update/MCP-Neustart und Normalmodus-Pfade. Neue Sitzung muss
  Laufzeit/Version/Port/geladenen Workspace-Code erneut pruefen. Keine alte
  PID/Verbindung annehmen. 1.1.4-Stufe11/per-Face-Farben/universelle Reparatur
  nicht durch obige Nachweise behaupten.

### Historisch: Teilstufe 11a/N20 Draft geprueft, damals 11b/11c offen (2026-10-09)

- Auftrag: Stufe 11 implementieren/pruefen; feste Teilstufen ausdruecklich
  erlaubt. **In diesem Chat 11a abgeschlossen, nicht gesamte Stufe 11.**
  11b Mesh und 11c X-Austausch nicht implementiert; keine vereinbarte Variante
  entfernt oder auf native Defaults reduziert. Stufen 1-10 nicht neu implementiert;
  vorhandenen Dirty-Worktree erhalten. Kein Release/Installation/Commit/Push/Tag.
- Fuenf neue MCP-Tools: draft_create_element, draft_edit_element,
  draft_create_array, draft_edit_array, draft_inspect. **187 registrierte Tools**,
  Bridge 0.11.0/Paket 0.1.0 unveraendert. Neue draft_ops.py nutzt native Draft-
  FeaturePython-Elemente/-Arrays und GUI-Executor, strikte diskriminierte Schemas,
  finite mm/Grad-Werte, Quaternion XYZW, explizite Dokument-/Name-Referenzen.
  Linie, offener/geschlossener Wire, Rechteck, Kreis/Bogen, Text/Custom-Label;
  nichtverschmolzene Ortho-XYZ-/Polararrays bis 1000 Instanzen. Vollstaendiger
  gleichartiger Spec-Ersatz beim Edit; Quellenaenderung propagiert. Vorhandene
  Loeschpfade wiederverwendet, keine Batch-Erweiterung und kein execute_python.
- Provenienz: schreibgeschuetzte MCPDraftKind/MCPDraftSource. Fehlende oder
  gewechselte Array-Base -> draft_reference_lost, keine stille Neuzuordnung.
  Nur selbst erzeugte Elemente fuer Edit/Inspect; Names statt UUIDs, identisch
  benannte Ersetzung nicht erkennbar. Kein kompletter Draft-Befehlskatalog.
  Capability draft_modeling nur GUI 1.1.1; andere Patches, auch 1.1.4 fuer Draft,
  ungeprueft. mesh_editing=false, STEP schema_selection=false unveraendert.
- Beruehrte Dateien: neue freecad_addon/freecad_ai_bridge/draft_ops.py;
  gui_executor.py (Draft-Aktivierung um Transaktion plus GUI-Update, bestehender
  Commit-vor-GUI-Update-Ablauf erhalten), security.py (Allowlist), operations.py
  (begrenzte Capability), src/freecad_mcp/server.py (Schemas/Wrapper),
  tests/test_tool_contracts.py, tests/freecad_integration.py, tests/mcp_smoke.py,
  tests/start_bridge.FCMacro (Draft-Trace, optionales TEMP-Ready-No-Clobber-Signal),
  docs/CONTRACTS.md, docs/COVERAGE.md, docs/ACCEPTANCE.md, Notice.md, diese Uebergabe.
- Frische Laufzeit: C:/Program Files/FreeCAD 1.1/bin/FreeCAD.exe, FreeCAD 1.1.1
  Build 20260414 (Git shallow), Commit 0108fd4b4850cc46e625b60e53cea7a7bbe69f8d,
  native Python 3.11.14; Host .venv/Scripts/python.exe Python 3.10.11/MCP 1.27.1.
  Workspace-Makro entfernt vorgeladene installierte Bridge-Module nur in eigener
  Instanz, laedt Workspace-Code. Eigener Port 9944, FREECAD_MCP_ALLOW_RAW_PYTHON=0.
  Native Report erfasst Modulpfade/Hashes; keine Standardinstallation geaendert.
- Host: `.venv\Scripts\python.exe -B -m unittest discover -s tests
  -p 'test_tool_contracts.py' -v`: **23/23, 2,870 s**. Danach gleiche discover-
  Ausfuehrung mit `-p 'test_*.py' -v`: **52/52, 2,977 s**. Beruehrte Python-
  Editordiagnosen ohne Fehler. Die finalen nachfolgenden Addon-Fixes sind nativ
  und per MCP geprueft; Host-Code seit diesem Gesamtlauf unveraendert.
  Abschliessendes `git diff --check` bestanden.
- Native Gesamtgate: Makro mit FREECAD_INTEGRATION_PATTERN=test_* und neuem
  FREECAD_INTEGRATION_REPORT unter TEMP, eigene PID 32036:
  **55/55, 22,974 s**, drei Draft-Tests plus gesamte Bestandsregression.
  Report `%TEMP%/freecad-stage11a-native-69b5030a163446bc964b14146a2a1099/full-final.json`;
  Startnachweis dort native-ready.json. Belegt Geometrie, XYZ 2x3x2=12,
  Polarachsen X/Y/Z, fremde Anwendungstransaktion in zweitem Dokument,
  App-/GUI-Aktivdokument-Isolation und lineares Undo.
- Reparierte lokale Fehler: Label nutzt ViewObject.FontSize, nicht TextSize;
  Arc ohne Wires darf nicht wegen all([]) als geschlossen gelten. Native
  Shape.BoundBox unterbegrenzt rotierten Kreis um ~0,01458 mm; optimalBoundingBox
  (False, False) besteht das unveraenderte analytische Gate. Native Draft-
  Arrayerzeugung versteckt die Quelle: alte Visibility innerhalb Transaktion
  restauriert. Erster Gesamtlauf **54/55, 23,212 s** fand genau diesen Fehler;
  unmittelbare Wiederholung test_stage11a_draft_native **1/1, 2,209 s**, dann
  finaler Gesamtlauf oben. Fruehere positive 3/3-Fokuslaeufe ersetzen das Gate nicht.
- Ein frueher MCP-Kandidatenlauf nach nativen Tests beobachtete falsche Wire-
  Undo-BBox trotz restauriertem Placement. Direkter nativer Trace-Test konnte
  das nicht reproduzieren; Ursache nicht bewiesen, kein angeblicher Proxy-Fix.
  Zwei saubere GUI-Kandidatenlaeufe und finaler frischer MCP-Doppelrun bestehen
  denselben strengen Undo-Geometriecheck. Fehlerartefakte/Traces bleiben TEMP.
  Bei Wiederauftreten genau dort einsteigen, keine Toleranzlockerung.
- **Finaler echter MCP-Nachweis:** alle nativen Test-/Trace-Variablen entfernt,
  neue TEMP-Konfiguration, Ready-PID 30616, gleiche Workspace-Bridge, kein
  nativer Testvorlauf. `.venv\Scripts\python.exe -B tests\mcp_smoke.py
  --stage11a-only`: **zweimal 182 Workflow-Aufrufe plus je zwei Cleanup-Aufrufe**,
  187 Tools, raw_python_enabled=false, draft_modeling=true, Version 1.1.1.
  Report `%TEMP%/freecad-stage11a-mcp-qwdw1ihe/report.json`, je Unterordner 1/2
  transcripts und FCStd. Eigene neue GUI-Konfiguration/Ready-Nachweis unter
  `%TEMP%/freecad-stage11a-final-gui-0e50e9f61eba487296ada522ddd31afd/`.
  Je acht Varianten, analytische Masse/Placement, gedrehtes Line-Quaternion,
  Ortho 6 und Polar 4, Anzahl-/Winkel-/Quellenedit, Undo/Redo, ungueltige
  Inputs/Quellen ohne Teilmodell, Base-Verlust/Undo, Loeschen/Undo, FCStd-Reopen
  und zweite Aenderung/Resave. Numerische Snapshots 1e-6 absolut/relativ gegen
  Rundungsrauschen, Struktur exakt; analytische Gates nicht abgeschwaecht.
- Cleanup: finale RPC-Dokumentuebersicht frisch `{documents: {}, active_document:
  None}`. Nur eigene PID 30616 beendet; danach Get-CimInstance meldet keine
  FreeCAD.exe, Get-NetTCPConnection keinen Listener 9944. Vorherige eigene
  Testinstanzen ebenfalls erst nach leerem Bestand beendet. TEMP-Nachweise
  erhalten. Naechster Chat muss Laufzeit/Verbindung/geladenen Stand neu pruefen.
- **Offene Gates unveraendert:** 11b N21 Mesh-Diagnose Facetten/Komponenten/BBox/
  Abschluss/Orientierung/Defekte, Duplikate/degenerierte Facetten, Normalen,
  begrenztes Lochschliessen, Shape->Mesh mit Toleranzen, geschlossenes Mesh->
  Shape/Solid mit Diagnose. Fehlende-Wand-Box reparieren, Nonmanifold ablehnen.
  11c I34/I35 und vollstaendiger X-Vertrag: STEP AP214/AP242 explizit mit mm,
  Labels/Farben/einfacher Linkstruktur; ASCII/binaer-STL mit absoluten linearen/
  angularen Toleranzen, OBJ-Import/-Export, planares DXF/SVG Line/Polyline/Circle/
  Arc. Kein Downgrade bei fehlender Option, kein Claim aufgrund Toolzaehlung.
- **Naechster konkreter Startauftrag:** 11b nach N21 und X/G-Vertrag beginnen.
  AGENTS.md, diese Uebergabe und lokale Mesh-Tests lesen; native Mesh-API im
  frischen eigenen FreeCAD verifizieren, dedizierte erlaubte Mesh-Operationen
  plus strikte MCP-Schemas implementieren. Enger missing-facet/Nonmanifold-Test,
  danach native Integration und zweimal echter MCP-Normalmodus mit Edit,
  Undo/Redo, Rollback, Datei-Roundtrip. Erst anschliessend 11c; Stufe 11 nicht
  abschliessen, bevor alle Formate/Optionen numerisch/strukturell belegt sind.
  Kein Start Stufe 12/CAM/BIM/FEM und keine Benutzerinstanz neu starten.

### Historisch: Stufe 10b/N19/A5 auch unter FreeCAD 1.1.1 abgenommen (2026-10-09)

- Auftrag: die noch offene 10b-Abnahme auf 1.1.1 ausfuehren und einen Startprompt
  fuer Stufe 11 liefern; Stufe 11 hier nicht beginnen. AGENTS.md, diese Uebergabe
  und lokale Vertrags-/Abnahmestellen gelesen; vorhandenen Dirty-Worktree erhalten.
- Laufzeit frisch ermittelt: `C:\Program Files\FreeCAD 1.1\bin\FreeCAD.exe`,
  FreeCAD 1.1.1 Build 20260414 (Git shallow), Commit
  `0108fd4b4850cc46e625b60e53cea7a7bbe69f8d`, native Python 3.11.14.
  Host `.venv\Scripts\python.exe`: Python 3.10.11/MCP 1.27.1/PyMuPDF 1.28.2.
  182 Tools, Bridge 0.11.0/Paket 0.1.0 unveraendert; kein neuer Release.
- Baseline ohne Codeaenderung: eigene PID 23436 auf 9943, native
  `FREECAD_INTEGRATION_PATTERN=test_stage10*` ueber `tests/start_bridge.FCMacro`:
  **5/5, 6,826 s**. Danach zwei Kandidaten-A5-MCP-Laeufe je 125 Aufrufe bestanden;
  Capability noch false wegen bisheriger ausdruecklicher 1.1.4-Whitelist.
  `%TEMP%/freecad-stage10b-111-native-937416af052f44ea848312f8307d92ad/focused.json`
  und `%TEMP%/freecad-stage10b-mcp-md5tsqvz/`. Kein Geometriefix erforderlich.
- Aenderungen: `freecad_addon/freecad_ai_bridge/operations.py` meldet
  techdraw_drawings nur bei GUI und exakt 1.1.1 oder 1.1.4; readiness und
  tested_versions nennen beide. `tests/freecad_integration.py` prueft diese
  Metadaten in bestehendem 10b-Nativtest; `tests/mcp_smoke.py --stage10b-only`
  verlangt positives Featureflag und aktuelle Version in tested_versions.
  Engster Check direkt nach Edit: reale get_capabilities-Funktion mit gemockten
  Runtime-Fakten fuer 1.1.1/1.1.4 true, 1.1.2/1.2.0 und GUI=false false bestanden.
- Host-Vollregression nach Edit:
  `.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_*.py' -v`:
  **51/51, 3,255 s**. Editordiagnosen fuer alle drei beruehrten Python-Dateien leer.
- Native Vollregression nach Edit: eigene neue PID 31580/Port 9943,
  `FREECAD_INTEGRATION_PATTERN=test_*`,
  `FREECAD_INTEGRATION_REPORT=%TEMP%/freecad-stage10b-111-native-937416af052f44ea848312f8307d92ad/full.json`,
  Start mit `tests/start_bridge.FCMacro`, `--user-cfg` und `--system-cfg` im
  gleichen eigenen TEMP-Verzeichnis: **52/52, 23,476 s**. JSON dokumentiert
  tatsaechliche 1.1.1-Laufzeit und geladene Workspace-Modulpfade/SHA256.
- Finale reine MCP-Abnahme: neue eigene PID 28928/Port 9943, keine
  FREECAD_INTEGRATION_REPORT/PATTERN gesetzt; frische TEMP-Konfiguration in
  `%TEMP%/freecad-stage10b-111-clean-1cfbddf87f694713b4fdc94913a70ffc/`.
  `FREECAD_TEST_PORT=9943`, `FREECAD_MCP_ALLOW_RAW_PYTHON=0`.
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10b-only`:
  **zweimal 125 Workflow-Aufrufe plus je zwei sichere Cleanup-Aufrufe bestanden**,
  182 Tools, raw_python_enabled=false, techdraw_drawings=true, Version 1.1.1.
- A2/A5 unveraendert vollstaendig: First-angle Front/Top/Right, axialer Schnitt
  mit Bohrung, Flanschbohrungsdetail 2:1, A4/Schriftfeld 1:1. Sechs echte native
  References2D-Masse 60/8/20/8/48/44, Laenge 40->50 ergibt 58, Undo/Redo,
  Save/Close/Reopen, Dicke 8->9 ergibt 9/59. Radius 5 und Winkel 90 separat;
  Vorlage/Schnitt/stale Auswahl, identischer Objektzustand nach Negativrollback,
  Quelle/Topologie/Arbitrary/Typ/Messmodus, Fremdtransaktion und unveraenderte
  Export-SHA256 bei Overwrite-Ablehnung bestanden. Keine execute_python-Nutzung.
- Finale Artefakte: `%TEMP%/freecad-stage10b-mcp-ymvmje2o/{report.json,1/,2/}`:
  FCStd, PDF/SVG, getrennte drawing-pdf/svg.png, render-report.json und echte
  MCP-Transkripte. Beide Formate je eine A4-Seite; Papier 0,15 mm, alle fuenf
  Konturen mit 0,5 mm Toleranz numerisch geprueft. Alle vier finalen PNGs visuell
  kontrolliert: Pflichttexte/Masszeichen, Schnitt/Detail und Schriftfeld lesbar;
  keine gefundene Abschneidung oder Ueberlagerung von Pflichttexten.
- 10a-MCP-Regression auf derselben eigenen 1.1.1-GUI:
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10a-only --stage10a-render`:
  **zweimal 46 Workflow-Aufrufe, PDF-/SVG-Rendergates bestanden**;
  `%TEMP%/freecad-stage10a-mcp-saoppng1/{report.json,1/,2/}`.
- Abschluss frisch bestaetigt: RPC `{documents: {}, active_document: null}`;
  nur eigene PID 28928 beendet und Exit abgewartet. **0 FreeCAD-Prozesse und
  0 Listener auf 9943**. Vorherige eigene PIDs ebenfalls erst mit leerem Bestand
  beendet. Keine Benutzerprozesse am Start, keine Benutzerdateien veraendert;
  Standardinstallation/-konfiguration unangetastet, TEMP-Artefakte erhalten.
- CONTRACTS/COVERAGE/ACCEPTANCE/Notice aktualisiert. Keine weiteren offenen
  10b-Pflichtgates auf 1.1.1 oder 1.1.4 im vereinbarten Umfang. Der untenstehende
  1.1.4-Nachweis ist vorherig, kein erneuter 1.1.4-Test in diesem Teilauftrag.
  Abschliessendes `git diff --check` bestanden; kein Commit/Push/Tag.
  Andere Patchversionen ungeprueft; Names statt UUID, konservativer Topologieschutz,
  keine universelle Blatt-/Layout-/Fertigungszusage oder harte Kernelabbruchgarantie.
- Naechster Startauftrag: Stufe 11 nach AGENTS.md, N20/N21, I34/I35 und
  X-Formatvertrag in ACCEPTANCE konkretisieren und implementieren/testen.
  Draft, Mesh und erweiterter Austausch; bei Bedarf feste Teilstufen 11a/11b/11c.
  Frische eigene Laufzeit/Verbindung pruefen, nicht Port oder Prozess dieses Chats
  voraussetzen. Stufe 12/CAM/BIM/FEM nicht starten, keine bereits abgenommene
  10b-Neuimplementierung. Keine Installation/Commit/Push/Tag ohne eigenen Auftrag.

### Historisch: Stufe 10/N19/A5 abgenommen unter FreeCAD 1.1.4 (2026-10-09)

- Auftrag: offenen Pflichtumfang bis Stufe 10 schliessen; keine Stufen 11/12,
  keine Veroeffentlichung oder Installationsaenderung. AGENTS, diese Uebergabe,
  CONTRACTS/COVERAGE/ACCEPTANCE/Notice gelesen. Historische Teilstatus der
  Inventarzeilen sind keine neuen Luecken in abgenommenen Stufen 1-9; I34/N21
  haben spaetere Austauschvarianten in Stufe 11. N19/10b/A5 waren offen und sind
  jetzt im vereinbarten Umfang abgenommen. Vorhandenen Dirty-Worktree erhalten.
- 182 Tools, Bridge 0.11.0/Paket 0.1.0 unveraendert. Sieben neue MCP-Wrapper in
  src/freecad_mcp/server.py: techdraw_create_projection_group/create_section/
  create_detail/list_geometry/create_dimension/create_annotation/create_leader.
  DrawingSelection erlaubt native Edge0/Vertex0; alte Modellselektion bleibt
  1-basiert. Schemas/Weiterleitung/Einheiten in tests/test_tool_contracts.py.
- freecad_addon/freecad_ai_bridge/techdraw_ops.py: native First-angle-Gruppe,
  orthogonaler Schnitt, Detail, echte projizierte References2D-Dimensionen fuer
  Laenge/Abstand/X/Y/Durchmesser/Radius/Winkel, Annotation und Leader.
  Quell-/Basis-/Leadernamen, Dimensionstyp und native Referenzen persistiert.
  Geordnete Geometrie-Rangsignatur erkennt Projektionsnachbarschaftsaenderung,
  keine automatische Index-Neuzuordnung. Arbitrary/Type/MeasureType-Manipulation
  abgewiesen. Native verlorene Referenzen bei gleichartigen umgeordneten Kreisen
  kontrolliert; native Kreismittelpunkt-Vertices statt fest codierter Indizes.
- Native Projektionskoordinaten unskaliert mit Y nach unten; Leaderpunkte sind
  lokale Papier-mm mit Y nach oben. Absolute Papierkoordinaten fuer Gruppenkinder
  und Dimensionen korrigiert. Manuelles Kindlayout deaktiviert AutoDistribute;
  Boundingbox-Inspektion teilt native Skalierung heraus. Native Detail-Clipkreis-
  Zugabe im Fixture 1 Prozent. Masszeichen und Schriftgroesse 3 mm; Lochkreis-
  FormatSpec hat nur Praefix plus nativen Zahlenplatzhalter, keinen festen Wert.
- gui_executor.py: list_geometry bleibt rein lesend (keine Auswahlrevision durch
  eigenen Recompute invalidieren), abgeleitete Modellansichten bei Mutationen/
  Undo/Redo nachfuehren. Export auch bei fremder globaler Transaktion in anderem
  Dokument ablehnen, deren ID/Dateien unveraendert. Bestehenden eigenen globalen
  Abschluss aus 10a weiterverwendet, keinen Besitzschutz umgangen.
- Native Regressionen in tests/freecad_integration.py: Ansichten/Detail/Scale,
  Diameter/Radius/Length/Angle/Parameteredit, typisierte Text/TextSize/WayPoints,
  gleichartige umgeordnete Referenzen, fremde aktive ID/Mutation/Export und
  10a-Rueckwaertskompatibilitaet. tests/mcp_smoke.py --stage10b-only enthaelt
  zweimal unabhaengigen A2/A5-Workflow samt separatem Radius-/Winkelfixture und
  festem lokalem PyMuPDF-Renderer; keine freie Codeausfuehrung als CAD-Ausweg.
- Host: `.venv\Scripts\python.exe -B -m unittest discover -s tests -p
  'test_*.py' -v`: **51/51, 3,502 s** nach funktionalem Fix. Nach finaler
  Capability-/Warntextkorrektur gezielt `-p 'test_tool_contracts.py' -v`:
  **22/22, 2,304 s**. Diese Zahlen sind aktuelle Laeufe, nicht alte 10a-Zahlen.
- Native Vollsuite: eigene frische PID 21364, Port 9942, Report-Env und
  tests/start_bridge.FCMacro mit FREECAD_INTEGRATION_PATTERN=test_*:
  **52/52, 66,479 s**. `%TEMP%/freecad-stage10b-native-full.json` enthaelt
  Laufzeit/Workspace-Modulpfade/SHA256. Nach funktionalen Fixes, vor abschliessend
  geaendertem Capability-/Warntext; kein erneuter voller 1.1.1-Test behauptet.
- Finale echte MCP-Abnahme: neue eigene PID 25708, kein nativer Testvorlauf,
  FREECAD_TEST_PORT=9942 und FREECAD_MCP_ALLOW_RAW_PYTHON=0.
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10b-only`:
  **zweimal 125 Workflow-Aufrufe plus je zwei sichere Cleanup-Aufrufe bestanden**.
  Finale Capabilities: raw_python_enabled=false, techdraw_drawings=true, 182 Tools.
  Erste Verbindung an frische GUI war noch vor Bridge-Listen und scheiterte ohne
  CAD-Aufruf; danach Listener/PID belegt und unveraenderter Lauf erfolgreich.
- A2 parametrischer Flansch: Spreadsheet, vollstaendig bestimmte Revolutions-
  skizze, axialer Hole, Flansch-Hole und vierfaches Muster. Initialvolumen
  10144*pi. A5 A4 297x210 mm/1:1 mit ausgefuelltem Schriftfeld, drei orthogonalen
  Gruppenansichten, axialem Schnitt und Flanschbohrungsdetail 2:1. Sechs native
  Masse 60/8/20/8/48/44; Laenge 40->50 ergibt 58, Undo/Redo; Save/Close/Reopen;
  Dicke 8->9 ergibt 9 und 59. Radius 5/Winkel 90 separat. Vorlagenfehler,
  Schnittnormalenfehler, stale Auswahl, identischer Objektzustand nach Rollback,
  verlorene Quelle und Topologieaenderung, Manipulation von Arbitrary/Typ/Modus,
  Datei-SHA256 bei overwrite=false geprueft. Alle Referenzen nach Undo intakt.
- Finale A5-Artefakte: `%TEMP%/freecad-stage10b-mcp-27zfa7ex/report.json` und
  `{1,2}/` mit FCStd, drawing.pdf/svg, drawing-pdf/svg.png, render-report.json
  und MCP-Transkripten. Beide Formate je eine Seite, SVG valide/nicht leer,
  Papier innerhalb 0,15 mm PDF-Rundung, fuenf gedruckte Konturen binnen 0,5 mm
  Strichtoleranz numerisch bei 1:1 bzw. 2:1 geprueft. Alle vier finalen PNGs
  visuell kontrolliert; Pflichttexte/Masszeichen/Schnitt/Detail lesbar und nicht
  abgeschnitten oder ueberlagert. Frueherer Layoutfehltest wurde erhalten und
  korrigiert (AutoDistribute, Platzhalter FC-SC, Dimension/Schnittlabel).
- 10a-Regression danach auf derselben eigenen GUI:
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10a-only --stage10a-render`:
  **zweimal 46 Workflow-Aufrufe, beide Renderer bestanden**.
  `%TEMP%/freecad-stage10a-mcp-mz6fqlyb/report.json` und `{1,2}/`.
- Laufzeit: FreeCAD 1.1.4 Build 20260928, Commit
  4fd3bf320d9566a27e60069fc8387448aaa3a094, native Python 3.11.14;
  `%TEMP%/freecad-audit114-portable/FreeCAD_1.1.4-Windows-x86_64-py311/bin/FreeCAD.exe`.
  Host .venv Python 3.10.11/MCP 1.27.1/PyMuPDF 1.28.2. Renderer nur lokale
  Testvoraussetzung, keine neue Serverabhaengigkeit. Kein Standardinstallations-
  update, Commit/Push/Tag oder Benutzerdateieingriff.
- Abschluss: per schreibgeschuetztem RPC `{documents: {}, active_document: null}`
  frisch bestaetigt, nur eigene PID 25708 beendet und deren Exit abgewartet:
  **0 FreeCAD-Prozesse, 0 Listener auf 9942**. Alle eigenen Testdokumente vorher
  sicher geschlossen; TEMP-Artefakte bleiben erhalten, kein Releasearchiv.
- Grenzen: 10b frisch nur auf 1.1.4 abgenommen; Capability true nur dort mit GUI.
  Names statt persistenten UUIDs, konservative Rangsignatur statt universeller
  Topologieidentitaet, keine allgemeine Ueberlappungs-/Blattqualitaetspruefung,
  Schriftfamilien koennen zwischen nativen Exportern abweichen, globaler Qt-Pool
  ohne harte Gesamtzeit-/Kernelabbruchgarantie. Keine Fertigungszusage.
- CONTRACTS/COVERAGE/ACCEPTANCE/Notice aktualisiert; N19/A5 abgeschlossen, keine
  offenen Pflichtgates fuer den vereinbarten Stufe-10-Umfang. Stufen 11/12
  bleiben offen und wurden nicht begonnen. Naechster Einstieg nur auf eigenen
  Auftrag: Stufe 11 nach N20/N21 und Formatvertrag konkretisieren, neue eigene
  Laufzeit pruefen. Nicht 10b erneut implementieren; Installation/Release nur
  nach separater Genehmigung.

### Historisch: Stufe 10a Gates bestanden (2026-10-09)

- Fortsetzung des unten dokumentierten unveroeffentlichten 10a-Stands.
  Vorhandenen schmutzigen Arbeitsbaum erhalten; kein Commit/Push/Tag und kein
  Update der Standardinstallation. Bridge-API 0.11.0/Paket 0.1.0 unveraendert,
  175 registrierte Tools. Nur eigene frische Portable-Prozesse auf Port 9941;
  zu Beginn keine Benutzer-FreeCAD-Prozesse vorhanden.
- Lokaler Ursachenbeweis: neue optionale `FREECAD_TRANSACTION_TRACE`-Spur im
  vorhandenen `tests/start_bridge.FCMacro`, ausschliesslich neue TEMP-Datei.
  Eigenschaftsaenderungen, native Transaktions-IDs und Oeffnungsstack erfasst.
  Fehltest `%TEMP%/freecad-stage10a-mcp-bsdh0i66/1/` reproduziert Quellen-Undo:
  `view_ops.undo -> doc.recompute()` oeffnet die alte `MCP: update_page`-ID 13.
  Ein leerer Dokument-Commit hatte den globalen Anwendungskontext nicht beendet.
  Spur `%TEMP%/freecad-stage10a-tx-106dce5a707d4322a5b4b063e4535386.jsonl`.
- Fix `freecad_addon/freecad_ai_bridge/transactions.py`: fremde Dokument-
  oder Anwendungstransaktion vor Mutation ablehnen. Beim eigenen open erfasste
  globale ID nach Commit/Rollback nur dann schliessen, wenn sie noch exakt
  dieselbe ist. Keine Uebernahme/Schliessung fremder IDs. Neue Regressionen in
  `tests/test_gui_executor.py` fuer leeren Commit/Rollback, globale Fremd-ID
  sowie gleichnamige ersetzte ID; FreeCAD-Mocks in `tests/test_batch.py` angepasst.
- Nach Transaktionsfix Quellen-Undo/Redo bestanden; naechster MCP-Test fand
  native Zentrierung beim `page.addView(view)`. Wunsch-X/Y jetzt danach setzen
  (`freecad_addon/freecad_ai_bridge/techdraw_ops.py`). Quellen-/Layout-Undo/Redo,
  PDF-Folgeaufrufe und sichere Close-Aufrufe bestehen nun im realen GUI-Loop.
- `operations.py`/TechDraw-Warnungen melden geprueften 10a-Teilumfang auf 1.1.4,
  keine alten Blockerzusagen; `techdraw_drawings=false` und volle A5 offen.
  CONTRACTS/COVERAGE/ACCEPTANCE/Notice aktualisiert, N19 bleibt teilweise.
- Finaler Hostlauf: `.venv\Scripts\python.exe -B -m unittest discover -s tests
  -p 'test_*.py' -v`: **50/50 bestanden, 2,657 s**. Betroffene Editordiagnosen
  ohne Fehler. `git diff --check` bestanden.
- Native Gesamtsuite: eigene PID 32108, `FREECAD_TEST_PORT=9941`,
  `FREECAD_INTEGRATION_PATTERN=test_*`, Report-Env und `tests/start_bridge.FCMacro`:
  **48/48 bestanden, 19,651 s**, einschliesslich 10a und vorheriger nativer
  Regressionen. Bericht `%TEMP%/freecad-stage10a-native-bf2a55bbe7fd49efa1652bf2cbb52227.json`
  mit Laufzeit/Workspace-Modulpfaden/SHA256; nach funktionalem Fix, vor der
  abschliessenden reinen Capability-/Warntextkorrektur. Keine frische 1.1.1-Abnahme.
- Finaler echter MCP-Normalmodus in neuer PID 29728 ohne nativen Vorlauf:
  `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10a-only --stage10a-render`
  **zwei unabhaengige vollstaendige Laeufe bestanden, je 46 MCP-Aufrufe**.
  Quellen-/Layout-Undo/Redo, 60x40 -> 70x40 -> Reopen -> 70x45, Schriftfeld,
  FCStd-Save/Close/Reopen, fehlende Vorlage/ungueltige Richtung/Layout/Text,
  Negativrollback, Referenzverlust/Undo und PDF-/SVG-Overwrite-Schutz bestanden.
  Raw-Python false; kein execute_python oder freier CAD-Ausweg.
- Optionaler Render-Gate im bestehenden `tests/mcp_smoke.py`: PyMuPDF 1.28.2
  nur lokal in Host-.venv installiert, keine neue Server-/Projektabhaengigkeit.
  PDF/SVG je eine Seite, SVG-Titel, A4 297x210 mit 0,15 mm Papier-Rundungstoleranz,
  alle drei gedruckten Konturen mit Groesse/Lage und 0,8 mm Raster-/Strichbreiten-
  toleranz bestanden. Native PDF-Seite 842x595 pt = 297,039x209,903 mm.
  PNGs beider ersten Laeufe sowie finale PDF/SVG-Bilder visuell kontrolliert:
  Titelblock und drei getrennte Ansichten, keine Ueberdeckung.
- Finale Artefakte `%TEMP%/freecad-stage10a-mcp-eqzyan01/report.json` und
  `{1,2}/` mit FCStd, SVG/PDF, PNGs und MCP-Transkripten. Bericht enthaelt
  numerische Exportmessungen; vorheriger erfolgreicher Doppelrun ohne integrierten
  Renderer: `%TEMP%/freecad-stage10a-mcp-0mnw4x7s/`. TEMP ist kein Releasearchiv.
- Laufzeit frisch belegt: FreeCAD 1.1.4 Build 20260928, Commit
  `4fd3bf320d9566a27e60069fc8387448aaa3a094`, native Python 3.11.14.
  EXE `%TEMP%/freecad-audit114-portable/FreeCAD_1.1.4-Windows-x86_64-py311/bin/FreeCAD.exe`;
  Host `.venv/Scripts/python.exe`, Python 3.10.11/MCP 1.27.1.
- Abschluss: alle Testdokumente per safe close geschlossen, RPC-Lesepruefung
  bestaetigt `{}` Dokumentbestand. Nur eigene letzte PID 29728 beendet;
  danach frisch geprueft: **0 FreeCAD-Prozesse, 0 Listener auf 9941**.
  Keine Benutzerdateien/-sitzungen geaendert; TEMP-Artefakte bleiben erhalten.
- **10a unter dieser 1.1.4-Laufzeit abgenommen, nicht volle Stufe 10/A5.**
  Grenzen bleiben: namensbasierte Provenienz statt UUID, keine automatische
  Ueberlappungs-/Ganzblattvalidierung, globaler Qt-Pool-Wait ohne harte Gesamtzeit-
  oder Kernel-Abbruchgarantie; keine universelle Vorlagen-/Geometrieabnahme.
- Naechster Startauftrag: **Stufe 10b fortsetzen**, zunaechst native
  Projektionsgruppen/Schnitt/Detail lokal implementieren und sofort pruefen;
  dann modellgebundene Masse, Annotationen/Leader und vollstaendiges A5 mit
  A2-Flansch 48 -> 58 -> Reopen -> 59. Radius-/Winkelfixture nicht vergessen.
  Neue eigene Laufzeit/Verbindung herstellen; Stufen 11/12 nicht starten.

### Historischer Ausgangspunkt: 10a-MCP-Gates noch offen (2026-10-09)

- Auftrag: Stufe 10 TechDraw implementieren/verifizieren; bei zu grossem Umfang
  feste Teilstufen, keine Veroeffentlichung und keine Stufen 11/12.
  AGENTS/Notice/COVERAGE/ACCEPTANCE/CONTRACTS und vorherige Uebergabe gelesen.
- Frisch vor Implementierung: sauberer main; HEAD
  `762d4dc4a271551406b9fcda5582127fe299c780`, lokaler/remote main und gepeelter
  `bridge-v0.11.0` identisch. Keine FreeCAD-Prozesse/Bridge-Listener zu Beginn.
  Danach ausschliesslich eigene isolierte Portable-Instanzen auf Port 9940.
  Aktueller Teilstand ist uncommitted; kein Commit/Push/Tag, kein Installationsupdate.
- Sieben additive Tools (175 frisch registriert): `techdraw_list_templates`,
  `techdraw_create_page`, `techdraw_create_view`, `techdraw_inspect_page`,
  `techdraw_update_page`, `techdraw_set_layout`, `techdraw_export_page`.
  Neue `freecad_addon/freecad_ai_bridge/techdraw_ops.py`, Registrierung/Vertraege
  in `src/freecad_mcp/server.py`, Allowlist in `security.py`, Mutations-/Quellen-
  Projektionsabschluss in `gui_executor.py`, experimentelle Capabilities in
  `operations.py`. Bridge-API bleibt 0.11.0/Paket 0.1.0: kein Release behauptet.
- Native DrawPage/DrawSVGTemplate/DrawViewPart, echte Source-Verknuepfungen;
  `MCPSourceNames` prueft Verlust/Aenderung, aber keine UUID-Identitaet.
  Mitgelieferte Vorlage `ISO/A4_Landscape_TD.svg`; Templates in 1.1.4 liegen
  verschachtelt. Vertrauenswuerdige absolute SVGs mit expliziten mm-Massen
  unterstuetzt. Layoutmittelpunkt/positiver Massstab/Rotation und bekannte
  EditableTexts; keine automatische Ueberlappungs-/Ganzblattpruefung.
- Native exakte HLR ist im GUI asynchron. `_finish_projection` wartet intern
  zweimal bis 10 s auf den globalen Qt-Pool und verarbeitet Qt-Ereignisse ohne
  Benutzereingaben. Kein CoarseView-/Praeferenzfallback, keine harte Gesamtzeit-
  oder Kernel-Abbruchgarantie. Mutationen mit strukturierten Ansichten fuehren
  Quellen vor eigenem Commit nach. Fremdtransaktionen werden nicht uebernommen.
  Eine erfolglose Probe am bisherigen view_ops-Undo-/Redo-Pfad wurde zurueckgenommen.
- Export: native TechDrawGui-Ausgabe, absolute PDF/SVG-Pfade, Staging im Ziel-
  Elternordner, PDF-/XML-Grundvalidierung, No-Clobber-Hardlink bzw. ausdrueckliches
  os.replace. Datei- und Dokumentrollback getrennt; keine Fertigungs-/Zeichnungs-
  Qualitaetszusagen. Aktuelle Live-Grenze: PDF kann eine native Transaktion hinterlassen.
- Tests: `tests/test_techdraw.py` neu (2 Hosttests); Vertrags-/Forwarding-/Fehler-
  test in `tests/test_tool_contracts.py`; nativer fokussierter Test in
  `tests/freecad_integration.py`; `tests/start_bridge.FCMacro` berichtet Laufzeit,
  PID, Modulpfade und SHA256. `tests/mcp_smoke.py` hat `--stage10a-only` und
  den diagnostisch reduzierten `--stage10a-basic-only`. Bei Fehler wird der
  erste Lauf gestoppt; Transkript/failure.json bleiben trotz Cleanupfehlern.
- Finaler lokaler Lauf: `.venv\Scripts\python.exe -B -m unittest discover
  -s tests -p 'test_*.py' -v`: **47/47 bestanden, 2,545 s**. Betroffene Python-
  Editordiagnosen ohne Fehler. Keine neue native Gesamtsuite/1.1.1-/A1-A4-Regression.
- Finaler fokussierter nativer Lauf mit `FREECAD_TEST_PORT=9940`,
  `FREECAD_INTEGRATION_PATTERN=test_stage10a*` und Report-Env ueber
  `tests/start_bridge.FCMacro`: **1/1 bestanden, 1,627 s**. Belegt Seite/Vorlage,
  fehlende Vorlage/Rollback, Projektion, direkte Quellen-/Undo-/Redo-Masse,
  Layout, Source-Verlust sowie SVG/PDF/Overwrite. **Kein MCP-Abnahmeersatz.**
- Echter MCP-Normalmodus: `.venv\Scripts\python.exe -B tests\mcp_smoke.py
  --stage10a-basic-only` **fehlgeschlagen**, 31 Transkriptaufrufe inkl. Cleanup.
  Drei Ansichten/Schriftfeld, projizierte Masse 60x40 -> 70x40, FCStd-Reopen,
  zweiter Quellenedit -> 70x45 und PDF erreicht. Folgeexport und safe close
  liefern `transaction_conflict`; kein Doppelrun abgeschlossen.
- `.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage10a-only`
  **fehlgeschlagen nach Quellen-Undo**, Folge-Update `transaction_conflict`;
  auch in frisch gestarteter Instanz ohne vorherigen nativen Harness reproduziert.
  Nach Undo muss Modell/Zeichnung 60x40 werden; safe close bleibt ebenfalls blockiert.
  Direkter nativer Test bestanden, echter GUI-Loop nicht: Ursache noch offen,
  keine pauschale Commit-/Abort-Uebernahme als vermeintlicher Fix.
- Artefakte ausserhalb Source: `%TEMP%/freecad-stage10a-native-final-9940.json`,
  `%TEMP%/freecad-stage10a-mcp-uxhffi8e/1/{mcp-transcript.json,failure.json,...}`
  und `%TEMP%/freecad-stage10a-mcp-3kv0hdd0/1/{mcp-transcript.json,failure.json,...}`.
  Native Modulpfad-/Hashvergleich mit aktuellem Workspace: keine Abweichung.
  TEMP-Berichte sind keine dauerhaften Releaseartefakte.
- Laufzeit: Portable FreeCAD 1.1.4 Build 20260928, Commit
  `4fd3bf320d9566a27e60069fc8387448aaa3a094`, native Python 3.11.14.
  EXE `%TEMP%/freecad-audit114-portable/FreeCAD_1.1.4-Windows-x86_64-py311/bin/FreeCAD.exe`.
  Host `D:/Proj/FreeCad/FreeCad_MCP_Server/.venv/Scripts/python.exe`, Python
  3.10.11/MCP 1.27.1. Raw-Python false; kein execute_python/CAD-Ausweg.
  Standardinstallation und Benutzer-FreeCAD/Dokumente unangetastet.
- Abschlussbereinigung: letzte eigene Instanz PID 31824 hatte ausschliesslich
  `MCP_Stage10a`. Wegen blockiertem safe close nur diesen eigenen Testprozess
  beendet; danach kein Listener auf 9940 und kein FreeCAD-Prozess sichtbar.
  Keine verbliebenen offenen Testdokumente; TEMP-Dateien/Reports erhalten.
  Naechster Chat muss eine neue eigene Laufzeit/Verbindung herstellen.
- **10a ist nicht abgenommen**, `techdraw_pages` experimentell mit Warnung,
  `techdraw_drawings=false`. Voller und reduzierter MCP-Lauf scheitern schon
  im ersten geplanten Durchlauf. Quellenverlust via MCP, Layout-Undo/Redo,
  spaetere SVG/Overwrite-Gates, PDF-Seitenzahl/Papier und gerenderte Sichtkontrolle
  bleiben unvollstaendig; keine A5-Gehaeuse-/Flansch-Zeichnungsbehauptung.
- 10b fehlt: Projektionsgruppen, orthogonaler Schnitt/Detail, modellgebundene
  Laengen/Abstands/Durchmesser/Radius/Winkelmasse, Annotation/Leader. Erst nach
  10a-Gate komplettes A5 auf A2 mit 48->58->59, sechs Massen und Exportabnahme.
- **Naechster Startauftrag:** frischen eigenen FreeCAD-Prozess/geladenen Stand
  verifizieren; den dokumentierten MCP-Quellen-Undo-/PDF-Transaktionsrest lokal
  untersuchen (native Auto-/Nachlauftransaktionen, GUI-Loop vs. direkter Harness).
  Fremdtransaktionsschutz erhalten, gezielte Regression und beide MCP-Doppelruns
  gruen machen; danach Sicht-/Seitenzahlpruefung und erst 10b. Nicht neu
  implementieren, nicht Stufe 11/12 oder Veroeffentlichung starten.

### Git-Veroeffentlichung 2026-10-09

- Freigegebener Auftrag: Auditverbesserungen und Ordnerbereinigung committen,
  pushen und taggen. Ziel: `origin/main`, annotierter Tag `bridge-v0.11.0`.
  Tag bezeichnet die Bridge-API; Paketversion bleibt unveraendert `0.1.0`.
- Vor Commit: Remote frisch abgefragt; main und origin/main synchron,
  keine vorhandenen Remote-Tags. Code-Diff und Loeschumfang geprueft.
- Aktueller Pre-commit-Lauf: `.venv\Scripts\python.exe -B -m unittest discover
  -s tests -p 'test_*.py'`: **44/44 bestanden, 2,329 s**. Keine neuen nativen
  FreeCAD-Laeufe; deren vorherige Auditnachweise bleiben unten getrennt.
- Publikationsgate: Commit und annotierten Tag gemeinsam ohne Force pushen;
  Remote-main und aufgeloester Remote-Tag muessen auf den lokalen Commit zeigen,
  danach muss der Arbeitsbaum sauber sein. Den aktuellen Publikationsstatus aus
  Git-Referenzen ermitteln, nicht aus historischen Prozess-/Testnotizen ableiten.
- Naechster fachlicher Einstieg nur auf Benutzerauftrag; keine neue Roadmap-
  Stufe oder Paketversionsaenderung durch diese Veroeffentlichung aktiviert.

### Ordnerbereinigung 2026-10-09

- Vorheriger Auftrag: Repository aufraeumen, danach auf separaten Auftrag sauber
  committen, pushen und taggen. Zum Abschluss der Bereinigung war noch kein
  Commit, Push, Tag oder Branch erstellt.
- AGENTS.md und den bisherigen separaten Ausbauplan zusammengefuehrt.
  Architekturregeln, alle 14 Stufen und Abnahmekriterien in Reihenfolge gegen
  den Originaltext geprueft; nur Markdown-Einrueckung normalisiert. Doppelte
  Plan-Datei entfernt und Verweise in README/Notice, Vertraegen, Matrix und
  Uebergaben bereinigt. Neue Regel: Testartefakte in temporaeren Verzeichnissen.
- Nach ausdruecklicher Freigabe auch alle CAD-Beispiele und Modellskripte
  entfernt: examples/ und models/, einschliesslich FEM-Debugskripten/-Ausgaben,
  Backups, Bildern, Exporten und MCP-Modellprotokollen. CAD-Dateien direkt in
  tests/ sowie den ausschliesslich beispielbezogenen Modellpruefer entfernt.
  Ordner-/CAD-Bereinigung: **104 Dateien, 18,51 MiB**, dazu drei Cache-Ordner;
  doppelte Plan-Datei und Modellpruefer separat entfernt. Historische Modell-
  und Testergebnisnotizen sind keine aktuell verfuegbaren Beispieldateien.
- Server/Add-on, regulaere lokale/native/MCP-Testharnesses, Konfiguration,
  LICENSE, Notice und Projektdokumentation erhalten; Audit-Code nicht
  zurueckgesetzt. .git, .venv, Installation, externe TEMP-Berichte und Benutzer-
  FreeCAD-Sitzungen nicht veraendert. .gitignore um FreeCAD-Backups und
  versehentlich direkt in tests/ abgelegte CAD-/Bildartefakte ergaenzt.
- Neuer Lauf nach Loeschung: `.venv\Scripts\python.exe -B -m unittest discover
  -s tests -p 'test_*.py' -v`: **44/44 bestanden, 3,016 s**. Lokale Markdown-
  Links in allen acht Projekt-Markdown-Dateien geprueft. Keine neuen nativen
  oder MCP-End-to-End-Laeufe fuer reine Dateibereinigung; Auditlaeufe unten
  bleiben getrennte, historische Nachweise dieses Chats.
- Naechster Einstieg: Git-Diff einschliesslich Auditverbesserungen und
  geloeschter Dateien pruefen, dann nach explizitem Auftrag committen/pushen.
  Paketversion, Release-/Tagname und Zielbranch vor Veroeffentlichung bewusst
  festlegen; 0.11.0 bezeichnet bisher die Bridge-API, nicht die Paketversion.

### Vorheriger MCP-Bestands-/Versionsaudit

- Vorheriger Auftrag: umfassender MCP-Bestands-/Versionsaudit. Begrenzte
  Verbesserungen umgesetzt und verifiziert; **keine Gesamtabnahme** und keine
  automatische Aktivierung der Stufen 10-12. Vollstaendiger Bericht:
  [Notice.md](Notice.md). Historische Modell- und Stufennotizen bleiben erhalten.
- Workspace-Bridge **0.11.0**, **168 Tools**: Patchversion im RPC erhalten;
  freie Python-Ausfuehrung standardmaessig gesperrt (`raw_python_disabled`),
  nur `FREECAD_MCP_ALLOW_RAW_PYTHON=1` im FreeCAD-Prozess aktiviert Entwicklercode.
  Capabilities wahrheitsgemaess; private/importierte RPC-Ziele liefern
  `rpc_not_allowed`. Keine Sandbox und keine Authentifizierung.
- Jobkapazitaet unter Lock vor Queue-Einreichung geprueft; abgelehnte Jobs
  starten nicht unerfasst. Grenzfall lokal getestet, kein neuer nativer 256-Job-
  Last-/Prozessverlustlauf. Registry bleibt prozesslokal, Cancellation queued-only.
- Neues `techdraw_scrub_edges` nutzt native 1.1.4-API, 1..256 revisionsgepruefte
  Kanten eines expliziten Dokuments, kopierte Eingangsgeometrie, statischer
  Part-Compound, SourceNames, Undo/Redo/Rollback. **Flaechenrandbereinigung,
  keine Vereinigung:** native API entfernt offene Endstuecke; Beispiel 0..10
  und 5..15 mm ergibt nur 5 mm. Schema/Warnung benennen dies. Keine Zeichnungsseite.
  Ohne native API `unsupported_feature`. Sources bleiben unveraendert.
- Harness bereinigt geladene Bridge-Module vor Workspace-Import; vorher konnten
  installierte alte Contracts 0.10.0 im Speicher bleiben. Kein installierter
  Code ersetzt, kein Benutzerprozess neu gestartet. `--audit-only` neu; native
  Harnesslaeufe brauchen keinen oeffentlichen Python-Opt-in.
- Finale lokale Suite **44/44, 2.897 s**. Native Gesamtsuite **47/47 unter
  1.1.4, 47.484 s**, **47/47 unter 1.1.1, 17.747 s**. Finaler echter MCP-Audit
  auf beiden Versionen bestanden. 1.1.4: Vertragslauf und Bestands-Smoke bestanden,
  Stage 8 A1/A2/A3 je zweimal 64/65/104 strukturierte Aufrufe, Stage 9 zweimal
  97 Assembly-Aufrufe. Host Python 3.10.11/MCP 1.27.1; keine gemeldeten Python-
  Editorfehler, vorhandene README-Markdownlint-Hinweise nicht bereinigt.
- FreeCAD **1.1.4 Build 20260928**, Commit
  `4fd3bf320d9566a27e60069fc8387448aaa3a094`, offizielles Portable-Archiv mit
  SHA256 `4828741fc91ee37fafcdb97a1abacb18b04ba451ac4372d9ff7a7349b36f4d6d`
  verifiziert. Installierte 1.1.1 Build 20260414 nicht geaendert. Release ist
  Wartung plus zwei Dateiverarbeitungs-Sicherheitsfixes; Upgrade empfohlen.
- Berichte: `%TEMP%/freecad-audit114-final-9936.json`,
  `freecad-audit111-final-9937.json`, `freecad-audit-mcp-v4iawbt_/report.json`
  (finaler 1.1.4-Audit), `freecad-audit-mcp-io51wr_9/report.json` (1.1.1),
  `freecad-stage8-mcp-f5k2_1c0/`, `freecad-stage9-mcp-qpmda9ei/`.
  Frueher `freecad-audit-mcp-lnhih2zp` hat ueberholte Beschriftung und ist nicht
  der finale Nachweis. Keine neuen dauerhaften Releaseartefakte im Repo abgelegt.
- Eigene alte Testprozesse nach leerem Status beendet. Finale 1.1.4 PID 6104/
  Port 9936 bei Abschluss bereits abwesend, Ursache unbekannt; nicht durch
  Agent beendet. Finale 1.1.1 PID 12032/Port 9937 nach leerem Status beendet.
  Portable Laufzeit/Reports bleiben TEMP; Standardinstallation unveraendert.
- TODO: N19 TechDraw-Seiten/Ansichten/Masse/PDF/SVG, N20 Draft, N21 Mesh,
  N22 Installation/Gesamtabnahme. Flags fuer fehlende Workflows explizit false.
  Grosse Modularisierung von server.py/MCP-Testworkflows **nur notiert, nicht
  durchgefuehrt**; getrennten Refactor mit unveraenderten Toolnamen/Schemas und
  Regressionstore planen. Prozessverlust und alle frueheren Stage-3-bis-7-MCP-
  Einzellaeufe wurden nicht separat wiederholt. FEM ausgeschlossen, CAM/BIM inaktiv.

Naechster Startauftrag:

> AGENTS.md, memory.md, Notice.md und docs/COVERAGE.md lesen.
> Repository ist bereinigt; Git-Ziel ist origin/main mit bridge-v0.11.0.
> Vor neuer Arbeit lokalen und entfernten Stand abgleichen. Keine weitere
> Ausbau-Stufe automatisch starten.
> Auditverbesserungen sind im beschriebenen Umfang verifiziert, nicht alle
> FreeCAD-Features implementiert. Stufe 10 nur auf expliziten Folgeauftrag.
> Neue Sitzung darf keine alte GUI/Verbindung/interpretierten Module voraussetzen.
> Vor Live-Tests eigene Prozesse/Ports/Workspace-Code kontrollieren; Benutzerdateien
> und -sitzungen erhalten. Installationsupdate separat bewusst durchfuehren.

## Historische Uebergabe Stufe 9

- Aktueller Auftrag: **Stufe 9 Assembly**. Status: **Abgenommen am 2026-10-01
  nach technischem Gate**. Stufen 7/8 blieben abgenommen; vorab war kein offener
  funktionaler Punkt nachzuimplementieren.
- Bridge 0.10.0, 167 Tools. Neu sind acht strukturierte native Assembly-Tools
  fuer Erzeugen, externe Komponentenlinks, Grounding, fuenf Gelenktypen,
  partielle Gelenkaenderung, diskrete Posen, Inspektion und statische Kollision.
  Exakte DoF werden konservativ nur fuer einen vollstaendig verbundenen,
  azyklischen Gelenkbaum mit genau einer Fixierung ausgegeben.
- Aktuell bestaetigt: **40/40 lokale Tests** in 3.290 s und **46/46 native
  GUI-Tests** in 20.115 s. Echter Stage-9-MCP-Doppelrun auf Port 9925: zweimal
  97 strukturierte Aufrufe, 167 Tools, A4 mit Zustaenden (0,0), (45,10),
  (90,20), Quellenedit 60->70 mit Undo/Redo, Negativrollback, Kollision,
  FCStd-Reopen, fehlender Quelle und STEP mit drei Solids/Verlustbericht.
  Bericht: `C:/Users/jakob/AppData/Local/Temp/freecad-stage9-mcp-91e_jjns/`.
- `--contracts-only` und `--stage8-a3-only` bestanden. Host Python 3.10.11,
  MCP 1.27.1, FreeCAD 1.1.1 Build 20260414. Keine Python-Editor-Diagnosen;
  bestehende README-Markdownlint-Hinweise bleiben ausserhalb Stufe 9.
- Benutzerprozess PID 21780/Port 9875 wurde nicht veraendert. Die agent-eigene
  Testinstanz PID 4460/Port 9925 wurde nach leerem Dokumentstatus beendet; ein
  neuer Chat darf Prozess, Verbindung oder geladenen Code nicht voraussetzen.

Aktueller Startauftrag fuer den naechsten Chat:

> Lies AGENTS.md, memory.md und docs/COVERAGE.md, ACCEPTANCE.md,
> CONTRACTS.md. Stufen 7 bis 9 sind technisch abgenommen; nicht erneut
> implementieren. Beginne Stufe 10 nur auf ausdruecklichen Benutzerauftrag.
> Vor Live-Tests Prozesse/Ports/Workspace-Code neu feststellen; bestehende
> Benutzersitzungen nicht neu starten oder beenden. FEM bleibt ausgeschlossen,
> CAM/BIM inaktiv.

Historische Uebergabe vor Stufe 4 (nicht der aktuelle Startauftrag):

- Letzter Auftrag: **CNC-Oberfraese ueber MCP modellieren**, siehe separates
  Konzeptprotokoll unten. Keine neue Roadmap-Stufe aktiviert.
- Letzter Stufenauftrag: **implementiere stufe 3**. Stufe 3 ist **Abgenommen am
  2026-09-16 nach technischem Gate**, im dokumentierten Umfang N03-N06/I30.
  Stufen 1/2 bleiben abgenommen. Stufe 4 nicht begonnen.
- 107 Tools, Bridge-API 0.4.0: 22 neue strukturierte Dokument-/Property-/
  Spreadsheet-/Expression-/Kopier-/Link-/Abhaengigkeits-/Loeschwerkzeuge.
  Einzelheiten und Migrationsgrenzen in [docs/CONTRACTS.md](docs/CONTRACTS.md).
- Finale Pruefung: 30 lokale Tests, 28 native Integrationstests, zweimal 120
  strukturierte MCP-Aufrufe fuer Stufe 3 auf frischer Instanz sowie Stufe-2-
  Vertragslauf und Bestands-Smoke bestanden. Keine freie CAD-Codeausfuehrung
  im Stufe-3-MCP-Test; interne native Harnesslaeufe separat gekennzeichnet.
- Benutzer bestaetigte native-kompatible A1-Aliase
  LengthParam/WidthParam/HeightParam/WallParam statt L/W/H/t, da FreeCAD W
  ablehnt. Mathematische Werte unveraendert. A1-Parameterteil mit Part-Box/Cut;
  vollstaendig bestimmter Sketcher-/PartDesign-Aufbau bleibt Stufen 5/6/8.
- Benutzer startet fuer jede Stufe einen neuen Chat. Nicht eigenmaechtig
  mehrere Stufen implementieren.
- Standardinstallation nicht aktualisiert; finale Workspace-Testinstanz auf
  Port 9879, PID 33952, enthaelt jetzt das CNC-Konzept. Kein bestehender Prozess durch
  diesen Chat beendet. Benutzerdokumente nicht veraendert. FEM ausgeschlossen,
  CAM/BIM nicht aktiviert.

Startauftrag fuer den naechsten Chat:

> Lies AGENTS.md, memory.md, docs/COVERAGE.md und docs/ACCEPTANCE.md.
> Lies auch docs/CONTRACTS.md. Stufe 3 ist technisch abgenommen; nicht erneut
> implementieren. Nur auf gesonderten Auftrag Stufe 4 beginnen, Einstieg 4a
> Geometrieauswahl/Revision nach COVERAGE N07. Geometrie- und Kamerapfade
> liegen in view_ops.py/part_ops.py. Neue Dokumentoperationen: document_ops.py;
> Transaktionen: transactions.py/gui_executor.py, Batchallowlist unveraendert.
> Neue MCP-Wrapper verwenden _document_call und ContractResponse, behalten
> null fuer Entfernen von Expressions/Alias/Tip/Links explizit bei.
> Vor Live-Tests Interpreter/Prozesse/Bridge/geladenen Code neu feststellen.
> Standardinstallation ist noch alt; Update und MCP-Neustart bewusst planen,
> Benutzersitzung nicht ungefragt neu laden oder beenden. Stufe 4 nicht begonnen.

## CNC-Konzept: separater Modellauftrag vom 2026-09-16

- Benutzer bestaetigte 1200-mm-Schienen bei 1000x1000-mm-Tisch statt vollem
  1000x1000-mm-Werkzeugweg, obere X-Schienen 200 mm vertikal versetzt,
  Makita-65-mm-Huellkoerper und 150 mm Z-Hub. Antriebsmotoren ausgelassen.
- Modell ueber echte strukturierte MCP-stdio-Aufrufe aus
  dem inzwischen entfernten Modellskript models/cnc_router_mcp.py, kein execute_python,
  kein direkter FreeCAD-Code zum Modellieren. Sechs SBR20-Fuehrungen:
  X/Y je 2x1200 mm, Z 2x350 mm; je zwei offene Bloecke, insgesamt zwoelf.
  Drei Spindeln (SFU2010 X/Y, SFU1605 Z), genutete Hohlprofile, Portal,
  zwei geschlitzte Makita-Klemmen und drei Schleppketten (118 Link-Glieder).
- Tisch 1000x1000x18 mm; rechnerischer Werkzeugweg X970/Y910/Z150 mm.
  Aussenhuelle in Mittelstellung ca. 1467.5x1340x935.8 mm.
  Vereinfachte Lieferantenhuellen, keine Kollisionsfahrt/Festigkeitspruefung,
  keine Fertigungsfreigabe. Befestigungsbilder, Passungen, Anschlaege,
  Schutz und Absaugung bleiben offen. Kein CAM/BIM/FEM aktiviert.
- Verifikation: SBR20UU-Probe X/Y/Z bestanden. Finaler Aufruf
  `.venv/Scripts/python.exe models/cnc_router_mcp.py --port 9879 --finalize`
  erfolgreich: 235/235 sichtbare Shapes gueltig mit positivem Volumen;
  516 Objekte einschliesslich Historie, keine Invalid-Zustaende;
  analytische Volumenpruefung Tisch und vier 1200-mm-Schienen bestanden;
  zwoelf Blocklabels sowie erste Y-Schiene Radius10/Height1200 bestaetigt.
  Keine Editor-Diagnosen im Treiber. Protokoll 1203 Eintraege einschliesslich
  rekonstruierter Bauaufrufe, nicht 1203 neue Aufrufe beim Abschluss.
- Ergebnisse unter examples/CNC_SBR20_1200: FCStd, STEP (235 Komponenten,
  1467515 Bytes), PNG (1200x900 visuell kontrolliert), JSON-Massbericht,
  Markdown-Grenzenbericht sowie .mcp.json und .export.mcp.json.
  FCStd-ZIP-Pruefung bestanden; gespeicherte Datei nicht erneut in FreeCAD
  geoeffnet. PNG nach Export/erneutem Fit fehlerfrei; erste Aufnahme hatte
  Renderartefakte und wurde ersetzt.
- Offene Laufzeitluecke: nach Aufbau/Gruppierung war HasPendingTransaction
  true; Ursprung nicht geklaert. save_document_safe und spaeter Recompute
  korrekt mit transaction_conflict blockiert. Kein Schutz umgangen und
  keine fremde Transaktion abgeschlossen. Benutzer speicherte per GUI in
  tests/CNC_SBR20_1200.FCStd; unveraenderte Kopie nach examples, SHA256-Gleichheit
  beim Abschluss geprueft. Dokument bleibt unter dem tests-Pfad geoeffnet,
  Modified=false, PendingTransaction=true. Vollautomatischer End-to-End-
  Speicherworkflow ist fuer dieses Modell daher NICHT nachgewiesen.
- Naechster Einstieg nur auf Auftrag: Lieferantendaten/Fertigungsdetails
  konkretisieren oder die automatische Transaktion mit Gruppen/Links
  isoliert reproduzieren. Benutzerprozess nicht neu starten; keine freie
  Codeausfuehrung als Umgehung. Roadmap-Stufe 4 bleibt nicht begonnen.

## CNC-Profilmodell: separater Modellauftrag vom 2026-10-02

- Benutzer korrigierte die Bauweise von Holz auf item Profil 8. Bestaetigt:
  40x40 schwer, 40x80 fuer Y-Schienenauflagen und Portalbalken, Winkel plus
  Innenverbinder, MDF-Opferplatte, fahrendes Portal, 800x800 mm Arbeitsbereich,
  150 mm Z-Hub, sechs SBR20, vier SFU1605, vier Closed-Loop-NEMA23 mit 2 Nm
  und 1,5-kW-ER11-Spindel mit 80-mm-Gehaeuse.
- Installiertes Add-on war veraltet und blockierte unter anderem Capabilities,
  Batch und sichere Speicherung. Benutzer gab das Update ausdruecklich vor.
  Die vom Assistenten gestartete FreeCAD-Sitzung wurde beendet, Workspace-
  `freecad_addon` nach `%APPDATA%/FreeCAD/v1-1/Mod/FreecadAIBridge` gespiegelt
  und mit 17/17 Dateien, keinen Extras und identischen SHA256-Werten geprueft.
  Danach Bridge API 0.10.0 auf FreeCAD 1.1.1 bestaetigt. Kein `execute_python`
  und kein Modellierungsskript verwendet.
- Neues Dokument `CNC_Item_Profile_800x800`: Rahmen 1300x1300 mm, hintere
  Y-Motoren bis y=1376 mm, Hoehe bis 726 mm. Zuschnitt: 40x80 2x1300 und
  2x1220 mm; 40x40 5x1140, 3x1220 und 4x507 mm. Bettquertraeger und Stringer
  liegen auf getrennten Hoehenebenen. Portalbalken aus zwei 40x80-Profilen
  bildet 80x80; vier 40x40-Pfosten stehen auf zwei 15-mm-Fussplatten.
- Hardwarehuellen: SBR20 Y 2x1200, X 2x1100, Z 2x400 mm und zwoelf Wagen;
  SFU1605 Y 2x1200, X 1100, Z 400 mm; vier 57-mm-NEMA23; zwei gefraeste
  80-mm-Spindelklemmen. Gruppen und natives Spreadsheet
  `ITEM_BOM_and_Parameters` mit Zuschnitt-, Kaufteil- und Verbindungsliste.
- Verifikation: beide grossen Geometriebatches atomar erfolgreich; alle
  ausgegebenen Endkoerper gueltig. Acht kritische Rahmen-/Portalverbindungen
  per `check_interference` jeweils `contact`, 0 mm Abstand und exakt 0 mm^3
  Schnittvolumen. Isometrische 1400x1000-Ansicht visuell kontrolliert, nicht
  leer oder geclippt. Final gespeichert mit `modified=false` und
  `pending_transaction=false`. STEP exportierte 68 sichtbare Endkoerper.
- Artefakte: `examples/CNC_ITEM_Profile_800x800.FCStd` (111292 Bytes beim
  ersten finalen Save) und `examples/CNC_ITEM_Profile_800x800.step`.
  Vorheriges Holzmodell blieb als Vergleich unangetastet.
- Grenzen: Profile sind vereinfachte massive Lieferantenhuellen ohne Nutdetail;
  konkrete item-Artikelnummern, Verbinderbohrungen, Winkel-/Schraubenpositionen,
  SBR20- und Lagerbock-Lochbilder, Kupplungen, Endschalter, Schleppketten,
  Schaltschrank, Schutzumhausung, Absaugung und Festigkeitsnachweis bleiben vor
  Fertigung zu detaillieren. Keine Fertigungs- oder Maschinensicherheitsfreigabe.

### Korrektur und aktueller Endstand vom 2026-10-02

- Der oben beschriebene vereinfachte Neuaufbau wurde vom Benutzer verworfen.
  `examples/CNC_ITEM_Profile_800x800.FCStd` wurde durch eine professionelle,
  aus `examples/CNC_SBR20_1200.FCStd` abgeleitete Konstruktion ersetzt. Die
  Referenzdatei selbst blieb unveraendert. Modellierung ausschliesslich ueber
  strukturierte MCP-Werkzeuge; kein `execute_python` und kein Modellierungsskript.
- Beibehalten wurden der detaillierte Profilrahmen, fahrendes Portal, Tisch,
  sechs SBR20-Fuehrungen, Wagen, Seitenwangen, Schleppketten und die vorhandene
  Lager-/Traegerarchitektur. X und die alte mittige Y-Spindel wurden von d20 auf
  d16/SFU1605 geaendert; die mittige Y-Einheit ist ausgeblendet und durch zwei
  seitliche SFU1605-Antriebe ersetzt. Vier sichtbare Closed-Loop-NEMA23-Huellen
  mit 2 Nm, Motorplatten, Wellen und Kupplungen wurden ergaenzt.
- Die Makita-65-mm-Einheit wurde parametrisch durch eine 1,5-kW-ER11-Spindel
  d80x240 und zwei Split-Klemmen 120x110x30 mit 80,2-mm-Bohrung ersetzt. Beide
  Klemmen, Spindel sowie X/Y-Spindeln bestanden `part_validate` als geschlossene,
  gueltige Solids ohne Diagnosen; Dokument-Recompute erfolgreich.
- Isometrische 1400x1000-, Front- und Draufsicht wurden visuell kontrolliert:
  professioneller Referenzaufbau erhalten, Arbeitsraum frei, Motoren ausserhalb
  des Arbeitsraums, Spindel mittig. Finaler Save: 1002403 Bytes,
  `modified=false`, `pending_transaction=false`, Objektzustaende Up-to-date.
  STEP ueberschrieb `examples/CNC_ITEM_Profile_800x800.step` und exportierte
  282 sichtbare Endobjekte; erwarteter Verlust von Featurehistorie/Constraints.
- Nach Benutzerhinweis wurden ueberlappende Verbindungen konstruktiv korrigiert:
  Front- und Heckprofil von 1280 auf 1120 mm lichte Laenge getrimmt und zwischen
  die 80-mm-Seitenprofile auf Stoss gesetzt. Alle vier vorherigen Eckkollisionen
  von je ca. 75008 mm^3 sind jetzt Kontakt mit exakt 0 mm^3 Schnittvolumen.
  Vier verschmolzene L-Eckwinkel 80x80x60x8 liegen auf den freien Innenflaechen;
  alle acht Winkel-zu-Profil-Pruefungen ergaben Kontakt und 0 mm^3 Interferenz.
- Beide Y-Antriebe wurden nach innen und vor den Rahmen versetzt; Motoren sind
  15,24/33,05 mm von den Seitenprofilen getrennt, Motorplatten liegen nur an.
  Der X-Motor wurde vor den linken Portalsteifer gesetzt: 10 mm Freigang,
  Flanschkontakte 0 mm^3, Welle 3,65 mm frei. Sechs Y-Lager-/Muttertraeger
  erhielten echte d20/d22-Bohrungen; Spindelfreigang 2/3 mm und 0 mm^3
  Schnittvolumen. Recompute und abschliessende Isometrie erfolgreich.
- Die fuenf Bettquertraeger beruehrten Platte und Seitenrahmen zwar mit 0 mm
  Abstand, lagen am Rahmen aber nur an den oberen Innenkanten an. Zehn
  verschmolzene 8-mm-L-Auflagewinkel verbinden nun jedes Traegerende flaechig
  mit dem jeweiligen Seitenprofil und stuetzen den Traeger von unten. Alle
  zwanzig Winkelkontakte sind ohne Durchdringung; die 28-mm-Auflagezungen
  halten 4,17 mm Abstand zur linken und 24,06 mm zur rechten Y-SFU1605.
  Platte und alle fuenf Traeger bleiben untereinander in exaktem Kontakt.
- Der Entwurf ist weiterhin ein belastbares Konzept, keine Fertigungs- oder
  Maschinensicherheitsfreigabe. Konkrete Lieferantenteile, Lochbilder,
  Passungen, Endschalter, Schutz, Absaugung und Festigkeitsnachweis bleiben offen.

## Lenkbares Antriebsrad: separater Modellauftrag vom 2026-10-02

- Referenz war das achtsekündige Video `f4XyY6Ksu4k`, Titel "Drivable and
  steerable wheels". Wegen blockiertem Videostream wurden Vorschaubild sowie
  YouTube-Zeitmarken bei 25/50/75 Prozent ausgewertet. Sichtbar sind ein um die
  Hochachse schwenkbarer Radtraeger, ein drehbares Laufrad, Lenkritzel und
  Kegelradantrieb unter zwei Motorhuellen.
- Modellierung ausschliesslich mit strukturierten MCP-Werkzeugen, ohne
  `execute_python` oder Modellierungsskript. Fuenf gespeicherte Quelldokumente
  bilden Grundplatte, Lenktraeger, Rad, Lenkritzel und Antriebsritzel; die
  Assembly enthaelt fuenf externe `App::Link`-Komponenten.
- Native Kinematik: Grundplatte geerdet, vier Revolutgelenke fuer Lenkachse,
  Radachse, Lenkritzel und Antriebsritzel. Verifizierter Zustand nach Endpose:
  vier exakte unabhaengige Freiheitsgrade, alle Quellen aufgeloest, Solver
  `Up-to-date`. Endpose: Traeger 35 Grad eingeschlagen, Rad und beide Ritzel
  passend diskret weitergedreht.
- Speicher-Roundtrip bestanden: Assembly sicher geschlossen, erneut geoeffnet,
  alle Komponenten, Gelenke, Limits und Posen erhalten. Final `modified=false`,
  `pending_transaction=false`; isometrische Ansicht nach `fit_view` vollstaendig
  sichtbar. STEP exportierte fuenf Endkomponenten mit erwartetem Verlust von
  Gelenken, Constraints und Featurehistorie.
- Artefakte unter `examples/Lenkbares_Antriebsrad/`: fuenf Quellen-FCStd,
  `Lenkbares_Antriebsrad_Assembly.FCStd` und
  `Lenkbares_Antriebsrad_Endpose.step`.
- Bereitschaftsgrenze: Es gibt kein strukturiertes Zahnrad-Mate fuer gekoppelte
  Uebersetzungen und keine Zeitachsen-Animation. Die vier Drehteile sind native
  Gelenkkomponenten, ihre im Video entsprechende Endstellung wurde jedoch als
  berechneter diskreter Bewegungszustand gesetzt. Zahnflanken und Motorhuellen
  sind vereinfachte Funktionsgeometrie, keine Fertigungskonstruktion.

### Detailkorrektur und aktueller Endstand vom 2026-10-02

- Der vereinfachte Aufbau unter `examples/Lenkbares_Antriebsrad/` bleibt als
  Vergleich unangetastet. Auf Benutzerkorrektur entstand separat die sichtbar
  detaillierte Rekonstruktion unter `examples/Lenkbares_Antriebsrad_Detail/`:
  Reifen mit Profil, Felge mit acht Speichen, Gabelrippen, Lager, Wellen,
  Stellringe, Schraubdetails und abgestufte Motorhuellen.
- Fuenf gespeicherte Quelldokumente liefern Grundplatte/Motoren, Lenktraeger,
  Radgruppe, Lenkritzel und Antriebsritzel. Die native Assembly enthaelt neun
  aufgeloeste externe Komponentenlinks: drei Grundkomponenten, Lenktraeger,
  Felge, Reifen, Radkegelrad und beide Ritzel.
- Nach Benutzerhinweis wurden die angesetzten Quaderzaehne vollstaendig
  ersetzt. Der Lenkkranz besitzt jetzt ein integriertes 60-Zahn-Profil, das
  gruene Lenkritzel ein integriertes involutenaehnliches 10-Zahn-Profil mit
  schmalen Spitzen und 20-Grad-Flankenstuetzpunkten; Achsabstand 112 mm.
  Radkegelrad und rotes Antriebsritzel sind integrierte, verjuengte 16-/12-
  Zahn-Loftkoerper statt aufgesetzter Stummel. Alle vier Zahnrad-Endobjekte
  bestanden `part_validate`: gueltig, geschlossen, je genau ein Solid und
  ohne Diagnosen. Die internen Bestandsnamen der Ritzel blieben fuer stabile
  externe Links unveraendert.
- Kinematik verifiziert: Grundplatte geerdet; zwei feste Motorverbindungen,
  zwei feste Radgruppenverbindungen und vier Revolutgelenke fuer Lenktraeger,
  Rad, Lenkritzel und Antriebsritzel. `assembly_inspect` meldet acht Gelenke,
  exakt vier unabhaengige Freiheitsgrade, `Up-to-date` und keine Warnungen.
- Phasenversuche mit `solve:false` reduzierten die statische Zahnueberdeckung,
  machten nach Reopen jedoch beide Ritzel-Revolutgelenke `Invalid` und wurden
  deshalb verworfen. Die solverguelige Sicherung vom 2026-10-02 19:07:49 wurde
  ueber die Hauptdatei gespeichert. Der anschliessende Hauptdatei-Roundtrip
  bestaetigte neun aufgeloeste Links, acht aktive Gelenke, vier exakte DoF,
  `Expanded`/`Up-to-date`, 28 Objekte `Up-to-date`, keine Warnungen oder
  invaliden Zustaende sowie `modified=false` und `pending_transaction=false`.
- Finale Unter- und Isometrieansicht mit 1200x900 Pixeln wurden visuell
  kontrolliert; die 60/10-Lenkpaarung und beide verjuengten Kegelraeder sind
  sichtbar, das Modell ist nicht leer oder geclippt. STEP wurde aus allen neun
  Komponenten neu exportiert; erwarteter Verlust von Gelenken, Constraints
  und Featurehistorie.
- Artefakte: fuenf Quellen-FCStd,
  `Lenkbares_Antriebsrad_Detail_Assembly.FCStd` (23979 Bytes) und
  `Lenkbares_Antriebsrad_Detail_Endpose.step` (1039630 Bytes). Die verworfenen
  PhaseProbe-Dateien wurden entfernt. Die Haupt-Assembly ist nach dem
  bestandenen Roundtrip geoeffnet. Weder `execute_python` noch ein Neustart
  der bestehenden FreeCAD-Sitzung wurden verwendet.
- Verbleibende Grenze: Mangels strukturiertem Zahnrad-Mate und Zeitachse sind
  die Uebersetzungen diskrete Posen. Der solverguelige Original-Phasenstand hat
  eine begrenzte statische Zahnueberdeckung; eine optisch guenstigere freie
  Phasenverschiebung wird nicht gegen ungueltige native Gelenke eingetauscht.
  Das Modell ist eine detailreiche visuelle und kinematische Rekonstruktion,
  keine masshaltige Fertigungsfreigabe.

## Stufenstatus

| Stufe | Thema | Status |
| --- | --- | --- |
| Basis | Vorheriger Audit, Reparaturen und Demo | Historisch umgesetzt und getestet |
| 1 | Abdeckungsmatrix und Abnahmevertrag | Abgenommen am 2026-09-16; Umfang einschliesslich D1-D5 bestaetigt |
| 2 | MCP-Vertraege und Infrastruktur | Abgenommen am 2026-09-16; 28 lokale/24 CAD-Tests und beide MCP-Laeufe bestanden |
| 3 | Dokumente, Eigenschaften, Parameter | Abgenommen am 2026-09-16; 30 lokale/28 CAD-Tests, zweifacher strukturierter MCP-Lauf und Bestandsregression bestanden |
| 4 | Geometrieauswahl, Messung, Rueckmeldung | Abgenommen am 2026-09-16; 4a/4b, 32 lokale/33 CAD-Tests, zweimal 113 MCP-Aufrufe und Bild-/Bestandsregression bestanden |
| 5 | Sketcher | Abgenommen am 2026-09-17; 33 lokale/36 native GUI-Tests, zweimal 52 MCP-Aufrufe und Bestandsregression bestanden |
| 6 | PartDesign | Abgenommen am 2026-09-29; N10-N13, 34 lokale/42 native Tests, zweifacher MCP-Lauf und Bestandsregression |
| 7 | Part und Flaechen | Abgenommen am 2026-10-01; N14-N15, finite Quader-Gap-Probe, 45 native Tests und zweifacher MCP-Lauf bestanden |
| 8 | Auftraege und mechanischer Gesamtworkflow | Abgenommen am 2026-10-01; N16-N17, A1-A3 zweimal, Timeout/Prozessverlust und Austausch-Roundtrips bestanden |
| 9 | Assembly | Abgenommen am 2026-10-01; N18/A4, alle fuenf Gelenktypen, zweifacher MCP-Lauf und Regression bestanden |
| 10 | TechDraw | Nicht begonnen |
| 11 | Draft, Mesh, Austausch | Nicht begonnen |
| 12 | Gesamtabnahme und Betriebsmodus | Nicht begonnen |
| 13 | CAM | Optional; nicht freigegeben |
| 14 | BIM/Arch | Optional; nicht freigegeben |

Zulaessige Statuswerte fuer die Fortfuehrung: Nicht begonnen, In Arbeit,
Blockiert, Implementiert aber nicht vollstaendig geprueft, Abgenommen.

## Stufe 7: Teilprotokoll vom 2026-09-29

Umgesetzt in `part_ops.py`, `server.py` und `schema.py`: Wire aus Kanten, Face
mit robust orientierten Loechern, lineare Extrusion, Achsrevolution, Loft,
Sweep, Shell und Solid; Section und `BOPTools.SplitAPI`-Split; planarer
2D-Offset und 3D-Offset; lesende Validierung mit Topologie-/Volumenbericht,
Refine, Sewing und begrenztes Shape-Fix. Erwartete Solids muessen gueltig sein,
genau einen Solid und positives Volumen besitzen. Boolean-Ergebnisse liefern
Qualitaetsberichte. 16 MCP-Tools verwenden strikte Enums, Listengrenzen,
Feldmetadaten und dokumentierte mm/Grad-Einheiten. Capabilities benennen die
Grenzen; Bridge-API 0.8.0, insgesamt 155 Tools.

Verifikation:

- Lokal final `python -m unittest discover -s tests -p "test_*.py" -v`:
  36/36 in 4.221 s; `py_compile`, Editor-Diagnosen und `git diff --check` sauber.
- Native Vollsuite auf frischer FreeCAD-1.1.1-Instanz: 44/44 in 15.200 s;
  Bericht `C:/Users/jakob/AppData/Local/Temp/freecad-stage7-full-final2-a96d7d02-ced1-4afa-a7d2-1723e9e8d6c6.json`.
- Gezielte native Stufe-7a-/7b-Laeufe zuvor je 1/1 in 0.656/0.786 s.
- Echter MCP-stdio-Stufe-7-Doppelrun auf Port 9910: 155 Tools, zweimal 29
  Aufrufe, Extrusion/Loft je 125.6637061435917 mm^3, FCStd save/reopen, STEP,
  Negativfall und Cleanup bestanden; Bericht und Artefakte unter
  `C:/Users/jakob/AppData/Local/Temp/freecad-stage7-mcp-w3y3vvz7/`.
- Regression auf Port 9911: `--contracts-only` erfolgreich; `--stage6-only`
  zweimal 29 Aufrufe mit unveraenderten Housing-/Flanschvolumina; Legacy-Smoke
  mit Part-Fillet, Messen, Undo/Redo, STEP/STL/OBJ und MCP-Bild erfolgreich.

N15-Abschluss am 2026-10-01: natives `sewShape` schloss den endlichen Gap nicht.
`sew_faces` besitzt deshalb einen eng begrenzten Fallback nur fuer sechs
planare, nahezu rechteckige, achsparallele Quaderflaechen. Ein 0,005-mm-Gap
bleibt bei 0,001 mm offen und ergibt bei 0,01 mm genau einen gueltigen
1000-mm^3-Solid; `healing_mode` macht den Pfad sichtbar. Die GUI-Vollsuite
bestand 45/45, Stage 7 ueber MCP zweimal 29 Aufrufe. Keine allgemeine
Gap-/Shape-Heilung zugesagt.

## Stufe 9: Abschlussprotokoll vom 2026-10-01

- `assembly_ops.py` implementiert native `Assembly::AssemblyObject`- und
  `JointGroup`-Workflows, dokumentuebergreifende `App::Link`-Komponenten mit
  erhaltenem Quellplacement, GroundedJoint sowie Fixed, Revolute, Slider,
  Cylindrical und Ball. Relative DoF: 0/1/1/2/3.
- Persistente Gelenkreferenzen verwenden komponentenverwurzelte
  `PropertyXLinkSub`-Werte. Limits und Offset-Edits bleiben bei partiellen
  Aenderungen erhalten. XYZ-Euler wird korrekt auf FreeCADs Z/Y/X-Konstruktor
  abgebildet. Eine zweite Fixierung im bereits fixierten aktiven Gelenkbaum
  liefert `assembly_unsolved` und rollt zurueck.
- A4 verwendet drei gespeicherte Quelldokumente plus Assembly. Normale
  Zustaende (0 Grad/0), (45 Grad/10), (90 Grad/20) sind innerhalb G und ohne
  Interferenz; der bewusste Kollisionszustand liefert positives Volumen.
  Arm 60->70 aktualisiert den Link und besteht Undo/Redo. Reopen erhaelt Links,
  Gelenke, Limits und Placements; fehlende Armdatei ergibt `resolved=false`.
  Nach Reopen wird Hub 15 gespeichert und STEP mit genau drei gueltigen Solids
  importiert. Der Export meldet Gelenk-/Constraint-/Featurehistorienverlust.
- Verifikation: 40/40 lokale Tests; 46/46 native GUI-Tests; Stage 9 zweimal
  mit je 97 MCP-Aufrufen. Bericht und Artefakte unter
  `C:/Users/jakob/AppData/Local/Temp/freecad-stage9-mcp-91e_jjns/`.
  `--contracts-only` und `--stage8-a3-only` bestanden. Geaenderte Python-Dateien
  ohne Editor-Diagnosen; bestehende README-Markdownlint-Hinweise unveraendert.
- Grenzen: DoF exakt nur fuer einen fixierten verbundenen azyklischen Baum;
  diskrete Bewegung und statische BRep-Kollision, keine Dynamik-/Sicherheits-
  oder Fertigungszusage. STEP erhaelt keine Gelenke. Standardinstallation und
  Benutzer-FreeCAD wurden nicht veraendert.

Naechster Einstieg nur auf neuen Auftrag: Stufe 10 TechDraw nach N19/A5. Erst
Prozess/Port und geladene Workspace-Version neu pruefen; keine alte Verbindung
oder laufende Testinstanz voraussetzen.

## Stufe 8: Abschlussprotokoll vom 2026-10-01

- A1: ein PartDesign-Body mit voll bestimmten Outer-/Inner-Profilen und
  Spreadsheet-Expressions; Volumen 32088, nach L=100 38328, nach Reopen/t=4
  49536 mm^3. t=26 und Zyklus rollen zurueck; Undo/Redo und FCStd/STEP/STL
  inklusive STEP-Solid-/Volumen- und STL-Importpruefung bestanden.
- A2: voll bestimmtes Revolutionsprofil, axiale Bohrung und vierfaches
  Polarmuster; Volumen 10144*pi bzw. 10984*pi, Negativmuster und stale Auswahl
  ohne Mutation, save/reopen, Pitch 22->23 und Austausch-Roundtrip bestanden.
- A3: fuenf getrennte Endsolids, g=30/45/35, exakte Volumina,
  Kontakt/Interferenz und 0,5-mm-Spindelspiel; g=-1 und fehlendes Dokument
  rollen kontrolliert ab. Job-Reconnect erzeugt keine Komponente doppelt.
  FCStd, STEP mit einem Fuenf-Solid-Compound, fuenf STL-Reimports, Farben und
  isometrisches PNG bestanden.
- Finaler Doppelrun unter
  `C:/Users/jakob/AppData/Local/Temp/freecad-stage8-mcp-w98psl07/`: je Runde
  A1 64, A2 65, A3 104 Aufrufe; beide Runden erfolgreich. N16-Timeout und
  Prozessverlust separat mit `tests/job_process_loss.py` bestanden.
- Regression: 39/39 lokale Tests; 45/45 native GUI-Tests; Stage 7 zweimal,
  Stage 6 zweimal und `--contracts-only` erfolgreich; Editor-Diagnosen und
  `git diff --check` sauber. Standardinstallation blieb unveraendert.

## Stufe 6: Abschlussprotokoll vom 2026-09-29

Umgesetzt in `partdesign_ops.py`, `server.py` und `schema.py`: native Datum-
ebene/-achse/-punkt mit Placement, AttachmentOffset und revisionsgeprueftem
Support; Pad/Pocket-Endbedingungen und Seiten; Revolution/Groove mit Datumachse
und zwei Winkeln; Pipe-Kanten, Standard/Frenet und drei Transitions; Hole-
Senkungen/Gewindemetadaten; ungleiche Chamfer, Thickness-/Draftoptionen;
Mehrfachoriginale, native MultiTransform-Ketten und begrenzte Feature-/Profil-
bearbeitung. Revisionstokens werden vor jeder Mutation aufgeloest. Erfolgreiche
PartDesign-Features muessen genau einen verbundenen Solid liefern. Capabilities
und zentrale Feld-/Einheitenmetadaten sind auf Bridge 0.7.0 aktualisiert.

Verifikation:

- `python -m unittest discover -s tests -p "test_*.py" -v`: 34/34 in 3.900 s.
- Native Vollsuite auf frischer FreeCAD-1.1.1-Instanz: 42/42 in 16.630 s;
  Bericht `C:/Users/jakob/AppData/Local/Temp/freecad-stage6-full-latest-3a9ba764-152e-496f-8a6f-b0a90c52e673.json`.
- Sechs gezielte Stufe-6-Nativtests inklusive Ein-Solid-Pruefung: 6/6 in
  3.637 s; Bericht `C:/Users/jakob/AppData/Local/Temp/freecad-stage6-solid-final-97ee210b-8666-4f02-a992-12a6879b6adf.json`.
- Echter MCP-stdio-Doppelrun auf Port 9904: 139 Tools, zweimal 29 Aufrufe,
  Housing 6552.296425984978 mm^3, Flansch 17592.918860102844 mm^3; FCStd und
  STEP unter `C:/Users/jakob/AppData/Local/Temp/freecad-stage6-mcp-xmoi7bbm/`.
- Aktuelle Regressionen bestanden: `--contracts-only`; `--stage5-only` zweimal
  52; `--stage4-only` zweimal 113 auf frischer Instanz; `--stage3-only` zweimal
  121; Legacy-Smoke. Ein erster Stufe-4-Lauf auf einer vorbenutzten Instanz
  verlor nach Capture das aktive Dokument; die Wiederholung auf frischer
  Instanz bestand und Produktionscode fuer View/Geometry wurde nicht geaendert.
- Editor-Diagnosen fuer alle geaenderten Python-Dateien: keine Fehler;
  `git diff --check`: bestanden.

Grenzen: Das Stufe-6-Fixture ist das PartDesign-Teilgate und nicht der komplette
A1/A2-Gesamtworkflow aus Stufe 8. Variable Mehrprofil-Pipes, modellierte
Gewindehelix und beliebige Feature-Propertybearbeitung sind nicht zugesagt.
Standardinstallation/MCP-Registrierung blieben unveraendert. Alle vorhandenen
unversionierten Modell-/Beispieldateien wurden erhalten. Finale eigene Bridge
PID 24692/Port 9905 meldete `documents={}` und `active_document=null` und
wurde danach beendet.

Naechster Einstieg nur auf neuen Auftrag: Stufe 7 Part/Flaechen gemaess N14/N15.
Vor Live-Tests laufende Prozesse und Codeversion erneut feststellen und keine
Benutzersitzung neu starten.

## Stufe 5: Abschlussprotokoll vom 2026-09-17

Umgesetzt: 19 neue MCP-Werkzeuge in `sketcher_ops.py`/`server.py` fuer
Geometriepunkte, Construction und Loeschen; Constraint-Wert, treibend/referenz,
aktiv/inaktiv und Loeschen; Linienlaenge, Punkt-Punkt-X/Y, Durchmesser,
Punkt-auf-Objekt und Achswinkel; externe Kanten, Attachment, Trim, Extend,
Fillet, Copy/Clone und Mirror. `sketch_info` liefert vollstaendige Modi,
Attachment sowie Konflikt-/Redundanz-/Teilredundanz-IDs. Fehler laufen in der
bestehenden GUI-Transaktion zurueck und nennen bekannte IDs.

Native FreeCAD-1.1-Erkenntnisse: Punktbewegung ueber `moveGeometry`, Attachment
ueber `AttachmentSupport`; planare Flaeche `FlatFace`, Datumebene `ObjectXY`;
Rotation `FreeCAD.Rotation(rz, ry, rx)` fuer X/Y/Z-Eingaben; Trim verwendet die
Zweiargumentform und lehnt `include_axes=true` vor Mutation ab. Der erste externe
Geometrieindex ist -3. Constraintmodi werden ueber `getDriving`/`getActive`
gelesen. Keine beliebige Spline-Edit-Suite oder Support-Reparatur zugesagt.

Abnahme: 33/33 lokale `unittest`-Tests in 1.453 s. 36/36 native GUI-Tests in
13.736 s, einschliesslich drei Stufe-5-Tests und aller Exportregressionen.
Echter MCP-stdio-Lauf `--stage5-only`: zwei unabhaengige Runs mit je 52
strukturierten Aufrufen und FCStd save/reopen, 136 registrierte Tools, Port 9885.
Profile Gehaeuse/Flansch DoF 0 ohne Block und nach Massaenderung editierbar;
Konfliktrollback exakt. Danach auf Port 9886 bestanden: `--contracts-only`,
`--stage4-only` (zweimal 113), `--stage3-only` (zweimal 121) und Legacy-Smoke.

Naechster Einstieg nur auf neuen Auftrag: Stufe 6 gemaess AGENTS.md/N10-N13.
Vor Live-Tests Prozess, Port, Bridge-Version und geladene Workspace-Dateien neu
pruefen. Die aktuell agent-eigene GUI PID 31044 auf Port 9886 darf nicht als
persistenter Zustand angenommen werden. Standardinstallation blieb unveraendert;
keine Benutzersitzung und kein Benutzerdokument wurde veraendert.

## Stufe 4a/4b: Abschlussprotokoll vom 2026-09-16

Umgesetzt: geometry_ops.py mit neun neuen MCP-Tools list_subelements,
select_subelement, resolve_subelement, measure_distance, measure_angle,
check_interference, highlight_subelements, get_view_state und capture_view.
Globale mm/Grad, kombinierte Filter, begrenzte Pagination, konservative native
Dokumentrevisionen; keine stille Neuzuordnung bei Topologie-/Namenswechsel,
Undo/Redo oder reopen. Part-/PartDesign-Fillet/Chamfer sowie PartDesign-
Thickness/Draft akzeptieren Auswahlobjekte und pruefen sie vor Mutation.
Altselektoren und Batchallowlist bleiben dokumentiert ungeschuetzt/unveraendert.
Kontakt und Interferenz liefern Abstand und Schnittvolumen getrennt, nur
statisch. Ansichtsfarben/Transparenz/Visibility lesbar und wiederherstellbar;
RGB validiert, geklemmte Transparency gibt tatsaechlichen Wert zurueck.

Betroffene Dateien: neu freecad_addon/freecad_ai_bridge/geometry_ops.py;
contracts.py, operations.py, security.py, part_ops.py, partdesign_ops.py,
view_ops.py; src/freecad_mcp/server.py, schema.py; tests/test_tool_contracts.py,
freecad_integration.py, mcp_smoke.py, start_bridge.FCMacro; README, CONTRACTS,
COVERAGE, ACCEPTANCE und diese Uebergabe. Alle vorbestehenden Aenderungen erhalten.

Finale Laufzeit: Host .venv/Scripts/python.exe, Python 3.10.11, MCP 1.27.1,
Serverpaket 0.1.0, Windows 10.0.26200. FreeCAD 1.1.1 Build 20260414, Commit
0108fd4b4850cc46e625b60e53cea7a7bbe69f8d; Bridge 0.5.0; Port 9883, PID 31340.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
$env:FREECAD_TEST_PORT = '9883'
$env:FREECAD_INTEGRATION_PATTERN = 'test_*'
$env:FREECAD_INTEGRATION_REPORT = '<absolute temporary JSON report path>'
Start-Process 'C:\Program Files\FreeCAD 1.1\bin\freecad.exe' -ArgumentList 'D:\Proj\FreeCad\FreeCad_MCP_Server\tests\start_bridge.FCMacro'
.\.venv\Scripts\python.exe tests/mcp_smoke.py --stage4-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py --contracts-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py --stage3-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py
```

- 32/32 lokale Tests, final 1.720 s. Neue strikte Schemas, Weiterleitungen,
  Subelementfehler und gemischte JSON-/native MCP-Bildantwort; Bestandsregression.
- 33/33 native Tests, 12.739 s, frischer Import. Fuenf neue Tests mit Filtern,
  gekruemmten Geometrien, Container-/Linkrotationen, Topologie-/Namenswechsel,
  sechs Auswahlverbrauchern samt stale-Rollback, analytischen Messwerten,
  Darstellungs-Roundtrip, zwei Dokumenten, sieben Sollblickrichtungen und
  Pixeltests. Bericht:
  C:/Users/jakob/AppData/Local/Temp/freecad-stage4-verified-64d148d8-702e-4f6b-bd06-e55382a21510.json
- M4 PASS: zweimal 113 protokollierte Aufrufe (ohne abschliessendes Cleanup),
  echte MCP-stdio-/GUI-Kette ohne execute_python zum Modellieren. Analytische
  Box V6000/A2200, Abstand5, Kontakt V0/Abstand0 bzw.0.0005, Interferenz V3000,
  Vertexdiagonale sqrt(1400), Linien-/Ebenenwinkel0/90, Zylinderflaeche200*pi,
  Kreislaenge10*pi; Revision/Undo/Redo/reopen, Fillet mit ausgewaehlter Kante.
  Bericht, Transkripte, FCStd/STEP und Bilder:
  C:/Users/jakob/AppData/Local/Temp/freecad-stage4-mcp-x8eaflhd/
  14/14 PNGs 800x600: je 806..1927 Modell-Stichprobenpixel im 8px-Raster;
  1/view-isometric.png und 2/view-top.png visuell korrekt, vollstaendig und
  ohne Renderartefakte. GUI-Highlight wird von saveImage nicht garantiert abgebildet.
- Stufe-2-Vertrags-/Batchregression PASS; Stufe-3-Regression zweimal 121 Aufrufe
  PASS, Artefakte C:/Users/jakob/AppData/Local/Temp/freecad-stage3-mcp-g70hfn7i/.
  Bestands-Smoke PASS (116 Tools), dessen freier Python-Namensraumtest nur
  Altpfadregression, nicht Stufe-4-CAD-Abnahme. Pylance-Syntaxpruefung bestanden;
  keine Editorfehler in geprueften geaenderten Python-Dateien.

Zwischenfehler und verifizierte Korrekturen:

1. FCStd reopen kann internen Namen vom Dateinamen ableiten. 4a-Fixture speichert
  unter Dokumentname.FCStd und beweist dadurch Wiederverwendung desselben Namens.
2. App::Link besitzt kein getGlobalPlacement/getParents. Bereits platzierte
  Link-Shape plus geometrischer Besitzer aus InList/Group; freie und im gedrehten
  Container liegende Links nativ geprueft. App::Part hat aggregierte Shape und
  ist kein geeignetes NoShape-Negativfixture.
3. FastMCP/Pydantic erzeugt kein Schema aus list[Image|str]; capture_view nutzt
  structured_output=False, JSON-Vertragstext plus nativen Bildinhalt.
4. Native Kamera/GUI-Ereignisse koennen Auswahl leeren; Wiederherstellung vor
  Rendern und nach Rueckkehr zur vorherigen Ansicht. Inaktive Views konnten
  leere PNGs liefern; gezielte temporaere Aktivierung und redraw erforderlich.
  Aktivdokument vor JEDEM GUI-Zugriff sichern. Animierte Presets erzeugten
  Zwischenansichten; Animation fuer Aufnahme deaktivieren und danach restaurieren.
  Finale Zwei-Dokument-/Pixel-/Blickrichtungs-/visuelle Gates bestanden.
5. Zusaetzliche Stufe-3-Regression traf unsaved_changes vor dependency_conflict.
  Test isoliert Abhaengigkeitsfehler mit discard_changes=True, speichert Quelle
  nach Datei-/Link-Negativworkflow erneut vor Close und aktualisiert Cleanup-Liste
  sofort nach Close. Produktionsschutz und document_ops.py unveraendert.
  Voller Zweifachlauf danach bestanden; keine Schutzfunktion umgangen.

Sitzung: Benutzerinstanz PID33952/9879 nie modelliert, neu geladen oder beendet.
Eigene Entwicklungsinstanzen 29740/9880, 26992/9881, 1552 und20648/9882 sowie
38568/9883 verwendet. Vor bewusstem Beenden stets leere Dokumente und Port/PID
geprueft. 29740/9880 spaeter nicht erreichbar, Ursache unbelegt; nicht durch
diesen Chat beendet. Finale Instanz 31340/9883 bleibt nach Cleanup offen;
abschliessende strukturierte Zustandsabfrage bestaetigt keine offenen Dokumente.
Abschliessende Prozesspruefung: PID31340 vorhanden, fruehere Benutzer-PID33952
nicht mehr vorhanden. Ursache unbekannt; kein Beenden/Neustart durch diesen Chat.
Artefakte nur TEMP; keine Benutzerdateien ueberschrieben. Standardinstallation
unveraendert, Benutzerbetrieb benoetigt bewusstes Addon-/Paketupdate und MCP-Neustart.

Verbleibende vertragliche Grenzen: keine persistenten Topologiereferenzen,
keine kontinuierliche Kollision, keine Masse ohne Dichte/Fertigungsfreigabe,
keine freie-NURBS-Auswahlanalyse ueber ausgegebene Merkmale hinaus. Alte raw
EdgeN/FaceN, Draft-Neutralebenenstrings, generische LinkSub-Properties und
Batchselektoren bleiben ohne Revision. GUI-Auswahl getrennt von PNG-Hervorhebung.
Keine offene Stufe-4-Funktionsluecke im dokumentierten Umfang; Stufe 5 nur auf Auftrag.

## Stufe 3: Abschlussprotokoll vom 2026-09-16

Umgesetzt (22 neue Tools, 107 gesamt):

- Explizite Dokumentinspektion/-aktivierung/Recompute, GUI-Modified,
  Gruppen/Body-Mitgliedschaft/Tip mit Zyklus-/Mitgliedschaftsschutz.
- Typisierte Properties fuer 29 explizit freigegebene native Typen, Metadaten,
  Einheitenkonvertierung, Listen, Link/LinkSub, Read-only-/Enum-/Referenz-/
  Constraint-Clamping-Schutz. Unbekannte Typen diagnostisch statt Stringersatz.
- Spreadsheet-Zellen/Bereiche/Aliase und native arithmetische Expressions
  lesen/setzen/entfernen; Recompute-Fehler und Zyklen rollen eigene Transaktionen
  zurueck. 256 Zellen/Listeneintraege, 4096 Zeichen pro Inhalt/Expression.
- Label-Umbenennung, rekursive unabhaengige Kopie einschliesslich Parametertabelle,
  lokale/externe App::Links, Abhaengigkeits-/Folgeobjektabfrage, Loeschvorschau
  und exakt bestaetigte aktuelle Loeschmenge inklusive Containerbesitz.
- Safe Save/Close additiv: overwrite/discard opt-in, Dateisperr-/Verzeichnis-/
  Fremddokument-/Pending-Transaktionsschutz. Dateien nicht undo-bar und keine
  Datei-Rollbackzusage. Altes delete_object jetzt mit Abhaengigkeitsschutz;
  bestehende Save/Close-Signaturen und Altverhalten unveraendert.

Betroffene Dateien: neues `freecad_addon/freecad_ai_bridge/document_ops.py`;
`operations.py`, `gui_executor.py`, `security.py`, `contracts.py`;
`src/freecad_mcp/server.py`; Tests `test_gui_executor.py`, `test_tool_contracts.py`,
`freecad_integration.py`, `mcp_smoke.py`; README, CONTRACTS, COVERAGE, ACCEPTANCE
und diese Datei. Vorbestehende uncommittete Aenderungen erhalten.

Verifikation (Host explizit `.venv/Scripts/python.exe`, Python 3.10.11,
MCP 1.27.1, Serverpaket 0.1.0, Windows 10.0.26200; FreeCAD 1.1.1,
Build 20260414, Commit 0108fd4b4850cc46e625b60e53cea7a7bbe69f8d):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
$env:FREECAD_TEST_PORT = '9879'
$env:FREECAD_INTEGRATION_REPORT = '<absolute temporary JSON report path>'
Start-Process 'C:\Program Files\FreeCAD 1.1\bin\freecad.exe' -ArgumentList 'D:\Proj\FreeCad\FreeCad_MCP_Server\tests\start_bridge.FCMacro'
.\.venv\Scripts\python.exe tests/mcp_smoke.py --stage3-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py --contracts-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py
```

- **30/30 lokale Tests**, 0.878 s: Schema/Weiterleitungen aller Tools,
  Nullweitergabe, strukturierte Fehler, Transaktions-/Batch-/Sicherheitsregression.
- **28/28 native Integrationstests**, **9.385 s**, frisch gestartete Instanz
  33952/9879. Vier neue Stufe-3-Tests mit 29 Property-Typen samt Roundtrip/
  Negativwert/Rollback, Einheiten, Alias-/Expressionzyklen, unabhaengiger
  Ausdruckskopie, rekursiven Kopien, Container/Origin-Loeschung und Undo,
  Rotationen X/Y/Z/Kombination und inverser Verschiebung, Dirty-/Dateischutz.
  Bericht: `C:/Users/jakob/AppData/Local/Temp/freecad-stage3-final-e78571d1-1011-42a7-849e-d54078ecdf42.json`.
- **MCP Stufe 3 PASS**, zweimal unabhaengig **120 protokollierte Aufrufe**,
  107 Tools/Bridge 0.4.0. Ausschliesslich strukturierter CAD-Aufbau, gleiche
  Namen in zwei Dokumenten, Body/Tip, A1-Parameterteil 32088/38328/49536 mm^3,
  Zyklen/ungueltige Referenz/Innenmasse mit Rollback, Undo/Redo, Kopie/Link,
  externe Links vor/nach Datei-Roundtrip, Loeschbestaetigung/Undo/Redo, Save/
  Reopen/zweite Aenderung/Export. Echter exklusiver Windows-Dateisperrtest:
  file_write_failed mit unbekanntem Dateizustand, Originalbytes unveraendert.
  Finale Berichte, Transkripte, FCStd/STEP/STL und native Backups:
  `C:/Users/jakob/AppData/Local/Temp/freecad-stage3-mcp-scvlev7m/` (report.json,
  Unterverzeichnisse 1 und 2). Cleanup ueber sichere Tools bestanden.
- **Stufe-2-MCP-Vertragsregression PASS**, alle elf Batchoperationen,
  Rollback/Teilfehler/Undo/Redo/Referenzen und Cleanup; **Bestands-Smoke PASS**.
  Dessen Python-Namensraumtest bleibt Altpfadregression, kein CAD-Abnahmeausweg.
- Keine Editorfehler in zehn geaenderten Python-Dateien. Neue Vertrags-/Matrix-
  Abschnitte ohne Markdown-Diagnosen; vorbestehende README-Warnungen belassen.

Zwischenfehler und verifizierte Korrekturen:

1. `Gui.Document.isModified()` existiert nicht; native Property `Modified`
   lesen. App-save setzt dieses GUI-Flag nicht zurueck; nach Erfolg explizit
   loeschen. Native Testfixture vor geschuetztem Edit eigene Transaktion committen.
2. `str(Unit)` ist Diagnose; Einheitensignatur mit mm/kg/s/A/K/mol/cd/deg und
   explizitem `*` serialisieren. Quantity-Eingaben nativ parsen, cm-Skalierung
   erhalten. `getEditorMode()` liefert Statusnamensliste, keine Bitmaske.
3. MCP-Legacy structuredContent ist result-Wrapper; Test liest dort Text-JSON,
   neue ContractResponse direkt. Helferparameter tool_name kollidierte mit
   boolean_cut-Argument; Testhelfer auf tool_identifier umbenannt.
4. Native Aliasablehnung fuer W: Benutzer bestaetigte alternative Aliasnamen.
   Externe Links verlangen gespeicherte Quelle UND gespeicherten Owner.
5. FreeCAD akzeptiert leeres Verzeichnis als Save-Ziel; vor Save regular-file-
   Pruefung ergaenzt, Verzeichnis und bestehende Datei bleiben unveraendert.

Laufzeit/Installation: Zu Beginn nur PID 30336 vorhanden, nicht verwendet oder
beendet. Eigene Entwicklungsinstanz PID 35528/9878 gestartet und fuer interne
native Harnesslaeufe/lesende API-Probes nachgeladen; kein strukturierter MCP-
Abnahmeaufbau ueber diesen Codepfad. Finale neue Instanz 33952/9879 mit sauberem
Modulimport. Bei Schlussabfrage existiert nur noch PID 33952; 9878 nicht mehr
erreichbar, Ursache nicht belegt. Kein Prozess wurde durch diesen Chat beendet.
Finales get_document_state auf 9879: documents={}, active_document=null.
Benutzerdokumente nicht veraendert. Testartefakte bleiben ausschliesslich TEMP.
Standardaddon/MCP-Registrierung nicht aktualisiert. Venv-Import ohne explizites
PYTHONPATH fand alten Client aus D:/Proj/FreeCad/AI_Server; Testtreiber setzen
Workspace-src explizit. Benutzerbetrieb erfordert bewusstes Paket-/Addonupdate
und MCP-Neustart, kein ungefragtes Reload der Benutzersitzung.

Offene Grenzen, keine Stufe-3-Funktionsluecken im dokumentierten Umfang:
keine generischen Methoden/dynamischen Property-Erzeuger, native Typallowlist,
keine Funktionsaufrufe oder externen Expressions, keine revisionsfesten
Topologiereferenzen, keine geometrische Aenderungssimulation, kein verteilter
Datei-/Dokumentrollback. Externe Dokumente explizit recomputen/speichern.
STEP/STL-Ausgaben hier auf Erzeugung geprueft, vollstaendiger Formatrundlauf
bleibt Stufe 11; A1-Sketcher/PartDesign-Aufbau bleibt Stufen 5/6/8.
Stufe 4 ausschliesslich nach neuem Benutzerauftrag.

## Stufe 2: Abschlussprotokoll vom 2026-09-16

Zusaetzlich zum unten historisch erhaltenen 2a-Zwischenstand:

- `schema.py`: zentrale Registrierung ergaenzt alle Parameterbeschreibungen,
  geometrische Einheiten/Koordinatensysteme, Varianten und Fehlerhinweise.
  Verifizierte Alt-Ausnahme: Ellipsenwinkel und Bogenwinkel rad, Constraints Grad;
  Placement/Move/Rotate elternlokal, Top-Level-Primitiven dokumentglobal.
- `transactions.py`: eigene Transaktion, Ablehnung fremder ausstehender
  Transaktionen, Sichtbarkeitswiederherstellung innerhalb der Transaktion,
  Abort/Rollbackstatus. Executor bindet Signaturen, prueft Referenzen, serialisiert
  Mutationsergebnisse vor Commit und schuetzt Undo/Redo/Save/Close bei Fremdbesitz.
- `batch.py` und `execute_batch`: max. 100 Schritte/65536 JSON-Bytes,
  elf explizit erlaubte Operationen, strikte Vorvalidierung, rueckwaerts gerichtete
  gleichdokumentige Ergebnisnamenreferenzen, atomarer Einzeldokument-Batch,
  nichtatomarer Mehrdokument-Teilstatus, nichtmutierende statische Vorschau.
  Datei-I/O/Lifecycle/Undo/Redo/Code/nested Batch ausgeschlossen; Loeschen nur
  unreferenzierter Blaetter. Kein Geometriesimulations-/Abbruchversprechen.
- Capabilities Bridge-API 0.3.0, Infrastrukturflags true, Limits/Allowlist und
  konkrete implementierte/fehlende Optionen. Fach-API-Varianten bleiben ihren
  Stufen zugeordnet. 82 Alttools behalten Ergebnisse/Defaults, drei neue Tools
  versionierte Antworten. Migration und Dateigrenzen in CONTRACTS.
- Part-Ergebnishelfer lehnt leere/ungueltige Formen ab: sonst erschien ein
  fehlgeschlagener Fillet auf Edge999 als Erfolg und verhinderte Rollback.

Finale Verifikation mit Host
`D:/Proj/FreeCad/FreeCad_MCP_Server/.venv/Scripts/python.exe`, Python 3.10.11,
MCP 1.27.1, Serverpaket 0.1.0, Windows 10.0.26200; FreeCAD 1.1.1,
Build 20260414, Commit 0108fd4b4850cc46e625b60e53cea7a7bbe69f8d:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
$env:FREECAD_TEST_PORT = '9877'
.\.venv\Scripts\python.exe tests/mcp_smoke.py --contracts-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py
```

- **28/28 lokale Tests**, final **0.654 s**. Darunter Batch 100/101/Payload,
  Typen/Flags, unbekannte Operationen/Parameter, Forward-/Cross-Doc-Referenzen,
  einmaliger Commit, Rollback-/Teilstatus, Metadaten aller registrierten Felder.
- **24/24 FreeCAD-Integrationstests**, final **4.788 s**. Vom Workspace-Makro
  ueber optionales `FREECAD_INTEGRATION_REPORT` gestartet, bestehender
  `run_tests()`-Harness plus fremde ausstehende Transaktionen in zwei Dokumenten.
  Finaler JSON-Bericht:
  `C:/Users/jakob/AppData/Local/Temp/freecad-stage2-b737020c-5f06-4e0d-90b1-5367b27aed55.json`.
- **MCP-Vertragslauf PASS**, 85 Tools, Bridge 0.3.0, Port 9877. Kein execute_python
  oder anderer freier Code fuer CAD-Aufbau. Gleiche Objektnamen in zwei Dokumenten,
  Referenz-/Schemafehler, Vorschau ohne Mutation, Batchreferenzen, ein Undo/Redo
  fuer atomaren Batch, echter Filletfehler mittendrin, vollstaendiger Rollback,
  Vorvalidierung, Mehrdokument-Erfolg/-Teilfehler, alle elf freigegebenen
  Operationen, analytisches Cutvolumen, gueltige Formen, Loeschschutz und
  Wiederherstellung eines geloeschten Objekts. Testdokumente geschlossen.
- **Bestands-MCP-Smoke PASS**, 85 Tools: Fillet/Messen/Undo/Redo, STEP/STL/OBJ,
  natives PNG, historische Python-Namensraumregression. Letztere bleibt nur
  Alt-Kompatibilitaet, nicht strukturierter Workflowbeweis.
- Keine Editorfehler in 13 geprueften geaenderten Python-Dateien; Syntaxchecks
  fuer beide Liveharnesses bestanden. Keine volle A1-A5-/Modellabnahme behauptet.

Fehlgeschlagene Zwischenlaeufe und Korrekturen:

1. Erster neuer MCP-Lauf meldete Edge999-Fillet als Erfolg: leere Form am
   Part-Ergebnishelfer erkannt, Regressionstest ergaenzt; erneuter Lauf bestanden.
2. Erster CAD-Fremdtransaktionstest benutzte leeres openTransaction; FreeCAD
   HasPendingTransaction war false. Fixture erzeugt jetzt ausstehende Labelaenderung
   und prueft deren Erhalt plus Pending-Status ausdruecklich; bestanden.
3. Erweiterter Variantenlauf fand neue offene Transaktion nach Rollback:
   Sichtbarkeitszuweisungen nach Abort waren Ursache. Jetzt nur geaenderte Werte
   vor Abort innerhalb der eigenen Transaktion setzen. Regression und Live bestanden.
4. Loesch-Rollback veraenderte nur interne Aufzaehlreihenfolge. Snapshot nach
   internem Name kanonisiert; Identitaet/Geometrie/Sichtbarkeit unveraendert, PASS.

Weitere geaenderte Dateien in dieser Fortsetzung: `src/freecad_mcp/schema.py`
(neu), `server.py`; Addon `transactions.py`/`batch.py` (neu), `contracts.py`,
`operations.py`, `gui_executor.py`, `part_ops.py`; Tests `test_batch.py` (neu),
`test_gui_executor.py`, `test_tool_contracts.py`, `mcp_smoke.py`,
`freecad_integration.py`, `start_bridge.FCMacro`; README/CONTRACTS/COVERAGE/
ACCEPTANCE und diese Uebergabe. Bestehende sonstige Aenderungen erhalten.

Sitzung/Installation: Standardinstanz PID 36344 (9875) und vorherige Testinstanz
PID 32320 (9876) unangetastet. Eigene neue Instanzen 22020 und 15196 auf 9877
fuer frisch geladenen Code ersetzt; vor Beenden leer bzw. ausschliesslich
Harness-Dokumente nachgewiesen. PID 15196 nach fehlgeschlagenem Cleanup mit
Stop-Process verworfen, keine Benutzerdateien betroffen. Finale Instanz
**30336**, Start **19:54:00**, Port **9877**, bleibt nach bestandenem Cleanup
ohne Testdokumente offen. Temporaere Smoke-Exporte entfernt; JSON-Testberichte
liegen im TEMP-Verzeichnis. Makro liest optional FREECAD_TEST_PORT (Default 9876)
und FREECAD_INTEGRATION_REPORT. Variablen beim naechsten Start bewusst setzen.
Keine Addoninstallation oder laufende Standard-MCP-Registrierung aktualisiert;
fuer Benutzernutzung vollstaendiges Addonupdate und MCP-Neustart erforderlich.

Abnahme: Stufe-2-Gates laut AGENTS.md und N01/N02 im dokumentierten Umfang
erfuellt. Grenzen bleiben sichtbar: statische Vorschau, begrenzte Batchallowlist,
Alt-Dateiueberschreibverhalten ausserhalb Batch, kein verteilter Rollback,
Namensreferenzen nicht persistent/topologisch revisionsfest, Raw-Python noch
vorhanden. Diese Regeln sind keine stillschweigende Zusage spaeterer Fachstufen.
Stufe 3 nicht begonnen; nur auf neuen Auftrag starten.

## Stufe 2a: Historischer Zwischenstand vom 2026-09-16

Umgesetzt:

- Zwei additive MCP-Tools (jetzt 84): `get_capabilities`, `resolve_reference`.
  Strikte nichtleere Namen; kein Label-/Aktivdokument-Fallback. Versionierte
  Pydantic-Antwort mit Schema, structuredContent, identischem JSON-Text,
  Status/Daten/Referenzen/Warnungen/Fehler. Domainfehler im Vertragsstatus,
  Schemafehler als MCP isError; siehe CONTRACTS.
- Capabilities liefern FreeCAD-Build, Bridge-API 0.2.0, Server-/SDK-Versionen,
  Workbench-Inventar, Einheiten/Koordinaten-Grundvertrag und ehrliche Flags:
  Batch/Vorschau/konsistente Transaktionen false, Raw-Python true.
- GUI-Ausnahmen behalten Typ/Code; RPC behaelt error-Text fuer alte Clients
  und ergaenzt error_details. Client liest alte und neue Antworten und wirft
  FreeCADRemoteError als RuntimeError-Unterklasse. Kein stiller Retry.
- Neue Reads ohne Recompute/GUI-Update/Transaktion. Explizite Namensaufloesung
  ist keine persistente oder topologisch revisionsgesicherte Referenz.
- MCP-Mindestabhaengigkeit 1.27.1 (tatsaechlich gepruefte structured-output API).
  Keine Distributionsversionsanhebung und kein Update der Benutzerinstallation.
- Bestehender Smoke-Harness erhaelt `--contracts-only`, ohne execute_python
  oder anderen freien Code fuer CAD-Aufbau. Test erzeugt zwei eigene Dokumente
  mit SameBox und 1000/2000 mm^3, prueft Referenzen/Fehler/Zustand und Cleanup.

Betroffene Dateien: `src/freecad_mcp/server.py`, `connection.py`,
`freecad_addon/freecad_ai_bridge/contracts.py` (neu), `operations.py`,
`gui_executor.py`, `rpc_server.py`; `tests/test_connection_security.py`,
`test_gui_executor.py`, `test_tool_contracts.py`, `mcp_smoke.py`;
`pyproject.toml`, `README.md`, `docs/CONTRACTS.md` (neu), `docs/COVERAGE.md`,
`docs/ACCEPTANCE.md`, `memory.md`. Vorherige uncommittete Aenderungen erhalten.

Aktuelle Tests, aus Repository-Root, jeweils explizit mit
`D:/Proj/FreeCad/FreeCad_MCP_Server/.venv/Scripts/python.exe`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_connection_security.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_gui_executor.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_tool_contracts.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
.\.venv\Scripts\python.exe -m py_compile tests/mcp_smoke.py
.\.venv\Scripts\python.exe tests/mcp_smoke.py --contracts-only
.\.venv\Scripts\python.exe tests/mcp_smoke.py
.\.venv\Scripts\python.exe -m pip check
```

- Erste gezielte Laeufe: 7 Verbindungstests (0.005 s), 3 GUI-Tests (0.502 s),
  7 Vertragstests (0.562 s) bestanden. Gesamtlauf: **17/17**, **0.886 s**.
- Syntaxcheck bestanden; Editor meldet keine Fehler in zehn geaenderten
  Python-Dateien. Bestehende README-Markdownwarnungen ausserhalb des geaenderten
  Bereichs nicht bereinigt. Neue Vertragsdatei ohne Markdown-Diagnosen.
- Vertrags-Livetest: zuerst zweimal connect fehlgeschlagen; bei lesender
  Diagnose WinError 10061, erste Testinstanz war wieder beendet. Kein CAD-Aufbau
  in den gescheiterten Laeufen. Mit per Start-Process neu gestarteter Instanz
  **PASS**, 84 Tools, structuredContent/JSON-Text, zwei Dokumente/identischer
  Objektname, Fehlercodes/Schema-Negativfaelle, identischer Zustand und Volumen,
  Cleanup bestanden. Keine freie CAD-Codeausfuehrung im Vertrags-Livetest.
- Bestands-Smoke **PASS**: stdio/RPC, Part-Fillet, Messen, Undo/Redo,
  STEP/STL/OBJ, natives MCP-PNG, historischer Python-Namensraumtest. Letzterer
  nur Altpfadregression, kein Nachweis fuer strukturierte CAD-Referenzaufgaben.
- `pip check`: **No broken requirements found.** Kein neuer Lauf der 23
  FreeCAD-Integrationstests oder der Modellabnahme; alte Ergebnisse historisch.

Verifizierte Laufzeit: Host Python **3.10.11**, MCP SDK **1.27.1**, Serverpaket
**0.1.0**, Windows **10.0.26200**. Live FreeCAD **1.1.1**, Build
`20260414 (Git shallow)`, Commit `0108fd4b4850cc46e625b60e53cea7a7bbe69f8d`,
Builddatum `2026/04/14 22:09:59`; Bridge-API **0.2.0**, Vertrag **1.0**.
Workspace-Bridge mit unveraendertem `tests/start_bridge.FCMacro`, Port **9876**;
geladener neuer Vertrag ueber Live-Capabilities und Fehlerpfad nachgewiesen.

Sitzung: erste Prozessabfrage leer, spaeter Standardinstanz PID 36344 mit Port
9875 und erste Testinstanz PID 31304 mit Port 9876. Letztere verschwand; Ursache
nicht belegt. Neu gestartet: **PID 32320**, Startzeit **19:29:25**, via
`Start-Process` mit Workspace-Makro. Kein Prozess durch diesen Chat beendet;
Standardinstanz nicht verwendet. Test-GUI bleibt offen, beide Vertragstest-
Dokumente und Smoke-Dokument geschlossen, temporaere Exporte entfernt.
Keine bleibenden CAD-Artefakte erzeugt, keine Benutzerdateien geaendert.
Prozess-/Portzuordnung im naechsten Chat neu pruefen, nicht voraussetzen.

Offene Gates: feldweise Alt-Schemas/Einheiten/Koordinaten, konkrete Options-
Capabilities statt allein Workbench-Praesenz; vollstaendiges 2b mit
Transaktionsbesitz/Vorschau/Batch, validierten Ergebnisreferenzen, Teilstatus,
Rollback/Undo/Redo bei zwei Dokumenten und fremden Transaktionen, Datei-I/O-
Abgrenzung. Keine vollstaendige Stufe-2-Abnahme und kein Start von Stufe 3.

## Stufe 1: Historisches Ergebnis und Pruefprotokoll vom 2026-09-16

Umgesetzt:

- 82 tatsaechlich lokal registrierte MCP-Tools vollstaendig inventarisiert,
  79 direkte Weiterleitungen und drei Sonderpfade unterschieden. 80 oeffentliche
  CAD-Addon-Funktionen: operations 8, sketcher_ops 26, partdesign_ops 17,
  part_ops 15, view_ops 14. Dokumentstatus ist die zusaetzliche indirekte Funktion.
- 38 Bestandszeilen I01-I38, 22 Ausbauzeilen N01-N22 und drei Ausschlusszeilen
  X01-X03, jeweils mit Status, Art, Varianten/Parametern, FreeCAD-Zielversion,
  Testevidenz/-luecke, Zielstufe und Pruefkriterium. Historische Tests nicht als
  aktuellen Live-Lauf ausgegeben. `vorhanden` und `getestet` sind getrennt.
- Fuenf Referenzaufgaben mit Erstellen/Bearbeiten, Undo/Redo, Negativfaellen,
  Speichern/Schliessen/Oeffnen, weiterer Aenderung und Export definiert:
  Gehaeuse, Welle/Flansch, idealisierter Schraubstock, Gelenkbaugruppe, Zeichnung.
- Gemeinsame numerische Toleranzen, Variantenpruefungen, Datei-/Batch-/Jobregeln,
  Format- und Informationsverlustvertrag sowie Stufen-/Normalmodusgates definiert.
- Begruendete Teilstufen fuer 2-12 vorgeschlagen; keine Reihenfolgeaenderung,
  keine Teilstufe gestartet. Keine API-Aenderung umgesetzt.

Betroffene Dateien dieses Chats: nur `docs/COVERAGE.md`, `docs/ACCEPTANCE.md`
und `memory.md`. Bestehende uncommittete Code-/Demoaenderungen erhalten.

Aktuelle Verifikation (aus Repository-Root, ohne FreeCAD-Verbindung):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_tool_contracts.py" -v
```

- Ergebnis: **4 Tests bestanden**, Laufzeit 0.405 s. Geprueft: Weiterleitungsziele
  und Argumentnamen, oeffentliche `*_ops.py`-Funktionen, fuenf ergaenzte
  Registrierungen und gemocktes natives MCP-Bild. Keine Geometrieabnahme.
- Einmaliger lesender Python-Pruefblock per PowerShell-Here-String an
  `.\.venv\Scripts\python.exe -`: `asyncio.run(server.mcp.list_tools())`,
  `inspect.signature` und AST-Auswertung der Workspace-Dateien.
  Ergebnis: **82 Tools, 79 direkte Ziele, 80 oeffentliche CAD-Funktionen**;
  Interpreter **Python 3.10.11**, absolut
  `D:/Proj/FreeCad/FreeCad_MCP_Server/.venv/Scripts/python.exe`.
- Zweiter einmaliger lesender Pruefblock, gleicher Interpreter: Markdown-
  Inventarnamen gegen reale Registrierung, eindeutige IDs, lokale Links,
  ASCII-Text, A1-A5-Ueberschriften und analytische Volumen geprueft.
  Erster Lauf fand einen Dokumentations-Rechenfehler: Gehaeuse L=100/t=3
  hat 38328 statt 40328 mm^3. Wert korrigiert und denselben Check erweitert
  erneut ausgefuehrt: **PASS**, 82 Tools genau einmal, 63 eindeutige Funktions-IDs,
  Links/ASCII gueltig, A1-A5 vorhanden, A1/A2/A3-Volumen nachgerechnet.
- Abschliessender lesender Pruefblock fuer alle drei Dokumente: **PASS** fuer
  lokale Links, ASCII, konsistente Tabellenspalten und Stufe 2 weiterhin
  `Nicht begonnen`. Markdown-Diagnose fand anfangs zwei fehlende finale
  Zeilenumbrueche in den neuen Dokumenten; diese wurden ergaenzt.
- Die einmaligen Pruefbloecke sind im Chat-Toolprotokoll, kein neuer Testharness
  im Repository angelegt. Kein kompletter lokaler 11-Test-Lauf, kein neuer
  FreeCAD-Integrationstest, MCP-stdio-Smoke oder Modelltest: reine Dokumentations-
  stufe, keine funktionale Aenderung; solche Ergebnisse bleiben historisch.

Erfuellte Stufe-1-Lieferkriterien: Bestandsinventar, begrenzte Variantenmatrix,
messbarer Abnahmevertrag, Referenzaufgaben, sichtbare Luecken/Ausschluesse,
Stufenabgleich und Uebergabe. **Abnahmegate erfuellt: Benutzerbestaetigung von
D1-D5 am 2026-09-16 durch Antwort "ja" auf die Umfangsfrage.** Stufe 2 bleibt
unbeauftragt und nicht begonnen. Nur Freigabestatus und Uebergabe in den drei
Dokumenten aktualisiert; keine funktionalen Aenderungen oder neuen CAD-Tests.

Bestaetigte Entscheidungen und verbleibende technische Punkte
(Details in ACCEPTANCE D1-D6):

- D1: Kernumfang/Teilstufen und fuenf idealisierte Referenzen bestaetigt;
  historische 17-Koerper-Demo ist bewusst kein Pflichtminimum.
- D2: Fuenf native Gelenktypen, TechDraw-Varianten, begrenztes Draft/Mesh und
  Formate FCStd, STEP AP214/AP242, STL, OBJ, planares DXF/SVG, Zeichnungs-PDF/SVG.
  Native API-/Enum-Verfuegbarkeit und STEP-Farb-/Strukturerhalt noch nicht live
  belegt; fehlende Pflichtvariante blockieren, nicht still streichen.
- D3: Numerische Toleranzen, diskrete statische Kollisionspruefung, vereinfachte
  Gewinde und Ausschluss von Fertigungs-/Festigkeitszusagen bestaetigt.
- D4: Maximal 100 Batchschritte; Einzeldokument atomar, mehrere expliziter
  Teilstatus; Dateien separat; kein garantierter Abbruch laufender Kerneljobs.
- D5: Normalmodus ohne freie Codepfade, dokumentierte Alt-API-Migration;
  konkrete Schemas/Fehlercodes in Stufe 2, optionale Entwicklermodusentscheidung
  spaetestens Stufe 12. Bestaetigung ist noch kein Implementierungsauftrag.
- D6 ist vorgegeben: FEM ausgeschlossen, CAM/BIM nicht aktiviert.

Installation/Laufzeit/Dateien: Kein FreeCAD-Prozess gestartet, verbunden,
beendet oder neu geladen; keine Addon-Installation geaendert. Keine Testdokumente
oder CAD-Exportdateien erzeugt; bestehende offene Benutzerdokumente nicht
inspiziert oder veraendert. Aktueller GUI-/Bridge-Zustand bleibt unbekannt.

## Bereits umgesetzte Ausgangsbasis

Aus dem vorherigen Implementierungschat, ausfuehrlich in `docs/AUDIT.md`:

- Urspruenglich 77 registrierte Tools; nach Ergaenzung 82. Die alte README-
  Angabe von 84 war falsch. Nicht mit vollstaendiger API-Abdeckung verwechseln.
- Neue Tools: subtraktiver Loft/Pipe, Part-Fillet/-Chamfer und OBJ-Export.
- RPC-Allowlist fuer oeffentliche, im Addon definierte Funktionen; Loopback-
  Bindung, Socket-Timeout und Server-Cleanup verbessert.
- Frischer gemeinsamer Python-Namensraum je Skriptaufruf; Futures verwerfen
  abgelaufene noch nicht gestartete GUI-Auftraege.
- Transaktionen fuer strukturierte Modellieroperationen in bestehenden
  Dokumenten, Undo/Redo/Rollback und Fix fuer geschlossene Dokumentwrapper.
- Sketcher: echte Freiheitsgrade, Punktfixierung, XZ/YZ-Offsets,
  Liniensymmetrie und tangential verbundene parametrische Langloecher.
- PartDesign: symmetrische Pads, Loft/Pipe-API, Achsen/Ebenen fuer Muster,
  Gewindebohrungen, Draft-Neutralebene, Featurefehler und Tip-Sichtbarkeit.
- Part: parametrische Kantenfeatures und richtige X/Y/Z-Rotationszuordnung.
- Export: MeshPart-Triangulation, sichtbare Endergebnisse ohne Body-Duplikate,
  leere Auswahl als Fehler und STEP/STL/OBJ-Roundtrips.
- Screenshots: richtiges Dokument, native MCP-Bilder, temporaere Dateien und
  aktualisierter GUI-Zustand vor Kamera-Fit.

Diese Verbesserungen nehmen Stufe 2 bis 8 teilweise vorweg, erfuellen aber
nicht automatisch deren wesentlich breitere Abnahmekriterien.

## Historisch verifizierte Tests

Letzter dokumentierter funktionaler Pruefstand: 2026-09-15 im Audit und
vorherigen Implementierungschat. In diesem Planungsauftrag nicht erneut
ausgefuehrt. Bei spaeteren Aenderungen aktuelle Ergebnisse neu eintragen.

- 11 lokale unittest-Tests erfolgreich.
- 23 FreeCAD-Integrationstests erfolgreich.
- Echter MCP-stdio-Smoke-Test erfolgreich; 82 Tools registriert.
- Modelldatei erneut geoeffnet: 17 gueltige Einzelkoerper und 18 vollstaendig
  bestimmte Skizzen; STEP: 17 gueltige Solids; STL: geschlossen, 12.254 Facetten.
- Modell-STEP relative Volumenabweichung: ca. 2.45e-7;
  STL relative Volumenabweichung: ca. 5.51e-4.
- Nicht jedes bestehende Tool hat einen eigenen Live-Test. Vertragspruefung
  aller Weiterleitungen ist keine geometrische Vollabnahme aller Varianten.

Vorhandene Befehle, aus dem Repository-Root:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python tests/mcp_smoke.py
```

Der Smoke-Test erwartet standardmaessig die isolierte Bridge auf Port 9876;
der Port ist ueber `FREECAD_TEST_PORT` aenderbar. Interpreter und Abhaengigkeiten
vor Ausfuehrung neu feststellen, nicht aus alten Terminalangaben ableiten.

Live-Testprogramme innerhalb der FreeCAD-GUI, absolute Pfade anpassen:

```python
import runpy
result = runpy.run_path("D:/Proj/FreeCad/FreeCad_MCP_Server/tests/freecad_integration.py")["run_tests"]()
result = runpy.run_path("D:/Proj/FreeCad/FreeCad_MCP_Server/tests/verify_model.py")["verify_model"]()
```

`run_tests(pattern="test_export*")` erlaubt fokussierte Tests. Diese internen
Python-Testharnesses bleiben erlaubt. Die neuen Referenzaufgaben muessen
zusatzlich ohne freie Python-Ausfuehrung ueber MCP abgenommen werden.

## Umgebung und Installation

- Workspace: `D:/Proj/FreeCad/FreeCad_MCP_Server`.
- Verifiziert mit FreeCAD 1.1 unter Windows und MCP-Host Python 3.10.
- FreeCAD-Programm: `C:/Program Files/FreeCAD 1.1/bin/freecad.exe` (seit 2026-11-10
  Version 1.1.4; 1.1.1 deinstalliert). MCP-SDK venv 1.30.0, pyproject `>=1.30.0,<2`.
- Installiertes Addon beim letzten Abgleich:
  `%APPDATA%/FreeCAD/v1-1/Mod/FreecadAIBridge`.
- Vor Update wurde gesichert nach:
  `%APPDATA%/FreeCAD/v1-1/FreecadAIBridge_Backup_20260915_231952`.
- Alle elf installierten Python-Dateien stimmten beim letzten Hashvergleich
  mit dem Workspace ueberein. Kein Nachweis fuer den aktuellen geladenen Code.
- `tests/start_bridge.FCMacro` startet eine workspace-basierte Bridge auf
  Port 9876 in einer separaten FreeCAD-Instanz. Standardinstallation: Port 9875.
- Letzte Arbeitsinstanz enthielt das Schraubstockmodell. Prozess-IDs,
  Verbindungen und offene Dokumente sind nicht chatuebergreifend verlaesslich.
- Addon-Aenderungen erfordern Reload/Neustart; MCP-Schemaaenderungen erfordern
  MCP-Neustart. Benutzersitzung nicht ungefragt beenden oder ueberschreiben.
- Viele bestehende Codeaenderungen sind noch uncommitted. Aktuellen Git-Status
  pruefen und alle vorhandenen Aenderungen erhalten; keine automatischen Commits.

## Relevante Dateien und Modell

- `src/freecad_mcp/server.py`: MCP-Werkzeugregistrierung und Weiterleitung.
- `src/freecad_mcp/connection.py`: XML-RPC-Client.
- `freecad_addon/freecad_ai_bridge/`: Executor, Sicherheit und CAD-Operationen.
- `tests/test_*.py`: lokale Regressionen und Werkzeugvertraege.
- `tests/freecad_integration.py`: Live-Geometrietests.
- `tests/mcp_smoke.py`: echter MCP-stdio-End-to-End-Test.
- `tests/verify_model.py`: gespeichertes Beispiel und Exporte pruefen.
- `models/praezisions_schraubstock.py`: reproduzierbarer Demoaufbau in Etappen.
- `examples/Praezisions_Schraubstock_MCP.FCStd` sowie `.step`, `.stl`, `.png`:
  Schraubstock mit 17 Koerpern, 133 Baumobjekten, 18 bestimmten Skizzen.
- Modell hat vereinfachtes Gewinde, keine zertifizierte Belastbarkeit und keine
  vollstaendige globale Parameterverknuepfung. Bisher per Python aufgebaut;
  daher noch kein Beweis fuer den neuen Workflow ohne Python-Ausweichweg.

## Verifizierte technische Stolperstellen

- `Sketch.solve()` liefert Solverstatus, nicht Freiheitsgrade; `DoF` und
  `FullyConstrained` verwenden. Kein `Sketcher.Constraint("Lock", ...)`.
- FreeCAD 1.1 Pad: `SideType`; aelterer Fallback: `Midplane`.
- PartDesign-Loft/Pipe haben keine `Solid`-Eigenschaft. Shell-Anforderungen
  gehoeren zu Part und werden bisher fuer PartDesign abgelehnt.
- Musterreferenzen sind LinkSub-Verweise auf Body-OriginFeatures nach `Role`.
- Hole muss vor Zuweisung von `Depth` im Body sein. ISO-Groessen heissen
  beispielsweise `M6x1.0`, nicht einfach `M6`.
- GUI vor `fitAll()` aktualisieren; nach Mesh-Export vor Bildausgabe erneut
  aktualisieren/einpassen. Sonst kann die Vorschau abgeschnitten erscheinen.
- Roh-Python ist keine Sandbox. Loopback ohne Authentifizierung ist nur fuer
  vertrauenswuerdige lokale Clients geeignet; keine Portweiterleitung.
- Bereits laufende CAD-Berechnungen koennen nach Timeout noch fertig werden.
- Pylance-MCP benoetigt hier explizit `workspaceRoot`. `rg` war nicht verfuegbar.

## Pflege bei jeder Uebergabe

Folgenden Block pro bearbeiteter Stufe ergaenzen und oben Status/Naechsten
Schritt aktualisieren. Wiederkehrende Basisinformationen nicht duplizieren.
Zusaetzlich je abgeschlossenem Schritt einen datierten Kurzeintrag oben in
[CHANGELOG.md](CHANGELOG.md) ergaenzen (Neu/Geaendert/Behoben/Tests/Doku).

```text
Datum / Stufe / Status:
Umgesetzt (konkrete Funktionen und Varianten):
Betroffene Dateien und API-Aenderungen:
Tests (Befehl, Umgebung, Ergebnis; nicht ausgefuehrte Tests mit Grund):
Abnahmekriterien (erfuellt / offen):
Entscheidungen und begruendete Planabweichungen:
Blocker oder verbleibende Teilaufgaben:
Installation / geladener Code / offene Testdokumente:
Konkreter Startauftrag fuer den naechsten Chat:
```


## 2026-12-03 - Stufe 14c-4 (BIM-Restpunkte 14b/14c)
Umgesetzt: `bim_create_section_view`, Grid `row_sizes`/`column_sizes`, Schedule-Filter `ifc_type`/`material`; Grenzen in docs/BIM.md, CONTRACTS.md, capabilities. Geprueft: Host 83/83, nativ test_stage14* 7/7, MCP-Gate stage14a_bim.py Exit 0 (214 Tools; `bim` allein 89). Offen: 14d (IFC), voller `--stage12-only`-Lauf (50 Gates) auf Endstand.


## 2026-12-03 - Stufe 14d (IFC)
Umgesetzt: `bim_export_ifc`, `bim_inspect_ifc`, `bim_import_ifc` (NativeIFC, geometry-only; Dialog per silent=True unterdrueckt). Geprueft: Host 84/84, nativ test_stage14d OK, MCP-Gate stage14a_bim.py Exit 0 (217 Tools; `bim` allein 92). Offen: volle native Suite auf Endstand, voller `--stage12-only`-Lauf, 14e Gesamtabnahme.

## 2026-12-03 - Stage-12-Gesamtlauf auf Stand 14d
Lauf 1: A1 (Gate 8) Redo-Zustand-Fehler, A1 einzeln Exit 0. Lauf 2: Gates 1-21 PASS, Gate 22 stage12b_mesh `mesh_to_shape` transport_error timed out, 22-50 nicht gelaufen. Kein 50/50 auf diesem Stand; naechster Einstieg: Einzelgates ab 22 (`--stage12b-mesh-only` usw.) oder Wiederholung.
