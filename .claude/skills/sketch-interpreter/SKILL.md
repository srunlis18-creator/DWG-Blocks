---
name: sketch-interpreter
description: >
  Interpret hand sketches and marked-up images into proposed geometry with explicit uncertainty.
---

# Sketch Interpreter

Read image orientation, scale references, dimensions, annotations, grid/bay relationships, room boundaries, doors, circulation, and facility locations. Use image processing/OCR as aids, not as authority. If no known dimension or scale reference exists, treat geometry as schematic and request at least one calibration dimension. Preserve the original image and mark uncertain geometry for approval.

Output proposed geometry and confidence metadata; do not create final CAD directly.

## Lis's sketch rules (22-12-2026)
Numbers along x/y are grid lines; the outer grid is the boundary wall and rooms beyond it are an annex outside the building. Sewing lines: one dynamic Blocks.dwg `Linking line` per line with a head table (Shirt Table + Human facing it), stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied (Lis 22-12-2026; sketch: "using linking symbol"). Do not use the 'Sewing Line' blocks (they carry QC head boxes). Head-table person faces the table. Label sewing against the wall; walkway/evacuation route between label sewing and sewing lines; routes offset inside the wall. Compare each sketch page with the plot before reporting. Details: KNOWLEDGE/LESSONS_AND_PITFALLS.md.

## Output: the reading form (required)
Before any model or drawing, read every page into `DATA/projects/<ID>/sketch_reading.json` as described in `KNOWLEDGE/SKETCH_READING_FORM.md`: page direction from the grid numbers, each room inside or outside the outer grid, exact block names, counts, and words that could not be read.
