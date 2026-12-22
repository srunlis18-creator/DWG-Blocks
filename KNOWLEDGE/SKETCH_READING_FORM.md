# Sketch reading form

Fill this in from the sketch, page by page, BEFORE writing `model.json`. Save it as
`DATA/projects/<ID>/sketch_reading.json`. `ENGINE/new_factory/build.py` checks every build against it.

## How to read a page
1. **Direction first.** Find how the grid NUMBERS grow. They decide; a drawn axis arrow may contradict them. A page can be
   turned compared with page 1: turn it back before reading anything else.
2. **Outer grid = boundary wall.** Mark each room `inside` or `outside`. A room drawn beyond the outer grid line is outside.
3. **Crop.** Read each room, door and word from an enlarged crop, never from the whole page at once.
4. **Blocks.** Write the exact library name (`DATA/house_style/block_registry.json`). Note every count such as "x6".
5. **Unread words.** Put anything not readable in `unread`, with its place. Never guess it silently; it goes to Lis.
6. **New sketch replaces old.** Start a new form; do not carry rooms over from the earlier layout.

## Form
```json
{"buildings": {"A": {
  "pages":  [{"page": 1, "x_grows": "right", "y_grows": "down", "unread": ["word beside grid 16-18"]}],
  "rooms":  [{"page": 6, "en": "CAD office", "x": ["14", "15"], "side": "outside"},
             {"page": 5, "en": "Cutting", "x": ["14", "18"], "y": ["1", "7"], "side": "inside"}],
  "counts": [{"page": 3, "block": "Linking line", "count": 6}]
}}}
```
- The key `"A"` is the building's `id` in the model (its position `"0"`, `"1"` … when it has no `id`).
- `en` is the English label as it will be drawn. `x` / `y` are the grid lines around the room; leave out `y` for a room
  outside the grid.
- `counts` are totals for the whole building, not per page.

In `model.json`, give each building `annex_rects` (`[x0, y0, x1, y1]` in mm) for the annexes outside the grid, so symbols
inside an annex are accepted. `route_offset` changes the smallest distance from route edge to wall face (default 1000).

## What the check does (`ENGINE/qc/sketch_checks.py`)
| Check | Stops the build report |
|---|---|
| Every page has its direction | yes |
| Rooms are on the right side of the outer grid and between the right grid lines | yes |
| Block counts match the sketch (one sewing line = one block) | yes |
| Safety symbols are inside the walls | yes |
| Route edges keep the offset from the wall | yes |
| Route lines do not cross symbols or equipment | yes |
| Every safety symbol is explained in the legend | no, listed for Lis (the approved legend has no hose reel) |
| Equipment standing on a column | no, listed for Lis |
| Words that could not be read | no, listed for Lis |

It reads the DXF. Dynamic blocks are added afterwards by AutoCAD, so only their number is checked: look at their length and
direction on the plot. It does not replace the side-by-side look at each sketch page and the plot.
