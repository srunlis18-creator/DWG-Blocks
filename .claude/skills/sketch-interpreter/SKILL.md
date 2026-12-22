---
name: sketch-interpreter
description: >
  Interpret hand sketches and marked-up images into proposed geometry with explicit uncertainty.
---

# Sketch Interpreter

Read image orientation, scale references, dimensions, annotations, grid/bay relationships, room boundaries, doors, circulation, and facility locations. Use image processing/OCR as aids, not as authority. If no known dimension or scale reference exists, treat geometry as schematic and request at least one calibration dimension. Preserve the original image and mark uncertain geometry for approval.

Output proposed geometry and confidence metadata; do not create final CAD directly.

## Lis's sketch rules (22-12-2026)
Numbers along x/y are grid lines; the outer grid is the boundary wall and rooms beyond it are an annex outside the building. One dynamic Blocks.dwg `Sewing Line` per sewing line, stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied. Head-table person faces the table. Label sewing against the wall; walkway/evacuation route between label sewing and sewing lines; routes offset inside the wall. Compare each sketch page with the plot before reporting. Details: KNOWLEDGE/LESSONS_AND_PITFALLS.md.
