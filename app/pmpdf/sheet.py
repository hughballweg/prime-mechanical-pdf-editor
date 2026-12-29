"""PDF page -> Excel sheet that looks like the page: same columns, rows, merged cells, borders, colours and fonts."""
import io, re
import fitz
from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.drawing.image import Image as Pic
from openpyxl.drawing.spreadsheet_drawing import AbsoluteAnchor
from openpyxl.drawing.xdr import XDRPoint2D, XDRPositiveSize2D
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
EMU = 12700


def group(vals, tol):
    """Cluster numbers that are nearly the same -> their middles."""
    out = []
    for v in sorted(vals):
        if out and v-out[-1][-1] <= tol: out[-1].append(v)
        else: out.append([v])
    return [sum(g)/len(g) for g in out]


def near(xs, v): return min(range(len(xs)), key=lambda i: abs(xs[i]-v))
def hexof(c): return "%02X%02X%02X" % tuple(max(0, min(255, round(v*255))) for v in (c if len(c) == 3 else (c[0],)*3 if len(c) == 1 else [(1-c[i])*(1-c[3]) for i in range(3)]))


def number(t):
    """'$1,250.00' -> (1250.0, '"$"#,##0.00'); None for words, codes and dates."""
    s = t.strip(); m = re.fullmatch(r"(\()?(-)?\s*([$€£]?)\s*(-)?(\d{1,3}(?:,\d{3})+|\d+)?(\.\d+)?\s*(%)?(\))?", s)
    if not m or not (m[5] or m[6]) or bool(m[1]) != bool(m[8]): return None
    whole, dec = m[5] or "", m[6] or ""
    if re.match(r"0\d", whole) or len(whole.replace(",", "")) > 15: return None
    v = float((whole.replace(",", "") or "0")+dec); v = -v if m[1] or m[2] or m[4] else v; f = ("#,##0" if "," in whole else "0")+("."+"0"*(len(dec)-1) if dec else ""); f = f'"{m[3]}"'+f if m[3] else f
    if m[7]: v /= 100; f += "%"
    if m[1]: f = f"{f}_);({f})"
    return (int(v) if v == int(v) and not dec and not m[7] else round(v, 10)), f


class Page:
    def __init__(self, page, clip=None):
        self.clip = clip or page.rect; self.H, self.V, self.fills, self.texts, self.boxes, self.art = [], [], [], [], [], []; self.read(page)

    # ---------------------------------------------------------- what is on the page
    def read(self, page):
        c = self.clip+(-2, -2, 2, 2); hit = lambda r: r[0] < c.x1 and r[2] > c.x0 and r[1] < c.y1 and r[3] > c.y0
        D = page.get_drawings()
        if len(D) < 5 and any(fitz.Rect(i["bbox"]).get_area() > page.rect.get_area()*.7 for i in page.get_image_info()): self.scan(page)
        for d in D:
            w = d.get("width") or 0; col = hexof(d["color"]) if d.get("color") else None; fill = hexof(d["fill"]) if d.get("fill") else None
            if d.get("fill_opacity") is not None and d["fill_opacity"] < .2: fill = None
            if any(it[0] == "c" for it in d["items"]) and hit(d["rect"]):
                q = d["rect"]
                if q.width < 12 and fill and any(b[1] and b[0].contains(q) and b[0].width > q.width*1.4 for b in self.boxes): self.boxes = [(b[0], "◉") if b[1] and b[0].contains(q) else b for b in self.boxes]; continue
                if 5 < q.width < 17 and abs(q.width-q.height) < 2: self.boxes.append((q, "○")); continue
                if not any(it[0] == "re" for it in d["items"]) and (q.width > 17 or q.height > 17):
                    if fill and q.width*q.height > 2500 and len(d["items"]) < 12: self.fills.append((q, fill)); continue
                    self.art.append(fitz.Rect(q)); continue
            for it in d["items"]:
                if it[0] == "l":
                    p, q = it[1], it[2]
                    if col and hit((min(p.x, q.x), min(p.y, q.y), max(p.x, q.x), max(p.y, q.y))): self.rule(p.x, p.y, q.x, q.y, w, col)
                elif it[0] in ("re", "qu"):
                    r = fitz.Rect(it[1]) if it[0] == "re" else it[1].rect
                    r.normalize()
                    if not hit(r): continue
                    if fill and min(r.width, r.height) < 2.6: self.rule(r.x0, (r.y0+r.y1)/2, r.x1, (r.y0+r.y1)/2, r.height, fill) if r.width >= r.height else self.rule((r.x0+r.x1)/2, r.y0, (r.x0+r.x1)/2, r.y1, r.width, fill); continue
                    if 5 < r.width < 17 and abs(r.width-r.height) < 2.5 and (col or fill in (None, "FFFFFF")): self.boxes.append((r, "")); continue
                    if fill: self.fills.append((r, fill))
                    if col: [self.rule(*s, w, col) for s in ((r.x0, r.y0, r.x1, r.y0), (r.x0, r.y1, r.x1, r.y1), (r.x0, r.y0, r.x0, r.y1), (r.x1, r.y0, r.x1, r.y1))]
        self.fills = [f for i, f in enumerate(self.fills) if f[1] != "FFFFFF" or any(g[0].contains(f[0]) and g[1] != "FFFFFF" for g in self.fills[:i])]
        self.hid = len(D) < 5 and bool(page.get_images()) and any(t[3] == 3 if isinstance(t, tuple) else t.get("type") == 3 for t in page.get_texttrace()[:20])
        for b in page.get_text("dict", flags=fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for l in b.get("lines", []): self.line(l, c)
        for b, sym in self.boxes:
            inside = [t for t in self.texts if b.contains(((t["x0"]+t["x1"])/2, (t["y0"]+t["y1"])/2))]; marked = bool(inside) or any(q[0] == "l" and b.contains(q[1]) and b.contains(q[2]) for q in self.short)
            for t in inside: self.texts.remove(t)
            self.texts.append({"x0": b.x0, "x1": b.x1, "y0": b.y0, "y1": b.y1, "s": sym or ("☑" if marked else "☐"), "size": min(13, b.height), "font": "Segoe UI Symbol", "runs": None, "b": False, "i": False, "c": "17333B", "rot": 0, "box": True})
        ocr = [t for t in self.texts if t["font"] == "GlyphLessFont" or t.get("hid")]
        for t in ocr:
            t["s"] = t["s"].strip("|[]{}_ ") if len(t["s"]) < 3 or t["s"][0] in "|" or t["s"][-1] in "|}" else t["s"]; near_ = sorted(q["size"] for q in ocr if .75 < q["size"]/t["size"] < 1.34); t["z"] = near_[len(near_)//2]
            m = ((t["x0"]+t["x1"])/2, (t["y0"]+t["y1"])/2); bg = next((c for r, c in reversed(self.fills) if r.contains(m)), "FFFFFF"); t["c"] = "FFFFFF" if sum(int(bg[i:i+2], 16) for i in (0, 2, 4)) < 330 else "000000"
        for t in ocr: t["size"] = t["z"]
        self.texts = [t for t in self.texts if t["s"]]; self.join()
    short = ()
    def scan(self, page):
        """Find ruled lines and dark bands in a scanned page."""
        from .scan import bands
        f = 72/150; pm = page.get_pixmap(dpi=150, annots=False); lines, dark = bands(pm, 45)
        for turn, a, b, y0, y1 in lines: m = (y0+y1+1)/2*f; self.rule(*((m, a*f, m, b*f) if turn else (a*f, m, b*f, m)), max(.5, (y1-y0)*f*.8), "404040")
        for x0, y0, x1, y1, c in dark:
            k = "%02X%02X%02X" % c; self.fills.append((fitz.Rect(x0*f, y0*f, x1*f, y1*f), k))
            if (y1-y0)*f < 60: [self.rule(*(v*f for v in q), .5, k) for q in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1))]  # its edges close the cells above and below
    def rule(self, x0, y0, x1, y1, w, col):
        if abs(y0-y1) < .8 and abs(x1-x0) > 5: self.H.append([min(x0, x1), max(x0, x1), (y0+y1)/2, w, col])
        elif abs(x0-x1) < .8 and abs(y1-y0) > 5: self.V.append([min(y0, y1), max(y0, y1), (x0+x1)/2, w, col])
        else: self.short = (*self.short, ("l", fitz.Point(x0, y0), fitz.Point(x1, y1)))
    def line(self, l, c):
        l = {**l, "hid": self.hid}; dx, dy = l["dir"]; rot = 0 if abs(dy) < .1 and dx > 0 else 90 if dy < -.9 else 180 if dy > .9 else None
        if rot is None: rot = 0
        for s in l["spans"]:
            t = BAD.sub("", s["text"]); r = s["bbox"]
            if not t.strip() or not (c.x0 <= (r[0]+r[2])/2 <= c.x1 and c.y0 <= (r[1]+r[3])/2 <= c.y1): continue
            lead, tail = len(t)-len(t.lstrip()), len(t)-len(t.rstrip()); per = (r[2]-r[0])/max(1, len(t))
            # runs of spaces inside one span usually mean separate columns
            pos = 0
            for part in re.split(r"(\s{3,})", t):
                if part.strip(): a = pos+len(part)-len(part.lstrip()); b = pos+len(part.rstrip()); y = (r[1]+r[3])/2; h = s["size"]; self.texts.append({"x0": r[0]+a*per if not rot else r[0], "x1": r[0]+b*per if not rot else r[2], "y0": max(r[1], y-h*.62) if not rot else r[1], "y1": min(r[3], y+h*.62) if not rot else r[3], "s": part.strip(), "size": s["size"], "font": s["font"], "b": bool(s["flags"] & 16) or "bold" in s["font"].lower(), "i": bool(s["flags"] & 2), "c": "%06X" % (s["color"] & 0xffffff), "rot": rot, "hid": self.hid, "gap": part[:1].isspace() or part[-1:].isspace()})
                pos += len(part)
    def walled(self, x0, x1, y): return any(x0-1 < v[2] < x1+1 and v[0]-1 <= y <= v[1]+1 for v in self.V)
    def join(self):
        """Words and spans that belong together become one piece of text."""
        z = {}
        for t in self.texts:  # read letter heights wobble on a scan, so words of nearly one size share it
            if t.get("hid"): near_ = sorted(w for q in self.texts if q.get("hid") and abs(q["size"]-t["size"]) < t["size"]*.13 for w in [q["size"]]*len(q["s"])); z[id(t)] = near_[len(near_)//2]
        for t in self.texts: t["size"] = z.get(id(t), t["size"])
        T = sorted(self.texts, key=lambda t: (t["rot"], round((t["y0"]+t["y1"])/2), t["x0"])); out = []
        for t in T:
            m = (t["y0"]+t["y1"])/2; best = None
            for o in reversed(out[-60:]):
                if o["rot"] == t["rot"] == 0 and not o.get("box") and not t.get("box") and abs((o["y0"]+o["y1"])/2-m) < min(o["size"], t["size"])*.45 and -t["size"]*.4 < t["x0"]-o["x1"] < max(t["size"], o["size"])*.75 and not self.walled(o["x1"], t["x0"], m): best = o; break
            if best: gap = " " if t["x0"]-best["x1"] > t["size"]*.12 else ""; best["runs"].append((gap+t["s"], t)); best["s"] += gap+t["s"]; best["x1"] = max(best["x1"], t["x1"]); best["y0"] = min(best["y0"], t["y0"]); best["y1"] = max(best["y1"], t["y1"])
            else: q = dict(t); q["runs"] = [(t["s"], t)]; out.append(q)
        self.texts = out

    # ---------------------------------------------------------- working out the grid
    def layout(self):
        c = self.clip; T = self.texts; H = [h for h in self.H if h[1] > c.x0-2 and h[0] < c.x1+2]; V = [v for v in self.V if v[1] > c.y0-2 and v[0] < c.y1+2]
        gx = group([v[2] for v in V]+[e for h in H for e in h[:2]], 2.6); gy = group([h[2] for h in H]+[e for v in V for e in v[:2]], 2.6); self.cells = []; open_ = list(T)
        if len(gx) > 1 and len(gy) > 1 and len(gx)*len(gy) < 60000:
            hv = lambda i, y0, y1: self.cover([(v[0], v[1]) for v in V if abs(v[2]-gx[i]) < 2.7], y0, y1); hh = lambda j, x0, x1: self.cover([(h[0], h[1]) for h in H if abs(h[2]-gy[j]) < 2.7], x0, x1)
            nx, ny = len(gx)-1, len(gy)-1; left = [[hv(i, gy[j], gy[j+1]) for j in range(ny)] for i in range(nx+1)]; top = [[hh(j, gx[i], gx[i+1]) for i in range(nx)] for j in range(ny+1)]; seen = set()
            for j in range(ny):
                for i in range(nx):
                    if (i, j) in seen: continue
                    comp, st = [], [(i, j)]; seen.add((i, j)); leak = False
                    while st:
                        a, b = st.pop(); comp.append((a, b))
                        for ok, q in ((not left[a][b], (a-1, b)), (not left[a+1][b], (a+1, b)), (not top[b][a], (a, b-1)), (not top[b+1][a], (a, b+1))):
                            if not ok: continue
                            if not (0 <= q[0] < nx and 0 <= q[1] < ny): leak = True
                            elif q not in seen: seen.add(q); st.append(q)
                    i0, i1, j0, j1 = min(a for a, _ in comp), max(a for a, _ in comp)+1, min(b for _, b in comp), max(b for _, b in comp)+1
                    if leak or (i1-i0)*(j1-j0) != len(comp): continue
                    r = (gx[i0], gy[j0], gx[i1], gy[j1]); ins = [t for t in T if r[0]-1 < (t["x0"]+t["x1"])/2 < r[2]+1 and r[1]-1 < (t["y0"]+t["y1"])/2 < r[3]+1]
                    if ins and self.simple(ins, r): self.cells.append((r, ins)); open_ = [t for t in open_ if not any(t is q for q in ins)]
                    elif not ins and (r[2]-r[0] < c.width*.9 or r[3]-r[1] < c.height*.3): self.cells.append((r, []))
        self.open = open_; xs = list(gx); ys = list(gy)
        for e in self.columns(open_): 
            if all(abs(e-x) > 4.5 for x in xs): xs.append(e)
        for r in self.rows(open_):
            y0, y1 = min(t["y0"] for t in r), max(t["y1"] for t in r)
            for e in (y0, y1):
                if all(abs(e-y) > 3.2 for y in ys): ys.append(e)
        if T:
            for v, L_ in ((min(t["x0"] for t in T), xs), (max(t["x1"] for t in T), xs), (min(t["y0"] for t in T), ys), (max(t["y1"] for t in T), ys)):
                if not L_ or v < min(L_)-3 or v > max(L_)+3: L_.append(v)
        self.xs, self.ys = sorted(xs), sorted(ys); return bool(T) and len(self.xs) > 1 and len(self.ys) > 1
    @staticmethod
    def cover(seg, a, b):
        got = 0; at = a
        for s, e in sorted(seg):
            s, e = max(s, at), min(e, b)
            if e > s: got += e-s; at = e
        return got > (b-a)*.6
    def rows(self, T):
        out = []
        for t in sorted((t for t in T if not t["rot"]), key=lambda t: (t["y0"]+t["y1"])/2):
            m = (t["y0"]+t["y1"])/2
            if out and abs(m-sum((q["y0"]+q["y1"])/2 for q in out[-1])/len(out[-1])) < t["size"]*.5: out[-1].append(t)
            else: out.append([t])
        return out
    def simple(self, ins, r):
        """One value or one paragraph, rather than a small layout of its own."""
        if any(t["rot"] for t in ins): return len(ins) <= 4
        rows = self.rows(ins)
        if any(len(q) > 1 for q in rows) or any(t.get("box") for t in ins) and len(ins) > 1: return False
        if len(rows) < 2: return True
        s = [(q[0]["y0"]+q[0]["y1"])/2 for q in rows]; g = [b-a for a, b in zip(s, s[1:])]; z = max(t["size"] for t in ins); return max(g) < z*2.1 and max(t["size"] for t in ins) < min(t["size"] for t in ins)*1.5
    def columns(self, T):
        """Left edges of the columns made by text that has no lines round it."""
        T = [t for t in T if not t["rot"]]; out = []; used = set(); rows = self.rows(T); many = {id(t) for r in rows if len(r) > 1 for t in r}
        lefts = {}
        for t in T:
            k = next((k for k in lefts if abs(k-t["x0"]) < 2.2), None); lefts.setdefault(t["x0"] if k is None else k, []).append(t)
        for key in ("x1", "mid"):  # right aligned, then centred
            g = {}
            for t in T:
                if id(t) in used or any(len(v) > 2 and any(t is q for q in v) and not (key == "x1" and all(number(q["s"]) for q in v)) for v in lefts.values()): continue
                v = t["x1"] if key == "x1" else (t["x0"]+t["x1"])/2; k = next((k for k in g if abs(k-v) < 2), None); g.setdefault(v if k is None else k, []).append(t)
            for v in g.values():
                m = [t for t in v if id(t) in many]
                if len(m) < 2: continue
                e = min(t["x0"] for t in m); v = [t for t in v if id(t) in many or t["x0"] > e-60]  # a line on its own joins when it ends where the others do
                if len(v) > 2: e = min(t["x0"] for t in v); out.append(e-3); [(used.add(id(t)), t.update(al="right" if key == "x1" else "center", edge=e-3)) for t in v]
        for k, v in lefts.items():
            v = [t for t in v if id(t) not in used]
            if v: out.append(min(t["x0"] for t in v)-1)
        return group(out, 5)

    # ---------------------------------------------------------- writing the sheet
    def write(self, ws, page):
        xs, ys = self.xs, self.ys; nx, ny = len(xs)-1, len(ys)-1; X0, Y0 = xs[0], ys[0]
        for i in range(nx): ws.column_dimensions[L(i+1)].width = max(.6, ((xs[i+1]-xs[i])*96/72)/7.0)
        for j in range(ny): ws.row_dimensions[j+1].height = max(2, min(409, ys[j+1]-ys[j]))
        taken = {}; 
        def merge(i0, j0, i1, j1):
            """0-based, end not included"""
            if i1-i0 < 2 and j1-j0 < 2: return True
            if any((i, j) in taken for i in range(i0, i1) for j in range(j0, j1)): return False
            for i in range(i0, i1):
                for j in range(j0, j1): taken[i, j] = 1
            ws.merge_cells(start_row=j0+1, start_column=i0+1, end_row=j1, end_column=i1); return True
        # colours, then borders, on every square of the grid
        for j in range(ny):
            for i in range(nx):
                m = fitz.Point((xs[i]+xs[i+1])/2, (ys[j]+ys[j+1])/2); f = next((c for r, c in reversed(self.fills) if r.contains(m)), None)
                if f and f != "FFFFFF": ws.cell(j+1, i+1).fill = PatternFill("solid", fgColor=f)
        side = {}
        for h in self.H:
            j = near(ys, h[2])
            if abs(ys[j]-h[2]) > 3.5: continue
            for i in range(nx):
                if min(h[1], xs[i+1])-max(h[0], xs[i]) > (xs[i+1]-xs[i])*.6: side[("h", i, j)] = self.side(h)
        for v in self.V:
            i = near(xs, v[2])
            if abs(xs[i]-v[2]) > 3.5: continue
            for j in range(ny):
                if min(v[1], ys[j+1])-max(v[0], ys[j]) > (ys[j+1]-ys[j])*.6: side[("v", i, j)] = self.side(v)
        for j in range(ny):
            for i in range(nx):
                b = {k: side.get(q) for k, q in (("top", ("h", i, j)), ("bottom", ("h", i, j+1)), ("left", ("v", i, j)), ("right", ("v", i+1, j)))}
                if any(b.values()): ws.cell(j+1, i+1).border = Border(**{k: v or Side() for k, v in b.items()})
        self.aligned()
        for r, ins in self.cells:
            i0, i1, j0, j1 = near(xs, r[0]), near(xs, r[2]), near(ys, r[1]), near(ys, r[3])
            if i1 <= i0 or j1 <= j0: continue
            merge(i0, j0, i1, j1)
            if ins: self.put(ws, i0, j0, ins, r, True)
        for t in sorted(self.open, key=lambda t: t["x0"]):
            i0 = max((i for i in range(nx) if xs[i] <= t["x0"]+2.5), default=0); j0 = max((j for j in range(ny) if ys[j] <= t["y0"]+3.4), default=0); i1 = max(i0+1, min(nx, next((i for i in range(i0+1, nx+1) if xs[i] >= t["x1"]-2), nx))); j1 = min(range(j0+1, ny+1), key=lambda j: abs(ys[j]-t["y1"])); below = [q for q in self.open if q is not t and q["y0"] > t["y0"]+t["size"]*.5 and q["x0"] < t["x1"] and q["x1"] > t["x0"]]; cap = min((max((j for j in range(ny) if ys[j] <= q["y0"]+3.4), default=0) for q in below), default=ny); j1 = max(j0+1, min(j1, cap)); al = t.get("al")
            if al: i0 = max((i for i in range(nx) if xs[i] <= t["edge"]+3), default=0)
            while i0 < nx-1 and ws.cell(j0+1, i0+1).__class__.__name__ == "MergedCell": i0 += 1
            c = ws.cell(j0+1, i0+1)
            if c.__class__.__name__ == "MergedCell": m = next(m for m in ws.merged_cells.ranges if c.coordinate in m); c = ws.cell(m.min_row, m.min_col)
            if c.value in (None, "") and c.coordinate != ws.cell(j0+1, i0+1).coordinate: self.put(ws, c.column-1, c.row-1, [t], (xs[i0], ys[j0], xs[i1], ys[j1]), False, al); continue
            if c.value not in (None, ""): c.value = f"{c.value} {t['s']}"; continue
            i1 = max(i1, i0+1); free = all(ws.cell(j0+1, i+1).__class__.__name__ != "MergedCell" and ws.cell(j0+1, i+1).value is None for i in range(i0, i1))
            if free and i1-i0 > 1 and (al or number(t["s"])) or free and j1-j0 > 1: merge(i0, j0, i1, j1)
            self.put(ws, i0, j0, [t], (xs[i0], ys[j0], xs[i1], ys[j1]), False, al)
        for im in page.get_image_info(xrefs=True):
            r = fitz.Rect(im["bbox"])
            if r.width < 8 or r.height < 8 or not r.intersects(self.clip) or r.get_area() > self.clip.get_area()*.8: continue
            try: self.picture(ws, page, r, X0, Y0)
            except Exception: pass
        art = []
        for q in self.art:
            q = q+(-2, -2, 2, 2)
            for o in [o for o in art if o.intersects(q)]: art.remove(o); q |= o
            art.append(q)
        for q in art[:60]:
            if q.get_area() < self.clip.get_area()*.3 and not any(q.contains(((t["x0"]+t["x1"])/2, (t["y0"]+t["y1"])/2)) for t in self.texts): self.picture(ws, page, q, X0, Y0, True)
        ws.sheet_view.showGridLines = False; w, h = self.clip.width, self.clip.height; ps = ws.page_setup; ps.orientation = "landscape" if w > h else "portrait"; ps.paperSize = 1 if max(w, h) < 900 else 3; ps.fitToWidth = 1; ps.fitToHeight = 1; ws.sheet_properties.pageSetUpPr.fitToPage = True; R = page.rect; full = self.clip.width > R.width*.8 or self.clip.width > 300 and self.clip == R; m = lambda v: max(.2, min(1.5, v/72)) if full else .4
        ws.page_margins.left, ws.page_margins.top, ws.page_margins.right, ws.page_margins.bottom = m(X0-R.x0), m(Y0-R.y0), m(R.x1-xs[-1])*.9, .3; ws.page_margins.header = ws.page_margins.footer = 0
    def aligned(self):
        """Cells above each other share one alignment, so numbers line up as they do on the page."""
        g = {}
        for r, ins in self.cells:
            if ins and not any(t["rot"] for t in ins): g.setdefault((round(r[0]/2), round(r[2]/2)), []).append((ins, min(t["x0"] for t in ins)-r[0], r[2]-max(t["x1"] for t in ins)))
        same = lambda v: max(v)-min(v) < 2.2
        for L_ in g.values():
            for size in (len(L_), len(L_)-1):  # the heading may differ from the rest
                B = L_[-size:] if size else []
                if len(B) < 2: continue
                l, e, m = [b[1] for b in B], [b[2] for b in B], [b[1]-b[2] for b in B]; al = "left" if same(l) and not same(e) else "right" if same(e) and not same(l) else "center" if same(m) and not same(l) else None
                if al: [t.update(al=al) for b in B for t in b[0]]; break
    @staticmethod
    def picture(ws, page, r, X0, Y0, clear=False):
        pm = page.get_pixmap(clip=r, dpi=200, annots=False, alpha=clear); p = Pic(io.BytesIO(pm.tobytes("png"))); p.anchor = AbsoluteAnchor(pos=XDRPoint2D(int(max(0, r.x0-X0)*EMU), int(max(0, r.y0-Y0)*EMU)), ext=XDRPositiveSize2D(int(r.width*EMU), int(r.height*EMU))); ws.add_image(p)
    @staticmethod
    def side(r): return Side(style="hair" if r[3] < .3 and r[3] > 0 else "thin" if r[3] < 1.4 else "medium" if r[3] < 2.6 else "thick", color=r[4])
    @staticmethod
    def face(f):
        base = re.split(r"[-,]", re.sub(r"^[A-Z]{6}\+", "", f))[0]; return {"Helvetica": "Arial", "ArialMT": "Arial", "LiberationSans": "Arial", "Times": "Times New Roman", "TimesNewRoman": "Times New Roman", "TimesNewRomanPSMT": "Times New Roman", "Courier": "Courier New", "CourierNew": "Courier New", "SegoeUI": "Segoe UI", "GlyphLessFont": "Arial"}.get(base, re.sub(r"(PS)?MT$", "", base)) or "Arial"
    def put(self, ws, i, j, T, r, boxed, al=None):
        c = ws.cell(j+1, i+1); T = sorted(T, key=lambda t: (round(t["y0"]), t["x0"])) if not T[0]["rot"] else sorted(T, key=lambda t: t["x0"]); a = max(T, key=lambda t: len(t["s"])); s = "\n".join(t["s"] for t in T); n = number(s) if len(T) == 1 else None
        if len(T) > 1 and boxed:  # a wrapped paragraph flows again; separate short lines stay separate
            wide = max(t["x1"]-t["x0"] for t in T)
            if all(t["x1"]-t["x0"] > (r[2]-r[0])*.62 for t in T[:-1]) and wide > a["size"]*8: s = " ".join(t["s"] for t in T)
        look = lambda t: (t["b"], t["i"], t["c"], round(t["size"])); rich = not n and len(T) == 1 and T[0].get("runs") and len({look(q) for _, q in T[0]["runs"]}) > 1
        if n: c.value, c.number_format = n
        elif rich: c.value = CellRichText(*[TextBlock(InlineFont(rFont=self.face(q["font"]), sz=max(4, round(q["size"]*2)/2), b=q["b"], i=q["i"], color=q["c"]), x) for x, q in T[0]["runs"]])
        else: c.value = s; c.data_type = "s"
        x0, x1, y0, y1 = min(t["x0"] for t in T), max(t["x1"] for t in T), min(t["y0"] for t in T), max(t["y1"] for t in T); l, g = x0-r[0], r[2]-x1; u, d = y0-r[1], r[3]-y1; h = al or a.get("al") or ("left" if not boxed else "center" if abs(l-g) < max(3, (r[2]-r[0])*.04) and l > 4.5 else "right" if g < 9 and l > g*1.6+4 else "left"); v = "center" if abs(u-d) < max(3.5, (u+d)*.55) else "top" if u < d else "bottom"
        base = self.face(a["font"]); room = r[2]-r[0]-(x1-x0); indent = min(15, max(1, int(l/6.5))) if h == "left" and boxed and l > 3 and (len(T) > 1 or room > 9) else min(15, int(g/6.5)) if h == "right" and boxed and g > 8 else 0
        if h == "right" and boxed and 3 < g <= 8 and room > 5:  # the small gap the page has before the line
            if n: c.number_format = ";".join(q+"_ " for q in c.number_format.split(";"))
            elif not rich: c.number_format = "@_ "
            else: indent = 1
        c.font = Font(name=base, size=max(4, round(a["size"]*2)/2), bold=a["b"], italic=a["i"], color=a["c"] if a["c"] != "FFFFFF" or any(q.contains(((x0+x1)/2, (y0+y1)/2)) for q, _ in self.fills) else "000000")
        c.alignment = Alignment(horizontal=h, vertical=v, wrap_text=bool(boxed and not n and (len(T) > 1)), text_rotation=a["rot"], shrink_to_fit=bool(n) or None if not (boxed and len(T) > 1) else None, indent=indent)


def upright(doc, n):
    """A copy of the page with markups baked in and no page rotation."""
    p = doc[n]; ways = {}
    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []): k = round(l["dir"][0]), round(l["dir"][1]); ways[k] = ways.get(k, 0)+sum(len(s["text"]) for s in l["spans"])
    d = max(ways, key=ways.get) if ways else None; turn = {(1, 0): 0, (0, 1): 270, (-1, 0): 180, (0, -1): 90}.get(d, 0) if ways else p.rotation; p.set_rotation(turn)
    if not turn: return p
    d = fitz.open(); q = d.new_page(width=p.rect.width, height=p.rect.height); p.set_rotation(0); q.show_pdf_page(q.rect, doc, n, rotate=-turn); upright.keep = getattr(upright, "keep", [])+[d]; return q


def convert(doc, pages, out, tell):
    doc = fitz.open("pdf", doc.tobytes()); doc.bake(); wb = Workbook(); wb.remove(wb.active); names = set()
    def sheet(t):
        i, s = 2, t
        while s in names: s = f"{t} ({i})"; i += 1
        names.add(s); return wb.create_sheet(s)
    for i, n in enumerate(pages):
        tell(i, len(pages)); page = upright(doc, n); w, h = page.rect.width, page.rect.height
        if max(w, h) > 1300 or len(page.get_cdrawings()) > 1500:  # a drawing: its schedules become sheets, and the drawing itself a picture
            k = 0
            for t in page.find_tables().tables:
                cells = [c for r in t.extract() for c in r]
                if t.row_count < 3 or t.col_count < 2 or sum(bool((c or "").strip()) for c in cells) < len(cells)*.6: continue
                q = Page(page, fitz.Rect(t.bbox))
                if q.layout(): k += 1; q.write(sheet(f"Page {n+1} table {k}"), page)
            ws = sheet(f"Page {n+1} drawing" if k else f"Page {n+1}"); pm = page.get_pixmap(dpi=min(150, int(4500/max(w, h)*72))); p = Pic(io.BytesIO(pm.tobytes("png"))); f = min(1, 1400/max(w, h)); p.width, p.height = w*f, h*f; ws.add_image(p, "A1"); ws.sheet_view.showGridLines = False; ws.page_setup.orientation = "landscape" if w > h else "portrait"; ws.page_setup.paperSize = 3; ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1; ws.sheet_properties.pageSetUpPr.fitToPage = True; continue
        q = Page(page); ws = sheet(f"Page {n+1}")
        if q.layout(): q.write(ws, page)
        elif page.get_images(): Page.picture(ws, page, page.rect, 0, 0)
    wb.save(out); tell(len(pages), len(pages))
