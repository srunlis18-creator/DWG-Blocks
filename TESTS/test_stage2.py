"""Stage 2: typed model, approval gate, DXF writer and DXF QC."""
from __future__ import annotations

import copy
import json

import ezdxf
import pytest
from pydantic import ValidationError

from ENGINE.approval_register import Item, merge_previous_answers
from ENGINE.dxf_writer.shapes import bbox, h_section, overlap_area
from ENGINE.dxf_writer.writer import bubble_radius, build
from ENGINE.model.loader import (PROPOSAL, REGISTER, IssueBlocked, apply_register, blocking_refs,
                                 from_proposal, require_issue_ready)
from ENGINE.model.schema import GridAxis, GridLine, SteelProfile, Status, Wall
from ENGINE.qc.dxf_checks import run_checks

needs_data = pytest.mark.skipif(not (PROPOSAL.is_file() and REGISTER.is_file()),
                                reason="run Stage-1 pipeline first (DATA/*.json missing)")


@pytest.fixture(scope="module")
def proposal() -> dict:
    return json.loads(PROPOSAL.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def register() -> dict:
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def _approve_all(register: dict) -> dict:
    r = copy.deepcopy(register)
    for i in r["items"]:
        i["status"], i["answer"] = "APPROVED", "test"
    return r


# ---------------------------------------------------------------- schema
def test_grid_axis_rejects_unsorted_and_duplicate_labels():
    with pytest.raises(ValidationError):
        GridAxis(axis="x", expression_mm="x", status=Status.SOURCE,
                 lines=[GridLine(label="1", coord_mm=9000), GridLine(label="2", coord_mm=0)])
    with pytest.raises(ValidationError):
        GridAxis(axis="x", expression_mm="x", status=Status.SOURCE,
                 lines=[GridLine(label="1", coord_mm=0), GridLine(label="1", coord_mm=9000)])


def test_steel_profile_and_wall_validation():
    with pytest.raises(ValidationError):
        SteelProfile(depth_mm=300, flange_mm=200, tw_mm=6, tf_mm=200)
    with pytest.raises(ValidationError):
        Wall(id="w", side="south", start_mm=(0, 0), end_mm=(100, 100), thickness_mm=200, status=Status.DEFAULT)


def test_h_section_extent_follows_web_axis():
    pts = h_section(0, 0, SteelProfile(web_axis="y"))
    assert len(pts) == 12
    assert bbox(pts) == (-100, -150, 100, 150)            # flange 200 along x, depth 300 along y
    assert bbox(h_section(0, 0, SteelProfile(web_axis="x"))) == (-150, -100, 150, 100)


def test_overlap_area():
    assert overlap_area((0, 0, 10, 10), (10, 0, 20, 10)) == 0.0   # touching faces do not clash
    assert overlap_area((0, 0, 10, 10), (5, 5, 15, 15)) == 25.0


# ---------------------------------------------------------------- register answers
def test_merge_previous_answers_keeps_user_input():
    items = [Item("A-001", "Grid", "t", "q"), Item("A-002", "Grid", "t", "q")]
    prev = {"items": [{"id": "A-001", "status": "APPROVED", "answer": "1..17 / A..S"},
                      {"id": "A-002", "status": "UNRESOLVED", "answer": None}]}
    assert merge_previous_answers(items, prev) == 1
    assert (items[0].status, items[0].answer) == ("APPROVED", "1..17 / A..S")
    assert items[1].status == "UNRESOLVED"
    with pytest.raises(ValueError):
        merge_previous_answers(items, {"items": [{"id": "A-001", "status": "OK", "answer": "x"}]})


# ---------------------------------------------------------------- model + gate
@needs_data
def test_model_counts_and_markers(proposal, register):
    m = apply_register(from_proposal(proposal), register)
    assert len(m.columns) == 62 and len(m.walls) == 62
    assert {c.kind for c in m.columns} == {"CONCRETE", "STEEL_H"}
    assert sorted(r for mk in m.markers for r in mk.register_refs) == ["A-012", "A-013", "A-013"]
    assert all(e.eff() != Status.APPROVED for e in m.drawn())


@needs_data
def test_approval_requires_every_ref(proposal, register):
    r = copy.deepcopy(register)
    for i in r["items"]:
        if i["id"] in ("A-020", "A-023"):               # walls also need A-021
            i["status"] = "APPROVED"
    m = apply_register(from_proposal(proposal), r)
    assert all(w.eff() == Status.DEFAULT for w in m.walls)
    for i in r["items"]:
        if i["id"] == "A-021":
            i["status"] = "APPROVED"
    m = apply_register(from_proposal(proposal), r)
    assert all(w.eff() == Status.APPROVED for w in m.walls)


@needs_data
def test_unknown_register_ref_is_an_error(proposal, register):
    r = copy.deepcopy(register)
    r["items"] = [i for i in r["items"] if i["id"] != "A-010"]
    with pytest.raises(KeyError):
        apply_register(from_proposal(proposal), r)


@needs_data
def test_issue_mode_blocked_and_writes_nothing(proposal, register, tmp_path):
    m = apply_register(from_proposal(proposal), register)
    out = tmp_path / "issue.dxf"
    with pytest.raises(IssueBlocked):
        build(m, register, out, mode="issue")
    assert not out.exists()


@needs_data
def test_issue_mode_allowed_when_everything_approved(proposal, register, tmp_path):
    r = _approve_all(register)
    m = apply_register(from_proposal(proposal), r)
    require_issue_ready(m, r)
    out = tmp_path / "issue.dxf"
    res = build(m, r, out, mode="issue")
    assert out.is_file() and res["open_blocking_refs"] == []


# ---------------------------------------------------------------- DXF + QC
@needs_data
def test_prototype_dxf_passes_geometry_qc(proposal, register, tmp_path):
    m = apply_register(from_proposal(proposal), register)
    out = tmp_path / "proto.dxf"
    build(m, register, out)
    doc = ezdxf.readfile(out)
    checks = {c.name: c for c in run_checks(doc, m, register)}
    failed = sorted(n for n, c in checks.items() if not c.passed)
    # Only the two governance checks may fail while the register is open.
    assert failed == ["drafting_standard_from_template", "register_items_open"]
    for must in ("dxf_audit", "columns_on_grid_intersections", "wall_column_clash",
                 "walls_end_at_column_faces", "grid_dimensions_match", "grid_bubbles_do_not_overlap"):
        assert checks[must].passed, checks[must].detail
    assert set(blocking_refs(m, register)) >= {"A-001", "A-011", "A-012", "A-013"}


@needs_data
def test_bubbles_fit_tightest_bay(proposal, register):
    m = apply_register(from_proposal(proposal), register)
    assert bubble_radius(m) <= 0.45 * 3600
