"""Unit tests for audit helpers (synthetic inputs, no PDF needed)."""
from __future__ import annotations

import pytest

from ENGINE.pdf_audit.columns import column_lines, missing_positions
from ENGINE.pdf_audit.dimensions import DimChain, DimMeasure, compress_expression, split_noncontiguous
from ENGINE.pdf_audit.evidence import BBox, PaperToModel
from ENGINE.pdf_audit.pdf_reader import iso_paper_name
from ENGINE.pdf_audit.site import iou


def test_compress_expression_runs():
    assert compress_expression([16500] + [9000] * 16) == "16500 + 16@9000"
    assert compress_expression([4000, 9000, 9000, 4000]) == "4000 + 2@9000 + 4000"


def test_split_noncontiguous_separates_stacked_drawings():
    d = [DimMeasure(11000, [], 10.0, 65.0), DimMeasure(2100, [], 65.0, 75.5),
         DimMeasure(11000, [], 160.0, 215.0), DimMeasure(2100, [], 215.0, 225.5)]
    parts = split_noncontiguous(DimChain(3, "y", 334.0, d, None, [None] * 4))
    assert [p.expression for p in parts] == ["11000 + 2100", "11000 + 2100"]


def test_paper_to_model_flips_y_and_scales():
    t = PaperToModel(scale=500, origin_x=74.59, origin_y=148.28)
    assert t.point(74.59, 148.28) == (0.0, 0.0)
    x, y = t.point(92.59, 141.08)
    assert x == pytest.approx(9000) and y == pytest.approx(3600)
    b = t.bbox(BBox(74.59, 141.08, 92.59, 148.28))
    assert (b["width"], b["depth"]) == (9000, 3600)


def test_missing_positions_finds_skipped_column():
    along = [83.49, 97.9]
    assert missing_positions(along, 7.2) == [90.69]
    assert missing_positions([1.0, 8.2, 15.4], 7.2) == []


def test_column_lines_clusters_by_x():
    cols = [BBox(10, y, 10.6, y + 0.6) for y in (0, 7.2, 14.4)] + [BBox(300, 0, 300.6, 0.6)]
    lines = column_lines(cols, "x", min_count=3)
    assert len(lines) == 1 and lines[0]["count"] == 3


def test_iou_and_paper_name():
    assert iou(BBox(0, 0, 10, 10), BBox(0, 0, 10, 10)) == 1.0
    assert iou(BBox(0, 0, 10, 10), BBox(20, 20, 30, 30)) == 0.0
    assert iso_paper_name(420.2, 297.0) == "A3"
    assert iso_paper_name(500, 300) is None
