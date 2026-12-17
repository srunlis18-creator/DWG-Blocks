"""Tests for ENGINE.pdf_redraw (our plotted PDF -> house-style DWG)."""
import json
from pathlib import Path

import pytest

from ENGINE.pdf_redraw.build import _span_kind, group_labels
from ENGINE.pdf_redraw.extract import merge_collinear

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "INPUT" / "PDF" / "Kniteracy Asia Company Limited_R04.pdf"


def test_merge_collinear_joins_fragments_and_keeps_gaps():
    frags = [[(i * 10.0, 0.0), (i * 10.0 + 10.0, 0.0)] for i in range(10)]     # 0..100 in 10 mm bits
    frags += [[(300.0, 0.0), (400.0, 0.0)]]                                    # separate piece
    frags += [[(0.0, 0.0), (5.0, 5.0)]]                                        # diagonal untouched
    out = merge_collinear(frags)
    horiz = sorted(p for p in out if p[0][1] == p[1][1] == 0.0 and p[0][0] != p[1][0])
    assert horiz == [[(0.0, 0), (100.0, 0)], [(300.0, 0), (400.0, 0)]]
    assert [(0.0, 0.0), (5.0, 5.0)] in out


def test_span_kind_knows_all_limon_fonts():
    assert _span_kind({"font": "LimonS1L"}) == "kh"
    assert _span_kind({"font": "LmnTTFantBig"}) == "kh"
    assert _span_kind({"font": "TimesNewRomanPSMT"}) == "en"
    assert _span_kind({"font": "ArialMT"}) == "other"


def _t(text, font, x, y, w=3000, h=740, rot=0, size=6.98):
    return {"text": text, "font": font, "x": x, "y": y, "w": w, "h": h, "rot": rot, "size_pt": size}


def test_group_labels_khmer_then_english_and_no_merge_across_labels():
    texts = [
        _t("bnÞb;RbCuM", "LimonS1L", 2400, 36240, h=1073),
        _t("Meeting room", "TimesNewRomanPSMT", 2500, 35228),
        _t("kEnøgTTYlePJov", "LimonS1L", 4637, 33536, h=1073),   # next label, just below
        _t("Reception", "TimesNewRomanPSMT", 4646, 32468),
    ]
    g = sorted(group_labels(texts), key=lambda g: -g["y"])
    assert [(x["kh"], x["en"]) for x in g] == [("bnÞb;RbCuM", "Meeting room"),
                                              ("kEnøgTTYlePJov", "Reception")]


@pytest.mark.skipif(not PDF.exists(), reason="Kniteracy R04 PDF not in INPUT/PDF")
def test_empty_rect_lines_are_not_dropped():
    """Regression: PyMuPDF gives a single axis-aligned line an empty rect; Rect.intersects()
    then returns False and every machine outline on sheet 03 was lost."""
    import pymupdf as fitz
    from ENGINE.pdf_redraw.extract import Extractor
    page = fitz.open(PDF)[2]
    ex = Extractor(page)
    ex.calibrate()
    ex.y0 = page.rect.height
    ex.cal["y0_pt"] = ex.y0
    data = ex.run()
    k, x0, y0 = ex.k, ex.x0, ex.y0
    box = ((210 - x0) * k, (y0 - 245) * k, (225 - x0) * k, (y0 - 215) * k)   # one knitting machine
    n = sum(1 for pl in data["detail"] if all(box[0] <= q[0] <= box[2] and box[1] <= q[1] <= box[3] for q in pl))
    assert n > 300


@pytest.mark.parametrize("pid", ["KNITERACY_A", "KNITERACY_B"])
def test_build_report(pid):
    rep = ROOT / "OUTPUT" / "DXF" / f"{pid}_build_report.json"
    if not rep.exists():
        pytest.skip("build not run")
    r = json.loads(rep.read_text(encoding="utf-8"))
    c = r["counts"]
    assert r["scale"] == "1:300"
    assert c["columns"] > 40 and c["wall_200_pieces"] > 50
    assert c["exit_sign"] == 3 and c["arrows"] > 60 and c["tags"] > 40
    assert c["fire_alarm"] < 20                     # red linework is not read as alarms
    assert abs(r["calibration"]["mm_per_pt"] - 300 * 25.4 / 72) < 1.0     # 1:300 plot
