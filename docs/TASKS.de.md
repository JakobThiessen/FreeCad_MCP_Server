# Aufgabensammlung: kommt eine KI mit den Tools ans Ziel?

[English](TASKS.md) | **Deutsch**


`scripts/task_eval.py` laesst eine KI typische Auftraege erledigen und prueft die Modelle. Jede Aufgabe bekommt eine eigene, unsichtbare
FreeCAD-Instanz und eine eigene `claude -p`-Sitzung, die **nur** die Tools dieses Servers hat. **Jeder Lauf verbraucht Modellnutzung.**

```powershell
python scripts/task_eval.py --freecad "C:\Program Files\FreeCAD 1.1\bin\freecad.exe" --tasks plate,flange
```

Voraussetzung: eine installierte und angemeldete Claude-Code-Kommandozeile (`claude`, dann `/login`). Die Anmeldung der Desktop-App gilt fuer
gestartete Programme nicht: in einem normalen Terminal starten, nicht aus der App heraus. Ergebnis: `report.md`/`report.json` im Ausgabeordner, je Aufgabe Modell, Mitschrift und Pruefungen.

Die 17 Aufgaben stehen mit Auftragstext, Referenzloesung und Pruefungen in `scripts/task_defs.py`: Lochplatte, Flansch, abgesetzte Welle, offenes
Gehaeuse, parametrischer Quader, Winkel mit Verrundung, Modell aendern, Lochraster, Scharnier-Baugruppe, Zeichnung mit PDF, STEP/STL-Export,
Masse bestimmen, Druckfeder, Zylinderschraube, Abstand und Winkel (Gelenke), Gehaeuse mit Deckel, zwei Platten verschrauben.

Die Aufgabe `joints` (2026-12-27, Sonnet 5.6, FreeCAD 1.1.4) bestand mit den neuen Gelenken in 21 Aufrufen ohne Fehler (0,20 USD). Ohne die
ausdrueckliche Vorgabe "Abstandsgelenk und Winkelgelenk" nahm die KI zuvor feste Gelenke mit Versatz (Geometrie richtig). In `hinge` versuchte
sie `set_color` auf einem `App::Link`, was damals abgelehnt wurde (seit 3212fb1 moeglich).

Grenzen der Pruefung: Geometrie (Volumen, Abmessungen, Bohrungen), Objektarten und Dateien. Nicht geprueft werden die Lesbarkeit der Zeichnung,
ob das Gelenk wirklich an den Bohrungen sitzt und wie sauber der Modellbaum ist. Referenzloesungen selbst pruefen (ohne KI, ohne Kosten):

```powershell
$env:TASK_SCRIPTS="$PWD\scripts"; $env:TASK_MODE="selftest"; $env:TASK_DIR="$env:TEMP\task-selftest"; $env:TASK_OUT="$env:TEMP\task-selftest.json"; & "C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe" scripts\task_check.py
```

## Ergebnisse

### 2026-12-27, FreeCAD 1.1.4, Modell `claude-sonnet-5-6`, alle Tools, Tool-Suche an

**14/14 bestanden**, ein Lauf je Aufgabe (keine Quote ueber Wiederholungen): 232 Tool-Aufrufe, rund 10 Minuten, 2,70 USD API-Gegenwert.

Beobachtungen:
1. `execute_python` wurde in 12 Aufgaben versucht und abgelehnt (im Normalbetrieb gesperrt, steht aber in der Toolliste).
2. In `execute_batch` verlangt `partdesign_pocket` `length` auch bei `through_all`; das Einzeltool hat einen Vorgabewert. Drei Aufgaben liefen darauf auf.
3. Zeichnung: sauber bemasst, aber ohne Mittellinien und verdeckte Kanten (die Tools bieten dafuer keine Option).
4. Die Feder ist nicht parametrisch (Part-Sweep; PartDesign-Helix fehlt).
5. `capture_view` wurde in 10 Aufgaben zur Selbstkontrolle benutzt.

**Gegenprobe nach Behebung von 1 und 2** (kurzer Hinweis an die KI in den MCP-Instructions, neue Beschreibung von `execute_python`,
`length` bei `partdesign_pocket` nur noch bei Bedarf):

| Aufgabe | Aufrufe vorher / nachher | Fehler nachher | USD vorher / nachher |
|---|---|---|---|
| Lochplatte | 9 / 5 | 0 | 0,20 / 0,12 |
| Flansch | 23 / 5 | 0 | 0,20 / 0,13 |
| Lochraster | 25 / 5 | 0 | 0,24 / 0,14 |

Die Aufgaben sind eher leicht. Fuer eine aussagekraeftige Quote braucht es schwerere Auftraege und Wiederholungen.
