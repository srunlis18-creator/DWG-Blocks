---
name: dwg-only-pdf-on-confirm
description: User wants no DXF outputs and no PDF plots until they confirm the drawing is done; work in the DWG only
metadata:
  type: feedback
---
Don't produce DXF files as outputs; work in the project DWG only. Plot to PDF only when the user confirms the work is done.

**Why:** 2026-12-15 the user said "No need to produce dxf file, no need to print to PDF. Only print to PDF when the work is done and confirm".
**How to apply:** ezdxf intermediates go to OUTPUT/WORK/dxf; convert with dxf_to_dwg_plot.py --no-plot; check work with scratch previews; ask before plotting. Related: [[one-file-per-project]].
