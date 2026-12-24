# Kantenfilter fuer Fillet und Chamfer: Vertragsentwurf

Stand: 2026-12-24. **Status: Entwurf, nichts umgesetzt.** Entscheidungen E1-E6 offen.
Grundlage: [CONTRACTS.md](CONTRACTS.md) (Geometrieauswahl), [BATCH_MODELING.md](BATCH_MODELING.md) (Q08), [memory.md](../memory.md).

## Anlass und Ziel

Eine Verrundung braucht heute zwei Aufrufe: `list_subelements`, dann `partdesign_fillet` mit kopierten Auswahlen samt Revision. Im Stapel geht sie gar nicht, weil jeder
Schritt die Auswahl veraltet. Ziel: **Kanten im selben Aufruf beschreiben und die erwartete Anzahl nennen.** Stimmt die Anzahl nicht, aendert sich nichts.

## Umfang

| ID | Funktion | Status | Teilstufe |
|---|---|---|---|
| K01 | `edge_filter` mit `expected_count` in `partdesign_fillet` und `partdesign_chamfer` | fehlt | K1 |
| K02 | Neue Merkmale `convexity`, `on_face`, `of_feature`; Nahtkanten nie enthalten | fehlt | K1 |
| K03 | Dieselben Merkmale als Filter in `list_subelements`/`select_subelement` (zum Ausprobieren) | fehlt | K1 |
| K04 | `part_fillet` und `part_chamfer` | fehlt | K2 |
| K05 | Stapelschritte `partdesign_fillet`, `partdesign_chamfer` mit `edge_filter`; `base_name` als `$ref` | fehlt | K2 |
| K06 | Flaechenfilter fuer Thickness, Draft, Skizze an Flaeche, "bis Flaeche" | ausgeschlossen | spaeter, eigener Auftrag |
| K07 | Filter dauerhaft am Feature speichern und nach Modellaenderung neu auswerten | ausgeschlossen | - |

K07 ist ausgeschlossen: FreeCAD speichert Kantennamen, nicht den Filter. Der Filter gilt fuer den Moment des Aufrufs.

## Vertrag (Vorschlag)

- Genau eines von `edges` und `edge_filter`. `edges` bleibt unveraendert.
- `edge_filter` = `{"filters": {...}, "expected_count": n}`; `expected_count` ist Pflicht, 1..256.
- `filters` sind UND-verknuepft: alle vorhandenen Merkmale (`geometry_type`, `position`, `bbox`, `axis`, `radius`, `length`) und neu:
  - `convexity`: `convex` (Aussenkante) oder `concave` (Innenkante);
  - `on_face`: Flaechenfilter wie bei `kind="face"`; er muss **genau eine** Flaeche treffen, die Kante muss sie begrenzen;
  - `of_feature`: Name eines Features im selben Body; nur Kanten an Flaechen, die dieses Feature erzeugt hat (Machbarkeit offen, E4).
- Nahtkanten (z. B. an Bohrungen) und tangentiale Uebergaenge treffen nie: An beiden gibt es nichts zu verrunden.
- Fehler vor jeder Aenderung: `selection_count_mismatch` mit gefundener Anzahl und bis zu 16 Treffern (Name, Art, Laenge, Mitte), `selection_empty`, `selection_ambiguous` fuer `on_face`.
- Ergebnis zusaetzlich `selected_edges` (Namen und Anzahl).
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
- **Befund F1 (nur 1.1.4, in der Oberflaeche ueber die Bridge-Operationen bestaetigt):** Nach Fillet oder Chamfer an **senkrechten** Pad-Kanten scheitert die **erste** Aenderung des Pads
  oder seiner Skizze (`Invalid edge link`). `partdesign_edit_feature` meldet das und rollt zurueck, `sketch_set_constraint_value` meldet **Erfolg**, obwohl die
  Verrundung ungueltig ist. Kanten der Oberseite sind nicht betroffen, 26.3.0 auch nicht. Wird das Basisfeature nach dem Anlegen einmal beruehrt und neu berechnet, folgen alle weiteren Aenderungen.

## Entscheidungen

| Nr. | Frage | Empfehlung |
|---|---|---|
| E1 | Befund F1 beheben? | **Ja, vor K1:** nach jedem Fillet/Chamfer das Basisfeature im selben Undo-Schritt einmal neu berechnen; pruefen, ob Thickness und Draft auch betroffen sind |
| E2 | `expected_count` Pflicht? | **Ja**, sonst rundet ein zu weiter Filter still zu viele Kanten |
| E3 | Eigener Parameter `edge_filter` oder Objekt in `edges`? | **Eigener Parameter**, `edges` bleibt eindeutig |
| E4 | `of_feature` in K1? | **Nur wenn die Probe es auf beiden Versionen zuverlaessig zeigt**, sonst ausschliessen |
| E5 | Umfang zuerst? | **K1** (PartDesign), dann K2 (Part und Stapel) |
| E6 | Tangentiale Kanten waehlbar? | **Nein** |

## Abnahmekriterien

1. Platte mit Bohrung: vier Aussenkanten, Oberkante der Bohrung und Innenkanten einer Tasche je in einem Aufruf, Volumen analytisch.
2. Falsche Anzahl, leerer Treffer, mehrdeutige Flaeche, `edges` und `edge_filter` zugleich: Fehler, Dokument unveraendert, keine offene Transaktion.
3. Danach Mass aendern: Verrundung folgt auf beiden Versionen, auch bei der ersten Aenderung (F1).
4. K2: Platte mit Verrundung in einem Stapel, ein Undo-Schritt, Rollback bei falscher Anzahl.
5. Verschobener Body, Undo/Redo, Speichern und Oeffnen. Host-, native und MCP-Tests auf 1.1.4 und 26.3.0, danach Stage 12.
