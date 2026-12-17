"""Stage-1 PDF audit orchestrator.

Usage (from project root):
    .venv\\Scripts\\python -m ENGINE.pdf_audit.audit
Writes DATA/pdf_audit.json and OUTPUT/QC/pdf_audit.log.
"""
from __future__ import annotations

import argparse
import json
import logging
import statistics
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path

import pymupdf

from . import columns as colmod
from . import dimensions as dimmod
from . import site as sitemod
from .evidence import BBox, PaperToModel, Status
from .pdf_reader import open_pdf, page_inventory, text_spans, title_block_fields
from .vectors import axis_segments

log = logging.getLogger("pdf_audit")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PDF = ROOT / "INPUT" / "PDF" / "Sein Together (Cambodia) Co.,ltd_R01.pdf"
DEFAULT_OBS = ROOT / "DATA" / "visual_observations.json"
DEFAULT_OUT = ROOT / "DATA" / "pdf_audit.json"
DEFAULT_LOG = ROOT / "OUTPUT" / "QC" / "pdf_audit.log"


def _sheet_scales(spans, inventory) -> dict[int, dict]:
    out = {}
    for pg in inventory:
        fields = title_block_fields(spans, pg["page"], pg["height_mm"])
        out[pg["page"]] = {f.key: f.to_dict() for f in fields}
    return out


def _labels(spans) -> dict[int, dict]:
    res: dict[int, dict] = {}
    for page, grp in groupby(sorted(spans, key=lambda s: s.page), key=lambda s: s.page):
        grp = list(grp)
        english = [s for s in grp if not s.legacy_khmer and not s.text.isdigit() and len(s.text) > 1]
        khmer = [s for s in grp if s.legacy_khmer]
        res[page] = {
            "english": [{"text": s.text, "bbox_paper_mm": s.bbox.rounded(), "vertical": s.vertical,
                         "size_pt": s.size_pt} for s in english],
            "khmer_legacy_raw": [{"raw": s.text, "font": s.font, "bbox_paper_mm": s.bbox.rounded(),
                                  "lossy": "�" in s.text} for s in khmer],
            "room_tags": sorted({s.text for s in grp if s.text.isdigit() and len(s.text) <= 2
                                 and not s.legacy_khmer and s.bbox.y0 < 215}),
        }
    return res


def _longest_run(chain: dimmod.DimChain) -> tuple[int, int, int]:
    """(start index, length, value) of the longest run of equal values."""
    best = (0, 0, 0)
    i = 0
    for v, g in groupby(chain.values):
        n = len(list(g))
        if n > best[1]:
            best = (i, n, v)
        i += n
    return best


def _grid_from_chains(chains: list[dimmod.DimChain], scale: float) -> dict:
    """Pick the main X and Y grid chains (longest equal-value runs)."""
    grid = {}
    for axis in ("x", "y"):
        cand = [c for c in chains if c.axis == axis and len(c.dims) > 2]
        if not cand:
            continue
        c = max(cand, key=lambda ch: _longest_run(ch)[1])
        start, n, v = _longest_run(c)
        run = c.dims[start:start + n]
        grid[axis] = {
            "chain_expression_mm": c.expression,
            "grid_expression_mm": f"{n}@{v}",
            "bays": n, "bay_mm": v, "total_mm": n * v,
            "first_ext_paper_mm": run[0].ext_a, "last_ext_paper_mm": run[-1].ext_b,
            "measured_total_mm": round((run[-1].ext_b - run[0].ext_a) * scale, 1)
            if run[0].ext_a is not None and run[-1].ext_b is not None else None,
            "other_dims_in_chain_mm": [d.value_mm for j, d in enumerate(c.dims) if not start <= j < start + n],
        }
    return grid


def run_audit(pdf: Path = DEFAULT_PDF, obs_path: Path = DEFAULT_OBS) -> dict:
    doc: pymupdf.Document = open_pdf(pdf)
    obs = json.loads(obs_path.read_text(encoding="utf-8"))
    inventory = page_inventory(doc)
    spans = text_spans(doc)
    titles = _sheet_scales(spans, inventory)

    result: dict = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_pdf": str(pdf.relative_to(ROOT)) if pdf.is_relative_to(ROOT) else str(pdf),
        "pdf_metadata": {k: v for k, v in doc.metadata.items() if v},
        "pages": inventory,
        "title_blocks": titles,
        "labels": _labels(spans),
        "dimension_chains": {}, "overall_checks": {}, "scale_calibration": {},
    }

    for pg in inventory:
        p = pg["page"]
        scale_ev = titles[p].get("scale_denominator")
        if not scale_ev:
            log.error("Page %d: no written scale found - dimensions not calibrated", p)
            continue
        scale = float(scale_ev["value"])
        segs = axis_segments(doc, p)
        chains = [sub for c in dimmod.group_chains(dimmod.dimension_spans(spans, p))
                  for sub in dimmod.split_noncontiguous(dimmod.calibrate_chain(c, segs, scale))]
        result["dimension_chains"][p] = [dimmod.chain_to_dict(c) for c in chains]
        result["overall_checks"][p] = dimmod.find_overall_checks(chains)
        ratios = [d.ratio for c in chains for d in c.dims if d.ratio is not None]
        outliers = [{"value_mm": d.value_mm, "measured_model_mm": d.measured_model_mm, "ratio": round(d.ratio, 4)}
                    for c in chains for d in c.dims if d.ratio is not None and abs(d.ratio - 1) > 0.005]
        unmatched = [d.value_mm for c in chains for d in c.dims if d.ratio is None]
        result["scale_calibration"][p] = {
            "written_scale": f"1/{int(scale)}",
            "dims_measured": len(ratios), "dims_unmatched": unmatched,
            "median_ratio": round(statistics.median(ratios), 4) if ratios else None,
            "outliers_over_0.5pct": outliers,
            "status": Status.SOURCE.value if ratios and abs(statistics.median(ratios) - 1) < 0.005
            else Status.UNRESOLVED.value,
        }
        if p == 2:
            result["production_grid"] = _production_grid(doc, chains, scale)
        if p == 3:
            result["office_building_dims"] = {"chains": [c.expression for c in chains]}

    result["site"] = _site(doc, obs, titles, result.get("production_grid"))
    return result


def _production_grid(doc, chains, scale: float) -> dict:
    grid = _grid_from_chains(chains, scale)
    cols = colmod.detect_square_columns(doc, 2, 300, scale)
    vlines = colmod.column_lines(cols, "x")
    pitch_y = grid.get("y", {}).get("bay_mm", 0) / scale
    for ln in vlines:
        ln["missing_on_pitch_paper_mm"] = colmod.missing_positions(ln["members_along_paper_mm"], pitch_y)
    ox = grid["x"]["first_ext_paper_mm"]
    oy = grid["y"]["last_ext_paper_mm"]
    t = PaperToModel(scale, ox, oy)
    for ln in vlines:
        ln["model_x_mm"] = round(t.point(ln["position_paper_mm"], 0)[0])
        ln["model_y_mm"] = [round(t.point(0, v)[1]) for v in ln["members_along_paper_mm"]]
        ln["missing_model_y_mm"] = [round(t.point(0, v)[1]) for v in ln["missing_on_pitch_paper_mm"]]
    return {
        "grid_from_dimensions": grid,
        "model_origin": {"_def": "model (0,0) = west grid line x south grid line; x east, y north (assumes sheet top = north, UNRESOLVED)",
                         "paper_mm": [ox, oy], "scale": scale},
        "square_column_symbols_300": {"count": len(cols), "lines": vlines,
                                      "measured_symbol_model_mm": [round(cols[0].width * scale), round(cols[0].height * scale)] if cols else None},
    }


def _site(doc, obs: dict, titles: dict, prod: dict | None) -> dict:
    out: dict = {}
    s1 = float(titles[1]["scale_denominator"]["value"])
    s2 = float(titles[2]["scale_denominator"]["value"])
    rects1 = sitemod.snap_rects(doc, 1, obs["facility_rects"]["1"])
    rects2 = sitemod.snap_rects(doc, 2, obs["facility_rects"]["2"])
    reg = obs["page1_registration"]
    t1, reg_info = sitemod.page1_transform(rects1[reg["roof_rect_key"]]["bbox"], s1, tuple(reg["grid_extent_mm"]))
    out["page1_registration"] = {**reg_info, "status": Status.INFERRED.value, "note": reg["_note"]}

    bnd = sitemod.boundary_and_gate(doc, 1)
    out["boundary_page1"] = {
        "vertices_paper_mm": bnd["vertices_paper_mm"],
        "vertices_model_mm": [[round(c) for c in t1.point(*v)] for v in bnd["vertices_paper_mm"]],
        "gate_gap": bnd["gate_gap_paper_mm"],
        "gate_gap_model_mm": round(bnd["gate_gap_paper_mm"]["length_paper_mm"] * s1) if bnd["gate_gap_paper_mm"] else None,
        "status": Status.INFERRED.value, "method": "red polyline, scaled 1/%d, registered via roof" % int(s1),
    }
    xs = [v[0] for v in bnd["vertices_paper_mm"]]
    ys = [v[1] for v in bnd["vertices_paper_mm"]]
    out["boundary_page1"]["overall_scaled_mm"] = [round((max(xs) - min(xs)) * s1), round((max(ys) - min(ys)) * s1)]

    def rect_table(rects, t):
        return {k: {**t.bbox(v["bbox"]), "method": v["method"], "iou": v["iou"],
                    "paper_bbox_mm": v["bbox"].rounded()} for k, v in rects.items()}

    out["facilities_page1_model_mm"] = rect_table(rects1, t1)
    if prod:
        o = prod["model_origin"]["paper_mm"]
        t2 = PaperToModel(s2, o[0], o[1])
        out["facilities_page2_model_mm"] = rect_table(rects2, t2)
        out["cross_sheet_comparison_p1_vs_p2"] = sitemod.compare_sheets(rects1, t1, rects2, t2)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage-1 PDF audit")
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--obs", type=Path, default=DEFAULT_OBS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    DEFAULT_LOG.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(DEFAULT_LOG, mode="w", encoding="utf-8"), logging.StreamHandler()])
    res = run_audit(args.pdf, args.obs)
    args.out.write_text(json.dumps(res, indent=2, ensure_ascii=False, default=lambda o: o.rounded() if isinstance(o, BBox) else str(o)),
                        encoding="utf-8")
    log.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
