"""Page inventory, text spans and title-block fields from a vector PDF."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from .evidence import BBox, Evidence, PT_PER_MM, Status

log = logging.getLogger(__name__)

# Legacy (non-Unicode) Khmer fonts map Khmer glyphs onto ASCII code points.
LEGACY_KHMER_FONT_PREFIXES = ("Limon",)

_SCALE_RE = re.compile(r"^1\s*/\s*(\d{2,5})$")
_PAPER_RE = re.compile(r"^A[0-4]$")
_DATE_RE = re.compile(r"^(\d{2})\s*-\s*(\d{2})\s*-\s*(\d{4})$")
_SHEETNO_RE = re.compile(r"^\d{2}$")
_ISO_A = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}


@dataclass(frozen=True)
class TextSpan:
    page: int
    text: str
    font: str
    size_pt: float
    bbox: BBox
    vertical: bool

    @property
    def legacy_khmer(self) -> bool:
        return self.font.startswith(LEGACY_KHMER_FONT_PREFIXES)


def open_pdf(path: str | Path) -> pymupdf.Document:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Reference PDF not found: {p}")
    return pymupdf.open(p)


def iso_paper_name(width_mm: float, height_mm: float, tol: float = 3.0) -> str | None:
    w, h = max(width_mm, height_mm), min(width_mm, height_mm)
    for name, (pw, ph) in _ISO_A.items():
        if abs(w - pw) <= tol and abs(h - ph) <= tol:
            return name
    return None


def page_inventory(doc: pymupdf.Document) -> list[dict]:
    pages = []
    for page in doc:
        w, h = page.rect.width / PT_PER_MM, page.rect.height / PT_PER_MM
        fonts = sorted({f[3] for f in page.get_fonts()})
        pages.append({
            "page": page.number + 1,
            "width_mm": round(w, 1),
            "height_mm": round(h, 1),
            "paper_detected": iso_paper_name(w, h),
            "orientation": "landscape" if w > h else "portrait",
            "rotation": page.rotation,
            "vector_paths": len(page.get_drawings()),
            "raster_images": len(page.get_images()),
            "fonts": fonts,
            "legacy_khmer_fonts": [f for f in fonts if f.startswith(LEGACY_KHMER_FONT_PREFIXES)],
        })
    return pages


def text_spans(doc: pymupdf.Document) -> list[TextSpan]:
    """All non-empty spans. Uses rawdict so legacy-font characters are kept verbatim."""
    spans: list[TextSpan] = []
    for page in doc:
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                vertical = abs(line["dir"][0]) < 0.5
                for s in line["spans"]:
                    text = "".join(c["c"] for c in s["chars"]).strip()
                    if not text:
                        continue
                    spans.append(TextSpan(page.number + 1, text, s["font"], round(s["size"], 2),
                                          BBox.from_points(s["bbox"]), vertical))
    log.info("Extracted %d text spans", len(spans))
    return spans


def title_block_fields(spans: list[TextSpan], page: int, page_height_mm: float) -> list[Evidence]:
    """Read scale, paper size, units, dates and sheet number from the bottom title strip."""
    strip = [s for s in spans if s.page == page and s.bbox.y0 > page_height_mm * 0.8 and not s.legacy_khmer]
    out: list[Evidence] = []

    def ev(key: str, value, unit, s: TextSpan, note: str = "") -> Evidence:
        return Evidence(key, value, unit, Status.SOURCE, page, "pdf_text_title_block", 0.95,
                        s.bbox.rounded(), note)

    dates = []
    for s in strip:
        if m := _SCALE_RE.match(s.text):
            out.append(ev("scale_denominator", int(m.group(1)), None, s, f"written '{s.text}'"))
        elif _PAPER_RE.match(s.text):
            out.append(ev("paper_size", s.text, None, s))
        elif s.text.lower() == "mm":
            out.append(ev("drawing_units", "mm", None, s))
        elif m := _DATE_RE.match(s.text):
            dates.append((s, f"{m.group(3)}-{m.group(2)}-{m.group(1)}"))
    for i, (s, iso) in enumerate(sorted(dates, key=lambda d: d[0].bbox.y0)):
        out.append(ev(["date_drawn", "date_checked"][min(i, 1)], iso, None, s, f"written '{s.text}'"))
    sheet = [s for s in strip if _SHEETNO_RE.match(s.text)]
    if sheet:
        s = max(sheet, key=lambda t: (t.bbox.y0, t.bbox.x0))
        out.append(ev("sheet_number", s.text, None, s))
    return out
