"""Dimension-string extraction and scale calibration.

Written dimension text is primary evidence (CLAUDE.md rule 5). Each written value
is matched to the pair of extension lines that bracket it, so the drawing scale is
*measured* per dimension rather than assumed from the title block.
"""
from __future__ import annotations

import logging
import re
import statistics
from dataclasses import dataclass, field
from itertools import groupby

from .pdf_reader import TextSpan
from .vectors import Segment, lines_crossing

log = logging.getLogger(__name__)

_DIM_RE = re.compile(r"^\d{3,6}$")


@dataclass
class DimMeasure:
    value_mm: int
    text_bbox: list[float]
    ext_a: float | None = None          # paper mm along chain axis
    ext_b: float | None = None
    measured_model_mm: float | None = None

    @property
    def ratio(self) -> float | None:
        return None if self.measured_model_mm is None else self.measured_model_mm / self.value_mm


@dataclass
class DimChain:
    page: int
    axis: str                            # 'x' = horizontal chain, 'y' = vertical chain
    position: float                      # paper mm of text row/column
    dims: list[DimMeasure] = field(default_factory=list)
    band_offset_mm: float | None = None
    spans: list[TextSpan] = field(default_factory=list, repr=False)

    @property
    def values(self) -> list[int]:
        return [d.value_mm for d in self.dims]

    @property
    def expression(self) -> str:
        return compress_expression(self.values)

    @property
    def total(self) -> int:
        return sum(self.values)

    @property
    def is_contiguous(self) -> bool:
        pairs = [(a.ext_b, b.ext_a) for a, b in zip(self.dims, self.dims[1:])]
        return all(x is not None and y is not None and abs(x - y) < 0.2 for x, y in pairs)

    @property
    def extent(self) -> tuple[float, float] | None:
        ends = [v for d in self.dims for v in (d.ext_a, d.ext_b) if v is not None]
        return (min(ends), max(ends)) if ends else None


def compress_expression(values: list[int]) -> str:
    """[16500, 9000, 9000] -> '16500 + 2@9000' (millimetres)."""
    parts = []
    for v, grp in groupby(values):
        n = len(list(grp))
        parts.append(f"{n}@{v}" if n > 1 else f"{v}")
    return " + ".join(parts)


def dimension_spans(spans: list[TextSpan], page: int) -> list[TextSpan]:
    return [s for s in spans if s.page == page and not s.legacy_khmer and _DIM_RE.match(s.text)]


def group_chains(dim_spans: list[TextSpan], tol_mm: float = 1.0) -> list[DimChain]:
    """Group spans into rows (horizontal text) or columns (vertical text)."""
    chains: list[DimChain] = []
    for vertical in (False, True):
        sub = [s for s in dim_spans if s.vertical == vertical]
        key = (lambda s: s.bbox.cx) if vertical else (lambda s: s.bbox.cy)
        along = (lambda s: s.bbox.cy) if vertical else (lambda s: s.bbox.cx)
        sub.sort(key=key)
        groups: list[list[TextSpan]] = []
        for s in sub:
            if groups and abs(key(s) - key(groups[-1][-1])) <= tol_mm:
                groups[-1].append(s)
            else:
                groups.append([s])
        for g in groups:
            g.sort(key=along)
            ch = DimChain(g[0].page, "y" if vertical else "x", round(statistics.mean(key(s) for s in g), 2))
            ch.dims = [DimMeasure(int(s.text), s.bbox.rounded()) for s in g]
            ch.spans = g
            chains.append(ch)
    return chains


def _match(span: TextSpan, value: int, lines: list[float], axis: str, scale: float,
           window: int = 40) -> tuple[float, float, float] | None:
    c = span.bbox.cx if axis == "x" else span.bbox.cy
    left = [p for p in lines if p < c][-window:]
    right = [p for p in lines if p > c][:window]
    best = None
    for a in left:
        for b in right:
            err = abs((b - a) * scale - value) / value
            if best is None or err < best[2]:
                best = (a, b, err)
    return best


def calibrate_chain(chain: DimChain, segs: list[Segment], scale: float,
                    search_mm: float = 4.0, step_mm: float = 0.25, half_band: float = 0.3) -> DimChain:
    """Find the dimension-line band next to the text and measure each value."""
    spans = chain.spans
    centre = chain.position
    best_off, best_score, best_lines = None, float("inf"), []
    n = int(search_mm / step_mm)
    for i in range(-n, n + 1):
        off = i * step_mm
        lines = lines_crossing(segs, chain.axis, centre + off - half_band, centre + off + half_band)
        if len(lines) < 2:
            continue
        score = 0.0
        for s, d in zip(spans, chain.dims):
            m = _match(s, d.value_mm, lines, chain.axis, scale)
            score += 1.0 if m is None else min(m[2], 1.0)
        if score < best_score:
            best_off, best_score, best_lines = off, score, lines
    chain.band_offset_mm = best_off
    for s, d in zip(spans, chain.dims):
        m = _match(s, d.value_mm, best_lines, chain.axis, scale) if best_lines else None
        if m and m[2] < 0.05:
            d.ext_a, d.ext_b = round(m[0], 2), round(m[1], 2)
            d.measured_model_mm = round((m[1] - m[0]) * scale, 1)
    log.info("Page %d %s-chain at %.1f: %s (band offset %s)", chain.page, chain.axis,
             chain.position, chain.expression, best_off)
    return chain


def split_noncontiguous(chain: DimChain, tol_mm: float = 0.2) -> list[DimChain]:
    """Split a calibrated chain where consecutive dims do not share an extension line.

    Two drawings stacked on one sheet (e.g. two floor plans) can put their
    dimension columns on the same x; they must not be summed together.
    """
    parts: list[DimChain] = []
    cur_d: list[DimMeasure] = []
    cur_s: list[TextSpan] = []
    for s, d in zip(chain.spans, chain.dims):
        prev = cur_d[-1] if cur_d else None
        if prev is not None and (prev.ext_b is None or d.ext_a is None or abs(prev.ext_b - d.ext_a) > tol_mm):
            parts.append(DimChain(chain.page, chain.axis, chain.position, cur_d, chain.band_offset_mm, cur_s))
            cur_d, cur_s = [], []
        cur_d.append(d)
        cur_s.append(s)
    if cur_d:
        parts.append(DimChain(chain.page, chain.axis, chain.position, cur_d, chain.band_offset_mm, cur_s))
    return parts


def chain_to_dict(ch: DimChain) -> dict:
    ratios = [d.ratio for d in ch.dims if d.ratio is not None]
    return {
        "page": ch.page,
        "axis": ch.axis,
        "text_position_paper_mm": ch.position,
        "expression_mm": ch.expression,
        "values_mm": ch.values,
        "total_mm": ch.total,
        "contiguous": ch.is_contiguous,
        "extent_paper_mm": [round(v, 2) for v in ch.extent] if ch.extent else None,
        "measured_vs_written_ratio": {
            "median": round(statistics.median(ratios), 4) if ratios else None,
            "min": round(min(ratios), 4) if ratios else None,
            "max": round(max(ratios), 4) if ratios else None,
        },
        "dims": [{
            "value_mm": d.value_mm, "measured_model_mm": d.measured_model_mm,
            "ratio": None if d.ratio is None else round(d.ratio, 4),
            "ext_paper_mm": [d.ext_a, d.ext_b], "text_bbox_paper_mm": d.text_bbox,
        } for d in ch.dims],
    }


def find_overall_checks(chains: list[DimChain], tol_paper_mm: float = 0.5,
                        max_row_gap_mm: float = 15.0) -> list[dict]:
    """Single-value chains whose extent spans several dims of a nearby parallel chain."""
    checks = []
    singles = [c for c in chains if len(c.dims) == 1 and c.extent]
    multis = [c for c in chains if len(c.dims) > 1]
    for s in singles:
        a, b = s.extent  # type: ignore[misc]
        for m in multis:
            if m.page != s.page or m.axis != s.axis or abs(m.position - s.position) > max_row_gap_mm:
                continue
            inside = [d for d in m.dims if d.ext_a is not None and d.ext_a >= a - tol_paper_mm
                      and d.ext_b <= b + tol_paper_mm]
            if len(inside) >= 2:
                total = sum(d.value_mm for d in inside)
                checks.append({
                    "page": s.page, "axis": s.axis, "overall_written_mm": s.values[0],
                    "sum_of_chain_mm": total, "chain_expression_mm": compress_expression([d.value_mm for d in inside]),
                    "match": total == s.values[0],
                })
    return checks
