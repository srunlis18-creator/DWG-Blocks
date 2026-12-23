# Lis's drafting flows (Instruction.pdf, 22-12-2026) — the order to draw in

## Production building
1. Draw total factory width and length.
2. Place all doors by door type (check the sketch shorthand: ⇒/← sliding, Ո swing, = both sides).
3. Draw offices and rooms, place their blocks.
4. Using column grid lines both ways, set each production area as a rectangle (reference boundary; may be deleted when done).
5. Evacuation route from door to door only. NO route drawn along the boundary wall — only running-direction arrows there.
6. Layout on page 2 at 1:100 … 1:550; if 1:550 does not fit, split into Part I / Part II pages. Leave space at bottom or right for the emergency note and office tags.
7. Place emergency symbols as the sketch shows.
8. Check each area's text / shorthand / Khmer word, place the matching template block. Each production line (sewing line, racks, anything) gets its own yellow rectangle offset slightly out. Leave space between lines for people to run; move overlapping symbols.
9. Tag each production line in the running space between lines: Khmer (Limon) with the English next to / under it, smaller. One note per production area, in its middle. Move arrows and text off symbols. Offices too small for a tag: number them 01, 02 … and list the numbers in a note outside the view.
10. Layout: add emergency note and production note; factory name and address from the ministry PDF.
11. Drawing check.

## Overall site plan
1 boundary from the Google map (measure segments) · 2 scan the map inside the boundary (roofs, trees, garden, buildings, entrance) · 3 road to the national road and any road on the far side · 4 sidewalk, trimmed at the entrance · 5 buildings from the sketch · 6 roof hatch on production buildings · 7 boiler, generator, air compressor, waste, accommodation, car/motorbike park, garden, trees · 8 tag everything · 9 layout with room for the map crop and QR · 10 tag list + view · 11 QR · 12 north compass; boundary drawn on the map crop.

## From sketches
1 grid lines both ways are the reference points · 2 combine all sketch pages on the grid.

Engine support: zone `"outline": False` (reference area only), per-line zones with their own tag, aisle `"lines": False` (arrows only), exit/room door `"sym_side": -1`.
- Zone `"item_rects": True` draws the flow-08 yellow rectangle round each item group (blocks within 600 mm are one group). Small offices: tag "01".."04" matching their row number in the production note.

## Lis 23-12-2026
- Core knowledge = only two DWGs: FACTORY TEMPLATE.dwg and Blocks.dwg. Use their symbols; never invent one when they have it.
  Evacuation arrow = the template's dynamic `arrow` (scale 0.948, points -Y), emergency light = dynamic `LE` (scale ~1786).
  Both are placed by AutoCAD (`place_dynamic.py --report <build_report>`; model `"dynamic_symbols": true`). Force the
  scale after -INSERT: with INSUNITS 0 a mm block is divided by 25.4.
- Draw a symbol only when neither DWG has one (meeting table, reception counter) — chairs `yiu8i` / `uikji` from the template.
- Hose reels only where the sketch draws them (model `"hose_reels": false`).
- No head table at the start of a sewing line.
- A main evacuation path runs from grid 1 to grid 7 (wall to wall).
- Small offices: number + note (template flow 09); keep desks clear of the exit symbols.
- Self-check before sending (Lis 23-12 "check the plan by yourself"): no tag on furniture, columns or another tag; tags off
  the column rows; rooms too small for words get the note number; evacuation passages (e.g. to an annex exit) kept clear
  of racks; trees clear of walls, gates and number tags; site labels inside the boundary.
