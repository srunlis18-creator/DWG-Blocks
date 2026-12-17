"""Render a block catalogue sheet (PNG) from a house-style DXF, so roles can be confirmed by eye.

Each block is drawn centred in its own cell and scaled to fit; the caption gives the block
name, its true size in mm and "far base" when its geometry sits away from the base point.
Temporary INSERTs are added to an in-memory copy only; nothing is saved.

Usage: python -m ENGINE.house_style.catalogue --dxf X.dxf --blocks "C1|column1|Exit" --out P.png
"""
from __future__ import annotations

import argparse
import logging
import math
from pathlib import Path

import ezdxf
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext  # noqa: E402
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration  # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend  # noqa: E402

from ENGINE.house_style.profile import block_geometry  # noqa: E402

log = logging.getLogger(__name__)
CELL = 1000.0                       # catalogue cell size in drawing units


def fit_insert(geom: dict, cell_x: float, cell_y: float, fill: float = 0.7) -> tuple[float, float, float]:
    """(x, y, scale) that puts a block's geometric centre at the cell centre, scaled to fit."""
    size = max(geom["width"], geom["height"], 1e-9)
    s = fill * CELL / size
    gx, gy = geom["geom_centre"]
    return cell_x - s * gx, cell_y - s * gy, s


def render(dxf: Path, names: list[str], out: Path, cols: int = 6, labels: dict[str, str] | None = None) -> Path:
    doc = ezdxf.readfile(dxf)
    msp = doc.modelspace()
    labels = labels or {}
    rows = math.ceil(len(names) / cols)
    inserts, captions = [], []
    for k, name in enumerate(names):
        geom = block_geometry(doc, name)
        cx, cy = (k % cols + 0.5) * CELL, -(k // cols + 0.5) * CELL
        if not geom.get("defined") or geom.get("empty"):
            captions.append((cx, cy, f"{name}\n(missing/empty)"))
            continue
        x, y, s = fit_insert(geom, cx, cy)
        inserts.append(msp.add_blockref(name, (x, y), dxfattribs={"xscale": s, "yscale": s, "layer": "0", "color": 7}))
        far = " far-base" if geom["far_from_base"] else ""
        role = f"\n{labels[name]}" if name in labels else ""
        captions.append((cx, cy, f"{name}\n{geom['width']:.0f}x{geom['height']:.0f}{far}{role}"))
    fig = plt.figure(figsize=(cols * 2.2, rows * 2.4))
    ax = fig.add_axes([0, 0, 1, 1])
    # draw_entities() renders against a dark model-space background, so ACI 7 / ByBlock
    # geometry came out white on the white sheet. Swap black and white explicitly.
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR_SWAP_BW)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_entities(inserts)
    for cx, cy, text in captions:
        ax.text(cx, cy - 0.42 * CELL, text, ha="center", va="top", fontsize=6.5)
        ax.add_patch(plt.Rectangle((cx - CELL / 2, cy - CELL / 2), CELL, CELL, fill=False, lw=0.3, ec="0.7"))
    ax.set_xlim(0, cols * CELL)
    ax.set_ylim(-rows * CELL - 0.25 * CELL, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)
    log.info("catalogue %s (%d blocks)", out, len(names))
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", type=Path, required=True)
    ap.add_argument("--blocks", required=True, help="names separated by |")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    render(a.dxf, a.blocks.split("|"), a.out)


if __name__ == "__main__":
    main()
