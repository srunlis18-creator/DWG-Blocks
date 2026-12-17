---
name: house-style-reference
description: Which DWGs define the office house drafting style and where the learned style lives
metadata:
  node_type: memory
  type: project
  originSessionId: 77dc7af7-170b-4478-949d-c06433a8fd8c
  modified: 2026-12-10T02:57:11.102Z
---

The user wants client factory PDFs redrawn as DWG in "our own" wall/column/roof/block style, then plotted to PDF (stated 2026-12-10).

- Style master: `INPUT/TEMPLATE/Sein Together (Cambodia) Co.,ltd 31 10 2026.dwg` (full house-style redraw).
- Worked example of client PDF -> our DWG -> our PDF: `INPUT/HK METAI from client.pdf`, `INPUT/HK MEITAI_dwg.dwg`, `INPUT/HK MEITAI_Output.pdf`. In it the building shell was left as PDF-imported linework, not redrawn.
- Complete-set reference (our own, R04): `INPUT/Kniteracy Asia Company Limited 08 08 2026.dwg` + `INPUT/PDF/Kniteracy Asia Company Limited_R04.pdf`. 4 sheets (site + facility schedule, Prod A, Prod B, WWTP flow chart); `steel` 300x300 I-column centred on a continuous 200 wall; exit safety clusters. Learned 2026-12-10.
- Learned style: `DATA/house_style/house_style.json`. The skill is `.claude/skills/house-style-redraw`.

Decision HS-04 (user, 2026-12-10): **full redraw**. Walls, columns and doors are redrawn in house style; the client PDF is a tracing underlay only, removed before issue. Do not copy the HK Meitai shortcut.

Decision HS-01 (user, 2026-12-10): boundary walls 200 mm on all sides; offices and rooms inside the factory 100 mm. This overrides the Sein DWG's 100 mm long-side walls.

**Why:** generators must take layers and blocks from this data, not from guesses or the CLAUDE.md defaults.
**How to apply:** read house_style.json before drawing. HS-02/03/05 are working assumptions (`assumptions`), not questions to ask; see [[learn-without-asking]]. Related: [[accoreconsole-from-bash]].

**Update 2026-12-14:** the user reorganised INPUT.
- Removed: the Sein template DWG, the Kniteracy DWG, the HK Meitai PDFs and the Sein PDF.
- Moved: `HK MEITAI_dwg.dwg` is now in `INPUT/TEMPLATE`.
- Kept: `INPUT/PDF` holds only `Kniteracy … R04.pdf`. Its converted DXFs are still in `OUTPUT/WORK/dwg2dxf/`.

"Generate DWG from the latest input PDF" was done with the new [[pdf-to-house-dwg]] skill (`ENGINE/pdf_redraw`).

**Update 2026-12-14 (later):** the Kniteracy PDF was the wrong input. The user replaced it with a client fire-protection layout (2-storey factory with a sloped east wall), job KH_FACTORY_0821.
- That job was redrawn with the house-style-redraw skill's raster/polygon route (`ENGINE/client_redraw`).
- Always confirm which PDF in `INPUT/PDF` is newest (check mtime) before starting.

**Update 2026-12-14 (wall rule):** `INPUT/TEMPLATE/HK MEITAI_dwg.dwg` is now the template the user points to for **how to draw the boundary wall with hatch**.
- Its house-redrawn production building is the reference: walls in pieces that stop at each column face, ANSI31 ×1000 on `1.wall`.
- Stored in `house_style.json` under `walls.boundary_rule_current`.
- Library `C1` is a 300 square; its bbox of 400 includes the ticks, so 300 mm = scale 1.0.
- When "template" is mentioned, inspect `INPUT/TEMPLATE` first.
