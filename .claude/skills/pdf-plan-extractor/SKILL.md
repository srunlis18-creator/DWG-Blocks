---
name: pdf-plan-extractor
description: >
  Extract sheet structure, dimensions, labels, vector geometry, scale clues, and drawing notes from PDF plans.
---

# PDF Plan Extractor

Inspect every page. Extract page size, orientation, text, vector paths, dimensions, title-block fields, scale labels, grid labels, room names, symbols, and legend entries. Use PyMuPDF/pdfplumber first; use rasterization and OCR when text/vector extraction is incomplete.

For each extracted value record: value, unit, page, bounding box, method, confidence, and status (SOURCE / INFERRED / UNRESOLVED). Compare dimension strings with measured geometry. Never derive a final scale from page appearance alone if a written scale or known dimension exists.

Output: `DATA/pdf_audit.json`, page previews, and approval-register entries.
