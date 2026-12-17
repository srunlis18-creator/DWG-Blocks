---
name: sketch-interpreter
description: >
  Interpret hand sketches and marked-up images into proposed geometry with explicit uncertainty.
---

# Sketch Interpreter

Read image orientation, scale references, dimensions, annotations, grid/bay relationships, room boundaries, doors, circulation, and facility locations. Use image processing/OCR as aids, not as authority. If no known dimension or scale reference exists, treat geometry as schematic and request at least one calibration dimension. Preserve the original image and mark uncertain geometry for approval.

Output proposed geometry and confidence metadata; do not create final CAD directly.
