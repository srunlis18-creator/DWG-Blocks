# Factory CAD Automation — Claude Skills Starter Pack

This is a starter project for Claude Code to develop an engineering CAD production system from:
- Structural / architectural PDF drawings
- Hand sketches and marked-up images
- An approved DWG template
- An approved DWG block library

## What this package does
It gives Claude Code a structured set of instructions, specialist skills, a project data schema, and a small DXF prototype engine. It is not a completed production CAD application. Claude must inspect, implement, test, and improve the scripts against your actual AutoCAD version and sample files.

## First setup
1. Install AutoCAD on the machine that will create native DWG files.
2. Install Python 3.11+.
3. Open this folder in Visual Studio Code.
4. Open the VS Code terminal / PowerShell in this folder.
5. Create a virtual environment:
   `py -3 -m venv .venv`
6. Activate it:
   `.\.venv\Scripts\Activate.ps1`
7. Install packages:
   `python -m pip install --upgrade pip`
   `pip install -r requirements.txt`
8. Copy your reference files into the matching `INPUT` folders.
9. Open `START_HERE_PROMPT.md`, copy its prompt into Claude Code, and ask Claude to inspect the project before coding.

If PowerShell blocks activation, use:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
This affects only the current PowerShell process.

## Folder map
- `CLAUDE.md`: project-wide rules for Claude
- `.claude/skills/`: specialist skills
- `INPUT/PDF/`: source PDF drawings
- `INPUT/SKETCH/`: hand sketches / marked-up images
- `INPUT/TEMPLATE/`: approved DWG/DWT templates
- `INPUT/BLOCKS/`: approved DWG/DXF block library
- `DATA/`: extracted / approved project data
- `ENGINE/`: Python prototype and future CAD engines
- `AUTOCAD/`: future AutoCAD .NET add-in / scripts
- `OUTPUT/`: generated drawings, PDFs, previews, QC reports
- `TESTS/`: automated tests and regression samples

## Critical engineering controls
- Never invent missing dimensions, grid spacing, door sizes, facility locations, or room names.
- Distinguish source-derived, user-approved, defaulted, and inferred values.
- All inferred / uncertain geometry must be listed for approval before final CAD generation.
- The default column sizes supplied by the user are drafting defaults only, not structural design verification.
- Do not claim that a drawing is code-compliant or structurally safe unless a qualified engineer separately verifies it.
- Keep the original PDF, DWG template, and source blocks unchanged.
- Generate a QC report and a review PDF for every issue.
