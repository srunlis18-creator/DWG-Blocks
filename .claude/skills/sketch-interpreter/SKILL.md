---
name: sketch-interpreter
description: >
  Interpret hand sketches and marked-up images into proposed geometry with explicit uncertainty.
---

# Sketch Interpreter

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. OO and circle-with-ring = extinguisher. One steel column drawn = all columns steel. Count the bays both ways; a written total can include the wall offset (25 m = 3 x 8 m grid). Settle small points as listed assumptions; do not ask again.

Read image orientation, scale references, dimensions, annotations, grid/bay relationships, room boundaries, doors, circulation, and facility locations. Use image processing/OCR as aids, not as authority. If no known dimension or scale reference exists, treat geometry as schematic and request at least one calibration dimension. Preserve the original image and mark uncertain geometry for approval.

Output proposed geometry and confidence metadata; do not create final CAD directly.

## Lis's sketch rules (22-12-2026)
Numbers along x/y are grid lines; the outer grid is the boundary wall and rooms beyond it are an annex outside the building. Sewing lines: one dynamic Blocks.dwg `Linking line` per line with a head table (Shirt Table + Human facing it), stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied (Lis 22-12-2026; sketch: "using linking symbol"). Do not use the 'Sewing Line' blocks (they carry QC head boxes). Head-table person faces the table. Label sewing against the wall; walkway/evacuation route between label sewing and sewing lines; routes offset inside the wall. Compare each sketch page with the plot before reporting. Details: KNOWLEDGE/LESSONS_AND_PITFALLS.md.
