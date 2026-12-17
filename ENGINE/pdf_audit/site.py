"""Site-plan / frontage geometry: boundary polyline, gate gap, facility rectangles,
sheet registration and cross-sheet consistency checks."""
from __future__ import annotations

import logging

import pymupdf

from .evidence import BBox, PaperToModel
from .vectors import RED, longest_polyline, rectangles

log = logging.getLogger(__name__)


def iou(a: BBox, b: BBox) -> float:
    ix = max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))
    iy = max(0.0, min(a.y1, b.y1) - max(a.y0, b.y0))
    inter = ix * iy
    union = a.width * a.height + b.width * b.height - inter
    return inter / union if union > 0 else 0.0


def snap_rects(doc: pymupdf.Document, page_no: int, approx: dict[str, list[float]],
               min_iou: float = 0.8) -> dict[str, dict]:
    """Snap curated approximate boxes to detected vector rectangles."""
    detected = rectangles(doc, page_no, min_side_mm=2.0)
    out: dict[str, dict] = {}
    for name, bb in approx.items():
        target = BBox(*bb)
        best = max(detected, key=lambda r: iou(r, target), default=None)
        score = iou(best, target) if best else 0.0
        if best is not None and score >= min_iou:
            out[name] = {"bbox": best, "method": "vector_rectangle_snapped", "iou": round(score, 3)}
        else:
            out[name] = {"bbox": target, "method": "visual_bbox_only", "iou": round(score, 3)}
            log.warning("Page %d '%s': no vector rectangle matched (best IoU %.2f)", page_no, name, score)
    return out


def boundary_and_gate(doc: pymupdf.Document, page_no: int) -> dict:
    """Red site boundary polyline; an open polyline's end points define the gate gap."""
    pts = longest_polyline(doc, page_no, RED)
    if len(pts) < 3:
        return {"vertices_paper_mm": pts, "gate_gap_paper_mm": None}
    start, end = pts[0], pts[-1]
    gap = None
    if start != end:
        gap = {"from": start, "to": end,
               "length_paper_mm": round(((start[0] - end[0]) ** 2 + (start[1] - end[1]) ** 2) ** 0.5, 2)}
    return {"vertices_paper_mm": pts, "gate_gap_paper_mm": gap}


def page1_transform(roof: BBox, scale: float, grid_extent_mm: tuple[float, float]) -> tuple[PaperToModel, dict]:
    """Register the undimensioned site plan to the grid frame via the roof outline.

    Assumes equal roof overhang on opposite sides (INFERRED).
    """
    w_model, h_model = roof.width * scale, roof.height * scale
    ox = (w_model - grid_extent_mm[0]) / 2
    oy = (h_model - grid_extent_mm[1]) / 2
    t = PaperToModel(scale=scale, origin_x=roof.x0, origin_y=roof.y1, offset_x=-ox, offset_y=-oy)
    info = {"roof_scaled_mm": [round(w_model), round(h_model)],
            "assumed_overhang_mm": [round(ox), round(oy)],
            "scale_check_ratio_x": round(w_model / grid_extent_mm[0], 4)}
    return t, info


def compare_sheets(a: dict[str, dict], ta: PaperToModel, b: dict[str, dict], tb: PaperToModel) -> list[dict]:
    """Model-space comparison of facilities present on two sheets."""
    rows = []
    for name in sorted(set(a) & set(b)):
        ma, mb = ta.bbox(a[name]["bbox"]), tb.bbox(b[name]["bbox"])
        rows.append({
            "facility": name,
            "sheet_a": ma, "sheet_b": mb,
            "delta_mm": {k: mb[k] - ma[k] for k in ("x0", "y0", "x1", "y1", "width", "depth")},
        })
    return rows
