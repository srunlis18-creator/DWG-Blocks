# Prompt to paste into Claude Code

You are the lead software architect and CAD automation developer for this Factory CAD Automation project.

Read `CLAUDE.md` and every skill under `.claude/skills/` first. Then inspect the folder structure and the real input files. Do not start by generating a final drawing.

My inputs are:
- PDF drawings
- Hand sketch images / marked-up images
- An approved DWG/DWT template
- An approved DWG block library

My required drawing outputs:
A. Production building plan
- Read and identify X and Y gridlines and bay spacing.
- Support grid expressions such as `2@5m + 4@6m + 2@5m`.
- Draw gridlines and grid bubbles.
- Place concrete or steel columns. Defaults: concrete 300x300 mm; steel description 200x300x6x8 mm. Ask me to clarify the steel profile interpretation and column orientation before using it.
- Draw 200 mm production boundary walls span-by-span from column face to column face.
- Apply hatch and lineweights from the supplied CAD standard/template.
- Insert sliding, rolling/shutter, and normal doors from the block library; draw only if a suitable approved block does not exist.
- At every designated exit, place emergency light, emergency bell/alarm, and fire extinguisher symbols. Ask for exact positioning rules if the source does not show them.
- Draw excavation paths only from supplied / approved information.
- Draw office spaces with 100 mm walls and normal doors.
- Insert/draw production areas and equipment.
- Label production areas in Khmer and English.

B. Overall site plan
- Draw site boundary, main gate, sidewalk adjacent to boundary, and road.
- Place production building with zinc/metal-sheet roof representation inside the site boundary.
- Place and number security post, motorcycle parking, car parking, garden, warehouse, waste storage, canteen, accommodation, generator area, air compressor area, boiler area, chemical stock, infirmary, breastfeeding room, wastewater treatment plant, and toilets.
- Keep facility number tags and the notes/legend schedule synchronized.
- Include assembly point, access, and circulation only where supported by source or approved by me.

C. Office / canteen plans
- Reconstruct separate office and canteen floor plans when included in the source.
- Draw 100 mm partitions where specified, doors, stairs, toilets, furniture/equipment, dimensions, room names, emergency symbols, and legends based on the source / approved model.

D. Sheet production
- Copy layouts from the supplied template.
- Set up sheet size, viewport, scale, plot style, orientation, and title block.
- Publish PDF and produce a preview and QC report.

First task:
1. Audit the reference PDF `INPUT/PDF/Sein Together (Cambodia) Co.,ltd_R01.pdf` if it has been copied there. If not, tell me exactly where to place it.
2. Report the sheet-by-sheet contents and all legible dimensions / scales / labels.
3. Separate facts read from the PDF from estimates and unknowns.
4. Build `DATA/approval_register.json` with every unresolved item.
5. Build a geometry proposal JSON and a preview only after extracting the data.
6. Do not invent facility coordinates, missing dimensions, door sizes, emergency-symbol offsets, wall openings, grid labels, or Khmer translations.
7. After the audit, explain the implementation plan and ask for approval of unresolved items.

Then implement in stages:
Stage 1: PDF audit + grid extraction + approval register.
Stage 2: geometry model + DXF grid / columns / walls prototype.
Stage 3: door and emergency-symbol placement + production areas.
Stage 4: site plan facilities and numbered legend.
Stage 5: office / canteen plans.
Stage 6: AutoCAD native DWG automation, template/layout/plot, PDF publishing.
Stage 7: automated QC and regression tests.

Use small modules, typed functions, logging, tests, and clear error messages. Do not create one giant script. Before changing existing files, explain the intended change. Run tests after each stage.
