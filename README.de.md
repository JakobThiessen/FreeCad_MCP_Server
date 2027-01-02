# FreeCAD MCP Server

<p align="center">
  <a href="https://x.com/JakobThiessen"><img src="https://img.shields.io/badge/X-Follow-000000?style=for-the-badge&logo=x&logoColor=white" alt="X"></a>
  <a href="https://www.linkedin.com/in/jakob-thie%C3%9Fen-06369038a"><img src="https://img.shields.io/badge/LinkedIn-Profile-blue?style=for-the-badge" alt="LinkedIn"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases/latest"><img src="https://img.shields.io/github/v/release/JakobThiessen/FreeCad_MCP_Server?sort=semver&label=release&style=for-the-badge" alt="Release"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases"><img src="https://img.shields.io/github/downloads/JakobThiessen/FreeCad_MCP_Server/total?style=for-the-badge" alt="Downloads"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJakobThiessen/FreeCad_MCP_Server%2Ftraffic-data%2Fbadge-clones.json&style=for-the-badge" alt="Clones"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/JakobThiessen/FreeCad_MCP_Server?style=for-the-badge" alt="MIT license"></a>
  <a href="#freecad-versionen"><img src="https://img.shields.io/badge/Windows-Referenz-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows"></a>
  <a href="#linux-und-betrieb-ohne-fenster"><img src="https://img.shields.io/badge/Linux-getestet%20(WSL2%20%2F%20Ubuntu%2024.04)-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"></a>
</p>

[English](README.md) | **Deutsch**

Ein MCP Server der Claude (und andere AI-Assistenten) direkt mit einer laufenden FreeCAD-Instanz verbindet: 233 Werkzeuge fuer Dokumente, Parameter, Geometrieauswahl, Messung, Sketcher, Part, PartDesign, native Assembly, TechDraw, Draft, Mesh und Austausch. Die vereinbarten CAD-Aufgaben lassen sich ueber strukturierte Werkzeuge erledigen, ohne Python zu schreiben. Er deckt den vereinbarten Kernumfang ab, nicht saemtliche Workbenches oder Funktionen.

<p align="center"><img src="docs/media/flange-shaft.gif" alt="Flanschwelle Schritt fuer Schritt per MCP-Aufruf aufgebaut: Profil, Revolution, Verrundungen, Fasen, Sicherungsringnut, Passfedernut, Senkbohrungen, Polarmuster" width="640"></p>
<p align="center"><sub><b>Flanschwelle</b> (118 mm, Flansch Ø60), ausschliesslich mit MCP-Werkzeugen gebaut: Profilskizze, Revolution, Verrundungen/Fasen, Nut, Passfedernut, Senkbohrungen und Polarmuster.</sub></p>

<table>
  <tr>
    <td><img src="docs/media/build-housing.gif" alt="Skizze, Pad, Pocket und Bohrungen per MCP-Aufruf erzeugt" width="420"></td>
    <td><img src="docs/media/parametric-edit.gif" alt="Aenderung von Tabellenparametern aktualisiert das PartDesign-Modell" width="420"></td>
  </tr>
  <tr>
    <td><img src="docs/media/techdraw-views.gif" alt="TechDraw-Seite mit Drauf-, Vorder-, Seitenansicht und Schnitt aus dem Modell" width="420"></td>
    <td><img src="docs/media/assembly-joints.gif" alt="Native Assembly mit Drehgelenk und Schubgelenk in Bewegung" width="420"></td>
  </tr>
</table>

<sub>Alle vier Demos entstanden ausschliesslich mit den strukturierten MCP-Werkzeugen (keine Python-Ausfuehrung): Gehaeuseaufbau, Parameteraenderung, TechDraw-Ansichten, Baugruppengelenke. Frames stammen aus `capture_view` und `techdraw_export_page`; siehe [docs/media/README.md](docs/media/README.md).</sub>

**Wichtig zu wissen**

- Batches: `execute_batch` fuehrt 1..100 Schritte aus 27 erlaubten Operationen (ein ganzes PartDesign-Teil: Variablen, Body, Bezugselemente, Skizze, `sketch_add_profile`, Pad, Pocket, Revolution, Groove, Hole, Loft, Muster) aus; atomar in einem Dokument, mit explizitem Teilstatus ueber mehrere Dokumente. `get_capabilities` meldet Versionen und Funktionen.
- Speichern und Loeschen: `save_document_safe` / `close_document_safe` verwenden (bestehende Dateien verlangen `overwrite=true`). `delete_object` lehnt referenzierte Objekte ab; dafuer `preview_delete` und `delete_objects` mit bestaetigter Menge nutzen.
- Die geometrische Auswahl ist revisionsgeprueft. Nach Modellaenderungen Auswahlen, Supports und Zielflaechen neu abfragen; bei `stale_selection` erneut geometrisch suchen. Alte EdgeN/FaceN-Strings haben keinen Revisionsschutz.
- Sketch-Koordinaten sind lokal XY. Part-Ableitungen (Offset, Schnitte usw.) sind statisch und werden bei Quellaenderungen nicht parametrisch nachgerechnet.
- Kollisions- und Kontaktpruefungen sind statisch; es gibt keine kontinuierliche Kollisions- oder Sicherheitszusage. Gueltige CAD-Geometrie sagt nichts ueber Festigkeit oder Fertigbarkeit aus.
- Freie Python-Ausfuehrung ist im Normalmodus deaktiviert.

## Ausprobieren

Nach dem Verbinden zum Beispiel:

> Konstruiere ein Gehaeuse 100 x 70 x 40 mm mit verschraubtem Deckel (M3), setze ein 12-mm-Kabelloch in eine Seitenwand, zeige mir einen Schnitt und speichere es.

Die KI nutzt `partdesign_enclosure`, eine Skizze mit Pocket, `capture_view` mit `section` und `save_document_safe`.
Alle Masse bleiben in einem VarSet: "mach es 20 mm laenger" aendert Unterteil und Deckel gemeinsam.

**Demos:** sieben ausführbare Beispiele (Gehäuse, FEM-Vergleich, Fräsen, BIM, Schraubstock, Schritt für Schritt, Zykloidgetriebe) liegen in [demos](demos/README.de.md).

<p align="center"><img src="demos/07_cycloidal_drive/preview.gif" width="560" alt="Ein Zykloidgetriebe 19:1 aus 71 Bauteilen wird montiert und dreht sich, gebaut über MCP-Tools"></p>
<p align="center"><b>Zykloidgetriebe 19:1 für NEMA 23:</b> 71 Bauteile, auf Kollisionen und freie Montagewege geprüft, mit neun
Fertigungszeichnungen, Stückliste, Fräsprogrammen und Festigkeitsrechnung. Noch nicht gebaut. <a href="demos/07_cycloidal_drive/README.md">Zur Demo (Englisch)</a></p>

<p align="center"><img src="demos/06_step_by_step/preview.gif" width="400" alt="Ein Flansch entsteht Schritt für Schritt über MCP-Tools">
<img src="demos/05_vise/motion.gif" width="426" alt="Eine Schraubstock-Baugruppe schließt sich, auf Kollisionen geprüft"></p>

**In Arbeit (nicht veroeffentlicht):** Opt-in-Toolsets fuer Zahnraeder, Wellen, Federn, Ventile, Motoren, Holz, Bau, Stahlbau, 3D-Druck und Laserzuschnitt, 32 Skills; siehe [docs/WORKSHOP.de.md](docs/WORKSHOP.de.md).

**Stand:** Version 2.10.1 (Bridge-API 1.0.0), Referenzlaufzeit FreeCAD 1.1.4; FreeCAD 26.3.0 ist ebenfalls geprueft (Windows und Linux/WSL2). Neu in 2.10.0: Blend, Trim und Text auf Freiformflächen, Kollisionsprüfung der Abkantpresse, Bewegung mit dem Assembly-Löser, erweiterte Zeichnungsprüfung und GD&T, Flächenfarben bleiben erhalten, Abbrechen zwischen Arbeitsschritten, 29 Skills (233 Standard-Tools; siehe [Release-Notizen](docs/releases/RELEASE_2.10.0.md)).
Details: [CHANGELOG.md](CHANGELOG.de.md), [docs/CONTRACTS.de.md](docs/CONTRACTS.de.md), [docs/archive/COVERAGE.md](docs/archive/COVERAGE.md), [memory.md](memory.de.md); verbleibende Grenzen: [Offene Punkte](#bekannte-einschränkungen).

Umstieg von 1.x: Seit 2.0 ist das Ergebnisformat anders, siehe [Release-Notizen 2.0.0](docs/releases/RELEASE_2.0.0.md).

## FreeCAD-Versionen

**FreeCAD 26.3.0 (finales Release 2026-12-03) ist seit 1.2.0 ebenfalls geprueft:** mit 2.2.0 besteht der parallele Stage-12-Lauf 66/66 und die native Suite 145/145 auf 26.3.0 und 1.1.4, jeweils unter Windows und Linux (WSL2); BIM-/FEM-/CAM-Gates und Vertraege bestehen auf beiden. Patch-Releases wie 26.3.1 sind erst nach eigener Pruefung abgedeckt.

Referenz- und Ziel-Laufzeit ist **FreeCAD 1.1.4** (Sicherheitsfixes fuer
FCStd-Dateien); seit Wartungsschritt W2 (2026-11-11) ist dies die einzige
zugesagte Version. FreeCAD 1.1.1 ist **frueher geprueft** (Stufen 1-12a bis
2026-10-10), wird aber nicht mehr zugesagt oder nachgetestet. Die Capabilities
melden die Draft-/Mesh-/Austausch-/TechDraw-Zeichnungsfunktionen weiter fuer beide
Patches (`tested_versions` 1.1.1 und 1.1.4), andere Patches melden `false`.

| Funktion | 1.1.4 (zugesagt) | 1.1.1 (frueher geprueft) |
|---|---|---|
| `techdraw_scrub_edges` | geprueft | **geht nicht** (`unsupported_feature`, native API fehlt) |
| TechDraw (uebrige 14 Tools) | geprueft | geprueft |
| Draft, Mesh, Austausch (12 Tools), STEP-Schemawahl | geprueft (W2) | geprueft |
| Alle uebrigen Tools | geprueft (W2: native 60/60, `--stage12-only` 30/30) | geprueft |

Legende: **geht nicht** = Funktion auf dieser Version nicht verfuegbar.
Bekannte 1.1.4-Eigenheiten (W2): Undo/Redo/Rollback korrigieren eine native
Endpunktverschiebung von Draft-Wires; das aktive Dokument ist GUI-eigener
Zustand und kann nach kurz inaktivem Hauptfenster zurueckspringen. Details in
[docs/CONTRACTS.de.md](docs/CONTRACTS.de.md).

## Linux und Betrieb ohne Fenster

Getestet mit dem FreeCAD-AppImage unter Ubuntu 24.04 in WSL2; eine native Linux-Maschine, Flatpak und macOS sind **nicht** getestet.
Ohne Fenster startet `freecad-mcp headless` die Bridge in `freecadcmd` (ohne Bilder und Farben). Details: [docs/LINUX.de.md](docs/LINUX.de.md).

## Normaler Betrieb

Freie Python-Ausfuehrung ist standardmaessig gesperrt, auch fuer direkte RPC-
`execute`-Aufrufe. `execute_python` bleibt als kompatibler Toolname registriert,
ist aber kein CAD-Ausweg. Strukturierte Tools laufen ueber die GUI-Queue und
die Modul-/Funktionsallowlist. Loopback ist keine Authentifizierung oder Sandbox;
nur vertrauenswuerdige lokale Clients und Dokumente verwenden.

Entwicklermodus verlangt vor dem Start der FreeCAD-Bridge exakt
`FREECAD_MCP_ALLOW_RAW_PYTHON=1`; fehlend, `0` oder `true` schalten ihn nicht ein.
Das ist freie Codeausfuehrung mit Prozessrechten, keine Sandbox. Fuer normalen
Betrieb Variable entfernen oder `0` setzen und `get_capabilities` pruefen:
`features.raw_python_enabled=false`, `options.normal_mode.raw_python_disabled=true`.
Eine bestehende Benutzersitzung nicht ungefragt neu starten.

Addon und Hostpaket nur nach Zustimmung gemeinsam aktualisieren, anschliessend
einen neuen MCP-Prozess starten und Capabilities sowie geladene Pfade/Hashes
pruefen: `get_capabilities` liefert `bridge_install` (Pfad, SHA-256 des geladenen Addons) und
`compatibility` (`match`/`mismatch` mit Warnung, wenn Host und Addon verschiedene Bridge-Versionen haben).
Der Zyklus (Wheel + Addon-Kopie in einem TEMP-Mod-Ordner, nativer Autostart, Update, Rueckrollen, MCP-Neustart,
Timeout, GUI-Prozessverlust) ist mit `.venv\Scripts\python.exe -B tests\live_addon_operations.py` reproduzierbar (nur TEMP,
eigene GUI-Prozesse). Keine automatische Installation. Update: FreeCAD schliessen, Addon-Ordner ersetzen
(alte Kopie loeschen, neue kopieren), Host mit `pip install --upgrade` aktualisieren, FreeCAD und MCP-Client neu starten.
### Die KI kontrolliert ihre Arbeit

`capture_view` liefert Bilder, die die KI ansehen kann: beliebige Blickrichtung, Schnitt mit farbigen Schnittflaechen (`section`), einzelne Objekte
(`objects`) und eine TechDraw-Seite mit Rahmen und Schriftfeld (`page_name`). Einfach verlangen, z. B. "zeig mir einen Schnitt durch die Mitte".

### Kleinere Toolliste

Standard sind alle Standard-Tools. Mit `FREECAD_MCP_TOOLSETS=basic` bekommt die KI 45 Tools für normale Teile, mit `search` findet sie den
Rest bei Bedarf; `bim`, `fem`, `cam`, `sheetmetal`, `gear`, `procurement` und `coordination` sind opt-in. Siehe [docs/TOOLSETS.de.md](docs/TOOLSETS.de.md).

## Architektur

```
Claude (VS Code / Desktop)
    │ stdio (JSON-RPC / MCP Protocol)
    ▼
MCP Server (Python, MCP SDK 2.x)         ← src/freecad_mcp/
    │ XML-RPC (localhost:9875)
    ▼
FreeCAD Addon (Workbench)            ← freecad_addon/
    │ Queue → GUI Thread (QTimer)
    ▼
FreeCAD GUI (Live Updates!)
```

## Installation

### Schnellinstallation (ohne Repo-Klon)

Voraussetzung: Python 3.10+ und [pipx](https://pipx.pypa.io/) (oder [uv](https://docs.astral.sh/uv/)). FreeCAD vorher schließen.

```bash
pipx install freecad-mcp-server      # installiert den Host (stdio-MCP-Server)
freecad-mcp install-addon            # kopiert das FreeCAD-Addon in den Mod-Ordner
freecad-mcp doctor                   # prüft Addon-Hash, Versionen und Bridge-Verbindung
freecad-mcp setup claude-desktop     # trägt den Server in den Client ein (auch: claude-code, cursor, vscode)
freecad-mcp print-config             # oder Eintrag ausgeben und selbst einfügen
```

> Auf [PyPI](https://pypi.org/project/freecad-mcp-server/) liegt das letzte Release. Den neueren Stand von `main` installiert
> `pipx install .` in einem Klon; danach auch `freecad-mcp install-addon` erneut ausführen.

- `install-addon` schreibt nach `%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge` (Windows, FreeCAD 1.1); unter Linux nach `~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge`, wenn genau ein Ordner `FreeCAD/v1-1` existiert (mit dem AppImage geprüft, siehe [Linux](#linux-und-betrieb-ohne-fenster); macOS-Pfade ungeprüft), sonst `--target` angeben. Mit `--target <Mod-Ordner>` anderer Ort, `--dry-run` zeigt nur an, `--force` installiert eine identische Kopie neu oder ersetzt einen fremden Ordner. Eine vorhandene Kopie wird ersetzt; SHA-256 von alter und neuer Kopie werden gemeldet und die Kopie geprüft. Läuft FreeCAD, erscheint eine Warnung; danach FreeCAD neu starten.
- `doctor` vergleicht das mitgelieferte Addon, die installierte Kopie und (bei laufendem FreeCAD) die geladene Bridge (`get_capabilities.bridge_install`) und meldet Bridge-API 1.0.0, `mcp`-SDK und FreeCAD-Version. Optionen: `--target`, `--host`, `--port`, `--json`. Exit-Code 1 bei Abweichung oder fehlendem Addon; fehlende Bridge-Verbindung ist nur eine Warnung.
- `print-config` gibt den MCP-Client-Eintrag mit dem installierten Starter aus; `print-config --uvx` liefert stattdessen einen Eintrag mit `uvx --from freecad-mcp-server freecad-mcp` (Addon dann mit `uvx --from freecad-mcp-server freecad-mcp install-addon`).
- `setup <Client>` schreibt den Eintrag `freecad` in die Benutzerkonfiguration von Claude Desktop, Cursor oder VS Code (andere Einträge bleiben, die alte Datei bleibt als `.bak`, ein abweichender Eintrag braucht `--force`, `--dry-run` zeigt nur an). Für Claude Code wird der Befehl `claude mcp add` ausgegeben.
- **Addon ohne Host-Paket:** Das Repository enthält eine `package.xml` und kann im FreeCAD-Addon-Manager als eigenes Repository eingetragen werden (Einstellungen > Addon-Manager > Benutzerdefinierte Repositorys, Branch `main`). Entweder so oder mit `install-addon`, nicht beides.
- `freecad-mcp` ohne Argumente (oder `freecad-mcp serve`) startet den stdio-Server unverändert.
- Update: `pipx upgrade freecad-mcp-server`, dann `freecad-mcp install-addon`, dann FreeCAD und MCP-Client neu starten. Host und Addon immer zusammen aktualisieren.

### Manuelle Installation (aus einem Klon)

Die Schritte 1-4 unten sind die Alternative zur Schnellinstallation.

### 1. FreeCAD Addon installieren

Kopiere den `freecad_addon` Ordner nach FreeCAD's Mod-Verzeichnis:

Den tatsächlich verwendeten Benutzerpfad zeigt `FreeCAD.getUserAppDataDir()` in der FreeCAD-Python-Konsole. Bei FreeCAD 1.1 unter Windows ist er beispielsweise `%APPDATA%\FreeCAD\v1-1\`; ältere Installationen können den unversionierten Pfad verwenden.

```bat
:: Windows (CMD)
xcopy /E /I /Y freecad_addon "%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge"
```

```bash
# Linux
mkdir -p ~/.local/share/FreeCAD/v1-1/Mod
cp -r freecad_addon ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge

# macOS
cp -r freecad_addon ~/Library/Preferences/FreeCAD/Mod/FreecadAIBridge
```

### 2. MCP Server installieren

Im geklonten Root-Verzeichnis des Repos:

```bash
# Virtuelle Umgebung erstellen und aktivieren
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# Abhängigkeiten installieren
pip install -e .
```

### 3. Claude Desktop konfigurieren

Füge in `claude_desktop_config.json` hinzu (siehe `claude_desktop_config.example.json`):

Die Datei befindet sich unter:
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "freecad": {
      "command": "python",
      "args": ["-m", "freecad_mcp.server"],
      "env": {
        "PYTHONPATH": "C:\\Users\\<DeinName>\\FreeCad_MCP_Server\\src"
      }
    }
  }
}
```

> **Hinweis:** Passe den `PYTHONPATH` auf den absoluten Pfad zum `src`-Verzeichnis deines geklonten Repos an. Wenn du eine virtuelle Umgebung nutzt, trage statt `python` den vollen Pfad zur Python-Binary ein (z.B. `C:\\Users\\<DeinName>\\FreeCad_MCP_Server\\.venv\\Scripts\\python.exe`).

### 4. VS Code konfigurieren

Die `.vscode/mcp.json` ist bereits im Projekt enthalten — beim Öffnen des Repo-Ordners in VS Code wird der MCP-Server automatisch erkannt. Der `PYTHONPATH` zeigt relativ auf `src/` im Repo.

## Verwendung

1. **FreeCAD starten** — Das Addon startet automatisch den RPC-Server auf Port 9875
2. **Claude verwenden** — Die MCP Tools sind automatisch verfügbar
3. **Erstes Tool aufrufen**: `connect` um die Verbindung herzustellen

### Beispiel-Workflow

```
User: "Erstelle einen Würfel 20x20x20mm mit 2mm Fillet auf allen Kanten"

Claude ruft auf:
1. connect()
2. create_document("MyPart")
3. partdesign_body("MyPart", "Body")
4. create_sketch("MyPart", "Sketch", plane="XY", body_name="Body")
5. sketch_add_rectangle("MyPart", "Sketch", 0, 0, 20, 20)
6. partdesign_pad("MyPart", "Sketch", length=20)
7. partdesign_fillet("MyPart", "Pad", radius=2, edge_filter={"filters": {"convexity": "convex"}, "expected_count": 12})
8. screenshot("MyPart", view="isometric")
```

### HTTP statt stdio

Für Clients, die keinen Prozess starten können: `freecad-mcp serve --http` hört auf `http://127.0.0.1:8765/mcp` und verlangt
das Geheimnis aus `FREECAD_MCP_HTTP_TOKEN` (mindestens 16 Zeichen) als `Authorization: Bearer ...`. Andere Schnittstellen
sind nicht möglich; für einen entfernten Rechner einen SSH-Tunnel verwenden.

## Verfügbare Tools (233; +25 BIM mit `FREECAD_MCP_TOOLSETS=all,bim`; +13 FEM mit `all,fem`; +3 Beschaffung mit `all,procurement`; +13 CAM mit `all,cam`; +4 Koordination mit `all,coordination`)

Alle Tools mit Kurzbeschreibung je Toolset (englisch): [docs/TOOLS.de.md](docs/TOOLS.de.md). Verhalten, Grenzen und Fehler:
[docs/CONTRACTS.de.md](docs/CONTRACTS.de.md).

## Konfiguration

Das Addon kann über FreeCAD-Preferences konfiguriert werden:

- **Port**: Standard 9875 (änderbar in `User parameter:BaseApp/Preferences/Mod/FreecadAIBridge`)
- **Host**: Standard 127.0.0.1 (nur lokal)
- **AutoStart**: Standard True

### Mehrere Agenten

Je Agent eine eigene FreeCAD-Instanz auf eigenem Port (`FREECAD_MCP_PORT`). Eine gemeinsame Instanz geht mit opt-in
Dokumentsperren. Siehe [docs/MULTI_AGENT.de.md](docs/MULTI_AGENT.de.md).

## Sicherheit

- Der RPC-Server erzwingt eine lokale Loopback-Adresse und hat keine Authentifizierung. Nur vertrauenswürdige lokale Clients zulassen; den Port nicht weiterleiten.
- **Optionales Bruecken-Token (`FREECAD_MCP_TOKEN`):** denselben Wert (16..512 druckbare Zeichen, keine Leerzeichen; z. B. `python -c "import secrets; print(secrets.token_urlsafe(24))"`)
  in der Umgebung von FreeCAD **und** jedes MCP-Servers setzen (z. B. im `env`-Block der Client-Konfiguration). Die Bruecke beantwortet dann jede Anfrage ohne
  `Authorization: Bearer <Token>` mit HTTP 401, bevor etwas verarbeitet wird (zeitkonstanter Vergleich); `connect` nennt die Ursache, und das Token steht nie in Logs, Fehlern oder
  Tool-Ergebnissen (`get_capabilities` meldet nur `authentication.token_required`). Nicht gesetzt = unveraendert (keine Authentisierung); ein gesetztes, aber fehlerhaftes Token
  stoppt den Start von Bruecke und MCP-Server mit klarer Meldung statt still offen zu laufen. Das haelt andere lokale Prozesse und Webseiten vom Port fern; es ist **keine**
  Verschluesselung (einfaches HTTP auf Loopback) und kein Schutz vor einem boesartigen Prozess desselben Benutzers, der die Umgebung lesen kann.
  Geprueft durch `tests/live_agents_token.py` und `tests/test_auth.py`.
- Funktionsaufrufe sind auf öffentliche, im Addon definierte Operationen beschränkt. Fremde Module und private Hilfsfunktionen sind gesperrt.
- `execute_python` und der XML-RPC-Pfad `execute` sind standardmaessig gesperrt
  (`raw_python_disabled`). Nur fuer vertrauenswuerdige Entwickler:
  `FREECAD_MCP_ALLOW_RAW_PYTHON=1` vor dem Start von FreeCAD setzen.
  Das Tool bleibt zur API-Kompatibilitaet registriert. Der Textfilter im
  Entwicklermodus ist **keine Sandbox**; Code hat die Rechte von FreeCAD.
- Öffnen, Speichern und Exportieren dürfen lokale Dateien lesen beziehungsweise überschreiben. Pfade vor dem Aufruf prüfen.
- Optionale Freigabedialoge (standardmäßig aus): `FREECAD_MCP_CONFIRM=destructive` vor dem Start von FreeCAD setzen, dann
  fragt FreeCAD vor dem Löschen von Objekten, Verwerfen ungespeicherter Änderungen, Überschreiben vorhandener Dateien und
  Code im Entwicklermodus; `all` fragt vor jedem ändernden Aufruf. Ablehnen liefert `approval_denied`, keine Antwort innerhalb
  `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` (Standard 20 s, unter dem GUI-Timeout) liefert `approval_timeout`; das Modell bleibt
  unverändert. Der Dialog blockiert den GUI-Executor bis zur Antwort. Das ist ein Sicherheitsnetz für einen Benutzer, der
  FreeCAD beobachtet, keine Zugriffskontrolle; `get_capabilities` meldet es unter `approval`.

## Bekannte Einschränkungen

- FreeCAD muss laufen. Ohne Fenster: `freecad-mcp headless` (siehe [Betrieb ohne Fenster](#linux-und-betrieb-ohne-fenster)).
  Bilder und Farben brauchen die GUI; unter Linux ohne Desktop laeuft die GUI auf einem virtuellen Display
  (`scripts/run_headless_linux.sh <FreeCAD AppRun|freecad> [Port] [--smoke]`).
- Topology Naming Problem: Edge/Face-Namen können sich nach Recompute ändern
- Thread-Safety wird durch Queue-Pattern sichergestellt (kein direkter Zugriff)
- FEM: statisch (auch grosse Verformungen), Eigenfrequenzen, lineares Beulen und stationaere Waerme mit Waermespannung (opt-in Toolset `fem`); Plastizitaet nur fuer Belastung (eigene Fliesskurve), instationaer nur fuer Waerme, verklebte Teile nur als beruehrende Koerper mit idealer Fuge; kein Kontakt, keine Dynamik; Ergebnisbilder nur fuer statische und thermomech-Analysen
- Assembly setzt FreeCAD 1.1 voraus. Exakte DoF werden nur fuer einen vollstaendig
  verbundenen, azyklischen Gelenkbaum mit genau einer Fixierung ausgegeben.
  Bewegung ist diskret, Kollision statisch; keine Dynamik- oder Sicherheitszusage.
- PartDesign-Loft/-Sweep erzeugen Volumenkörper; `solid=False` wird ausdrücklich abgelehnt.
- Neue Part-Bildungs-/Offset-/Reparaturwerkzeuge erzeugen statische Shape-Ableitungen mit `SourceNames`; spaetere Quellaenderungen recomputen sie nicht parametrisch.
- Part-Reparatur ist auf explizite Toleranzen bis 1 mm begrenzt und keine universelle Heilungszusage; Sewing schliesst in FreeCAD 1.1 nur nachweislich koinzidente Flaechen.
- Pipe unterstuetzt konstante Profile sowie Standard/Frenet und transformed/right/round; keine variablen Mehrprofil-Pipes.
- `partdesign_draft` benötigt `plane_name`, etwa `Pad.Face6` oder den Namen einer Bezugsebene.
- Muster akzeptieren Origin- oder Datumachsen/-ebenen; MultiTransform ist auf Linear/Polar/Mirrored begrenzt.
- RPC-Modellieroperationen in bestehenden Dokumenten unterstützen Undo/Redo und Rollback bei Fehlern. Freie Python-Skripte müssen ihre Transaktionen selbst verwalten.
- Bei Zeitüberschreitungen werden noch nicht gestartete Aufträge verworfen. Bereits laufende CAD-Berechnungen können weiterlaufen; vor Wiederholung den Dokumentzustand prüfen.
- Standardexport: sichtbare Endergebnisse, keine ausgeblendeten Zwischenfeatures oder doppelten Body-Tips. `obj_names=[]` ist eine leere Auswahl und ergibt einen Fehler.
- `screenshot` liefert nativen MCP-Bildinhalt. `set_placement(rx, ry, rz)` verwendet X-/Y-/Z-Winkel, angewandt in dieser Reihenfolge.

- Austausch: Farben je Flaeche/Link sind ungetestet; externe Link-Identitaet, Parametrik, Constraints und Gelenke gehen verloren;
  STL/OBJ ohne Einheit, Material, Farbe und Struktur; DXF/SVG ohne Splines, CSS, Text, Bilder und 3D.
- Part-3D-Offset `tangent`, Sketcher-Trimmen gegen Achsen/Ellipsen und beliebige Spline-Bearbeitung werden nicht unterstuetzt.
- Assembly-Gelenkgrenzen werden gespeichert, aber nicht vom Solver erzwungen; Bewegung ist diskret, Kollisionspruefung statisch.
- Netze mit Nicht-Mannigfaltigkeit, Ungueltigkeit oder Selbstschnitt sind nicht reparierbar. Part-Ableitungen sind statisch.
- Jobs sind prozesslokal; ein einzelner CAD-Kernaufruf laesst sich nicht abbrechen.

## Tests

Hosttests ohne FreeCAD: `python -m unittest discover -s tests -p "test_*.py"`. Alles Weitere: [tests/README.md](tests/README.md) (englisch).

## Mit Gemini verwenden (Gemini CLI und Antigravity)

Der Server ist ein gewöhnlicher stdio-MCP-Server und lässt sich in Googles Kommandozeilen-Agenten eintragen. Laut Google
wurde die Gemini CLI für kostenlose und Google-One-Konten am 18. Juni 2026 durch die **Antigravity CLI** (`agy`) ersetzt;
beide Wege stehen hier. Die Angaben folgen der Dokumentation von Google (Stand Dezember 2026). **Mit Gemini selbst wurde
der Server noch nicht getestet.**

Zuerst wie oben installieren (Host, Addon, `freecad-mcp doctor`) und FreeCAD starten.

### Antigravity (CLI, IDE, App)

```powershell
agy mcp add freecad -- freecad-mcp
```

Oder von Hand in `~/.gemini/config/mcp_config.json` (`~` = Benutzerordner) bzw. für nur ein Projekt in
`.agents/mcp_config.json`:

```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "env": { "FREECAD_MCP_TOOLSETS": "basic" }
    }
  }
}
```

Prüfen: `agy mcp list` oder in der CLI `/mcp`.

### Gemini CLI

```powershell
gemini mcp add -s user freecad freecad-mcp
```

Ohne `-s user` gilt der Eintrag nur für das aktuelle Projekt. Von Hand steht derselbe Block wie oben in
`~/.gemini/settings.json` (Projekt: `.gemini/settings.json`). Prüfen: `gemini mcp list` oder `/mcp`. Zeigt ein stdio-Server
„Disconnected“, dem Ordner mit `gemini trust` vertrauen.

### Hinweise

- Findet der Client `freecad-mcp` nicht, den vollen Pfad als `command` eintragen; `freecad-mcp print-config` gibt ihn aus.
- Die volle Toolliste ist groß. `basic` (wie im Beispiel) oder `search` sparen Kontext, siehe
  [kleinere Toolliste](docs/TOOLSETS.de.md). Für alle Tools den `env`-Block weglassen.
- `"trust": true` (Gemini CLI) schaltet alle Rückfragen ab, auch beim Löschen und Überschreiben. Besser weglassen.
- Statt stdio geht auch [HTTP](#http-statt-stdio): Antigravity erwartet die Adresse in `serverUrl`, die Gemini CLI in
  `httpUrl` (dort bedeutet `url` das ältere SSE), jeweils mit `"headers": { "Authorization": "Bearer <Token>" }`.
- Die Gemini-Web- und Handy-App ist hier nicht abgedeckt.

## GitHub Copilot verwenden

Das Projekt lässt sich auch direkt mit **GitHub Copilot** (VS Code) nutzen. Die `.vscode/mcp.json` ist bereits im Repo enthalten und registriert den FreeCAD-MCP-Server automatisch.

### Voraussetzungen

- VS Code mit der Erweiterung **GitHub Copilot** (≥ v1.99) oder **GitHub Copilot Chat**
- MCP-Unterstützung ist in VS Code ab Version 1.99 integriert (Agent Mode)

### Einrichtung

1. Repo in VS Code öffnen
2. Virtualenv aktivieren und `pip install -e .` ausführen (siehe [Installation](#installation))
3. FreeCAD starten (Addon muss geladen sein, RPC-Server auf Port 9875)
4. In VS Code den **Copilot Chat** öffnen und in den **Agent Mode** wechseln (Dropdown oben im Chat-Fenster → „Agent")
5. Die FreeCAD-Tools erscheinen automatisch — einfach loslegen:

```
@workspace Erstelle in FreeCAD einen Zylinder mit Durchmesser 30mm und Höhe 50mm
```

> **Hinweis:** `mcp.json` setzt `PYTHONPATH` automatisch auf `${workspaceFolder}/src`, es ist kein manueller Eintrag nötig.

## Vergleich mit anderen CAD-MCP-Servern

Die Übersicht dient **nur zur Orientierung** und soll kein Projekt schlechter darstellen. Die Projekte haben unterschiedliche Ziele und Stärken, und jedes davon ist gute Arbeit. Stand 2027-01-01 (unser Stand: Version 2.10.0 mit 233 Tools). Wir haben sie selbst zusammengestellt; die Angaben zu anderen stammen überwiegend aus deren Dokumentation, nicht aus eigenen Tests, und können veraltet oder falsch sein. Korrekturen nehmen wir gern als [Issue](https://github.com/JakobThiessen/FreeCad_MCP_Server/issues) entgegen.

„Andere FreeCAD“ fasst zusammen, was mindestens ein anderer FreeCAD-Server kann. SolidWorks meint Community-Server. Produktnamen gehören ihren Inhabern; es besteht keine Verbindung zu den genannten Anbietern.

<details>
<summary>Tabellen anzeigen</summary>

✅ vorhanden (bei anderen: laut Projektangabe) · ◐ teilweise · – nicht gefunden · **S** über selbst geschriebenes Skript · **?** nicht belegt · **Cloud-Beta**: Autodesks Cloud-Server in öffentlicher Beta

### Arbeitsweise der KI

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Strukturierte CAD-Tools | ✅ 233 | ✅ 2–283 | ✅ Kern-Tools + Katalog | ✅ Cloud-Beta; lokal Proxy + Skript | ✅ 72–228 |
| Tool-Suche statt aller Tools | ◐ zuschaltbar | ◐ freecad-ai, AnkusDrive | ✅ | ✅ | ✅ |
| Stapel mit Rollback und Prüfwerten | ✅ | ◐ freecad-ai, spkane | ✅ | – | ◐ Rollback je Feature |
| Volumen-Differenz je Schritt | ✅ | ◐ spkane | ✅ | S | ✅ |
| Checkpoints | ✅ | ✅ blwfish | ✅ | ? | – |
| Benutzerauswahl kommt mit | ◐ zuschaltbar | ✅ freecad-ai | ✅ | S | ◐ |
| Ohne freien Code nutzbar | ✅ Standard | ✅ AnkusDrive | ✅ | ✅ Cloud-Beta | ✅ |
| Freies Skript | ◐ Entwicklermodus | ✅ | ✅ | ✅ | ✅ VBA |
| Screenshots | ✅ | ✅ | ✅ | ✅ | ✅ |
| Chat im CAD | – | ✅ freecad-ai | ✅ | ✅ Autodesk Assistant | – |
| HTTP-Transport | ✅ lokal, Token | ✅ | ✅ lokal, Token | ✅ | ✅ lokal, Token |
| Ohne Fenster (lokal) | ◐ ohne Bilder und Farben | ✅ AnkusDrive | ✅ | – | ◐ Fenster versteckt |
| In der Cloud, ohne Installation | – | – | ◐ Browser-App | ✅ Beta | – |
| Mehrere Instanzen | ✅ | ✅ blwfish | ✅ | ✅ | ◐ |
| Token, Freigaben, Sperren | ✅ | ✅ spkane | ✅ | ◐ Autodesk-Anmeldung (Cloud) | ✅ |
| Docker | – | ✅ neka-nat, spkane | ◐ nur Web-App | – | – |
| Skills für die KI | ✅ 32 | ✅ freecad-ai | ✅ 6 | ◐ Assistant-Skills | ✅ |

### Modellieren

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Skizze mit Abhängigkeiten | ✅ | ✅ | ✅ | ✅ Cloud-Beta | ✅ |
| Extrusion, Rotation, Muster, Bohrung | ✅ | ✅ | ✅ | ✅ Cloud-Beta | ✅ |
| Loft, Sweep | ✅ | ✅ | ✅ | S | ✅ |
| Parametrik | ✅ Tabelle, Variablen, Studie, Konfigurationen | ✅ | ✅ | S | ✅ Gleichungen, Konfigurationen |
| Variable Verrundung | ✅ | – | ✅ auch G2 | S | ✅ |
| Rippe, Dom, Press-Pull | ✅ | ◐ Rippe | ✅ | S | ✅ |
| Schraubdom, Schnapphaken | ✅ | ◐ freecad-ai | ✅ | S Schraubdom | – |
| Text/Gravur auf Flächen | ✅ änderbar auf Ebene/Zylinder; Freiformflächen neu erzeugbar | ✅ | ✅ | S | ✅ |
| Flächen: Füllen, Blend, Trim | ◐ bis G2; Blend an geschlossenen Kanten, Trim projiziert und beidseitig | ◐ Grundumfang | ✅ bis G4, Freiform | S | ◐ |
| Freiform aus Punkten / Führungskurven | ✅ inkl. Kurvennetz | – | ✅ Forms | S | ✅ |
| Blech | ◐ braucht Add-on; Kollisionsprüfung Presse für parallele Biegungen | ✅ AnkusDrive | ✅ | S | ✅ |
| Schweißnähte | ◐ Kehlnaht + Liste | – | ✅ | ? | ✅ |
| Rahmen mit Zuschnittliste | ✅ | – | ◐ noch ohne Zuschnittliste | ◐ Vorschau | ✅ |
| Normteile | ◐ 12 Arten, Größe und Länge aus der Bohrung; nicht gegen Normblätter geprüft | ✅ Teilebibliothek: neka-nat, spkane | ✅ | ◐ Befestiger-Bibliothek | ✅ soheil |

### Baugruppe und Zeichnung

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Gelenke, Getriebe, Riemen | ✅ | ✅ blwfish | ✅ auch Kurvenscheibe | ✅ Cloud-Beta | ◐ ohne Riemen |
| Bewegung, Kollision, Animation | ◐ Schrittfolge oder Assembly-Löser für Gelenkketten, Abstand, Bahnkurve, GIF | ◐ | ✅ Studien | S | ◐ Studien, Kollision |
| Explosion, Stückliste | ✅ | ◐ Stückliste | ✅ | S | ✅ |
| Ansichten, Schnitt, Detail, Maße | ✅ | ◐ | ✅ | ◐ | ✅ |
| Ketten-/Koordinatenmaße | ✅ | – | ✅ | S | ◐ |
| GD&T, Schweißzeichen | ✅ Symbole folgen der Ansicht, Materialbedingungen, Oberflächenzeichen | ◐ GD&T | ◐ Schweißdaten am Modell | S | ✅ |
| Zeichnungsprüfung „was fehlt“ | ✅ auch Bohrungspositionen, Doppelmaße, Textüberlappung; teils Heuristik | ✅ AnkusDrive | ✅ | – | ◐ |

### Fertigung, Simulation, Austausch

| Funktion | Dieses Projekt | Andere FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| CAM und G-Code | ✅ 2,5D + Oberfläche | ✅ spkane, blwfish | – | ✅ Cloud-Beta | ✅ |
| CAM-Abtragssimulation | ◐ Höhenfeld | ◐ spkane | – | ? | ◐ |
| FEM Statik, Frequenz, Beulen, Wärme | ✅ | ✅ | – | ? | ✅ |
| FEM-Kontakt | ◐ ebene Flächen | ✅ AnkusDrive | – | ? | ✅ |
| BIM / IFC | ✅ | ✅ sergiudanstan | – | – (Revit hat eigenen Server) | – |
| Mesh bearbeiten, Draft | ✅ | ✅ | ◐ Netze | S | – |
| STEP, STL, 3MF, DXF | ✅ | ◐ | ✅ | ✅ | ✅ |
| URDF (Robotik) | ✅ | – | ✅ | ? | ✅ |
| USD, Rhino, Punktwolke, Gerber | ◐ USD-Export, Rhino-Netze, Punktwolken, Gerber-Umriss | – | ✅ | S USD | – |
| Rendering | – glTF für Blender | ✅ AnkusDrive | ✅ | S | ◐ |

Quellen: [neka-nat](https://github.com/neka-nat/freecad-mcp), [spkane](https://github.com/spkane/freecad-addon-robust-mcp-server), [blwfish](https://github.com/blwfish/freecad-mcp), [freecad-ai](https://github.com/ghbalf/freecad-ai), [bonninr](https://github.com/bonninr/freecad_mcp), [contextform](https://github.com/contextform/freecad-mcp), [SolidCraft](https://github.com/tangency-labs/solidcraft), [Autodesk Fusion MCP](https://help.autodesk.com/view/ADSKMCP/ENU/), [soheil](https://github.com/soheil-mp/solidworks-mcp), [rockandsalt](https://github.com/rockandsalt/solidworks_mcp), [Eduardof0nt](https://github.com/Eduardof0nt/Solidworks-MCP-Server), [AnkusDrive](https://github.com/gchen19/AnkusDrive), [sergiudanstan](https://github.com/sergiudanstan/freecad-mcp), [andrewbartels1](https://github.com/andrewbartels1/SolidworksMCP-python), [hjbaard](https://github.com/hjbaard/SolidWorks-MCP), [wzyn20051216](https://github.com/wzyn20051216/solidworks-automation-skill), [rdolan5](https://github.com/rdolan5/solidworks-mcp-2), [yunylll](https://github.com/yunylll/solidworks-urdf-tool), [Haitang47](https://github.com/Haitang47/sw-ai-toolkit)

</details>

## Mitwirkende

- **Caleb C Simmons** ([@calebcsimmons](https://github.com/calebcsimmons)): Idee, Eingabepruefung und Grundstruktur von `add_properties`, `create_bom` und `export_bom` (Pull Request 3, in Release 1.3.0 neu umgesetzt und erweitert).

## Lizenz

MIT License — Copyright (c) 2026 JakobThiessen

Siehe [LICENSE](LICENSE) für den vollständigen Lizenztext.
