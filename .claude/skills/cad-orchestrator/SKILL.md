---
name: cad-orchestrator
description: >
  Coordinate the full factory CAD workflow, delegate to specialist skills, enforce approval gates, and assemble deliverables.
---

# CAD Orchestrator

## Use when
A user asks to create or update a coordinated factory/site CAD drawing package.

## Workflow
1. Inventory PDF, image, DWG/DWT, and block-library inputs.
2. Delegate PDF extraction, sketch interpretation, template/block audit, and geometry extraction.
3. Merge evidence into the project model; preserve source references and confidence.
4. Build an approval register for all unresolved items.
5. Do not run final CAD generation before approval.
6. Invoke production-building, site-plan, office/canteen, annotation, layout, and QC skills as required.
7. Package DWG, DXF, PDF, previews, and QC report with a manifest.

## Rules
- Never fabricate dimensions or facility positions.
- Keep site plan, production plan, and ancillary plans coordinated.
- Maintain stable facility IDs and synchronized legend numbering.
- Record each generated file path and verify that it exists and opens.

## Order of work (user's FACTORY TEMPLATE Flows, 2026-12-21)
For a new factory run Flow B (site) and Flow A (each production building) from `KNOWLEDGE/FACTORY_TEMPLATE.md`, using `INPUT/BLOCKS/FACTORY TEMPLATE.dwg` symbols and `Blocks.dwg` named blocks. Inputs to look for: Google-map image + link (`INPUT/Google Map`), sketches (`INPUT/SKETCH`), ministry PDF for name/address (`INPUT/PDF`).

## New factory from the template flows
Use `ENGINE/new_factory/build.py` with a project model (see KNOWLEDGE/FACTORY_TEMPLATE.md, "Drawing a new factory with these flows"). Use every Blocks.dwg block the project needs, choose door types by area use, mark assumptions INFERRED, deliver DWG only until the user confirms.
