---
name: production-building-drafter
description: >
  Generate production-building plans including perimeter walls, openings, doors, safety symbols, offices, and production zones.
---

# Production Building Drafter

Use approved geometry model only. Draw 200 mm perimeter walls span-by-span from column face to column face, resolve corners, wall returns, openings and door jambs. Apply approved hatch and lineweights. Insert approved door blocks for sliding, rolling/shutter and normal doors. Place safety symbols at every designated exit according to approved offsets. Draw 100 mm office partitions and normal doors. Insert production equipment and zones from source/approved coordinates. Label every production area in Khmer and English using verified terminology and a Khmer-capable font. Report missing labels, collisions and unresolved dimensions.

## From a sketch
Use `.claude/skills/sketch-to-factory-drawing/SKILL.md`. Code is in `ENGINE/factory_from_sketch/` and `AUTOCAD/dxf_to_dwg_plot.py`.

House rules:
- Grid on DEFPOINTS (not plotted), entity colour light grey ACI 9, DASHDOT (user rule; see grid-and-column-generator).
- Rolling doors at exits.
- Window block with its frame on the inner side.
- Yellow evacuation paths with width.
- Tag height = scale × 1.5.
