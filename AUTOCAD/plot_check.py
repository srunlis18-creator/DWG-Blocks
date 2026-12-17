"""Headless plot check of the sketch proposal DWG (never touches the user's AutoCAD window).

Plots model-space windows to PDF with accoreconsole (-PLOT, DWG To PDF.pc3, A3 landscape,
fit), then renders each PDF page to PNG with PyMuPDF for review.

Usage: python AUTOCAD/plot_check.py --site X,Y --prod X,Y
"""
import os
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
DWG = ROOT / "OUTPUT" / "DWG" / "SeinTogether_from_sketch_IMG1675_PROPOSAL_v2.dwg"
PDF_DIR, PNG_DIR = ROOT / "OUTPUT" / "PDF", ROOT / "OUTPUT" / "PREVIEW"
ACCORE = os.environ.get("ACCORE_EXE", r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe")  # override per machine
PAPER = "ISO full bleed A3 (420.00 x 297.00 MM)"


def plot_cmd(x0, y0, x1, y1, pdf: Path) -> str:
    return "\n".join([
        "_.-PLOT", "_Y", "Model", "DWG To PDF.pc3", PAPER, "_M", "_L", "_N", "_W",
        f"{x0:.0f},{y0:.0f}", f"{x1:.0f},{y1:.0f}", "_F", "_C", "_Y", "monochrome.ctb", "_Y", "_A",
        f'"{pdf}"', "_N", "_Y"])          # no trailing blank: Enter would repeat -PLOT


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--prod", required=True)
    a = ap.parse_args()
    sx, sy = (float(v) for v in a.site.split(","))
    px, py = (float(v) for v in a.prod.split(","))
    views = {
        "sketch_site_plan": (sx - 30000, sy - 35000, sx + 260000, sy + 135000),
        "sketch_production_plan": (px - 12000, py - 16000, px + 82000, py + 30000),
        "sketch_production_office_detail": (px - 6000, py - 3000, px + 18000, py + 25000),
    }
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "p.dwg"
        shutil.copy2(DWG, tmp)
        lines = ['(setvar "TILEMODE" 1)', '(setvar "BACKGROUNDPLOT" 0)', '(setvar "FILEDIA" 0)']
        for name, box in views.items():
            lines.append(plot_cmd(*box, PDF_DIR / f"{name}.pdf"))
        lines += ["_.QUIT", "_Y", ""]
        scr = Path(td) / "plot.scr"
        scr.write_text("\n".join(lines))
        r = subprocess.run([ACCORE, "/i", str(tmp), "/s", str(scr), "/l", "en-US"],
                           capture_output=True, timeout=900)
        print("accoreconsole exit", r.returncode)
    for name in views:
        pdf = PDF_DIR / f"{name}.pdf"
        if not pdf.exists():
            print("MISSING", pdf.name)
            continue
        page = fitz.open(pdf)[0]
        png = PNG_DIR / f"{name}.png"
        page.get_pixmap(dpi=150).save(png)
        print("ok", pdf.relative_to(ROOT), "->", png.relative_to(ROOT))


if __name__ == "__main__":
    main()
