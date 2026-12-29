---
name: emergency-and-fire-symbols
description: >
  Place emergency lights, alarms/bells, extinguishers, first aid, assembly and evacuation symbols.
---

# Emergency and Fire Symbols

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Existing blocks only, never created, redrawn or exploded; the arrow stays the dynamic `arrow` block, in the legend too. OO and circle-with-ring on Lis's sketches = extinguisher. Check every symbol against the source blocks before delivering.

Read symbol definitions from the approved block library and the drawing legend. At each designated exit, place emergency light, emergency bell/alarm, and fire extinguisher as requested by the user. Place other symbols only where shown or approved. Never determine regulatory spacing, mounting height, travel distance, or code compliance by guess. Flag missing fire-safety design criteria for qualified review.

## House exit set (learned 2026-12-10)
At every exit use the user's `Full-set` arrangement (Factory Block.dwg):
- One jamb outward: alarm, extinguisher, electrical switch.
- Other jamb: emergency light, first aid.
- Outside: Exit sign and hose reel.

Symbols are upright and tight to the inner wall face. Offsets are in `DATA/house_style/house_style.json` under `safety_symbols.exit_full_set`.

Evacuation paths are two yellow edge lines (ACI 40, true colour F8D731, lw 0.13) with arrows between them, and no dashed line. See `.claude/skills/sketch-to-factory-drawing/SKILL.md`.

## User rules 2026-12-15 (APPROVED)
- Symbols plot hairline: layer EVAC 1 and every layer inside the symbol blocks at lineweight 0 (`Builder.thin_symbol_layers`).
- No overlaps: fire cabinets / boxes already drawn and fire lines that cross the wall strip are obstacles. Each exit-set symbol slides along the wall, away from the door, until it is clear (`Builder._strip_obstacles` + interval fit in `emergency_sets`). The outside hose reel keeps 150 mm clear of the Exit sign.
- Upper-floor stair exits: Exit sign at the stair opening. Alarm, light, first aid, extinguisher and switch go in one column on the nearest outer wall, starting just past the stair front (`ShellBuilder._stair_wall_frame`). If the escape-route approach runs over the column (sloped walls), move the approach sideways inside the stair width.
- Check after plotting: zoom each exit at 300-600 dpi; no symbol may touch another symbol, a fire line, the Exit-sign frame or a yellow route edge.

## Sketch shorthand (FACTORY TEMPLATE Knowledge panel, 2026-12-21)
Small rectangle = `Alarm`; circle = extinguisher (`A$C41437C33`); concentric circles = hose reel `kkuk` in the template key, but extinguisher on Lis's sketches (28-12-2026); + = first aid `sign 13`; orange twin lamp = emergency light (the existing dynamic `LE`; set `"dynamic_symbols": true`, never the engine-made `EMERGENCY LIGHT`); the yellow triangle with a bolt `A$C30A24CF6` is the electrical symbol, never the emergency light. Place symbols where the sketch marks them (Flow A step 7); LANG LANG also puts a cluster at each exit and along the walls about every second bay, Exit signs outside. Aisle arrows: green `Arrow2` toward the nearest exit; no route along the boundary wall.

## User corrections 21-12-2026 (SAIER)
Copy W1, the 1-xxx dimstyle and the emergency symbols exactly from FACTORY TEMPLATE.dwg (layer 0, no colour/thickness, template scales) and compare the plot with the template before reporting. Dimensions black and thin; area text 1.5-2 x scale; English company name then Khmer; address in Khmer; Latin letters in Limon text in an English font; site plan north up with map + QR top right. Details: KNOWLEDGE/HOUSE_STYLE_AND_RULES.md.

## Lis's drafting flows
Follow KNOWLEDGE/LIS_DRAFTING_FLOWS.md step by step (Instruction.pdf 22-12-2026). Key: no evacuation route along the boundary wall (arrows only); one yellow rectangle + Khmer/English tag per production line; one note per area; number small offices 01, 02 with a note outside the view.
