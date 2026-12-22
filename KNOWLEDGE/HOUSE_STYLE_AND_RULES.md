# House style decisions and user rules

Status labels used everywhere: SOURCE, APPROVED, DEFAULT, INFERRED, UNRESOLVED.

## Reference drawings
- **Sein Together (Cambodia)** — style master (template, SHEET title block, A3 layouts, dimstyles; older steel `column1`).
- **Kniteracy Asia R04** — complete 4-sheet set: 01 site + facility schedule, 02 Prod A, 03 Prod B, 04 WWTP flow chart. Exit clusters, legend order, `steel` I 300x300, red boundary, PLASTI roof, location map + QR.
- **HK MEITAI_dwg.dwg** (`INPUT/TEMPLATE`) — the wall template: one wall piece + one hatch per span, stopping at each column face. Also the site template (roads with arrows/labels, land-boundary linetype, trees `uuk`, garden).
- **Name Production in Factory.dwg** (`INPUT/BLOCKS`) — base drawing copied at the start of every sheet; blocks `steel`, `Rolling door`, `window`, `Door`, `Exit`, `LE`, `Alarm`, `kkuk`; Khmer+English area tags.
- **Factory Block.dwg** (`INPUT/BLOCKS`) — `Full-set` exit arrangement; equipment (sewing line 23818 x 2600, iron, packing, knitting).
- **safety_legend_note.dxf** (`DATA/house_style/assets`) — the user's own safety legend note.
- **FACTORY TEMPLATE.dwg** + **Blocks.dwg** + **Pallet Rack.dwg** (`INPUT/BLOCKS`, scanned 2026-12-21) — the user's own drafting order (Flows A/B), wall types W1-W3, sketch-symbol key, steel column `សសរដែក`, `Arrow2`, named exit-door / gate / utility / equipment blocks, LANG LANG worked example. Details: `KNOWLEDGE/FACTORY_TEMPLATE.md`.

## Decisions (APPROVED 2026-12-10)
- **HS-01:** boundary walls 200 mm on every side (`02-Wall`); offices/rooms inside 100 mm (`01-Wall`).
- **HS-04:** full redraw. Client PDF only as a tracing underlay on `Z-CLIENT-PDF`, deleted (and `PDF*` layers purged) before issue. QC fails if anything remains on them.

## Units and drawing base
- mm, INSUNITS 4, LTSCALE 0.001, PSLTSCALE 1.
- Geometry built with ezdxf as DXF scratch; **only AutoCAD writes the DWG**.

## Grid (user rule 2026-12-15)
- Lines, bubbles, letters on **DEFPOINTS** (never plotted), entity colour ACI 9 light grey, linetype DASHDOT, entity ltscale 300 (~3.8 mm dash). Never a plotted GRID layer.
- Grid grammar `2@5m + 4@6m + 2@5m`. One chained dimension string per side + overall.

## Columns
- Concrete `C1` = 300x300 (library square; bbox 400 includes ticks; scale 1.0). Measure the hatch, not the bbox — same name is 200x200 in HK Meitai.
- Steel: `steel` 300x300 I-section, centred on the grid point; on a perimeter wall it straddles the 200 wall. Steel default description 200x300x6x8 needs clarifying.

## Walls
- Boundary: span by span, column face to column face, ONE closed piece + ONE hatch per span. Hatch ANSI31 scale 1000 (imperial def, 125 mm spacing) on `1.wall` (colour 8), entity colour ByBlock, **lineweight 0**. Rotated columns on sloped walls: cut where each face line meets the rotated square.
- Inside: 100 mm on `01-Wall`.
- Sketch route hatch: 3.333 x S (200 walls), 2.333 x S (100 walls).
- Our 200 wall is centred on the grid (INFERRED when the client wall face sits outside the grid).

## Windows and doors
- `window` block (1500 sliding) in every doorless bay. **Sash flush with the OUTSIDE face of the wall** (2026-12-15).
- Exits: `Rolling door` (3440) on the sketch route; double-leaf swing pair or rolling door scaled to width on client jobs.

## Exit set and safety symbols
- `Full-set` at every exit: one jamb (outward) alarm, extinguisher, electrical switch; other jamb emergency light, first aid; outside Exit sign + hose reel `kkuk`. Upright, tight to inner wall face (wall/2 + 50).
- **Symbols plot hairline:** EVAC 1 and every layer inside symbol blocks at lineweight 0.
- **No overlaps:** fire cabinets and crossing fire lines are obstacles; symbols slide along the wall away from the door; hose reel 150 mm clear of the Exit sign. Check each exit at 300-600 dpi after plotting.
- **Upper-floor stair exits:** Exit sign at the stair; alarm, light, first aid, extinguisher, switch in one column on the nearest outer wall just past the stair front.
- Smoke detectors on a grid; assembly area `hom` outside.

## Evacuation paths
- Two yellow edge lines at ±width/2: layer 0, ACI 40, true colour F8D731, lw 0.13. No dashed centre line.
- Main aisles 2000, secondary 1200 (INFERRED). Clipped inside the building, open at the door, merged at junctions.
- `arrow` block every 6000, rotation = angle + 90, pointing to the nearest exit (Dijkstra, 0 unreachable).
- Production zones: same yellow, rounded outlines.

## Text, labels, title block
- One MTEXT per room: Khmer (Limon S1 L) then English (Times New Roman), layer `EVAC 1`. Tag height = scale x 1.5 (1:400 -> 600). Dimstyle `1-<scale>` (names lie: pick by measured text size).
- Title block company line (Khmer, Limon R1) = factory type + Khmer company name from the client registration form (p.2 activity, p.1 name); English name on line 2. Address from the client document, Limon S1, vertically centred in its cell.
- **Measured by (វាស់ដោយ) and drawn by (គូសដោយ): ធួនធីដាវ** — no space, Limon `FYnFIdav`.
- Drawing title centred in its box. No English NOTES block.
- Legend = the user's pasted note (heading សម្គាល់ in Limon R1), its own viewport, view scale = text height / 2 (800 -> 1:400).

## Sheets and files
- **One DWG per project**: `OUTPUT/DWG/<id>.dwg`, layouts `01-SITE`, `02-1F`, `03-2F` ... No `_R01`, `_v2` copies. Ask before deleting older outputs.
- **DWG only.** DXF scratch in `OUTPUT/WORK/dxf/`. Plot the multi-page PDF `OUTPUT/PDF/<id>.pdf` **only after the user confirms**.
- A3 full bleed, `DWG To PDF.pc3`, colour (no CTB), main viewport 388 x 238 at (241,174). Scales: site 1/350-1/700, production 1/300-1/500 (largest that fits, 1/100-1/500), office/WWTP 1/200.

## Site plan
- Red double land boundary (template linetype), gate, guard room, roads with arrows and a label of where each leads, PLASTI roof (scale 6000 x S/650, 90°, colour 175), trees `uuk` and garden from the template, numbered facilities + schedule from the same data, location map + QR + north arrow.
- Land boundary from a park master plan if one is in INPUT/PDF: pick our building by address letter, floors, area; similarity fit on 4 corners (residual < 0.2 m); north from survey coordinates (UTM 48N). Park trace as grey ACI 8 context on SITE-CONTEXT. Key-plan box rejected by the user.
- KH_FACTORY_0821 01-SITE (2026-12-16): 1:350, road per markup with north link to National Road 4.

## Learning and drafting habits (user feedback)
- "Learn" passes: record findings as INFERRED, no verification questions.
- Sketch jobs: assume, don't ask; record INFERRED / DEFAULT in the model and QC report.
- Before drawing an element, measure how the reference DWGs/library draw it and copy that.
- Every user correction goes into house_style.json and the matching skill the same day.

## From FACTORY TEMPLATE.dwg (2026-12-21, SOURCE unless marked)
- Wall types: **W1** 200 brick + in-wall sliding window (3 lines), **W2** 200 + louvre panel (INFERRED), **W3** 200 + `$TCHSYS$WIN2D` 3600 window band. A sketch or the user names the type; W1 is the plain brick wall.
- Corner with steel column (Corn1): wall runs stop at the column; the second run is the first rotated 90 deg about it.
- Room doors: opening 200-250 from the wall/partition corner ("pin any room"); toilet room 2000 x 1250 clear, 100 walls.
- Steel column block `សសរដែក` (template) — use it for steel-column jobs instead of `steel`/`column1` when the template is the base.
- Doors: pick from Blocks.dwg `Exit Door - <Sliding One Side|Sliding Both Sides|Rolling|Swing> <A|B|C>` by the opening width (table in FACTORY_TEMPLATE.md). Gates: `Main Gate A/B/C`.
- Evacuation arrows: green `Arrow2` in aisles (LANG LANG); our yellow two-line paths stay the default when the user asks for routes.
- Production lines: yellow rectangle slightly outside each line; one bilingual tag per area (Khmer Limon, English smaller under it); small offices numbered 01, 02 … with the list outside the view.
- Production sheet scale 1:100 … 1:550; above that split into Part I / Part II (one layout each).

## User corrections on SAIER (21-12-2026) - copy the template, never re-invent
- **Copy, don't approximate:** W1, the sewing line, the dimension style and the emergency symbols are taken entity for entity
  / setting for setting from FACTORY TEMPLATE.dwg, then the plot is compared with the template before reporting.
- **W1 window:** 2000 opening; sash lines at wall centre +60 (-955..955), +30 (-955..955), 0 (-970..970); end frames
  (±1000,60)-(±955,60)-(±955,30)-(±970,30)-(±970,0)-(±1000,0); jamb lines across the wall at ±1000; all layer 0 ByLayer
  (no colour, no thickness). Wall outline 02-Wall lineweight 0.05 runs through the window; ANSI31 x1000 hatch layer 0 ByBlock,
  only on the solid pieces.
- **Sewing line = one dynamic Blocks.dwg `Linking line` per line with a head table (Shirt Table + Human facing it), stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied (Lis 22-12-2026; sketch: "using linking symbol"). Do not use the 'Sewing Line' blocks (they carry QC head boxes).** (Superseded the older 'Sewing4 copies' rule.)
- **Dimensions:** black, no thickness: layer 0, colour ByBlock, the template's 1-xxx dimstyle (dimasz 1.0). Never a red DIM layer.
- **Emergency symbols, arrows, columns:** layer 0 (hairline) at the template insert scales. Never on a layer with a lineweight.
- **Production-area text:** 1.5-2 x the view scale (2 x 400 = 800 at 1:400).
- **Title block:** English company name first, Khmer company name behind it (Limon); address in Khmer (Limon).
- **Latin letters inside Limon text** (អគារ A) must switch to an English font: Limon maps A/B to Khmer glyphs.
- **Site plan orientation:** north up (turn the plan so the map north arrow points up); text stays horizontal; location map and
  QR in the top-right corner.
