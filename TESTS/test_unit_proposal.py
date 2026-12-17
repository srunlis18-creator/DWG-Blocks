"""Unit tests for proposal geometry rules (synthetic grids)."""
from __future__ import annotations

import pytest

from ENGINE.geometry_proposal import (columns, merge_stacked_labels, pairing_score, perimeter_walls,
                                      round_to)

GX = [0, 9000, 18000]
GY = [0, 3600, 7200, 10800]
XL, YL = ["1", "2", "3"], ["A", "B", "C", "D"]


def test_columns_perimeter_only_and_types():
    cols = columns(GX, GY, XL, YL, missing_gable_y=[])
    ids = {c["id"] for c in cols}
    assert "C-2B" not in ids                      # interior never generated
    assert {"C-1A", "C-3D", "C-2A", "C-2D", "C-1B"} <= ids
    assert next(c for c in cols if c["id"] == "C-1B")["type"] == "CONCRETE"
    assert next(c for c in cols if c["id"] == "C-2A")["type"] == "STEEL_H"
    assert all(c["position_status"] == "SOURCE" for c in cols)
    assert not any(c.get("type_status") == "APPROVED" for c in cols)


def test_missing_gable_column_is_skipped_but_corners_kept():
    cols = columns(GX, GY, XL, YL, missing_gable_y=[3600])
    ids = {c["id"] for c in cols}
    assert "C-1B" not in ids and "C-3B" not in ids
    assert "C-1A" in ids


def test_walls_run_face_to_face_without_overlap():
    cols = columns(GX, GY, XL, YL, missing_gable_y=[])
    walls = perimeter_walls(cols, GX, GY)
    south = sorted((w for w in walls if w["side"] == "south"), key=lambda w: w["start_mm"][0])
    # Steel H 200 flange along long wall: 9000 - 100 - 100
    assert [w["length_mm"] for w in south] == [8800, 8800]
    west = sorted((w for w in walls if w["side"] == "west"), key=lambda w: w["start_mm"][1])
    # corner steel (300 depth along gable => 150) to concrete 300 (150): 3600 - 150 - 150
    assert west[0]["length_mm"] == pytest.approx(3300)
    assert all(w["thickness_mm"] == 200 and w["status"] == "DEFAULT" for w in walls)
    assert len(walls) == 2 * 2 + 2 * 3


def test_merge_stacked_labels():
    e = [{"text": "Mechanich", "bbox_paper_mm": [349, 47, 361, 49.5], "vertical": False, "size_pt": 6.7},
         {"text": "Room", "bbox_paper_mm": [352, 50, 358, 52.5], "vertical": False, "size_pt": 6.7}]
    out = merge_stacked_labels(e)
    assert len(out) == 1 and out[0]["text"] == "Mechanich Room"


def test_pairing_prefers_khmer_above_or_left():
    eng = [100, 50, 120, 52]
    above = [100, 46, 115, 49]
    below = [100, 52.5, 115, 55]
    assert pairing_score(eng, above) < pairing_score(eng, below)


def test_round_to():
    assert round_to(6016) == 6000 and round_to(61489) == 61500 and round_to(-30967, 50) == -30950
