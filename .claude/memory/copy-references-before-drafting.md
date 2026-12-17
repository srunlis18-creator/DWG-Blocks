---
name: copy-references-before-drafting
description: "Before drawing any element (evac path, exit symbols, windows...), check how our reference DWGs and library blocks draw it and copy that"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 77dc7af7-170b-4478-949d-c06433a8fd8c
  modified: 2026-12-10T10:36:01.310Z
---

Before drafting any element, look up how our own reference drawings draw it and copy that convention. The references are Kniteracy / Sein / HK Meitai and the library DWGs (Name Production in Factory, Factory Block). Inventing a generic CAD symbol is wrong.

**Why:** On 2026-12-10 (IMG1787 sketch) I drew the evacuation route as a green dashed centreline, invented my own exit-symbol row, and placed windows without checking the library block's orientation. The user said: "Check evacuation path from dwg, it is a path with width and yellow… Check how the emergencies symbols placed at the door… the window how it is draw? Didn't I told you to learn?"

**How to apply:**
- Measure the element in the reference DWG first: layer, colour, true colour, lineweight, width and block offsets.
- Prefer the user's composite blocks. For example, `Full-set` in Factory Block is the exit set.
- Record what you find in `DATA/house_style/house_style.json` and in the skill [[house-style-reference]].
- Follow the [[learn-without-asking]] rule: no verify questions.
