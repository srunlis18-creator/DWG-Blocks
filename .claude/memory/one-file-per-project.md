---
name: one-file-per-project
description: User wants all sheets (site, 1F, 2F) in ONE DWG and no new revision files; don't delete old files without asking
metadata:
  type: feedback
---
All sheets of a project go into one DWG as layouts (01-SITE, 02-1F, 03-2F) plus one multi-page PDF; never write _R01/_v2 style new files.

**Why:** 2026-12-15 the user said "Too many file make me confuse" and "All files 1F,2F, Overall plan together in one file".
**How to apply:** rebuild into OUTPUT/DWG/<id>.dwg via ENGINE/client_redraw/combine.py; ask before deleting older outputs (coordinator: no deletes without the user's OK). See [[sheet-review-rules-2026-12-15]].
