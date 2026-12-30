"""Everything drawn in the page itself, as things that can be picked up: words, pictures, logos and shapes.

The page's own drawing instructions are read, never redrawn. A moved thing keeps its own instructions, wrapped so that they
draw somewhere else, which is why it looks exactly the same after a move."""
import hashlib, math, re
import fitz
from . import geom as G

TOK = re.compile(rb"[\x00\t\n\x0c\r ]+|%[^\r\n]*|(?P<s>\((?:[^()\\]|\\.)*\))|(?P<p>\()|(?P<d><<|>>)|(?P<h><[^>]*>)|(?P<n>[+-]?[\d.][\d.+-]*)|(?P<m>/[^\x00\t\n\x0c\r ()<>\[\]{}/%]*)|(?P<a>[\[\]{}])|(?P<o>[A-Za-z'\"*][A-Za-z0-9'\"*]*)|(?P<x>.)", re.S)
SHOW, PAINT = {b"Tj", b"TJ", b"'", b'"'}, {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"n"}
KEEP = {b"w", b"J", b"j", b"M", b"d", b"ri", b"i", b"Tc", b"Tw", b"Tz", b"TL", b"Tf", b"Tr", b"Ts"}
FILL, LINE = {b"g", b"rg", b"k", b"cs", b"sc", b"scn"}, {b"G", b"RG", b"K", b"CS", b"SC", b"SCN"}
NAMED = {b"Do": "XObject", b"Tf": "Font", b"gs": "ExtGState", b"cs": "ColorSpace", b"CS": "ColorSpace", b"scn": "Pattern", b"SCN": "Pattern", b"sh": "Shading", b"BDC": "Properties", b"DP": "Properties"}
mul, app, inv = G.mul, G.app, G.inv


def f6(v): s = f"{v:.6f}".rstrip("0").rstrip("."); return s if s not in ("-0", "") else "0"
def mat(m): return " ".join(f6(v) for v in m).encode()
def number(b):
    try: return float(b)
    except ValueError:
        m = re.match(rb"[+-]*(\d*\.?\d*)", b); v = float(m[1]) if m and m[1] not in (b"", b".") else 0.0; return -v if b[:1] == b"-" else v


def operators(d):
    """Yields (operator, [(kind, start, end)], start, end) for a content stream."""
    i, n, args, rx = 0, len(d), [], TOK.match
    while i < n:
        m = rx(d, i); k = m.lastgroup; j = m.end()
        if k is None: i = j; continue
        if k == "p":  # a string with brackets inside
            j, deep = i+1, 1
            while j < n and deep:
                c = d[j]
                if c == 92: j += 1
                elif c == 40: deep += 1
                elif c == 41: deep -= 1
                j += 1
            k = "s"
        if k == "o":
            op = m[0]
            if op in (b"true", b"false", b"null"): args.append(("v", i, j)); i = j; continue
            if op == b"BI":
                q = re.compile(rb"\bID[\x00\t\n\x0c\r ]").search(d, j); e = None
                if q:
                    e = re.compile(rb"[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r /QqSs%]|$)").search(d, q.end()-1)
                    while e and not _sane(d[e.end():e.end()+24]): e = re.compile(rb"[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r /QqSs%]|$)").search(d, e.end())
                j = e.end() if e else n
            yield op, args, args[0][1] if args else i, j
            args = []
        elif k != "x": args.append((k, i, j))
        i = j
def _sane(b): return all(c in b"\t\n\r\x0c\x00" or 32 <= c < 127 for c in b)


class Op:
    __slots__ = ("kind", "a", "b", "ctm", "box", "tm", "tlm", "lead", "chain", "clip", "open", "deep", "size", "name", "path", "group", "opname", "org", "hidden", "bt", "pre", "vert")


def _in(quad, p):
    s = [(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) for a, b in zip(quad, quad[1:]+quad[:1])]; return all(v >= 0 for v in s) or all(v <= 0 for v in s)
def hull(m, b): return G.bbox([app(m, p) for p in G.corners(b)])
def cross(a, b):
    if a is None: return b
    x, y = max(a[0], b[0]), max(a[1], b[1]); return [x, y, max(0, min(a[0]+a[2], b[0]+b[2])-x), max(0, min(a[1]+a[3], b[1]+b[3])-y)]


def read(d, info, want=()):
    """All things painted, in order, with the matrix in use (PDF space). For the wanted ones, also the instructions needed to get back into the same state.
    info(name) -> ("image", None) or ("form", box in the form's outer space) or None."""
    ops, stack = [], [{"seq": [], "set": {}}]; ctm, clip = G.ID, None; saved = []; size, scale, lead, rise, tr, lw = 1.0, 1.0, 0.0, 0.0, 0, 1.0; tm = tlm = G.ID; chain = 0; pa = None; pts = []; pend = False; group, marks, loose, extra = None, [], False, 0; fcs = scs = b""; bad = False; intext = False
    N = lambda A: [number(d[a:b]) for k, a, b in A if k == "n"]
    def put(k, v): S = stack[-1]["set"]; S.pop(k, None); S[k] = v
    def state(level):
        out = []; m = None
        for k, v in level["seq"]:
            if k == "cm": m = mul(m, v) if m else v
            else:
                if m: out.append(mat(m)+b" cm"); m = None
                out.append(v)
        if m: out.append(mat(m)+b" cm")
        return b"\n".join(out+list(level["set"].values()))+b"\n"
    def add(kind, a, b, box):
        o = Op(); o.kind, o.a, o.b, o.ctm, o.box, o.clip, o.deep, o.group = kind, a, b, ctm, box, clip, len(stack)-1, group; o.tm = o.tlm = None; o.chain = chain; o.path = None; o.name = None; o.opname = None; o.size = size; o.lead = 0; o.org = None; o.hidden = bad; o.bt = intext; o.pre = b""; o.open = None; o.vert = False
        if len(ops) in want: o.open = [state(s) for s in stack]
        ops.append(o); return o
    for op, A, a, b in operators(d):
        if op in PATH:
            v = N(A)
            if pa is None: pa, pts = a, []
            if op == b"re" and len(v) >= 4: pts += [app(ctm, p) for p in ((v[0], v[1]), (v[0]+v[2], v[1]), (v[0]+v[2], v[1]+v[3]), (v[0], v[1]+v[3]))]
            else: pts += [app(ctm, (v[i], v[i+1])) for i in range(0, len(v)-1, 2)]
        elif op == b"W" or op == b"W*": pend = op
        elif op in PAINT:
            box = G.bbox(pts) if pts else None
            if op != b"n" and pa is not None and box:
                w = lw*math.sqrt(abs(ctm[0]*ctm[3]-ctm[1]*ctm[2])) if op in STROKED else 0; o = add("path", pa, b, [box[0]-w/2, box[1]-w/2, box[2]+w, box[3]+w]); o.opname = op; o.name = (a, pend); o.path = (pa, a)
            if pend and pa is not None: stack[-1]["seq"].append(("clip", d[pa:a]+b" n")); clip = cross(clip, box or [0, 0, 0, 0])
            pa, pend, pts = None, False, []
        elif op == b"q":
            if len(saved) > 400: continue
            saved.append((ctm, clip, size, scale, lead, rise, tr, lw, fcs, scs, bad)); stack.append({"seq": [], "set": {}})
        elif op == b"Q":
            if saved: ctm, clip, size, scale, lead, rise, tr, lw, fcs, scs, bad = saved.pop(); stack.pop()
            else: extra += 1
        elif op == b"cm":
            v = N(A)
            if len(v) >= 6: v = tuple(v[-6:]); ctm = mul(ctm, v); stack[-1]["seq"].append(("cm", v))
        elif op == b"BT": tm = tlm = G.ID; chain += 1; intext = True
        elif op == b"ET": intext = False
        elif op in (b"Td", b"TD"):
            v = N(A)
            if len(v) >= 2: tlm = mul(tlm, (1, 0, 0, 1, v[0], v[1])); tm = tlm; chain += 1
            if op == b"TD" and len(v) >= 2: lead = -v[1]; put(b"TL", f6(lead).encode()+b" TL")
        elif op == b"Tm":
            v = N(A)
            if len(v) >= 6: tm = tlm = tuple(v[-6:]); chain += 1
        elif op == b"T*": tlm = mul(tlm, (1, 0, 0, 1, 0, -lead)); chain += 1
        elif op in SHOW:
            pre = b""
            if op != b"Tj" and op != b"TJ":
                if op == b'"' and len(A) >= 3:
                    for q, x in ((b"Tw", A[0]), (b"Tc", A[1])): put(q, d[x[1]:x[2]]+b" "+q); pre += d[x[1]:x[2]]+b" "+q+b" "
                tlm = mul(tlm, (1, 0, 0, 1, 0, -lead)); chain += 1; pre += b"T* "
            first = next((i for i, x in enumerate(A) if x[0] in "sh"), None)
            if first is None: continue
            o = add("text", a, b, None); o.tlm = tlm; o.pre = pre; o.tm = (scale, rise); o.lead = -sum(number(d[x[1]:x[2]]) for x in A[:first] if x[0] == "n")/1000*size*scale if op == b"TJ" else 0
            o.path = (A[-1][1], A[-1][2]) if op != b"TJ" else (A[0][1], b); o.opname = op
            if tr >= 4 or not intext: o.hidden = True
            if tr >= 4: bad = True
        elif op == b"Do" and A:
            nm = d[A[-1][1]+1:A[-1][2]]; x = info(nm)
            if x: o = add(x[0], a, b, hull(ctm, x[1] or (0, 0, 1, 1))); o.name = nm
        elif op == b"BI": add("image", a, b, hull(ctm, (0, 0, 1, 1)))
        elif op == b"sh": add("shade", a, b, clip or [0, 0, 1e5, 1e5])
        elif op == b"gs" and A: k = d[A[-1][1]:A[-1][2]]; put(k, d[a:b])
        elif op in KEEP:
            v = N(A); put(op, d[a:b])
            if v:
                if op == b"Tf": size = v[-1]
                elif op == b"Tz": scale = v[-1]/100
                elif op == b"TL": lead = v[-1]
                elif op == b"Ts": rise = v[-1]
                elif op == b"Tr": tr = int(v[-1])
                elif op == b"w": lw = v[-1]
        elif op in FILL:
            s = d[a:b]
            if op == b"cs": fcs = s
            put(b"~f", s if op not in (b"sc", b"scn") else fcs+b" "+s)
        elif op in LINE:
            s = d[a:b]
            if op == b"CS": scs = s
            put(b"~s", s if op not in (b"SC", b"SCN") else scs+b" "+s)
        elif op in (b"BMC", b"BDC"):
            marks.append(group)
            if A and d[A[0][1]:A[0][2]] == b"/PMobj": group = a
        elif op == b"EMC": group = marks.pop() if marks else None
        if len(stack) == 1 and op not in (b"q", b"Q", b"BMC", b"BDC", b"EMC", b"MP", b"DP"): loose = True
    return ops, {"wrap": loose or extra > 0, "extra": extra, "missing": len(saved)}
PATH, STROKED = {b"m", b"l", b"c", b"v", b"y", b"h", b"re"}, {b"S", b"s", b"B", b"B*", b"b", b"b*"}


# ---------------------------------------------------------------- a page's instructions, with page-sized wrappers opened up
def _res(doc, page):
    """Where the page's resources are kept; a page of its own gets them when they were shared from above."""
    x = page.xref; t, v = doc.xref_get_key(x, "Resources"); up = x
    while t == "null":
        k, p = doc.xref_get_key(up, "Parent")
        if k != "xref": doc.xref_set_key(x, "Resources", "<<>>"); break
        up = int(p.split()[0]); t, v = doc.xref_get_key(up, "Resources")
        if t != "null": doc.xref_set_key(x, "Resources", v); break
    return x
def _entry(doc, x, name):
    t, v = doc.xref_get_key(x, f"Resources/XObject/{name}"); return int(v.split()[0]) if t == "xref" else None
def nums(s): return [float(v) for v in re.findall(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?", s)]
def _form(doc, f):
    b = nums(doc.xref_get_key(f, "BBox")[1]); t, m = doc.xref_get_key(f, "Matrix"); m = tuple(nums(m)) if t == "array" else G.ID
    if len(b) != 4: b = [0, 0, 0, 0]
    return [min(b[0], b[2]), min(b[1], b[3]), abs(b[2]-b[0]), abs(b[3]-b[1])], m if len(m) == 6 else G.ID
def finder(doc, x):
    memo = {}
    def info(nm):
        if nm not in memo:
            f = _entry(doc, x, nm.decode("latin-1")); s = doc.xref_get_key(f, "Subtype")[1] if f else ""
            memo[nm] = ("image", None) if s == "/Image" else ("form", hull(*reversed(_form(doc, f)))) if s == "/Form" else None
        return memo[nm]
    return info


def opened(doc, page):
    """The page's instructions, with forms that cover much of the page opened up, so what is inside can be reached. Their resources are added to the page under new names."""
    x = _res(doc, page); d = page.read_contents(); area = page.mediabox.width*page.mediabox.height
    for depth in range(5):
        if b"Do" not in d: break
        info = finder(doc, x); ops, _ = read(d, info); cuts = []; done = {}
        for i, o in enumerate(ops):
            if o.kind != "form" or o.box[2]*o.box[3] < area*.3 or len(cuts) > 30: continue
            f = _entry(doc, x, o.name.decode("latin-1"))
            if doc.xref_get_key(f, "OC")[0] != "null" or not _plain(doc, x, d[:o.a]): continue
            if f not in done:
                body = doc.xref_stream(f) or b""; body, kept = _rename(doc, x, f, body); _, q = read(body, finder(doc, x)); done[f] = body+b"\nQ"*q["missing"] if not q["extra"] else None
            if done[f] is None: continue
            box, m = _form(doc, f); cuts.append((o.a, o.b, b"q "+mat(m)+b" cm "+b" ".join(f6(v).encode() for v in box)+b" re W n\n"+done[f]+b"\nQ"))
        if not cuts: break
        for a, b, t in reversed(cuts): d = d[:a]+t+d[b:]
    return d
def _plain(doc, x, before):
    """True when no see-through or blending setting has been used so far; inside such a setting a form has to stay whole."""
    for g in set(re.findall(rb"/([^\s/<>\[\]()]+)\s+gs\b", before)):
        for k, fine in (("ca", 1), ("CA", 1), ("SMask", "/None"), ("BM", "/Normal")):
            t, v = doc.xref_get_key(x, f"Resources/ExtGState/{g.decode('latin-1')}/{k}")
            if t == "null": continue
            if (float(v) < .999 if t in ("int", "float", "real") else v not in (fine, "/Compatible")): return False
    return True
def _rename(doc, x, f, body):
    if doc.xref_get_key(f, "Resources")[0] == "null": return body, 0
    cuts = []; tag = hashlib.md5(body).hexdigest()[:6]
    for op, A, a, b in operators(body):
        k = NAMED.get(op)
        if not k: continue
        q = next((q for q in (A[1:] if op in (b"BDC", b"DP") else A[:1] if op == b"Tf" else A[-1:]) if q[0] == "m"), None)
        if q is None: continue
        nm = body[q[1]+1:q[2]].decode("latin-1"); t, v = doc.xref_get_key(f, f"Resources/{k}/{nm}")
        if t == "null": continue
        new = f"PM{tag}{nm}"
        if doc.xref_get_key(x, f"Resources/{k}/{new}")[0] == "null":
            if doc.xref_get_key(x, f"Resources/{k}")[0] == "null": doc.xref_set_key(x, f"Resources/{k}", "<<>>")
            doc.xref_set_key(x, f"Resources/{k}/{new}", v if t != "name" or v.startswith("/") else "/"+v)
        cuts.append((q[1], q[2], b"/"+new.encode("latin-1")))
    for a, b, t in reversed(cuts): body = body[:a]+t+body[b:]
    return body, len(cuts)


# ---------------------------------------------------------------- what can be picked up
class Layout:
    """The things on one page. ops are the painted parts; objects group them the way a person would."""
    def __init__(self, pdf, n):
        self.n = n; t = pdf.one_page(n); page = t[0]; self.size = pdf.size(n); self.M = M = pdf.M(page); back = inv(M); d = self.data = opened(t, page); self.ops, self.info = read(d, finder(t, page.xref)); T = [(i, o) for i, o in enumerate(self.ops) if o.kind == "text"]
        for o in self.ops:
            if o.box is not None:
                if o.clip is not None: o.box = cross(o.box, o.clip)
                o.box = hull(back, o.box)
        if T:
            out, at = [], 0
            for i, o in T: v = i+1; c = b"%.5f %.5f %.5f" % ((v >> 16)/255, (v >> 8 & 255)/255, (v & 255)/255); out += [d[at:o.a], b" ", o.pre.replace(b"T* ", b"") if o.pre else b"", c, b" rg ", c, b" RG "]; at = o.a
            out.append(d[at:]); x = t.get_new_xref(); t.update_object(x, "<<>>"); t.update_stream(x, b"".join(out)); t.xref_set_key(page.xref, "Contents", f"{x} 0 R"); page = t.reload_page(page); rot = page.rotation
            if rot: page.set_rotation(0)
            flat = tuple(~page.transformation_matrix); got = {}
            for s in page.get_texttrace():
                c = s.get("color")
                if not c or len(c) != 3 or s["type"] == 3: continue
                v = (round(c[0]*255) << 16)+(round(c[1]*255) << 8)+round(c[2]*255)-1
                if 0 <= v < len(self.ops): got.setdefault(v, []).append(s)
            for i, o in T:
                S = got.get(i)
                if not S: o.hidden = True; continue
                o.org = app(flat, S[0]["chars"][0][2]); o.vert = any(s.get("wmode") for s in S); o.hidden |= o.vert; C = [c for s in S for c in s["chars"]]; seen = [c for c in C if c[0] not in (32, 160)] or C
                o.box = hull(back, G.bbox([app(flat, p) for c in seen for p in ((c[3][0], c[3][1]), (c[3][2], c[3][1]), (c[3][0], c[3][3]), (c[3][2], c[3][3]))])); o.name = [app(back, app(flat, ((c[3][0]+c[3][2])/2, (c[3][1]+c[3][3])/2))) for c in seen]
                if all(c[0] in (32, 160) for c in C): o.name = []
                if o.clip is not None: q = cross(o.box, hull(back, o.clip)); o.hidden |= q[2] <= 0 or q[3] <= 0
        self._group(pdf.text_units(n)); t.close()
    def _group(self, units):
        W, H = self.size; self.units = units; grid = {}; C = 24
        for u, q in enumerate(units):
            b = q["box"]
            for x in range(int(b[0]//C), int((b[0]+b[2])//C)+1):
                for y in range(int(b[1]//C), int((b[1]+b[3])//C)+1): grid.setdefault((x, y), []).append(u)
        up = {}
        def root(k):
            while up.setdefault(k, k) != k: k = up[k]
            return k
        for i, o in enumerate(self.ops):
            if o.hidden or o.box is None: continue
            root(("o", i))
            if o.group is not None: up[root(("o", i))] = root(("g", o.group))
            if o.kind == "text":
                tall = min(o.box[2], o.box[3])
                for p in o.name:  # where pieces of different sizes overlap, the one as tall as these letters
                    U = [u for u in grid.get((int(p[0]//C), int(p[1]//C)), ()) if any(_in(q, p) for q in units[u]["quads"])]
                    if U: u = min(U, key=lambda u: abs(math.log(max(tall, .1)/max(.1, G.dist(units[u]["quads"][0][0], units[u]["quads"][0][3]))))); up[root(("o", i))] = root(("u", u))
        sets = {}
        for k in list(up): sets.setdefault(root(k), []).append(k)
        self.objects = []
        for S in sets.values():
            I = sorted(i for t, i in S if t == "o")
            if not I: continue
            b = G.bbox([c for i in I for c in G.corners(self.ops[i].box)]); kinds = {self.ops[i].kind for i in I}
            if b[2]+b[3] <= 0 or b[0] > W or b[1] > H or b[0]+b[2] < 0 or b[1]+b[3] < 0: continue
            self.objects.append({"ops": I, "box": b, "kind": kinds.pop() if len(kinds) == 1 else "mix", "units": sorted(u for t, u in S if t == "u"), "big": b[2] > W*.88 and b[3] > H*.88})
        self.objects.sort(key=lambda o: o["ops"][-1])
    def box(self, ops): B = [self.ops[i].box for i in ops if i < len(self.ops) and self.ops[i].box]; return G.bbox([c for b in B for c in G.corners(b)]) if B else None
    def words(self, ops): s = set(ops); return [u for o in self.objects if s & set(o["ops"]) for u in o["units"]]
    def close(self, ops): s = set(ops); return sorted({i for o in self.objects if s & set(o["ops"]) for i in o["ops"]})

    # what is under the pointer
    def _hit(self, o, p, t):
        b = o["box"]
        if not (b[0]-t <= p[0] <= b[0]+b[2]+t and b[1]-t <= p[1] <= b[1]+b[3]+t): return False
        if o["kind"] != "path": return True
        q = app(self.M, p); r = t*math.sqrt(abs(self.M[0]*self.M[3]-self.M[1]*self.M[2])); return any(self._on(self.ops[i], q, r) for i in o["ops"])
    def _on(self, o, q, r):
        """Is a point on a shape: on its line, or inside when it is filled."""
        S, cur = [], []; s = self.data[o.path[0]:o.path[1]]
        for op, A, a, b in operators(s):
            v = [number(s[x:y]) for k, x, y in A if k == "n"]; P = [app(o.ctm, (v[i], v[i+1])) for i in range(0, len(v)-1, 2)]
            if op == b"m": cur = [P[0]] if P else []; S.append(cur)
            elif op == b"l": cur += P
            elif op == b"re" and len(v) >= 4: x, y, w, h = v[:4]; cur = [app(o.ctm, c) for c in ((x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y))]; S.append(cur)
            elif op in (b"c", b"v", b"y") and cur:
                p0 = cur[-1]; c = P if op == b"c" else [p0]+P if op == b"v" else P+P[-1:]
                if len(c) == 3: cur += [tuple(sum(w*z[k] for w, z in zip(((1-u)**3, 3*u*(1-u)**2, 3*u*u*(1-u), u**3), (p0, *c))) for k in (0, 1)) for u in (.25, .5, .75, 1)]
            elif op == b"h" and cur: cur.append(cur[0])
        w = r
        if o.opname not in (b"S", b"s"):
            odd = False
            for c in S:
                for (x0, y0), (x1, y1) in zip(c, c[1:]+c[:1]):
                    if (y0 > q[1]) != (y1 > q[1]) and q[0] < (x1-x0)*(q[1]-y0)/(y1-y0)+x0: odd = not odd
            if odd: return True
        for c in S:
            for a, b in zip(c, c[1:] or c):
                l = G.dist(a, b); u = 0 if not l else max(0, min(1, ((q[0]-a[0])*(b[0]-a[0])+(q[1]-a[1])*(b[1]-a[1]))/l/l))
                if G.dist(q, (a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u)) <= w+1: return True
        return False
    def at(self, p, t=3, inside=()):
        """The things to pick up at a point: words first, then the topmost picture or shape. Shapes that belong together, such as a logo, come together; asked again inside them, the single shape comes."""
        O = [o for o in self.objects if self._hit(o, p, t if o["kind"] == "path" else 1)]; words = [o for o in O if o["kind"] == "text"]
        if words: return min(words, key=lambda o: o["box"][2]*o["box"][3])["ops"]
        O = [o for o in O if not (o["big"] and o["kind"] != "image")]; O = [o for o in O if not o["big"]] or O
        if not O: return []
        o = O[-1]
        if o["kind"] != "path" or set(o["ops"]) <= set(inside): return o["ops"]
        return self._family(o)
    def _family(self, o):
        W, H = self.size; near = [q for q in self.objects if q["kind"] in ("path", "shade") and not q["big"] and q["box"][2] < W*.3 and q["box"][3] < H*.3]
        if o not in near: return o["ops"]
        C = 40; grid = {}; gap = 1.5
        cells = lambda b: ((x, y) for x in range(int((b[0]-gap)//C), int((b[0]+b[2]+gap)//C)+1) for y in range(int((b[1]-gap)//C), int((b[1]+b[3]+gap)//C)+1))
        for i, q in enumerate(near):
            for c in cells(q["box"]): grid.setdefault(c, []).append(i)
        s = near.index(o); got, todo = {s}, [s]; b = list(o["box"])
        while todo:
            q = near[todo.pop()]["box"]
            for c in cells(q):
                for j in grid[c]:
                    z = near[j]["box"]
                    if j not in got and q[0]-gap <= z[0]+z[2] and z[0]-gap <= q[0]+q[2] and q[1]-gap <= z[1]+z[3] and z[1]-gap <= q[1]+q[3]:
                        got.add(j); todo.append(j); b = G.bbox(G.corners(b)+G.corners(z))
                        if b[2] > W*.3 or b[3] > H*.3 or len(got) > 3000: return o["ops"]  # a drawing, not a logo
        return sorted(i for j in got for i in near[j]["ops"])
    def within(self, b): return sorted(i for o in self.objects if not o["big"] and o["box"][0] >= b[0] and o["box"][1] >= b[1] and o["box"][0]+o["box"][2] <= b[0]+b[2] and o["box"][1]+o["box"][3] <= b[1]+b[3] for i in o["ops"])


# ---------------------------------------------------------------- changing it
def _snip(d, o, T):
    """One thing on its own: the same instructions in the same state, moved by T."""
    s = b"q "+mat(T)+b" cm\n"+b"".join(o.open)
    if o.kind == "text":
        tz, rise = o.tm; lin = o.tlm; x, y = app(inv(o.ctm), o.org); e = lin[0]*o.lead+lin[2]*rise, lin[1]*o.lead+lin[3]*rise; s += b"BT "+mat((*lin[:4], x-e[0], y-e[1]))+b" Tm "+d[o.path[0]:o.path[1]]+(b" Tj" if o.opname != b"TJ" else b"")+b" ET"
    else: s += d[o.a:o.b]
    return s+b"\nQ\n"
def _gap(ops, i):
    """Keep the words that follow in place once this one is gone: how far along the line the next one starts."""
    o = ops[i]; nxt = next((q for q in ops[i+1:i+4000] if q.kind == "text" and (q.chain != o.chain or q.org is not None)), None); m = b" "+mat(o.tlm)+b" Tm "
    if nxt is None or nxt.chain != o.chain or not o.size: return m
    tz = o.tm[0]; x, y = app(inv(mul(nxt.ctm, nxt.tlm)), nxt.org); along = (x-nxt.lead)
    return m+b"["+f6(-along/(o.size*(tz or 1))*1000).encode()+b"] TJ "


def change(pdf, n, L, ops, T, copy=False, order=0):
    """Move, stretch or turn things by T (base space), or take them off the page when T is None. T can also be {thing: its own move}. order 1 puts them in front of everything, -1 behind."""
    page = pdf.doc[n]; d = opened(pdf.doc, page); info = finder(pdf.doc, page.xref); ops = {i for i in ops if i < len(L.ops) and not L.ops[i].hidden and L.ops[i].box is not None}
    if d != L.data: raise ValueError("This page changed. Please try again.")
    R, w = read(d, info, ops)
    if w["wrap"] or w["missing"]: d = b"q\n"+balanced(d)+b"\nQ\n"; R, w = read(d, info, ops)
    back = inv(L.M); P = {i: mul(L.M, mul(T[i] if isinstance(T, dict) else T, back)) for i in ops} if T else None; cuts, far = [], []
    for i, o in enumerate(R): o.org = L.ops[i].org
    for i in sorted(ops):
        o = R[i]; snip = _snip(d, o, P[i]) if T else b""
        if order or copy: far.append(snip)
        if copy: continue
        put = b"" if order else snip
        if put: put = b" Q"*o.deep+b"\n"+put+b"".join(b"q "+s for s in o.open[1:])
        if o.kind == "text": t = o.pre+(b" ET"+put+b"BT" if put else b"")+_gap(R, i)
        else: t = put
        if o.kind == "path" and o.name[1]: t += b" "+d[o.path[0]:o.path[1]]+b" n "
        cuts.append((o.a, o.b, b" "+t+b" "))
    out, at = [], 0
    for a, b, t in cuts: out += [d[at:a], t]; at = b
    out.append(d[at:]); d = b"".join(out)
    far = b"/PMobj BMC\n"+b"".join(far)+b"EMC\n" if copy else b"".join(far); d = far+d if order < 0 else d+far if far else d
    if len(d) < 3e6: d = prune(d)
    x = pdf.doc.get_new_xref(); pdf.doc.update_object(x, "<<>>"); pdf.doc.update_stream(x, d, new=1); pdf.doc.xref_set_key(page.xref, "Contents", f"{x} 0 R")
def balanced(d):
    """Without closing steps that were never opened, and with the missing ones added."""
    deep, cuts = 0, []
    for op, A, a, b in operators(d):
        if op == b"q": deep += 1
        elif op == b"Q":
            if deep: deep -= 1
            else: cuts.append((a, b))
    for a, b in reversed(cuts): d = d[:a]+d[b:]
    return d+b"\nQ"*deep
def prune(d):
    """Drop groups that no longer draw anything."""
    stack, cuts = [], []
    for op, A, a, b in operators(d):
        if op == b"q": stack.append([a, False])
        elif op == b"Q" and stack:
            s, used = stack.pop()
            if used and stack: stack[-1][1] = True
            if not used:
                while cuts and cuts[-1][0] > s: cuts.pop()
                cuts.append((s, b))
        elif stack and (op in SHOW and any(k in "sh" for k, _, _ in A) or op in PAINT and op != b"n" or op in (b"Do", b"sh", b"BI", b"BMC", b"BDC", b"EMC")): stack[-1][1] = True
    for a, b in reversed(cuts): d = d[:a]+b" "+d[b:]
    return d
def alone(pdf, n, L, ops):
    """A one-page file holding just these things, ready to be put on another page or in another file."""
    t = pdf.one_page(n); page = t[0]; d = opened(t, page); R, _ = read(d, finder(t, page.xref), set(ops))
    for i, o in enumerate(R): o.org = L.ops[i].org
    s = b"".join(_snip(d, R[i], G.ID) for i in sorted(ops) if not L.ops[i].hidden); x = t.get_new_xref(); t.update_object(x, "<<>>"); t.update_stream(x, s); t.xref_set_key(page.xref, "Contents", f"{x} 0 R"); page = t.reload_page(page); page.clean_contents(); return t.tobytes(garbage=3, deflate=True)
def place(pdf, n, data, M, T):
    """Put a page made by alone() on page n. M is the matrix of the page it came from, T the move on the sheet."""
    doc = pdf.doc; s = fitz.open(stream=data, filetype="pdf"); doc.insert_pdf(s, annots=False, links=False); p = doc[len(doc)-1]; body = p.read_contents(); mb = p.mediabox; res = doc.xref_get_key(p.xref, "Resources")[1]; f = doc.get_new_xref()
    doc.update_object(f, f"<</Type/XObject/Subtype/Form/BBox[{f6(mb.x0)} {f6(mb.y0)} {f6(mb.x1)} {f6(mb.y1)}]/Resources {res if res != 'null' else '<<>>'}>>"); doc.update_stream(f, body, new=1); doc.delete_page(len(doc)-1); stamp(pdf, n, f, mul(pdf.M(doc[n]), mul(T, inv(M))))
def stamp(pdf, n, f, P):
    """Draw a form on top of page n, through a matrix in PDF space."""
    doc = pdf.doc; page = doc[n]; r = _res(doc, page)
    t, v = doc.xref_get_key(r, "Resources")
    if t == "xref": doc.xref_set_key(r, "Resources", doc.xref_object(int(v.split()[0]), compressed=True))   # its own copy: other pages may use the same one
    if doc.xref_get_key(r, "Resources/XObject")[0] == "xref": q = int(doc.xref_get_key(r, "Resources/XObject")[1].split()[0]); doc.xref_set_key(r, "Resources/XObject", doc.xref_object(q, compressed=True))
    if doc.xref_get_key(r, "Resources/XObject")[0] == "null": doc.xref_set_key(r, "Resources/XObject", "<<>>")
    name = f"PMx{f}"; doc.xref_set_key(r, f"Resources/XObject/{name}", f"{f} 0 R"); d = b"q\n"+balanced(doc[n].read_contents())+b"\nQ\nq "+mat(P)+b" cm /"+name.encode()+b" Do Q\n"; x = doc.get_new_xref(); doc.update_object(x, "<<>>"); doc.update_stream(x, d, new=1); doc.xref_set_key(page.xref, "Contents", f"{x} 0 R")
def picture(pdf, n, L, ops, zoom):
    """Just these things on a clear background, to show while they are dragged. -> (pixmap, box)"""
    t = pdf.one_page(n); page = t[0]; d = opened(t, page); R, _ = read(d, finder(t, page.xref), set(ops))
    for i, o in enumerate(R): o.org = L.ops[i].org
    s = b"".join(_snip(d, R[i], G.ID) for i in sorted(ops)); x = t.get_new_xref(); t.update_object(x, "<<>>"); t.update_stream(x, s); t.xref_set_key(page.xref, "Contents", f"{x} 0 R"); page = t.reload_page(page); b = L.box(ops); r = fitz.Rect(b[0]-1, b[1]-1, b[0]+b[2]+1, b[1]+b[3]+1) & page.rect
    zoom = min(zoom, 2600/max(1, r.width, r.height)); pm = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=r, alpha=True); return pm, [pm.x/zoom, pm.y/zoom, pm.width/zoom, pm.height/zoom]
