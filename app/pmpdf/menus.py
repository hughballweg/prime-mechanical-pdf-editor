"""The right-click menus: for things in the page, for markups and drawings, for selected words, for form fields and for the page."""
import copy, math, uuid
from urllib.parse import quote
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QColorDialog, QMenu
from . import geom as G, spell
from .engine import NAMES
from .icons import icon
from .look import rounded
from .sidebars import PALETTE

LOOK = ("color", "op", "width", "fill", "fop", "hatch", "bare", "round", "ends", "dash", "dim", "font", "size", "bold", "ital")
COLORS = dict(zip(PALETTE, ("Red", "Orange", "Yellow", "Green", "Teal", "Blue", "Navy", "Purple", "Pink", "Brown", "Black", "Gray", "Light gray", "White")))
FIXED = ("ref", "notes", "scalebox", "scalearea")          # one of a kind, or tied to something else
PLAIN = ("other",)+FIXED


class Menu(QMenu):
    def __init__(self, parent, title="", ic=None): super().__init__(title, parent); rounded(self); ic and self.setIcon(icon(ic))
    def add(self, ic, t, f, key="", on=True, tick=None):
        a = self.addAction(icon(ic) if isinstance(ic, str) else ic or QIcon(), t+("\t"+key if key else "")); a.setEnabled(bool(on)); a.triggered.connect(lambda _=0: f())
        if tick is not None: a.setCheckable(True); a.setChecked(bool(tick))
        return a
    def sub(self, ic, t): m = Menu(self, t, ic); self.addMenu(m); return m
    def line(self): self.actions() and not self.actions()[-1].isSeparator() and self.addSeparator()
    def find(self, *path):
        """The choice with this name. Used by the tests."""
        a = next((a for a in self.actions() if a.text().split("\t")[0] == path[0]), None); return a if a is None or len(path) == 1 else a.menu().find(*path[1:])
    def names(self): return [a.text().split("\t")[0] for a in self.actions() if not a.isSeparator()]


def dot(c): p = QPixmap(36, 36); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.setPen(QColor("#9aa3b2")); q.setBrush(QColor(c)); q.drawEllipse(4, 4, 28, 28); q.end(); p.setDevicePixelRatio(2); return QIcon(p)
def colors(m, win, ic, title, f, now=None):
    s = m.sub(ic, title)
    for c, t in COLORS.items(): s.add(dot(c), t, lambda c=c: f(c))
    def other():
        c = QColorDialog.getColor(QColor(now or "#111111"), win, "Choose a color")
        if c.isValid(): f(c.name())
    s.line(); s.add(None, "Other color", other); return s


# ---------------------------------------------------------------- lining things up
def shifts(B, how, W, H):
    """How far each box has to move. Several line up with each other, one alone lines up with the page."""
    x, y, w, h = G.bbox([c for b in B for c in G.corners(b)]) if len(B) > 1 else (0, 0, W, H)
    if how in ("across", "down"):
        k = 0 if how == "across" else 1; I = sorted(range(len(B)), key=lambda i: B[i][k]+B[i][k+2]/2); free = (w, h)[k]-sum(b[k+2] for b in B); at = (x, y)[k]; out = [None]*len(B); gap = free/max(1, len(B)-1)
        for i in I: d = at-B[i][k]; out[i] = (d, 0) if k == 0 else (0, d); at += B[i][k+2]+gap
        return out
    return [{"left": (x-b[0], 0), "center": (x+w/2-b[0]-b[2]/2, 0), "right": (x+w-b[0]-b[2], 0), "top": (0, y-b[1]), "middle": (0, y+h/2-b[1]-b[3]/2), "bottom": (0, y+h-b[1]-b[3]), "both": (x+w/2-b[0]-b[2]/2, y+h/2-b[1]-b[3]/2)}[how] for b in B]
def lineup(m, many, f, three=False):
    s = m.sub("front", "Align" if many else "Align to page")
    for t, k in (("Left", "left"), ("Center", "center"), ("Right", "right"), ("Top", "top"), ("Middle", "middle"), ("Bottom", "bottom")): s.add(None, t, lambda k=k: f(k)); k == "right" and s.line()
    if not many: s.line(); s.add(None, "Center of the page", lambda: f("both"))
    if many: d = m.sub("scroll", "Space evenly"); d.add(None, "Across", lambda: f("across"), on=three); d.add(None, "Up and down", lambda: f("down"), on=three)
def about(b, m): x, y = b[0]+b[2]/2, b[1]+b[3]/2; return G.mul((1, 0, 0, 1, x, y), G.mul(m, (1, 0, 0, 1, -x, -y)))
def turned(deg): t = math.radians(deg); return (math.cos(t), math.sin(t), -math.sin(t), math.cos(t), 0, 0)
def inches(t):
    try: return float(t.replace('"', "").replace("in", "").strip())*72
    except ValueError: return None
def place_form(win, b, W, H):
    """Position and size on the sheet, in inches of paper. -> new box"""
    n = lambda v: f"{v/72:.3f}".rstrip("0").rstrip("."); K = ("x", "y", "w", "h"); r = win.ask("Size and position", [("x", "From the left (inches)", "text", n(b[0])), ("y", "From the top (inches)", "text", n(b[1])), ("w", "Width (inches)", "text", n(b[2])), ("h", "Height (inches)", "text", n(b[3])), ("keep", "Keep the shape in proportion", "check", True)], "Apply", check=lambda r: "Type numbers, such as 2.5." if any(inches(r[k]) is None for k in K) or inches(r["w"]) <= 0 or inches(r["h"]) <= 0 else None)
    if not r: return None
    v = [b[i] if r[k] == n(b[i]) else inches(r[k]) for i, k in enumerate(K)]
    if r["keep"]:
        if v[2] != b[2] and v[3] == b[3]: v[3] = b[3]*v[2]/b[2]
        elif v[3] != b[3] and v[2] == b[2]: v[2] = b[2]*v[3]/b[3]
    return v


# ---------------------------------------------------------------- things printed in the page
def pieces(L, ops):
    """What is picked, as the separate things a person sees."""
    s = set(ops); left = [o for o in L.objects if set(o["ops"]) <= s]; out = []; seen = set()
    for o in left:
        if o["ops"][0] in seen: continue
        p = [i for i in (L._family(o) if o["kind"] == "path" else o["ops"]) if i in s and i not in seen]; seen |= set(p); p and out.append(p)
    return out
def things(m, win, h):
    v = win.view; n = v.ob["page"]; L = v.things(n); ops = v.ob["ops"]; b = v.ob["box"]; W, H = win.pdf.size(n); kinds = {q["kind"] for q in L.objects if set(q["ops"]) & set(ops)}; words = [L.units[i] for i in L.words(ops)]; u = v.unit_at(h); P = pieces(L, ops); mv = v.move_things
    if u: m.add("edit", "Edit these words", lambda: (v.take(n, []), v.edit_unit(n, u)))
    m.add("cut", "Cut", win.c_cut, "Ctrl+X"); m.add("copy", "Copy", win.c_copy, "Ctrl+C"); pastes(m, win, h)
    m.add("copy", "Duplicate", lambda: mv((1, 0, 0, 1, 14, 14), "Duplicate", copy=True)); m.add("trash", "Delete", v.delete_picked, "Del"); m.add("select", "Select all", win.c_all, "Ctrl+A"); m.line()
    if words:
        t = m.sub("text", "Text style"); st = lambda **k: v.restyle_things(**k); bold = all("bold" in q["font"].lower() or q["flags"] & 16 for q in words); it = all(q["flags"] & 2 for q in words); t.add(None, "Bold", lambda: st(bold=not bold), tick=bold); t.add(None, "Italic", lambda: st(ital=not it), tick=it); t.line(); z = t.sub("text", "Size"); now = words[0]["size"]
        t.add(None, "Larger", lambda: st(size=now*1.15)); t.add(None, "Smaller", lambda: st(size=now/1.15))
        for s in (6, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 30, 36, 48, 60, 72): z.add(None, f"{s} pt", lambda s=s: st(size=s), tick=abs(now-s) < .3)
        colors(m, win, "highlight", "Text color", lambda c: st(color=c), words[0]["color"]); m.add("copy", "Copy the words only", lambda: win.to_clip("\n".join(q["text"] for q in words)))
        m.add("find", "Find this in the PDF", lambda: win.look_for(words[0]["text"])); m.line()
    if kinds == {"image"} and len(P) == 1: m.add("save", "Save picture", win.save_picture); m.add("copy", "Copy picture", win.copy_picture); m.add("replace", "Replace picture", win.swap_picture); m.line()
    a = m.sub("front", "Arrange"); a.add("front", "Bring to front", lambda: mv((1, 0, 0, 1, 0, 0), "Bring to front", order=1)); a.add("behind", "Send to back", lambda: mv((1, 0, 0, 1, 0, 0), "Send to back", order=-1))
    r = m.sub("rotR", "Rotate"); turn = lambda d: mv(about(b, turned(d)), "Rotate"); r.add("rotR", "Right 90°", lambda: turn(90)); r.add("rotL", "Left 90°", lambda: turn(-90)); r.add(None, "Half turn", lambda: turn(180)); r.line(); r.add(None, "By an angle", lambda: (lambda q: q and turn(q["d"]))(win.ask("Rotate", [("d", "Degrees to the right", "int", 45, (-359, 359))], "Rotate")))
    f = m.sub("reverse", "Flip"); f.add(None, "Left to right", lambda: mv(about(b, (-1, 0, 0, 1, 0, 0)), "Flip")); f.add(None, "Top to bottom", lambda: mv(about(b, (1, 0, 0, -1, 0, 0)), "Flip"))
    def line(how): B = [L.box(p) for p in P]; D = shifts(B, how, W, H); mv({i: (1, 0, 0, 1, *d) for p, d in zip(P, D) for i in p}, "Align")
    lineup(m, len(P) > 1, line, len(P) > 2)
    def size():
        q = place_form(win, b, W, H)
        if q and q != b: sx, sy = q[2]/max(b[2], .01), q[3]/max(b[3], .01); mv((sx, 0, 0, sy, q[0]-b[0]*sx, q[1]-b[1]*sy), "Size and position")
    m.add("length", "Size and position", size); m.add("slant", "Slant", lambda: (lambda q: q and mv(about(b, (1, 0, -math.tan(math.radians(q["d"])), 1, 0, 0)), "Slant"))(win.ask("Slant", [("d", "Degrees", "int", 15, (-60, 60))], "Slant"))); m.line()
    m.add("note", "Add a note here", lambda: win.a_note(h)); m.add("link", "Make this a link", lambda: win.a_linkbox((n, b))); m.add("redact", "Mark for redaction", lambda: win.mark_box("redact", n, b))


# ---------------------------------------------------------------- markups and drawings
def look_of(a):
    k = a.get("k", 1); s = {q: a[q] for q in LOOK if q in a}
    if "width" in s: s["width"] /= max(1, k*.8)
    if "size" in s: s["size"] /= k
    return s
def wear(a, s):
    """Give a mark the look of another, as far as it applies to its kind."""
    from .sidebars import CLOSED, DASHED, STROKED
    t = a["type"]; k = a.get("k", 1); words = t in ("text", "callout"); can = {"width": t in STROKED, "fill": t in CLOSED, "fop": t in CLOSED, "hatch": t in CLOSED and not words, "bare": t in CLOSED and not words, "round": t == "rect", "ends": t in ("line", "polyline"), "dash": t in DASHED, "dim": bool(a.get("cad")) or t == "length", "font": words, "bold": words, "ital": words, "size": "size" in a}
    for q in LOOK:
        if q in ("color", "op") and q in s: a[q] = s[q]
        elif can.get(q):
            if q in s: a[q] = s[q]*(max(1, k*.8) if q == "width" else k if q == "size" else 1)
            elif q not in ("width", "size", "dim"): a.pop(q, None)
    return a
def marks(m, win, h, a):
    v = win.view; n = h[0]; t = a["type"]; ms = [q for q in v.marks(n) if q["xref"] in v.sel] or [a]; many = len(ms) > 1; own = [q for q in ms if q["type"] != "other"]; free = [q for q in own if q["type"] not in FIXED]; loose = [q for q in free if q["type"] != "picture"]; W, H = win.pdf.size(n); locked = all(q.get("lock") for q in own) and bool(own); name = NAMES.get(t, "markup").lower()
    if not many:
        if t in ("text", "callout"): m.add("edit", "Edit words", lambda: v.edit_mark(n, copy.deepcopy(a), False))
        if t in ("cloud", "polycloud"): m.add("callout", "Add callout", lambda: v.add_callout(n, a)); m.add("ref", "Add note number", lambda: v.add_ref(n, a))
        if t == "symbol": m.add("edit", "Size and words", lambda: win.a_size((n, a)))
        if t == "ref": m.add("edit", "Change number", lambda: v.edit_ref(n, copy.deepcopy(a))); m.add("notes", "Write note", lambda: v.write_note(n, a["text"]))
        if t == "notes": m.add("edit", "Edit title", lambda: v.edit_notes(n, a, None))
        if t in ("scalebox", "scalearea"): m.add("scale", "Change scale", lambda: win.a_rescale((n, a)))
        m.add("note", "Comment", lambda: win.comment(n, a)); m.line()
    m.add("cut", "Cut", win.c_cut, "Ctrl+X", on=loose); m.add("copy", "Copy", win.c_copy, "Ctrl+C", on=loose); pastes(m, win, h)
    m.add("copy", "Duplicate", win.marks_copy, on=loose); loose and not (t == "symbol" and not many) and m.add("symbols", "Save as a symbol", win.own_symbol); m.add("pages", "Copy to other pages", lambda: win.marks_to_pages(), on=loose); m.add("trash", "Delete", v.delete_picked, "Del", on=not locked); m.line()
    if own and t not in ("picture",):
        def one(k, val): win.set_opt(k, val)
        from .sidebars import CLOSED, DASHED, ENDS, HATCH, STROKED, STYLES
        if t in STROKED:
            L = m.sub("line", "Line"); colors(L, win, "highlight", "Color", lambda c: one("color", c), a.get("color")); f = L.sub("length", "Width"); now = a.get("width", 1)/max(1, a.get("k", 1)*.8); [f.add(None, f"{p:g} pt", lambda p=p: one("width", p), tick=abs(now-p) < .05) for p in (.5, .75, 1, 1.5, 2, 3, 4, 6, 8, 12)]
            if t in DASHED: f = L.sub("polyline", "Style"); [f.add(None, T, lambda x=x: one("dash", x), tick=a.get("dash") == x) for T, x in STYLES]
            if t in ("line", "polyline"): f = L.sub("arrow", "Ends"); [f.add(None, T, lambda x=x: one("ends", x), tick=a.get("ends") == x) for T, x in ENDS]
        else: L = m; colors(m, win, "highlight", "Color", lambda c: one("color", c), a.get("color"))
        if t not in FIXED: f = L.sub("snap", "Opacity"); [f.add(None, f"{p}%", lambda p=p: one("op", p), tick=abs(a.get("op", 1)*100-p) < 1) for p in (10, 25, 50, 75, 100)]
        if t in CLOSED:
            F = m.sub("fill", "Fill"); colors(F, win, "highlight", "Color", lambda c: one("fill", c), a.get("fill")); f = F.sub("snap", "Opacity"); f.setEnabled(bool(a.get("fill"))); [f.add(None, f"{p}%", lambda p=p: one("fop", p), tick=abs(a.get("fop", a.get("op", 1)*.35)*100-p) < 1) for p in (10, 20, 35, 50, 75, 100)]
            if t not in ("text", "callout"): f = F.sub("fill", "Pattern"); f.setEnabled(bool(a.get("fill"))); [f.add(None, T, lambda x=x: one("hatch", x), tick=a.get("hatch") == x) for T, x in HATCH]
            F.line(); F.add("close", "No fill", lambda: one("fill", False), on=a.get("fill"))
        if free and not many:
            s = m.sub("stamp", "Look"); s.add("copy", "Copy this look", lambda: (setattr(type(win), "look_kept", look_of(a)), win.say("Look copied. Right-click another drawing and choose Paste this look."))); s.add("clip", "Paste this look", lambda: win.wear_look(ms), on=win.look_kept); s.add("check", "Use this look for new ones", lambda: win.keep_look(a)); s.add("side", "All options", win.open_draw)
        elif free: m.add("clip", "Paste this look", lambda: win.wear_look(ms), on=win.look_kept)
        m.line()
    def move(f, what="Edit markup"):
        old = [q for q in ms if q["type"] != "other"]; new = copy.deepcopy(old); f(new); v.sel = win.pdf.set_marks(n, new, old); v.picked.emit()
    def line(how): B = [G.bounds(q) for q in own]; D = shifts(B, how, W, H); move(lambda new: [G.transform(q, (1, 0, 0, 1, *d)) for q, d in zip(new, D)])
    f = m.sub("layers", "Layer"); on = {q["layer"] for q in ms}; [f.add(None, k or "No layer", lambda k=k: win.to_layer(k), tick=on == {k}) for k in ("", *[k for k, *_ in win.pdf.layers()])]; f.line(); f.add("add", "New layer", lambda: win.to_layer(None))
    f = m.sub("front", "Arrange"); f.add("front", "Bring to front", win.marks_front); f.add("behind", "Send to back", win.marks_back)
    if own and not locked:
        if free:
            f = m.sub("rotR", "Rotate"); f.add("rotR", "Right 90°", lambda: win.flip("turn")); f.add("rotL", "Left 90°", lambda: win.flip("left")); f.add(None, "Half turn", lambda: win.flip("half"))
            if any("pts" in q or q["type"] in ("rect", "ellipse", "pen", "cloud") for q in free): f = m.sub("reverse", "Flip"); f.add(None, "Left to right", lambda: win.flip("h")); f.add(None, "Top to bottom", lambda: win.flip("v"))
        lineup(m, len(own) > 1, line, len(own) > 2)
        if len(own) > 1 and all("box" in q for q in own):
            f = m.sub("one", "Same size"); same = lambda w, hh: move(lambda new: [q.update(box=[*q["box"][:2], a["box"][2] if w else q["box"][2], a["box"][3] if hh else q["box"][3]]) for q in new if q["type"] not in FIXED]); f.add(None, "Width", lambda: same(1, 0)); f.add(None, "Height", lambda: same(0, 1)); f.add(None, "Width and height", lambda: same(1, 1))
        if not many and "box" in a and t not in FIXED:
            def size():
                q = place_form(win, a["box"], W, H)
                if q and q != a["box"]: move(lambda new: new[0].update(box=q))
            m.add("length", "Size and position", size)
    if not many and (a.get("cad") or t == "length"):
        m.add("length", "Exact size", lambda: win.a_size((n, a)))
        if t not in ("length", "arc", "angle"): m.add("offset", "Offset", win.c_offset)
    m.line(); alike = [q["xref"] for q in v.marks(n) if q["type"] == t]
    m.add("select", "Select all of this kind", lambda: v.pick(alike, n), on=len(alike) > len(ms)); m.add("select", "Select all on this page", lambda: v.pick([q["xref"] for q in v.marks(n)], n), "Ctrl+A")
    if own: m.add("lock", "Locked in place", lambda: win.lock_marks(not locked), tick=locked)
    m.add("one", "Make it part of the page", lambda: win.settle_marks())


# ---------------------------------------------------------------- words, links, fields and the page itself
def pastes(m, win, h):
    any_ = bool(win.cfg.get("clip") or win.obclip); m.add("clip", "Paste here", lambda: win.paste_any(h[0], h[1], h[2]), "Ctrl+V", on=any_); m.add("clip", "Paste in the same place", lambda: win.paste_any(h[0], same=True), on=any_)
def selected(m, win, h):
    v = win.view; n = h[0]; t = v.sel_text().replace("\n", " ").strip(); short = t if len(t) < 26 else t[:24]+"..."; m.add("copy", "Copy text", win.c_copy, "Ctrl+C"); quads = lambda k: (v.add_quads(k, v.sel_quads()), setattr(v, "textsel", []))
    for k in ("highlight", "underline", "strike", "squiggly", "redact"): m.add(k, NAMES[k] if k != "redact" else "Mark for redaction", lambda k=k: quads(k))
    c = m.sub("highlight", "Highlight in a color")
    for x in ("#ffd60a", "#1b8a3a", "#12a5a5", "#1565c0", "#d81b72", "#f08c00"): c.add(dot(x), COLORS[x], lambda x=x: win.highlight_in(x))
    m.line(); m.add("find", f"Find \u201c{short}\u201d in this PDF".replace("&", "&&"), lambda: win.look_for(t)); m.add("mail", "Search the web for this", lambda: QDesktopServices.openUrl(QUrl("https://www.google.com/search?q="+quote(t[:300])))); m.add("bookmark", "Bookmark this", win.c_addmark, "Ctrl+B")
    def link(): Q = v.sel_quads().get(n); Q and win.a_linkbox((n, G.bbox([p for q in Q for p in q])))
    m.add("link", "Make this a link", link)
def linked(m, win, h, l):
    n = h[0]; m.add("link", "Open link", lambda: win.asked("link", l)); l.get("uri") and m.add("copy", "Copy web address", lambda: win.to_clip(l["uri"])); m.add("edit", "Change link", lambda: win.change_link(n, l)); m.add("trash", "Delete link", lambda: win.pdf.drop_link(n, l["xref"]))
def field(m, win, h, f):
    v = win.view; n = h[0]; m.add("edit", "Change this field", lambda: win.a_fieldprops((n, f)))
    if f["kind"] != "sign" and f.get("value") not in (None, "", False) and f["kind"] in ("text", "combo", "list", "date"): m.add("reset", "Clear this field", lambda: win.pdf.set_field(n, f["xref"], ""))
    if v.tool != "fields": m.add("fields", "Move or resize fields", lambda: (win.run("t:fields"), setattr(v, "fsel", (n, f["xref"])), v.viewport().update()))
    m.add("trash", "Delete field", lambda: (setattr(v, "fsel", None), win.pdf.delete_field(n, f["xref"])))
def page(m, win, h):
    v = win.view; n = h[0]; u = v.unit_at(h); spot = lambda t: (win.run("t:"+t), None)
    if u: m.add("edit", "Edit these words", lambda: v.edit_unit(n, u))
    if v.tool != "object": m.add("object", "Move or change what's here", lambda: (win.run("t:object"), v.take(n, v.things(n).at(h[1:], 4/v.z)), v.ob or win.say("There is nothing to pick up in this spot.")))
    m.line(); pastes(m, win, h); m.add("select", "Select all", win.c_all, "Ctrl+A"); m.line()
    a = m.sub("callout", "Add here"); a.add("note", "Note", lambda: win.a_note(h)); a.add("text", "Words on the page", lambda: (win.run("t:addtext"), v.type_new(n, (h[1], h[2])))); a.add("textbox", "Text box", lambda: spot("text")); a.add("callout", "Callout", lambda: spot("callout")); a.add("cloud", "Cloud", lambda: spot("cloud")); a.add("image", "Picture", win.c_addpic); a.add("bookmark", "Bookmark", lambda: (setattr(v, "cur", n), win.c_addmark())); a.add("link", "Link", lambda: spot("linkbox"))
    z = m.sub("zoom", "Zoom"); z.add("fit", "Whole page", lambda: win.run("fit:page"), "Ctrl+0"); z.add("width", "Full width", lambda: win.run("fit:width"), "Ctrl+2"); z.add("one", "Actual size", lambda: win.run("actual"), "Ctrl+1"); z.line(); [z.add(None, f"{p}%", lambda p=p: v.set_zoom(p/100)) for p in (50, 100, 200, 400)]; z.add("zoom", "Drag a zoom box", lambda: spot("zoombox"))
    p = m.sub("pages", "This page"); p.add("rotL", "Rotate left", lambda: win.pdf.rotate([n], -90)); p.add("rotR", "Rotate right", lambda: win.pdf.rotate([n], 90)); p.add("copy", "Duplicate", lambda: win.pdf.duplicate([n])); p.add("crop", "Crop", lambda: spot("crop")); go = lambda c: (setattr(v, "cur", n), win.run(c)); p.add("new", "Add a blank page", lambda: go("insblank")); p.add("extract", "Extract", lambda: go("extract")); p.add("trash", "Delete", lambda: go("delpages"))
    m.add("scale", "Set scale", lambda: win.a_rescale(n)); m.add("snap", "Copy part as a picture", lambda: spot("snap")); m.add("print", "Print", lambda: win.run("print"), "Ctrl+P"); m.add("one", "Document details", lambda: win.run("props"), "Ctrl+D")


def build(win, h):
    """The menu for a right click at h = (page, x, y)."""
    v = win.view; n = h[0]; m = Menu(win); a = v.mark_at(h); f = v.field_at(h)
    if a and v.tool != "fields": v.ob = None; marks(m, win, h, a); return m
    if f and v.tool in ("fields", "select", "object", "hand"): field(m, win, h, f); return m
    if v.tool == "object":
        b = v.ob["box"] if v.ob and v.ob["page"] == n else None
        if not (b and b[0] <= h[1] <= b[0]+b[2] and b[1] <= h[2] <= b[1]+b[3]): v.take(n, v.things(n).at(h[1:], 4/v.z))
        if v.ob: things(m, win, h); return m
    i = v.word_at(h); bad = next((b for b in v.misspelled(n) if b[2] == i), None) if i is not None and spell.S.on else None
    if bad: spell.choices(m, bad[1], lambda t: v.fix_word(n, i, bad[1], t)); m.aboutToHide.connect(lambda: QTimer.singleShot(50, lambda: (v.caches.pop(("sp", n), None), v.viewport().update())))
    l = v.link_at(h)
    if l: linked(m, win, h, l); m.line()
    if v.textsel: selected(m, win, h); m.line()
    page(m, win, h); return m
