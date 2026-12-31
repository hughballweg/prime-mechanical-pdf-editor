"""Sheet numbers and names read from title blocks, and the places on other sheets that refer to them."""
import re, statistics

NUM = r"[A-Z]{1,4}[-–.]?\d{1,4}(?:[.\-]\d{1,3})?[A-Z]?"
ONE = re.compile(rf"^{NUM}$"); IN = re.compile(rf"(?<![A-Z0-9.\-]){NUM}(?![A-Z0-9])")
SAYS = {"SHEET", "SHT", "SHT.", "DWG", "DWG.", "DRAWING", "DRAWINGS", "SHEETS", "PLAN", "NUMBER", "NO", "NO.", "NUMBER:", "NO:", "NO.:", "SHEET:", "#"}
SKIP = re.compile(r"^(SHEET|DRAWING|DWG|SCALE|DATE|DRAWN|CHECKED|PROJECT|JOB|REV|REVISION|ISSUE|PHONE|FAX|TITLE|COPYRIGHT|NUMBER|NO\.?|OF|BY|AS NOTED|KEY PLAN|SEAL|APPROVED|DESIGNED)\b", re.I)
SEE = {"SEE", "SHEET", "SHEETS", "SHT", "SHT.", "DWG", "DWG.", "DWGS", "DRAWING", "DRAWINGS", "ON", "REFER", "TO", "REF", "REF.", "PER", "AND", "&", "OR"}


def same(s): return re.sub(r"[-–\s]", "", s.upper())


def tokens(words):
    """Words, and neighbors on one line that make one number together, such as M - 101. -> [(box, text, size)]"""
    out = []
    for i, (b, t, bl, ln) in enumerate(words):
        out.append((b, t, max(1, min(b[2], b[3])))); s, x = t, b
        for c, u, bl2, ln2 in words[i+1:i+3]:
            g = c[0]-(x[0]+x[2])
            if (bl2, ln2) != (bl, ln) or g > .6*x[3] or g < -.5*x[3] or abs(c[3]-x[3]) > .3*x[3]: break
            s += u; x = [x[0], min(x[1], c[1]), c[0]+c[2]-x[0], max(x[3], c[3])]; out.append((x, s, max(1, min(x[2], x[3]))))
    return out


def candidates(words, W, H):
    """What could be the sheet number of a page: [(score, box, text)]"""
    T = tokens(words)
    if not T: return []
    big = max(s for _, _, s in T) or 1; out = []; labels = [b for b, t, *_ in T if t.upper().strip(":") in ("SHEET", "SHT", "DRAWING", "DWG", "NUMBER", "NO.", "SHEETNO.", "SHEETNUMBER", "SHEETNO", "DRAWINGNO.", "DWGNO.", "DRAWINGNUMBER")]
    for b, t, s in T:
        u = t.upper().strip()
        if not ONE.match(u): continue
        x, y = (b[0]+b[2]/2)/W, (b[1]+b[3]/2)/H; edge = max(x, y); corner = 1-(((1-x)**2+(1-y)**2)**.5)/1.414
        if edge < .7: continue
        near = any(abs(q[0]-b[0]) < 10*s and -1*s < b[1]-q[1] < 5*s for q in labels); out.append((s/big*3+corner*4+(1.2 if near else 0)+(.4 if any(c.isdigit() for c in u[1:]) and len(same(u)) >= 4 else 0), b, u))
    return sorted(out, key=lambda c: -c[0])


def read_box(words, box):
    """The words in a box somebody pointed at."""
    x, y, w, h = box; L = [q for q in words if x <= q[0][0]+q[0][2]/2 <= x+w and y <= q[0][1]+q[0][3]/2 <= y+h]; hit = [t.upper() for _, t, _ in tokens(L) if ONE.match(t.upper())]; return max(hit, key=len) if hit else " ".join(q[1] for q in L)[:40].strip()


def title(words, box, W, H):
    """The sheet's name, printed close to its number or after the words Sheet title."""
    lines = {}
    for b, t, bl, ln in words: lines.setdefault((bl, ln), []).append((b, t))
    L = []
    for q in lines.values(): x = min(b[0] for b, _ in q); y = min(b[1] for b, _ in q); L.append(([x, y, max(b[0]+b[2] for b, _ in q)-x, max(b[1]+b[3] for b, _ in q)-y], " ".join(t for _, t in q).strip()))
    s = box[3]; near = [(b, t) for b, t in L if abs(b[0]+b[2]/2-box[0]-box[2]/2) < max(.12*W, 4*s) and abs(b[1]-box[1]) < .3*H]; fine = lambda t: len(re.findall(r"[A-Za-z]{3,}", t)) >= 1 and not SKIP.match(t) and not re.search(r"\d{3}|@|www|\.com", t) and len(t) < 70
    def on(b, t):
        """The lines of the same size right under this one belong to it."""
        out = [t]; at = b
        for c, u in sorted(near, key=lambda q: q[0][1]):
            if 0 < c[1]-at[1] < 1.9*at[3] and abs(c[3]-at[3]) < .25*at[3] and fine(u) and abs(c[0]+c[2]/2-b[0]-b[2]/2) < max(b[2], c[2]): out.append(u); at = c
        return " ".join(out)[:90]
    for b, t in near:
        if re.match(r"^(SHEET|DRAWING|DWG\.?) (TITLE|NAME|CONTENTS)", t, re.I):
            under = sorted(((c, u) for c, u in near if 0 < c[1]-b[1] < .15*H and fine(u)), key=lambda q: q[0][1])
            if under: return on(*under[0])
    best = [(abs(b[1]-box[1])/s-b[3]/s*2-(.8 if len(t.split()) > 1 else 0), b, t) for b, t in near if fine(t) and same(t) != same(read_box(words, box)) and abs(b[1]-box[1]) < 7*s]
    if not best: return ""
    _, b, t = min(best, key=lambda q: q[0]); up = [(c, u) for c, u in near if 0 < b[1]-c[1] < 1.9*b[3] and abs(c[3]-b[3]) < .25*b[3] and fine(u)]
    return on(*(up[0] if up else (b, t)))


def find(pages):
    """pages: [(words, width, height)] -> [(number, name, box) or None]. Sheets of one set carry their number in the same place."""
    C = [candidates(*p) for p in pages]; tops = [(c[0][1], p) for c, p in zip(C, pages) if c]
    if not tops: return [None]*len(pages)
    X = statistics.median((b[0]+b[2]/2)/p[1] for b, p in tops); Y = statistics.median((b[1]+b[3]/2)/p[2] for b, p in tops); S = statistics.median(b[3]/p[2] for b, p in tops); out = []; many = len(tops) > 2
    for c, (words, W, H) in zip(C, pages):
        def score(q): b = q[1]; far = abs((b[0]+b[2]/2)/W-X)+abs((b[1]+b[3]/2)/H-Y); return q[0]+(max(-3, 2-25*far)-min(2, abs(b[3]/H-S)/S) if many else 0)
        q = max(c, key=score) if c else None
        if not q or score(q) < (3.6 if many else 4): out.append(None); continue
        out.append((q[2].replace("–", "-"), title(words, q[1], W, H), q[1]))
    return out


def refer(words, known, own):
    """Where a page mentions other sheets. known: {plain number: page}. -> [(box, page)]"""
    out = []; T = tokens(words); size = {k for k in known}
    for i, (b, t, bl, ln) in enumerate(words):
        u = t.upper().replace("–", "-"); hits = [(m.start(), m.end(), m.group()) for m in IN.finditer(u)]
        for s, e, g in hits:
            k = same(g)
            if k not in size or known[k] == own: continue
            if len(re.sub(r"\D", "", k)) < 3 and "." not in k:   # S-1 may as well be a diffuser: only when the words say it is a sheet
                before = words[i-1][1].upper().strip(".,(") if i and words[i-1][2:] == (bl, ln) else ""
                if before not in SEE and not (s and u[s-1] == "/"): continue
            if b[2] >= b[3] or len(u) < 3: w = b[2]/len(u); out.append(([b[0]+w*s, b[1], w*(e-s), b[3]], known[k]))
            else: out.append((list(b), known[k]))
    # numbers that were printed as separate words
    for b, t, _ in T:
        k = same(t.strip(".,;:()"))
        if k in size and known[k] != own and len(re.sub(r"\D", "", k)) >= 3 and ONE.match(t.upper().strip(".,;:()").replace("–", "-")) and not any(abs(b[0]-q[0]) < b[2] and abs(b[1]-q[1]) < b[3] for q, _ in out): out.append((list(b), known[k]))
    return out


# ---------------------------------------------------------------- kept in the file
# The number and name sit on the page itself, so they go along when pages are moved, copied or taken to another file.
# Saving writes them as page labels too, which other PDF programs show.
def esc(s): return "("+re.sub(r"([()\\\\])", r"\\\1", s)+")" if s.isascii() and s.isprintable() else "<feff"+s.encode("utf-16-be").hex()+">"


def get(doc, n):
    """(number, name) of a page, or ("", "")"""
    x = doc.page_xref(n); t, v = doc.xref_get_key(x, "PMSheetNo")
    if t == "string": return v, (lambda q: q[1] if q[0] == "string" else "")(doc.xref_get_key(x, "PMSheetName"))
    if doc.xref_get_key(doc.pdf_catalog(), "PageLabels")[0] == "null": return "", ""
    l = doc[n].get_label() or ""; h = re.search(r"<feff([0-9a-f\s]*)>", l, re.I)
    if h: l = l[:h.start()]+bytes.fromhex(re.sub(r"\s", "", h[1])).decode("utf-16-be", "replace")+l[h.end():]
    return ("" if re.fullmatch(r"\d*|[ivxlc]+", l, re.I) and not re.search(r"\d.*[A-Z]", l) else l), ""


def put(doc, n, no, name=""):
    x = doc.page_xref(n)
    if no or name: doc.xref_set_key(x, "PMSheetNo", esc(no)); doc.xref_set_key(x, "PMSheetName", esc(name) if name else "null")
    elif doc.xref_get_key(x, "PMSheetNo")[0] != "null": doc.xref_set_key(x, "PMSheetNo", "null"); doc.xref_set_key(x, "PMSheetName", "null")


def settle(doc):
    """Page labels another program made become our own, before pages change places."""
    if doc.xref_get_key(doc.pdf_catalog(), "PageLabels")[0] == "null": return
    L = [get(doc, n) for n in range(len(doc))]
    for n, (no, name) in enumerate(L):
        if no and doc.xref_get_key(doc.page_xref(n), "PMSheetNo")[0] == "null": put(doc, n, no, name)


def label(doc):
    """Writes the numbers as the page labels of the file."""
    L = [doc.xref_get_key(doc.page_xref(n), "PMSheetNo") for n in range(len(doc))]
    if not any(t == "string" and v for t, v in L): return
    out = []; run = False
    for n, (t, v) in enumerate(L):
        if t == "string" and v: out.append(f"{n}<</P{esc(v)}>>"); run = False
        elif not run: out.append(f"{n}<</S/D/St {n+1}>>"); run = True
    new = "<</Nums["+"".join(out)+"]>>"; c = doc.pdf_catalog(); doc.xref_set_key(c, "PageLabels", new)


def forget(doc):
    for n in range(len(doc)): put(doc, n, "")
    doc.xref_set_key(doc.pdf_catalog(), "PageLabels", "null")


def unlink(doc):
    """Takes out the links made here, and leaves all others."""
    c = 0
    for p in doc:
        for l in p.get_links():
            if l.get("xref") and doc.xref_get_key(l["xref"], "PMSheetLink")[0] != "null": p.delete_link(l); c += 1
    return c
