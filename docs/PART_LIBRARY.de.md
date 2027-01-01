# Eigene Teilebibliothek

[English](PART_LIBRARY.md) | **Deutsch**


**Eingebaute Normteile (`part_standard`):** Zylinder-, Sechskant-, Senk-, Linsenkopfschraube, Gewindestift, Mutter (auch flach),
Scheibe (auch gross), Kugellager, Passfeder, Stift. Mit `seat` (Kreiskante einer Bohrung) folgen Lage und Groesse aus der Bohrung;
eine Schraube ohne `length` bekommt die naechste Normlaenge: bei Kernloch oder Gewindebohrung darunter rund ein Durchmesser
Einschraubtiefe, sonst Durchgang plus Mutter und zwei Gewindegaenge; `seat_offset` beruecksichtigt eine Scheibe. Ergaenzt wurden
ISO 7380-1, ISO 4026, ISO 4035, ISO 7093-1 und Lager 63xx, 68xx, 69xx; Masse nicht gegen Normblaetter geprueft.

Normteile und eigene Teile brauchen kein Zusatzmodul: Ein Teil ist eine Datei, ein Ordner ist die Bibliothek. Vorhandene Dateien
(`.FCStd`, STEP) werden mit ihrer echten Geometrie in mm eingebaut. Fehlende Teile kann die KI mit den normalen Werkzeugen erzeugen.

Geprueft am 2026-12-27 auf FreeCAD 1.1.4 (Windows) ueber den MCP-Weg: Zylinderschraube, Sechskantmutter und Scheibe wie unten, Volumen
gleich der Rechnung, auch nach Groessenwechsel; STEP-Export und -Import; Einbau der Mutter zweimal in eine Baugruppe.

## Teil einbauen, das schon vorhanden ist

- **`.FCStd`:** `open_document`, dann `assembly_add_component` mit `source_document` und `source_object` (meist `Body`). Die Baugruppe
  muss gespeichert sein; die Teiledatei bleibt verknuepft und muss erhalten bleiben.
- **STEP:** `exchange_import` mit `format="step"`. Ergebnis ist ein fester Koerper ohne Parameter.
- **Gewicht:** `get_mass_properties` mit `density_kg_m3` (Stahl 7850). Die Schraube M6 x 30 unten ergibt rund 9,8 g.

Die KI kennt den Inhalt des Ordners nicht. Nennen Sie Pfad oder Dateiname: "Die Teile liegen in `D:/Teile`, nimm `ISO4032_M5.FCStd`."

## Teil erzeugen und ablegen

Beispiele fuer Auftraege an die KI:

- "Erzeuge eine Zylinderschraube DIN 912 M5 x 20 ohne Gewinde, alle Masse in einem VarSet `Params`, und speichere sie als
  `D:/Teile/DIN912_M5x20.FCStd`."
- "Aendere in dieser Datei `ShankLength` auf 30 und speichere eine Kopie als `D:/Teile/DIN912_M5x30.FCStd`."

Die KI baut das in einem `execute_batch`-Aufruf (VarSet, Body, Skizzen mit `sketch_add_profile`, Pad und Pocket) und bindet danach die
Feature-Laengen mit `set_expression` an die Variablen. Alle Skizzen liegen auf der XY-Ebene, deshalb passt sich das Teil bei jeder
Aenderung an.

| Teil | Variablen | Aufbau |
|---|---|---|
| Zylinderschraube | `ShankDiameter`, `ShankLength`, `HeadDiameter`, `HeadHeight`, `SocketFlats`, `SocketDepth` | Kopf: Pad `HeadHeight` nach unten. Schaft: Pad `HeadHeight + ShankLength` nach unten. Innensechskant: Pocket `SocketDepth` (nach dem Schaft). Kopfoberseite bei Z=0. |
| Sechskantmutter | `AcrossFlats`, `Thickness`, `HoleDiameter` | Sechseck und Kreis in einer Skizze, ein Pad. |
| Scheibe | `InnerDiameter`, `OuterDiameter`, `Thickness` | Zwei Kreise in einer Skizze, ein Pad. |

Beispielwerte M5 in mm (gegen die eigene Quelle pruefen):

| Teil | Werte |
|---|---|
| DIN 912 / ISO 4762 | Kopf 8,5 x 5; Schaft 5; Innensechskant 4, 2,5 tief |
| ISO 4032 | Schluesselweite 8; Hoehe 4,7; Loch 5 |
| ISO 7089 | 5,3 / 10 x 1 |

## Grenzen

- Kein modelliertes Gewinde: Schaft und Mutterloch sind glatt, das Gewicht weicht etwas vom echten Teil ab.
- Masse, die die KI aus ihrem Wissen nimmt, koennen falsch sein. Geben Sie eine Masstabelle mit oder pruefen Sie jedes Teil einmal
  (`measure`, `capture_view`), bevor es in die Bibliothek kommt.
- Teiledateien, die Sie weitergeben oder in ein Repository legen, muessen weitergegeben werden duerfen. Downloads von Herstellern sind
  oft nicht frei.
