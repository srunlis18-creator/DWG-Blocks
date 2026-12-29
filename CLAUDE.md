# CLAUDE.md — Factory / Production Building CAD Automation

## Mission
Build a reliable, repeatable CAD automation system that converts user-provided PDF drawings, hand sketches/images, DWG templates, and DWG block libraries into coordinated factory/site CAD drawings and printable sheets.

The primary deliverables are:
1. Overall site plan
2. Production building plan
3. Office / canteen / ancillary building plans where present
4. Native DWG (through AutoCAD automation), DXF intermediate, plotted PDF, preview images, and a QC report

## Operating principles
1. Inspect all input files before proposing geometry.
2. Preserve original input files; work on copies.
3. Extract geometry and text with confidence values and source references.
4. Do not silently guess. If a dimension, position, wall type, column type, door type, or room label is unclear, add it to `DATA/approval_register.json` and stop final issue until approved.
5. Use written dimensions as primary evidence. Use measured raster/vector geometry only as secondary evidence and state the calibration method.
6. Separate existing-drawing reconstruction from new design/layout generation.
7. Maintain units in millimetres internally unless the project explicitly specifies otherwise.
8. Keep geometry model independent from CAD output so the same approved model can generate DXF, DWG, PDF, and schedules.
9. Create reproducible scripts, logs, tests, and versioned outputs.
10. Never overwrite the user's template or block library.

## User-provided drafting defaults
- Concrete column default: 300 x 300 mm.
- Steel column default: 200 x 300 x 6 x 8 mm. Treat this as a section description requiring confirmation of orientation and profile interpretation; do not assume it is a standard catalogue section.
- Production external boundary wall: 200 mm thick, span-by-span from column face to column face.
- Office internal wall: 100 mm thick.
- Units: mm.
These are drafting defaults, not structural design approvals. Label every default in the model and QC report.

## Production building workflow
1. Identify X and Y gridlines and grid spacing from dimensions / PDF / sketch.
2. Parse expressions such as `2@5m + 4@6m + 2@5m` into cumulative grid coordinates.
3. Confirm total dimensions against dimension strings and detected geometry.
4. Draw gridlines, grid bubbles, and grid dimensions.
5. Place columns at approved grid intersections / approved locations:
   - concrete: default 300 x 300 mm unless overridden;
   - steel: default description 200 x 300 x 6 x 8 mm unless overridden and clarified.
6. Draw 200 mm production perimeter/boundary walls span-by-span between column faces. Resolve corners, openings, offsets, and wall returns without overlapping geometry.
7. Apply approved hatch pattern, layer, colour, and lineweight from template/standards.
8. Place approved sliding, rolling/shutter, and normal door blocks or draw symbols where the library lacks a suitable block.
9. For each designated exit door, place the emergency light, emergency bell/alarm, and fire extinguisher symbols according to the approved safety-symbol layout. Do not assume the exact offset or mounting height if not supplied.
10. Draw excavation paths only from approved routes / source information. Label unconfirmed paths for approval.
11. Draw office rooms with 100 mm walls and approved normal door blocks.
12. Insert / draw production equipment, work areas, warehouses, and production-zone boundaries.
13. Annotate every production area in Khmer and English. Use approved Khmer terminology and a verified Khmer-capable font.
14. Create dimensions, room labels, equipment labels, symbols, and legend.

## Overall site plan workflow
1. Extract / confirm site boundary and orientation.
2. Draw boundary, main gate, adjacent sidewalk, and road.
3. Place the production building within the boundary using approved coordinates / setbacks.
4. Show roof zinc / metal-sheet roof representation in the site plan using an approved hatch or roof-line convention.
5. Place and number facilities only where locations are supplied or approved:
   - security post
   - motorcycle parking
   - car parking
   - garden / landscape
   - warehouse
   - waste storage
   - canteen
   - accommodation
   - generator area
   - air compressor area
   - boiler area
   - chemical stock / chemical storage
   - infirmary
   - breastfeeding room
   - wastewater treatment plant
   - toilets
6. Create a numbered facility schedule / note legend and keep all number tags synchronized with the schedule.
7. Include emergency assembly point and site circulation / access where supported by the source or approved by the user.
8. Do not place a facility by aesthetic guess. If no coordinates or layout evidence exist, create a proposed-layout option and request approval before issue.

## Sheet / plotting workflow
- Create or copy layouts from the supplied template.
- Preserve title block, border, logo, and approved notes where possible.
- Set paper size, plot area, plot scale, orientation, CTB/STB, plot style, and viewport scale from the supplied sheet standard.
- Reference PDF sheet sizes/scales are not automatically project defaults. Read them from each input sheet and confirm if unclear.
- Create named layouts and consistent sheet numbers/titles.
- Plot to PDF and generate a preview.
- Check that all drawing content is inside the printable area and text is readable.

## CAD architecture
- Python + ezdxf: geometry model / DXF creation and inspection.
- PyMuPDF / pdfplumber: PDF text, vector and page extraction.
- OpenCV / OCR: raster and sketch interpretation.
- AutoCAD .NET API (C#) or supported AutoCAD automation: native DWG, template/layout/plot control, block insertion and final save.
- Use AutoCAD conversion/export for DWG/DXF interoperability. Never treat ezdxf as a native DWG writer.
- Keep AutoCAD-specific code in `AUTOCAD/`; keep CAD-neutral geometry and data extraction in `ENGINE/`.

## Required approval gates
### Gate A — Input audit
List every input file, page count, sheet size, scale, unit clues, and extraction limitations.

### Gate B — Geometry proposal
Produce a structured model and a visual preview. List every dimension and location with source, confidence, and status.

### Gate C — User approval
Get explicit approval for unresolved dimensions, facility positions, column type, door types/sizes, wall openings, Khmer names, and plotting setup.

### Gate D — CAD generation
Generate CAD only from the approved model.

### Gate E — QC and issue
Run geometry, annotation, layer, block, dimension, layout, and plot checks. Provide a QC report and mark unresolved issues prominently.

## Output status labels
- SOURCE: directly extracted from source file.
- APPROVED: explicitly confirmed by user.
- DEFAULT: supplied project default; requires review.
- INFERRED: algorithmically estimated; must not be treated as approved.
- UNRESOLVED: insufficient evidence; blocks final issue.

## Definition of done
A task is not complete until the generated files exist, open successfully in the target AutoCAD version, match the approved model, plot correctly, and have a QC report. Never state that a DWG exists unless the file was created and verified.

---

## House style and latest rules (synced from the work PC, 2026-12-16)
Where the rules below differ from the defaults above, **these win** (they are the user's later decisions).
**Newest rules: `KNOWLEDGE/LIS_STANDING_RULES.md` (to 28-12-2026). Read it before every drawing; it wins over everything here.**
Full detail: `KNOWLEDGE/README.md`, the skills in `.claude/skills/`, and `DATA/house_style/house_style.json` (read it before drawing).

- **References:** Sein = style master; Kniteracy R04 = complete 4-sheet set; `INPUT/TEMPLATE/HK MEITAI_dwg.dwg` = boundary-wall + hatch and site template; `INPUT/BLOCKS` Name Production in Factory (base drawing) + Factory Block (`Full-set`). When "template" is mentioned, look in `INPUT/TEMPLATE` first. Use the newest PDF in `INPUT/PDF` (check mtime).
- **HS-04 full redraw**; client PDF only as `Z-CLIENT-PDF` underlay, removed before issue. **HS-01** boundary 200 (`02-Wall`), inside 100 (`01-Wall`).
- **Walls:** one piece + one ANSI31 x1000 hatch per span on `1.wall`, stopping at column faces, hatch lineweight 0. **C1** = 300x300 (scale 1).
- **Grid:** DEFPOINTS, ACI 9, DASHDOT, ltscale 300. Never a plotted GRID layer.
- **Windows** flush with the outside wall face. **Exits:** `Full-set`; symbols hairline (lw 0), never overlapping; upper-floor stair exits: Exit at stair, the rest in one column on the nearest outer wall.
- **Evacuation:** two yellow F8D731 edge lines (ACI 40, lw 0.13), arrows to the nearest exit.
- **Labels:** Khmer Limon S1 L + English Times New Roman in one MTEXT on `EVAC 1`; tag height = scale x 1.5.
- **Title block:** Khmer company line (factory type + name) and address from the client registration form; measured by and drawn by **ធួនធីដាវ** (no space, `FYnFIdav`); title centred. Legend = the user's pasted note, own viewport at text height / 2; no English NOTES.
- **Files:** ONE DWG per project with layouts `01-SITE`, `02-1F`, `03-2F`; no `_R01`/`_v2`. **DWG only**; DXF scratch in `OUTPUT/WORK/dxf/`; plot the PDF **only after the user confirms**.
- **Site plan:** roads with arrows and where-to labels, template land-boundary linetype, trees/garden from the template, PLASTI roof, numbered facilities; land boundary fitted from the park master plan when there is one.
- **Working habits:** "learn" passes record INFERRED findings without verification questions; sketch jobs assume and record INFERRED; measure how the references draw an element before drawing it; write every user correction into house_style.json and the matching skill the same day.
- **accoreconsole:** call from Python subprocess (MSYS mangles `/i` `/s`), CRLF script ending `_.QUIT _Y`.
- **Not in this repo:** `INPUT/`, `OUTPUT/`, `DATA/projects/` (client drawings and job data stay on the work PC).
