---
name: cad-quality-control
description: >
  Run geometry, annotation, blocks, dimensions, layers, layouts, plotting and cross-sheet checks.
---

# CAD Quality Control

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Before reporting: every emergency symbol matches an existing block, arrows still dynamic, bay counts match the sketch in the saved file, exits and routes clear of goods, Lis's own edits kept.

Run automated checks for open polylines, duplicate/overlapping entities, invalid coordinates, missing blocks, missing fonts, unapproved layers, wall/column clashes, grid/dimension mismatch, unnumbered facilities, duplicate legend numbers, missing bilingual labels, exit symbols, text overflow, viewport clipping, and plot extents. Compare generated preview with source and approved model. Create a severity-ranked QC report. Never mark unresolved items as passed.
