"""Vector-path helpers: axis-aligned segments, rectangles, square symbols, polylines.

All geometry is returned in paper millimetres (y down). Conversion to model
millimetres is done later with an explicit, recorded PaperToModel transform.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import pymupdf

from .evidence import BBox, PT_PER_MM

log = logging.getLogger(__name__)

Color = tuple[float, float, float]
BLACK: Color = (0.0, 0.0, 0.0)
RED: Color = (1.0, 0.0, 0.0)


@dataclass(frozen=True)
class Segment:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def is_vertical(self) -> bool:
        return abs(self.x0 - self.x1) < 0.01 and abs(self.y0 - self.y1) > 0.01

    @property
    def is_horizontal(self) -> bool:
        return abs(self.y0 - self.y1) < 0.01 and abs(self.x0 - self.x1) > 0.01


@lru_cache(maxsize=8)
def _drawings(doc_id: int, page_no: int, _doc_ref: "pymupdf.Document") -> tuple:
    log.debug("Reading vector paths for page %d", page_no)
    return tuple(_doc_ref[page_no - 1].get_drawings())


def drawings(doc: pymupdf.Document, page_no: int) -> tuple:
    """Cached get_drawings(); page 2 of the reference PDF has >100k paths."""
    return _drawings(id(doc), page_no, doc)


def _same_color(c: Color | None, target: Color, tol: float = 0.05) -> bool:
    return c is not None and all(abs(a - b) <= tol for a, b in zip(c, target))


def axis_segments(doc: pymupdf.Document, page_no: int, min_len_mm: float = 0.8) -> list[Segment]:
    segs: list[Segment] = []
    for g in drawings(doc, page_no):
        for it in g["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            s = Segment(a.x / PT_PER_MM, a.y / PT_PER_MM, b.x / PT_PER_MM, b.y / PT_PER_MM)
            length = max(abs(s.x1 - s.x0), abs(s.y1 - s.y0))
            if length >= min_len_mm and (s.is_vertical or s.is_horizontal):
                segs.append(s)
    return segs


def lines_crossing(segs: list[Segment], axis: str, lo: float, hi: float, merge_tol: float = 0.15) -> list[float]:
    """Positions of vertical (axis='x') or horizontal (axis='y') segments crossing band [lo, hi]."""
    pos: list[float] = []
    for s in segs:
        if axis == "x" and s.is_vertical:
            a, b = sorted((s.y0, s.y1))
            if a <= hi and b >= lo:
                pos.append(s.x0)
        elif axis == "y" and s.is_horizontal:
            a, b = sorted((s.x0, s.x1))
            if a <= hi and b >= lo:
                pos.append(s.y0)
    pos.sort()
    merged: list[float] = []
    for p in pos:
        if not merged or p - merged[-1] > merge_tol:
            merged.append(p)
    return merged


def _dedupe_boxes(boxes: list[BBox], tol: float) -> list[BBox]:
    out: list[BBox] = []
    for b in sorted(boxes, key=lambda r: (round(r.cy, 1), r.cx)):
        if not any(abs(b.cx - o.cx) < tol and abs(b.cy - o.cy) < tol
                   and abs(b.width - o.width) < tol * 2 for o in out):
            out.append(b)
    return out


def square_symbols(doc: pymupdf.Document, page_no: int, size_paper_mm: float,
                   rel_tol: float = 0.1) -> list[BBox]:
    """Single-item quad/rect paths of roughly size x size (column candidates)."""
    lo, hi = size_paper_mm * (1 - rel_tol), size_paper_mm * (1 + rel_tol)
    found: list[BBox] = []
    for g in drawings(doc, page_no):
        if len(g["items"]) != 1 or g["items"][0][0] not in ("qu", "re"):
            continue
        b = BBox.from_points(g["rect"])
        if lo <= b.width <= hi and lo <= b.height <= hi:
            found.append(b)
    return _dedupe_boxes(found, tol=0.1)


def rectangles(doc: pymupdf.Document, page_no: int, color: Color = BLACK,
               min_side_mm: float = 3.0, max_side_mm: float = 400.0) -> list[BBox]:
    """Closed rectangle-like paths (one quad/rect, or 4-5 straight segments)."""
    out: list[BBox] = []
    for g in drawings(doc, page_no):
        if not _same_color(g.get("color"), color):
            continue
        kinds = [it[0] for it in g["items"]]
        is_rect = (len(kinds) == 1 and kinds[0] in ("qu", "re")) or (4 <= len(kinds) <= 5 and set(kinds) == {"l"})
        if not is_rect:
            continue
        b = BBox.from_points(g["rect"])
        if min_side_mm <= b.width <= max_side_mm and min_side_mm <= b.height <= max_side_mm:
            out.append(b)
    return _dedupe_boxes(out, tol=0.05)


def longest_polyline(doc: pymupdf.Document, page_no: int, color: Color) -> list[tuple[float, float]]:
    """Vertices of the largest stroked path of a colour (e.g. red site boundary)."""
    best, best_area = None, 0.0
    for g in drawings(doc, page_no):
        if not _same_color(g.get("color"), color) or g.get("fill") is not None:
            continue
        r = g["rect"]
        if r.width * r.height > best_area:
            best, best_area = g, r.width * r.height
    if best is None:
        return []
    pts: list[tuple[float, float]] = []
    for it in best["items"]:
        if it[0] != "l":
            continue
        for p in (it[1], it[2]):
            q = (round(p.x / PT_PER_MM, 2), round(p.y / PT_PER_MM, 2))
            if not pts or pts[-1] != q:
                pts.append(q)
    return pts
