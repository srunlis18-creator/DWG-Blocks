---
name: house-style-redraw
description: >
  Redraw a client's factory PDF layout as our own DWG in the office house style (our walls,
  columns, doors, safety symbols, roof hatch, Khmer/English labels, A3 sheets with our title
  block) and plot it to PDF. Also: learn / refresh the house style from a reference DWG.
  Use when the user gives a client PDF and wants "our template / our style" DWG + PDF.
---

# House-style redraw: client PDF -> our DWG -> our PDF

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Existing emergency blocks only, never redrawn or exploded. Revise the existing DWG in place. When Lis says to follow a file, it replaces the old layout.

The style is data, not memory: read `DATA/house_style/house_style.json` before drawing.
Never hard-code layers or block names in generators.

## 0. Learn / refresh the style (when a new reference DWG arrives)
1. Copy, never open in place. Convert with AutoCAD:
   `python -m ENGINE.house_style.profile --dwg "<ref.dwg>" --name <id>`
   (accoreconsole DXFOUT into `OUTPUT/WORK/dwg2dxf/`; writes `DATA/house_style/<id>_profile.json`).
2. Render the block catalogue and look at it:
   `python -m ENGINE.house_style.catalogue --dxf <dxf> --blocks "A|B|C" --out OUTPUT/PREVIEW/house_style/<id>_blocks.png`
3. Update `house_style.json`: measured values = SOURCE, block roles = INFERRED.
   **Learning passes do not end with verification questions** (user, 2026-12-10: "Do not ask me to
   verify, just learn"): record uncertain findings as INFERRED under `assumptions` and move on.
   A 115 MB DXF takes ~10 min to load in ezdxf: run probes in the background and load it once
   per probe (one script that measures + renders everything).

References now learned (`references.*`): Sein Together (style master, R01), Kniteracy Asia
(complete 4-sheet set, R04), HK Meitai (client-shell example, not to copy).

## 1. Read the client PDF (Gate A)
Use `pdf-plan-extractor`. Client PDFs are often vector-only with no text layer (HK Meitai:
64k drawings, 0 text): labels must then be read visually and confirmed. Record paper size, scale
clues and written dimensions with status labels.

## 2. Model (Gates B-C)
Grid, columns, walls, openings, rooms -> geometry model with SOURCE/INFERRED/UNRESOLVED.
Ask about anything not on the PDF. House rules that need a decision are in `open_questions`.

## 3. Draw in a copy of the style master (Gate D)
- Copy the style master DWG (`references.style_master.file`) to `OUTPUT/DWG/<job>_<rev>.dwg`.
  Place the new job to the right of the template extents (stale EXTMAX: compute, do not trust).
- **Full redraw (HS-04, APPROVED 2026-12-10).** Every wall, column, door, stair and room is redrawn in
  house style. Do NOT keep the client's linework as the building shell (the HK Meitai shortcut).
- Underlay for tracing only: PDFIMPORT the client PDF at true size on one layer named `Z-CLIENT-PDF`
  (calibrate on written dimensions first). Delete it, and purge the `PDF*` layers it creates, before issue.
  QC must fail if any entity remains on `Z-CLIENT-PDF` or `PDF*` layers in the issued DWG.
- Walls (`walls.*`, HS-01 APPROVED 2026-12-10): **boundary walls 200 mm on every side** (gables and
  long sides) on `02-Wall`, span by span, column face to column face; **offices / rooms inside the
  factory 100 mm** on `01-Wall`. The Sein DWG's 100 mm long-side
  walls are superseded. Wall position on the grid is still register item A-023.
- **Boundary wall with hatch = the template rule** (`walls.boundary_rule_current`, user 2026-12-14
  "check template file", `INPUT/TEMPLATE/HK MEITAI_dwg.dwg`): one closed piece + ONE hatch per span,
  ending at each column face (never through a column, never mitred past it); the column's own AR-CONC
  fill shows in the gap. Hatch ANSI31 scale 1000 (imperial def -> 125 mm spacing), layer `1.wall`
  (colour 8), entity colour ByBlock; outline on `02-Wall`. Rotated columns (sloped walls): cut where
  each wall face line meets the rotated square (`ShellBuilder._column_cut`), not a fixed +-half width.
- Columns (`columns.*`): concrete `C1` - the library square is **300x300** (hatch +-150; the centre
  ticks make the bbox 400). 300x300 = scale 1.0. Measure the block HATCH, never the bbox; the same
  name in HK Meitai is a 200x200 block (definitions differ per DWG).
  steel: prefer `steel` (Kniteracy, 300x300 I-section, scale 1, layer 0) centred on the grid
  intersection; on a perimeter wall the column straddles the 200 wall and the wall runs through
  continuous (`walls.observed_kniteracy`). `column1` (Sein, 342x400) is the older variant.
- Doors, safety symbols, equipment: insert the named blocks. Use the centred-insertion rule for
  far-base blocks: `insert = target - R(rot) * S * geom_centre` (`profile.block_geometry`).
  Scale symbols from a paper size target x sheet scale, not by eye.
- Exits (`safety_symbols.exit_cluster`): double swing door pair, Exit sign outside, emergency light +
  alarm + extinguisher side by side inside, hose reel `kkuk` near main exits, green arrows along every
  aisle pointing to the nearest exit, smoke detectors on a grid over every zone, assembly area `hom`
  outside. Legend order: `safety_symbols.legend_order_kniteracy`.
- Production zones: yellow (colour 2) outlines with rounded corners; Khmer + English zone name.
- Grid dimensions: one chained string per side + overall total (`annotation.grid_dimensions`).
- Labels: one MTEXT per room, Khmer (Limon S1 L) then English (Times New Roman), layer `EVAC 1`,
  height = ~1.6-2.0 mm x scale (`annotation.model_text_height_mm`).
- Site plan: roof = PLASTI hatch (scale 6000 at 1:700), numbered facilities + legend.
- Write via AutoCAD (COM / ObjectDBX like `AUTOCAD/draw_from_sketch.py`), never ezdxf -> DWG.

## 4. Sheets and PDF (Gate E)
Standard set (`sheets.set_structure`): 01 site plan + satellite location map + QR + numbered
facility schedule; 02.. one sheet per production building with safety legend; last: WWTP flow
chart. Scales seen: site 1/650-1/700, production 1/300-1/500, office/WWTP 1/200.
At 1:300: text 500-600 model, dimstyle `1-300` (DIMSCALE 600, oblique ticks).
Layouts `1,2,3...`: A3 full bleed, `DWG To PDF.pc3`, colour (no CTB), title block from the
master (`SHEET`), main viewport 388 x 238 mm at (241,174), legend in a second viewport.
Plot headless with accoreconsole (`AUTOCAD/plot_check.py` pattern) and preview every page.

## Pitfalls already paid for
- Running accoreconsole from Git-Bash: MSYS rewrites `/i` `/s` -> console hangs at `Command:`.
  Call it from Python `subprocess` with a list, stdin=DEVNULL, CRLF script ending `_.QUIT _Y`.
- ezdxf `draw_entities()` renders ACI 7 / ByBlock as white on a white sheet: use
  `ColorPolicy.COLOR_SWAP_BW` (or `draw_layout`).
- Viewport window in model space = view_target + view_centre; size = viewport size x scale.
- Dimstyle names lie (`1-450` has DIMSCALE 900): choose by measured text size.
- The style master has 40k+ entities and junk layers from imported blocks: never scan model
  space in AutoCAD COM loops; query by window or work from the DXF copy.

## Raster client PDF, non-rectangular shell (learned 2026-12-14, KH_FACTORY_0821)
Use this route when the client PDF holds the plan as raster images plus an OCR-like text layer: `get_drawings()` returns 0, and `get_images()` returns big JPEGs.

1. **Calibrate:**
   - Render the page grayscale at 144 dpi.
   - Grid lines are light grey. Take column/row darkness profiles with `<235` and fraction > 0.6, in bands just outside the building (between the dimension chains).
   - Fit the grid chain to get pt/mm. At 1:100 expect 0.0283.
   - Two plans on one sheet share the same grid; only an X offset separates them.
2. **Read the source:**
   - The text-layer positions are approximate, and the digits are often split, e.g. "0000l", "4002000" = 400 + 2000. Use them only to locate dimension chains.
   - Read the actual values visually from 130 dpi crops.
3. **Model:** write `DATA/projects/<id>/model.json` from `KH_FACTORY_0821`:
   - `outline` polygon (CCW) with `edge_names`.
   - Windows per wall: x on north/south, y on west/east, plus east-bay mid y for the sloped wall.
   - `floors.<F>`: doors (`Rolling door` scaled to width, or `Door` swinging outwards), canopies, fire_points, fire_lines, evacuation segments ending on wall centre lines, and stair_exits.
4. **Build:** `python -m ENGINE.client_redraw.build --model ...`. This makes one DXF per floor.
   - Walls are mitred 200 polygons.
   - Columns sit on grid intersections that fall inside the outline, nudged 20 mm toward the middle. Columns on the slope are rotated to the wall. Grid points within 1500 of the slope are skipped.
   - The Full-set goes at door exits. Stair exits get every symbol on the building side.
5. **Convert:** `AUTOCAD/dxf_to_dwg_plot.py --layout 2` for each floor.

Lessons:
- Evacuation segment ends must lie exactly on the exit point (the wall centre line), or `distances_to_exits` fails.
- Keep extents within 62.4 m of height for 1:300 on the 208 mm viewport. Put the bubble of a crowded grid (6/7, only 990 apart) at the bottom.
- The client wall face sat 330–490 mm outside the grid. We centre our 200 wall on the grid and say so in the notes.

## User rules 2026-12-15 (KH_FACTORY_0821 review)
- Safety symbols: no heavy line weight. `Builder.thin_symbol_layers()` sets EVAC 1 and every layer inside the symbol blocks to 0.00 mm.
- Wall hatch: lineweight 0 (entity and layer `1.wall`).
- Windows: sash flush with the OUTSIDE face of the wall (block local -Y = outward normal).
- Legend: use the user's note asset `DATA/house_style/assets/safety_legend_note.dxf` (model key `legend_note`), legend viewport scale = note text height / 2. Delete the English NOTES block.
- Title block: company + address from the client document (Khmer typed in Limon; verify by rendering the TTF from `%LOCALAPPDATA%\Microsoft\Windows\Fonts\LIMONS1L.TTF`). Drawn by (គូសដោយ): ធួន ធីដាវ = `FYn FIdav`.
- Limon S1 codes found: ្ព `<`, ្ត `þ`, ្ច `©`, ្ន `ñ`, ្ល `ø`, ្ម `µ`, ្គ `Á`, ្ឋ `æ`, ៊ `‘`, ួ `Y`, ឯ `É`, `.` = `>`, ( ) = `¬` `¦`.

## Site plan sheet 01 (learned 2026-12-15, KH_FACTORY_0821)
- `python -m ENGINE.client_redraw.site --model <model.json> --site <site/site.json>` then `AUTOCAD/dxf_to_dwg_plot.py --layout 1`.
- Site items (land boundary, gate, guard room, toilet) are often drawn around the building on the client floor plan: read them with the building calibration.
- Library layout '1' was never activated: its viewports have id 0 / status 0 and plot EMPTY. Give one id 1 (overall) and the main one id 2, status 2.
- Kniteracy convention: red boundary band, PLASTI roof (scale 6000 x S/650, 90 deg, colour 175), numbered facilities + legend, satellite location map + QR "Scan for location" + north arrow on the right, title ប្លង់បង្ហាញទីតាំង និង ប្លង់រួម (`bøg;bgðajTItaMg\Pnig\Pbøg;rYm`).
- If the DWG is open in AutoCAD the converter cannot overwrite it: write `<name>_R01`.
- Limon S1 also: ្ខ `Ð`, ្ជ `¢`, ្ភ `Ö`, ៈ `³`, ្យ `ü`, ្វ `V`.

## User rules 2026-12-15 (round 3)
- ONE file per project: all sheets (01-SITE, 02-1F, 03-2F ...) as layouts of `OUTPUT/DWG/<id>.dwg`, one multi-page `OUTPUT/PDF/<id>.pdf`. Do not create new revision files (_R01, _v2 ...). Steps: build each sheet DXF, then `python -m ENGINE.client_redraw.combine --model <model.json>`, then `python AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/DXF/<id>.dxf --layouts 01-SITE,02-1F,03-2F --name <id>`.
  - combine: floors shifted +200 m per sheet in model space; never copy `*handle` layout attributes from the source doc (viewport_handle -> AutoCAD ePermanentlyErased crash on CTAB).
- Title-block company line (Khmer) = factory type + Khmer company name (e.g. ... ណូបែល មេឌីខល (ខេមបូឌា) ឯ.ក), from the registration form p.1.
- Exit-set symbols must not overlap anything: fire cabinets / crossing fire lines are obstacles, the outside hose reel keeps clear of the Exit sign (base `emergency_sets` slides symbols along the wall).
- Upper-floor stair exits: Exit sign at the stair, the other symbols in one column on the nearest outer wall just past the stair front.
- Land boundary: look for a park master plan in INPUT/PDF (building letter = address "អគារលេខ X"); fit it on the building corners (similarity) and use its plot lines, road width dimension and survey-coordinate north.

## User rule 2026-12-15 (afternoon): DWG only, PDF only on confirmation
- No DXF deliverables. ezdxf intermediates go to `OUTPUT/WORK/dxf/` (scratch), never `OUTPUT/DXF/`.
- Work in the one project DWG (`OUTPUT/DWG/<id>.dwg`). Convert with `dxf_to_dwg_plot.py --no-plot`.
- Plot to PDF only when the user confirms the work is done. For your own checks, render previews into the scratch folder; do not write PDFs to OUTPUT/PDF.
