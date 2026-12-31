"""One open PDF: reading it, changing it, undoing and saving. All page changes happen here."""
import contextlib, datetime, json, math, os, re, sys, tempfile, uuid
import fitz
from . import fonts, forms, geom as G, layers, objects, sheets

fitz.TOOLS.mupdf_display_errors(False)
SUBTYPE = {"pen": "Ink", "line": "Line", "arrow": "Line", "length": "Line", "polyline": "PolyLine", "arc": "PolyLine", "angle": "PolyLine", "duct": "PolyLine", "perimeter": "PolyLine", "polygon": "Polygon", "polycloud": "Polygon", "area": "Polygon", "rect": "Square", "cloud": "Square", "ellipse": "Circle", "text": "FreeText", "callout": "FreeText", "note": "Text", "highlight": "Highlight", "underline": "Underline", "strike": "StrikeOut", "squiggly": "Squiggly", "redact": "Square"}
NAMES = {"pen": "Pencil", "line": "Line", "arrow": "Arrow", "length": "Distance", "polyline": "Polyline", "arc": "Arc", "angle": "Angle", "duct": "Duct", "perimeter": "Perimeter", "polygon": "Polygon", "polycloud": "Cloud", "area": "Area", "rect": "Rectangle", "cloud": "Cloud", "ellipse": "Oval", "text": "Text box", "callout": "Callout", "note": "Note", "highlight": "Highlight", "underline": "Underline", "strike": "Strikeout", "squiggly": "Squiggly", "redact": "Marked for redaction", "stamp": "Stamp", "count": "Count", "check": "Check mark", "cross": "Cross", "dot": "Dot", "ink": "Signature", "picture": "Picture", "ref": "Note number", "notes": "Notes box", "scalebox": "Scale box", "scalearea": "Scale area", "symbol": "Symbol"}

CLOUDS = ("cloud", "polycloud"); LINKED = CLOUDS+("callout", "ref", "notes")


def pdfstr(s):
    return "<"+("\ufeff"+(s or "")).encode("utf-16-be", "replace").hex()+">"


def flat(page):
    """PDF space -> unrotated page space. (page.transformation_matrix forgets the crop box on turned pages.)"""
    rot = page.rotation
    if not rot: return page.transformation_matrix
    page.set_rotation(0); m = fitz.Matrix(page.transformation_matrix); page.set_rotation(rot); return m


def tup(m):
    return (m.a, m.b, m.c, m.d, m.e, m.f)


def page_scales(doc):
    t, v = doc.xref_get_key(doc.pdf_catalog(), "PMScales")
    try: return {int(k): s for k, s in json.loads(v).items()} if t == "string" else {}
    except ValueError: return {}


class Locked(Exception):
    pass


class Pdf:
    mended = False
    def __init__(self, data=None, path=None, password=None, name=None):
        if data is None:
            with open(path, "rb") as f: data = f.read()
        self.raw = data; self.path, self.name = path, name or (os.path.basename(path) if path else "Untitled.pdf")
        self.doc = fitz.open(stream=data, filetype="pdf"); self.locked = bool(self.doc.needs_pass)
        if self.locked and not self.doc.authenticate(password or ""): raise Locked()
        self.protected = bool(self.doc.metadata and self.doc.metadata.get("encryption")) or self.locked
        if self.doc.page_count < 1: raise ValueError("This file has no pages.")
        self.keep_pw = password if self.locked else None; self.new_pw = None
        self.past, self.future, self.dirty, self.rev, self.saved_rev, self.on_change = [], [], False, 0, 0, None
        self.scales = {}; self._imgs = {}; self.snap = None; self._known = {}; self.layer = ""; self.author = ""
        try: self.scales = {int(k): v for k, v in json.loads(self._cat("PMScales") or "{}").items()}
        except Exception: pass

    def _cat(self, key):
        t, v = self.doc.xref_get_key(self.doc.pdf_catalog(), key); return v if t == "string" else ""

    # ------------------------------------------------------------ change tracking
    @contextlib.contextmanager
    def change(self, what="Change"):
        before = self.snap or self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE); scales = json.dumps(self.scales)
        try:
            yield
            if not self.mended: self.mended = True; self.doc.xref_get_key(self.doc.pdf_catalog(), "AcroForm")[0] == "null" and forms.mend(self.doc)   # files saved before 1.11.1 could have lost their list of fields
        except Exception:
            self._load(before, scales); self._done(); raise
        self.snap = self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE); self.doc = fitz.open(stream=self.snap, filetype="pdf")  # a fresh copy, so nothing old is remembered
        self.past.append((what, before, scales)); self.future.clear()
        while len(self.past) > 60 or (len(self.past) > 3 and sum(len(p[1]) for p in self.past) > 600e6): self.past.pop(0)
        self.dirty = True; self._done()

    def _load(self, data, scales):
        self._known = {}; was = layers.state(self.doc) if self.doc is not None else {}; self.snap = data; self.doc = fitz.open(stream=data, filetype="pdf"); now = layers.state(self.doc)
        if any(now.get(k, v) != v for k, v in was.items()): layers.show(self.doc, was); self.snap = None   # undo changes the drawing, not which layers show
        if self.layer not in now: self.layer = ""
        self.scales = {int(k): v for k, v in json.loads(scales).items()}

    def _done(self):
        self.rev += 1; self._known = {}
        if self.on_change: self.on_change()

    def _travel(self, a, b):
        if not a: return
        what, data, scales = a.pop(); b.append((what, self.snap or self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), json.dumps(self.scales))); self._load(data, scales); self.dirty = True; self._done()

    # ------------------------------------------------------------ layers
    def layers(self):
        """[(name, showing, printing)]"""
        p = layers.prints(self.doc); return [(k, on, p[k]) for k, on in layers.state(self.doc).items()]
    def show_layers(self, want):
        """Turning layers on and off is a way of looking, not a change to undo. A signed file keeps its exact bytes."""
        keep = self.rev == self.saved_rev and self.signed(); layers.show(self.doc, want); self.snap = None
        if self.layer and not want.get(self.layer, True): self.layer = ""
        self._done()
        if keep: self.saved_rev = self.rev
    def add_layers(self, names):
        with self.change("Add layer"): [layers.add(self.doc, n) for n in names]
    def rename_layer(self, old, new):
        on = self.layer == old
        with self.change("Rename layer"): layers.rename(self.doc, old, new)
        if on: self.layer = new
    def drop_layer(self, name):
        if self.layer == name: self.layer = ""
        with self.change("Delete layer"): layers.remove(self.doc, name)
    def print_layer(self, name, on):
        with self.change("Layer printing"): layers.printing(self.doc, name, on)
    def put_on_layer(self, n, xrefs, name):
        """Moves markups to a layer. Everything that belongs to a cloud goes with it."""
        M = self.marks(n); ids = {a["id"] for a in M if a["xref"] in xrefs and a["type"] in CLOUDS and a.get("id")}; xs = set(xrefs) | {a["xref"] for a in M if a.get("cloud") in ids}
        with self.change("Move to layer"): o = layers.add(self.doc, name) if name else 0; [self.doc.xref_set_key(x, "OC", f"{o} 0 R" if o else "null") for x in xs]
    def _layer_for(self, n, a):
        """The layer a markup is written on: its own, its cloud's, or the one being drawn on."""
        if "layer" in a: return a["layer"]
        if a.get("cloud"): return next((m["layer"] for m in self.marks(n) if m.get("id") == a["cloud"]), self.layer)
        return "" if a["type"] in ("notes", "scalebox", "scalearea", "redact") else self.layer

    def undo(self): self._travel(self.past, self.future)
    def redo(self): self._travel(self.future, self.past)

    # ------------------------------------------------------------ saving
    def data(self, password=None, owner=None, perm=None, garbage=3):
        self.doc.xref_set_key(self.doc.pdf_catalog(), "PMScales", pdfstr(json.dumps(self.scales)) if self.scales else "null")
        sheets.label(self.doc); pw = password if password is not None else self.new_pw if self.new_pw is not None else self.keep_pw
        kw = dict(garbage=garbage, deflate=True, use_objstms=1)
        if pw or owner: kw.update(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=pw or "", owner_pw=owner or uuid.uuid4().hex, permissions=-1 if perm is None else perm)
        else: kw["encryption"] = fitz.PDF_ENCRYPT_NONE
        if garbage < 2: return self.doc.tobytes(**kw)
        with fitz.open(stream=self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf") as d: return d.tobytes(**kw)  # cleaning up gives everything new numbers, so it is done on a copy

    def current(self, **kw):
        """The file as it would be saved. Untouched files keep their exact bytes, so signatures stay valid."""
        return self.raw if not kw and self.new_pw is None and self.rev == self.saved_rev else self.data(**kw)
    def signed(self): return any(w.is_signed for p in self.doc for w in (p.widgets(types=[fitz.PDF_WIDGET_TYPE_SIGNATURE]) or []))

    def save(self, path, **kw):
        data = self.current(**kw); write_file(path, data); self.raw, self.saved_rev = data, self.rev; self.path, self.name, self.dirty = path, os.path.basename(path), False; self.new_pw is not None and setattr(self, 'keep_pw', self.new_pw or None); self.new_pw = None; self.on_change and self.on_change()

    # ------------------------------------------------------------ pages
    def __len__(self): return self.doc.page_count
    def size(self, n): r = self.doc[n].rect; return r.width, r.height
    def M(self, page):
        """base space -> PDF space"""
        return tup(page.derotation_matrix * ~flat(page))
    def to_mu(self, page, pts):
        """base space -> the space PyMuPDF's own calls use"""
        m = tup(page.derotation_matrix); return [fitz.Point(*G.app(m, p)) for p in pts]
    def mu_rect(self, page, box):
        p = self.to_mu(page, G.corners(box)); return fitz.Rect(min(q.x for q in p), min(q.y for q in p), max(q.x for q in p), max(q.y for q in p))
    def base_box(self, page, rect):
        m = tup(page.rotation_matrix); r = fitz.Rect(rect); return G.bbox([G.app(m, p) for p in ((r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1))])

    def _pages(self, order):
        """Keep/reorder pages by old index; scales follow."""
        old = self.scales; forms.select(self.doc, order); self.scales = {i: old[n] for i, n in enumerate(order) if n in old}

    def delete_pages(self, ns):
        with self.change("Delete pages"): self._pages([i for i in range(len(self)) if i not in set(ns)])
    def move_pages(self, ns, before):
        ns = sorted(ns); rest = [i for i in range(len(self)) if i not in ns]; at = sum(1 for i in rest if i < before)
        with self.change("Move pages"): self._pages(rest[:at]+ns+rest[at:])
        return list(range(at, at+len(ns)))
    def order_pages(self, order):
        with self.change("Rearrange pages"): self._pages(order)
    def rotate(self, ns, by):
        with self.change("Rotate pages"):
            for n in ns: p = self.doc[n]; p.set_rotation((p.rotation+by) % 360)
    def _shift(self, at, count): self.scales = {k+count if k >= at else k: v for k, v in self.scales.items()}
    def insert_blank(self, at, w, h, n=1):
        with self.change("Insert page" if n == 1 else "Insert pages"):
            for k in range(n): self._shift(at+k, 1); self.doc.new_page(at+k if at+k < len(self) else -1, width=w, height=h)
    def insert_pdf(self, other, at, frm=0, to=-1):
        with self.change("Insert pages"):
            n = len(other.doc if isinstance(other, Pdf) else other); to = n-1 if to < 0 else to; self._shift(at, to-frm+1)
            src = other.doc if isinstance(other, Pdf) else other; forms.join(self.doc, src, frm, to, at if at < len(self) else -1)
            self.scales.update({at+i-frm: v for i, v in (other.scales if isinstance(other, Pdf) else page_scales(src)).items() if frm <= i <= to})
    def duplicate(self, ns):
        with self.change("Duplicate pages"):
            src = fitz.open(stream=self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf")
            for k, n in enumerate(sorted(ns)):
                sc = self.scales.get(n+k); self._shift(n+k+1, 1); at = n+k+1; forms.join(self.doc, src, n, n, at if at < len(self) else -1)
                if sc: self.scales[at] = sc
    def replace(self, n, other, frm):
        with self.change("Replace page"):
            forms.join(self.doc, other, frm, frm, n); self.doc.delete_page(n+1); forms.mend(self.doc, True)
    def extract(self, ns, marks="keep", turn=0):
        """The pages as a new file. marks: keep, flat (part of the page) or out."""
        d = fitz.open(stream=self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf"); forms.select(d, list(ns)); sc = {i: self.scales[n] for i, n in enumerate(ns) if n in self.scales}; d.xref_set_key(d.pdf_catalog(), "PMScales", pdfstr(json.dumps(sc)) if sc else "null")
        if marks == "flat": layers.bake(d, True, False)
        elif marks == "out":
            for i in range(len(d)):
                p = d[i]
                for x in [a.xref for a in p.annots() or []]:
                    with contextlib.suppress(ValueError, RuntimeError): p.delete_annot(p.load_annot(x))   # a pop-up may already have gone with its note
        if turn:
            for i in range(len(d)): p = d[i]; p.set_rotation((p.rotation+turn) % 360)
        return d.tobytes(garbage=4, deflate=True)
    def replace_pages(self, ns, other, ms, keep=False, turn=0):
        """Swap each page of ns for the page of the other file at the same place in ms."""
        with self.change("Replace page" if len(ns) == 1 else "Replace pages"):
            toc = self.doc.get_toc(); sc = page_scales(other)
            for n, m in zip(ns, ms):
                old = [a for a in self.marks(n) if a["type"] not in ("other", "picture")] if keep else []; forms.join(self.doc, other, m, m, n); self.doc.delete_page(n+1); forms.mend(self.doc, True)
                if turn: p = self.doc[n]; p.set_rotation((p.rotation+turn) % 360)
                if m in sc: self.scales[n] = sc[m]
                for a in old: self._write_mark(n, a)
            if toc: self.doc.set_toc(toc)
    def crop(self, ns, box, ref):
        """box is in base space of page ref; the same margins are used on every page."""
        w, h = self.size(ref); l, t, r, b = box[0]/w, box[1]/h, (box[0]+box[2])/w, (box[1]+box[3])/h
        with self.change("Crop pages"):
            for n in ns:
                p = self.doc[n]; pw, ph = p.rect.width, p.rect.height; q = [G.app(self.M(p), c) for c in ((l*pw, t*ph), (r*pw, b*ph))]; x0, x1 = sorted((q[0][0], q[1][0])); y0, y1 = sorted((q[0][1], q[1][1])); self.doc.xref_set_key(p.xref, "CropBox", f"[{G.nums((x0, y0, x1, y1))}]")
            self._reopen()
    def uncrop(self, ns):
        with self.change("Remove crop"):
            for n in ns: self.doc.xref_set_key(self.doc[n].xref, "CropBox", "null")
            self._reopen()
    def _reopen(self): self.doc = fitz.open(stream=self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf")

    # ------------------------------------------------------------ markups
    def _refs(self, page):
        t, v = self.doc.xref_get_key(page.xref, "Annots")
        if t == "xref": x = int(v.split()[0]); return x, self.doc.xref_object(x, compressed=True)
        return None, v if t == "array" else "[]"
    def _set_refs(self, page, holder, text):
        if holder: self.doc.update_object(holder, text)
        else: self.doc.xref_set_key(page.xref, "Annots", text)

    def _form(self, ps, M):
        cmds, res = G.stream(ps); b = G.bbox(G.extent(ps)); box = [b[0], b[1], b[0]+b[2], b[1]+b[3]]; pb = G.bbox([G.app(M, p) for p in G.corners(b)])
        plain = {"sans": "Helvetica", "sansB": "Helvetica-Bold", "sansI": "Helvetica-Oblique", "sansBI": "Helvetica-BoldOblique"}
        F = "".join(f"/{f}<</Type/Font/Subtype/Type1/BaseFont/{plain[f]}/Encoding/WinAnsiEncoding>>" if f in plain else f"/{G.font_id(f)} {self._font(f)} 0 R" for f in res["fonts"]); X = "".join(f"/{i} {self._image(i)} 0 R" for i in res["imgs"]); E = "".join(f"/{k}{v}" for k, v in res["gs"].items())
        x = self.doc.get_new_xref(); self.doc.update_object(x, f"<</Type/XObject/Subtype/Form/BBox[{G.nums(box)}]/Matrix[{' '.join('%.6f' % v for v in M)}]/Resources<</Font<<{F}>>/XObject<<{X}>>/ExtGState<<{E}>>>>>>"); self.doc.update_stream(x, cmds.encode("latin-1"), new=1)
        return x, [pb[0], pb[1], pb[0]+pb[2], pb[1]+pb[3]]

    def _font(self, key):
        """The PDF object of a font for markups. One copy serves the whole file."""
        cat = self.doc.pdf_catalog(); i = G.font_id(key); t, v = self.doc.xref_get_key(cat, f"PMFonts/{i}")
        if t == "xref": return int(v.split()[0])
        name, s = key.split("|"); p = fonts.everything()[name][s]; buf = fonts.small(p); f = fitz.Font(fontbuffer=buf); ps = re.sub(r"[^A-Za-z0-9-]", "", f.name) or i; new = self.doc.get_new_xref
        W = []
        for c in range(32, 256):
            try: u = ord(bytes([c]).decode("cp1252")); W.append(round(f.glyph_advance(u)*1000) if f.has_glyph(u) else 0)
            except UnicodeDecodeError: W.append(0)
        a = new(); self.doc.update_object(a, "<<>>"); self.doc.update_stream(a, buf, new=1); self.doc.xref_set_key(a, "Length1", str(len(buf))); b = fitz.Rect(f.bbox); d = new(); self.doc.update_object(d, f"<</Type/FontDescriptor/FontName/{ps}/Flags 32/FontBBox[{' '.join(str(round(v*1000)) for v in (b.x0, b.y0, b.x1, b.y1))}]/ItalicAngle {-12 if 'I' in s else 0}/Ascent {round(f.ascender*1000)}/Descent {round(f.descender*1000)}/CapHeight 700/StemV {140 if 'B' in s else 80}/FontFile2 {a} 0 R>>")
        x = new(); self.doc.update_object(x, f"<</Type/Font/Subtype/TrueType/BaseFont/{ps}/FirstChar 32/LastChar 255/Widths[{' '.join(map(str, W))}]/Encoding/WinAnsiEncoding/FontDescriptor {d} 0 R>>")
        if self.doc.xref_get_key(cat, "PMFonts")[0] == "null": self.doc.xref_set_key(cat, "PMFonts", "<<>>")
        self.doc.xref_set_key(cat, f"PMFonts/{i}", f"{x} 0 R"); return x
    def add_image(self, data):
        """Register picture bytes; returns (key, width, height)."""
        pm = fitz.Pixmap(data); key = "Im"+uuid.uuid4().hex[:8]; self._imgs[key] = data; return key, pm.width, pm.height
    def _image(self, key):
        page = self.doc[0]; tmp = fitz.open(); p = tmp.new_page(width=100, height=100); p.insert_image(p.rect, stream=self._imgs[key], keep_proportion=False)
        # copy the picture object over by way of a page that is dropped again
        self.doc.insert_pdf(tmp); last = self.doc[len(self)-1]; x = last.get_images(full=True)[0][0]; self.doc.delete_page(len(self)-1); return x

    def _write_mark(self, n, a):
        page = self.doc[n]; M = self.M(page); a = dict(a); on = self._layer_for(n, a); [a.pop(k, None) for k in ("xref", "layer", "hidden")]; a.setdefault("id", uuid.uuid4().hex[:12]); a.setdefault("at_time", datetime.datetime.now().isoformat(timespec="seconds"))
        if a["type"] == "scalearea": self._known.pop(n, None)
        if G.scaled(a):
            old, sc = a.get("scale"), self.scale_for(n, a)
            if a["type"] == "duct" and sc and "scale" in a and (old or {}).get("k") != sc["k"]: a["gap"] = (a["gap"]*old["k"] if old else a.get("real") or a["gap"]/72)/sc["k"]   # a duct keeps its real width at any scale
            if a["type"] == "symbol":  # so does a symbol, about its middle
                k = sc["k"] if sc else G.PLAN; flip = a.get("rot", 0) % 180; x, y, bw, bh = a["box"]
                if "scale" in a and (old or {}).get("k") != (sc or {}).get("k"): rw, rh = a["real"][::-1] if flip else a["real"]; a["box"] = [x+(bw-rw/k)/2, y+(bh-rh/k)/2, rw/k, rh/k]
                else: r = [bw*k, bh*k]; a["real"] = r[::-1] if flip else r
            a["scale"] = sc
        if a["type"] == "duct" and a["scale"]: a["real"] = a["gap"]*a["scale"]["k"]
        if a["type"] == "scalebox": a["scale"] = next((q["scale"] for q in self.areas(n) if q["id"] == a.get("area")), None) or not a.get("area") and self.scales.get(n) or a["scale"]
        ap, rect = self._form(G.shapes(a), M); page = self.doc[n]; P = lambda pts: G.nums([v for p in pts for v in G.app(M, p)]); t = a["type"]; st = SUBTYPE.get(t, "Stamp"); when = "D:"+re.sub(r"\D", "", a["at_time"])[:14]
        body = "\n".join(s for s in (a.get("text") or G.measured(a), a.get("note")) if s); col = a.get("color", "#000000")
        d = f"/Type/Annot/Subtype/{st}/Rect[{G.nums(rect)}]/P {page.xref} 0 R/F {(128 if a.get("lock") else 0)+(4 if t != "scalearea" else 0)}/C[{G.nums(G.rgb(col))}]/CA {G.num(a.get('op', 1))}/NM(pm-{a['id']})/T{pdfstr(a.get('author'))}/M({when})/CreationDate({when})/Contents{pdfstr(body)}/AP<</N {ap} 0 R>>"
        pts = a.get("pts")
        if st == "Line": d += f"/L[{P(pts)}]"+("" if t == "line" else "/LE[/OpenArrow/OpenArrow]" if t == "length" else "/LE[/None/ClosedArrow]")
        if st in ("PolyLine", "Polygon"): d += f"/Vertices[{P(pts)}]"
        if st == "Ink": d += "/InkList["+"".join(f"[{P(s)}]" for s in a["strokes"])+"]"
        if t in ("highlight", "underline", "strike", "squiggly"): d += "/QuadPoints["+" ".join(P([q[0], q[1], q[3], q[2]]) for q in a["quads"])+"]"
        if t in ("cloud", "polycloud"): d += "/BE<</S/C/I 1>>"
        if st == "FreeText": d += f"/DA(/Helv {G.num(a['size'])} Tf {G.nums(G.rgb(col))} rg)"
        if a.get("width") and "quads" not in a: d += f"/BS<</W {G.num(a['width'])}>>"
        if a.get("fill") and st in ("Square", "Circle", "Polygon"): d += f"/IC[{G.nums(G.rgb(a['fill']))}]"
        if t != "picture": d += "/PMData"+pdfstr(json.dumps({"m": M, "r": rect, "a": a}))
        if on: d += f"/OC {layers.add(self.doc, on)} 0 R"
        x = self.doc.get_new_xref(); self.doc.update_object(x, f"<<{d}>>"); holder, refs = self._refs(page); self._set_refs(page, holder, refs.rstrip()[:-1]+f" {x} 0 R]"); return x

    def _drop(self, n, xref):
        if self._is_area(xref): self._known.pop(n, None)
        page = self.doc[n]; holder, refs = self._refs(page); ids = [xref]; t, v = self.doc.xref_get_key(xref, "Popup")
        if t == "xref": ids.append(int(v.split()[0]))
        for i in ids: refs = re.sub(rf"(?<!\d){i} 0 R", "", refs)
        self._set_refs(page, holder, refs)

    def marks(self, n):
        """Every markup on the page, ours as editable dicts, others as plain boxes."""
        page = self.doc[n]; out = []; M = self.M(page); L = dict(layers.groups(self.doc)); shown = layers.state(self.doc) if L else {}
        for an in page.annots() or []:
            kind = an.type[1]
            if kind in ("Link", "Popup", "Widget"): continue
            info = an.info; m = None; raw = self.doc.xref_get_key(an.xref, "PMData")
            if raw[0] == "string":
                try:
                    o = json.loads(raw[1]); r = [float(v) for v in re.findall(r"-?[\d.]+", self.doc.xref_get_key(an.xref, "Rect")[1])]
                    if max(abs(p-q) for p, q in zip(r, o["r"])) < .6: m = G.transform(o["a"], G.mul(G.inv(M), o["m"]))
                except Exception: m = None
            if m is None: m = {"type": "other", "kind": {"FreeText": "Text box", "Square": "Rectangle", "Circle": "Oval", "Text": "Note", "Ink": "Pencil"}.get(kind, kind), "box": self.base_box(page, an.rect), "text": info.get("content") or "", "author": info.get("title") or "", "at_time": self._when(info.get("modDate") or info.get("creationDate"))}
            m["xref"] = an.xref; m["layer"] = L.get(layers.of(self.doc, an.xref), "") if L else ""; m["hidden"] = not shown.get(m["layer"], True); out.append(m)
        return out
    @staticmethod
    def _when(s):
        m = re.match(r"D:(\d{4})(\d\d)(\d\d)(\d\d)?(\d\d)?", s or ""); return f"{m[1]}-{m[2]}-{m[3]}T{m[4] or '00'}:{m[5] or '00'}:00" if m else ""

    def add_mark(self, n, a):
        with self.change("Add "+NAMES.get(a["type"], "markup").lower()): x = self._write_mark(n, a); m = self._tidy(n, a["type"] == "ref") if a["type"] in LINKED else self._rescale(n) if a["type"] == "scalearea" else {}
        return m.get(x, x)
    def add_marks(self, items):
        with self.change("Add markup"):
            out = [(n, self._write_mark(n, a)) for n, a in items]; m = {}
            for n in {n for n, a in items if a["type"] in LINKED}: m.update({(n, k): v for k, v in self._tidy(n, any(a["type"] == "ref" for p, a in items if p == n)).items()})
            [self._rescale(n) for n in {n for n, a in items if a["type"] == "scalearea"}]
        return [m.get(k, k[1]) for k in out]
    def set_marks(self, n, marks, old=None):
        """Write changed marks back. 'other' marks are moved or stretched from old box to new box."""
        with self.change("Edit markup"):
            out = []
            for i, a in enumerate(marks):
                if a["type"] in ("other", "picture"): self._stretch(n, a["xref"], old[i]["box"], a["box"], a.get("text")); out.append(a["xref"])
                else: self._drop(n, a["xref"]); out.append(self._write_mark(n, a))
            if any(a["type"] in LINKED for a in marks): m = self._tidy(n, False, {a["id"]: a for a in old or [] if a.get("id") and a["type"] in CLOUDS}, {a.get("id") for a in marks}); out = [m.get(x, x) for x in out]
            if any(a["type"] == "scalearea" for a in marks): m = self._rescale(n); out = [m.get(x, x) for x in out]
        return out
    def order_marks(self, n, xrefs, front):
        """Draw these over, or under, every other markup on the page."""
        with self.change("Bring to front" if front else "Send to back"):
            holder, refs = self._refs(self.doc[n]); L = re.findall(r"(\d+) 0 R", refs); mine = [v for v in L if int(v) in set(xrefs)]; rest = [v for v in L if int(v) not in set(xrefs)]; self._set_refs(self.doc[n], holder, "["+" ".join(v+" 0 R" for v in (rest+mine if front else mine+rest))+"]")
    def remove_marks(self, n, xrefs):
        """Take marks off. What belongs to a cloud goes with it."""
        M = self.marks(n); gone = {a["id"] for a in M if a["xref"] in xrefs and a["type"] in CLOUDS and a.get("id")}; xrefs = set(xrefs) | {a["xref"] for a in M if a.get("cloud") in gone}
        with self.change("Delete markup"):
            for x in xrefs: self._drop(n, x)
            if any(a["type"] == "ref" for a in M): self._tidy(n)
            if any(a["type"] == "scalearea" and a["xref"] in xrefs for a in M): self._rescale(n)

    # ------------------------------------------------------------ clouds, note numbers, the notes box and the scale box
    def _tidy(self, n, make=False, was=None, moved=()):
        """Point callouts at their clouds, keep note numbers close, and keep one line in the notes box for each number in use. -> {old xref: new xref}"""
        M = self.marks(n); new = {}
        for b in G.follow(M, was, moved): self._drop(n, b["xref"]); new[b["xref"]] = self._write_mark(n, b)
        used = sorted({a["text"] for a in M if a["type"] == "ref"}, key=int); box = next((a for a in M if a["type"] == "notes"), None)
        if box is None:
            if make and used: self._write_mark(n, self._new_notes(n, used))
            return new
        rows = [r for r in box["rows"] if r["n"] in used or r["t"].strip()]; rows += [{"n": u, "t": ""} for u in used if all(r["n"] != u for r in rows)]; rows.sort(key=lambda r: int(r["n"]))
        if rows != box["rows"]: self._drop(n, box["xref"]); new[box["xref"]] = self._write_mark(n, G.fit_notes({**box, "rows": rows}))
        return new
    def _new_notes(self, n, used):
        w, h = self.size(n); k = G.page_k(w, h); a = {"type": "notes", "title": "NOTES:", "rows": [{"n": u, "t": ""} for u in used], "size": 8*k, "k": k, "color": "#111111", "box": [0, 0, min(190*k, w*.6), 10], "author": self.author}
        G.fit_notes(a); a["box"][:2] = self._clear_spot(n, a["box"][2], max(a["box"][3], 60*k), k, True); return a
    def next_number(self, n): return str(min(99, max([int(a["text"]) for a in self.marks(n) if a["type"] == "ref"]+[int(r["n"]) for a in self.marks(n) if a["type"] == "notes" for r in a["rows"]], default=0)+1))
    def renumber(self, n, a, num):
        """Give a hexagon another number. Its explanation goes along when no other hexagon uses the old one."""
        with self.change("Change note number"):
            M = self.marks(n); box = next((m for m in M if m["type"] == "notes"), None); self._drop(n, a["xref"]); x = self._write_mark(n, {**a, "text": num})
            if box and not any(m["type"] == "ref" and m["text"] == a["text"] and m["xref"] != a["xref"] for m in M) and all(r["n"] != num for r in box["rows"]): self._drop(n, box["xref"]); self._write_mark(n, {**box, "rows": [{**r, "n": num} if r["n"] == a["text"] else r for r in box["rows"]]})
            m = self._tidy(n, True)
        return m.get(x, x)
    def _clear_spot(self, n, w, h, k, top):
        """The empty place nearest the top right corner, or the bottom right one. On a full sheet, the place that covers the least, words above all."""
        W, H = self.size(n); f = min(1, 420/max(W, H)); pm = self.doc[n].get_pixmap(matrix=fitz.Matrix(f, f), colorspace=fitz.csGRAY, alpha=False); pw, ph, st, S = pm.width, pm.height, pm.stride, pm.samples; paper = max(range(256), key=S.count); edge = 20*k
        ink = [[int(abs(v-paper) > 10) for v in S[y*st:y*st+pw]] for y in range(ph)]
        for b in [q[0] for q in self.words(n)]:
            for y in range(max(0, int(b[1]*f)), min(ph, math.ceil((b[1]+b[3])*f))): a, z = max(0, int(b[0]*f)), min(pw, math.ceil((b[0]+b[2])*f)); ink[y][a:z] = [12]*max(0, z-a)
        T = [[0]*(pw+1)]
        for row in ink:
            up, t, out = T[-1], 0, [0]
            for x, v in enumerate(row): t += v; out.append(up[x+1]+t)
            T.append(out)
        x1, y1 = W-w-edge, edge if top else H-h-edge; best = None; step = max(3, 4*k); pad = 3*k; full = w*h*f*f
        for i in range(int(W*.42/step)+1):
            for j in range(int(H*.42/step)+1):
                x, y = x1-i*step, y1+(j if top else -j)*step
                if x < 0 or y < 0 or y+h > H: break
                a, b, c, d = max(0, int((x-pad)*f)), max(0, int((y-pad)*f)), min(pw, math.ceil((x+w+pad)*f)), min(ph, math.ceil((y+h+pad)*f)); v = T[d][c]-T[b][c]-T[d][a]+T[b][a]; cost = (i*step/W+j*step/H)+(.45+v/full*6 if v else 0)
                if best is None or cost < best[0]: best = (cost, x, y)
        return [max(0, best[1] if best else x1), max(0, best[2] if best else y1)]
    def set_scale(self, sc, pages, box=True):
        """Set or clear the scale of pages. Lengths stay as drawn and show new sizes; ducts keep their real width, so they are drawn wider or narrower."""
        with self.change("Set scale"):
            for n in pages:
                if sc: self.scales[n] = sc
                else: self.scales.pop(n, None)
                self._rescale(n); B = [a for a in self.marks(n) if a["type"] == "scalebox" and not a.get("area")]
                for a in B: self._drop(n, a["xref"])
                if sc and (B or box): self._scale_box(n, sc, B[0] if B else None)
    def _scale_box(self, n, sc, old=None, area=None):
        """Draw a scale box again, or a new one where there is room."""
        w, h = self.size(n); k = G.page_k(w, h); p = G.scale_plan(sc, (w, h), k, old.get("zoom", 1) if old else .8 if area else 1); a = {"type": "scalebox", "k": k, "color": "#111111", **(old or {"author": self.author}), "scale": sc, "paper": [w, h]}
        if area: a["area"] = area["id"]; old or a.update(zoom=.8)
        if old:  # it stays where it was put; the corner nearest the page's own corner holds still
            x, y, ow, oh = a["box"]; a["box"] = list(a["box"]); G.set_size(a, p["w"], p["h"]); nw, nh = a["box"][2:]; a["box"][:2] = [max(0, x+ow-nw) if x+ow/2 > w/2 else x, max(0, y+oh-nh) if y+oh/2 > h/2 else y]
        elif area:  # just under the area, or else just inside it
            x, y, aw, ah = area["box"]; y1 = y+ah+4*k; a["box"] = [max(0, min(x, w-p["w"]-2)), y1 if y1+p["h"] < h-18*k else max(0, y+ah-p["h"]-4*k), p["w"], p["h"]]
        else: a["box"] = [*self._clear_spot(n, p["w"], p["h"], k, False), p["w"], p["h"]]
        self._write_mark(n, a)
    # parts of a sheet with a scale of their own
    def _is_area(self, x): return '"scalearea"' in self.doc.xref_get_key(x, "PMData")[1]
    def areas(self, n):
        if n not in self._known: self._known[n] = sorted((a for a in self.marks(n) if a["type"] == "scalearea"), key=lambda a: a["box"][2]*a["box"][3]) if any(self._is_area(x) for x, _, _ in self.doc[n].annot_xrefs()) else []
        return self._known[n]
    def area_at(self, n, p): return next((a for a in self.areas(n) if 0 <= p[0]-a["box"][0] <= a["box"][2] and 0 <= p[1]-a["box"][1] <= a["box"][3]), None)
    def scale_at(self, n, p=None):
        """The scale at a point of a page: that of the smallest area around it, or the page's own."""
        a = self.area_at(n, p) if p else None; return a["scale"] if a else self.scales.get(n)
    def scale_for(self, n, a): return self.scale_at(n, a["pts"][0] if a.get("pts") else (a["box"][0]+a["box"][2]/2, a["box"][1]+a["box"][3]/2) if a.get("box") else None)
    def _rescale(self, n):
        """After scales or areas changed: write again what now measures differently. -> {old xref: new xref}"""
        new = {}; A = {a["id"]: a for a in self.areas(n)}
        for a in self.marks(n):
            x = a["xref"]
            if G.scaled(a) and a.get("scale") != self.scale_for(n, a): self._drop(n, x); new[x] = self._write_mark(n, a)
            elif a["type"] == "scalebox" and a.get("area") and a["area"] not in A: self._drop(n, x)
            elif a["type"] == "scalebox" and a.get("area") and a["scale"] != A[a["area"]]["scale"]: self._drop(n, x); self._scale_box(n, A[a["area"]]["scale"], a, A[a["area"]])
        return new
    def add_area(self, n, box, sc, mark=True):
        k = G.page_k(*self.size(n)); a = {"type": "scalearea", "id": uuid.uuid4().hex[:12], "box": list(box), "scale": sc, "k": k, "color": "#7b2fbe", "author": self.author}
        with self.change("Add scale area"):
            x = self._write_mark(n, a); self._rescale(n)
            if mark: self._scale_box(n, sc, None, a)
        return x
    def set_area(self, n, a, sc): return self.set_marks(n, [{**a, "scale": sc}], [a])
    def _stretch(self, n, xref, old, new, text=None):
        page = self.doc[n]; M = self.M(page); o, w = (G.bbox([G.app(M, p) for p in G.corners(b)]) for b in (old, new)); sx, sy = (w[2]/o[2] if o[2] else 1), (w[3]/o[3] if o[3] else 1)
        for key in ("Rect", "L", "Vertices", "QuadPoints", "InkList", "CL"):
            t, v = self.doc.xref_get_key(xref, key)
            if t != "array": continue
            i = [0]
            def f(m):
                k = i[0] % 2; i[0] += 1; x = float(m[0]); return G.num((x-o[k])*(sy if k else sx)+w[k])
            self.doc.xref_set_key(xref, key, re.sub(r"-?\d*\.?\d+", f, v))
        self.doc.xref_set_key(xref, "PMData", "null")
        if text is not None:
            self.doc.xref_set_key(xref, "Contents", pdfstr(text))

    # ------------------------------------------------------------ text on the page
    @staticmethod
    def _tp(page):
        """The page's own text, without what markups and form fields say."""
        rot = page.rotation
        if rot: page.set_rotation(0)
        try: t = fitz.TextPage(page.get_displaylist(annots=False).get_textpage(fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES)); t.parent = page; return t
        finally:
            if rot: page.set_rotation(rot)
    def words(self, n):
        page = self.doc[n]; m = tup(page.rotation_matrix); out = []
        for w in self._tp(page).extractWORDS(): r = fitz.Rect(w[:4]); out.append((G.bbox([G.app(m, p) for p in ((r.x0, r.y0), (r.x1, r.y1))]), w[4], w[5], w[6]))
        return out
    def linework(self, n):
        """A copy of the page holding only its own drawing, and what identifies it. Markups are left out."""
        page = self.doc[n]; key = (n, len(self.doc), tuple(page.rect), page.rotation, tuple(self.doc.xref_get_key(x, "Length")[1] for x in page.get_contents())); return key
    def one_page(self, n):
        d = fitz.open(); d.insert_pdf(self.doc, from_page=n, to_page=n, annots=False, links=False, widgets=False); return d
    def find(self, text, n):
        page = self.doc[n]; m = tup(page.rotation_matrix); return [[G.app(m, p) for p in (q.ul, q.ur, q.lr, q.ll)] for q in page.search_for(text, quads=True)]

    def text_units(self, n):
        """Pieces of text that can be edited: a line, or a paragraph when its lines share one style."""
        page = self.doc[n]; R = tup(page.rotation_matrix); units = []
        for b in self._tp(page).extractRAWDICT()["blocks"]:
            open_ = []   # pieces that the next line may continue
            for l in b.get("lines", []):
                new = []
                for p in self._pieces(l):
                    g = next((g for g in reversed(open_) if self._joins(g, p)), None)
                    if g: g.append(p); open_ = [q for q in open_ if q is not g]
                    else: g = [p]; units.append(g)
                    new.append(g)
                open_ = new
        units = [self._unit(g, R) for g in units]
        return units
    @staticmethod
    def _pieces(l):
        """What a person would call one piece of text. Words that only happen to sit side by side, with a wide gap or in very different sizes, are kept apart."""
        d = l["dir"]; w = (-d[1], d[0]); C = [(s, c) for s in l["spans"] for c in s["chars"]]; along = lambda p: p[0]*d[0]+p[1]*d[1]; down = lambda p: p[0]*w[0]+p[1]*w[1]; end = lambda c: max(along((x, y)) for x in c["bbox"][::2] for y in c["bbox"][1::2]); parts = []; last = None
        for i, (s, c) in enumerate(C):
            if not c["c"].strip(): continue
            if last is not None:
                t, e = C[last]; lo, hi = sorted((s["size"], t["size"])); gap = along(c["origin"])-end(e); off = abs(down(c["origin"])-down(e["origin"])); lo = max(lo, .01); k = hi/lo
                if gap > 1.5*lo or k > 2.2 or k > 1.35 and gap > .5*lo or off > .55*hi: parts.append([i, i])
                else: parts[-1][1] = i
            else: parts.append([i, i])
            last = i
        out = []
        for i, j in parts:
            P = C[i:j+1]; runs = {}; look = lambda s: (s["font"], round(s["size"], 1), s["color"]); o = P[0][1]["origin"]
            for s, c in P:
                if c["c"].strip(): runs.setdefault(look(s), [s, 0])[1] += 1
            main = max(runs.values(), key=lambda r: r[1])[0]
            out.append({"text": "".join(c["c"] for _, c in P), "o": o, "len": max(end(c) for _, c in P if c["c"].strip())-along(o), "dir": d, "size": main["size"], "font": main["font"], "flags": main["flags"], "color": main["color"], "same": len(runs) == 1, "asc": main["ascender"], "desc": main["descender"]})
        return out
    @staticmethod
    def _down(d): return (-d[1], d[0])
    def _joins(self, g, l):
        a = g[-1]
        if not (a["same"] and l["same"] and a["font"] == l["font"] and abs(a["size"]-l["size"]) < .2 and a["color"] == l["color"] and dist2(a["dir"], l["dir"]) < 1e-3): return False
        d, w = a["dir"], self._down(a["dir"]); v = (l["o"][0]-a["o"][0], l["o"][1]-a["o"][1]); right = v[0]*d[0]+v[1]*d[1]; drop = v[0]*w[0]+v[1]*w[1]; s = a["size"]
        if not s*.9 < drop < s*1.9: return False
        if len(g) > 1:
            u = (a["o"][0]-g[-2]["o"][0], a["o"][1]-g[-2]["o"][1]); return abs(u[0]*w[0]+u[1]*w[1]-drop) < s*.15 and abs(right) < s*.6 and a["len"] > max(x["len"] for x in g)*.6
        return abs(right) < s*2.5 and a["len"] > s*14 and not re.match(r"\s*(?:\d+[.)]|[•\-–])\s", l["text"])
    def _unit(self, g, R):
        a = g[0]; d, w = a["dir"], self._down(a["dir"]); up = max(.75, min(1, a["asc"] or .9)); quads = []
        for l in g:
            s = l["size"]; o = l["o"]; tl = (o[0]-w[0]*s*up, o[1]-w[1]*s*up); tr = (tl[0]+d[0]*l["len"], tl[1]+d[1]*l["len"]); h = s*(up+.24); quads.append([tl, tr, (tr[0]+w[0]*h, tr[1]+w[1]*h), (tl[0]+w[0]*h, tl[1]+w[1]*h)])
        lead = (dist2(g[1]["o"], g[0]["o"]) if len(g) == 1 else abs((g[1]["o"][0]-a["o"][0])*w[0]+(g[1]["o"][1]-a["o"][1])*w[1])) if len(g) > 1 else a["size"]*1.2
        text = ""
        for l in g: text = text[:-1]+l["text"].lstrip() if text.endswith("-") and len(text) > 1 and text[-2].isalpha() and l["text"][:1].islower() else (text+" "+l["text"].strip() if text else l["text"])
        shown = G.mul(R, (d[0], d[1], w[0], w[1], 0, 0)); base = [[G.app(R, p) for p in q] for q in quads]
        return {"text": text, "lines": g, "quads": base, "mu": quads, "box": G.bbox([p for q in base for p in q]), "lead": lead, "width": max(l["len"] for l in g), "size": a["size"], "color": "#%06x" % (a["color"] & 0xffffff), "font": a["font"], "flags": a["flags"], "angle": round(math.degrees(math.atan2(shown[1], shown[0]))) % 360}

    def _erase(self, page, quads):
        """Take text out of the page itself. Pictures and lines are left alone."""
        d = page.parent; n = page.number; kept = d.xref_get_key(page.xref, "Annots"); hide = kept[0] in ("array", "xref")
        if hide: d.xref_set_key(page.xref, "Annots", "null"); page = d.reload_page(page)  # or markups that touch the words would go too
        for q in quads:
            f = lambda a, b, t: fitz.Point(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)
            page.add_redact_annot(fitz.Quad(f(q[0], q[3], .35), f(q[1], q[2], .35), f(q[0], q[3], .72), f(q[1], q[2], .72)), fill=False, cross_out=False)
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE, text=fitz.PDF_REDACT_TEXT_REMOVE)
        if hide: d.xref_set_key(page.xref, "Annots", kept[1]); d.reload_page(page)

    def replace_text(self, n, unit, text, size=None, color=None, bold=None, change=True, font=None, ital=None):
        """Remove the old words from the file and write the new ones in the same place, in the same style or a chosen one."""
        look = font
        def go():
            page = self.doc[n]; font, note = self.pick_font(page, unit["font"], unit["flags"], text, bold, look, ital); self._erase(page, unit["mu"]); page = self.doc[n]
            if not text.strip(): return note
            l0 = unit["lines"][0]; d, w = l0["dir"], self._down(l0["dir"]); s = size or unit["size"]; lead = unit["lead"]*(s/unit["size"]); lines = []
            for part in text.split("\n"):
                if len(unit["lines"]) == 1: lines.append(part); continue
                cur = ""
                for word in part.split(" "):
                    t = (cur+" "+word) if cur else word
                    if cur and font.text_length(t, s) > unit["width"]*1.01: lines.append(cur); cur = word
                    else: cur = t
                lines.append(cur)
            col = G.rgb(color or unit["color"]); ang = math.degrees(math.atan2(d[1], d[0]))
            for i, t in enumerate(lines):
                if not t.strip(): continue
                self._put(page, (l0["o"][0]+w[0]*lead*i, l0["o"][1]+w[1]*lead*i), t, font, s, col, ang)
            return note
        if not change: return go()
        with self.change("Edit text"): return go()

    @staticmethod
    def _put(page, at, text, font, size, color=(0, 0, 0), angle=0, stretch=1, hidden=False):
        """Write text whose baseline starts at a point in PyMuPDF page space; angle is clockwise."""
        q = fitz.Point(at)*~flat(page); d = page.parent; rot = page.rotation; crop = d.xref_get_key(page.xref, "CropBox"); mb = page.mediabox
        if rot: page.set_rotation(0)
        d.xref_set_key(page.xref, "CropBox", f"[{mb.x0} {mb.y0} {mb.x1} {mb.y1}]")
        try:
            tw = fitz.TextWriter(page.rect, color=color); p = fitz.Point(q.x-mb.x0, mb.y1-q.y); tw.append(p, text, font=font, fontsize=size)
            m = fitz.Matrix(stretch, 1)*fitz.Matrix(-angle); tw.write_text(page, morph=(p, m) if abs(angle) > .01 or abs(stretch-1) > .001 else None, render_mode=3 if hidden else 0)
            letters(page, font, text)
        finally:
            d.xref_set_key(page.xref, "CropBox", crop[1] if crop[0] == "array" else "null")
            if rot: page.set_rotation(rot)

    def pick_font(self, page, name, flags, text, bold=None, look=None, ital=None):
        """The file's own font when it has every letter needed, else the nearest match. -> (font, message)"""
        need = {ord(c) for c in text if c > " "}; plain = name.split("+")[-1]; b, i = style_of(plain, flags); b = b if bold is None else bold; i = i if ital is None else ital; look = look or fonts.known(plain) if (look or bold is not None or ital is not None) else None
        if look: return self.chosen(look, b, i, need, text)
        for f in page.get_fonts(full=True) if bold is None and ital is None else []:
            if f[3].split("+")[-1] in (plain, name) or f[3] == name:
                try:
                    buf = self.doc.extract_font(f[0])[3]
                    if buf:
                        font = fitz.Font(fontbuffer=buf)
                        if need and all(font.has_glyph(c) for c in need) and font.text_length("n", 100) > 5: return font, ""
                except Exception: pass
        low = plain.lower().replace(" ", ""); mine = fonts.known(plain); path = system_font(low, b, i) or fonts.path(mine, b, i)
        if path:
            try:
                font = fonts.cut(path, text)
                if all(font.has_glyph(c) for c in need): return font, "" if mine or re.sub(r"[^a-z]", "", low)[:5] in os.path.basename(path).lower() or "arial" in low or "helvet" in low else f"The font {plain} is not on this PC, so a close match was used."
            except Exception: pass
        fam = "cour" if flags & 8 or re.search("cour|mono|consol", low) else "tiro" if flags & 4 and not re.search("helv|arial|sans|gothic", low) or re.search("times|roman|serif|georgia|garamond", low) and "sans" not in low else "helv"
        code = {"helv": ("helv", "hebo", "heit", "hebi"), "tiro": ("tiro", "tibo", "tiit", "tibi"), "cour": ("cour", "cobo", "coit", "cobi")}[fam][b+2*i]; font = fitz.Font(code)
        if any(not font.has_glyph(c) for c in need): font = fitz.Font("cjk") if not b else font
        same = re.search("helv|arial|nimbus|times|cour", low); return font, "" if same else f"The font {plain} could not be reused, so a close match was used."

    def chosen(self, look, b, i, need, text):
        """A font picked from the list. -> (font, message)"""
        p = fonts.path(look, b, i); font = fonts.cut(p, text) if p else fitz.Font(("helv", "hebo", "heit", "hebi")[bool(b)+2*bool(i)])
        if any(not font.has_glyph(c) for c in need): return fitz.Font("cjk"), f"{look} does not have every letter you typed, so another font was used."
        return font, ""
    def replace_all(self, find, new, case=False, pages=None):
        count, rx = 0, re.compile(re.escape(find), 0 if case else re.I)
        with self.change("Replace text"):
            for n in pages or range(len(self)):
                hits = [u for u in self.text_units(n) if rx.search(u["text"])]
                for u in hits: count += len(rx.findall(u["text"])); self.replace_text(n, u, rx.sub(lambda m: new, u["text"]), change=False)
        if not count: self.past.pop(); 
        return count

    def add_text(self, n, at, text, size, color, font=None, bold=False, ital=False):
        """New words written into the page itself, not as a comment. They stay together as one thing."""
        with self.change("Add text"):
            page = self.doc[n]; page.wrap_contents(); need = {ord(c) for c in text if c > " "}; page = self.doc.reload_page(page); before = page.read_contents(); F, note = self.chosen(font or fonts.PLAIN, bold, ital, need, text)
            for i, line in enumerate(text.split("\n")):
                if line.strip(): self._put(page, self.to_mu(page, [(at[0], at[1]+size*(1+1.2*i))])[0], line, F, size, G.rgb(color), -page.rotation)
            page = self.doc.reload_page(page); after = page.read_contents()
            if after.startswith(before): x = self.doc.get_new_xref(); self.doc.update_object(x, "<<>>"); self.doc.update_stream(x, before+b"\n/PMobj BMC\n"+after[len(before):]+b"\nEMC\n", new=1); self.doc.xref_set_key(page.xref, "Contents", f"{x} 0 R")
        return note

    # ------------------------------------------------------------ things in the page: moving, stretching, deleting
    def layout(self, n): return objects.Layout(self, n)
    def carry(self, n, L, ops, zoom): return objects.picture(self, n, L, ops, zoom)
    def move_objects(self, n, L, ops, T, what="Move", **kw):
        with self.change(what): objects.change(self, n, L, ops, T, **kw)
    def lift(self, n, L, ops): return {"data": objects.alone(self, n, L, ops), "M": L.M, "box": L.box(ops), "size": L.size}
    def place_things(self, n, c, T):
        with self.change("Paste"): objects.place(self, n, c["data"], c["M"], T)
    def settle(self, n, xrefs):
        """Make markups part of the page: what they look like is drawn in the page, and they are gone from the list."""
        with self.change("Make part of the page"):
            order = [int(x) for x in re.findall(r"(\d+) 0 R", self._refs(self.doc[n])[1])]; done = 0
            for x in [x for x in order if x in set(xrefs)]:
                t, v = self.doc.xref_get_key(x, "AP/N")
                if t != "xref" or not self.doc.xref_is_stream(int(v.split()[0])): continue
                f = int(v.split()[0]); nums = lambda k, src: [float(q) for q in re.findall(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?", self.doc.xref_get_key(src, k)[1])]; b, m, r = nums("BBox", f), nums("Matrix", f), nums("Rect", x); m = tuple(m) if len(m) == 6 else G.ID
                if len(b) != 4 or len(r) != 4: continue
                q = G.bbox([G.app(m, p) for p in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))]); sx = abs(r[2]-r[0])/q[2] if q[2] > 1e-6 else 1; sy = abs(r[3]-r[1])/q[3] if q[3] > 1e-6 else 1
                self.doc.xref_set_key(f, "Subtype", "/Form"); self.doc.xref_set_key(f, "Type", "/XObject"); o = layers.of(self.doc, x); o and self.doc.xref_set_key(f, "OC", f"{o} 0 R"); objects.stamp(self, n, f, (sx, 0, 0, sy, min(r[0], r[2])-q[0]*sx, min(r[1], r[3])-q[1]*sy)); self._drop(n, x); done += 1
            return done
    def drop_link(self, n, xref):
        with self.change("Delete link"):
            p = self.doc[n]; l = next((l for l in p.get_links() if l["xref"] == xref), None); l and p.delete_link(l)
    def restyle(self, n, units, **kw):
        """Change the font, size or color of words in the page. -> message"""
        note = ""
        with self.change("Change text"):
            for u in units: note = self.replace_text(n, u, u["text"], change=False, **kw) or note
        return note

    def erase_box(self, n, quad):
        with self.change("Delete text"): self._erase(self.doc[n], [self.to_mu(self.doc[n], quad)])

    # ------------------------------------------------------------ pictures in the page
    def pictures(self, n):
        page = self.doc[n]; return [{"box": self.base_box(page, i["bbox"]), "xref": i["xref"], "rect": i["bbox"]} for i in page.get_image_info(xrefs=True) if i["xref"]]
    def delete_picture(self, n, xref):
        with self.change("Delete picture"): self.doc[n].delete_image(xref)
    def replace_picture(self, n, xref, path):
        with self.change("Replace picture"): self.doc[n].replace_image(xref, filename=path)

    # ------------------------------------------------------------ redaction
    def apply_redactions(self):
        total = 0
        with self.change("Apply redactions"):
            was = layers.state(self.doc); was and layers.show(self.doc, dict.fromkeys(was, True))   # what is on a hidden layer must go as well
            for n in range(len(self)):
                reds = [m for m in self.marks(n) if m["type"] == "redact"]
                if not reds: continue
                page = self.doc[n]; boxes = [G.bbox(q) for m in reds for q in m["quads"]]; hit = lambda b: any(b[0] < q[0]+q[2] and b[0]+b[2] > q[0] and b[1] < q[1]+q[3] and b[1]+b[3] > q[1] for q in boxes)
                for m in self.marks(n):
                    if m["type"] == "redact" or hit(G.bounds(m)): self._drop(n, m["xref"])
                for w in list(self.doc[n].widgets() or []):
                    if hit(self.base_box(self.doc[n], w.rect)): self.doc[n].delete_widget(w)
                page = self.doc[n]
                for m in reds:
                    for q in m["quads"]: p = self.to_mu(page, q); page.add_redact_annot(fitz.Quad(p[0], p[1], p[3], p[2]), fill=(0, 0, 0), cross_out=False); total += 1
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS, graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED, text=fitz.PDF_REDACT_TEXT_REMOVE)
            c = self.doc.pdf_catalog()
            for k in ("StructTreeRoot", "MarkInfo", "PieceInfo"): self.doc.xref_set_key(c, k, "null")
            was and layers.show(self.doc, was)
        return total
    def sanitize(self):
        with self.change("Remove hidden information"): self.doc.scrub(clean_pages=False, hidden_text=False, redactions=False, reset_fields=False, reset_responses=False, remove_links=False); self.doc.set_metadata({})

    # ------------------------------------------------------------ page dressing: headers, watermark, background
    def _dress(self, n, tag, ps, under=False, base=None):
        page = self.doc[n]; x, _ = self._form(ps, base or self.M(page)); name = f"{tag}{uuid.uuid4().hex[:6]}"; page.wrap_contents(); d = self.doc; t, v = d.xref_get_key(page.xref, "Resources"); holder, pre = page.xref, "Resources/"
        if t == "xref": holder, pre = int(v.split()[0]), ""
        elif t == "null":
            up = page.xref
            while True:
                q = d.xref_get_key(up, "Parent")
                if q[0] != "xref": break
                up = int(q[1].split()[0]); r = d.xref_get_key(up, "Resources")
                if r[0] != "null": d.xref_set_key(page.xref, "Resources", r[1]); break
            t, v = d.xref_get_key(page.xref, "Resources")
            if t == "xref": holder, pre = int(v.split()[0]), ""
        t, v = d.xref_get_key(holder, pre+"XObject")
        if t == "xref": d.xref_set_key(int(v.split()[0]), name, f"{x} 0 R")
        else: d.xref_set_key(holder, pre+f"XObject/{name}", f"{x} 0 R")
        c = d.get_new_xref(); d.update_object(c, "<<>>"); d.update_stream(c, f"q /{name} Do Q\n".encode(), new=1); L = page.get_contents(); L = [c]+L if under else L+[c]; d.xref_set_key(page.xref, "Contents", "["+" ".join(f"{i} 0 R" for i in L)+"]")
    def _undress(self, tag):
        found = False
        for n in range(len(self)):
            page = self.doc[n]; L = page.get_contents(); keep = [x for x in L if not (len(s := self.doc.xref_stream(x) or b"") < 60 and s.strip().startswith(b"q /"+tag.encode()))]
            if len(keep) != len(L): found = True; self.doc.xref_set_key(page.xref, "Contents", "["+" ".join(f"{i} 0 R" for i in keep)+"]")
        return found
    def undress(self, tag, what):
        with self.change("Remove "+what): found = self._undress(tag)
        if not found: self.past.pop()
        return found
    def header(self, o, pages=None):
        with self.change("Header and footer"):
            self._undress("PMhf"); pages = list(pages if pages is not None else range(len(self)))
            for j, n in enumerate(pages):
                w, h = self.size(n); k = min(3, max(1, min(w, h)/612)); s, m, ps = o["size"]*k, 24*k, []
                for key, ax, y in (("tl", 0, m+s*.3), ("tc", .5, m+s*.3), ("tr", 1, m+s*.3), ("bl", 0, h-m), ("bc", .5, h-m), ("br", 1, h-m)):
                    t = (o.get(key) or "").replace("{page}", str(n+1+o.get("first", 0))).replace("{pages}", str(o.get("total") or len(self))).replace("{date}", datetime.date.today().strftime("%m/%d/%Y")).replace("{file}", self.name).replace("{bates}", o.get("prefix", "")+str(o.get("start", 1)+j).zfill(o.get("digits", 6))+o.get("suffix", ""))
                    if t: ps.append({"text": t, "x": m+(w-2*m-G.text_w(t, s))*ax, "y": y, "size": s, "font": "sans", "color": o.get("color", "#1c1c1c")})
                if ps: self._dress(n, "PMhf", ps)
    def watermark(self, o, pages=None):
        with self.change("Watermark"):
            self._undress("PMwm")
            for n in pages if pages is not None else range(len(self)):
                w, h = self.size(n); ang = -math.atan2(h, w) if o.get("diagonal", True) else 0; s = min((math.hypot(w, h) if ang else w)*.7/G.text_w(o["text"], 1, "sansB"), h*.3); c, z = math.cos(ang), math.sin(ang)
                self._dress(n, "PMwm", [{"g": (c, z, -z, c, w/2, h/2), "items": [{"text": o["text"], "x": -G.text_w(o["text"], s, "sansB")/2, "y": s*.35, "size": s, "font": "sansB", "color": o["color"], "op": o["op"]}]}], under=o.get("under", False))
    def background(self, color, pages=None):
        with self.change("Background"):
            self._undress("PMbg")
            for n in pages if pages is not None else range(len(self)): w, h = self.size(n); self._dress(n, "PMbg", [{"d": G.poly(G.corners((-1, -1, w+2, h+2)), True), "fill": color}], under=True)

    def flatten(self, annots=True, widgets=True):
        with self.change("Flatten"): layers.bake(self.doc, annots, widgets)

    # ------------------------------------------------------------ form fields
    KINDS = {fitz.PDF_WIDGET_TYPE_TEXT: "text", fitz.PDF_WIDGET_TYPE_CHECKBOX: "check", fitz.PDF_WIDGET_TYPE_RADIOBUTTON: "radio", fitz.PDF_WIDGET_TYPE_COMBOBOX: "combo", fitz.PDF_WIDGET_TYPE_LISTBOX: "list", fitz.PDF_WIDGET_TYPE_BUTTON: "button", fitz.PDF_WIDGET_TYPE_SIGNATURE: "sign"}
    def fields(self, n):
        page = self.doc[n]; out = []
        for w in page.widgets() or []:
            on = None
            if w.field_type in (2, 5): on = self._on_state(w.xref)
            out.append({"xref": w.xref, "kind": self.KINDS.get(w.field_type, "other"), "name": w.field_name or "", "value": w.field_value, "label": w.field_label or "", "box": self.base_box(page, w.rect), "choices": [c[1] if isinstance(c, (list, tuple)) else c for c in (w.choice_values or [])], "multi": bool((w.field_flags or 0) & 4096) if w.field_type == 7 else False, "password": bool((w.field_flags or 0) & 8192) if w.field_type == 7 else False, "readonly": bool((w.field_flags or 0) & 1), "max": w.text_maxlen or 0, "size": w.text_fontsize or 0, "on": on, "state": self.doc.xref_get_key(w.xref, "AS")[1].lstrip("/"), "signed": bool(w.is_signed), "fmt": w.script_format or "", "calc": w.script_calc or "", "edit": bool((w.field_flags or 0) & (1 << 18))})
        return out
    def _on_state(self, xref):
        for k in re.findall(r"/([^\s/<>\[\]()]+)", self.doc.xref_get_key(xref, "AP/N")[1]):
            if k != "Off": return k
        return "Yes"
    def _widget(self, n, xref):  # one field by its number
        self._held = self.doc[n]  # a field stops working when its page is let go
        for w in self._held.widgets():
            if w.xref == xref: return w
    def _value(self, w, v):
        """Give a field a value and redraw it. PyMuPDF skips empty values, so clearing takes a second step."""
        w.field_value = v if v else " "; w.update()
        if not v:
            x = w.xref
            while self.doc.xref_get_key(x, "V")[0] == "null" and self.doc.xref_get_key(x, "Parent")[0] == "xref": x = int(self.doc.xref_get_key(x, "Parent")[1].split()[0])
            self.doc.xref_set_key(x, "V", "()")
    def set_field(self, n, xref, value):
        with self.change("Fill in field"):
            page = self.doc[n]; w = next(w for w in page.widgets() if w.xref == xref)
            if w.field_type in (2, 5): self._set_button(n, xref, value)
            else:
                value = self._format(w, value) if isinstance(value, str) else value; self._value(w, value); self._same_name(w.field_name, value, xref)
            self._calculate()
    def _set_button(self, n, xref, on):
        d = self.doc; par = d.xref_get_key(xref, "Parent"); group = int(par[1].split()[0]) if par[0] == "xref" and d.xref_get_key(xref, "T")[0] == "null" else None; state = self._on_state(xref) if on else "Off"
        kids = [int(x) for x in re.findall(r"(\d+) 0 R", d.xref_get_key(group, "Kids")[1])] if group else [xref]
        for k in kids: d.xref_set_key(k, "AS", "/"+(state if on and self._on_state(k) == state else "Off"))
        d.xref_set_key(group or xref, "V", "/"+state)
    def _same_name(self, name, value, skip):
        for p in self.doc:
            for w in p.widgets() or []:
                if w.xref != skip and w.field_name == name and w.field_type == 7: self._value(w, value)
    @staticmethod
    def _format(w, v):
        m = re.search(r"AFNumber_Format\(\s*(\d+)\s*,\s*(\d)\s*,\s*\d\s*,\s*\d\s*,\s*\"([^\"]*)\"\s*,\s*(true|false)", w.script_format or "")
        if not m or not v.strip(): return v
        try: x = float(re.sub(r"[^\d.\-]", "", v))
        except ValueError: return v
        s = f"{x:{',' if m[2] in '02' and m[2] == '0' else ''}.{int(m[1])}f}"; cur = m[3].encode().decode("unicode_escape"); return cur+s if m[4] == "true" else s+cur
    def _calculate(self):
        """Simple totals: sum, product, average, minimum and maximum of other fields."""
        ws = [w for p in self.doc for w in (p.widgets() or [])] if "AFSimple_Calculate" in self._scripts() else []; vals = {}
        num = lambda s: float(re.sub(r"[^\d.\-]", "", str(s or "")) or 0)
        for w in ws: vals.setdefault(w.field_name, w.field_value)
        for _ in range(2):
            for pno, xref, name, code in self._calc_list:
                m = re.search(r"AFSimple_Calculate\(\s*\"(\w+)\"\s*,\s*(?:new Array\s*)?\(?\[?(.*?)[\])]", code, re.S)
                if not m: continue
                names = [s for part in re.findall(r"\"([^\"]*)\"", m[2]) for s in part.split(",")]; names = [s.strip() for s in names]; v = []
                for s in names:
                    try: v.append(num(vals.get(s)))
                    except ValueError: v.append(0.)
                if not v: continue
                r = {"SUM": sum(v), "PRD": math.prod(v), "AVG": sum(v)/len(v), "MIN": min(v), "MAX": max(v)}.get(m[1].upper())
                if r is None: continue
                w = self._widget(pno, xref); s = f"{r:.6f}".rstrip("0").rstrip("."); s = self._format(w, s)
                if s != w.field_value: self._value(w, s); vals[name] = s
    def _scripts(self):
        self._calc_list = []
        for p in self.doc:
            for w in p.widgets() or []:
                if w.script_calc: self._calc_list.append((p.number, w.xref, w.field_name, w.script_calc))
        return " ".join(c[3] for c in self._calc_list)

    def field_names(self): return {w.field_name for p in self.doc for w in (p.widgets() or [])}
    def free_name(self, stem):
        names, i = self.field_names(), 1
        while f"{stem} {i}" in names: i += 1
        return f"{stem} {i}"
    def _add_field(self, n, o):
        """o: kind, box, name, choices, multi, value, total, label. Drawn like the fields in our own forms."""
        page = self.doc[n]; k = o["kind"]; r = self.mu_rect(page, o["box"])
        if k in ("radio", "sign"): return self._raw_field(n, o)
        w = fitz.Widget(); w.field_type = {"text": 7, "check": 2, "combo": 3, "list": 4, "button": 1, "date": 7}[k]; w.field_name = o["name"]; w.field_label = o.get("label") or o["name"]; w.rect = r; w.border_color = (.62, .7, .75); w.border_width = 1; w.fill_color = (1, 1, 1); w.text_color = (.07, .07, .07); w.text_font = "Helv"
        if k != "check": w.text_fontsize = min(11, max(6, o["box"][3]*.6)) if k != "list" and not o.get("multi") else 11
        if k in ("combo", "list"): w.choice_values = o.get("choices") or ["Option 1", "Option 2"]; w.field_value = o.get("value") or ""
        if k == "combo" and o.get("edit"): w.field_flags = 1 << 18
        if k == "text" and o.get("multi"): w.field_flags = 4096
        if k == "text": w.field_value = o.get("value") or ""
        if k == "button": w.button_caption = o.get("label") or o["name"]; w.fill_color = (.9, .92, .93); w.field_flags = 1 << 16
        if k == "date": w.script_format = 'AFDate_FormatEx("mm/dd/yyyy");'
        if k == "check": w.field_value = False
        if o.get("total"): w.script_calc = 'AFSimple_Calculate("SUM", new Array ('+", ".join(json.dumps(s) for s in o["total"])+"));"; w.script_format = 'AFNumber_Format(2, 0, 0, 0, "", true);'
        page.add_widget(w); x = [q.xref for q in self.doc[n].widgets()][-1]
        if page.rotation: self.doc.xref_set_key(x, "MK/R", str(page.rotation)); q = self._widget(n, x); q.update()
        if o.get("required"): self.doc.xref_set_key(x, "Ff", str((w.field_flags or 0) | 2))
        return x
    def _raw_field(self, n, o):
        d, page = self.doc, self.doc[n]; r = G.bbox([G.app(self.M(page), p) for p in G.corners(o["box"])]); rect = G.nums([r[0], r[1], r[0]+r[2], r[1]+r[3]]); cat = d.pdf_catalog()
        t, v = d.xref_get_key(cat, "AcroForm")
        if t == "null": af = d.get_new_xref(); d.update_object(af, "<</Fields[]/DA(/Helv 0 Tf 0 g)/DR<</Font<</Helv<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>"); d.xref_set_key(cat, "AcroForm", f"{af} 0 R")
        elif t == "xref": af = int(v.split()[0])
        else: af = d.get_new_xref(); d.update_object(af, v); d.xref_set_key(cat, "AcroForm", f"{af} 0 R")
        def add(key, holder, ref):
            t, v = d.xref_get_key(holder, key)
            if t == "xref": h = int(v.split()[0]); d.update_object(h, d.xref_object(h, compressed=True).rstrip()[:-1]+f" {ref} 0 R]")
            else: d.xref_set_key(holder, key, (v.rstrip()[:-1] if t == "array" else "[")+f" {ref} 0 R]")
        x = d.get_new_xref(); w, h = r[2], r[3]
        if o["kind"] == "sign":
            d.update_object(x, f"<</Type/Annot/Subtype/Widget/FT/Sig/T{pdfstr(o['name'])}/Rect[{rect}]/F 4/P {page.xref} 0 R/MK<<>>>>"); add("Fields", af, x)
        else:
            def ap(on):
                circ = " ".join("h" if c[0] == "Z" else G.nums(c[1:])+" "+{"M": "m", "C": "c"}[c[0]] for c in G.oval(.7, .7, w-1.4, h-1.4)); dot = " ".join("h" if c[0] == "Z" else G.nums(c[1:])+" "+{"M": "m", "C": "c"}[c[0]] for c in G.oval(w*.28, h*.28, w*.44, h*.44)) if on else ""
                a = d.get_new_xref(); d.update_object(a, f"<</Type/XObject/Subtype/Form/BBox[0 0 {G.nums((w, h))}]>>"); d.update_stream(a, f"1 g .5 .57 .61 RG 1 w {circ} B {'.07 g '+dot+' f' if on else ''}".encode(), new=1); return a
            group = next((g for g in re.findall(r"(\d+) 0 R", d.xref_get_key(af, "Fields")[1]) if d.xref_get_key(int(g), "T")[1] == o["name"] and d.xref_get_key(int(g), "FT")[1] == "/Btn"), None)
            if group is None: group = d.get_new_xref(); d.update_object(group, f"<</FT/Btn/Ff 49152/T{pdfstr(o['name'])}/V/Off/Kids[]>>"); add("Fields", af, group)
            group = int(group); i = len(re.findall(r"\d+ 0 R", d.xref_get_key(group, "Kids")[1]))+1; on = re.sub(r"[^A-Za-z0-9_-]", "_", o.get("value") or f"Choice{i}")
            d.update_object(x, f"<</Type/Annot/Subtype/Widget/Parent {group} 0 R/Rect[{rect}]/F 4/P {page.xref} 0 R/AS/Off/MK<</CA(l)>>/AP<</N<</{on} {ap(True)} 0 R/Off {ap(False)} 0 R>>>>>>"); add("Kids", group, x)
        holder, refs = self._refs(page); self._set_refs(page, holder, refs.rstrip()[:-1]+f" {x} 0 R]"); return x
    def add_field(self, n, o):
        with self.change("Add form field"): x = self._add_field(n, o)
        return x
    def change_field(self, n, xref, o):
        """Move, rename or restyle a field by making it again."""
        with self.change("Change form field"): self._drop_field(n, xref); return self._add_field(n, o)
    def _drop_field(self, n, xref):
        page = self.doc[n]; w = next((w for w in page.widgets() if w.xref == xref), None)
        if w is not None: page.delete_widget(w)
    def delete_field(self, n, xref):
        with self.change("Delete form field"): self._drop_field(n, xref)
    def move_field(self, n, xref, box):
        with self.change("Move form field"):
            page = self.doc[n]; r = G.bbox([G.app(self.M(page), p) for p in G.corners(box)]); self.doc.xref_set_key(xref, "Rect", f"[{G.nums((r[0], r[1], r[0]+r[2], r[1]+r[3]))}]")
            w = self._widget(n, xref)
            if w is not None and w.field_type in (3, 4, 7): w.update()
    def reset_form(self):
        with self.change("Clear form"):
            for p in self.doc:
                for w in list(p.widgets() or []):
                    if w.field_type in (2, 5): self._set_button(p.number, w.xref, False)
                    elif w.field_type in (3, 4, 7) and w.field_value: self._value(w, "")
    def form_values(self): 
        out = {}
        for p in self.doc:
            for w in p.widgets() or []:
                if w.field_type in (3, 4, 7): out[w.field_name] = w.field_value or ""
                elif w.field_type == 2: out[w.field_name] = "Yes" if self.doc.xref_get_key(w.xref, "AS")[1] not in ("/Off", "null") else "No"
                elif w.field_type == 5 and self.doc.xref_get_key(w.xref, "AS")[1] not in ("/Off", "null"): out[w.field_name] = self._on_state(w.xref)
                elif w.field_type == 5: out.setdefault(w.field_name, "")
        return out
    def fill_values(self, vals):
        n = 0
        with self.change("Import form data"):
            for p in self.doc:
                for w in list(p.widgets() or []):
                    if w.field_name not in vals: continue
                    v = str(vals[w.field_name] or ""); n += 1
                    if w.field_type == 2: self._set_button(p.number, w.xref, v.lower() in ("yes", "true", "1", "on", "x"))
                    elif w.field_type == 5:
                        if self._on_state(w.xref) == v: self._set_button(p.number, w.xref, True)
                    elif w.field_type in (3, 4, 7): self._value(w, v)
            self._calculate()
        return n
    def detect_fields(self, n):
        """Look for blank lines and empty boxes that people would write in. -> list of field dicts"""
        page = self.doc[n]; words = [w[0] for w in self.words(n)]; used = [f["box"] for f in self.fields(n)]; out = []; lines, boxes = [], []
        for dr in page.get_drawings():
            for it in dr["items"]:
                if it[0] == "l":
                    b = self.base_box(page, fitz.Rect(it[1], it[2]).normalize())
                    if b[3] < 1.5 and 36 < b[2] < 520: lines.append(b)
                elif it[0] in ("re", "qu"):
                    b = self.base_box(page, it[1] if it[0] == "re" else it[1].rect)
                    if b[3] < 2 and 36 < b[2] < 520: lines.append(b)
                    elif b[2] > 5 and b[3] > 5: boxes.append(b)
        over = lambda a, b: a[0] < b[0]+b[2] and a[0]+a[2] > b[0] and a[1] < b[1]+b[3] and a[1]+a[3] > b[1]
        def ok(b): return not any(over(b, w) for w in words) and not any(over(b, u) for u in used)
        def near(b, right=False):
            best, bd = "", 90
            for w in self.words(n):
                x, y, ww, h = w[0]; d = abs(x-(b[0]+b[2])) if right else abs(b[0]-(x+ww))
                if abs(y+h/2-b[1]-b[3]/2) < 9 and d < bd and (x > b[0] if right else x+ww <= b[0]+3): best, bd = " ".join(v[1] for v in self.words(n) if v[2:] == w[2:]), d
            return best.strip(" :_*").replace(".", "")[:40]
        for b in boxes:
            i = [b[0]+1.5, b[1]+1.5, b[2]-3, b[3]-3]
            if 6 <= b[2] <= 20 and abs(b[2]-b[3]) < 3 and ok(i): used.append(b); out.append({"kind": "check", "box": b, "name": near(b, True) or "Check"})
            elif 40 < b[2] < 560 and 13 < b[3] < 200 and ok(i) and not any(over(i, x) and x is not b and x[2]*x[3] < b[2]*b[3] for x in boxes): used.append(b); out.append({"kind": "text", "box": i, "name": near(b) or "Text", "multi": b[3] > 40})
        for l in lines:
            b = [l[0], l[1]-15, l[2], 14.5]
            if ok(b): used.append(b); out.append({"kind": "text", "box": b, "name": near(b) or "Text"})
        for w in page.get_text("words"):
            if re.fullmatch(r"_{5,}", w[4]): b = self.base_box(page, w[:4]); b = [b[0], b[1]-2, b[2], b[3]+1]; (not any(over(b, u) for u in used)) and (used.append(b), out.append({"kind": "text", "box": b, "name": near(b) or "Text"}))
        return out
    def add_fields(self, items):
        with self.change("Detect form fields"):
            for n, o in items:
                if o["name"] in self.field_names(): o["name"] = self.free_name(o["name"])
                self._add_field(n, o)

    # ------------------------------------------------------------ sheet numbers and names
    def sheet(self, n):
        """(number, name) of a page"""
        if not isinstance(self._known.get("sheets"), dict): self._known["sheets"] = {}
        k = self._known["sheets"]
        if n not in k: k[n] = sheets.get(self.doc, n)
        return k[n]
    def sheet_at(self, text):
        """The page with this sheet number, typed any way: M102, m-102."""
        s = sheets.same(text); return next((n for n in range(len(self)) if s and sheets.same(self.sheet(n)[0]) == s), None)
    def name_sheets(self, names, toc=False, link=False):
        """names: [(number, name)] for every page. Returns how many links were made."""
        c = 0
        with self.change("Name sheets"):
            sheets.settle(self.doc); sheets.forget(self.doc); [sheets.put(self.doc, n, no.strip(), name.strip()) for n, (no, name) in enumerate(names)]; sheets.label(self.doc)
            if toc: self.doc.set_toc([[1, " ".join(q for q in (no, name) if q) or f"Page {n+1}", n+1] for n, (no, name) in enumerate(names)])
            if link:
                sheets.unlink(self.doc); known = {}
                for n, (no, _) in enumerate(names): no and known.setdefault(sheets.same(no), n)
                for n in range(len(self)):
                    p = self.doc[n]; have = [self.base_box(p, l["from"]) for l in p.get_links()]; was = {q[0] for q in p.annot_xrefs()}
                    for b, to in sheets.refer(self.words(n), known, n):
                        if any(abs(b[0]-h[0]) < b[2]*.5 and abs(b[1]-h[1]) < b[3]*.5 for h in have): continue
                        p.insert_link({"kind": fitz.LINK_GOTO, "from": self.mu_rect(p, b), "page": to, "to": fitz.Point(0, 0)}); c += 1
                    for q in self.doc[n].annot_xrefs(): q[0] in was or self.doc.xref_set_key(q[0], "PMSheetLink", "true")
        return c

    # ------------------------------------------------------------ links, attachments, bookmarks, OCR layer, size
    def links(self, n):
        page = self.doc[n]; return [{**l, "box": self.base_box(page, l["from"]), "sheet": bool(l.get("xref")) and self.doc.xref_get_key(l["xref"], "PMSheetLink")[0] != "null"} for l in page.get_links()]
    def add_link(self, n, box, uri=None, page_to=None):
        with self.change("Add link"): p = self.doc[n]; p.insert_link({"kind": fitz.LINK_URI, "from": self.mu_rect(p, box), "uri": uri} if uri else {"kind": fitz.LINK_GOTO, "from": self.mu_rect(p, box), "page": page_to, "to": fitz.Point(0, 0)})
    def set_toc(self, toc, what="Edit bookmarks"):
        with self.change(what): self.doc.set_toc(toc)
    def add_ocr(self, pages):
        """pages: {n: {"turn": .., "words": [[x0, y0, x1, y1, word], ..]}} from the OCR worker. Adds an invisible, searchable text layer."""
        with self.change("Recognize text"):
            for n, o in pages.items():
                page = self.doc[n]; words, turn = o["words"], o["turn"]; r = page.rect*fitz.Matrix(turn); back = tup(~(fitz.Matrix(turn)*fitz.Matrix(1, 0, 0, 1, -r.x0, -r.y0))); page.wrap_contents(); font = fitz.Font("helv"); R = tup(page.derotation_matrix); rot = page.rotation
                for x0, y0, x1, y1, word in words:
                    word = "".join(c if font.has_glyph(ord(c)) else "?" for c in word); h = max(3, (y1-y0)*.95); base = font.text_length(word, h)
                    if base <= 0: continue
                    self._put(page, G.app(R, G.app(back, (x0, y1-(y1-y0)*.18))), word, font, h, angle=-rot-turn, stretch=(x1-x0)/base, hidden=True)
    def shrink(self, dpi=150, quality=70):
        before = len(self.data()); 
        with self.change("Reduce file size"):
            self.doc.rewrite_images(dpi_threshold=dpi+20, dpi_target=dpi, quality=quality)
            try: self.doc.subset_fonts()
            except Exception: pass
        data = self.data(garbage=4); return before, len(data)


def dist2(a, b): return math.hypot(a[0]-b[0], a[1]-b[1])


def write_file(path, data):
    """Write next to the target first, so a failed save never harms the file that is there."""
    d = os.path.dirname(os.path.abspath(path)); fd, tmp = tempfile.mkstemp(prefix=".pm-", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError): os.unlink(tmp)
        raise


FILES = {"arial": ("arial", "arialbd", "ariali", "arialbi"), "helvetica": ("arial", "arialbd", "ariali", "arialbi"), "calibri": ("calibri", "calibrib", "calibrii", "calibriz"), "timesnewroman": ("times", "timesbd", "timesi", "timesbi"), "times": ("times", "timesbd", "timesi", "timesbi"), "couriernew": ("cour", "courbd", "couri", "courbi"), "courier": ("cour", "courbd", "couri", "courbi"), "verdana": ("verdana", "verdanab", "verdanai", "verdanaz"), "tahoma": ("tahoma", "tahomabd", "tahoma", "tahomabd"), "segoeui": ("segoeui", "segoeuib", "segoeuii", "segoeuiz"), "georgia": ("georgia", "georgiab", "georgiai", "georgiaz"), "trebuchet": ("trebuc", "trebucbd", "trebucit", "trebucbi"), "consolas": ("consola", "consolab", "consolai", "consolaz"), "candara": ("candara", "candarab", "candarai", "candaraz"), "cambria": ("cambriab", "cambriab", "cambriai", "cambriaz"), "comicsans": ("comic", "comicbd", "comici", "comicz"), "aptos": ("aptos", "aptos-bold", "aptos-italic", "aptos-bold-italic"), "garamond": ("gara", "garabd", "garait", "garabd"), "centurygothic": ("gothic", "gothicb", "gothici", "gothicbi"), "arialnarrow": ("arialn", "arialnb", "arialni", "arialnbi")}


def style_of(plain, flags):
    low = plain.lower(); return bool(flags & 16) or bool(re.search("bold|black|heavy|semib|demi", low)), bool(flags & 2) or bool(re.search("ital|obli", low))


TWINS = {0x20: (0xa0,), 0x2d: (0xad, 0x2010, 0x2011), 0xb5: (0x3bc,), 0x3bc: (0xb5,), 0x3a9: (0x2126,), 0x2126: (0x3a9,), 0x394: (0x2206,), 0x2206: (0x394,), 0xb7: (0x2219, 0x387), 0x2022: (0x2219,), 0x2f: (0x2215, 0x2044), 0xaf: (0x2c9,), 0x7c: (0xa6,)}
def letters(page, font, text):
    """Fonts such as Arial use one shape for a space and a no-break space, or for a hyphen and a soft hyphen, and the file then
    names the wrong one: the words look right, but searching and copying miss them. Name the letters that were typed."""
    want = {font.has_glyph(ord(c)): ord(c) for c in set(text) if any(font.has_glyph(ord(c)) == font.has_glyph(t) != 0 for t in TWINS.get(ord(c), ()))}; d = page.parent
    if not want: return
    done = d.__dict__.setdefault("pm_named", set())
    for f in page.get_fonts():
        if f[2] != "Type0" or f[3].split("+")[-1].replace(" ", "") != font.name.replace(" ", ""): continue
        k, v = d.xref_get_key(f[0], "ToUnicode")
        if k != "xref": continue
        x = int(v.split()[0])
        if all((x, g, c) in done for g, c in want.items()): continue
        done.update((x, g, c) for g, c in want.items()); src = d.xref_stream(x).decode("latin-1"); m = {}
        for part in re.findall(r"beginbfrange(.*?)endbfrange", src, re.S):
            for lo, hi, u in re.findall(r"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>", part): m.update({g: u if g == int(lo, 16) else f"{int(u, 16)+g-int(lo, 16):0{len(u)}x}" for g in range(int(lo, 16), int(hi, 16)+1)})
        for part in re.findall(r"beginbfchar(.*?)endbfchar", src, re.S): m.update({int(g, 16): u for g, u in re.findall(r"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>", part)})
        fix = {g: f"{c:04x}" for g, c in want.items() if c < 0x10000 and g in m and m[g].lower() != f"{c:04x}"}
        if not fix: continue
        m.update(fix); L = [f"<{g:04x}> <{u}>" for g, u in sorted(m.items())]; body = "\n".join(f"{len(L[i:i+100])} beginbfchar\n"+"\n".join(L[i:i+100])+"\nendbfchar" for i in range(0, len(L), 100))
        d.update_stream(x, (re.split(r"\d+\s+beginbf(?:range|char)", src, maxsplit=1)[0]+body+"\nendcmap\nCMapName currentdict /CMap defineresource pop\nend end").encode("latin-1"))


def system_font(low, b, i):
    root = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"); low = re.sub(r"[^a-z]", "", low); best = max((k for k in FILES if low.startswith(k)), key=len, default=None)
    if not best: return None
    for d in (root, os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")):
        p = os.path.join(d, FILES[best][b+2*i]+".ttf")
        if os.path.exists(p): return p
    return None
