"""Shapes shared by the screen and the saved PDF.

A markup ("mark") is a plain dict. Its coordinates are in base space: the page as it is shown,
origin top left, y down, in points. shapes(mark) turns it into simple primitives that
paint() draws with Qt and stream() writes as PDF drawing commands.
"""
import math, re
import fitz

ID = (1, 0, 0, 1, 0, 0)
FONTS = {"sans": "helv", "sansB": "hebo", "sansI": "heit", "sansBI": "hebi"}
LH, PAD, K = 1.22, 4, .5523


def mul(m, n):
    """Apply n first, then m."""
    return (m[0]*n[0]+m[2]*n[1], m[1]*n[0]+m[3]*n[1], m[0]*n[2]+m[2]*n[3], m[1]*n[2]+m[3]*n[3],
            m[0]*n[4]+m[2]*n[5]+m[4], m[1]*n[4]+m[3]*n[5]+m[5])


def inv(m):
    d = m[0]*m[3]-m[1]*m[2]
    return (m[3]/d, -m[1]/d, -m[2]/d, m[0]/d, (m[2]*m[5]-m[3]*m[4])/d, (m[1]*m[4]-m[0]*m[5])/d)


def app(m, p):
    return (m[0]*p[0]+m[2]*p[1]+m[4], m[1]*p[0]+m[3]*p[1]+m[5])


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)]


def corners(b):
    x, y, w, h = b
    return [(x, y), (x+w, y), (x+w, y+h), (x, y+h)]


def dist(a, b):
    return math.hypot(a[0]-b[0], a[1]-b[1])


def clean(s):
    """Text limited to what the built-in PDF fonts can show."""
    s = s.replace("\u2032", "'").replace("\u2033", '"').replace("\u2300", "Ø").replace("\u2205", "Ø").replace("\t", "    ")
    return s.encode("cp1252", "replace").decode("cp1252")


def face(a, bold=False):
    """The font a mark is written in, as one word: sans, sansB, or a font's name and style such as Lato|BI."""
    from . import fonts
    b, i = bool(a.get("bold") or bold), bool(a.get("ital")); s = fonts.slot(a["font"], b, i) if a.get("font") else None
    return f"{a['font']}|{s}" if s else "sans"+"B"*b+"I"*i


def text_w(s, size, font="sans"):
    if "|" in font: from . import fonts; n, k = font.split("|"); return fonts.load(fonts.everything()[n][k]).text_length(clean(s), size)
    return fitz.get_text_length(clean(s), FONTS[font], size)


def wrap(text, width, size, font="sans"):
    out = []
    for line in text.split("\n"):
        cur = ""
        for word in re.findall(r"\S*\s*", line)[:-1] or [""]:
            if cur and text_w((cur+word).rstrip(), size, font) > width:
                out.append(cur.rstrip()); cur = ""
            while len(word) > 1 and text_w(word.rstrip(), size, font) > width:
                n = len(word)-1
                while n > 1 and text_w(word[:n], size, font) > width:
                    n -= 1
                out.append(word[:n]); word = word[n:]
            cur += word
        out.append(cur.rstrip())
    return out


# ---------------------------------------------------------------- measuring
SCALES = [(f'{t}" = 1\'-0"', 12/(72*v), "ft") for t, v in (("1/16", 1/16), ("3/32", 3/32), ("1/8", 1/8), ("3/16", 3/16), ("1/4", 1/4), ("3/8", 3/8), ("1/2", .5), ("3/4", .75), ("1", 1), ("1-1/2", 1.5), ("3", 3))]
SCALES += [(f'1" = {n}\'', 12*n/72, "ft") for n in (10, 20, 30, 40, 50, 60, 100)] + [(f"1:{n} (metric)", n/72, "m") for n in (20, 50, 100, 200, 500)]


def grain(sc):
    """The smallest step worth showing at this scale, in inches: a whole inch on a plan, a sixteenth on a detail."""
    k = sc["k"] if sc else 1/72
    return 1 if k > 2 else .5 if k > .6 else .25 if k > .3 else 1/16


def fmt_len(pt, sc):
    if not sc: return f'{pt/72:.2f}"'
    inch = pt*sc["k"]
    if sc["sys"] == "m":
        m = inch*.0254; return f"{m*1000:.0f} mm" if m < 1 else f"{m:.3f}".rstrip("0").rstrip(".")+" m"
    q = round(inch*16)/16
    if abs(q-inch) > .002: g = grain(sc); q = round(inch/g)*g  # typed sizes keep their sixteenths
    ft = int(q//12); q -= ft*12; n = int(q); f = round((q-n)*16); d = 16
    while f and f % 2 == 0: f //= 2; d //= 2
    return f"{ft}'-{n}{f' {f}/{d}' if f else ''}\""


def fmt_size(pt, sc):
    """Widths and diameters: small ones read better in inches."""
    if not sc or sc["sys"] == "m" or pt*sc["k"] >= 72: return fmt_len(pt, sc)
    q = round(pt*sc["k"]*16)/16; n = int(q); f = round((q-n)*16); d = 16
    while f and f % 2 == 0: f //= 2; d //= 2
    return f"{n if n or not f else ''}{' ' if n and f else ''}{f'{f}/{d}' if f else ''}\""


PLAN = 12/9  # inches a point stands for at 1/8" = 1'-0", used to draw ducts before a scale is set


def scale_named(name):
    s = next((s for s in SCALES if s[0] == name), None); return {"k": s[1], "sys": s[2], "name": s[0]} if s else None
def gap_for(real, sc):
    """How wide a duct of this many inches is on the page."""
    return real/(sc["k"] if sc else PLAN)


def wide(a):
    sc = a.get("scale"); return fmt_size(a["real"], {"k": 1, "sys": "ft"}) if a.get("real") and not sc else fmt_size(a["gap"], sc)


def parse_sizes(s, sc):
    """What someone types while drawing, such as 12' 6" or 10' x 8', as lengths on the page in points."""
    out = []
    for t in re.split(r"[x×*,]", s.lower()):
        t = t.strip()
        if not t: continue
        if re.fullmatch(r"\d*\.?\d+", t): v = float(t)*(1 if not sc else 1000/25.4 if sc["sys"] == "m" else 12)
        else: v = parse_len(t)
        if not v: return []
        out.append(v/(sc["k"] if sc else 1/72))
    return out


def fmt_area(a, sc):
    if not sc:
        return f"{a/5184:.2f} sq in"
    return f"{a*sc['k']**2*.00064516:.2f} m²" if sc["sys"] == "m" else f"{a*sc['k']**2/144:,.1f} sq ft"


def parse_len(s):
    """'12\\' 6 1/2\"' or '8 m' -> inches (0 when it can't be read)."""
    s = s.strip().lower().replace("′", "'").replace("’", "'").replace("″", '"').replace("”", '"')
    m = re.fullmatch(r"([\d.]+)\s*(mm|cm|m)", s)
    if m:
        return float(m[1])*{"mm": 1, "cm": 10, "m": 1000}[m[2]]/25.4
    m = re.fullmatch(r"(?:([\d.]+)\s*(?:'|ft|feet|foot))?[\s-]*(?:(\d+(?:\.\d+)?)(?!\s*/))?[\s-]*(?:(\d+)\s*/\s*(\d+))?\s*(?:\"|in|inches)?", s)
    if not m or not s or not any(m.groups()):
        return 0
    f = int(m[3])/int(m[4]) if m[3] and int(m[4]) else 0
    rest = float(m[2] or 0)+f
    return rest*12 if m[1] is None and '"' not in s and "in" not in s else float(m[1] or 0)*12+rest


def path_len(p):
    return sum(dist(a, b) for a, b in zip(p, p[1:]))


def poly_area(p):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(p, p[1:]+p[:1]))/2)


def scaled(a): return a["type"] in ("length", "perimeter", "area", "duct", "angle") or a.get("cad") or a["type"] == "symbol" and bool(a.get("real"))


def turned(a):
    """The angle between the two legs, 0 to 180."""
    p, v, q = a["pts"]; d = abs(math.degrees(math.atan2(p[1]-v[1], p[0]-v[0])-math.atan2(q[1]-v[1], q[0]-v[0]))) % 360; return min(d, 360-d)


def measured(a):
    t, sc = a["type"], a.get("scale")
    if t in ("length", "perimeter"): return fmt_len(path_len(a["pts"]), sc)
    if t == "area": return fmt_area(poly_area(a["pts"]), sc)
    if t == "symbol": return f"{fmt_size(a['real'][0], {'k': 1, 'sys': 'ft'})} × {fmt_size(a['real'][1], {'k': 1, 'sys': 'ft'})}" if a.get("real") else ""
    if t == "count": return f"{len(a['pts'])} counted"
    if t == "angle": return f"{turned(a):.1f}".rstrip("0").rstrip(".")+"°"
    if t == "duct": return f"{fmt_len(path_len(a['pts']), sc)}, {wide(a)} wide"
    if t == "notes": return "\n".join([a["title"]]+[f"{r['n']}. {r['t']}" for r in a["rows"]])
    if t in ("scalebox", "scalearea"): return scale_words(a["scale"])
    if not a.get("cad"): return ""
    if t in ("line", "polyline"): return fmt_len(path_len(a["pts"]), sc)
    if t == "polygon": return f"{fmt_len(path_len(a['pts']+a['pts'][:1]), sc)} around, {fmt_area(poly_area(a['pts']), sc)}"
    if t == "rect": return f"{fmt_len(a['box'][2], sc)} × {fmt_len(a['box'][3], sc)}"
    if t == "ellipse": return ("Ø "+fmt_size(a["box"][2], sc)) if abs(a["box"][2]-a["box"][3]) < .05 else f"{fmt_len(a['box'][2], sc)} × {fmt_len(a['box'][3], sc)}"
    if t == "arc": c = circle(a["pts"]); return "R "+fmt_len(c[2], sc) if c else ""
    return ""


# ---------------------------------------------------------------- clouds with callouts and numbered notes, and the scale box
def page_k(w, h): return min(2.6, max(1, min(w, h)/640))


def outline(c): return corners(c["box"]) if "box" in c else c["pts"]


def nearest(p, pts):
    """The closest point of a closed outline."""
    best = None
    for a, b in zip(pts, pts[1:]+pts[:1]):
        d = dist(a, b); u = 0 if not d else max(0, min(1, ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/d/d)); q = (a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u)
        if best is None or dist(p, q) < dist(p, best): best = q
    return best


def within(p, pts):
    odd = False
    for a, b in zip(pts, pts[1:]+pts[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0]: odd = not odd
    return odd


def touch(c, box):
    """Where the arrow from a callout box meets the cloud."""
    x, y, w, h = box; O = outline(c); e, q = min(((e, nearest(e, O)) for e in ((x, y+h/2), (x+w, y+h/2), (x+w/2, y), (x+w/2, y+h))), key=lambda v: dist(*v)); d = dist(e, q)
    if d < 1e-6 or within(e, O): return q
    r = min((6*c.get("k", 1)+c.get("width", 1.5)*1.5)*.8, d*.5); return q[0]+(e[0]-q[0])/d*r, q[1]+(e[1]-q[1])/d*r  # the bumps stick out this far


def near_cloud(c, box):
    """A note number's box, kept within a short distance of its cloud."""
    x, y, w, h = box; p = (x+w/2, y+h/2); O = outline(c); q = nearest(p, O); d = dist(p, q); far = 58*c.get("k", 1)
    if d <= far or within(p, O): return list(box)
    return [q[0]+(p[0]-q[0])/d*far-w/2, q[1]+(p[1]-q[1])/d*far-h/2, w, h]


def follow(marks, was=None, moved=()):
    """What has to change so that callouts point at their clouds and note numbers stay close. was: clouds before they moved, by id."""
    C = {a["id"]: a for a in marks if a["type"] in ("cloud", "polycloud") and a.get("id")}; out = []
    for a in marks:
        c = C.get(a.get("cloud"))
        if not c or a["type"] not in ("callout", "ref"): continue
        b = dict(a)
        if a["type"] == "callout": b["tip"] = touch(c, a["box"]); same = a.get("tip") and dist(a["tip"], b["tip"]) < .02
        else:
            o = (was or {}).get(c["id"]); x, y, w, h = a["box"]
            if o and a.get("id") not in moved:
                p, q = bounds(o), bounds(c)
                if abs(p[2]-q[2]) < .01 and abs(p[3]-q[3]) < .01: x += q[0]-p[0]; y += q[1]-p[1]
            b["box"] = near_cloud(c, [x, y, w, h]); same = dist(a["box"][:2], b["box"][:2]) < .02
        if not same: out.append(b)
    return out


def hexagon(x, y, w, h): return poly([(x, y+h/2), (x+w/4, y), (x+w*3/4, y), (x+w, y+h/2), (x+w*3/4, y+h), (x+w/4, y+h)], True)


def numbered(n, x, y, w, color, lw):
    """A hexagon with its number."""
    h = w*.866; s = h*.56; return [{"d": hexagon(x, y, w, h), "stroke": color, "w": lw, "fill": "#ffffff", "fop": 1}, {"text": n, "x": x+(w-text_w(n, s, "sansB"))/2, "y": y+h/2+s*.36, "size": s, "font": "sansB", "color": color}]


def notes_plan(a):
    """Where each line of a notes box goes, in its own space: [(row, x, y, width, height, lines)]. Row None is the title."""
    _, fw, _ = frame(a); s = a["size"]; p = PAD*1.6*a.get("k", 1); F = face(a); T = wrap(a["title"], fw-2*p, s*1.25, face(a, True)); y = p; out = [(None, p, y, fw-2*p, len(T)*s*1.25*LH, T)]; y += out[0][4]+s*.5; x = p+s*2.9
    for i, r in enumerate(a["rows"]):
        L = wrap(r["t"], fw-x-p, s, F) if r["t"].strip() else [""]; h = max(s*2, len(L)*s*LH); out.append((i, x, y+(s*2-s*LH)/2 if len(L) == 1 else y, fw-x-p, max(s*LH, len(L)*s*LH), L)); y += h+s*.5
    return out, y+p-s*.5


def fit_notes(a): set_size(a, frame(a)[1], max(notes_plan(a)[1], a.get("tall", 0))); return a


def scale_words(sc):
    if sc.get("name") and sc["name"] != "set by hand": return "SCALE: "+sc["name"].replace(" (metric)", "")
    v = 72*sc["k"]; return f"SCALE: 1:{v:,.4g} (measured)" if sc["sys"] == "m" else f"SCALE: 1\" = {v/12:,.2f}' (measured)" if v >= 12 else f"SCALE: 1\" = {v:.2f}\" (measured)"


def scale_plan(sc, paper, k, zoom=1, width=0):
    """The parts of a scale box: a bar in real sizes, and under it a ruler in true paper inches, both starting at the same place.
    zoom makes the words larger or smaller. The bar and the ruler never change, or they would no longer be true."""
    m = sc["sys"] == "m"; big = min(paper) > 640; unit = 72/2.54 if m else 72; n = (7 if big else 5) if m else 3 if big else 2; L = n*unit
    S = [v*10**e/25.4 for e in range(0, 8) for v in (1, 2, 5)] if m else [.125, .25, .5, 1, 2, 3, 6]+[12*v*10**e for e in range(0, 7) for v in (1, 2, 5)]
    step = max([v for v in S if 4*v/sc["k"] <= L*1.02] or S[:1]); mm = lambda v: v*25.4
    name = lambda v: "0" if not v else (f"{mm(v)/1000:g} m" if mm(v) >= 999.9 else f"{mm(v):.0f} mm") if m else f"{v/12:g}'" if step >= 12 else fmt_size(v, {"k": 1, "sys": "ft"})
    s = 5.8*k*zoom; p = 7*k*max(.7, min(2, zoom)); t = scale_words(sc); least = max(L, 4*step/sc["k"])+2*p+s*2.6; w = max(least, width); end = f"{n} cm" if m else f'{n}"'
    say = wrap(f"Measure it: the ruler is {end} long when this sheet is printed at full size, {paper[0]/72:.4g} x {paper[1]/72:.4g} in.", w-2*p, s); return {"s": s, "p": p, "w": w, "h": p*2+s*7.2+len(say)*s*LH, "step": step, "bar": step/sc["k"], "labels": [name(step*i) for i in range(5)], "unit": unit, "n": n, "cm": m, "say": say}


def resize_box(a, i, nb):
    """Drag knob i of a notes box or a scale box so that it covers nb. Corners make the words larger too; sides only give more room. The opposite edge holds still."""
    x, y, w, h = a["box"]; f = max(nb[2]/w, nb[3]/h) if i % 2 == 0 else 1
    if a["type"] == "notes":
        f = max(f, 4/a["size"]); a["size"] *= f; W = max(60*a.get("k", 1), w*f if i % 2 == 0 else nb[2]); a["tall"] = (a.get("tall", 0)*f) if i % 2 == 0 else nb[3] if i in (1, 5) else a.get("tall", 0); set_size(a, W, h); fit_notes(a)
    else:
        plan = lambda z: scale_plan(a["scale"], a["paper"], a.get("k", 1), z, nb[2]); lo, hi = .6, 6
        if i % 2 == 0:  # a corner: the largest words that fit in the frame being dragged
            for _ in range(24): m = (lo+hi)/2; q = plan(m); lo, hi = (m, hi) if q["w"] <= nb[2]+.01 and q["h"] <= nb[3]+.01 else (lo, m)
            a["zoom"] = lo
        q = plan(a.get("zoom", 1)); a["box"] = [x, y, q["w"], max(q["h"], nb[3])]
    if i in (0, 6, 7): a["box"][0] = x+w-a["box"][2]
    if i in (0, 1, 2): a["box"][1] = y+h-a["box"][3]
    return a


def area_tag(a):
    """The small name plate in the corner of a scale area: its box and the size of its words."""
    s = 7*a.get("k", 1); t = scale_words(a["scale"]); w = text_w(t, s, "sansB")+s*1.2; f = min(1, a["box"][2]/w); return (a["box"][0], a["box"][1], w*f, s*1.8*f), s*f, t
def area_shapes(a):
    c, lw = a.get("color", "#7b2fbe"), .9*a.get("k", 1); b, s, t = area_tag(a); return [{"d": poly(corners(a["box"]), True), "stroke": c, "w": lw, "dash": [lw*7, lw*4]}, {"d": poly(corners(b), True), "fill": c, "fop": 1}, {"text": t, "x": b[0]+s*.6, "y": b[1]+s*1.24, "size": s, "font": "sansB", "color": "#ffffff"}]


def scale_shapes(a):
    m, fw, fh = frame(a); q = scale_plan(a["scale"], a["paper"], a.get("k", 1), a.get("zoom", 1), fw-.01); s, p, c = q["s"], q["p"], a.get("color", "#111111"); lw = max(.5, s*.07); x0 = p+s*.5; it = [{"d": poly(corners((0, 0, fw, fh)), True), "stroke": c, "w": lw*1.6, "fill": "#ffffff", "fop": 1}]
    put = lambda t, x, y, font="sans", size=s: it.append({"text": t, "x": x, "y": y, "size": size, "font": font, "color": c}); mid = lambda t, x, y: put(t, max(p*.4, x-text_w(t, s)/2), y); y = p+s*1.5
    t = scale_words(a["scale"]); z = min(s*1.5, s*1.5*(fw-2*p)/max(1, text_w(t, s*1.5, "sansB"))); put(t, p, y, "sansB", z); y += s*1.75
    for i, l in enumerate(q["labels"]): mid(l, x0+q["bar"]*i, y)
    y += s*.4
    for i in range(4): it.append({"d": poly(corners((x0+q["bar"]*i, y, q["bar"], s*.8)), True), "stroke": c, "w": lw, "fill": "#ffffff" if i % 2 else c, "fop": 1})
    y += s*2; e = x0+q["n"]*q["unit"]; it.append({"d": poly([(x0, y), (e, y)]), "stroke": c, "w": lw}); D = 2 if q["cm"] else 8
    for i in range(q["n"]*D+1): f = i % D; h = s*(1 if not f else .75 if f*2 == D else .55 if not q["cm"] and f % 2 == 0 else .35); x = x0+i*q["unit"]/D; it.append({"d": poly([(x, y), (x, y-h)]), "stroke": c, "w": lw})
    y += s*1.15
    for i in range(q["n"]+1): mid(("0" if not i else f"{i} cm" if q["cm"] else f'{i}"'), x0+i*q["unit"], y)
    y += s*.4
    for i, l in enumerate(q["say"]): put(l, p, y+s*.95+i*s*LH)
    return [{"g": m, "items": it}]


# ---------------------------------------------------------------- primitives
def poly(pts, close=False):
    return [("L" if i else "M", *p) for i, p in enumerate(pts)] + ([("Z",)] if close else [])


def oval(x, y, w, h):
    a, b = w/2, h/2; cx, cy = x+a, y+b
    return [("M", cx+a, cy), ("C", cx+a, cy+b*K, cx+a*K, cy+b, cx, cy+b), ("C", cx-a*K, cy+b, cx-a, cy+b*K, cx-a, cy), ("C", cx-a, cy-b*K, cx-a*K, cy-b, cx, cy-b), ("C", cx+a*K, cy-b, cx+a, cy-b*K, cx+a, cy), ("Z",)]


def cloud(pts, r):
    s = 1 if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(pts, pts[1:]+pts[:1])) > 0 else -1
    d = [("M", *pts[0])]
    for a, b in zip(pts, pts[1:]+pts[:1]):
        L = dist(a, b)
        if not L:
            continue
        n = max(1, round(L/(r*1.7))); ux, uy = (b[0]-a[0])/n, (b[1]-a[1])/n; ox, oy = uy*s*.62, -ux*s*.62
        for j in range(n):
            x, y = a[0]+ux*j, a[1]+uy*j
            d.append(("C", x+ox-ux*.12, y+oy-uy*.12, x+ux*1.12+ox, y+uy*1.12+oy, x+ux, y+uy))
    return d+[("Z",)]


def smooth(s):
    if len(s) < 3:
        return poly(s if len(s) > 1 else [s[0], (s[0][0]+.1, s[0][1])])
    d, p = [("M", *s[0])], s[0]
    for i in range(1, len(s)):
        c = s[i]; e = c if i == len(s)-1 else ((c[0]+s[i+1][0])/2, (c[1]+s[i+1][1])/2)
        d.append(("C", p[0]+(c[0]-p[0])*2/3, p[1]+(c[1]-p[1])*2/3, e[0]+(c[0]-e[0])*2/3, e[1]+(c[1]-e[1])*2/3, *e)); p = e
    return d


def head(tip, frm, L):
    t = math.atan2(tip[1]-frm[1], tip[0]-frm[0])
    return poly([tip, (tip[0]-L*math.cos(t-.36), tip[1]-L*math.sin(t-.36)), (tip[0]-L*math.cos(t+.36), tip[1]-L*math.sin(t+.36))], True)


def turn(r, x, y):
    c, s = round(math.cos(math.radians(r)), 9), round(math.sin(math.radians(r)), 9)
    return (c, s, -s, c, x, y)


def frame(a):
    """Local frame of a box whose content is turned: matrix, width, height."""
    r, (x, y, w, h) = a.get("rot", 0), a["box"]
    return {0: ID[:4]+(x, y), 90: (0, 1, -1, 0, x+w, y), 180: (-1, 0, 0, -1, x+w, y+h), 270: (0, -1, 1, 0, x, y+h)}[r], h if r % 180 else w, w if r % 180 else h


def set_size(a, w, h):
    """Resize in reading direction, keeping the first corner where it is."""
    r = a.get("rot", 0); x, y, ow, oh = a["box"]; W, H = (h, w) if r % 180 else (w, h)
    a["box"] = [x+ow-W if r in (90, 180) else x, y+oh-H if r in (180, 270) else y, W, H]


def text_height(a):
    s, p = a["size"], PAD*a.get("k", 1)
    return len(wrap(a["text"], frame(a)[1]-2*p, s, face(a)))*s*LH+2*p


def grow(a, least=None):
    """Fit a text box around its words. auto: it was never given a width, so it is as wide as its longest line, up to that much. tall: the height it was dragged to."""
    if a.get("auto"): set_size(a, min(a["auto"], max(text_w(l, a["size"], face(a)) for l in (a["text"] or " ").split("\n"))*1.004+2*PAD*a.get("k", 1)+a["size"]*.15), frame(a)[2])
    least = a.get("tall", 0) if least is None else least
    set_size(a, frame(a)[1], max(least, text_height(a)))


def circle(P):
    """Center and radius of the circle through three points."""
    (ax, ay), (bx, by), (cx, cy) = P; d = 2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    if abs(d) < 1e-6: return None
    a, b, c = ax*ax+ay*ay, bx*bx+by*by, cx*cx+cy*cy; x, y = (a*(by-cy)+b*(cy-ay)+c*(ay-by))/d, (a*(cx-bx)+b*(ax-cx)+c*(bx-ax))/d; return x, y, dist((x, y), P[0])


def arc_pts(P):
    """Start, end and a point it passes through -> points along the arc."""
    c = circle(P)
    if not c or c[2] > 1e5: return [P[0], P[1]]
    x, y, r = c; A = [math.atan2(p[1]-y, p[0]-x) for p in P]; e, m = (A[1]-A[0]) % (2*math.pi), (A[2]-A[0]) % (2*math.pi); e = e if m <= e else e-2*math.pi; n = max(8, int(abs(e)/.06)); return [(x+r*math.cos(A[0]+e*i/n), y+r*math.sin(A[0]+e*i/n)) for i in range(n+1)]


def beside(P, d):
    """The same path moved sideways by d, with clean corners. Left of the direction of travel is minus."""
    P = [p for i, p in enumerate(P) if not i or dist(p, P[i-1]) > 1e-6]; out = []
    N = [((a[1]-b[1])/dist(a, b), (b[0]-a[0])/dist(a, b)) for a, b in zip(P, P[1:])]
    for i, p in enumerate(P):
        a, b = N[max(0, i-1)], N[min(i, len(N)-1)]; k = 1+a[0]*b[0]+a[1]*b[1]; k = max(k, .12); out.append((p[0]+d*(a[0]+b[0])/k, p[1]+d*(a[1]+b[1])/k))
    return out


def size_text(s, p, q, size, color, pos, rot=0, off=0):
    """A size written along the line from p to q, above or below it, always readable from the bottom or the right."""
    an = math.degrees(math.atan2(q[1]-p[1], q[0]-p[0]))-rot; an = (an+90) % 180-90; an = -90 if an > 89.99 else an; x, y = (p[0]+q[0])/2, (p[1]+q[1])/2
    if pos == "on": return label(s, x, y, size, color, an+rot)
    w = text_w(s, size, "sansB"); g = off+size*.38; b = -g if pos == "above" else g+size*.74
    return {"g": turn(an+rot, x, y), "items": [{"d": poly(corners((-w/2-size*.15, b-size*.8, w+size*.3, size*1.02)), True), "fill": "#ffffff", "fop": .82}, {"text": s, "x": -w/2, "y": b, "size": size, "font": "sansB", "color": color}]}


def sizes(a):
    """The sizes written on a scaled drawing."""
    pos, t, sc = a.get("dim", "off"), a["type"], a.get("scale")
    if pos == "off" or not a.get("cad"): return []
    c, s, rot, w = a.get("color", "#000000"), a.get("size", 10), a.get("rot", 0), a.get("width", 1)/2; put = lambda txt, p, q, off=w: size_text(txt, p, q, s, c, pos, rot, off)
    if t in ("line", "polyline", "polygon", "duct"):
        P = a["pts"]+(a["pts"][:1] if t == "polygon" else []); L = [(p, q) for p, q in zip(P, P[1:]) if dist(p, q) > s*.8 or len(P) == 2]
        return [put(fmt_len(dist(p, q), sc)+(f"  ({wide(a)} wide)" if t == "duct" and not i else ""), p, q, w+(a["gap"]/2 if t == "duct" else 0)) for i, (p, q) in enumerate(L)]
    if t == "rect":
        x, y, W, H = a["box"]; up = pos == "above"; X, Y = (x, y) if up else (x+W, y+H); return [put(fmt_len(W, sc), (x, Y), (x+W, Y)), put(fmt_len(H, sc), (X, y+H), (X, y))]
    if t == "ellipse": x, y, W, H = a["box"]; Y = y if pos == "above" else y+H; return [put(measured(a), (x, Y), (x+W, Y))]
    if t == "arc": A = arc_pts(a["pts"]); i = len(A)//2; return [put(measured(a), A[max(0, i-1)], A[min(len(A)-1, i+1)])]
    return []


def label(s, x, y, size, color, rot=0):
    w, h = text_w(s, size, "sansB")+size*.7, size*1.4
    return {"g": turn(rot, x, y), "items": [{"d": poly(corners((-w/2, -h/2, w, h)), True), "fill": "#ffffff", "fop": .9}, {"text": s, "x": -w/2+size*.35, "y": size*.35, "size": size, "font": "sansB", "color": color}]}


DASH = {"dash": (4, 2.4), "dot": (.01, 1.9), "center": (9, 2, 1.8, 2), "long": (9, 3), "phantom": (9, 2, 1.8, 2, 1.8, 2)}


def shapes(a): return drawn(a)+sizes(a)


def rounded(x, y, w, h, r):
    r = min(r, w/2, h/2); q = r*(1-K); X, Y = x+w, y+h
    return [("M", x+r, y), ("L", X-r, y), ("C", X-q, y, X, y+q, X, y+r), ("L", X, Y-r), ("C", X, Y-q, X-q, Y, X-r, Y), ("L", x+r, Y), ("C", x+q, Y, x, Y-q, x, Y-r), ("L", x, y+r), ("C", x, y+q, x+q, y, x+r, y), ("Z",)]


def hatched(d, kind, c, op, k):
    """Lines across a closed shape, cut off at its edge."""
    P = [(s[i], s[i+1]) for s in d for i in range(1, len(s), 2)]; x, y, w, h = bbox(P); g = max(6*k, (w+h)/300); L = []
    if kind in ("diag", "cross"):
        for i in range(1, int((w+h)/g/1.4142)+1): t = i*g*1.4142; L += [("M", x+t, y), ("L", x+t-h, y+h)]; kind == "cross" and L.extend([("M", x+w-t, y), ("L", x+w-t+h, y+h)])
    if kind in ("flat", "grid"): [L.extend([("M", x, y+i*g), ("L", x+w, y+i*g)]) for i in range(1, int(h/g)+1)]
    if kind == "grid": [L.extend([("M", x+i*g, y), ("L", x+i*g, y+h)]) for i in range(1, int(w/g)+1)]
    return {"g": ID, "clip": d, "items": [{"d": L, "stroke": c, "w": .7*k, "op": op}] if L else []}


def ended(P, ends, S, c, w, op, k):
    """A line with arrows, dots or ticks where it stops."""
    P = [tuple(p) for p in P]; out = []; whole = path_len(P)
    for on, i, j in ((ends in ("start", "both", "dots", "ticks"), 0, 1), (ends in ("end", "both", "dots", "ticks"), -1, -2)):
        if not on or whole < .01: continue
        tip, frm = P[i], P[j]; t = math.atan2(tip[1]-frm[1], tip[0]-frm[0])
        if ends == "dots": r = 1.6*k+w*1.1; out.append({"d": oval(tip[0]-r, tip[1]-r, 2*r, 2*r), "fill": c, "fop": op})
        elif ends == "ticks": r = 3*k+w*1.5; u = t+math.pi/4; out.append({"d": poly([(tip[0]-r*math.cos(u), tip[1]-r*math.sin(u)), (tip[0]+r*math.cos(u), tip[1]+r*math.sin(u))]), "stroke": c, "w": w*1.3, "op": op})
        else: L = min(6*k+w*3, dist(tip, frm)/(2 if ends == "both" and len(P) == 2 else 1)); out.append({"d": head(tip, frm, L), "fill": c, "fop": op}); P[i] = (tip[0]-L*.8*math.cos(t), tip[1]-L*.8*math.sin(t))
    return [{"d": poly(P), **S}]+out


def drawn(a):
    t, k, c, op = a["type"], a.get("k", 1), a.get("color", "#e5391f"), a.get("op", 1)
    w = a.get("width", 1.5); S = {"stroke": c, "w": w, "op": op}; d = DASH.get(a.get("dash"));
    if d: S["dash"] = [v*(1.6*k+w*.9) for v in d]
    fop = a.get("fop", op*.35); F = {"fill": a["fill"], "fop": fop} if a.get("fill") else {}
    P = a.get("pts")
    def shape(path):
        line = {} if a.get("bare") and F else S
        if F and a.get("hatch"): return [hatched(path, a["hatch"], a["fill"], fop, k)]+([{"d": path, **line}] if line else [])
        return [{"d": path, **line, **F}]
    if t == "pen": return [{"d": smooth(s), **S} for s in a["strokes"]]
    if t == "line" or t == "polyline": return ended(P, a["ends"], S, c, w, op, k) if a.get("ends") else [{"d": poly(P), **S}]
    if t == "arrow":
        p, q = P; L = min(6*k+w*3, dist(p, q)); an = math.atan2(q[1]-p[1], q[0]-p[0])
        return [{"d": poly([p, (q[0]-L*.8*math.cos(an), q[1]-L*.8*math.sin(an))]), **S}, {"d": head(q, p, L), "fill": c, "fop": op}]
    if t == "polygon": return shape(poly(P, True))
    if t == "polycloud": return shape(cloud(P, 6*k+w*1.5))
    if t == "arc": return [{"d": poly(arc_pts(P)), **S}]
    if t == "duct":
        if len(P) < 2 or path_len(P) < .01: return []
        l, q = beside(P, -a["gap"]/2), beside(P, a["gap"]/2); return shape(poly(l+q[::-1], True))
    if t == "angle":
        p, v, q = P; r = min(dist(p, v), dist(q, v), 26*k+w*4)*.8; A, B = (math.atan2(e[1]-v[1], e[0]-v[0]) for e in (p, q)); D = (B-A+math.pi) % (2*math.pi)-math.pi; m = A+D/2; sz = a.get("size", 11); n = max(6, int(abs(D)/.08)); far = r+sz*1.5
        return [{"d": poly([p, v, q]), **S}, {"d": poly([(v[0]+r*math.cos(A+D*i/n), v[1]+r*math.sin(A+D*i/n)) for i in range(n+1)]), **{**S, "w": w*.8}}, label(measured(a), v[0]+far*math.cos(m), v[1]+far*math.sin(m), sz, c, a.get("rot", 0))]
    if t == "rect": return shape(rounded(*a["box"], a["round"]*max(1, k*.8)) if a.get("round") else poly(corners(a["box"]), True))
    if t == "ellipse": return shape(oval(*a["box"]))
    if t == "cloud": return shape(cloud(corners(a["box"]), 6*k+w*1.5))
    if t == "highlight": return [{"d": poly(q, True), "fill": c, "fop": op, "mul": True} for q in a["quads"]]
    if t in ("underline", "strike", "squiggly"):
        out = []
        for q in a["quads"]:  # corners: top left, top right, bottom right, bottom left in reading direction
            f = .55 if t == "strike" else .94; m = lambda u, v: (u[0]+(v[0]-u[0])*f, u[1]+(v[1]-u[1])*f)
            p, e = m(q[0], q[3]), m(q[1], q[2]); h = dist(q[0], q[3]); lw = max(.7, h*.07)
            if t == "squiggly":
                n = max(2, int(dist(p, e)/(h*.16))); nx, ny = (q[3][0]-q[0][0])/h, (q[3][1]-q[0][1])/h
                pts = [(p[0]+(e[0]-p[0])*i/n+nx*(i % 2)*h*.09, p[1]+(e[1]-p[1])*i/n+ny*(i % 2)*h*.09) for i in range(n+1)]
                out.append({"d": poly(pts), "stroke": c, "w": lw*.8, "op": op})
            else: out.append({"d": poly([p, e]), "stroke": c, "w": lw, "op": op})
        return out
    if t in ("text", "callout"):
        m, fw, fh = frame(a); s, p, out, items = a["size"], PAD*k, [], []
        if a.get("tip"):
            x, y, bw, bh = a["box"]; tip = a["tip"]
            if not (x <= tip[0] <= x+bw and y <= tip[1] <= y+bh):
                e = min([(x, y+bh/2), (x+bw, y+bh/2), (x+bw/2, y), (x+bw/2, y+bh)], key=lambda q: dist(q, tip))
                out += [{"d": poly([e, tip]), **S}, {"d": head(tip, e, 6*k+w*2.4), "fill": c, "fop": op}]
        box = poly(corners((0, 0, fw, fh)), True); call = t == "callout"
        if call or a.get("border") or a.get("fill"):
            items.append({"d": box, **({"stroke": c, "w": w, "op": op} if call or a.get("border") else {}), "fill": a.get("fill") or ("#ffffff" if call else None), "fop": a.get("fop", op) if a.get("fill") else op})
        items += [{"text": l, "x": p, "y": p+s*.95+i*s*LH, "size": s, "font": face(a), "color": c, "op": op} for i, l in enumerate(wrap(a["text"], fw-2*p, s, face(a))) if l]
        return out+[{"g": m, "items": items}]
    if t == "ref": m, W, H = frame(a); return [{"g": m, "items": numbered(a["text"], 0, 0, W, c, max(.8, W*.055))}]
    if t == "symbol":
        from . import symbols
        m, W, H = frame(a); return [{"g": m, "items": symbols.drawn(a, W, H)}]
    if t == "scalebox": return scale_shapes(a)
    if t == "scalearea": return area_shapes(a)
    if t == "notes":
        m, W, H = frame(a); s = a["size"]; it = [{"d": poly(corners((0, 0, W, H)), True), "stroke": c, "w": max(.6, s*.08), "fill": "#ffffff", "fop": 1}]
        for i, x, y, w_, h_, L in notes_plan(a)[0]:
            z = s*1.25 if i is None else s
            if i is not None:
                it += numbered(a["rows"][i]["n"], PAD*1.6*k, (y-(s*2-s*LH)/2 if len(L) == 1 else y), s*2.3, c, max(.6, s*.09))
                if not a["rows"][i]["t"].strip(): it.append({"d": poly([(x, y+h_), (x+w_, y+h_)]), "stroke": c, "w": max(.4, s*.05), "op": .45})
            it += [{"text": l, "x": x, "y": y+z*.95+j*z*LH, "size": z, "font": face(a, i is None), "color": c} for j, l in enumerate(L) if l]
        return [{"g": m, "items": it}]
    if t == "note":
        r = 11*k; body = [("M", 0, r*.25), ("C", 0, 0, 0, 0, r*.25, 0), ("L", r*1.75, 0), ("C", r*2, 0, r*2, 0, r*2, r*.25), ("L", r*2, r*1.2), ("C", r*2, r*1.45, r*2, r*1.45, r*1.75, r*1.45), ("L", r*.95, r*1.45), ("L", r*.45, r*1.95), ("L", r*.45, r*1.45), ("L", r*.25, r*1.45), ("C", 0, r*1.45, 0, r*1.45, 0, r*1.2), ("Z",)]
        return [{"g": turn(a.get("rot", 0), *a["at"]), "items": [{"d": body, "fill": c, "fop": op, "stroke": "#ffffff", "w": k}, {"d": poly([(r*.4, r*.5), (r*1.6, r*.5)]), "stroke": "#ffffff", "w": 1.4*k}, {"d": poly([(r*.4, r*.95), (r*1.2, r*.95)]), "stroke": "#ffffff", "w": 1.4*k}]}]
    if t == "stamp":
        m, fw, fh = frame(a); u = fh/46; sub = a.get("sub"); s = min((20 if sub else 25)*u, (fw-18*u)/text_w(a["text"], 1, "sansB")); i = 3.2*u
        it = [{"d": poly(corners((1.2*u, 1.2*u, fw-2.4*u, fh-2.4*u)), True), "stroke": c, "w": 2.2*u, "fill": "#ffffff", "fop": .82}, {"d": poly(corners((1.2*u+i, 1.2*u+i, fw-2.4*u-2*i, fh-2.4*u-2*i)), True), "stroke": c, "w": .7*u},
              {"text": a["text"], "x": (fw-text_w(a["text"], s, "sansB"))/2, "y": 25*u if sub else 23*u+s*.36, "size": s, "font": "sansB", "color": c}]
        if sub:
            ss = min(8.5*u, (fw-16*u)/text_w(sub, 1)); it.append({"text": sub, "x": (fw-text_w(sub, ss))/2, "y": 37*u, "size": ss, "font": "sans", "color": c})
        return [{"g": m, "items": it}]
    if t in ("check", "cross", "dot"):
        m, W, H = frame(a); sw = min(W, H)*.13
        it = [{"d": poly([(W*.14, H*.55), (W*.4, H*.82), (W*.88, H*.18)]), "stroke": c, "w": sw}] if t == "check" else [{"d": poly([(W*.18, H*.18), (W*.82, H*.82)]), "stroke": c, "w": sw}, {"d": poly([(W*.82, H*.18), (W*.18, H*.82)]), "stroke": c, "w": sw}] if t == "cross" else [{"d": oval(W*.22, H*.22, W*.56, H*.56), "fill": c}]
        return [{"g": m, "items": it}]
    if t == "ink":  # a drawn signature: strokes are fractions of the box
        m, W, H = frame(a); return [{"g": m, "items": [{"d": smooth([(x*W, y*H) for x, y in s]), "stroke": c, "w": max(.6, H*.028)} for s in a["strokes"]]}]
    if t == "picture":
        m, W, H = frame(a); return [{"g": m, "items": [{"img": a["img"], "w": W, "h": H, "op": op}]}]
    if t in ("length", "perimeter", "area"):
        txt = measured(a); sz = a.get("size", 11)
        if t == "length":
            p, q = P; L = min(7*k+w*2, dist(p, q)/2); an = math.atan2(q[1]-p[1], q[0]-p[0]); n = 5*k+w; X, Y = -math.sin(an)*n, math.cos(an)*n
            return [{"d": poly(P), **S}, {"d": head(q, p, L), "fill": c, "fop": op}, {"d": head(p, q, L), "fill": c, "fop": op}, {"d": poly([(p[0]-X, p[1]-Y), (p[0]+X, p[1]+Y)]), **S}, {"d": poly([(q[0]-X, q[1]-Y), (q[0]+X, q[1]+Y)]), **S}]+([] if a.get("dim") == "off" else [size_text(txt, p, q, sz, c, a["dim"], a.get("rot", 0), w/2)] if a.get("dim", "on") != "on" else [label(txt, (p[0]+q[0])/2, (p[1]+q[1])/2, sz, c, a.get("rot", 0))])
        if t == "perimeter":
            i = (len(P)-1)//2; m, n = P[i], P[min(i+1, len(P)-1)]
            return [{"d": poly(P), **S}]+[{"d": oval(p[0]-w*1.4, p[1]-w*1.4, w*2.8, w*2.8), "fill": c} for p in P]+[label(txt, (m[0]+n[0])/2, (m[1]+n[1])/2, sz, c, a.get("rot", 0))]
        return [{"d": poly(P, True), **S, "fill": c, "fop": op*.2}, label(txt, sum(p[0] for p in P)/len(P), sum(p[1] for p in P)/len(P), sz, c, a.get("rot", 0))]
    if t == "count":
        out = []; r = 9*k
        for i, p in enumerate(P):
            s = r*(.85 if i > 98 else 1.1); n = str(i+1)
            out += [{"d": oval(p[0]-r, p[1]-r, 2*r, 2*r), "fill": c, "stroke": "#ffffff", "w": k}, {"g": turn(a.get("rot", 0), *p), "items": [{"text": n, "x": -text_w(n, s, "sansB")/2, "y": s*.36, "size": s, "font": "sansB", "color": "#ffffff"}]}]
        return out
    if t == "redact": return [{"d": poly(q, True), "fill": "#111111", "fop": .55, "stroke": "#e5391f", "w": 1} for q in a["quads"]]
    return []


def extent(ps, m=ID, out=None):
    out = [] if out is None else out
    for p in ps:
        if "clip" in p: extent([{"d": p["clip"]}], mul(m, p["g"]), out)
        elif "g" in p: extent(p["items"], mul(m, p["g"]), out)
        elif "text" in p:
            w = text_w(p["text"], p["size"], p["font"]); out += [app(m, q) for q in corners((p["x"], p["y"]-p["size"], w, p["size"]*1.3))]
        elif "img" in p: out += [app(m, q) for q in corners((0, 0, p["w"], p["h"]))]
        else:
            g = (p.get("w", 0)/2 if p.get("stroke") else 0)+.5
            for c in p["d"]:
                for i in range(1, len(c), 2):
                    x, y = app(m, (c[i], c[i+1])); out += [(x-g, y-g), (x+g, y+g)]
    return out


def bounds(a):
    if "box" in a: return bbox(corners(a["box"])+([a["tip"]] if a.get("tip") else []))
    if a["type"] == "note": r = 22*a.get("k", 1); return bbox([app(turn(a.get("rot", 0), *a["at"]), p) for p in ((0, 0), (r, r))])
    if a["type"] == "arc": return bbox(arc_pts(a["pts"]))
    if a["type"] == "duct" and len(a["pts"]) > 1: return bbox(beside(a["pts"], a["gap"]/2)+beside(a["pts"], -a["gap"]/2))
    if "pts" in a: return bbox(a["pts"])
    if "quads" in a: return bbox([p for q in a["quads"] for p in q])
    return bbox([p for s in a["strokes"] for p in s])


def transform(a, m):
    """Move a mark through a matrix made of quarter turns and shifts."""
    f = lambda p: app(m, p)
    for k in ("tip", "at"):
        if a.get(k): a[k] = f(a[k])
    if "box" in a: a["box"] = bbox([f(p) for p in corners(a["box"])])
    if "pts" in a: a["pts"] = [f(p) for p in a["pts"]]
    if "quads" in a: a["quads"] = [[f(p) for p in q] for q in a["quads"]]
    if a["type"] == "pen": a["strokes"] = [[f(p) for p in s] for s in a["strokes"]]
    r = round(math.degrees(math.atan2(m[1], m[0]))) % 360
    if r: a["rot"] = (a.get("rot", 0)+r) % 360
    return a


# ---------------------------------------------------------------- PDF drawing commands
def rgb(h):
    return tuple(int(h[i:i+2], 16)/255 for i in (1, 3, 5))


def num(v):
    s = f"{v:.3f}".rstrip("0").rstrip("."); return "0" if s in ("", "-0") else s


def nums(v):
    return " ".join(num(x) for x in v)


def stream(ps):
    """-> (commands, resources) where resources = {'fonts': {...}, 'gs': {...}, 'imgs': {...}}"""
    out, res = [], {"fonts": set(), "gs": {}, "imgs": set()}

    def gs(fo, so=1, mult=False):
        key = f"G{round(fo*100)}_{round(so*100)}{'m' if mult else ''}"
        res["gs"][key] = f"<</ca {num(fo)}/CA {num(so)}{'/BM/Multiply' if mult else ''}>>"; out.append(f"/{key} gs")

    path = lambda d: " ".join("h" if c[0] == "Z" else nums(c[1:])+" "+{"M": "m", "L": "l", "C": "c"}[c[0]] for c in d)
    def run(items):
        for p in items:
            out.append("q")
            if "g" in p: out.append(nums(p["g"])+" cm"); "clip" in p and out.append(path(p["clip"])+" W n"); run(p["items"])
            elif "text" in p:
                res["fonts"].add(p["font"]); gs(p.get("op", 1)); raw = clean(p["text"]).encode("cp1252", "replace").hex()
                out.append(f"{nums(rgb(p['color']))} rg BT /{font_id(p['font'])} {num(p['size'])} Tf 1 0 0 -1 {num(p['x'])} {num(p['y'])} Tm <{raw}> Tj ET")
            elif "img" in p: res["imgs"].add(p["img"]); gs(p.get("op", 1)); out.append(f"{num(p['w'])} 0 0 {num(-p['h'])} 0 {num(p['h'])} cm /{p['img']} Do")
            else:
                f, s = p.get("fill"), p.get("stroke"); gs(p.get("fop", 1), p.get("op", 1), p.get("mul", False)); out.append(f"{0 if p.get('dash') and p['dash'][0] > .1 else 1} J 1 j"+(f" [{nums(p['dash'])}] 0 d" if p.get("dash") else ""))
                if f: out.append(nums(rgb(f))+" rg")
                if s: out.append(f"{nums(rgb(s))} RG {num(p['w'])} w")
                out.append(path(p["d"])); out.append("B" if f and s else "f" if f else "S" if s else "n")
            out.append("Q")
    run(ps)
    return "\n".join(out), res


def font_id(font): return font if "|" not in font else "F"+"".join(c if c.isalnum() else "_" for c in font)


# ---------------------------------------------------------------- drawing on screen
def screen_font(font, px=100):
    from . import fonts
    n, k = font.split("|") if "|" in font else (None, font[4:]); return fonts.qfont(n, px, "B" in k, "I" in k)
def paint(qp, ps, imgs=None):
    from PySide6.QtGui import QPainterPath, QPen, QColor, QTransform, QPainter
    from PySide6.QtCore import Qt, QRectF, QPointF
    for p in ps:
        qp.save()
        if "clip" in p:
            path = QPainterPath(); [{"M": path.moveTo, "L": path.lineTo, "C": path.cubicTo, "Z": path.closeSubpath}[c[0]](*c[1:]) for c in p["clip"]]; qp.setTransform(QTransform(*p["g"]), True); qp.setClipPath(path, Qt.IntersectClip); paint(qp, p["items"], imgs)
        elif "g" in p: qp.setTransform(QTransform(*p["g"]), True); paint(qp, p["items"], imgs)
        elif "text" in p:
            f = screen_font(p["font"])
            qp.setOpacity(p.get("op", 1)); qp.setFont(f); qp.setPen(QColor(p["color"])); qp.translate(p["x"], p["y"]); s = p["size"]/100; qp.scale(s, s); qp.drawText(QPointF(0, 0), p["text"])
        elif "img" in p:
            if imgs and p["img"] in imgs: qp.setOpacity(p.get("op", 1)); qp.drawImage(QRectF(0, 0, p["w"], p["h"]), imgs[p["img"]])
        else:
            path = QPainterPath()
            for c in p["d"]:
                {"M": path.moveTo, "L": path.lineTo, "C": path.cubicTo, "Z": path.closeSubpath}[c[0]](*c[1:])
            if p.get("mul"): qp.setCompositionMode(QPainter.CompositionMode_Multiply)
            if p.get("fill"): col = QColor(p["fill"]); col.setAlphaF(p.get("fop", 1)); qp.fillPath(path, col)
            if p.get("stroke"): col = QColor(p["stroke"]); col.setAlphaF(p.get("op", 1)); pen = QPen(col, p["w"], Qt.SolidLine, Qt.FlatCap if p.get("dash") and p["dash"][0] > .1 else Qt.RoundCap, Qt.RoundJoin); p.get("dash") and pen.setDashPattern([v/p["w"] for v in p["dash"]]); qp.strokePath(path, pen)
        qp.restore()
