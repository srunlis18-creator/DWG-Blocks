"""Regression tests pinned to facts extracted from the Sein Together reference PDF.

These re-run the audit on the real file; they are skipped if the PDF is absent.
If one fails after a code change, the extractor has regressed - do not edit the
expected values unless the *source PDF* has changed.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ENGINE.approval_register import REQUIRED_SITE_FACILITIES, build_items
from ENGINE.geometry_proposal import build
from ENGINE.pdf_audit.audit import DEFAULT_OBS, DEFAULT_PDF, run_audit

pytestmark = pytest.mark.skipif(not DEFAULT_PDF.is_file(), reason="reference PDF not in INPUT/PDF")


@pytest.fixture(scope="module")
def audit() -> dict:
    # Round-trip through JSON so tests see exactly what DATA/pdf_audit.json would contain.
    from ENGINE.pdf_audit.evidence import BBox
    res = run_audit(DEFAULT_PDF, DEFAULT_OBS)
    return json.loads(json.dumps(res, default=lambda o: o.rounded() if isinstance(o, BBox) else str(o)))


def test_inventory(audit):
    assert [p["paper_detected"] for p in audit["pages"]] == ["A3", "A3", "A3"]
    assert {p: t["scale_denominator"]["value"] for p, t in audit["title_blocks"].items()} == {"1": 700, "2": 500, "3": 200}
    assert all(t["drawing_units"]["value"] == "mm" for t in audit["title_blocks"].values())


def test_production_grid(audit):
    g = audit["production_grid"]["grid_from_dimensions"]
    assert g["x"]["grid_expression_mm"] == "16@9000" and g["x"]["total_mm"] == 144000
    assert g["y"]["grid_expression_mm"] == "16@3600" and g["y"]["total_mm"] == 57600
    assert abs(g["x"]["measured_total_mm"] - 144000) < 50
    assert abs(g["y"]["measured_total_mm"] - 57600) < 50
    assert g["x"]["other_dims_in_chain_mm"] == [16500]


def test_overall_dimension_checks(audit):
    checks = [c for page in audit["overall_checks"].values() for c in page]
    assert all(c["match"] for c in checks)
    assert {c["overall_written_mm"] for c in checks} == {144000, 57600, 49000}


def test_scale_calibration_and_16500_outlier(audit):
    cal = audit["scale_calibration"]
    assert cal["2"]["status"] == "SOURCE" and abs(cal["2"]["median_ratio"] - 1) < 0.002
    assert cal["3"]["status"] == "SOURCE"
    assert cal["1"]["status"] == "UNRESOLVED"          # no written dims on the site plan
    assert any(o["value_mm"] == 16500 for o in cal["2"]["outliers_over_0.5pct"])


def test_gable_columns(audit):
    sc = audit["production_grid"]["square_column_symbols_300"]
    assert sc["count"] == 28
    assert [ln["model_x_mm"] for ln in sc["lines"]] == [0, pytest.approx(144000, abs=50)]
    for ln in sc["lines"]:
        assert [round(m, -2) for m in ln["missing_model_y_mm"]] == [28800]


def test_office_chains(audit):
    assert audit["office_building_dims"]["chains"].count("4000 + 5@9000") == 2
    assert audit["office_building_dims"]["chains"].count("11000 + 2100") == 2


def test_cross_sheet_frontage_offset_detected(audit):
    rows = {r["facility"]: r for r in audit["site"]["cross_sheet_comparison_p1_vs_p2"]}
    for name in ("security_post", "infirmary", "generator_room", "car_parking"):
        assert 4300 < rows[name]["delta_mm"]["y0"] < 4600       # systematic sheet-01 vs sheet-02 shift
        assert abs(rows[name]["delta_mm"]["width"]) < 50          # sizes agree


def test_khmer_legacy_spans_not_lossy(audit):
    spans = [k for p in audit["labels"].values() for k in p["khmer_legacy_raw"]]
    assert len(spans) > 150
    assert not any(k["lossy"] for k in spans)
    assert all(k["font"].startswith("Limon") for k in spans)


def test_register_integrity(audit):
    items = build_items(audit)
    ids = [i.id for i in items]
    assert len(ids) == len(set(ids))
    assert all(i.status == "UNRESOLVED" for i in items)
    facility_topics = {i.topic for i in items if i.category == "Site facilities"}
    assert facility_topics == {f"Facility: {f}" for f in REQUIRED_SITE_FACILITIES}
    for must in ("A-001", "A-011", "A-012", "A-050", "A-070", "A-081", "A-090"):
        assert must in ids


def test_proposal_never_claims_approval(audit):
    model = build(audit)
    text = json.dumps(model)
    assert '"APPROVED"' not in text
    pb = model["production_building"]
    gx = {l["coord_mm"] for l in pb["grid_x"]["lines"]}
    gy = {l["coord_mm"] for l in pb["grid_y"]["lines"]}
    assert all(c["x_mm"] in gx and c["y_mm"] in gy for c in pb["columns"])
    assert len(pb["columns"]) == 62 and len(pb["walls"]) == 62
    assert all(f["status"] == "INFERRED" for f in model["site"]["facilities"])
    assert all(l["khmer_status"] == "UNRESOLVED" for l in pb["area_labels"])
