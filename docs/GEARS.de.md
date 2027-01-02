# Zahnräder und Antriebsräder

[English](GEARS.md) | **Deutsch**

Opt-in-Toolset `gear`: den MCP-Server mit `FREECAD_MCP_TOOLSETS=all,gear` starten.

| Tool | Zweck |
|---|---|
| `gear_design` | Rad oder Radpaar berechnen, ohne etwas zu erzeugen |
| `gear_create` | Außenrad, Innenrad oder Zahnstange |
| `gear_create_pair` | Zwei Räder, so platziert und verdreht, dass sie kämmen |
| `gear_create_planetary` | Sonne, Planeten und Hohlrad |
| `gear_check` | Passen zwei platzierte Räder zusammen? |
| `gear_data_table` | Verzahnungsdaten als Tabelle für die Zeichnung |
| `gear_create_wheel` | Kettenrad, Zahnriemenscheibe, Evolventen-Keilwelle oder -Nabe |

Räder sind normale Volumenkörper, die sich ihre Werte merken: `part_regenerate` mit `changes` baut eines an Ort und Stelle
neu (Name und Lage bleiben). Die Gegenräder eines Paars ändern sich dabei nicht: danach mit `gear_check` prüfen.

## Geometrie

- `module` ist der Normalmodul m_n. Schrägräder haben den Stirnmodul m_t = m_n / cos(beta) und d = m_t z.
- Die Flanken sind Evolventen (Splines durch exakte Punkte). Der Zahnfuß ist die Kurve, die die verrundete Spitze eines
  Zahnstangenwerkzeugs (Radius 0,38 m) erzeugt; der Unterschnitt kleiner Zähnezahlen ist also im Modell sichtbar.
- Kopfkreis d + 2 m (1 + x), Fußkreis d - 2 m (1,25 - x).
- `helix_angle` positiv = rechtssteigend. Außenpaare haben entgegengesetzte Steigung, ein Hohlrad die seines Ritzels.
- `backlash` macht die Zähne am Teilkreis dünner; bei Paaren ist es das Gesamtspiel, je zur Hälfte auf beide Räder.
- Die Achse ist `direction` (Vorgabe Z), `position` ist die Mitte der Stirnfläche, an der die Breite beginnt, Zahn 1
  zeigt nach +X.

## Radpaare

- Ohne Profilverschiebung ist der Achsabstand m_t (z1 + z2) / 2, beim Hohlrad m_t (z2 - z1) / 2.
- `centre_distance` statt Verschiebungen: die Summe x1 + x2 folgt aus dem Betriebseingriffswinkel; ohne Vorgabe bekommt
  das Ritzel den größeren Anteil. Die Köpfe werden gekürzt, damit das Kopfspiel bleibt.
- Hohlräder: Die Zähne werden gekürzt, wenn ihre Köpfe in den Zahnfuß des Ritzels reichen würden (das Ergebnis nennt den
  Betrag). Hohlräder haben keine Profilverschiebung, die Zähnezahlen müssen mindestens 10 auseinander liegen.
- Planetensätze: Hohlrad = Sonne + 2 Planetenzähne, (Sonne + Hohlrad) durch die Planetenzahl teilbar, und die Planeten
  dürfen sich nicht berühren. Steg, Bolzen und Lager werden nicht erzeugt.
- Für Bewegung in einer Baugruppe jedem Rad ein eigenes Drehgelenk geben, dann ein `gears`-Gelenk mit den Teilkreisradien
  (siehe Skill `gears`).

## Prüfung

`gear_check` vergleicht Modul, Eingriffswinkel, Steigungsrichtung, Achsen, Achsabstand und Überdeckung, schneidet dann
beide Räder quer und dreht sie durch eine Teilung. Kollidierende Zähne (falsche Phase, zu kleiner Achsabstand) werden mit
der überlappenden Fläche gemeldet. Das belegt freies Abwälzen an den geprüften Stellungen, keine Tragfähigkeit.

## Prüfmaße und Festigkeit

- Zahnweite `span_measure` über `span_teeth` Zähne und Zweikugelmaß `measure_over_balls` mit `ball_diameter` sind
  Nennmaße, um das vorgegebene Spiel verringert. Fertigungstoleranzen (DIN 3967) sind nicht enthalten.
- Die Sicherheiten folgen dem Schema von DIN 3990 mit einem Gesamtlastfaktor, genäherten Formfaktoren und typischen
  Werkstoffwerten. Sie dienen dem Vergleich von Entwürfen und sind **kein** Tragfähigkeitsnachweis.

## Antriebsräder

| Art | Angaben | Hinweis |
|---|---|---|
| `sprocket` | `chain` 06B..16B, `teeth` | Vereinfachte Zahnlücke nach ISO 606, einreihig |
| `pulley` | `profile` gt2, htd3m, htd5m, `teeth` | Genäherte Rillenform, für Druck und Entwurf |
| `spline_shaft`, `spline_hub` | `module`, `teeth` | Evolventenflanken 30 Grad, nicht nach DIN 5480 oder ISO 4156 bemaßt |

## Nicht enthalten

Kegelräder, Schneckenräder, Schraubräder, Profilverschiebung von Hohlrädern, Flankenkorrekturen (Balligkeit,
Kopfrücknahme), Verzahnungstoleranzen und ein vollständiger Festigkeitsnachweis.
