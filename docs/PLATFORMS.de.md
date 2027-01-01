# Plattformen: was geprueft ist und wie man weitere prueft (Plan E, 2026-12-21)

[English](PLATFORMS.md) | **Deutsch**


Ehrlicher Stand: **geprueft** ist Windows 11 und Ubuntu 24.04 unter WSL2 (jeweils FreeCAD 1.1.4 und 26.3.0). Alles andere ist **nicht geprueft**;
es fehlt Hardware bzw. Zugang (kein Mac, kein natives Linux, in WSL2 kein `sudo`-Passwort fuer Flatpak). Die Pfadlogik der Installation ist
per Host-Test abgedeckt (`tests/test_cli.py::test_default_mod_dir_posix`: nativer Linux-Pfad, Flatpak-Pfad `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1`,
macOS-Pfad `~/Library/Application Support/FreeCAD/v1-1`); dass FreeCAD dort das Addon tatsaechlich laedt, ist daraus **nicht** belegt.

| Plattform | Status | Nachweis / Luecke |
|---|---|---|
| Windows 11, FreeCAD 1.1.4 und 26.3.0 | geprueft (Referenz) | Stage 12 (66/66), native Suite 150/150, 17 Opt-in-/Headless-/Agenten-Gates, `freecad-smoke` lokal (Stand 2.3.0, 2026-12-28) |
| Ubuntu 24.04 unter WSL2, AppImage 1.1.4 und 26.3.0, Xvfb/WSLg | geprueft | Stage 12 66/66, native Suite 150/150, 17 Opt-in-/Headless-/Agenten-Gates (Stand 2.3.0, 2026-12-28); Skripte `scripts/` und README "Linux" |
| Natives Linux (Wayland/X11, Distribution-Pakete, andere Python-Version) | nicht geprueft | Ablauf unten |
| Flatpak (`org.freecad.FreeCAD`) | nicht geprueft | Sandbox: Addon-Pfad und Loopback-Port aus dem Host pruefen |
| macOS (Apple Silicon/Intel) | nicht geprueft | Pfade, Gatekeeper beim App-Start, `AppRun` gibt es nicht (Start ueber `FreeCAD.app/Contents/MacOS/FreeCAD`) |

## Pruefablauf fuer eine neue Plattform (jeweils Ergebnis in `memory.md` eintragen)
1. **Installation:** `freecad-mcp doctor` (Ausgabe sichern), `freecad-mcp install-addon --dry-run`; stimmt das Ziel mit `FreeCAD.getUserAppDataDir()` in FreeCAD ueberein? Wenn nicht, `--target` angeben und Abweichung melden.
2. **Start:** FreeCAD starten, in der Berichtsansicht muss "AI Bridge RPC server started" stehen; `freecad-mcp doctor` meldet Port erreichbar und Addon-Version.
3. **Gates (kurz):** `python tests/live_agents_instances.py --freecad <FreeCAD-Programm>` (zwei Instanzen), `live_agents_token.py` (Token), `live_agents_approval.py` (Freigabedialoge); auf Linux/macOS zusaetzlich `FREECAD_TEST_EXE=<Programm>`.
4. **Nativ:** `tests/freecad_integration.py` ueber `tests/start_bridge.FCMacro` mit `FREECAD_INTEGRATION_REPORT` (README "Tests"); erwartet derzeit 150/150.
5. **Gesamt:** `python tests/run_stage12_parallel.py --freecad <Programm> --workers 2` (66/66 erwartet).
6. **Melden:** FreeCAD-Version, Betriebssystem, Python-Version, `doctor`-Ausgabe, fehlgeschlagene Gates mit Ausgabe.

## Bekannte plattformspezifische Punkte
- Linux headless: Xvfb noetig (README "Linux", Startskript im Repository); TechDraw-Rendering und Freigabedialoge brauchen eine Qt-Anzeige.
- Das Addon kopiert nichts ausserhalb des Mod-Ordners; Loeschen/Ueberschreiben nur beim Installieren und nur mit Sicherung (`install-addon`).
- Flatpak: das Addon laeuft im Sandbox-Prozess; der MCP-Server auf dem Host erreicht `127.0.0.1:<Port>` nur, wenn die Sandbox den Port nach aussen freigibt (`--share=network` genuegt fuer Loopback im gemeinsamen Netzwerk-Namensraum). Ungeprueft.
