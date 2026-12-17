"""Trace a park master plan PDF (vector) into site-model coordinates.

The user's factory is one building of the park (KH_FACTORY_0821: I栋). A similarity transform (scale, rotation,
shift) is fitted from that building's corners on the PDF page to the production-plan outline (model mm), then
every stroked path of the plan area is flattened to line segments, de-duplicated (the PDF draws each line
several times), and transformed. Label leaders (short page-horizontal stubs) and tiny glyph strokes are dropped.

site.json key "master_plan":
  pdf, page, area [x0,y0,x1,y1] (pt), exclude [[x0,y0,x1,y1], ...] (notes / table / titles),
  fit: {page: [[x,y] x4], model: [[x,y] x4]}  (same corner order), min_size_pt
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np


def fit_similarity(page_pts, model_pts):
    """model = [[a,-b],[b,a]] @ (x, -y) + t  (page y runs down). Returns (a, b, tx, ty, rms_mm)."""
    A, B = [], []
    for (x, y), (u, v) in zip(page_pts, model_pts):
        A += [[x, y, 1, 0], [-y, x, 0, 1]]            # (x, -y): a*x - b*(-y) = a*x + b*y ; b*x + a*(-y)
        B += [u, v]
    a, b, tx, ty = np.linalg.lstsq(np.array(A, float), np.array(B, float), rcond=None)[0]
    f = lambda p: (a * p[0] + b * p[1] + tx, b * p[0] - a * p[1] + ty)
    res = [math.dist(f(p), m) for p, m in zip(page_pts, model_pts)]
    return (a, b, tx, ty), math.sqrt(sum(r * r for r in res) / len(res)), f


def _bez(P, n=6):
    out = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        out.append((mt ** 3 * P[0].x + 3 * mt * mt * t * P[1].x + 3 * mt * t * t * P[2].x + t ** 3 * P[3].x,
                    mt ** 3 * P[0].y + 3 * mt * mt * t * P[1].y + 3 * mt * t * t * P[2].y + t ** 3 * P[3].y))
    return out


def page_segments(pdf: Path, mp: dict):
    import pymupdf as fitz
    doc = fitz.open(pdf)
    page = doc[mp.get("page", 0)]
    R = fitz.Rect(*mp["area"])
    EX = [fitz.Rect(*r) for r in mp.get("exclude", [])]
    mn = mp.get("min_size_pt", 4.0)
    segs = set()

    def key(a, b):
        a = (round(a[0], 1), round(a[1], 1))
        b = (round(b[0], 1), round(b[1], 1))
        return (a, b) if a <= b else (b, a)

    for d in page.get_drawings():
        r = d["rect"]
        if "s" not in d["type"] or not R.contains(r) or max(r.width, r.height) < mn:
            continue
        c = fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
        if any(e.contains(c) for e in EX):
            continue
        for it in d["items"]:
            if it[0] == "l":
                pts = [(it[1].x, it[1].y), (it[2].x, it[2].y)]
            elif it[0] == "c":
                pts = _bez(it[1:5])
            elif it[0] == "re":
                q = it[1]
                pts = [(q.x0, q.y0), (q.x1, q.y0), (q.x1, q.y1), (q.x0, q.y1), (q.x0, q.y0)]
            elif it[0] == "qu":
                q = it[1]
                pts = [(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y), (q.ul.x, q.ul.y)]
            else:
                continue
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    segs.add(key(a, b))
    # label leaders: short, exactly page-horizontal stubs (the plan itself is drawn ~11 deg rotated)
    out = [s for s in segs if not (abs(s[0][1] - s[1][1]) < 0.05 and abs(s[0][0] - s[1][0]) < 45)]
    labels = []
    for w in page.get_text("words"):
        if w[4].endswith("栋") and R.contains(fitz.Point(w[0], w[1])):
            labels.append((w[4][:-1], ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)))
    return out, labels


def point_in_poly(p, poly):
    x, y = p
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside
