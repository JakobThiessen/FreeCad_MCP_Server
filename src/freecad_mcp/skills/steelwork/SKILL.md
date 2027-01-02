---
name: freecad-steelwork
description: Steel frames with rolled profiles, base and end plates, splices, gussets, bolt distance checks and saw lists. Use when asked for a steel structure, rack, frame, IPE or HEA beam or bolted connection.
---

# Steelwork

Opt-in toolset `steelwork`. Welded tube frames along a path: skill `weldment`.

## Ask

Profiles and lengths, loads (for the engineer), bolt sizes, whether welded or bolted, coating.

## Steps

1. `steel_profile_create` per member from start to end point (miters as saw angles).
2. `steel_end_plate`, `steel_splice`, `steel_gusset`.
3. `steel_check`: fix every problem (bolt distances, room for the bolt, overlaps).
4. `steel_cut_list` for saw list, plates, bolts, mass and paint area.

## Red flags

| Sign | Do |
|---|---|
| "It will hold" | No strength check is made; say so |
| Washer on the profile | Larger plate or other pitch |
