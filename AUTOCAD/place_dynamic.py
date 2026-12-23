"""Place dynamic blocks (with their parameters) into a DWG made from the DXF, using full AutoCAD 2022.

ezdxf cannot carry dynamic-block data, and accoreconsole has no setpropertyvalue / ActiveX, so this step runs
AutoCAD in its own minimised process (AUTOCAD/dynamic_blocks/run_acad.py), never the user's open session:
  1. insert a COPY of INPUT/BLOCKS/Blocks.dwg (brings its dynamic block definitions), erase it, purge it;
  2. insert every model["dynamic_inserts"] item and set its dynamic properties (e.g. Linking line "Line Length");
  3. save. Usage: python AUTOCAD/place_dynamic.py --model M.json --dwg IN.dwg --out OUT.dwg
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--model", type=Path, required=True)
ap.add_argument("--dwg", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--report", type=Path, help="build report whose dynamic_inserts (template symbols) are added")
a = ap.parse_args()
work = ROOT / "OUTPUT" / "WORK" / "acad_dyn"
work.mkdir(parents=True, exist_ok=True)
shutil.copy(ROOT / "INPUT" / "BLOCKS" / "Blocks.dwg", work / "Blocks_copy.dwg")   # never touch the library
shutil.copy(ROOT / "INPUT" / "BLOCKS" / "FACTORY TEMPLATE.dwg", work / "Template_copy.dwg")
items = json.loads(a.model.read_text(encoding="utf-8")).get("dynamic_inserts", [])
if a.report:
    items += json.loads(a.report.read_text(encoding="utf-8")).get("dynamic_inserts", [])
L = [
    '(vl-load-com)',
    '(setq WD "@WORK@")',
    '(defun lg (s / f) (setq f (open (strcat WD "run.log") "a")) (write-line s f) (close f) (princ))',
    '(defun *error* (m) (lg (strcat "ERROR " m)) (princ))',
    '(setvar "FILEDIA" 0) (setvar "CMDDIA" 0) (setvar "ATTREQ" 0) (setvar "CLAYER" "0") (setvar "OSMODE" 0)',
    '(setq IU (getvar "INSUNITS")) (setvar "INSUNITS" 0)',   # no unit rescale between Blocks.dwg and the drawing
    *[f'(if (tblsearch "BLOCK" "{n}") (command "_.-RENAME" "_B" "{n}" "{n} (base)"))'   # older same-name defs
      for n in sorted({it["block"] for it in items})],
    '(command "_.-INSERT" (strcat WD "Blocks_copy.dwg") "0,-900000" "1" "1" "0")',
    '(command "_.ERASE" (entlast) "")',
    '(command "_.-INSERT" (strcat WD "Template_copy.dwg") "0,-1900000" "1" "1" "0")',
    '(command "_.ERASE" (entlast) "")',
    '(command "_.-PURGE" "_B" "Blocks_copy" "_N")',
    '(command "_.-PURGE" "_B" "Template_copy" "_N")',
    '(defun props (e / o) (setq o (vlax-ename->vla-object e)) '
    '(mapcar (function (lambda (p) (cons (vla-get-propertyname p) p))) '
    '(vlax-safearray->list (vlax-variant-value (vla-getdynamicblockproperties o)))))',
    '(defun put (e nm v / p) (if (setq p (cdr (assoc nm (props e)))) '
    '(progn (lg (strcat "WAS " (vl-princ-to-string (vlax-variant-value (vla-get-value p))) " ALLOWED " (vl-princ-to-string (vla-get-allowedvalues p)))) (vla-put-value p (vlax-make-variant v vlax-vbDouble)) (lg (strcat "SET " nm " " (rtos (vlax-variant-value (vla-get-value p)) 2 1)))) '
    '(lg (strcat "NOPROP " nm))))',
]
first = True
for it in items:
    x, y = it["at"]
    sc = it.get("scale", 1)
    L.append(f'(command "_.-INSERT" "{it["block"]}" "{x},{y}" "{sc}" "{sc}" "{it.get("rot", 0)}")')
    # force the scale: block-unit conversion (e.g. template blocks in mm while INSUNITS is 0) would rescale them
    L.append(f'(setq o (vlax-ename->vla-object (entlast))) (vla-put-XScaleFactor o {float(sc)}) '
             f'(vla-put-YScaleFactor o {float(sc)}) (vla-put-ZScaleFactor o {float(sc)})')
    if first:
        L.append('(lg (strcat "PROPS " (vl-princ-to-string (mapcar (function car) (props (entlast))))))')
        first = False
    for k, v in it.get("props", {}).items():
        L.append(f'(put (entlast) "{k}" {float(v)})')
L += ['(setvar "INSUNITS" IU)', '(command "_.QSAVE")', '(lg "DONE")', '_.QUIT', '_Y', '']
scr = work / "place_dynamic.scr"
scr.write_text("\r\n".join(L), encoding="ascii")
r = subprocess.run([sys.executable, str(ROOT / "AUTOCAD" / "dynamic_blocks" / "run_acad.py"), str(scr), str(work),
                    "--dwg", str(a.dwg), "--timeout", "180"])
log = (work / "run.log").read_text(errors="replace")
for f in work.glob("work.dwl*"):
    try:
        f.unlink()                               # lock files left when our own process is closed
    except OSError:
        pass
if "DONE" in log and "ERROR" not in log:
    shutil.copy(work / "work.dwg", a.out)
    print("wrote", a.out)
sys.exit(0 if "DONE" in log and "ERROR" not in log else 1)
