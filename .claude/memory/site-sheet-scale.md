---
name: site-sheet-scale
description: "Site sheet (01-SITE) main viewport shows our plot at a close scale (1:350 on KH_FACTORY_0821), not the whole park"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9b7e6595-ea65-4996-ac1a-345a576c3061
  modified: 2026-12-16T07:32:02.863Z
---

On 2026-12-16 the user asked to rewind the 01-SITE viewport from the whole-park 1:2500 view back to a closer scale so our factory reads bigger. KH_FACTORY_0821 is now 1:350, locked, title block 1/350; site.json sheet.fit = "plot".

**Why:** at 1:2500 the factory was too small on the A3 sheet; the park context lives in the location map instead.
**How to apply:** fit the main viewport to our plot plus road (largest standard scale that fits). Anything sized "at view scale" (road/entrance labels, facility bubbles, garden hatch) must be sized for that scale too. When changing an existing DWG, edit it in place with an accoreconsole script (unlock viewport, ZOOM C, relock, entmod the scale MTEXT) so the user's own edits survive. Related: [[one-file-per-project]], [[sheet-review-rules-2026-12-15]].

2026-12-16 later: user asked for slightly bigger site text (labels now 2.2 mm, legend 2.5 mm paper), a narrower park road (8 m drawn), and a road linking north out of the sheet with an HK Meitai open arrow + note ឆ្ពោះទៅផ្លូវជាតិលេខ ៤ (Limon "eq<aHeTApøÚvCatielx 4"). Model-space entmake from accoreconsole needs TILEMODE 1 first, or entities land in paper space; restore CTAB afterwards. Scripts outside trusted paths can't (load) a .lsp — inline the forms in the .scr.
