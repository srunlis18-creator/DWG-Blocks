---
name: dwg-template-block-auditor
description: >
  Inspect DWG/DWT templates, layers, blocks, text styles, dimension styles, layouts, plot settings, and reusable symbols.
---

# DWG Template and Block Auditor

Use AutoCAD or a compatible verified converter/API to inspect DWG/DWT files. Do not pretend ezdxf can read native DWG directly. Inventory layers, colours, lineweights, linetypes, text styles, dimension styles, blocks, attributes, layouts, title blocks, plot configurations, and fonts. Produce a block catalogue with preview, insertion units, base point, attributes, and intended use. Never modify the source library; use copies or references.

## How the 2026-12-21 template scan was done
- Copy, then `ENGINE.house_style.dwg_convert.dwg_to_dxf` with `ACCORE_EXE` pointing at the local AutoCAD (2022 on DESKTOP-15JL8QA).
- Inventory: header, layers, styles, dimstyles, model-space counts by layer/type, INSERT counts; texts with positions (in metres) to find panels; resolve `*U` dynamic names via `AcDbBlockRepBTag`.
- Render panels region by region (background job) and read them; record results in `KNOWLEDGE/FACTORY_TEMPLATE.md` and `house_style.json.factory_template`.
