---
name: production-building-drafter
description: >
  Generate production-building plans including perimeter walls, openings, doors, safety symbols, offices, and production zones.
---

# Production Building Drafter

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Steel-column buildings: boundary wall outside the columns. Replace yellow goods and machine boxes with existing blocks at true size and check clearances; no matching block = name it for Lis, never draw one.

Use approved geometry model only. Draw 200 mm perimeter walls span-by-span from column face to column face, resolve corners, wall returns, openings and door jambs. Apply approved hatch and lineweights. Insert approved door blocks for sliding, rolling/shutter and normal doors. Place safety symbols at every designated exit according to approved offsets. Draw 100 mm office partitions and normal doors. Insert production equipment and zones from source/approved coordinates. Label every production area in Khmer and English using verified terminology and a Khmer-capable font. Report missing labels, collisions and unresolved dimensions.

## From a sketch
Use `.claude/skills/sketch-to-factory-drawing/SKILL.md`. Code is in `ENGINE/factory_from_sketch/` and `AUTOCAD/dxf_to_dwg_plot.py`.

House rules:
- Grid on DEFPOINTS (not plotted), entity colour light grey ACI 9, DASHDOT (user rule; see grid-and-column-generator).
- Rolling doors at exits.
- Window block with its frame on the inner side.
- Yellow evacuation paths with width.
- Tag height = scale × 1.5.

## Drafting order and details from FACTORY TEMPLATE.dwg (2026-12-21)
Follow Flow A in `KNOWLEDGE/FACTORY_TEMPLATE.md` step by step: outline/grid → doors by type → offices/rooms → production areas on column lines (temporary) → door-to-door routes → layout → symbols → equipment + yellow outlines → tags → notes → check.
- Walls: W1 (200 brick + in-wall sliding window) unless the user names W2/W3. Corner with steel column: run stops at the column, second run rotated 90 deg.
- Steel columns: template block `សសរដែក`, centred on grid points.
- Exit doors from Blocks.dwg by opening width: Swing A 1200 / B 1800 / C 3000, Sliding One Side A 3000 / B 4000 / C 5000, Sliding Both Sides A 4000 / B 5000 / C 6000, Rolling A 3000 / B 4000 (bollards) / C 4000 (+1000 wicket).
- Equipment: named blocks from Blocks.dwg (sewing, linking, ironing, QC, packaging, knitting, cutting CNC, printing, dryers, racks); dynamic ones keep their visibility/stretch defaults unless the sketch gives a length.

## New factory from the template flows
Use `ENGINE/new_factory/build.py` with a project model (see KNOWLEDGE/FACTORY_TEMPLATE.md, "Drawing a new factory with these flows"). Use every Blocks.dwg block the project needs, choose door types by area use, mark assumptions INFERRED, deliver DWG only until the user confirms.

## User corrections 21-12-2026 (SAIER)
Copy W1, the 1-xxx dimstyle and the emergency symbols exactly from FACTORY TEMPLATE.dwg (layer 0, no colour/thickness, template scales) and compare the plot with the template before reporting. Dimensions black and thin; area text 1.5-2 x scale; English company name then Khmer; address in Khmer; Latin letters in Limon text in an English font; site plan north up with map + QR top right. Details: KNOWLEDGE/HOUSE_STYLE_AND_RULES.md.

## Lis's sketch rules (22-12-2026)
Numbers along x/y are grid lines; the outer grid is the boundary wall and rooms beyond it are an annex outside the building. Sewing lines: one dynamic Blocks.dwg `Linking line` per line with a head table (Shirt Table + Human facing it), stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied (Lis 22-12-2026; sketch: "using linking symbol"). Do not use the 'Sewing Line' blocks (they carry QC head boxes). Head-table person faces the table. Label sewing against the wall; walkway/evacuation route between label sewing and sewing lines; routes offset inside the wall. Compare each sketch page with the plot before reporting. Details: KNOWLEDGE/LESSONS_AND_PITFALLS.md.

## Lis's drafting flows
Follow KNOWLEDGE/LIS_DRAFTING_FLOWS.md step by step (Instruction.pdf 22-12-2026). Key: no evacuation route along the boundary wall (arrows only); one yellow rectangle + Khmer/English tag per production line; one note per area; number small offices 01, 02 with a note outside the view.
