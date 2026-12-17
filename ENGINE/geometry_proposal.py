"""Build DATA/geometry_proposal.json (Gate B) from the audit and approval register.

The proposal is a CAD-neutral model in millimetres. Every element carries a
status and, where relevant, the approval-register item that blocks it.
Nothing here is APPROVED; CAD generation must wait for Gate C.

Usage (project root):  .venv\\Scripts\\python -m ENGINE.geometry_proposal
"""
from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ENGINE.grid_parser import cumulative_grid_coordinates, parse_grid_expression

log = logging.getLogger("geometry_proposal")
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "DATA" / "pdf_audit.json"
OUT = ROOT / "DATA" / "geometry_proposal.json"

Y_LABELS_NO_IO = [c for c in "ABCDEFGHJKLMNPQRSTUVWXYZ"]


def round_to(v: float, step: float = 500) -> int:
    return int(step * round(v / step))


def grid_axis(expr: str, labels: list[str], status: str, label_ref: str) -> dict:
    bays = parse_grid_expression(expr, "mm")
    coords = cumulative_grid_coordinates(bays)
    if len(labels) < len(coords):
        raise ValueError(f"Not enough labels for {len(coords)} grid lines")
    return {"expression_mm": expr, "spacing_status": status, "bays_mm": bays,
            "lines": [{"label": labels[i], "coord_mm": c} for i, c in enumerate(coords)],
            "label_status": "UNRESOLVED", "label_register_ref": label_ref}


def columns(gx: list[float], gy: list[float], xl: list[str], yl: list[str],
            missing_gable_y: list[float]) -> list[dict]:
    """Perimeter columns only (interior columns are UNRESOLVED, A-012)."""
    cols: list[dict] = []
    x0, x1, y0, y1 = gx[0], gx[-1], gy[0], gy[-1]
    for j, y in enumerate(gy):
        for x, xlab in ((x0, xl[0]), (x1, xl[-1])):
            corner = y in (y0, y1)
            if not corner and any(abs(y - m) < 300 for m in missing_gable_y):
                continue
            cols.append({
                "id": f"C-{xlab}{yl[j]}", "grid": [xlab, yl[j]], "x_mm": x, "y_mm": y,
                "position_status": "SOURCE",
                "type": "STEEL_H" if corner else "CONCRETE",
                "size_mm": [200, 300] if corner else [300, 300],
                "type_status": "INFERRED" if corner else "DEFAULT",
                "register_refs": ["A-014"] if corner else ["A-010"],
            })
    for i, x in enumerate(gx[1:-1], start=1):
        for y, ylab in ((y0, yl[0]), (y1, yl[len(gy) - 1])):
            cols.append({
                "id": f"C-{xl[i]}{ylab}", "grid": [xl[i], ylab], "x_mm": x, "y_mm": y,
                "position_status": "SOURCE", "type": "STEEL_H",
                "profile_description": "200x300x6x8 (unconfirmed interpretation)",
                # Web perpendicular to the long wall => flange (200) runs along the wall.
                "size_mm": [200, 300], "orientation": "web perpendicular to wall",
                "type_status": "INFERRED", "register_refs": ["A-011"],
            })
    return cols


def perimeter_walls(cols: list[dict], gx: list[float], gy: list[float], t: float = 200) -> list[dict]:
    """Span-by-span wall segments from column face to column face, centred on the grid."""
    walls: list[dict] = []
    sides = {
        "south": ([c for c in cols if c["y_mm"] == gy[0]], True, gy[0]),
        "north": ([c for c in cols if c["y_mm"] == gy[-1]], True, gy[-1]),
        "west": ([c for c in cols if c["x_mm"] == gx[0]], False, gx[0]),
        "east": ([c for c in cols if c["x_mm"] == gx[-1]], False, gx[-1]),
    }
    for side, (members, along_x, fixed) in sides.items():
        key = "x_mm" if along_x else "y_mm"
        members.sort(key=lambda c: c[key])
        for a, b in zip(members, members[1:]):
            # Steel corner/long-wall columns: flange width (200) along long walls, depth (300) along gables.
            ea = (a["size_mm"][0] if along_x else a["size_mm"][1]) / 2 if a["type"] == "STEEL_H" else a["size_mm"][0] / 2
            eb = (b["size_mm"][0] if along_x else b["size_mm"][1]) / 2 if b["type"] == "STEEL_H" else b["size_mm"][0] / 2
            s, e = a[key] + ea, b[key] - eb
            if e - s <= 0:
                raise ValueError(f"Columns overlap on {side} wall between {a['id']} and {b['id']}")
            walls.append({
                "id": f"W-{side[0].upper()}-{a['id'][2:]}-{b['id'][2:]}", "side": side,
                "start_mm": [s, fixed] if along_x else [fixed, s],
                "end_mm": [e, fixed] if along_x else [fixed, e],
                "length_mm": e - s, "thickness_mm": t, "alignment": "centred on grid",
                "status": "DEFAULT", "register_refs": ["A-020", "A-023", "A-021"],
                "openings": "UNRESOLVED",
            })
    return walls


def bbox_gap(a: list[float], b: list[float]) -> float:
    """Shortest distance between two axis-aligned boxes (0 if they overlap)."""
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def merge_stacked_labels(english: list[dict], max_vgap: float = 1.5, max_dx: float = 6.0) -> list[dict]:
    """Join two-line labels such as 'Mechanich' / 'Room' into one label."""
    rows = sorted((dict(e) for e in english if not e["vertical"]), key=lambda e: (e["bbox_paper_mm"][1], e["bbox_paper_mm"][0]))
    out: list[dict] = []
    for e in rows:
        b = e["bbox_paper_mm"]
        prev = next((p for p in reversed(out) if abs(p["size_pt"] - e["size_pt"]) < 0.2
                     and 0 <= b[1] - p["bbox_paper_mm"][3] <= max_vgap
                     and abs((b[0] + b[2]) / 2 - (p["bbox_paper_mm"][0] + p["bbox_paper_mm"][2]) / 2) <= max_dx), None)
        if prev:
            pb = prev["bbox_paper_mm"]
            prev["text"] = f"{prev['text']} {e['text']}"
            prev["bbox_paper_mm"] = [min(pb[0], b[0]), pb[1], max(pb[2], b[2]), b[3]]
        else:
            out.append(e)
    return out + [dict(e) for e in english if e["vertical"]]


KHMER_PRECEDES_PENALTY_MM = 3.0


def pairing_score(e_box: list[float], k_box: list[float]) -> float:
    """Box gap, penalised when the Khmer span is right of / below the English.

    Source convention (sheets 01-03): Khmer precedes English - either to the left
    on the same line (plan labels) or on the line above (legend entries).
    """
    gap = bbox_gap(e_box, k_box)
    k_after = k_box[0] >= e_box[2] - 0.5 or k_box[1] >= e_box[3] - 0.5
    return gap + (KHMER_PRECEDES_PENALTY_MM if k_after else 0.0)


def _pair_labels(labels: dict, max_gap_mm: float = 6.0) -> list[dict]:
    """Pair each English area label with its legacy-Khmer counterpart."""
    pairs = []
    kh = labels.get("khmer_legacy_raw", [])
    for e in merge_stacked_labels(labels.get("english", [])):
        if e["size_pt"] < 6.0 or e["size_pt"] > 7.6 or e["text"] in ("Slope",):
            continue
        best, bd = None, max_gap_mm
        for k in kh:
            d = pairing_score(e["bbox_paper_mm"], k["bbox_paper_mm"])
            if d < bd:
                best, bd = k, d
        pairs.append({"english": e["text"], "english_status": "SOURCE",
                      "khmer_legacy_raw": best["raw"] if best else None,
                      "khmer_font": best["font"] if best else None,
                      "khmer_unicode": None, "khmer_status": "UNRESOLVED",
                      "pairing": "box gap %.1f mm" % bd if best else "no Khmer span within %.0f mm" % max_gap_mm,
                      "pairing_status": "INFERRED",
                      "pairing_confidence": 0.0 if not best else 0.85 if bd <= 2.0 else 0.6 if bd <= 4.0 else 0.3,
                      "paper_bbox_mm": e["bbox_paper_mm"],
                      "register_refs": ["A-070"]})
    return pairs


BUILDING_PARTS = {"production_building_roof", "air_compressor_strip_west", "south_canopy_strip",
                  "east_annex", "office_building"}


def site_facilities(a: dict) -> list[dict]:
    p1 = a["site"]["facilities_page1_model_mm"]
    p2 = a["site"]["facilities_page2_model_mm"]
    rows = []
    for name in sorted((set(p1) | set(p2)) - BUILDING_PARTS):
        src = p2.get(name) or p1[name]
        sheet = "02" if name in p2 else "01"
        w, d = round_to(src["width"]), round_to(src["depth"])
        rows.append({
            "key": name, "number": None, "number_status": "UNRESOLVED",
            "x0_mm": round_to(src["x0"], 50), "y0_mm": round_to(src["y0"], 50),
            "width_mm": w, "depth_mm": d,
            "scaled_from_sheet": sheet, "scaled_size_mm": [src["width"], src["depth"]],
            "status": "INFERRED", "register_refs": ["A-081", "A-082", "A-085"],
        })
    return rows


def build(a: dict) -> dict:
    g = a["production_grid"]["grid_from_dimensions"]
    xl = [str(i) for i in range(1, g["x"]["bays"] + 2)]
    yl = Y_LABELS_NO_IO[: g["y"]["bays"] + 1]
    gxa = grid_axis(g["x"]["grid_expression_mm"], xl, "SOURCE", "A-001")
    gya = grid_axis(g["y"]["grid_expression_mm"], yl, "SOURCE", "A-001")
    gx = [l["coord_mm"] for l in gxa["lines"]]
    gy = [l["coord_mm"] for l in gya["lines"]]
    sc = a["production_grid"]["square_column_symbols_300"]
    missing = sorted({round_to(m, 100) for ln in sc["lines"] for m in ln["missing_model_y_mm"]})
    cols = columns(gx, gy, xl, yl, missing)
    walls = perimeter_walls(cols, gx, gy)
    p1 = a["site"]["facilities_page1_model_mm"]

    def env(key: str, name: str, refs: list[str], **fixed: Any) -> dict:
        r = p1[key]
        return {"name": name, "x0_mm": r["x0"], "y0_mm": r["y0"], "width_mm": r["width"], "depth_mm": r["depth"],
                "status": "INFERRED", "method": "scaled sheet 01, registered via roof", "register_refs": refs, **fixed}

    labels2 = a["labels"]["2"]
    return {
        "project": {"name": "Sein Together (Cambodia) Co., Ltd.", "units": "mm", "language": ["km", "en"],
                    "model_frame": a["production_grid"]["model_origin"]["_def"]},
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gate": "B - geometry proposal (NOT APPROVED; do not issue)",
        "production_building": {
            "grid_x": gxa, "grid_y": gya,
            "overall_mm": [gx[-1], gy[-1]], "overall_status": "SOURCE",
            "columns": cols,
            "columns_omitted": {"interior": "UNRESOLVED (A-012)",
                                "gable_positions_skipped_y_mm": missing, "reason": "A-013"},
            "walls": walls,
            "annexes": [
                {**env("air_compressor_strip_west", "West annex (canteen/toilets/services)", ["A-004"]),
                 "width_mm": 16500, "width_status": "SOURCE", "x0_mm": -16500},
                env("south_canopy_strip", "South canopy / loading area", ["A-005"]),
                env("east_annex", "East annex (toilets)", ["A-005"]),
                {"name": "North strip", "depth_mm_scaled": 3100, "status": "UNRESOLVED", "register_refs": ["A-005"]},
            ],
            "doors": {"status": "UNRESOLVED", "register_refs": ["A-021", "A-030", "A-031"],
                      "labelled_in_source": ["Unloading Door", "Loading Door"]},
            "exits": {"status": "UNRESOLVED", "register_refs": ["A-040", "A-041"]},
            "evacuation_routes": {"status": "UNRESOLVED", "register_refs": ["A-050"]},
            "area_labels": _pair_labels(labels2),
            "room_tags_in_source": labels2["room_tags"],
        },
        "office_building": {
            **env("office_building", "Office building", ["A-060"]),
            "grid_x_expression_mm": "4000 + 5@9000", "grid_y_expression_mm": "11000 + 2100",
            "size_status": "SOURCE (sheet 03, 1/200)", "position_status": "INFERRED (sheet 01)",
            "width_mm": 49000, "depth_mm": 13100,
            "partition_mm": 100, "partition_status": "DEFAULT",
        },
        "site": {
            "boundary": {"vertices_mm": a["site"]["boundary_page1"]["vertices_model_mm"],
                         "status": "INFERRED", "register_refs": ["A-080"]},
            "gate_opening_mm": a["site"]["boundary_page1"]["gate_gap_model_mm"],
            "gate_status": "INFERRED", "facilities": site_facilities(a),
            "roof": {"representation": "ribbed metal sheet, ridge E-W", "status": "INFERRED", "register_refs": ["A-087"]},
        },
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    a = json.loads(AUDIT.read_text(encoding="utf-8"))
    model = build(a)
    OUT.write_text(json.dumps(model, indent=2, ensure_ascii=False), encoding="utf-8")
    pb = model["production_building"]
    log.info("Wrote %s: %d columns, %d wall spans, %d site facilities, %d area labels", OUT,
             len(pb["columns"]), len(pb["walls"]), len(model["site"]["facilities"]), len(pb["area_labels"]))


if __name__ == "__main__":
    main()
