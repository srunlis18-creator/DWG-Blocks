"""Load the Gate-B proposal into the typed model and apply register approvals.

Rule: an element's effective status is APPROVED only when *every* register item
it references is APPROVED; otherwise it keeps its own status.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from .schema import Column, GridAxis, GridLine, Marker, ProductionBuilding, SteelProfile, Status, Wall

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = ROOT / "DATA" / "geometry_proposal.json"
REGISTER = ROOT / "DATA" / "approval_register.json"


class IssueBlocked(RuntimeError):
    """Raised when final-issue output is requested with unresolved items."""


def _grid(axis: str, d: dict) -> GridAxis:
    # Spacing is SOURCE but labels are proposed: the grid as drawn is gated by both.
    refs = sorted({d["label_register_ref"], "A-002" if axis == "x" else "A-003"})
    return GridAxis(axis=axis, expression_mm=d["expression_mm"], status=Status(d["spacing_status"]),
                    register_refs=refs, lines=[GridLine(**l) for l in d["lines"]])


def _column(c: dict) -> Column:
    if c["type"] == "STEEL_H":
        web = "y" if c.get("orientation", "web perpendicular to wall") == "web perpendicular to wall" else "x"
        prof = SteelProfile(web_axis=web)
        return Column(id=c["id"], grid=tuple(c["grid"]), x_mm=c["x_mm"], y_mm=c["y_mm"], kind="STEEL_H",
                      profile=prof, status=Status(c["type_status"]), register_refs=c["register_refs"])
    return Column(id=c["id"], grid=tuple(c["grid"]), x_mm=c["x_mm"], y_mm=c["y_mm"], kind="CONCRETE",
                  size_mm=tuple(c["size_mm"]), status=Status(c["type_status"]), register_refs=c["register_refs"])


def from_proposal(proposal: dict) -> ProductionBuilding:
    pb = proposal["production_building"]
    gx, gy = _grid("x", pb["grid_x"]), _grid("y", pb["grid_y"])
    cols = [_column(c) for c in pb["columns"]]
    walls = [Wall(id=w["id"], side=w["side"], start_mm=tuple(w["start_mm"]), end_mm=tuple(w["end_mm"]),
                  thickness_mm=w["thickness_mm"], status=Status(w["status"]), register_refs=w["register_refs"])
             for w in pb["walls"]]
    markers: list[Marker] = []
    skipped = pb["columns_omitted"]["gable_positions_skipped_y_mm"]
    for y in skipped:
        for x in (gx.coords[0], gx.coords[-1]):
            markers.append(Marker(x_mm=x, y_mm=y, text="NO COLUMN SHOWN IN SOURCE - opening?", register_refs=["A-013"]))
    # Interior-columns flag: centre in x, 3/4 depth in y (mid-depth coincides with the skipped gable columns).
    cx, cy = (gx.coords[0] + gx.coords[-1]) / 2, gy.coords[0] + 0.75 * (gy.coords[-1] - gy.coords[0])
    markers.append(Marker(x_mm=cx, y_mm=cy, text="INTERIOR COLUMNS NOT SHOWN IN SOURCE", register_refs=["A-012"]))
    notes = ["Wall openings not cut (A-021)", "Layers/hatch/lineweights proposed - no template (A-022)",
             "Grid labels proposed (A-001)"]
    return ProductionBuilding(grid_x=gx, grid_y=gy, columns=cols, walls=walls, markers=markers, notes=notes)


def register_status(register: dict) -> dict[str, str]:
    return {i["id"]: i["status"] for i in register.get("items", [])}


def apply_register(model: ProductionBuilding, register: dict) -> ProductionBuilding:
    st = register_status(register)
    unknown = sorted({r for e in model.drawn() for r in e.register_refs if r not in st})
    if unknown:
        raise KeyError(f"Model references register items that do not exist: {unknown}")
    for e in model.drawn():
        approved = e.register_refs and all(st[r] == "APPROVED" for r in e.register_refs)
        e.effective_status = Status.APPROVED if approved else e.status
    return model


def blocking_refs(model: ProductionBuilding, register: dict) -> list[str]:
    """Register items referenced by drawn elements or markers that are not APPROVED."""
    st = register_status(register)
    blocking = {i["id"] for i in register["items"] if i.get("blocks_final_issue")}
    refs = {r for e in model.drawn() for r in e.register_refs} | {r for m in model.markers for r in m.register_refs}
    return sorted(r for r in refs if r in blocking and st.get(r) != "APPROVED")


def load(proposal_path: Path = PROPOSAL, register_path: Path = REGISTER) -> tuple[ProductionBuilding, dict]:
    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
    register = json.loads(register_path.read_text(encoding="utf-8"))
    model = apply_register(from_proposal(proposal), register)
    log.info("Model: %d columns, %d walls, %d markers; %d blocking refs open",
             len(model.columns), len(model.walls), len(model.markers), len(blocking_refs(model, register)))
    return model, register


def require_issue_ready(model: ProductionBuilding, register: dict) -> None:
    """Gate D: refuse final-issue generation while any referenced blocking item is open."""
    open_refs = blocking_refs(model, register)
    if open_refs:
        raise IssueBlocked(f"Final issue blocked - unresolved register items: {', '.join(open_refs)}")
