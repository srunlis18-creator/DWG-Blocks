"""Stage-2 QC: re-read the written DXF and check it against the typed model.

Checks are severity-ranked; unresolved register items are reported, never 'passed'.

Usage (project root):  .venv\\Scripts\\python -m ENGINE.qc.dxf_checks
Writes OUTPUT/QC/stage2_dxf_qc.json and OUTPUT/PREVIEW/stage2_dxf_preview.png
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import ezdxf
from ezdxf.document import Drawing

from ENGINE.dxf_writer import standards as S
from ENGINE.dxf_writer.shapes import bbox, overlap_area
from ENGINE.dxf_writer.writer import DEFAULT_OUT
from ENGINE.model.loader import blocking_refs, load
from ENGINE.model.schema import ProductionBuilding

log = logging.getLogger("qc")
ROOT = Path(__file__).resolve().parents[2]
QC_OUT = ROOT / "OUTPUT" / "QC" / "stage2_dxf_qc.json"
PREVIEW = ROOT / "OUTPUT" / "PREVIEW" / "stage2_dxf_preview.png"
TOL = 0.5  # mm


@dataclass
class Check:
    name: str
    severity: str            # CRITICAL / MAJOR / MINOR / INFO
    passed: bool
    detail: str = ""
    data: dict = field(default_factory=dict)


def _xdata(e) -> tuple[str, str, str] | None:
    if not e.has_xdata(S.APPID):
        return None
    vals = [t.value for t in e.get_xdata(S.APPID)]
    return vals[0], vals[1], vals[2]


def _polys(doc: Drawing, layer: str) -> dict[str, list[tuple[float, float]]]:
    out = {}
    for e in doc.modelspace().query(f'LWPOLYLINE[layer=="{layer}"]'):
        x = _xdata(e)
        out[x[0] if x else f"untagged-{e.dxf.handle}"] = [(p[0], p[1]) for p in e.get_points("xy")]
    return out


def run_checks(doc: Drawing, model: ProductionBuilding, register: dict) -> list[Check]:
    checks: list[Check] = []
    msp = doc.modelspace()

    auditor = doc.audit()
    checks.append(Check("dxf_audit", "CRITICAL", not auditor.has_errors,
                        f"{len(auditor.errors)} errors, {len(auditor.fixes)} fixes"))

    checks.append(Check("units_mm", "CRITICAL", doc.header.get("$INSUNITS") == 4 and doc.header.get("$MEASUREMENT") == 1,
                        f"$INSUNITS={doc.header.get('$INSUNITS')} $MEASUREMENT={doc.header.get('$MEASUREMENT')}"))

    layers_used = Counter(e.dxf.layer for e in msp)
    unknown = sorted(set(layers_used) - set(S.LAYERS) - {"0"})
    checks.append(Check("layers_known", "MAJOR", not unknown, f"unknown layers: {unknown}", dict(layers_used)))
    on_zero = layers_used.get("0", 0)
    checks.append(Check("nothing_on_layer_0", "MINOR", on_zero == 0, f"{on_zero} entities on layer 0"))

    n_grid = len(model.grid_x.lines) + len(model.grid_y.lines)
    grid_lines = msp.query('LINE[layer=="S-GRID"]')
    checks.append(Check("grid_line_count", "MAJOR", len(grid_lines) == n_grid, f"{len(grid_lines)} drawn / {n_grid} model"))
    bubbles = msp.query('CIRCLE[layer=="S-GRID-BUBL"]')
    checks.append(Check("grid_bubbles_both_ends", "MINOR", len(bubbles) == 2 * n_grid, f"{len(bubbles)} bubbles"))
    circ = [(b.dxf.center.x, b.dxf.center.y, b.dxf.radius) for b in bubbles]
    touching = sum(1 for i, a in enumerate(circ) for b in circ[i + 1:]
                   if ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 < a[2] + b[2] - TOL)
    checks.append(Check("grid_bubbles_do_not_overlap", "MAJOR", touching == 0, f"{touching} overlapping pairs"))

    gx, gy = set(model.grid_x.coords), set(model.grid_y.coords)
    off_grid = []
    for ln in grid_lines:
        s, e = ln.dxf.start, ln.dxf.end
        c = s.x if abs(s.x - e.x) < TOL else s.y
        if not any(abs(c - g) < TOL for g in (gx if abs(s.x - e.x) < TOL else gy)):
            off_grid.append(round(c, 1))
    checks.append(Check("grid_lines_on_model_coords", "CRITICAL", not off_grid, f"off-grid: {off_grid}"))

    dims = msp.query('DIMENSION[layer=="S-GRID-DIMS"]')
    meas = sorted(round(d.get_measurement()) for d in dims)
    expected = sorted([round(b - a) for c in (model.grid_x.coords, model.grid_y.coords) for a, b in zip(c, c[1:])]
                      + [round(model.grid_x.coords[-1] - model.grid_x.coords[0]),
                         round(model.grid_y.coords[-1] - model.grid_y.coords[0])])
    checks.append(Check("grid_dimensions_match", "MAJOR", meas == expected,
                        f"{len(meas)} dims; totals {[m for m in meas if m > 20000]}"))

    cols = {**_polys(doc, "S-COLS-CONC"), **_polys(doc, "S-COLS-STEL")}
    walls = _polys(doc, "A-WALL-EXTR")
    checks.append(Check("column_count", "MAJOR", len(cols) == len(model.columns), f"{len(cols)} / {len(model.columns)}"))
    checks.append(Check("wall_count", "MAJOR", len(walls) == len(model.walls), f"{len(walls)} / {len(model.walls)}"))

    mis = []
    for c in model.columns:
        b = bbox(cols.get(c.id, [(0, 0)]))
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if abs(cx - c.x_mm) > TOL or abs(cy - c.y_mm) > TOL or c.x_mm not in gx or c.y_mm not in gy:
            mis.append(c.id)
    checks.append(Check("columns_on_grid_intersections", "CRITICAL", not mis, f"misplaced: {mis}"))

    clashes = [(w, c) for w, wp in walls.items() for c, cp in cols.items() if overlap_area(bbox(wp), bbox(cp)) > 1.0]
    checks.append(Check("wall_column_clash", "CRITICAL", not clashes, f"{len(clashes)} overlaps", {"pairs": clashes[:20]}))

    gaps = []
    for w in model.walls:
        wb = bbox(walls.get(w.id, [(0, 0)]))
        for end in (w.start_mm, w.end_mm):
            touching = [c for c, cp in cols.items()
                        if (lambda b: b[0] - TOL <= end[0] <= b[2] + TOL and b[1] - TOL <= end[1] <= b[3] + TOL)(bbox(cp))]
            if not touching:
                gaps.append(f"{w.id}@{end}")
        if abs((wb[3] - wb[1] if w.along_x else wb[2] - wb[0]) - w.thickness_mm) > TOL:
            gaps.append(f"{w.id}: thickness")
    checks.append(Check("walls_end_at_column_faces", "MAJOR", not gaps, f"{len(gaps)} wall ends not at a column face",
                        {"items": gaps[:20]}))

    hatches = Counter(e.dxf.layer for e in msp.query("HATCH"))
    checks.append(Check("every_member_hatched", "MINOR",
                        hatches.get("A-WALL-EXTR-PATT", 0) == len(model.walls)
                        and hatches.get("S-COLS-CONC-PATT", 0) + hatches.get("S-COLS-STEL-PATT", 0) == len(model.columns),
                        str(dict(hatches))))

    untagged = [e.dxftype() for e in msp if e.dxf.layer.startswith(("S-COLS", "A-WALL", "S-GRID-BUBL"))
                and e.dxftype() in ("LWPOLYLINE", "HATCH", "CIRCLE") and _xdata(e) is None]
    checks.append(Check("provenance_xdata", "MAJOR", not untagged, f"{len(untagged)} untagged member entities"))

    statuses = Counter(_xdata(e)[1] for e in msp if _xdata(e))
    open_refs = blocking_refs(model, register)
    checks.append(Check("register_items_open", "CRITICAL", not open_refs,
                        "UNRESOLVED - blocks issue: " + ", ".join(open_refs) if open_refs else "all approved",
                        {"entity_status_counts": dict(statuses)}))
    checks.append(Check("drafting_standard_from_template", "MAJOR", False,
                        "Layers/hatch/dimstyle are PROPOSED placeholders - no template supplied (A-022, A-090)"))
    return checks


def render_preview(doc: Drawing, out: Path,
                   window: tuple[float, float, float, float] | None = None, dpi: int = 150) -> None:
    """Render the saved DXF with ezdxf's own drawing backend (what is in the file, not the model)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    fig = plt.figure(figsize=(16.5, 11.7), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(lineweight_scaling=0.6, background_policy=BackgroundPolicy.WHITE)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    if window:
        ax.set_xlim(window[0], window[2])
        ax.set_ylim(window[1], window[3])
    ax.set_aspect("equal")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("ezdxf").setLevel(logging.WARNING)
    model, register = load()
    doc = ezdxf.readfile(DEFAULT_OUT)
    checks = run_checks(doc, model, register)
    order = {"CRITICAL": 0, "MAJOR": 1, "MINOR": 2, "INFO": 3}
    checks.sort(key=lambda c: (c.passed, order[c.severity]))
    report = {"dxf": str(DEFAULT_OUT.relative_to(ROOT)),
              "summary": {"failed": sum(not c.passed for c in checks), "passed": sum(c.passed for c in checks),
                          "issue_ready": all(c.passed for c in checks)},
              "checks": [asdict(c) for c in checks]}
    QC_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for c in checks:
        log.info("%-4s %-8s %-34s %s", "PASS" if c.passed else "FAIL", c.severity, c.name, c.detail)
    render_preview(doc, PREVIEW)
    detail = PREVIEW.with_name("stage2_dxf_detail_SW_corner.png")
    render_preview(doc, detail, window=(-2500, -1800, 11000, 8000))
    east = PREVIEW.with_name("stage2_dxf_detail_east_dims.png")
    render_preview(doc, east, window=(138000, -2000, 160000, 13000))
    log.info("Wrote %s, %s, %s and %s", QC_OUT, PREVIEW, detail, east)


if __name__ == "__main__":
    main()
