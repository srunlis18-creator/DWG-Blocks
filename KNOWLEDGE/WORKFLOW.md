# Workflow: client PDF / sketch -> one house-style DWG

Summary of `references/PDF_to_DWG_workflow.pptx` (15-12-2026).

## Step zero: pick the route
| Input | Skill | Engine |
|---|---|---|
| Our own plotted PDF (Kniteracy/Sein: vectors + text layer) | `pdf-to-house-dwg` | `ENGINE/pdf_redraw` (colour table, ~105.83 mm/pt at 1:300) |
| Client PDF, vector | `house-style-redraw` | PDFIMPORT underlay on `Z-CLIENT-PDF`, full redraw |
| Client PDF, raster (images + garbled OCR) | `house-style-redraw` raster route | `ENGINE/client_redraw` |
| Hand sketch in INPUT/SKETCH | `sketch-to-factory-drawing` | `ENGINE/factory_from_sketch` |
All routes share `factory_from_sketch.Builder` (library base DXF, sheet & title block, grid dims, Full-sets, evacuation paths) and `AUTOCAD/dxf_to_dwg_plot.py` (accoreconsole -> native DWG AC1032).

## Six stages, five gates
1. **Read the PDF** (Gate A, pdf-plan-extractor): page size, scale label, vector vs raster, text layer; every value with page, bbox, method, confidence, status.
2. **Calibrate & extract** (A-B): vector = least-squares fit of grid dimension chains; raster = grey render at 144 dpi, find light grid lines, fit chain (0.0283 pt/mm at 1:100), read numbers visually from 130 dpi crops. Bays must add up to the overall.
3. **Model & approve** (B-C): `DATA/projects/<id>/model.json` from the last similar job; outline polygon (CCW), windows, doors, stairs, fire points, evacuation segments per floor; status-tag everything; open items to the approval register.
4. **Draw in house style** (D): copy library base, grid + bubbles + chains, C1 columns, 200 walls + hatch, 100 inside, windows, doors, Full-sets, evacuation, labels, title block, legend note.
5. **Combine & convert** (D): one layout per sheet, floors shifted apart in model space, accoreconsole saves the DWG. Use `--no-plot` while working.
6. **Check & issue** (E): AutoCAD AUDIT, previews into scratch, zoom every exit, nothing on `Z-CLIENT-PDF`/`PDF*`, QC report in `OUTPUT/QC`. Plot the PDF only when the user confirms.

## KH_FACTORY_0821 run sequence (raster client PDF, 2 floors + site)
```
python -m ENGINE.client_redraw.build   --model DATA/projects/KH_FACTORY_0821/model.json
python -m ENGINE.client_redraw.site    --model DATA/projects/KH_FACTORY_0821/model.json --site DATA/projects/KH_FACTORY_0821/site/site.json
python -m ENGINE.client_redraw.combine --model DATA/projects/KH_FACTORY_0821/model.json
python AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/WORK/dxf/KH_FACTORY_0821.dxf --layouts 01-SITE,02-1F,03-2F --name KH_FACTORY_0821 --no-plot
```
Result: `OUTPUT/DWG/KH_FACTORY_0821.dwg` (01-SITE, 02-1F, 03-2F).
Facts: grid X 10300, 10300, 10660, 10660, 9310, 990, 7440 = 59 660; Y 6440 + 4 x 10000; sloped east wall 6/A to 8/F. 1F: 41 columns, 17 windows, 5 exit sets, 34 arrows. 2F: 30 columns, 20 windows, 2 stair exit sets, 40 arrows. Still INFERRED: wall centred on grid, fire cabinet as `kkuk`, Khmer for stair and goods lift; C1 DEFAULT.

## Sketch route
```
.venv/Scripts/python.exe -m ENGINE.factory_from_sketch.build --model DATA/projects/<id>/model.json
.venv/Scripts/python.exe AUTOCAD/dxf_to_dwg_plot.py --dxf <dxf> --layout 2 --name <id>_production
```
Template model: `DATA/projects/IMG1787/model.json`.

## Learning a new reference DWG
```
python -m ENGINE.house_style.profile --dwg "<ref.dwg>" --name <id>
python -m ENGINE.house_style.catalogue --dxf <dxf> --blocks "A|B|C" --out OUTPUT/PREVIEW/house_style/<id>_blocks.png
```
Then update `house_style.json` (measured = SOURCE, block roles = INFERRED). No verification questions.

## The user's drafting order (FACTORY TEMPLATE.dwg Flows, 2026-12-21)
Every new factory follows the two flows written in the template (full text in `KNOWLEDGE/FACTORY_TEMPLATE.md`):
- **Production building (11 steps):** outline + grid → doors by type (sketch shortcut word) → offices/rooms + blocks → production areas cut on column lines (temporary boundaries) → door-to-door evacuation routes (none along the boundary wall) → layout page 2 at 1:100-1:550 (else Part I/II) → emergency symbols per sketch → equipment blocks per area + yellow line outlines → bilingual tags (one per area, offices numbered) → emergency + production notes, name/address from the ministry PDF → drawing check.
- **Overall layout (12 steps):** boundary from the Google-map image → read roofs/trees/garden/entrance → road to the national road (+ far-side road) → sidewalk trimmed at the entrance → buildings per sketch → roof hatch → boiler/generator/compressor/waste/accommodation/car+moto parking/garden/trees → number tags → site layout view with room for map crop + QR → facility schedule view → QR → north arrow + location crop with the requested plot.
Map these onto the six stages above: Flow steps 1-5 = stage 4 geometry, 6 and 10 = stage 5 sheets, 11 = stage 6 QC.
