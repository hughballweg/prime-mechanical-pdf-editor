"""Corners, middles, crossings and lines on a page, so new drawing can lock onto them."""
import math
import fitz
from . import geom as G

CELL = 24


def lines_of(doc, n=0, most=400000):
    """Straight pieces and circle centers in the page's own artwork, as it is shown."""
    page = doc[n]; m = page.rotation_matrix; m = (m.a, m.b, m.c, m.d, m.e, m.f); S, C = [], []; at = lambda p: G.app(m, (p[0], p[1]))
    for d in page.get_cdrawings():
        curves = []
        for it in d["items"]:
            if it[0] == "l": S.append((at(it[1]), at(it[2])))
            elif it[0] == "re": x0, y0, x1, y1 = it[1][:4]; q = [at(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; S += zip(q, q[1:]+q[:1])
            elif it[0] == "qu": a, b, c, e = it[1]; q = [at(p) for p in (a, b, e, c)]; S += zip(q, q[1:]+q[:1])
            elif it[0] == "c": curves.append((at(it[1]), at(it[4])))
        if len(curves) >= 4 and G.dist(curves[0][0], curves[-1][1]) < .1: b = G.bbox([p for c in curves for p in c]); C.append((b[0]+b[2]/2, b[1]+b[3]/2))
        if len(S) > most: break
    return [s for s in S if G.dist(*s) > .3], C


class Map:
    """Lines sorted into squares, so only the ones near the pointer are looked at."""
    def __init__(self, S, C=()):
        self.S, self.C, self.g = S, {}, {}
        for c in C: self.C.setdefault((int(c[0]//CELL), int(c[1]//CELL)), []).append(c)
        for i, (a, b) in enumerate(S):
            n = int(G.dist(a, b)/(CELL*.5))+1; last = None
            for j in range(n+1):
                k = (int((a[0]+(b[0]-a[0])*j/n)//CELL), int((a[1]+(b[1]-a[1])*j/n)//CELL))
                if k != last: self.g.setdefault(k, []).append(i); last = k
    def near(self, p, t):
        x, y = int(p[0]//CELL), int(p[1]//CELL); r = 1+int(t//CELL); ids = {i for dx in range(-r, r+1) for dy in range(-r, r+1) for i in self.g.get((x+dx, y+dy), ())}; out = []
        for i in list(ids)[:3000]:
            a, b = self.S[i]; q = foot(p, a, b)
            if G.dist(p, q) <= t: out.append((a, b, q))
        return out, [c for dx in range(-r, r+1) for dy in range(-r, r+1) for c in self.C.get((x+dx, y+dy), ())]


def foot(p, a, b):
    d = (b[0]-a[0])**2+(b[1]-a[1])**2; u = 0 if not d else max(0, min(1, ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/d)); return (a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u)


def cross(a, b, c, d):
    k = (b[0]-a[0])*(d[1]-c[1])-(b[1]-a[1])*(d[0]-c[0])
    if abs(k) < 1e-9: return None
    u = ((c[0]-a[0])*(d[1]-c[1])-(c[1]-a[1])*(d[0]-c[0]))/k; v = ((c[0]-a[0])*(b[1]-a[1])-(c[1]-a[1])*(b[0]-a[0]))/k
    return (a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u) if -.001 <= u <= 1.001 and -.001 <= v <= 1.001 else None


def catch(maps, p, t):
    """-> (name, point) for the best thing within t, or None"""
    near, cen = [], []
    for m in maps: a, b = m.near(p, t); near += a; cen += b
    best = None
    def take(name, q, bias=1):
        nonlocal best
        d = G.dist(p, q)
        if d <= t and (best is None or d*bias < best[0]): best = (d*bias, name, q)
    for a, b, _ in near: take("Corner", a); take("Corner", b)
    for c in cen: take("Center", c)
    if best and best[0] < t*.75: return best[1:]
    for a, b, _ in near: take("Middle", ((a[0]+b[0])/2, (a[1]+b[1])/2), 1.15)
    close = near[:14]
    for i, u in enumerate(close):
        for v in close[i+1:]:
            q = cross(u[0], u[1], v[0], v[1]); q and take("Crossing", q, 1.1)
    if best: return best[1:]
    if near: a, b, q = min(near, key=lambda n: G.dist(p, n[2])); return ("On line", q, (a, b)) if G.dist(p, q) < t*.6 else None


def of_mark(a):
    """The lines and centers of something already drawn."""
    t = a["type"]; P = a.get("pts"); loop = lambda q: list(zip(q, q[1:]+q[:1]))
    if t in ("line", "arrow", "length", "polyline", "perimeter", "angle"): return list(zip(P, P[1:])), []
    if t in ("polygon", "area"): return loop(P), []
    if t == "duct" and len(P) > 1: return loop(G.beside(P, a["gap"]/2)+G.beside(P, -a["gap"]/2)[::-1])+list(zip(P, P[1:])), []
    if t == "arc": A = G.arc_pts(P); c = G.circle(P); return [(A[0], A[len(A)//2]), (A[len(A)//2], A[-1])], [c[:2]] if c else []
    if t == "symbol": x, y, w, h = a["box"]; return loop(G.corners(a["box"])), [(x+w/2, y+h/2)]
    if t == "rect": x, y, w, h = a["box"]; return loop(G.corners(a["box"])), [(x+w/2, y+h/2)]
    if t == "ellipse": x, y, w, h = a["box"]; X, Y = x+w/2, y+h/2; return [((X, y), (X, y)), ((x+w, Y), (x+w, Y)), ((X, y+h), (X, y+h)), ((x, Y), (x, Y))], [(X, Y)]
    return [], []
