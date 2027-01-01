# Linux und Betrieb ohne Fenster

[English](LINUX.md) | **Deutsch**


**Status:** getestet unter Ubuntu 24.04 in WSL2 mit dem FreeCAD-1.1.4-AppImage (Python 3.12, `mcp` 2.3.0). Windows bleibt die Referenzplattform; eine native Linux-Maschine, Flatpak, Distributionspakete und macOS wurden **nicht** getestet.

| Prüfung unter Linux | Ergebnis |
|---|---|
| `--stage12-only` (alle 50 Gates, Normalmodus, echter MCP-Transport) | bestanden (1 h 02 min) |
| `live_addon_operations.py` (Installation/Update, Prozessverlust, Timeout) | bestanden (3 Phasen) |
| `--stage10a-render` (PDF/SVG-Render-Prüfungen) | bestanden |
| Headless auf virtuellem Display (Xvfb): contracts, 4a, 6, 9, 10a-render, 11a, 11bc | bestanden |
| `freecad-mcp doctor`, `install-addon` (Standardpfad gefunden), Host-Tests | bestanden (78/78) |
| BIM-Gate (14a) und FEM-Gates (15a-15d), FreeCAD 26.3.0 und 1.1.4 (2026-12-05) | bestanden |
| `live_addon_operations.py`, FreeCAD 26.3.0 und 1.1.4 (2026-12-05) | bestanden (je 3 Phasen) |
| native Suite, FreeCAD 26.3.0 und 1.1.4 (2026-12-05) | je 95/95 |

```bash
# AppImage ohne FUSE: einmal entpacken, dann die GUI starten (das Addon startet die Bridge auf Port 9875)
./FreeCAD_1.1.4-Linux-x86_64-py311.AppImage --appimage-extract
./squashfs-root/AppRun &            # FreeCAD einmal starten, damit ~/.local/share/FreeCAD/v1-1 existiert

pipx install .                      # oder: pip install -e . in einer venv
freecad-mcp install-addon           # -> ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge (oder --target)
freecad-mcp doctor
```

- **Addon-Ordner:** `FreeCAD.getUserAppDataDir()` lieferte `~/.local/share/FreeCAD/v1-1/`. `install-addon` nutzt ihn automatisch, wenn genau ein Ordner `FreeCAD/v1-1` existiert; sonst `--target` angeben.
- **Ohne Display (Server, CI):** virtuelles Display starten und FreeCAD darauf ausführen, z. B. `Xvfb :99 -screen 0 1280x1024x24 +extension GLX &` und `DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ./squashfs-root/AppRun`. Qts Plattform `offscreen` ist **nicht** geeignet: Sie hat keinen OpenGL-Kontext, Screenshots und 3D-Ansichten schlagen fehl (zudem erzwingt `AppRun` des AppImage `QT_QPA_PLATFORM=xcb`).
- **Tests unter Linux:** `pip install pymupdf==1.28.2` (TechDraw-Render-Gate). `live_addon_operations.py` braucht `FREECAD_TEST_EXE` (z. B. `squashfs-root/AppRun`) und `FREECAD_12C_OLD_PYTHON` (venv mit `mcp[cli]==1.30.0` für den alten Referenz-Host) und darf nicht als root laufen. Jeden `--stage12-only`-Lauf auf einer frischen FreeCAD-GUI starten und deren Fenster während der Tests nicht bedienen.
- **Plattformunterschied (Solver):** Der native Assembly-Solver entscheidet bei genau +-90 Grad Offset-Rotation den Gleichstand unterschiedlich (Windows +90, Linux -90, beides gültige gespiegelte Lösungen); der Test akzeptiert beide, andere Winkel sind identisch.

## Betrieb ohne Fenster

```bash
freecad-mcp headless                                   # sucht freecadcmd, Port 9875
freecad-mcp headless --freecad <Pfad zu freecadcmd oder AppRun> --port 9876
```

Der Befehl laesst die Bridge in `freecadcmd` laufen, bis er mit Strg+C beendet wird; MCP-Server und Client wie gewohnt. Modellieren,
Dokumente, Messen, TechDraw-Seiten und Masse, FEM, CAM und Datei-Export funktionieren. Alles, was ein Fenster braucht, wird mit
`gui_required` abgelehnt: Bilder und 3D-Ansicht, Farben und Transparenz, TechDraw-Export, Berichtsansicht. STEP wird ohne Farben
geschrieben und gelesen, Freigabedialoge (`FREECAD_MCP_CONFIRM`) gelten immer als abgelehnt, das CAM-Dressup Lead-in/out und die
Groesse von Draft-Texten sind nicht verfuegbar. Geprueft mit FreeCAD 1.1.4 und 26.3.0 unter Windows und Linux.
