# Continue this project on another computer

This repository holds the code, skills, house-style data, input references and final outputs.
**Not in Git** (see `.gitignore`):
- `.venv`
- `OUTPUT/WORK`, `OUTPUT/DXF`: the scripts rebuild these.
- AutoCAD `.bak`, `.dwl` and `.log` files.

## 1. One-time install
- [Git for Windows](https://git-scm.com/download/win)
- [GitHub CLI](https://cli.github.com/) (`winget install GitHub.cli`)
- Python 3.12 (`winget install Python.Python.3.12`)
- AutoCAD. Version 2023 is the default path. For another version, see step 4.
- Claude desktop app / Claude Code

## 2. Get the project
```powershell
gh auth login
git clone https://github.com/<your-user>/factory-cad-skills.git "D:\20-CLAUDE skills\06-CLAUDE_FACTORY_CAD_SKILLS"
cd "D:\20-CLAUDE skills\06-CLAUDE_FACTORY_CAD_SKILLS"
```
If you can, use the same folder path as the office PC. Then the Claude memory folder name matches (step 5).

## 3. Python environment
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pytest -q
```

## 4. AutoCAD path (only if it is not AutoCAD 2023)
```powershell
setx ACCORE_EXE "C:\Program Files\Autodesk\AutoCAD 2025\accoreconsole.exe"
```
Open a new terminal afterwards. Every script reads `ACCORE_EXE` and falls back to the 2023 path.

## 5. Restore Claude's memory notes
Claude keeps its project memory outside the repository, in
`C:\Users\<you>\.claude\projects\<folder-slug>\memory\`.
A copy is in `.claude/memory/`.

To restore it:
1. Open the folder once in Claude Code.
2. Copy the notes:
```powershell
$slug = ((Get-Location).Path -replace '[:\\ _.]', '-')
$dest = "$env:USERPROFILE\.claude\projects\$slug\memory"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item .claude\memory\*.md $dest
```
If Claude created a slightly different folder name, copy the files into that folder's `memory\` instead.

## 6. Daily sync between computers
Before you start work:
```powershell
git pull
```
When you finish:
```powershell
git add -A
git commit -m "describe the change"
git push
```
When memory notes change, copy them back into `.claude/memory/` before you commit.
