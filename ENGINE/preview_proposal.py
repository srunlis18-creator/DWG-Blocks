"""Render Gate-B previews of the geometry proposal.

Outputs (OUTPUT/PREVIEW/):
  proposal_site_and_building.png  - model-space plot coloured by status
  overlay_sheet02.png             - proposal grid/columns/walls over the source sheet 02
  overlay_sheet01.png             - proposal boundary/facilities over the source sheet 01

Usage (project root):  .venv\\Scripts\\python -m ENGINE.preview_proposal
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pymupdf  # noqa: E402

log = logging.getLogger("preview")
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "DATA" / "geometry_proposal.json"
AUDIT = ROOT / "DATA" / "pdf_audit.json"
OUT_DIR = ROOT / "OUTPUT" / "PREVIEW"

STATUS_COLOR = {"SOURCE": "#1b7f3b", "APPROVED": "#1f4fbf", "DEFAULT": "#e08a00",
                "INFERRED": "#c2188a", "UNRESOLVED": "#d62828"}


def _legend(ax) -> None:
    ax.legend(handles=[mpatches.Patch(color=c, label=s) for s, c in STATUS_COLOR.items()],
              loc="upper right", fontsize=7, title="status", title_fontsize=7)


def plot_model(model: dict, out: Path) -> None:
    pb = model["production_building"]
    fig, ax = plt.subplots(figsize=(16.5, 11.7), dpi=110)
    gx = [l["coord_mm"] for l in pb["grid_x"]["lines"]]
    gy = [l["coord_mm"] for l in pb["grid_y"]["lines"]]
    ext = 4000
    for l in pb["grid_x"]["lines"]:
        x = l["coord_mm"]
        ax.plot([x, x], [gy[0] - ext, gy[-1] + ext], color="#888", lw=0.4, ls=(0, (8, 3, 1, 3)))
        ax.add_patch(mpatches.Circle((x, gy[-1] + ext + 900), 900, fill=False, ec=STATUS_COLOR["UNRESOLVED"], lw=0.6))
        ax.text(x, gy[-1] + ext + 900, l["label"], ha="center", va="center", fontsize=6)
    for l in pb["grid_y"]["lines"]:
        y = l["coord_mm"]
        ax.plot([gx[0] - ext - 17000, gx[-1] + ext], [y, y], color="#888", lw=0.4, ls=(0, (8, 3, 1, 3)))
        ax.add_patch(mpatches.Circle((gx[-1] + ext + 900, y), 900, fill=False, ec=STATUS_COLOR["UNRESOLVED"], lw=0.6))
        ax.text(gx[-1] + ext + 900, y, l["label"], ha="center", va="center", fontsize=6)
    for w in pb["walls"]:
        (x0, y0), (x1, y1), t = w["start_mm"], w["end_mm"], w["thickness_mm"]
        if y0 == y1:
            ax.add_patch(mpatches.Rectangle((x0, y0 - t / 2), x1 - x0, t, color=STATUS_COLOR[w["status"]], lw=0))
        else:
            ax.add_patch(mpatches.Rectangle((x0 - t / 2, y0), t, y1 - y0, color=STATUS_COLOR[w["status"]], lw=0))
    for c in pb["columns"]:
        w, d = c["size_mm"]
        if c["type"] == "STEEL_H" and c["x_mm"] in (gx[0], gx[-1]) and c["y_mm"] not in (gy[0], gy[-1]):
            w, d = d, w
        ax.add_patch(mpatches.Rectangle((c["x_mm"] - w / 2, c["y_mm"] - d / 2), w, d,
                                        color=STATUS_COLOR[c["type_status"]], lw=0))
    for a in pb["annexes"]:
        if "x0_mm" in a:
            ax.add_patch(mpatches.Rectangle((a["x0_mm"], a["y0_mm"]), a["width_mm"], a["depth_mm"], fill=False,
                                            ec=STATUS_COLOR[a.get("status", "INFERRED")], lw=0.8, ls="--"))
            ax.text(a["x0_mm"] + 500, a["y0_mm"] + 500, a["name"], fontsize=6, color=STATUS_COLOR["INFERRED"])
    ob = model["office_building"]
    ax.add_patch(mpatches.Rectangle((ob["x0_mm"], ob["y0_mm"]), ob["width_mm"], ob["depth_mm"], fill=False,
                                    ec=STATUS_COLOR["INFERRED"], lw=1.0, ls="--"))
    ax.text(ob["x0_mm"] + 500, ob["y0_mm"] + 500, "Office building (size SOURCE, position INFERRED)", fontsize=6)
    site = model["site"]
    bx, by = zip(*site["boundary"]["vertices_mm"])
    ax.plot(bx, by, color=STATUS_COLOR["INFERRED"], lw=1.4)
    for f in site["facilities"]:
        ax.add_patch(mpatches.Rectangle((f["x0_mm"], f["y0_mm"]), f["width_mm"], f["depth_mm"], fill=False,
                                        ec=STATUS_COLOR["INFERRED"], lw=0.9))
        ax.text(f["x0_mm"] + f["width_mm"] / 2, f["y0_mm"] + f["depth_mm"] / 2,
                f"{f['key']}\n{f['width_mm']}x{f['depth_mm']}", ha="center", va="center", fontsize=5)
    ax.set_aspect("equal")
    ax.set_title("GATE B PROPOSAL - NOT APPROVED - Sein Together (Cambodia)\n"
                 "model mm, origin = grid 1/A; grid labels, wall alignment, column types, site positions pending approval",
                 fontsize=9)
    ax.tick_params(labelsize=6)
    _legend(ax)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    log.info("Wrote %s", out)


def _page_image(pdf: Path, page: int, dpi: int) -> np.ndarray:
    doc = pymupdf.open(pdf)
    pix = doc[page - 1].get_pixmap(dpi=dpi)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)


def overlay_sheet02(model: dict, audit: dict, out: Path, dpi: int = 150) -> None:
    img = _page_image(ROOT / audit["source_pdf"], 2, dpi)
    ox, oy = audit["production_grid"]["model_origin"]["paper_mm"]
    s = audit["production_grid"]["model_origin"]["scale"]
    k = dpi / 25.4

    def px(x: float, y: float) -> tuple[float, float]:
        return (ox + x / s) * k, (oy - y / s) * k

    fig, ax = plt.subplots(figsize=(img.shape[1] / 100, img.shape[0] / 100), dpi=100)
    ax.imshow(img, alpha=0.55)
    pb = model["production_building"]
    gy = [l["coord_mm"] for l in pb["grid_y"]["lines"]]
    gx = [l["coord_mm"] for l in pb["grid_x"]["lines"]]
    for x in gx:
        ax.plot(*zip(px(x, gy[0] - 2000), px(x, gy[-1] + 2000)), color="#1f4fbf", lw=0.6)
    for y in gy:
        ax.plot(*zip(px(gx[0] - 2000, y), px(gx[-1] + 2000, y)), color="#1f4fbf", lw=0.6)
    for c in pb["columns"]:
        cx, cy = px(c["x_mm"], c["y_mm"])
        ax.plot(cx, cy, marker="s", ms=3, mfc="none", mec=STATUS_COLOR[c["type_status"]], mew=0.8)
    for f in model["site"]["facilities"]:
        x0, y1 = px(f["x0_mm"], f["y0_mm"] + f["depth_mm"])
        ax.add_patch(mpatches.Rectangle((x0, y1), f["width_mm"] / s * k, f["depth_mm"] / s * k,
                                        fill=False, ec=STATUS_COLOR["INFERRED"], lw=1.0))
    ax.set_axis_off()
    ax.set_title("Overlay: proposal (blue grid, coloured columns, magenta facilities) on source sheet 02", fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    log.info("Wrote %s", out)


def overlay_sheet01(model: dict, audit: dict, out: Path, dpi: int = 150) -> None:
    img = _page_image(ROOT / audit["source_pdf"], 1, dpi)
    roof = audit["site"]["facilities_page1_model_mm"]["production_building_roof"]["paper_bbox_mm"]
    ohx, ohy = audit["site"]["page1_registration"]["assumed_overhang_mm"]
    s = float(audit["title_blocks"]["1"]["scale_denominator"]["value"])
    k = dpi / 25.4

    def px(x: float, y: float) -> tuple[float, float]:
        return (roof[0] + (x + ohx) / s) * k, (roof[3] - (y + ohy) / s) * k

    fig, ax = plt.subplots(figsize=(img.shape[1] / 100, img.shape[0] / 100), dpi=100)
    ax.imshow(img, alpha=0.55)
    bx, by = zip(*(px(*v) for v in model["site"]["boundary"]["vertices_mm"]))
    ax.plot(bx, by, color="#1f4fbf", lw=1.0)
    for f in model["site"]["facilities"]:
        x0, y1 = px(f["x0_mm"], f["y0_mm"] + f["depth_mm"])
        ax.add_patch(mpatches.Rectangle((x0, y1), f["width_mm"] / s * k, f["depth_mm"] / s * k,
                                        fill=False, ec=STATUS_COLOR["INFERRED"], lw=1.0))
    ax.set_axis_off()
    ax.set_title("Overlay: proposal boundary (blue) and facilities positioned from sheet 02 (magenta) on source sheet 01",
                 fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    log.info("Wrote %s", out)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    plot_model(model, OUT_DIR / "proposal_site_and_building.png")
    overlay_sheet02(model, audit, OUT_DIR / "overlay_sheet02.png")
    overlay_sheet01(model, audit, OUT_DIR / "overlay_sheet01.png")


if __name__ == "__main__":
    main()
