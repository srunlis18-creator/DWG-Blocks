---
name: layout-and-plot-manager
description: >
  Create layouts from the template, configure sheets/viewports/plotting, and publish PDF.
---

# Layout and Plot Manager

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Revise the existing DWG in place and keep Lis's edits; no renamed copies. No PDF until Lis approves.

Use a copy of the approved template. Preserve title block and border. Create/copy named layouts, set page size, orientation, plot area, viewport scale, plot style (CTB/STB), printer/PDF device, lineweight plotting, and title-block attributes. Read settings from the supplied template or ask the user. Do not assume a reference PDF's A3 scale applies to another project. Publish PDF and preview images; verify printable extents and legibility.

## One file per project - user rule 2026-12-15 (APPROVED)
- All sheets go into ONE DWG as layouts named `<sheet_no>-<part>`, e.g. 01-SITE, 02-1F, 03-2F.
- Plot them to ONE multi-page PDF. Never create revision copies such as _R01 or _v2, and never write one DWG per sheet.
- Build commands: build each sheet DXF, then `python -m ENGINE.client_redraw.combine --model <model.json>`, then `python AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/DXF/<id>.dxf --layouts 01-SITE,02-1F,03-2F --name <id>`.
- combine shifts each floor +200 m in model space and moves its main viewport view to match. Never copy layout attributes ending in `handle` from another drawing: viewport_handle crashed AutoCAD (ePermanentlyErased).
- Legend: the user's pasted note asset gets its own viewport. Viewport scale = text height / 2, e.g. text 600 -> 1:300, text 800 -> 1:400.
- Title cell text is centred in its cell (`_cell_lines` / `_cell`). The address is vertically centred in its row.
- Ask before deleting older output files.

## User rule 2026-12-15: DWG only, PDF on confirmation (APPROVED)
- Deliver only the project DWG.
- Keep DXF intermediates in `OUTPUT/WORK/dxf/`.
- Plot the PDF only after the user confirms the drawing is done.

## Sheet rules from FACTORY TEMPLATE Flows (2026-12-21)
- Production layout: largest scale 1:100 … 1:550 that fits; if 1:550 does not fit, split into Part I / Part II layouts (break line at the cut). Leave the bottom or right band free for the emergency note and office-number list.
- Site layout: leave room for the Google-map crop (location plan), the QR code and the facility schedule view.
- Factory name and address come from the ministry PDF (registration form).

## User corrections 21-12-2026 (SAIER)
Copy W1, the 1-xxx dimstyle and the emergency symbols exactly from FACTORY TEMPLATE.dwg (layer 0, no colour/thickness, template scales) and compare the plot with the template before reporting. Dimensions black and thin; area text 1.5-2 x scale; English company name then Khmer; address in Khmer; Latin letters in Limon text in an English font; site plan north up with map + QR top right. Details: KNOWLEDGE/HOUSE_STYLE_AND_RULES.md.
