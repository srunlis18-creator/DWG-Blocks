---
name: dwg-dxf-export-and-issue
description: >
  Export verified DXF/DWG/PDF deliverables and create a manifest.
---

# DWG DXF Export and Issue

Create DXF from the neutral geometry model. Use AutoCAD API/automation to create or save native DWG using the approved template. Reopen each output in the target application/version and verify. Publish PDF and preview. Generate manifest with filename, revision, date, units, source references, software versions, approval state, and QC status. Never claim a native DWG has been created until the file exists and is verified.

## User rule 2026-12-15: DWG only, PDF on confirmation (APPROVED)
- Deliver only the project DWG.
- Keep DXF intermediates in `OUTPUT/WORK/dxf/`.
- Plot the PDF only after the user confirms the drawing is done.
