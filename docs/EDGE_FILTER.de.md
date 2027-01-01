# Kantenfilter fuer Fillet und Chamfer: Vertrag und Abnahme

[English](EDGE_FILTER.md) | **Deutsch**


Stand: 2026-12-24. **Status: K1 und K2 umgesetzt und unter Windows auf FreeCAD 1.1.4 und 26.3.0 geprueft.** E1-E6 wie empfohlen bestaetigt.
Grundlage: [CONTRACTS.de.md](CONTRACTS.de.md) (Geometrieauswahl), [BATCH_MODELING.de.md](BATCH_MODELING.de.md) (Q08), [memory.md](../memory.de.md).

## Anlass und Ziel

Eine Verrundung brauchte vorher zwei Aufrufe: `list_subelements`, dann `partdesign_fillet` mit kopierten Auswahlen samt Revision. Im Stapel ging sie gar nicht, weil jeder
Schritt die Auswahl veraltet. Ziel: **Kanten im selben Aufruf beschreiben und die erwartete Anzahl nennen.** Stimmt die Anzahl nicht, aendert sich nichts.

## Umfang

| ID | Funktion | Status | Teilstufe |
|---|---|---|---|
| K01 | `edge_filter` mit `expected_count` in `partdesign_fillet` und `partdesign_chamfer` | getestet | K1 |
| K02 | Neue Merkmale `convexity`, `on_face`; Nahtkanten nie enthalten | getestet | K1 |
| K03 | Dieselben Merkmale als Filter in `list_subelements`/`select_subelement` (zum Ausprobieren) | getestet | K1 |
| K04 | `part_fillet` und `part_chamfer` | getestet | K2 |
| K05 | Stapelschritte `partdesign_fillet`, `partdesign_chamfer` mit `edge_filter`; `base_name` als `$ref` | getestet | K2 |
| K06 | Flaechenfilter fuer Thickness, Draft, Skizze an Flaeche, "bis Flaeche" | ausgeschlossen | spaeter, eigener Auftrag |
| K07 | Filter dauerhaft am Feature speichern und nach Modellaenderung neu auswerten | ausgeschlossen | - |

K07 ist ausgeschlossen: FreeCAD speichert Kantennamen, nicht den Filter. Der Filter gilt fuer den Moment des Aufrufs.

## Vertrag

- Genau eines von `edges` und `edge_filter`. `edges` bleibt unveraendert.
- `edge_filter` = `{"filters": {...}, "expected_count": n}`; `expected_count` ist Pflicht, 1..256. `tolerance` und `angular_tolerance` sind optional.
- `filters` sind UND-verknuepft: alle vorhandenen Merkmale (`geometry_type`, `position`, `bbox`, `axis`, `radius`, `length`) und neu:
  - `convexity`: `convex` (Aussenkante) oder `concave` (Innenkante);
  - `on_face`: Flaechenfilter wie bei `kind="face"`; er muss **genau eine** Flaeche treffen, die Kante muss sie begrenzen.
  `of_feature` (Kanten eines bestimmten Features) entfaellt nach E4: Die FreeCAD-Abfrage dafuer lieferte in der Probe auf beiden Versionen nichts.
- Nahtkanten (z. B. an Bohrungen) und tangentiale Uebergaenge treffen nie: An beiden gibt es nichts zu verrunden.
- Fehler vor jeder Aenderung: `selection_count_mismatch` mit gefundener Anzahl und bis zu 16 Treffern (Name, Art, Laenge, Mitte), `selection_empty`, `selection_ambiguous` fuer `on_face`.
- Ergebnis zusaetzlich `selected_edges` (Namen), auch bei Aufrufen mit `edges`.
- In `list_subelements`/`select_subelement` liefert der Filter `convexity` das Merkmal je Treffer mit. Ohne `convexity` listen sie Nahtkanten weiter auf.
- **Part (K2):** `part_fillet` und `part_chamfer` ebenso, mit `obj_name`. FreeCAD bezieht auch dort die ganze Tangentenkette ein.
- **Stapel (K2):** Schritte `partdesign_fillet` und `partdesign_chamfer`, `base_name` auch als `$ref` auf ein Feature, Muster, Fillet oder Chamfer. Der Filter wird ausgewertet, wenn der
  Schritt laeuft, also am Teil in genau diesem Zustand. Aufbau des Filters, fehlendes Mass und falsche Referenzart: `invalid_batch` vor jeder Aenderung. Falsche Anzahl:
  `selection_count_mismatch`, bei `atomic=true` Rollback des ganzen Stapels. `edges` bleibt in diesen beiden Schritten ausgeschlossen (nach dem ersten Schritt veraltet);
  die Schritte `part_fillet`/`part_chamfer` nehmen wie bisher `edges` oder jetzt `edge_filter`.
- Koordinaten dokumentglobal in mm, Toleranzen wie bei `list_subelements`.

Beispiel: die vier senkrechten Aussenkanten einer Platte mit Bohrung.

```json
{"base_name": "Pad", "radius": 5,
 "edge_filter": {"filters": {"geometry_type": "line", "axis": [0, 0, 1], "convexity": "convex"}, "expected_count": 4}}
```

## Messungen (2026-12-24, Windows, FreeCAD 1.1.4 und 26.3.0)

Ohne Oberflaeche (`freecadcmd`), wo nicht anders genannt. Nicht unter Linux.

- **Naht:** Der heutige Filter "senkrechte Linie" trifft an einer Platte mit Bohrung 5 statt 4 Kanten. Die fuenfte ist die Naht der Bohrung. Allein ausgewaehlt scheitert die
  Verrundung, zusammen mit den vier anderen verschluckt FreeCAD sie stillschweigend.
- **Innen/aussen:** ueber die Flaechennormalen beidseits der Kantenmitte und einen Punkttest im Koerper; richtig an Platte mit Loch (14 aussen, 1 Naht), Stufe (17/1), Tasche (16/8)
  und Zapfen (13/1/1).
- **Tangentenkette:** Eine Kante genuegt, FreeCAD verrundet die tangential anschliessenden mit (gleiches Volumen wie bei Auswahl aller acht). `expected_count` zaehlt die ausgewaehlten
  Kanten, nicht die verrundeten.
- **Befund F1 (nur 1.1.4, behoben):** Nach Fillet oder Chamfer an **senkrechten** Pad-Kanten scheiterte die **erste** Aenderung des Pads oder seiner Skizze
  (`Invalid edge link`); `sketch_set_constraint_value` meldete dabei Erfolg. Ursache: FreeCAD 1.1.4 benennt aus Skizzenpunkten erzeugte Kanten bei den ersten zwei
  Neuberechnungen intern noch um, die Verrundung hatte sich den frueheren Namen gemerkt. 26.3.0 hat sofort stabile Namen. Eine einmalige Neuberechnung nach dem Anlegen
  half nicht verlaesslich. Jetzt berechnen `partdesign_fillet` und `partdesign_chamfer` auf 1.x die Basis **vorher** neu, bis sich kein Name mehr aendert (hoechstens fuenfmal).
  Thickness, Draft (an Flaechen gemessen), `part_fillet` und `part_chamfer` waren nicht betroffen.
  **Grenze:** Schon vorhandene oder in der Oberflaeche angelegte Verrundungen sind nicht erfasst; Bezugsachsen und externe Geometrie an solchen Kanten sind nicht untersucht.

## Entscheidungen

| Nr. | Frage | Empfehlung |
|---|---|---|
| E1 | Befund F1 beheben? | **Ja, vor K1.** Umgesetzt anders als zuerst vorgeschlagen: Basis **vor** dem Fillet/Chamfer neu berechnen, siehe Befund F1 |
| E2 | `expected_count` Pflicht? | **Ja**, sonst rundet ein zu weiter Filter still zu viele Kanten |
| E3 | Eigener Parameter `edge_filter` oder Objekt in `edges`? | **Eigener Parameter**, `edges` bleibt eindeutig |
| E4 | `of_feature` in K1? | **Nur wenn die Probe es auf beiden Versionen zuverlaessig zeigt**, sonst ausschliessen |
| E5 | Umfang zuerst? | **K1** (PartDesign), dann K2 (Part und Stapel) |
| E6 | Tangentiale Kanten waehlbar? | **Nein** |

## Nachweis

Nativ `test_edge_filter_and_first_change_after_dressup`, MCP-Gate `edge_filter` (`--edge-filter-only`, 33. Stage-12-Gate). K2: nativ `test_edge_filter_on_part_objects_and_in_batches`,
Hosttest `test_dressup_steps_take_an_edge_filter`, zweiter Teil im selben Gate. Gesamtlaeufe in [memory.md](../memory.de.md).

## Abnahmekriterien

1. Platte mit Bohrung: vier Aussenkanten, Oberkante der Bohrung und Innenkanten einer Tasche je in einem Aufruf, Volumen analytisch.
2. Falsche Anzahl, leerer Treffer, mehrdeutige Flaeche, `edges` und `edge_filter` zugleich: Fehler, Dokument unveraendert, keine offene Transaktion.
3. Danach Mass aendern: Verrundung folgt auf beiden Versionen, auch bei der ersten Aenderung (F1).
4. K2: Platte mit Verrundung in einem Stapel, ein Undo-Schritt, Rollback bei falscher Anzahl.
5. Verschobener Body, Undo/Redo, Speichern und Oeffnen. Host-, native und MCP-Tests auf 1.1.4 und 26.3.0, danach Stage 12.
