# Skizze und PartDesign im Stapelaufruf: Vertrag und Abnahme

[English](BATCH_MODELING.md) | **Deutsch**


Stand: 2026-12-24. **Status: Q1 und Q2 umgesetzt und unter Windows auf FreeCAD 1.1.4 und 26.3.0 geprueft.** D1-D5 am 2026-12-24 wie empfohlen bestaetigt.
Grundlage: [CONTRACTS.de.md](CONTRACTS.de.md) (Transaktionen und Batch), [SKETCH_PROFILES.de.md](SKETCH_PROFILES.de.md), [memory.md](../memory.de.md).

## Anlass und Ziel

Eine Platte mit Loch und Lochreihe braucht heute acht Aufrufe. `execute_batch` kennt keine Body-, Skizzen- oder PartDesign-Schritte, und
`sketch_add_profile` kann dort nur eine schon vorhandene Skizze nennen. Ziel: **ein Aufruf = ein fertiges parametrisches Teil, ein Undo-Schritt,
bei einem Fehler kein Rest im Dokument.** Rein additiv, Standard-Toolzahl bleibt 219.

## Umfang

| ID | Funktion | Status | Teilstufe |
|---|---|---|---|
| Q01 | Schritte `partdesign_body`, `create_sketch` | getestet | Q1 |
| Q02 | Ergebnisreferenz `{"$ref": id}` fuer `body_name` und `sketch_name` | getestet | Q1 |
| Q03 | Schritte `partdesign_pad`, `_pocket`, `_revolution`, `_groove`, `_hole` | getestet | Q1 |
| Q04 | Bindungen ueberleben Undo und Redo eines Stapels | getestet | Q1 (D1) |
| Q05 | Schritt `create_varset` | getestet | Q2 |
| Q06 | Schritte `partdesign_linear_pattern`, `_polar_pattern`, `_mirrored`, `partdesign_datum` | getestet | Q2 |
| Q07 | Referenzen in Listen (`feature_names`, `sketch_names`), dazu `partdesign_loft`, `_subtractive_loft`, `_multi_transform` | getestet | Q2 |
| Q08a | Fillet und Chamfer mit `edge_filter` ([EDGE_FILTER.de.md](EDGE_FILTER.de.md), K05) | getestet | K2 |
| Q08b | Flaechenauswahl (Thickness, Draft, Skizze an Flaeche, "bis Flaeche") | ausgeschlossen | spaeter, braucht Flaechenfilter (K06) |
| Q09 | Einzelne `sketch_add_*`/`sketch_constrain_*`-Schritte mit Geometrieindizes | ausgeschlossen | - |

Q08b ist ausgeschlossen, weil Auswahlen an den Dokumentstand gebunden sind: Der erste Schritt des Stapels macht sie ungueltig (`stale_selection`).

## Vertrag

- Argumente, Grenzen und Ergebnisse je Schritt wie beim gleichnamigen Tool, ohne `doc_name`. 1..100 Schritte, 64 KiB, `atomic` und `preview` wie bisher.
- `$ref` verweist rueckwaerts im selben Dokument auf einen Schritt, der das passende Objekt liefert. Die Art wird **vorher** geprueft: `sketch_name` nur auf
  `create_sketch` oder `sketch_add_profile`, `body_name` nur auf `partdesign_body`, `feature_name` nur auf Pad, Pocket, Revolution, Groove, Hole oder Loft (nicht auf ein
  Muster), `axis_name`/`direction_name` nur auf ein `partdesign_datum` mit `kind="axis"`, `plane_name` nur auf eines mit `kind="plane"`. Sonst `invalid_batch`.
- In Listen steht `$ref` je Eintrag: `feature_names`, `sketch_names` und die `*_name`-Felder in `transformations`. Namen und Verweise duerfen gemischt sein.
- `create_varset` legt genau den verlangten Namen an (sonst Fehler), spaetere Schritte binden daher mit `{"expression": "Params.PlateWidth"}`.
- Auswahlparameter (`*_selection`, `edges`, `faces`) sind in den neuen Schritten nicht erlaubt: `invalid_batch` mit Hinweis auf den Einzelaufruf.
- Laufzeitfehler (Kernel, Profil ausserhalb des Koerpers) rollen bei `atomic=true` alles zurueck; der Fehler nennt den Schritt.

Beispiel (gekuerzt):

```json
{"steps": [
  {"id": "body", "operation": "partdesign_body", "doc_name": "Halter", "arguments": {"name": "Body"}},
  {"id": "plate", "operation": "create_sketch", "doc_name": "Halter", "arguments": {"name": "Plate", "body_name": {"$ref": "body"}}},
  {"id": "base", "operation": "sketch_add_profile", "doc_name": "Halter", "arguments": {"sketch_name": {"$ref": "plate"}, "name": "Base",
    "profile": {"kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20}}},
  {"id": "pad", "operation": "partdesign_pad", "doc_name": "Halter", "arguments": {"sketch_name": {"$ref": "plate"}, "length": 5}}
]}
```

### Bindungen nach Undo, Redo und Rollback

FreeCAD stellt ein Objekt samt Expression wieder her, meldet ihm Aenderungen der Variablen aber nicht mehr. Gemessen auf beiden Versionen, fuer Skizzen
ebenso wie fuer einen Part-Quader: nach Redo einer Erzeugung, nach Undo einer Loeschung und nach dem Rollback einer Loeschung.
Die Tools `undo` und `redo` sowie das Rollback jeder Bridge-Transaktion setzen die Expressions wiederhergestellter Objekte (und der Objekte, die auf sie
verweisen) deshalb neu. `undo`/`redo` nennen sie in `rebound_expressions`. Undo- und Redo-Liste bleiben erhalten. Damit ist auch P13 aus
[SKETCH_PROFILES.de.md](SKETCH_PROFILES.de.md) erledigt.

**Grenze:** Undo und Redo ueber die Schaltflaechen in FreeCAD laufen nicht ueber den Server und verlieren die Bindung weiterhin, bis die Expression neu
gesetzt oder die Datei neu geoeffnet wird. Zellformeln in Tabellen wurden nicht untersucht.

## Laufzeitprobe (2026-12-24, eigene GUI-Instanzen, Windows, FreeCAD 1.1.4 und 26.3.0)

Acht Schritte (Body, zwei Skizzen, zwei Profile, Pad, Pocket, lineares Muster) ueber `run_batch` mit nur zur Laufzeit erweiterter Freigabeliste.
Nicht ueber MCP und nicht unter Linux. Beide Versionen gleich:

- Volumen 3811,5044 mm3 wie berechnet, **ein** Undo-Eintrag, danach 0 neue Objekte, Redo stellt das Volumen her; 0,3 bis 1,4 s.
- Fehler im neunten Schritt: alles zurueckgerollt, 0 Objekte.
- **Befund B3 bestaetigt:** Entstehen Skizze und Bindung im selben Stapel, steht die Expression nach Undo+Redo noch da, wirkt aber nicht: Variable 40 -> 60,
  Volumen unveraendert. Expression entfernen und neu setzen heilt (Volumen wie berechnet). Ohne Undo/Redo tritt das nicht auf.

## Entscheidungen

| Nr. | Frage | Empfehlung |
|---|---|---|
| D1 | Was tun gegen den Bindungsverlust nach Redo (B3, P13)? | **Das Tool `redo` setzt Expressions auf `Constraints.*` neu.** Die Redo-Schaltflaeche in FreeCAD bleibt betroffen; das wird dokumentiert. Zuerst pruefen, ob weitere Redo-Schritte erhalten bleiben |
| D2 | Umfang zuerst? | **Q1**, dann Q2 |
| D3 | Auswahlen im Stapel erlauben? | **Nein**, erst mit dem Kantenfilter |
| D4 | Referenzart vorab pruefen? | **Ja**, sonst scheitert der Stapel erst beim Rechnen |
| D5 | Eigenes Tool statt `execute_batch`? | **Nein**, bestehendes Tool erweitern |

## Nachweis (2026-12-24, Windows, FreeCAD 1.1.4 und 26.3.0)

Nativ `test_batch_builds_part_and_keeps_bindings` und `test_batch_part_failures_leave_nothing` (Platte und Flansch mit Revolution, Groove und Hole, analytische
Volumen, zweimal Undo und Redo, Rollback an drei Stellen, `atomic=false`), Hosttest der Vorabpruefung, MCP-Gate `batch_modeling`
(`--batch-modeling-only`, 32. Stage-12-Gate). Q2: `test_batch_variables_patterns_and_lofts` (27 Schritte mit Variablen, zwei Bezugsachsen, Bezugsebene, vier Musterarten und 15
Loechern; Loft und Abzugsloft als Pyramidenstumpf), Hosttest der Listenreferenzen, zweiter Teil im selben Gate. Gesamtlaeufe in [memory.md](../memory.de.md).

## Abnahmekriterien

1. Platte mit Loch und Flansch je in einem Stapel, Volumen analytisch; Variable aendern, Volumen folgt.
2. Ein Undo entfernt alles; nach Redo ueber das Tool folgt das Teil weiter der Variablen, auch bei zwei Undo- und zwei Redo-Schritten.
3. Fehler im ersten, mittleren und letzten Schritt: keine Objekte, keine offene Transaktion. `atomic=false` meldet Teilstatus.
4. Falsche Referenzart, Vorwaertsreferenz, Auswahlparameter und fremdes Dokument: `invalid_batch` vor jeder Aenderung.
5. Bisherige zwoelf Operationen unveraendert; Speichern und Oeffnen erhaelt Bindungen. Host-, native und MCP-Tests auf 1.1.4 und 26.3.0, danach Stage 12.
