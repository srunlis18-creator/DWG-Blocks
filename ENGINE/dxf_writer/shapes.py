"""Pure plan-geometry helpers (no ezdxf), so they can be unit-tested directly."""
from __future__ import annotations

from ENGINE.model.schema import Column, SteelProfile, Wall

Pt = tuple[float, float]


def rect(cx: float, cy: float, w: float, h: float) -> list[Pt]:
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def h_section(cx: float, cy: float, p: SteelProfile) -> list[Pt]:
    """12-vertex closed outline of an H/I section in plan.

    web_axis='y': web runs north-south, flanges (width = flange_mm) at top/bottom.
    """
    b, d, tw, tf = p.flange_mm, p.depth_mm, p.tw_mm, p.tf_mm
    local = [(-b / 2, d / 2), (b / 2, d / 2), (b / 2, d / 2 - tf), (tw / 2, d / 2 - tf),
             (tw / 2, -d / 2 + tf), (b / 2, -d / 2 + tf), (b / 2, -d / 2), (-b / 2, -d / 2),
             (-b / 2, -d / 2 + tf), (-tw / 2, -d / 2 + tf), (-tw / 2, d / 2 - tf), (-b / 2, d / 2 - tf)]
    if p.web_axis == "x":
        local = [(y, x) for x, y in local]
    return [(cx + x, cy + y) for x, y in local]


def column_outline(c: Column) -> list[Pt]:
    if c.kind == "STEEL_H":
        assert c.profile is not None
        return h_section(c.x_mm, c.y_mm, c.profile)
    return rect(c.x_mm, c.y_mm, *c.size_mm)


def wall_outline(w: Wall) -> list[Pt]:
    (x0, y0), (x1, y1) = w.start_mm, w.end_mm
    t = w.thickness_mm / 2
    if w.along_x:
        return [(x0, y0 - t), (x1, y0 - t), (x1, y0 + t), (x0, y0 + t)]
    return [(x0 - t, y0), (x0 + t, y0), (x0 + t, y1), (x0 - t, y1)]


def bbox(pts: list[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def overlap_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    dx = min(a[2], b[2]) - max(a[0], b[0])
    dy = min(a[3], b[3]) - max(a[1], b[1])
    return dx * dy if dx > 0 and dy > 0 else 0.0
