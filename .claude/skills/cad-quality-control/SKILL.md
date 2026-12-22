---
name: cad-quality-control
description: >
  Run geometry, annotation, blocks, dimensions, layers, layouts, plotting and cross-sheet checks.
---

# CAD Quality Control

Run automated checks for open polylines, duplicate/overlapping entities, invalid coordinates, missing blocks, missing fonts, unapproved layers, wall/column clashes, grid/dimension mismatch, unnumbered facilities, duplicate legend numbers, missing bilingual labels, exit symbols, text overflow, viewport clipping, and plot extents. Compare generated preview with source and approved model. Create a severity-ranked QC report. Never mark unresolved items as passed.

## Sketch jobs
Run `python -m ENGINE.qc.sketch_checks --model ... --reading ... --dxf ...` (the new-factory build runs it by itself). It compares the DXF with the sketch reading form, not only with our own model. List its MINOR findings and unread words for Lis. It cannot see dynamic blocks placed later by AutoCAD: check their length and direction on the plot.
