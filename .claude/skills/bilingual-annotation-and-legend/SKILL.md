---
name: bilingual-annotation-and-legend
description: >
  Manage Khmer/English room labels, equipment names, facility numbering, notes and symbol legends.
---

# Bilingual Annotation and Legend

Use a project-approved Khmer-English terminology dictionary. Do not machine-invent or silently translate technical Khmer terms. Confirm font availability and glyph rendering in AutoCAD and plotted PDF. Maintain stable facility IDs and derive legend numbering from the facility data model. Check missing translations, duplicate numbers, unreferenced legend entries, text overflow and font substitution.

## Title block and notes - user rules 2026-12-15 (APPROVED)
- Company line (Khmer, Limon R1) = factory type + Khmer company name, both read from the client registration form (p.2 investment activity, p.1 company name). Example: រោងចក្រកាត់ដេរសម្លៀកបំពាក់ពេទ្យ និងផលិតសម្ភារៈបរិក្ខារវេជ្ជសាស្ត្រ ណូបែល មេឌីខល (ខេមបូឌា) ឯ.ក. English company name on the second line.
- Address from the client document, Limon S1, vertically centred in its row.
- Both the measured-by (វាស់ដោយ) and drawn-by (គូសដោយ) rows: ធួនធីដាវ (no space; Limon `FYnFIdav`).
- No English NOTES block on sheets. The safety legend is the user's pasted note (សម្គាល់ in Limon R1).
- Limon legacy fonts are cp1252 glyph codes, not Unicode. The code table is in house-style-redraw/SKILL.md. Check new strings by rendering them.

## Tagging rules from FACTORY TEMPLATE Flows (2026-12-21)
- One tag per production area, in the middle of it, placed in the running space between lines; Khmer (Limon) first, English under/next to it and smaller.
- Move arrows and symbols off the text. Office rooms too small for a tag get 01, 02 … and a numbered list outside the viewport.
- The template's area-name list (x -100 m) and Blocks.dwg LABEL_KH/LABEL_EN captions are the Khmer terminology source (Limon codes, verify by rendering).
