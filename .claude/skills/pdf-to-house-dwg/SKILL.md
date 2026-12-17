---
name: pdf-to-house-dwg
description: Rebuild a native house-style DWG from one of our own AutoCAD-plotted factory PDFs (Kniteracy / Sein style sheets with vector linework, text layer, colour plot). Use when the user puts a PDF in INPUT/PDF and asks to "generate a DWG from the PDF" and no DWG of it is available. For a client's foreign PDF use house-style-redraw instead.
---

# Our plotted PDF -> house-style DWG

First used 2026-12-14 on `INPUT/PDF/Kniteracy Asia Company Limited_R04.pdf`. Sheets 02 (Prod A) and 03 (Prod B) were done; the site plan (01) and the WWTP flow chart (04) were skipped (site plan postponed by the user).

## Pipeline
1. **Inspect the PDF** (Gate A): pages, A3, plot scale (title block `1/300`), and whether the text layer exists.
   - Our sheets come from `pdfplot16.hdi`: full vectors, plus spans in TimesNewRoman, LimonS1L, LimonR1L, LmnTTFantBig and Arial.
2. **Extract** each production sheet:
   ```
   python -m ENGINE.pdf_redraw.extract --pdf "<pdf>" --page <i> --out DATA/projects/<id>/pdf_extract.json [--y-spacing 5000*8]
   ```
   - **Calibration:** least-squares fit of the bottom (X) and right (Y) grid dimension chains. Expect about 105.83 mm/pt at 1:300 with residuals under 10 mm.
   - **Missing Y chain** (sheet 03): pass `--y-spacing`. The bays are centred between the north and south 200 walls. Mark this INFERRED.
3. **Model**: write `DATA/projects/<id>/model.json` by copying `DATA/projects/KNITERACY_A/model.json`. It holds the project and title (Khmer title in `title_kh`), `sheet_no`, notes and legend sizes.
4. **Build**: `python -m ENGINE.pdf_redraw.build --model DATA/projects/<id>/model.json`. This reuses `factory_from_sketch.Builder`: base library DXF, layout 2, sheet, dimensions and title block.
5. **DWG and PDF**: `python AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/DXF/<id>_production.dxf --layout 2 --name <id>_production`. Check the AutoCAD PNG/PDF against the source page side by side.

## How each element is read (colour plot of our DWG)
| PDF content | Rule | Output |
|---|---|---|
| Wall hatch: black 45/135° strokes. 200 wall = 2.67 pt, 100 wall = 1.33 pt | Their bounding squares give the strips. Bridge gaps under 5 pt (about 530 mm; doors are wider). Extend along both outline edges, then snap ends into a crossing wall. | `02-Wall` / `01-Wall` polyline + ANSI31 hatch |
| Black strokes at a grid intersection: 9 or more strokes inside ±220 mm | Treated as a column | `steel` block |
| Other black strokes | Merge collinear 10 mm fragments; remove duplicates (sheet 03 holds every entity twice) | `FC-DETAIL`, traced (INFERRED) |
| Black fills | | solid hatch on `FC-DETAIL` (knitting machines) |
| Yellow F8D731 | Evacuation paths and zones | LWPOLYLINE, house yellow |
| Arrows: fill (0.35, 0.73, 0.28), outline (0.5, 1, 0.87) | Head = the wider end | `arrow` block, rotation = direction + 90 |
| Orange-brown (0.8, 0.41, 0.16) | Smoke detector | `Smoke` |
| Grey (0.5, 0.5, 0.5), or a red frame 800–1100 square | Fire hose reel | `kkuk` |
| Orange (1, 0.5, 0) | Emergency light | `LE` |
| Red 600–1300 long, ratio over 2 | Fire extinguisher. The body is split by a white band, so merge at 1.5 pt | `A$C41437C33` |
| Red 250–500 × 500–800 | Emergency alarm (hand) | `Alarm` |
| Other red | Door-leaf linework; skipped | |
| Yellow fill (0.87, 0.87, 0) | Electrical switch | `A$C30A24CF6` |
| Green (0, 1, 0) | First aid. Reject anything over 1300 or not square: that is fire-fighting pipework. | `sign 13` |
| Green (0, 0.87, 0.43) | Exit sign. Rotate 90 on east/west walls. | `Exit` |
| Green (0.18, 0.72, 0) | Assembly area | `hom` |
| Labels | Khmer line(s) followed by English line(s), same column, gap under 1.7 × line height | One MTEXT. Height 1.5 × S, scaled by the span size. Room-number digits become TEXT. |
| Khmer text | Glyph codes are cp1252 characters (for example ‘ U+2018). Keep them exactly; never re-encode to Latin-1. | |

Black outlines inside a symbol's box (extinguisher hose, light frame) are dropped, because the block replaces them.

## Pitfalls already paid for
- **Empty rectangles:** `fitz.Rect.intersects()` is False for a single horizontal or vertical line, whose rectangle is empty. Use an explicit bounds test, or the plan loses every straight line (machines, path edges).
- **Hatch keys:** rounding hatch keys to a grid splits one wall into alternate keys and produces dashed walls. Snap values into clusters first.
- **Annex rooms below the grid:** move the dimension chains below the lowest traced stroke (`dim_shift`). Right-hand chains are tight (2600 / 4200) so 1:300 still fits.
- **Viewport width:** the template viewport is 388 mm wide. Kniteracy A (110 m including outbuildings) just fits at 1:300; the Kitchen at the far west edge clips.
