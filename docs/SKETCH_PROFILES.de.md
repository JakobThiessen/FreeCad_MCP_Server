# Voll bestimmte Skizzenprofile: Vertrag und Abnahme

[English](SKETCH_PROFILES.md) | **Deutsch**


Stand: 2026-12-24. **Status: P1-P3 umgesetzt und unter Windows auf FreeCAD 1.1.4 und 26.3.0 geprueft** (siehe "Nachweis").
P13 mit [BATCH_MODELING.de.md](BATCH_MODELING.de.md) Q1 umgesetzt. Entscheidungen S1-S7 am 2026-12-24 wie empfohlen bestaetigt.
Grundlage: [AGENTS.md](../AGENTS.de.md), [CONTRACTS.de.md](CONTRACTS.de.md), [COVERAGE.md](archive/COVERAGE.md), [memory.md](../memory.de.md).

## Anlass

`sketch_add_rectangle` setzt Ecken und Horizontal/Vertikal, `sketch_add_slot` Tangenten und gleiche Radien. Masse und Lage fehlen; der
Assistent muss sie mit mehreren Aufrufen und Geometrieindizes ergaenzen. Benannte Masse kann der Server bisher gar nicht anlegen, und
`sketch_info` gibt keine Constraint-Namen aus. Ein Bezug auf VarSet-Variablen braucht je Mass einen weiteren `set_expression`-Aufruf.

Ziel: **ein Aufruf = ein Profil mit 0 zusaetzlichen Freiheitsgraden, benannten Massen und optionaler Bindung an Variablen.**

## Leseregeln und Grenzen

- Plattform und Statuswerte wie [BOM.de.md](BOM.de.md): `vorhanden`, `teilweise`, `fehlt`, `getestet`, `ausgeschlossen`.
- Bestehende `sketch_add_*`- und `sketch_constrain_*`-Tools behalten Signatur und Verhalten.
- Das Tool arbeitet nur in einer **vorhandenen** Skizze. Es legt weder Skizze noch Body noch VarSet an (Grund: Befund B3).
- Alle Koordinaten Sketch-lokal in mm, Winkel in **Grad**, gegen den Uhrzeigersinn ab lokaler +X-Achse.
- Anzahlen (Loecher, Ecken) sind feste Zahlen. FreeCAD kann sie nicht ueber eine Expression aendern.
- Keine Block- oder Lock-Constraints. Kein freies Profil, keine Kontur aus Punktlisten, keine Textprofile.
- Ob ein Loch innerhalb der Aussenkontur liegt, prueft das Tool nicht. Keine Fertigungs- oder Festigkeitszusage.

## Matrix

| ID | Funktion | Kz. | Status | Teilstufe |
|---|---|---|---|---|
| P01 | Rechteck, Anker Mitte oder Ecke | W | getestet | P1 |
| P02 | Rechteck mit Eckenradius | W | getestet | P1 |
| P03 | Langloch mit Drehwinkel | W | getestet | P1 |
| P04 | Kreis | W | getestet | P1 |
| P05 | Benannte Constraints mit Praefix | W | getestet | P1 |
| P06 | `sketch_info`: Feld `name` je Constraint (additiv) | R | getestet | P1 |
| P07 | Masse als Expression (VarSet, Spreadsheet, Objektproperty) | W | getestet | P1 |
| P08 | Lochreihe und Lochraster | W | getestet | P2 |
| P09 | Lochkreis | W | getestet | P2 |
| P10 | Regelmaessiges Vieleck (Umkreis oder Schluesselweite) | W | getestet | P2 |
| P11 | Aufruf in `execute_batch` | W | getestet | P3 |
| P12 | Schutz gebundener Masse in `sketch_set_constraint_value` | W | getestet | P3 (S6) |
| P13 | Bindungen nach Redo eines neu angelegten Objekts wiederherstellen | W | getestet | mit Q1, [BATCH_MODELING.de.md](BATCH_MODELING.de.md) |
| P14 | Variable Lochzahl, freie Konturen, Text | - | ausgeschlossen | - |

## Tool-Vertrag

```text
sketch_add_profile(doc_name, sketch_name, name, profile, construction=false) -> ContractResponse
```

| Parameter | Bedeutung |
|---|---|
| `doc_name`, `sketch_name` | interne Namen, beide Pflicht (kein aktives Dokument als Default) |
| `name` | Praefix der Constraint-Namen, `^[A-Za-z][A-Za-z0-9_]*$`, hoechstens 64 Zeichen, je Skizze eindeutig (auch zwischen verschiedenen Arten) |
| `profile` | Objekt mit Pflichtfeld `kind`; je `kind` ein eigenes strenges Schema, unbekannte Felder sind Fehler |
| `construction` | `true` legt auch die Kontur als Hilfsgeometrie an |

**Mass** (`Dim`): entweder eine Zahl (mm bzw. Grad) oder `{"expression": "Params.PlateWidth / 2"}` mit denselben Regeln wie
`set_expression` (nur Arithmetik, Einheiten und Referenzen im selben Dokument, keine Funktionsaufrufe).

**Lage** (alle Arten): `position: [Dim, Dim]`, Default `[0, 0]`; Bezugspunkt ist die Mitte, beim Rechteck wahlweise die Ecke.

| `kind` | Felder | Bedingungen fuer die Startwerte |
|---|---|---|
| `rectangle` | `width`, `height`, `corner_radius` (optional), `anchor` = `center` (Default) oder `corner` (unten links, beim Radius die Ecke des Huellrechtecks) | Breite, Hoehe > 0; Radius > 0 und < halbe kleinere Seite |
| `slot` | `center_distance`, `width`, `angle` (Default 0) | beide > 0; `center_distance` ist der Abstand der Bogenmitten, Gesamtlaenge = `center_distance + width` |
| `circle` | `diameter` | > 0 |
| `hole_grid` | `count_x`, `count_y`, `pitch_x`, `pitch_y`, `hole_diameter` | Anzahl je 1..100, zusammen 2..100; Abstand Pflicht bei Anzahl > 1, sonst verboten; Abstand > Durchmesser |
| `bolt_circle` | `count`, `pitch_diameter`, `hole_diameter`, `start_angle` (Default 0) | Anzahl 2..100; Abstand benachbarter Lochmitten > Durchmesser |
| `polygon` | `sides`, genau eines von `circumdiameter` / `across_flats`, `angle` (Default 0, Richtung der ersten Ecke) | Ecken 3..64; Mass > 0 |

Ein Eckenradius von genau der halben Seite ist gesperrt; dafuer ist `slot` da (Befund B2).

Beispiel:

```json
{"doc_name": "Halter", "sketch_name": "Sketch", "name": "Base",
 "profile": {"kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20, "corner_radius": 3}}
```

### Constraint-Namen

`<name>_<Mass>`: `Width`, `Height`, `CornerRadius`, `CenterDistance`, `Diameter`, `HoleDiameter`, `PitchX`, `PitchY`, `PitchDiameter`,
`Circumdiameter`, `AcrossFlats`, `Angle`, `X`, `Y`. Im Beispiel `Base_Width`, spaeter erreichbar als `Constraints.Base_Width` ueber
`set_expression`. Vergeben werden nur Namen treibender Masse.

### Constraint-Schema

| Art | Aufbau |
|---|---|
| Rechteck | 4 Linien, 4 Coincident, je 2 Horizontal/Vertical, Breite als DistanceX, Hoehe als DistanceY |
| Rechteck mit Radius | 4 Linien und 4 Boegen, 8 Endpunkt-Tangenten, 3 Equal, 1 Radius, sonst wie oben |
| Langloch | 2 Linien, 2 Boegen, 4 Endpunkt-Tangenten, 1 Equal; Hilfslinie zwischen den Bogenmitten traegt Abstand und Winkel, Breite als Diameter |
| Kreis | Diameter |
| Lochraster | erste Zeile und Spalte ueber Hilfslinien (erste mit Mass, weitere Equal), uebrige Mitten ueber Horizontal/Vertical, alle Kreise Equal |
| Lochkreis | Hilfskreis mit Diameter, Mitten auf dem Kreis, gleiche Sehnen als Hilfslinien, Speiche zum ersten Loch traegt den Startwinkel; bei 2 Loechern Symmetrie statt Sehnen |
| Vieleck | Ecken auf Hilfskreis, Seiten Equal, Speiche traegt den Winkel; Schluesselweite ueber Hilfs-Inkreis mit Tangente |

- **Mitte:** Symmetric zum Ursprung (Rechteck, Langloch, Raster) oder Coincident (Kreis, Lochkreis, Vieleck). Bei Versatz haengen
  X und Y als DistanceX/DistanceY am Mittelpunkt, noetigenfalls an einem Hilfspunkt.
- **Feste 0** in einer Achse: Point-on-Object auf der Achse statt eines Nullmasses, daher auch kein Name `X`/`Y`.
- **Expression** als Lage oder Winkel: immer ein echtes Mass, auch wenn der Startwert 0, 90 oder negativ ist.
- **Fester Winkel** 0/180 bzw. 90/270 Grad: Horizontal bzw. Vertical, sonst Angle.

### Ablauf

1. Eingaben, Namen und Vorzustand pruefen. Expressions auswerten: endlich, Einheit passend (Laenge bzw. Winkel; einheitenlos gilt als
   mm bzw. Grad), danach dieselben Bedingungen wie fuer Zahlen. Bis hier keine Aenderung am Dokument.
2. Geometrie anlegen, Constraints **gesammelt in einem Aufruf** hinzufuegen (Befund B5), Namen setzen, Expressions binden, Recompute.
3. Nachpruefen: Solver 0, keine Konflikte oder Redundanzen, Freiheitsgrade nicht gestiegen, Masse = Sollwerte, Skizze gueltig.
4. Jede Abweichung rollt den ganzen Aufruf zurueck.

Der Aufruf laeuft im vorhandenen Transaktionsrahmen des GUI-Executors: ein Undo entfernt das Profil samt Bindungen, Redo stellt es her.

### Rueckgabe (`data`)

`name` (interner Name der Skizze, wie bei den anderen Tools), `profile_name`, `kind`, `geometry_indices` (Kontur), `construction_indices`, `dimensions` (je Mass: `constraint_name`,
`constraint_index`, `value`, `unit`, `expression` oder `null`), dazu die bekannten Solverfelder (`degrees_of_freedom`, `fully_constrained`,
`solver_status`, ...) und `added_degrees_of_freedom` (immer 0). `references` nennt die Skizze. War die Skizze schon vorher unterbestimmt,
bleibt `fully_constrained` false und eine Warnung nennt die uebrigen Freiheitsgrade.

### Fehler

| Code | Fall |
|---|---|
| `invalid_arguments` | unbekannte Art/Felder, Werte ausserhalb der Bedingungen, ungueltiger Name, Objekt ist keine Skizze |
| `document_not_found`, `object_not_found` | Dokument oder Skizze fehlt |
| `invalid_expression` | Syntax, unbekannte Referenz, Zyklus, falsche Einheit, nicht endlich |
| `limit_exceeded` | Lochzahl ueber 100 |
| `precondition_failed` | Profilname in der Skizze schon benutzt; Skizze hat bereits Konflikte, Redundanzen oder Solverfehler |
| `transaction_conflict` | fremde offene Transaktion |
| `operation_failed` | Solver oder Nachpruefung gescheitert (`rolled_back`) |
| `recompute_failed` | das Profil macht ein abhaengiges Objekt ungueltig, z. B. ein Kreis ueber der Drehachse einer Revolution (`rolled_back`) |

Verstoesse gegen das Schema selbst (unbekannte Art, fehlendes Feld, Zahl <= 0) lehnt schon der MCP-Server ab, ohne FreeCAD aufzurufen.

### Stapelaufruf (P11)

`execute_batch` und `start_batch_job` nehmen `sketch_add_profile` als zwoelfte Operation; `arguments` wie oben ohne `doc_name`. Alle Profile
werden vor der ersten Aenderung geprueft (`invalid_batch` mit Schritt-ID), Expressions erst bei der Ausfuehrung. Die Skizze ist vorhanden
oder entsteht in einem frueheren Schritt (`sketch_name: {"$ref": id}`). Ein atomarer Stapel ist ein Undo-Schritt.

### Gebundene Masse (P12, Migration)

`sketch_set_constraint_value` lehnt ein Mass mit Expression jetzt mit `expression_driven` ab, statt einen Wert anzunehmen, den der naechste
Recompute wieder ersetzt. Abhilfe: Variable aendern oder die Bindung mit `set_expression(..., expression=null)` loesen. Das gilt fuer alle
Skizzen, auch fuer Bindungen ueber den Index (`Constraints[3]`).

Bei `invalid_expression` nennt die Meldung die haeufige Ursache: Der VarSet- oder Variablenname ist zugleich eine Einheit (Befund B1).

## Einordnung

- Toolset `sketch`, Default. Toolzahl 218 -> 219; Bridge-API unveraendert 0.12.0.
- `lint_document` meldet unterbestimmte Skizzen bereits; keine Aenderung noetig.
- Der Leitfaden `freecad_workflow` (modeling) nennt das Tool bei Schritt 2 als ersten Weg.
- Annotationen: nicht read-only, nicht destruktiv, nicht idempotent.

## Laufzeitprobe (2026-12-24)

Eigene `freecadcmd`-Prozesse mit temporaeren Dokumenten, Windows, FreeCAD 1.1.4 und 26.3.0. **Kein** Lauf in der GUI, ueber MCP oder unter Linux.

**Schemata:** je Version 93 von 93 Faellen ohne Befund: alle Arten im Ursprung, versetzt und auf einer Achse; Langloch bei 0/90/30/-135 Grad,
Lochkreis mit 2/3/4/6/12 Loechern und 0/15 Grad, Vieleck mit 3/5/6/8 Ecken. Geprueft: 0 Freiheitsgrade, keine Konflikte oder Redundanzen,
Flaeche wie berechnet, auch nach starker Aenderung einzelner Masse (meist Faktor 10); beim Lochkreis auch die Lochlagen.

**Befunde:**

- **B1 Namen, die Einheiten oder Konstanten sind:** `Short.W` laesst sich nicht parsen. Von den einbuchstabigen Namen scheitern
  A C F G H J K M N S T V W e g h l m s t, dazu Pa, mm, in, deg, pi. Es trifft auch den **VarSet-Namen** (`Pa.Width`).
  `create_varset`/`edit_varset` nehmen solche Namen heute an (Codebefund: nur Musterpruefung).
- **B2 Grenzwerte beschaedigen die Skizze:** Wird ein gebundenes Mass spaeter genau zum Grenzfall (Radius 0, Radius = halbe Hoehe,
  Breite = 2 x Radius), meldet der Solver Redundanz, und **Zuruecksetzen des Wertes heilt die Skizze nicht**; Undo schon. Deutlich
  ungueltige Werte (Radius 40, Breite 0 oder 5) machen die Skizze nur bis zum Zuruecksetzen ungueltig. Das Tool kann nur die Startwerte schuetzen.
- **B3 Redo verliert Bindungen:** Entsteht die Skizze **in derselben** Transaktion wie die Expression, folgt sie nach Undo+Redo der
  Variablen nicht mehr. Expression neu setzen oder Speichern und Oeffnen hilft, Touch nicht. In einer schon vorhandenen Skizze
  tritt das nicht auf. Daher legt das Tool keine Skizze an.
- **B4 Einheiten:** FreeCAD nimmt Winkel oder mm^2 als Laenge an (50 deg -> 50 mm). `set_expression` prueft bei `Constraints.*` die
  Einheit nicht, weil `_target_unit` dort `None` liefert. Das neue Tool prueft selbst.
- **B5 Laufzeit:** Raster 8x8 mit einzelnen Constraint-Aufrufen 1,8 s, gesammelt 0,1 s; 10x10 gesammelt 0,2 s; 16x16 2,2-2,5 s. Daher Grenze 100.
- **B6 Ueberschriebene Masse:** Ein direkt gesetzter Wert auf einem gebundenen Mass wird angenommen und beim naechsten Recompute
  der Skizze wieder durch die Expression ersetzt.
- **B7 Namen:** `renameConstraint` lehnt Duplikate ab, nimmt aber `1abc` oder `a b` an, die danach nicht bindbar sind. Daher das strenge Muster.
- Gebundene X-Lage 10 -> 0 -> -10 -> 10 folgt korrekt. Gebundene Breite und Drehwinkel folgen der Variablen.

Diese Probe umfasste weder GUI noch MCP; beides deckt der folgende Nachweis ab.

## Nachweis (2026-12-24, Windows, FreeCAD 1.1.4 und 26.3.0)

- **Nativ in eigener GUI:** sechs Tests `test_sketch_profiles_*`: alle Arten an vier Lagen mit Aenderung der Masse, Winkel -45..359 Grad als Zahl
  und als Variable, Lage durch 0 hindurch, 100 Loecher, 64 Ecken, XY/XZ/YZ und Koerperflaeche, Pad und Revolution mit Sollvolumen, Undo/Redo mit Bindung,
  Datei-Roundtrip, Negativfaelle ohne Rest, Stapel, gebundene Masse.
- **MCP-Transport:** Gate `sketch_profiles` (`mcp_smoke.py --sketch-profiles-only`, 31. Stage-12-Gate) ohne `execute_python`.
- **Gesamtlaeufe:** siehe [memory.md](../memory.de.md), Abschnitt "Skizzenprofile P1-P3".
- **Grenzen:** Linux nicht gelaufen. Wird ein gebundenes Mass spaeter zum Grenzfall, gilt weiter Befund B2. Nach einem abgelehnten Aufruf ist das
  Modell gleich; Koordinaten koennen durch erneutes Loesen um etwa 1e-14 abweichen.

## Teilstufen

- **P1:** `sketch_add_profile` mit `rectangle`, `slot`, `circle`; Namen, Expressions, `sketch_info.name` (P01-P07).
- **P2:** `hole_grid`, `bolt_circle`, `polygon` (P08-P10).
- **P3:** Batch und Schutz gebundener Masse (P11, P12), nur nach Entscheidung.

## Abnahmekriterien

Je Teilstufe Hosttests (Schema, Weiterleitung, Toolzahl), native Tests in eigener GUI und MCP-Gate ueber den echten Transport ohne
`execute_python`, auf 1.1.4 und 26.3.0, danach Stage 12 ohne Regression und Doku (COVERAGE, CONTRACTS, README, CHANGELOG, memory).

1. Jede Art im Ursprung, versetzt, auf einer Achse und gedreht: `added_degrees_of_freedom` 0, keine Konflikte, Flaeche und Lage analytisch richtig.
2. Jedes Mass nachtraeglich aendern, als Zahl und ueber eine Variable; Geometrie folgt, 0 Freiheitsgrade bleiben. Winkel auch ueber 0/90/180 Grad.
3. Zwei Profile in einer Skizze (Platte mit Lochbild), danach Pad mit erwartetem Volumen; Volumen folgt einer Variablenaenderung.
4. Skizzen auf XY, XZ, YZ und an einer Flaeche; Skizze mit bereits freier Geometrie liefert die Warnung.
5. Negativfaelle zu jeder Zeile der Fehlertabelle und jeder Bedingung; Dokument danach unveraendert.
6. Ein Undo entfernt alles, Redo stellt alles her, und die Bindung **folgt danach noch der Variablen** (B3), auch wenn vorher auch
   `create_sketch` rueckgaengig gemacht und wiederhergestellt wurde.
7. Speichern, Schliessen, Oeffnen: Namen, Expressions und Folgeaenderung bleiben erhalten.
8. Bestehende Sketcher-Gates unveraendert gruen; `sketch_info` nur um `name` ergaenzt.

## Entscheidungen (2026-12-24 vom Benutzer wie empfohlen bestaetigt)

| Nr. | Frage | Empfehlung |
|---|---|---|
| S1 | Ein Tool mit `kind` oder sechs einzelne Tools? | **Ein Tool** `sketch_add_profile`; die Toolliste ist schon gross |
| S2 | Umfang zuerst? | **P1**, dann P2 |
| S3 | Soll das Tool fehlende Variablen selbst anlegen? | **Nein**, nur vorhandene referenzieren; `create_varset` bleibt zustaendig |
| S4 | Langloch ueber Mittenabstand oder Gesamtlaenge? | **Mittenabstand**; Gesamtlaenge als Expression moeglich |
| S5 | Hoechstens 100 Loecher je Profil? | **Ja** |
| S6 | `sketch_set_constraint_value` auf gebundenen Massen mit `expression_driven` ablehnen (Migration, B6)? | **Ja, in P3** und als Migration ausweisen |
| S7 | Vorhandene Luecken B1 (Variablennamen), B3 (Redo) und B4 (`set_expression`) beheben? | **Ja, als eigener Auftrag** vor oder nach P1, nicht darin versteckt |

Code: `freecad_addon/freecad_ai_bridge/sketch_profiles.py`, Schema in `src/freecad_mcp/server.py`. Offen, nur auf Auftrag: S7 (B1, B4).
