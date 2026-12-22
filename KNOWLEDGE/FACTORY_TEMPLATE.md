# FACTORY TEMPLATE.dwg — what the user's template teaches (scanned 2026-12-21)

Source: `INPUT/BLOCKS/FACTORY TEMPLATE.dwg` (AC1032, 58 880 model-space entities, saved 2026-12-21).
Companion libraries in the same folder: `Blocks.dwg` (named, dynamic equipment / door / gate blocks), `Pallet Rack.dwg`
(dynamic `Pallet Rack` + `Pallet Rack Elevation`), and the two install scripts `Add compressors and boilers.scr`,
`Update machines.scr` (AutoLISP that writes block definitions into Blocks.dwg; they refuse to run on any other drawing).
Scanned read-only: copies converted with accoreconsole DXFOUT, never the originals.

Status: panel texts and measured sizes = SOURCE. Meanings of symbols / block roles not written in the drawing = INFERRED.

## Model-space map (all in mm; header says INSUNITS 6 but geometry and text heights are mm)
| Panel | Model area (m) | What it holds |
|---|---|---|
| Knowledge | x -2..26, y 29..46 | wall types W1/W2/W3, toilet row, dormitory room example, sketch-symbol key |
| How to draw and place (skills) | x 12..39, y 2..25 | Corn1 (corner with steel column), office wall, toilet — worked details with dims and leaders |
| Blocks | x 38..100, y -5..42 | equipment blocks with labels (same set as Blocks.dwg left panel) + "NEW BLOCK ARRAY TO THE RIGHT" column |
| Area names | x -100..-35, y -15..40 | Khmer + English production-area tag list (Limon S1 + English, EVAC 1, h 500) |
| Flows — Production building | x 120..175, y -58..30 | 11 numbered steps (below) |
| Flows — Overall layout plan | x 180..260, y -32..25 | 12 numbered steps (below) |
| References | x 325..470, y 180..330 | finished knitting factory plan (washing, boiler, WWTP, offices) |
| LANG LANG FASHION | x 325..800, y -345..120 | worked example: site plan + facility schedule + location map, two production plans |

## Flow A — Production building (SOURCE, the user's own order)
1. Draw total factory width and length (outline + grid; spans from the sketch).
2. Place all doors corresponding to door type — read the sketch's shortcut word for each door.
3. Draw all offices and rooms and place their blocks (toilets, furniture).
4. Using column lines in both directions as reference, cut the floor into rectangular production areas.
   The area boundaries are construction only — delete them when the drawing is finished.
5. Evacuation routes from door to door (main aisle to every Exit). Do NOT draw a route along the
   boundary wall; arrows only show the running direction there. (Lis 22-12-2026: a route beside the wall is fine when its
   edge is at least 1 m inside it.)
6. Layout page 2: fit the production plan at 1:100 … 1:550 max. If 1:550 still does not fit, split into
   Part I / Part II (page 2 + page 3, each "zoom to fit front area", break line at the cut). Drag the view to
   leave room at the bottom or right for the emergency note and office tags.
7. Place all emergency symbols following the sketch (sketch shorthand key below).
8. Read each production area's text / shortcut / Khmer word and place the matching symbol block from the
   template. Each production line (sewing line, rack …) gets a yellow rectangle offset slightly outside it.
   Adjust so blocks fit the area; leave running space between lines (no evacuation route drawn inside);
   move any overlapping symbol.
9. Tag every production line with its technical word: Khmer (Limon) and English under/next to it,
   English smaller. One note per production area, in its middle; move arrows away from text and text away
   from symbols. Office rooms too small for a tag get a number 01, 02 … with the list kept outside the view.
10. Layout: add the emergency note and production note; set factory name and address from the ministry PDF.
11. Perform the drawing check.

## Flow B — Overall layout (site) plan (SOURCE)
1. Draw the land boundary from the Google-map image; measure each segment with the map's measuring tool.
2. Inside the boundary, read the map for roofs, trees, garden, buildings, main entrance.
3. Draw the road that links to the national road, and the road on the other side of the land if any.
4. Draw the sidewalk and trim it at the entrance.
5. Place the factory buildings inside the boundary following the sketch.
6. Roof hatch on the production building(s) (PLASTI-type sheet hatch, blue).
7. Draw / place other items: boiler, generator, air compressor, waste storage, accommodation, car park,
   motorcycle park, garden, trees.
8. Tag the factory buildings (01, 02 …) and every other item (numbered circle).
9. Layout view for the whole site; keep space for the Google-image crop and the location QR code.
10. Write the facility schedule (all tags) and give it its own view.
11. Generate the QR code (Google-maps link) and place it ("Scan for location").
12. North compass, and the location crop with the requested area (ទីតាំងស្នើសុំ, red rotated box) on it.

## Knowledge panel (measured)
- **W1** = 200 mm brick wall (02-Wall outline + ANSI31 hatch scale 1000) with a sliding window drawn in the
  wall: three lines along the wall (2 sashes, ~1910 long each half) between 45x60 jamb stubs. The "normal" wall.
- **W2** = 200 wall with a 400-deep louvre / vent panel: wipeout + yellow (ACI 55) 45° slats, 3 943 long. INFERRED: ventilation louvre.
- **W3** = 200 wall with `$TCHSYS$WIN2D` window, 3 600 x 200, colour 175 (dark band on plots, as on LANG LANG).
- Toilet stalls: 1200 x 2000 cubicles, 100 partitions, door swing outward; `inodoro` WC block.
- Dormitory example: spans dimensioned "Span", 200 boundary wall, beds + wardrobe block.
- Sketch-symbol key (sketch mark = block): small rectangle = `Alarm` (hand bell); circle = fire extinguisher
  (`A$C41437C33`); concentric circles = hose reel `kkuk`; + = first aid `sign 13` (green); triangle =
  `A$C30A24CF6` (triangle with a bolt on EVAC 1) = electrical symbol, NOT the emergency light; emergency light = orange twin lamp (*U385 / legend *U1).

## Skills panel (measured)
- **Corn1, corner with steel column**: the two 200 wall runs stop at the column; each run is dimensioned "Span";
  the second run is the first one **rotated** 90° about the column (leader "Rotate").
- **Office wall**: 100 mm inner walls butt into the 200 boundary wall; door openings 250 from the partition
  (dimensioned 250 | 250 on both sides of a partition between two doors).
- **Toilet**: 2000 x 1250 clear room, 100 walls, door 200 from the corner ("Door placement — pin any room":
  same rule for every room door).

## Blocks (library names to use)
Template-only symbols: steel column `សសរដែក` (Khmer "steel column", 300 x 400 bbox incl. ticks, scale 1),
older `column1`; evacuation arrow `Arrow2` (393 x 1274, layers PLUMA01/PISOS, green); `Exit` sign (x1.914);
`Alarm` (x0.535); `kkuk` hose reel (x0.38); `sign 13` first aid; `Human` worker; `Knitting Machine`; `Sewing4`;
`inodoro`; `hom` assembly point; `uuk` tree; `120` and `aWW`/`Awww` arrays.

Blocks.dwg (dynamic where marked *):
- Production: Sewing Line*, Sewing line 2*, Sewing line 3, Sewing line 3 - Array*, Sewing line 4*, Linking line*,
  Yarn rewinding*, Ironing*, Ironing line 2*, Ironing line 4, Iron 3*, QC line*, Packaging*, Needle scan,
  Knitting Machine, Fabric laying table, Sewing Plastic bag, Thread trimming*, Fabric racks*, Movable basket*,
  Label sewing*, Label sewing 2*, Finish goods*, Lockstitch sewing*, Lamp inspection 1*, Lamp inspection 2*,
  Mending*, Cutting Table - Auto CNC*, Auto Printing Machine - Oval*, Flash Dryer, Curing Machine - Conveyor Dryer,
  Shirt Basket*, Accessories Rack*, Shirt Table*, Pallet Rack* (also Pallet Rack.dwg).
- Utilities: Air Compressor A - Skid Station (2400x1200), Air Compressor B - Separate Units, Boiler A - Solid Fuel
  (7485x3440), Boiler B - Gas or Oil (4800x2100).
- Exit doors (label: type, W x H, Khmer):
  | Block | Opening W x H |
  |---|---|
  | Exit Door - Sliding One Side A / B / C* | 3000x3000 / 4000x4000 / 5000x4500 |
  | Exit Door - Sliding Both Sides A / B / C | 4000x4000 / 5000x4500 / 6000x4500 |
  | Exit Door - Rolling A / B (bollards) / C (with 1000 exit door) | 3000x3000 / 4000x4500 / 4000x4000 |
  | Exit Door - Swing A single / B double / C double + side glass | 1200x2100 / 1800x2100 / 3000x2400 |
- Gates: Main Gate A - Cantilever Sliding (22400 long), Main Gate B - Double Swing, Main Gate C - Retractable Guard House.
- Text styles in the library: LABEL_EN (arial.ttf) and LABEL_KH (Limon S1.ttf); Khmer label h 640 over English h 400.

## LANG LANG FASHION worked example (measured)
- Production plan: 18 bays x 7500 = 135 000 by 8 bays x 6500 = 52 000; chained bay dims + overall below the plan.
- Steel columns `សសរដែក` at every grid point; W3-type windows as dark bands in the long walls; Exit signs outside
  every exit, 2-3 per long side, 1 per end; symbol clusters (alarm, extinguisher pair, first aid, light) at each exit
  and along the walls about every second bay.
- Green `Arrow2` arrows in every aisle pointing to the nearest exit; production areas outlined in thin yellow.
- Offices / QC rooms / infirmary in a strip along one short end (100 walls), stairs at both ends, a separate office
  building beside it. Labels Khmer over English, h 750 / 650; white-on-black labels where they sit on equipment.
- Site plan: buildings 01, 02 with blue PLASTI roof hatch, access road with arrow heads at both ends
  ("ឆ្ពោះទៅផ្លូវជាតិលេខ3"), entrance ច្រកចូល Enter/exit with red marker, location map titled ប្លង់បង្ហាញទីតាំង with
  the requested plot (ទីតាំងស្នើសុំ) as a red rotated box, north arrow "N", "Scan for location" QR, and the facility
  schedule សម្គាល់: 1 Security post, 2 Generator room, 3 Dormitory, 4 Worker canteen, 5 Motor parking,
  6 Domestic waste, 7 Car parking, 8 Hazardous waste, 9 Non-hazardous waste, 10 Main electrical room,
  11 Air compressor, 12 Firewood stock, 13 EDC, + Assembly area (no number). Text h 1200-1300 (site at ~1:800).

## Layers in the template
`02-Wall` (lw 0.13, boundary 200 outlines), `01-Wall` (lw 0.05, 100 walls / columns), `00` (wall hatch),
`COLUMN` (ACI 9), `EVAC 1` (labels + symbols), `EVAC 5`, `PLUMA01`/`PISOS` (arrow), `WINDOW` (4), `DIM` (1),
`CEN` (CENTER), `DEFPOINTS`. Dimstyles `1-200 … 1-500` (txt 1.5, oblique ticks) and `1-300_Arrow`.
Layouts in the template are empty Letter stubs: sheets come from our A3 title block (Sein/Kniteracy), not from here.

## Drawing a new factory with these flows (first used for SAIER, 2026-12-21)

`ENGINE/new_factory/build.py --model DATA/projects/<ID>/model.json` follows Flow A for every building and Flow B for the site,
in one DWG with layouts `01-SITE`, `02-BLDG-A`, `03-BLDG-B` copied from the template layout '2':

1. Grid from `"21@6000"` style strings, steel column `សសរដែក` at every grid point (user's choice for SAIER: steel in both buildings).
2. W1 brick wall 200 span by span between column faces; a door from Blocks.dwg where the model puts one, otherwise a W1 in-wall
   sliding window (3 lines + jambs). Door block base = outside face, local +Y into the building.
3. Offices with 100 walls (stopped at column faces) and Swing A doors; annexes in 200 brick without columns.
4. Production zones in yellow, equipment by library block name (Blocks.dwg sizes), bilingual tag per zone (Khmer Limon first).
5. Aisles = two yellow edge lines + Arrow2 every 6 m pointing to the nearest exit along the aisle.
6. Exit set at every exit door: Exit sign outside; alarm, extinguisher, first aid, emergency light along the inner face; hose reel on
   the other side. Extra alarm + extinguisher every ~2 bays on long walls.
7. Site at +300 m: double red land line, roads / sidewalk trimmed at the gate, PLASTI roof hatch (colour 175), numbered
   facilities + schedule in the left viewport, location map image + QR of the map link, north arrow from the map.
8. Legend viewport = the user's safety note; left viewport = production-area note (building) or schedule (site).
9. Every position not from a source goes into `assumptions` and the QC report as INFERRED.
The project model itself stays in `DATA/projects/` (client data, not in this repo).
