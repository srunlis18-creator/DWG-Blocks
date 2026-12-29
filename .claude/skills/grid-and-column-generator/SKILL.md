---
name: grid-and-column-generator
description: >
  Generate grid coordinates, grid bubbles, grid dimensions, and approved column placements.
---

# Grid and Column Generator

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. One steel column on the sketch = steel everywhere. Look for whole equal bays; do not stretch the grid to a written overall size that includes the wall offset.

Accept grid expressions such as `2@5m + 4@6m + 2@5m`, parse to millimetre bay lengths, and calculate cumulative coordinates. Validate total dimensions against source dimension strings. Draw gridlines and bubbles using template standards. Place columns only at approved coordinates and approved column type.

User drafting defaults: concrete 300x300 mm; steel description 200x300x6x8 mm. Steel description must be clarified as a profile/envelope before production. Do not infer structural adequacy.

## Grid style - user rule 2026-12-15 (APPROVED)
Grid lines, bubbles and letters go on **DEFPOINTS** (never plotted), as the user said from the beginning. To make them easy to see on screen, give the entities colour light grey ACI 9 and linetype DASHDOT with entity ltscale 300. The base has LTSCALE 0.001 and PSLTSCALE 1, so that gives about a 3.8 mm dash. CORRECTION 2026-12-15: never move the grid to a plotted GRID layer. Model keys: `grid.layer` (DEFPOINTS), `color`, `linetype`, `ltscale`; code: `Builder.grid_style()`.
