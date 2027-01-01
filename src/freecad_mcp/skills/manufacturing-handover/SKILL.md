---
name: freecad-manufacturing-handover
description: Put together the package for a manufacturer - checked model, STEP, drawing PDF, parts list and notes. Use when asked to send parts out for quoting or making, for production files, a handover or order package.
---

# Handover to the manufacturer

Default toolsets. Creating the files is not sending them: the user sends.

## Ask

Who makes it and by which process, quantity, material and grade, surface finish, general tolerance, which dimensions are
critical, file formats they want, revision and name for the title block (never invent them).

## Steps

1. Model check: `recompute_document`, `lint_document`, `part_validate` per part, `check_interference` or
   `assembly_check_collisions`, `get_mass_properties` with the real density. Process check with the matching skill
   (`milling-design`, `laser-cutting`, `sheetmetal`, `weldment`, `printing`).
2. Save: `save_document_safe`. One new folder, file names `<project>_<part>_<revision>`.
3. STEP per part: `exchange_export(obj_names=[part], options={"format": "step", "step_schema": "AP242"})` (`AP214` if they ask).
   Flat parts additionally DXF (`laser-cutting`).
4. Drawing per made part (skill `drawing`): views, dimensions, tolerances and fits, threads named (STEP carries no threads),
   material and finish in the title block or `techdraw_create_annotation`. `techdraw_inspect_page(check=true)`, look at
   `capture_view(page_name=...)`, then `techdraw_export_page` (pdf).
5. Parts list (assemblies): `assembly_create_bom`, `assembly_export_bom` (csv or xlsx); bought parts marked by designation.
6. Check the package: `exchange_import` each STEP into a scratch document and compare volume, bbox and solid count with the
   original; check that every BOM row has a file or a purchase designation and every made part a drawing.
7. Answer with the file list, the check results, open questions and what the drawing does not define.

## Limits and traps

- STEP of an assembly arrives with generic names (`Assembly`, `Assembly001`), not component names, and without joints. If names
  matter, export the source parts one file each and add an assembly drawing.
- Colours survive only partly; material, tolerances and threads are not in the STEP: they belong on the drawing.
- The drawing check is a heuristic: no proof that the part is fully defined.
- Export refuses existing files unless `overwrite=true`: use a new revision instead.

## Red flags

| Thought | Instead |
|---|---|
| "STEP is enough" | Tolerances and threads would be lost |
| "Put a plausible material in the title block" | Ask |
| "The export succeeded, so the file is right" | Re-import and compare |
| "Changed one hole, only the STEP needs updating" | Regenerate drawing, BOM and revision together |
