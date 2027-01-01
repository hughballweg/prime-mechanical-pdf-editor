"""Two versions of a drawing set: pairs the sheets, lines them up, finds what changed, and makes a PDF that shows it.
In that PDF the older version is red and the newer one blue, laid over each other so that whatever is the same turns black. It is all still linework, sharp at any zoom."""
import json, math, re, statistics
import fitz
from . import geom as G, layers, sheets
from .engine import Pdf, page_scales, pdfstr


class Late:
    """numpy, loaded when a comparison needs it, so that the program itself starts as fast as before"""
    def __getattr__(self, k): import numpy; return getattr(numpy, k)


np = Late()
OLD, NEW = (.93, .2, .15), (.03, .55, 1); MARK = {"added": "#1565c0", "removed": "#d3202f", "changed": "#7b2fbe", "repeat": "#8a93a6"}
VIEWS = ("Both versions", "Older version", "Newer version"); DPI = 300


# ---------------------------------------------------------------- which sheet belongs with which
def pair(old, new, W1=(), W2=()):
    """old, new: [(number, name)] for each page; W1, W2: the set of words on each. -> [(old page or None, new page or None)], the newer set's order, then the sheets that are gone."""
    got = {}; left = list(range(len(old))); by = {}
    for i, (no, _) in enumerate(old): no and by.setdefault(sheets.same(no), []).append(i)
    for j, (no, _) in enumerate(new):
        L = by.get(sheets.same(no)) if no else None
        if L: got[j] = L.pop(0); left.remove(got[j])
    rest = [j for j in range(len(new)) if j not in got and not (new[j][0] and by)]; free = [i for i in left if not (old[i][0] and any(no for no, _ in new))]
    if len(rest) == len(free): pairs = zip(rest, free)   # no numbers to go by: the order is the best guess
    else:
        pairs = []; pool = list(free)
        for j in rest:
            a = W2[j] if j < len(W2) else set(); best = max(pool, key=lambda i: len(a & W1[i])/max(1, len(a | W1[i])) if i < len(W1) else 0, default=None)
            if best is None: continue
            if (len(a & W1[best])/max(1, len(a | W1[best])) if best < len(W1) else 0) > .35 or not a and not W1[best]: pool.remove(best); pairs.append((j, best))
    for j, i in pairs: got[j] = i; left.remove(i)
    return [(got.get(j), j) for j in range(len(new))]+[(i, None) for i in left]


# ---------------------------------------------------------------- lining up
def upright(path, markups):
    """A copy with every page drawn upright, and with markups part of the page or gone."""
    d = fitz.open(path)
    if not markups:
        for p in d:
            for a in list(p.annots() or []): p.delete_annot(a)
    layers.bake(d, bool(markups), True)
    for p in d: p.rotation and p.remove_rotation()
    return fitz.open(stream=d.tobytes(garbage=1), filetype="pdf")


def ink(page, W, H, f, s=1, dx=0, dy=0):
    """What is drawn on the page, as true and false, on a canvas of W x H points at f pixels to the point. s, dx, dy move the page over the other one."""
    w, h = max(1, round(W*f)), max(1, round(H*f)); out = np.zeros((h, w), bool); pm = page.get_pixmap(matrix=fitz.Matrix(s*f, 0, 0, s*f, dx*f, dy*f), colorspace=fitz.csGRAY, alpha=False, annots=False); a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width] < 212
    x, y = pm.x, pm.y; x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x+a.shape[1]), min(h, y+a.shape[0])
    if x1 > x0 and y1 > y0: out[y0:y1, x0:x1] = a[y0-y:y1-y, x0-x:x1-x]
    return out


def words(page): return [(w[4], (w[0]+w[2])/2, (w[1]+w[3])/2, w[0], w[1], w[2], w[3]) for w in page.get_text("words")]


def scanned(p): return any(abs((fitz.Rect(i["bbox"]) & p.rect).get_area()) > .7*p.rect.get_area() for i in p.get_image_info())


def line_up(a, b, wa, wb):
    """How the older page must be sized and moved to lie on the newer one. -> (scale, dx, dy, how much of it then agrees)"""
    W, H = b.rect.width, b.rect.height; r = W/a.rect.width; sizes = [1] if abs(r-1) < .003 else [r, 1]; best = None; c = 900/max(W, H); B = ink(b, W, H, c)
    if not B.any(): return sizes[0], 0, 0, 0
    fine = min(DPI/72, 4200/max(W, H)); BF = ink(b, W, H, fine)
    for s in sizes:
        A = ink(a, W, H, c, s)
        if not A.any(): continue
        F = np.fft.irfft2(np.fft.rfft2(B.astype(np.float32))*np.conj(np.fft.rfft2(A.astype(np.float32))), B.shape); y, x = np.unravel_index(int(F.argmax()), F.shape); y, x = (y-B.shape[0] if y > B.shape[0]/2 else y), (x-B.shape[1] if x > B.shape[1]/2 else x)
        ys, xs = np.nonzero(ink(a, W, H, fine, s)); step = max(1, len(ys)//60000); ys, xs = ys[::step], xs[::step]; h, w = BF.shape
        def score(u, v):
            yy, xx = ys+v, xs+u; k = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w); return BF[yy[k], xx[k]].sum()/max(1, len(ys))
        zero = max((score(u, v), -abs(u)-abs(v), u, v) for u in (-1, 0, 1) for v in (-1, 0, 1)); q = fine/c; k = math.ceil(q)+1; top = max((score(u, v), -abs(u)-abs(v), u, v) for u in range(round(x*q)-k, round(x*q)+k+1) for v in range(round(y*q)-k, round(y*q)+k+1))
        t = zero if zero[0] >= top[0]-.02 else top; dx, dy = (0, 0) if t is zero and abs(t[2]) <= 1 and score(0, 0) >= t[0]-.05 else (t[2]/fine, t[3]/fine)
        # words that are the same in both tell the distance more finely than pixels can
        P = {}; [P.setdefault(w[0], []).append(w) for w in wb]; D = [(p[1]-w[1]*s, p[2]-w[2]*s) for w in wa for p in P.get(w[0], ()) if abs(p[1]-w[1]*s-dx) < 1.6/fine and abs(p[2]-w[2]*s-dy) < 1.6/fine]
        if len(D) > 5: dx, dy = statistics.median(d[0] for d in D), statistics.median(d[1] for d in D)
        if best is None or t[0] > best[3]+.03: best = (s, dx if abs(dx) > .05 else 0, dy if abs(dy) > .05 else 0, float(t[0]))
    return best or (sizes[0], 0, 0, 0)


# ---------------------------------------------------------------- finding changes
def wide(m, r):
    """Everything within r pixels counts too."""
    for ax in (0, 1):
        o = m.copy()
        for k in range(1, r+1):
            if ax: o[:, k:] |= m[:, :-k]; o[:, :-k] |= m[:, k:]
            else: o[k:] |= m[:-k]; o[:-k] |= m[k:]
        m = o
    return m


def clusters(add, gone, cell, gap):
    """Neighboring differences belong together. -> [(x0, y0, x1, y1, added, removed)] in pixels"""
    h, w = add.shape; H, W = -(-h//cell), -(-w//cell); small = lambda m: np.pad(m, ((0, H*cell-h), (0, W*cell-w))).reshape(H, cell, W, cell).sum((1, 3)); a, g = small(add), small(gone); on = (a+g) > 0; left = {(int(y), int(x)) for y, x in zip(*np.nonzero(on))}; out = []; near = [(v, u) for v in range(-gap, gap+1) for u in range(-gap, gap+1) if v or u]
    while left:
        q = [left.pop()]; seen = list(q)
        while q:
            y, x = q.pop()
            for v, u in near:
                t = (y+v, x+u)
                if t in left: left.remove(t); q.append(t); seen.append(t)
        ys, xs = [t[0] for t in seen], [t[1] for t in seen]; na, ng = sum(int(a[t]) for t in seen), sum(int(g[t]) for t in seen)
        if na+ng >= 9: out.append((min(xs)*cell, min(ys)*cell, (max(xs)+1)*cell, (max(ys)+1)*cell, na, ng))
    return out


def reading(L): return " ".join(w[0] for w in sorted(L, key=lambda w: (round(w[2]/5), w[1])))
def short(t, n=90): return t if len(t) <= n else t[:n].rsplit(" ", 1)[0]+"\u2026"


def differ(a, b):
    """-> {"fit": (scale, dx, dy), "same": how much agrees, "marks": [{"box", "kind", "was", "now"}]}"""
    wa, wb = words(a), words(b); W, H = b.rect.width, b.rect.height; s, dx, dy, same = line_up(a, b, wa, wb); f = min(DPI/72, 4200/max(W, H)); r = max(1, round((.7 if same > .93 else 1.3)*f)); A, B = ink(a, W, H, f, s, dx, dy), ink(b, W, H, f); BW = wide(B, r); add, gone = B & ~wide(A, r), A & ~BW; still = s == 1 and (dx or dy)
    if still:   # the plan moved on the sheet, and its border and title block did not: what fits in either place is the same
        A0 = ink(a, W, H, f); add &= ~wide(A0, r); k = A0 & BW; u, v = round(dx*f), round(dy*f); h, w = k.shape; m = np.zeros_like(k); m[max(0, v):min(h, h+v), max(0, u):min(w, w+u)] = k[max(0, -v):min(h, h-v), max(0, -u):min(w, w-u)]; gone &= ~wide(m, 1)
    hard = (B & ~wide(A, 1)) | (A & ~wide(B, 1)); na, nb = int(A.sum()), int(B.sum()); res = {"fit": (s, dx, dy), "same": same, "marks": [], "other": False}
    if na > 200 and nb > 200 and int(gone.sum()) > .7*na and int(add.sum()) > .7*nb: res["other"] = True; return res   # not the same drawing at all
    P = {}; [P.setdefault(w[0], []).append(w) for w in wb]; Q = {}; A2 = [(w[0], w[1]*s+dx, w[2]*s+dy, w[3]*s+dx, w[4]*s+dy, w[5]*s+dx, w[6]*s+dy) for w in wa]; [Q.setdefault(w[0], []).append(w) for w in A2]; close = lambda w, M: any(abs(p[1]-w[1]) < 3 and abs(p[2]-w[2]) < 3 for p in M.get(w[0], ()))
    if still: [Q.setdefault(w[0], []).append(w) for w in wa]
    was, now = [w for w, o in zip(A2, wa) if not close(w, P) and not (still and close(o, P))], [w for w in wb if not close(w, Q)]; cell = max(4, round(5*f)); gap = 3
    while True:
        L = clusters(add, gone, cell, gap)
        if len(L) <= 60 or gap >= 12: break
        gap += 3
    L = [[x0/f, y0/f, x1/f, y1/f, n, g] for x0, y0, x1, y1, n, g in L]
    def touch(p, q, m=4): return p[0]-m < q[2] and q[0]-m < p[2] and p[1]-m < q[3] and q[1]-m < p[3]
    read = [] if scanned(a) or scanned(b) else [w for w, M in [(w, now) for w in was]+[(w, was) for w in now] if any(touch(w[3:], o[3:], 0) for o in M)]
    for w in read:   # one changed digit is only a few pixels, so a word that became another counts by itself
        if not any(touch(q, w[3:], 0) for q in L) and hard[max(0, int(w[4]*f)):int(w[6]*f)+1, max(0, int(w[3]*f)):int(w[5]*f)+1].sum() >= 3: L.append([*w[3:], int(w in now), int(w in was)])
    for w in was+now:   # a whole word goes in the box, not only the letter that changed
        for q in L:
            if touch(q, w[3:], 0): q[:4] = [min(q[0], w[3]), min(q[1], w[4]), max(q[2], w[5]), max(q[3], w[6])]
    i = 0
    while i < len(L):
        j = next((j for j in range(len(L)) if j != i and touch(L[i], L[j])), None)
        if j is None: i += 1; continue
        p, q = L[i], L[j]; L[i] = [min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3]), p[4]+q[4], p[5]+q[5]]; L.pop(j); i = 0
    for q in L:
        inside = lambda w: q[0]-3 <= w[1] <= q[2]+3 and q[1]-3 <= w[2] <= q[3]+3; t, u = reading(filter(inside, was)), reading(filter(inside, now)); kind = "added" if q[5] <= .1*q[4] and not t else "removed" if q[4] <= .1*q[5] and not u else "changed"
        res["marks"].append({"box": [max(2, q[0]-7), max(2, q[1]-7), min(W-2, q[2]+7)-max(2, q[0]-7), min(H-2, q[3]+7)-max(2, q[1]-7)], "kind": kind, "was": t, "now": u})
    res["marks"].sort(key=lambda m: (round(m["box"][1]/60), m["box"][0])); return res


def note(m):
    if m["was"] and m["now"]: return f"Was: {short(m['was'])}\nNow: {short(m['now'])}"
    if m["now"]: return "Added: "+short(m["now"])
    if m["was"]: return "Removed: "+short(m["was"])
    return {"added": "Lines added", "removed": "Lines removed", "changed": "Lines changed"}[m["kind"]]


def repeats(D):
    """The same spot changed on most sheets, such as the date in the title block. Those are marked quietly and not counted."""
    S = [d for d in D if d and not d["other"]]
    if len(S) < 4: return
    def alike(p, q): x = max(0, min(p[0]+p[2], q[0]+q[2])-max(p[0], q[0])); y = max(0, min(p[1]+p[3], q[1]+q[3])-max(p[1], q[1])); return x*y > .5*max(p[2]*p[3], q[2]*q[3])
    for d in S:
        for m in d["marks"]:
            m["often"] = sum(any(alike(m["box"], o["box"]) for o in e["marks"]) for e in S) >= max(3, .6*len(S))
    for d in S:
        for m in d["marks"]:
            if m.pop("often"): m["kind"] = "repeat"


# ---------------------------------------------------------------- the result
def obj(doc, d, stream=None):
    x = doc.get_new_xref(); doc.update_object(x, d); stream is not None and doc.update_stream(x, stream.encode(), new=True); return x


def sheet(out, a, i, b, j, fit, ocs, states):
    """One page with the two versions: laid over each other, and each by itself."""
    r = (b[j] if j is not None else a[i]).rect; W, H = r.width, r.height; p = out.new_page(width=W, height=H); s, dx, dy = fit
    if i is not None: q = a[i].rect; p.show_pdf_page(fitz.Rect(dx, dy, dx+q.width*s, dy+q.height*s), a, i, keep_proportion=False)
    if j is not None: p.show_pdf_page(p.rect, b, j, keep_proportion=False)
    L = sorted(((n, x) for x, n, *_ in out.get_page_xobjects(p.number) if n.startswith("fzFrm")), key=lambda q: int(q[0][5:])); forms = {}
    L = [(n, int(re.search(rf"/{n} (\d+) 0 R", out.xref_object(out.page_xref(p.number), compressed=True)+res_of(out, p)).group(1))) for n, _ in L]
    if i is not None: forms["A"] = L.pop(0)[1]
    if j is not None: forms["B"] = L.pop(0)[1]
    box = f"{W:.3f} {H:.3f}"; tint = {k: obj(out, f"<</Type/XObject/Subtype/Form/BBox[0 0 {box}]/Group<</S/Transparency/I true/CS/DeviceRGB>>/Resources<</XObject<</P {x} 0 R>>/ExtGState<<{states}>>>>>>", f"q 1 g 0 0 {box} re f Q q /P Do Q q /C gs .5 g 0 0 {box} re f Q q /S gs {' '.join(map(str, OLD if k == 'A' else NEW))} rg 0 0 {box} re f Q") for k, x in forms.items()}
    T = ""
    for k, oc in (("A", "O1"), ("B", "O2")): T += f"/OC /{oc} BDC q /{k} Do Q EMC\n" if k in forms else ""
    T += "/OC /O0 BDC q "+("/TA Do " if "A" in tint else "")+("/M gs " if len(tint) > 1 else "")+("/TB Do " if "B" in tint else "")+"Q EMC"
    c = obj(out, "<<>>", T); x = out.page_xref(p.number); out.xref_set_key(x, "Contents", f"{c} 0 R"); out.xref_set_key(x, "Resources", "<</XObject<<"+"".join(f"/{k} {v} 0 R" for k, v in forms.items())+"".join(f"/T{k} {v} 0 R" for k, v in tint.items())+f">>/ExtGState<<{states}>>/Properties<<"+"".join(f"/O{n} {o} 0 R" for n, o in enumerate(ocs))+">>>>"); return W, H


def res_of(doc, p):
    t, v = doc.xref_get_key(p.xref, "Resources"); s = doc.xref_object(int(v.split()[0]), compressed=True) if t == "xref" else v; m = re.search(r"/XObject (\d+) 0 R", s); return s+(doc.xref_object(int(m[1]), compressed=True) if m else "")


def count(n, w="change"): return f"{n} {w}{'' if n == 1 else 's'}"


def summary(out, rows, names, total):
    """The first page: every sheet, what happened to it, and a click that goes there. rows: [(number, name, text, details, color, page or None)]"""
    reg, bold = fitz.Font("helv"), fitz.Font("hebo"); k = 0; p = None; links = []; y = 0; rgb = lambda c: tuple(G.rgb(c)); w_ = lambda t, s, f=reg: f.text_length(t, s)
    def cut(t, s, w, f=reg):
        t = t.encode("latin-1", "replace").decode("latin-1") if not t.isascii() else t
        while t and w_(t, s, f) > w: t = t[:-2].rstrip()+"." if len(t) > 3 else ""
        return t
    def put(x, y, t, s, c="#1c2747", b=False): p.insert_text((x, y), t, fontsize=s, fontname="hebo" if b else "helv", color=rgb(c))
    def page():
        nonlocal p, y, k
        p = out.new_page(pno=k, width=612, height=792); k += 1; y = 60
    page(); put(54, 72, "What changed", 24, b=True); put(54, 98, cut("Older: "+names[0], 10.5, 500), 10.5, "#d3202f"); put(54, 114, cut("Newer: "+names[1], 10.5, 500), 10.5, "#1565c0"); put(54, 138, total, 11); p.draw_line((54, 152), (558, 152), color=rgb("#c9d1e3"), width=.8); y = 172
    for no, name, text, more, col, to in rows:
        h = 20+12*len(more)
        if y+h > 740: page()
        put(54, y, cut(no or "-", 11, 70, bold), 11, b=True); put(130, y, cut(name, 11, 290), 11); put(558-w_(text, 11, bold), y, text, 11, col, True)
        for n, t in enumerate(more): put(130, y+14+12*n, cut(t, 9, 425), 9, "#5d6880")
        if to is not None: links.append((p.number, fitz.Rect(50, y-13, 562, y+h-15), to))
        y += h; p.draw_line((54, y-9), (558, y-9), color=rgb("#e6eaf3"), width=.5) if y < 740 else None
    return k, links


def run(job, tell):
    """job: a, b (files), names, pairs, an, bn (sheet numbers and names), only (leave out sheets without changes), markups, out"""
    a, b = upright(job["a"], job.get("markups")), upright(job["b"], job.get("markups")); P = job["pairs"]; D = []
    for k, (i, j) in enumerate(P): tell(k, len(P)+1); D.append(differ(a[i], b[j]) if i is not None and j is not None else None)
    repeats(D); tell(len(P), len(P)+1); out = fitz.open(); out.new_page(); ocs = [layers.add(out, n, k == 0) for k, n in enumerate(VIEWS)]; states = "/C<</Type/ExtGState/BM/Color>>/S<</Type/ExtGState/BM/Screen>>/M<</Type/ExtGState/BM/Multiply>>"; items, rows, labels, sc = [], [], [], {}; told = page_scales(fitz.open(job["b"])); n = 0; K = dict.fromkeys(("changed", "new", "gone", "same", "marks"), 0)
    for (i, j), d in zip(P, D):
        no, name = (job["bn"][j] if j is not None else job["an"][i]); no = no or f"Page {(j if j is not None else i)+1}"; marks = d["marks"] if d else []; real = [m for m in marks if m["kind"] != "repeat"]; more = []
        if i is None: text, col = "New sheet", MARK["added"]; K["new"] += 1
        elif j is None: text, col = "Taken out", MARK["removed"]; K["gone"] += 1
        elif d["other"]: text, col = "Redrawn", MARK["changed"]; K["changed"] += 1
        elif real: text, col = count(len(real)), MARK["changed"]; K["changed"] += 1; K["marks"] += len(real); more = [note(m).replace("\n", "   ") for m in real if m["was"] or m["now"]][:4]
        else: text, col = "Only the title block" if marks else "No changes", "#5d6880"; K["same"] += 1
        keep = not job.get("only") or i is None or j is None or d["other"] or real; rows.append([no, name, text, more, col, n+1 if keep else None])
        if not keep: continue
        W, H = sheet(out, a, i, b, j, d["fit"] if d else (1, 0, 0), ocs, states); n += 1; labels.append((n, no if (job["bn"][j] if j is not None else job["an"][i])[0] else "", name)); f = min(3, max(1, min(W, H)/792))
        if j is not None and j in told: sc[n] = told[j]
        for m in marks: items.append((n, {"type": "rect" if m["kind"] == "repeat" else "cloud", "box": m["box"], "color": MARK[m["kind"]], "width": .8*f if m["kind"] == "repeat" else 1.4*f, "op": .6 if m["kind"] == "repeat" else 1, "note": note(m)+("\nThe same spot changed on most sheets." if m["kind"] == "repeat" else ""), "cmp": m["kind"], "author": "Compare"}))
        if i is None or j is None or d["other"]: t = {"New sheet": "NEW SHEET", "Taken out": "SHEET TAKEN OUT", "Redrawn": "SHEET REDRAWN"}[text]; items.append((n, {"type": "stamp", "box": [24*f, 24*f, (G.text_w(t, 25, "sansB")+34)*f*.9, 42*f], "text": t, "color": col, "sub": "", "op": 1, "note": {"New sheet": "This sheet is only in the newer version.", "Taken out": "This sheet is only in the older version.", "Redrawn": "Almost nothing on this sheet matches the older one."}[text], "cmp": "sheet", "author": "Compare"}))
    parts = [count(K["marks"])+" on "+count(K["changed"], "sheet") if K["changed"] else "No changes found on sheets that are in both", f"{count(K['new'], 'new sheet')}" if K["new"] else "", f"{count(K['gone'], 'sheet')} taken out" if K["gone"] else "", f"{count(K['same'], 'sheet')} the same" if K["same"] else ""]; total = ", ".join(t for t in parts if t)+"."
    out.delete_page(0) if n else None; k, links = summary(out, rows, job["names"], total)
    if not n: out.delete_page(k)
    for m, r, to in links: out[m].insert_link({"kind": fitz.LINK_GOTO, "from": r, "page": to-1+k, "to": fitz.Point(0, 0)})
    for q, no, name in labels: sheets.put(out, q-1+k, no, name)
    out.set_toc([[1, "What changed", 1]]+[[1, f"{no} {name}".strip() or f"Page {q}", q+k] for q, no, name in labels]); c = out.pdf_catalog(); out.xref_set_key(c, "PMScales", pdfstr(json.dumps({q-1+k: v for q, v in sc.items()})) if sc else "null"); out.xref_set_key(c, "PMCompare", pdfstr(json.dumps({"old": job["names"][0], "new": job["names"][1], "total": total})))
    p = Pdf(data=out.tobytes(garbage=3, deflate=True), name="Compare.pdf"); items and p.add_marks([(q-1+k, m) for q, m in items])
    with open(job["out"], "wb") as f: f.write(p.data())
    tell(len(P)+1, len(P)+1)
