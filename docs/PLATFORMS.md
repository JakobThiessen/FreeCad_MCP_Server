# Plattformen: was geprueft ist und wie man weitere prueft (Plan E, 2026-12-21)

Ehrlicher Stand: **geprueft** ist Windows 11 und Ubuntu 24.04 unter WSL2 (jeweils FreeCAD 1.1.4 und 26.3.0). Alles andere ist **nicht geprueft**;
es fehlt Hardware bzw. Zugang (kein Mac, kein natives Linux, in WSL2 kein `sudo`-Passwort fuer Flatpak). Die Pfadlogik der Installation ist
per Host-Test abgedeckt (`tests/test_cli.py::test_default_mod_dir_posix`: nativer Linux-Pfad, Flatpak-Pfad `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1`,
macOS-Pfad `~/Library/Application Support/FreeCAD/v1-1`); dass FreeCAD dort das Addon tatsaechlich laedt, ist daraus **nicht** belegt.

| Plattform | Status | Nachweis / Luecke |
|---|---|---|
| Windows 11, FreeCAD 1.1.4 und 26.3.0 | geprueft (Referenz) | Stage 12 (66/66), native Suite 139/139, 16 Opt-in-/Agenten-Gates, `freecad-smoke` lokal (Stand 2.0.0, 2026-12-27) |
| Ubuntu 24.04 unter WSL2, AppImage 1.1.4 und 26.3.0, Xvfb/WSLg | geprueft | Stage 12 66/66, native Suite 139/139, 16 Opt-in-/Agenten-Gates (Stand 2.0.0, 2026-12-27; A2/A3 auf 1.1.4 nur mit eigenen Ports, siehe Release-Text); Skripte `scripts/` und README "Linux" |
| Natives Linux (Wayland/X11, Distribution-Pakete, andere Python-Version) | nicht geprueft | Ablauf unten |
| Flatpak (`org.freecad.FreeCAD`) | nicht geprueft | Sandbox: Addon-Pfad und Loopback-Port aus dem Host pruefen |
| macOS (Apple Silicon/Intel) | nicht geprueft | Pfade, Gatekeeper beim App-Start, `AppRun` gibt es nicht (Start ueber `FreeCAD.app/Contents/MacOS/FreeCAD`) |

## Pruefablauf fuer eine neue Plattform (jeweils Ergebnis in `memory.md` eintragen)
1. **Installation:** `freecad-mcp doctor` (Ausgabe sichern), `freecad-mcp install-addon --dry-run`; stimmt das Ziel mit `FreeCAD.getUserAppDataDir()` in FreeCAD ueberein? Wenn nicht, `--target` angeben und Abweichung melden.
2. **Start:** FreeCAD starten, in der Berichtsansicht muss "AI Bridge RPC server started" stehen; `freecad-mcp doctor` meldet Port erreichbar und Addon-Version.
3. **Gates (kurz):** `python tests/stagea1_multi_instance.py --freecad <FreeCAD-Programm>` (zwei Instanzen), `stagea3_token.py` (Token), `stagec7d_approval.py` (Freigabedialoge); auf Linux/macOS zusaetzlich `FREECAD_TEST_EXE=<Programm>`.
4. **Nativ:** `tests/freecad_integration.py` ueber `tests/start_bridge.FCMacro` mit `FREECAD_INTEGRATION_REPORT` (README "Tests"); erwartet derzeit 137/137.
5. **Gesamt:** `python tests/run_stage12_parallel.py --freecad <Programm> --workers 2` (66/66 erwartet).
6. **Melden:** FreeCAD-Version, Betriebssystem, Python-Version, `doctor`-Ausgabe, fehlgeschlagene Gates mit Ausgabe.

## Bekannte plattformspezifische Punkte
- Linux headless: Xvfb noetig (README "Linux", Startskript im Repository); TechDraw-Rendering und Freigabedialoge brauchen eine Qt-Anzeige.
- Das Addon kopiert nichts ausserhalb des Mod-Ordners; Loeschen/Ueberschreiben nur beim Installieren und nur mit Sicherung (`install-addon`).
- Flatpak: das Addon laeuft im Sandbox-Prozess; der MCP-Server auf dem Host erreicht `127.0.0.1:<Port>` nur, wenn die Sandbox den Port nach aussen freigibt (`--share=network` genuegt fuer Loopback im gemeinsamen Netzwerk-Namensraum). Ungeprueft.
