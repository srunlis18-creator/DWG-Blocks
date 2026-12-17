"""CAD-neutral helpers for the sketch -> factory drawing builder (no ezdxf here).

- grid coordinates from spacing lists
- sheet-scale choice (fit extents into the usable viewport paper area)
- wall strips with openings (1-D interval subtraction)
- evacuation network: split segments at intersections, Dijkstra from exits,
  arrow positions/directions pointing to the nearest exit along the network
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

Pt = tuple[float, float]


def cumulative(spacing: list[float], start: float = 0.0) -> list[float]:
    out = [start]
    for s in spacing:
        out.append(out[-1] + s)
    return out


def choose_scale(width: float, height: float, paper: tuple[float, float], scales: list[int],
                 margin: float = 1.0) -> int:
    """Smallest listed scale at which width x height (model mm) fits paper (mm) x margin."""
    for s in sorted(scales):
        if width <= paper[0] * s * margin and height <= paper[1] * s * margin:
            return s
    raise ValueError(f"{width:.0f} x {height:.0f} does not fit {paper} at 1:{max(scales)}")


def subtract_openings(a: float, b: float, openings: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Interval [a,b] minus opening intervals -> remaining solid pieces (sorted, non-empty)."""
    pieces = [(a, b)]
    for o0, o1 in sorted(openings):
        nxt = []
        for p0, p1 in pieces:
            if o1 <= p0 or o0 >= p1:
                nxt.append((p0, p1))
                continue
            if o0 > p0:
                nxt.append((p0, o0))
            if o1 < p1:
                nxt.append((o1, p1))
        pieces = nxt
    return [(p0, p1) for p0, p1 in pieces if p1 - p0 > 1e-6]


# ---------------------------------------------------------------- evacuation network
def _key(p: Pt) -> Pt:
    return (round(p[0], 3), round(p[1], 3))


def _seg_intersection(a: Pt, b: Pt, c: Pt, d: Pt) -> Pt | None:
    """Intersection point of two segments (incl. touching ends), None if parallel/disjoint."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-9:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def split_network(segments: list[tuple[Pt, Pt]], extra_nodes: list[Pt] = ()) -> list[tuple[Pt, Pt]]:
    """Split every segment at all intersections with the others and at extra nodes on it."""
    edges: list[tuple[Pt, Pt]] = []
    for i, (a, b) in enumerate(segments):
        cuts = [a, b]
        for j, (c, d) in enumerate(segments):
            if i != j:
                p = _seg_intersection(a, b, c, d)
                if p:
                    cuts.append(p)
        for n in extra_nodes:
            if _dist_point_seg(n, a, b) < 1.0:
                cuts.append(n)
        L = math.dist(a, b)
        cuts = sorted({_key(p) for p in cuts}, key=lambda p: math.dist(a, p) / L)
        edges += [(p, q) for p, q in zip(cuts, cuts[1:]) if math.dist(p, q) > 1.0]
    return edges


def _dist_point_seg(p: Pt, a: Pt, b: Pt) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.dist(p, (a[0] + t * ax, a[1] + t * ay))


def distances_to_exits(edges: list[tuple[Pt, Pt]], exits: list[Pt]) -> dict[Pt, float]:
    adj: dict[Pt, list[tuple[Pt, float]]] = {}
    for a, b in edges:
        w = math.dist(a, b)
        adj.setdefault(a, []).append((b, w))
        adj.setdefault(b, []).append((a, w))
    dist = {n: math.inf for n in adj}
    heap = []
    for e in exits:
        k = _key(e)
        if k not in adj:
            raise ValueError(f"exit {e} is not on the evacuation network")
        dist[k] = 0.0
        heapq.heappush(heap, (0.0, k))
    while heap:
        d, n = heapq.heappop(heap)
        if d > dist[n]:
            continue
        for m, w in adj[n]:
            if d + w < dist[m]:
                dist[m] = d + w
                heapq.heappush(heap, (d + w, m))
    return dist


@dataclass(frozen=True)
class Arrow:
    x: float
    y: float
    angle_deg: float          # direction of travel (0 = +X)


def arrows(edges: list[tuple[Pt, Pt]], dist: dict[Pt, float], pitch: float) -> list[Arrow]:
    """Arrows along each edge, pointing towards the end with the shorter way out."""
    out = []
    for a, b in edges:
        L = math.dist(a, b)
        n = max(1, round(L / pitch))
        for i in range(n):
            t = (i + 0.5) / n
            p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            via_a = dist[a] + t * L
            via_b = dist[b] + (1 - t) * L
            tgt = a if via_a <= via_b else b
            ang = math.degrees(math.atan2(tgt[1] - p[1], tgt[0] - p[0]))
            out.append(Arrow(p[0], p[1], ang))
    return out


Rect = tuple[float, float, float, float]          # x0, y0, x1, y1


def corridor_rects(segments: list[tuple[Pt, Pt]], width: float) -> list[Rect]:
    """Axis-aligned corridor rectangle per route segment, extended by width/2 at both ends
    so junctions and corners close."""
    w = width / 2
    out = []
    for (ax, ay), (bx, by) in segments:
        if abs(ay - by) < 1e-6:
            out.append((min(ax, bx) - w, ay - w, max(ax, bx) + w, ay + w))
        elif abs(ax - bx) < 1e-6:
            out.append((ax - w, min(ay, by) - w, ax + w, max(ay, by) + w))
        else:
            raise ValueError("evacuation segments must be horizontal or vertical")
    return out


def corridor_outline(rects: list[Rect], inside: Rect, obstacles: list[Rect] = (),
                     eps: float = 1.0) -> list[tuple[Pt, Pt]]:
    """Edges of the union of corridor rectangles (house style: two yellow lines with the
    arrows between), clipped to the building interior and cut where they cross obstacles
    (partition walls), so each path stays open at doors and wall openings."""
    blockers = list(rects) + list(obstacles)
    out: list[tuple[Pt, Pt]] = []
    for i, (x0, y0, x1, y1) in enumerate(rects):
        sides = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
        for p, q in sides:
            horiz = abs(p[1] - q[1]) < 1e-9
            fixed = p[1] if horiz else p[0]
            a, b = (p[0], q[0]) if horiz else (p[1], q[1])
            # clip to the interior
            lo, hi = (inside[0], inside[2]) if horiz else (inside[1], inside[3])
            flo, fhi = (inside[1], inside[3]) if horiz else (inside[0], inside[2])
            if not (flo + eps < fixed < fhi - eps):
                continue
            a, b = max(a, lo), min(b, hi)
            if b - a <= eps:
                continue
            cover = []
            for j, (u0, v0, u1, v1) in enumerate(blockers):
                if j == i:
                    continue
                f_lo, f_hi, s_lo, s_hi = (v0, v1, u0, u1) if horiz else (u0, u1, v0, v1)
                if f_lo + eps < fixed < f_hi - eps:
                    cover.append((s_lo, s_hi))
            for s0, s1 in subtract_openings(a, b, cover):
                if s1 - s0 > eps:
                    out.append(((s0, fixed), (s1, fixed)) if horiz else ((fixed, s0), (fixed, s1)))
    return out


def centred_insert(target: Pt, geom_centre: Pt, scale: float, rotation_deg: float) -> Pt:
    """Insertion point so that the block geometry centre lands on target."""
    r = math.radians(rotation_deg)
    gx, gy = geom_centre[0] * scale, geom_centre[1] * scale
    return (target[0] - (gx * math.cos(r) - gy * math.sin(r)),
            target[1] - (gx * math.sin(r) + gy * math.cos(r)))
