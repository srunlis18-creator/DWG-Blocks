---
name: sheet-review-rules-2026-12-15
description: User's review rules for production sheets - thin symbols, unweighted hatch, windows to outside face, pasted legend note at text-height/2 scale, no English notes, drawer ធួនធីដាវ
metadata:
  type: feedback
---
From the KH_FACTORY_0821 review (2026-12-15):
- Emergency/safety symbols must plot thin (0.00 mm), wall hatch has no line weight.
- Window sash aligns with the OUTSIDE face of the wall.
- Legend = the user's pasted note (asset `DATA/house_style/assets/safety_legend_note.dxf`), សម្គាល់ in Limon R1, in its own layout viewport at scale = text height / 2 (800 -> 1:400).
- No English NOTES block on sheets.
- Company name and address come from scanning the client document in INPUT/CLIENT.
- Drawn by (គូសដោយ) = ធួនធីដាវ.

**Why:** user corrections on the issued 1F/2F sheets.
**How to apply:** every house-style sheet build; see [[house-style-reference]] and [[copy-references-before-drafting]].

Later the same day (all APPROVED): grid lines on DEFPOINTS (never plotted) with entity colour light grey ACI 9 + DASHDOT so they are easy to see (CORRECTION: the user always wanted DEFPOINTS; moving the grid to a plotted GRID layer was wrong). Title company line = factory type + Khmer company name. No overlapping symbols; upper-floor stair symbols in a column on the outer wall. Land boundary from the park master plan (our building = the matching one). See [[one-file-per-project]].

Site sheet (2026-12-15, later):
- With a park master plan, the main viewport shows the whole park (1:2500 here), not just our plot.
- Copy the HK Meitai template for roads: arrow-headed road edges with "ឆ្ពោះទៅ..." labels. Copy it for the land line too: red double line, lw 0.30.
- Add a garden and trees.
- When the user's screenshot shows the target, match it exactly.
- Check new Limon Khmer spellings by rendering them with the LMNR1.TTF font.
