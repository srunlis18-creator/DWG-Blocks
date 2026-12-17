"""Column-symbol detection and grid-line inference from column positions."""
from __future__ import annotations

import logging
from collections import defaultdict

import pymupdf

from .evidence import BBox
from .vectors import square_symbols

log = logging.getLogger(__name__)


def detect_square_columns(doc: pymupdf.Document, page_no: int, size_model_mm: float,
                          scale: float, rel_tol: float = 0.1) -> list[BBox]:
    cols = square_symbols(doc, page_no, size_model_mm / scale, rel_tol)
    log.info("Page %d: %d square symbols of ~%d mm", page_no, len(cols), size_model_mm)
    return cols


def column_lines(cols: list[BBox], axis: str, tol_mm: float = 0.3, min_count: int = 3) -> list[dict]:
    """Cluster column centres into lines (axis='x' -> vertical lines sharing x)."""
    buckets: dict[float, list[BBox]] = defaultdict(list)
    for c in cols:
        key = c.cx if axis == "x" else c.cy
        match = next((k for k in buckets if abs(k - key) <= tol_mm), None)
        buckets[match if match is not None else key].append(c)
    lines = []
    for key, members in sorted(buckets.items()):
        if len(members) < min_count:
            continue
        along = sorted(m.cy if axis == "x" else m.cx for m in members)
        lines.append({"position_paper_mm": round(key, 2), "count": len(members),
                      "members_along_paper_mm": [round(v, 2) for v in along],
                      "symbol_size_paper_mm": [round(members[0].width, 3), round(members[0].height, 3)]})
    return lines


def missing_positions(along: list[float], pitch: float, tol: float = 0.3) -> list[float]:
    """Positions on a regular pitch that have no symbol (e.g. a skipped column)."""
    missing = []
    for a, b in zip(along, along[1:]):
        n = round((b - a) / pitch)
        if n > 1 and abs((b - a) - n * pitch) <= tol * n:
            missing += [round(a + i * pitch, 2) for i in range(1, n)]
    return missing
