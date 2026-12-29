---
name: sketch-to-factory-drawing
description: Turn a hand sketch (INPUT/SKETCH) of a production building into our house-style production plan - DXF model, native DWG and A3 PDF via AutoCAD - using the user's library blocks (Name Production in Factory, Factory Block). Use when the user uploads a sketch and asks for a factory / production drawing.
---

# Sketch -> factory production drawing

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Existing emergency blocks only. Count the bays both ways. Steel-column buildings: boundary wall outside the columns. Follow Lis's red evacuation lines exactly. Revise the existing DWG in place.

The user's standing instruction (2026-12-10): assume what is unknown, do not ask for confirmation,
record every assumption as INFERRED / DEFAULT in the model and the QC report, and save new knowledge here
and in `DATA/house_style/house_style.json`.

## Pipeline (reproducible)
1. Read the sketch and write `DATA/projects/<id>/model.json`: grid spacings and names, columns, exits,
   offices, warehouse, production lines, evacuation segments (with widths), sheet settings. Look at
   `DATA/projects/IMG1787/model.json` as the template.
2. Build the DXF: `.venv/Scripts/python.exe -m ENGINE.factory_from_sketch.build --model DATA/projects/<id>/model.json`.
   This writes `OUTPUT/DXF/<id>_production.dxf` plus `_build_report.json`, with counts and the scale.
3. Run DWG + PDF + PNG through AutoCAD: `.venv/Scripts/python.exe AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/DXF/<id>_production.dxf --layout 2 --name <id>_production`.
4. Check the AutoCAD PDF, not the ezdxf preview. Crop it with PyMuPDF at 400–900 dpi around exits, windows and notes.
5. Write `OUTPUT/QC/<id>_QC_REPORT.md`.

## User rules (APPROVED)
- **Grid:** draw it from the dimensions, then put lines, bubbles and labels on layer **DEFPOINTS** (not plotted), entity colour light grey ACI 9, lines DASHDOT (user rule, reconfirmed 2026-12-15).
- **Walls:**
  - Boundary walls are 200 thick, with a **window** in every bay that has no door.
  - Office walls are 100 thick.
  - Hatch is ANSI31 imperial, at scale 3.333 × S for 200 walls and 2.333 × S for 100 walls.
- **Doors:** every exit uses a **Rolling door** (library block, 3440 wide). Internal warehouse doors are rolling doors too.
- **Exits:** each exit gets a full emergency set (see the Full-set section). An Exit sign goes outside.
- **Evacuation:**
  - Paths link every exit and are drawn as **yellow paths with width**, with arrows pointing to the nearest exit.
  - The network is split at intersections and solved with Dijkstra; there must be 0 unreachable nodes.
- **Production lines:** each line is replaced by the house block (`Sewing line`, 23818 × 2600).
- **Tags:**
  - Every production area and office is tagged with a tag from "Name Production in Factory".
  - Khmer is Limon S1 L, English is Times New Roman, both in one MTEXT on EVAC 1.
- **Layout and text height:**
  - Skip the overall plan for now and use layout **2** only.
  - The viewport is zoomed to the building, at a scale from 1/100 to 1/500 (largest that fits).
  - **Tag text height = scale × 1.5**, e.g. 1:400 → 600. Use dimstyle `1-<scale>`.
- **Dimensions:** grid chain and overall dimensions, on X and Y.

## House conventions learned (SOURCE unless marked)
### Evacuation path
- Two edge lines at ±width/2. Properties: layer 0, ACI 40, true colour 0xF8D731, lineweight 0.13 (Kniteracy DWG).
- There is **no** dashed centre line.
- Width: main aisles 2000 (Kniteracy); secondary aisles 1200 (INFERRED).
- The lines are clipped to the inside of the building, open at the exit door (HK Meitai) and merged at junctions.
- Lines are cut at internal partitions. `geometry.corridor_rects` / `corridor_outline` do this.
- Arrows (library `arrow`, which points along local −Y, so rotation = angle + 90) sit every 6000 on the centre line.

### Production zones
- Rounded outlines in the same yellow, one per line or rack group, kept off the paths.
- A path edge and a zone edge may coincide, as in Kniteracy.

### Full-set at an exit (user block `Full-set`, Factory Block.dwg)
- One jamb, going outward: alarm, then extinguisher, then electrical switch.
- Other jamb: emergency light, then first aid.
- Outside: Exit sign (parallel to the wall, readable) and fire hose reel.
- Symbols sit upright, tight to the inner wall face (wall/2 + 50), with the longer side toward the building middle.
- The real-size offsets are stored in `house_style.json → safety_symbols.exit_full_set.children`.

### Window
- Use the library `window` block (1500 sliding). Its frame is in the local −Y half.
- **rotation = angle(inward normal) + 90**, so the frame is on the inner side on every wall.
- No reference DWG inserts windows, so this orientation is INFERRED.

### Base drawing
- Start from a copy of `OUTPUT/WORK/dwg2dxf/Name_Production_in_Factory.dxf`, which holds the blocks, tags, dimstyles and layout 2 with the SHEET title block.
- Clear model space and delete the other layouts.
- Notes go in paper space inside the left legend frame. Find that frame as the closed LWPOLYLINE with x < 100 and height 20–45 mm; the template's viewport there does not match the frame.

## Pitfalls
- **Fixed-length extension lines:** ezdxf renders DIMFXLON=1 extension lines as huge lines. Override with `dimfxlon=0` and `dimexo = gap/S − fxl`.
- **Hatch definition:** MEASUREMENT=0 drawings need the imperial ANSI31 definition `[[45,(0,0),(-0.0884,0.0884),[]]]`.
- **accoreconsole:**
  - Use absolute paths, a CRLF script, stdin=DEVNULL, and call it from Python subprocess (MSYS mangles `/i` and `/s`).
  - It opens the DXF directly.
  - `-PLOT` sequence: see `AUTOCAD/dxf_to_dwg_plot.py`.
- **Previews:**
  - The ezdxf `draw_layout` preview hides layer-colour-7 entities.
  - Blocks with far base points need centred insertion: `geometry.centred_insert`.
- **Reading the Kniteracy DXF:** it is 115 MB, so run probes in the background.

## Lis's sketch rules (22-12-2026)
Numbers along x/y are grid lines; the outer grid is the boundary wall and rooms beyond it are an annex outside the building. Sewing lines: one dynamic Blocks.dwg `Linking line` per line with a head table (Shirt Table + Human facing it), stretched by "Line Length" (AUTOCAD/place_dynamic.py), never copied (Lis 22-12-2026; sketch: "using linking symbol"). Do not use the 'Sewing Line' blocks (they carry QC head boxes). Head-table person faces the table. Label sewing against the wall; walkway/evacuation route between label sewing and sewing lines; routes offset inside the wall. Compare each sketch page with the plot before reporting. Details: KNOWLEDGE/LESSONS_AND_PITFALLS.md.

## Lis's drafting flows
Follow KNOWLEDGE/LIS_DRAFTING_FLOWS.md step by step (Instruction.pdf 22-12-2026). Key: no evacuation route along the boundary wall (arrows only); one yellow rectangle + Khmer/English tag per production line; one note per area; number small offices 01, 02 with a note outside the view.
