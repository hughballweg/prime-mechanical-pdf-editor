"""The page view: drawing pages, picking and moving things, the drawing tools, typing into fields and into page text."""
import copy, math, re, time, uuid
import fitz
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QPainter, QPen, QPixmap, QPolygonF, QWheelEvent
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QComboBox, QLineEdit, QListWidget, QPlainTextEdit, QToolTip
from . import fonts, geom as G, snap, spell, theme
from .glide import Glide
from .engine import style_of

GAP, PADV, TILE, UNIT = 18, 24, 512, 96/72
TOP, BOTTOM = 62, 78  # room for the bars that float over the page
CLOUDY = ("cloud", "cloudcall", "cloudref")
WORDY = ("text", "addtext", "callout", "edit")   # with these, a click on a text box changes its words
DRAG = {"scalearea", "rect", "ellipse", "cloud", "cloudcall", "cloudref", "text", "callout", "line", "arrow", "pen", "redact", "crop", "linkbox", "snap", "zoombox", "check", "cross", "dot", "eraser", "addtext"} | {f"f:{k}" for k in ("text", "check", "radio", "combo", "list", "button", "date", "sign")}
CLICKS = {"polyline", "polygon", "polycloud", "perimeter", "area", "count"}
# tools that draw to scale: what they make, and how many points they take (0 = as many as you like)
CAD = {"length": ("length", 2), "cad:line": ("line", 2), "cad:poly": ("polyline", 0), "cad:rect": ("rect", 2), "cad:circle": ("ellipse", 2), "cad:arc": ("arc", 3), "cad:duct": ("duct", 0), "cad:angle": ("angle", 3)}
TEXTY = {"highlight", "underline", "strike", "squiggly"}
SEL, TINT = theme.live("accent"), QColor(214, 232, 248)


class Editor(QPlainTextEdit):
    """Text typed straight onto the page."""
    def __init__(self, view, done, live=None):
        super().__init__(view.viewport()); self.done, self.live, self.over = done, live, False; self.setFrameShape(QPlainTextEdit.NoFrame); self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.document().setDocumentMargin(0)
    def finish(self, keep=True):
        if self.over: return
        self.over = True; t = self.toPlainText(); self.hide(); self.deleteLater(); self.done(t if keep else None)
    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape: self.finish()   # done typing; Ctrl+Z takes it back
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and (e.modifiers() & Qt.ControlModifier or getattr(self, "one", False) and not e.modifiers() & Qt.ShiftModifier): self.finish()
        elif e.key() == Qt.Key_Tab and getattr(self, "next", None): go = self.next; self.finish(); QTimer.singleShot(0, go)
        else: super().keyPressEvent(e)
    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason): QTimer.singleShot(0, self.finish)


class View(QAbstractScrollArea):
    page_changed = Signal(int); zoom_changed = Signal(); picked = Signal(); tool_done = Signal(); asked = Signal(str, object); note = Signal(str)

    def __init__(self, pdf, app):
        super().__init__(); self.pdf, self.app = pdf, app; self.z, self.fit, self.mode = 1.0, "page", "scroll"; self.cur = 0; self.tool, self.prev_tool = "select", "select"; self.rects, self.dl, self.tiles, self.queue = [], {}, {}, []; self.sel, self.sel_page = [], 0; self.fsel = None; self.ob = None; self.keep_ob = False; self.textsel = []; self.hits, self.hit = [], -1; self.drag = None; self.pts = []; self.mouse = QPointF(); self.editor = None; self.fedit = None; self.caches = {}; self.hover = None; self.imgs = {}; self.shape_rev = None; self.calib = False; self.cp, self.cp_page, self.typed, self.cdown, self.spot, self.geo, self.asked_scale = [], 0, "", None, None, {}, False
        self.setFrameShape(QAbstractScrollArea.NoFrame); self.viewport().setMouseTracking(True); self.setFocusPolicy(Qt.StrongFocus); self.setAcceptDrops(True); self.viewport().setAcceptDrops(False); self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self._work); self.verticalScrollBar().setSingleStep(40); self.horizontalScrollBar().setSingleStep(40); self.heavy = 0; self.glide = Glide(self, self.turn_page, lambda: app.cfg.get("wheel_click", "roll") == "roll", lambda: app.cfg.get("wheel", 1)); self.layout_pages()

    # ------------------------------------------------------------ layout
    def dpr(self): return self.devicePixelRatioF()
    def layout_pages(self, keep=None):
        n = len(self.pdf); self.cur = min(self.cur, n-1); sizes = [self.pdf.size(i) for i in range(n)]; vw, vh = max(50, self.viewport().width()), max(50, self.viewport().height()); two = "two" in self.mode; one = "scroll" not in self.mode
        if self.fit:
            a = self.cur-self.cur % 2 if two else self.cur; g = range(a, min(n, a+2)) if two else [self.cur]; w = sum(sizes[i][0] for i in g); h = max(sizes[i][1] for i in g); zw = (vw-2*PADV-(GAP if two else 0))/w/UNIT; self.z = max(.05, min(16, zw if self.fit == "width" else min(zw, (vh-TOP-BOTTOM)/h/UNIT))); self.zoom_changed.emit()
        s = self.z*UNIT; self.rects = [None]*n; y = TOP; W = 0; rows = [[i for i in (j, j+1) if i < n] for j in range(0, n, 2)] if two else [[i] for i in range(n)]
        if one: rows = [r for r in rows if self.cur in r]
        for r in rows:
            W = max(W, sum(sizes[i][0]*s for i in r)+GAP*(len(r)-1))
        W = max(W+2*PADV, vw); lead = lambda r: max(0, (vh-TOP-BOTTOM-max(sizes[i][1]*s for i in r))/2) if self.fit == "page" and r else 0  # room above the first page and below the last, so they can sit in the middle
        y += lead(rows[0]); tail = lead(rows[-1])
        for r in rows:
            rw = sum(sizes[i][0]*s for i in r)+GAP*(len(r)-1); x = (W-rw)/2; rh = max(sizes[i][1]*s for i in r)
            for i in r: self.rects[i] = QRectF(round(x), round(y+(rh-sizes[i][1]*s)/2), sizes[i][0]*s, sizes[i][1]*s); x += sizes[i][0]*s+GAP
            y += rh+GAP
        H = y-GAP+BOTTOM+tail; self.oy = max(0, (vh-H)/2); self.shape_rev = [n]+sizes
        self.horizontalScrollBar().setPageStep(vw); self.verticalScrollBar().setPageStep(vh); self.horizontalScrollBar().setRange(0, max(0, int(W-vw))); self.verticalScrollBar().setRange(0, max(0, int(H-vh))); self.place_editors(); self.viewport().update()
    def off(self): return QPointF(-self.horizontalScrollBar().value(), self.oy-self.verticalScrollBar().value())
    def rect(self, i): r = self.rects[i]; return r.translated(self.off()) if r else None
    def shown(self): v = QRectF(self.viewport().rect()); return [i for i in range(len(self.rects)) if self.rects[i] and self.rect(i).intersects(v)]
    def at(self, p, clamp=None):
        """viewport point -> (page, x, y in base space)"""
        s = self.z*UNIT
        if clamp is not None and self.rects[clamp]: r = self.rect(clamp); return clamp, min(max(0, (p.x()-r.x())/s), r.width()/s), min(max(0, (p.y()-r.y())/s), r.height()/s)
        for i in self.shown():
            r = self.rect(i)
            if r.contains(QPointF(p)): return i, (p.x()-r.x())/s, (p.y()-r.y())/s
        return None
    def to_view(self, n, b): r = self.rect(n); s = self.z*UNIT; return QRectF(r.x()+b[0]*s, r.y()+b[1]*s, b[2]*s, b[3]*s)
    def resizeEvent(self, e):
        a = self.anchor() if self.fit else None; self.layout_pages(); a and (self.go(self.cur, emit=False) if self.fit == "page" else self.go(*a, emit=False))
    def scrollContentsBy(self, dx, dy):
        self.place_editors(); self.viewport().update()
        if "scroll" in self.mode and self.rects:
            c = (TOP+self.viewport().height()-BOTTOM)/2 if self.fit == "page" else self.viewport().height()*.4; best = min((i for i in range(len(self.rects)) if self.rects[i]), key=lambda i: 0 if self.rect(i).top() <= c <= self.rect(i).bottom() else min(abs(self.rect(i).top()-c), abs(self.rect(i).bottom()-c)), default=0)
            if best != self.cur: self.cur = best; self.page_changed.emit(best)
    def anchor(self):
        r = self.rect(self.cur) if self.rects and self.cur < len(self.rects) else None; return (self.cur, -r.y()/max(1, r.height())) if r else (self.cur, 0)
    def go(self, n, frac=None, emit=True):
        n = max(0, min(len(self.pdf)-1, n)); ch = n != self.cur; self.cur = n
        if "scroll" not in self.mode and ch or self.rects[n] is None: self.layout_pages()
        mid = max(0, (self.viewport().height()-TOP-BOTTOM-self.rects[n].height())/2) if self.fit == "page" else 0; self.verticalScrollBar().setValue(round(self.rects[n].y()-TOP-mid) if frac is None else int( self.rects[n].y()+frac*self.rects[n].height())); r = self.rect(n); vw = self.viewport().width(); (self.fit or r.width() <= vw or r.right() < vw*.25 or r.left() > vw*.75) and self.horizontalScrollBar().setValue(round((self.rects[n].center().x() if not self.fit or "two" not in self.mode else (self.horizontalScrollBar().maximum()+vw)/2)-vw/2)); self.cur = n
        if emit: self.page_changed.emit(n)
        self.viewport().update()
    def show_box(self, n, b):
        self.go(n, emit=True); r = self.rects[n]; s = self.z*UNIT; self.verticalScrollBar().setValue(int(r.y()+(b[1]+b[3]/2)*s-self.viewport().height()/2)); self.horizontalScrollBar().setValue(int(r.x()+(b[0]+b[2]/2)*s-self.viewport().width()/2)); self.cur = n; self.page_changed.emit(n)
    def set_zoom(self, z, at=None):
        at = at or QPointF(self.viewport().rect().center()); h = self.at(at) or self.at(at, self.cur); self.fit = None; self.z = max(.05, min(32, z)); self.layout_pages(); r = self.rects[h[0]]; s = self.z*UNIT
        self.horizontalScrollBar().setValue(int(r.x()+h[1]*s-at.x())); self.verticalScrollBar().setValue(int(r.y()+self.oy+h[2]*s-at.y())); self.zoom_changed.emit()
    def set_fit(self, f): self.fit = f; c = self.cur; self.layout_pages(); self.go(c)
    def set_mode(self, m): self.mode = m; c = self.cur; self.layout_pages(); self.go(c)

    # ------------------------------------------------------------ drawing pages
    def refresh(self):
        """The document changed."""
        self.dl.clear(); self.caches.clear(); self.hover = None; self.sel = [x for x in self.sel if any(m["xref"] == x for m in self.marks(self.sel_page))] if self.sel and self.sel_page < len(self.pdf) else self.sel; self.ob = self.ob if self.keep_ob else None; sizes = [len(self.pdf)]+[self.pdf.size(i) for i in range(len(self.pdf))]
        if sizes != self.shape_rev: self.tiles.clear(); self.sel = []; self.fsel = None; self.textsel = []; a = self.anchor(); self.layout_pages(); self.go(min(a[0], len(self.pdf)-1), a[1])
        self.viewport().update()
    def list(self, n):
        if n not in self.dl:
            if len(self.dl) > 24: self.dl.pop(next(iter(self.dl)))
            self.dl[n] = self.pdf.doc[n].get_displaylist()
        return self.dl[n]
    def cache(self, kind, n, make):
        k = (kind, n)
        if k not in self.caches: self.caches[k] = make(n)
        return self.caches[k]
    def words(self, n): return self.cache("w", n, self.pdf.words)
    def marks(self, n): return self.cache("m", n, lambda n: [m for m in self.pdf.marks(n) if not m["hidden"]])   # what is on a layer that is off can't be picked
    def fields(self, n): return self.cache("f", n, self.pdf.fields)
    def units(self, n): return self.cache("u", n, self.pdf.text_units)
    def little(self):
        """A small picture of the current page."""
        try: p = self.pdf.page(self.cur) if hasattr(self.pdf, "page") else self.pdf.doc[self.cur]; m = p.get_pixmap(matrix=fitz.Matrix(420/p.rect.width, 420/p.rect.width), alpha=False); return QImage(m.samples, m.width, m.height, m.stride, QImage.Format_RGB888).copy()
        except Exception: return None
    def things(self, n): return self.cache("o", n, lambda n: self.app.busy(self.pdf.layout, n))
    def _tile(self, key):   # z holds the screen's scaling too, so a page moved to another screen is drawn again
        n, z, i, j = key; f = z*UNIT; w, h = self.pdf.size(n); clip = fitz.IRect(i*TILE, j*TILE, min(math.ceil(w*f), (i+1)*TILE), min(math.ceil(h*f), (j+1)*TILE))
        if clip.is_empty: return QPixmap(1, 1)
        pm = self.list(n).get_pixmap(matrix=fitz.Matrix(f, f), clip=fitz.Rect(clip.x0/f, clip.y0/f, clip.x1/f, clip.y1/f), alpha=0); im = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy(); return QPixmap.fromImage(im)
    def _work(self):
        if type(self.app).moving: return   # the window is being dragged: pages are drawn when it is let go
        t = time.time()
        while self.queue and time.time()-t < .025:
            k = self.queue.pop(0)
            if self.tiles.get(k, (None,))[0] == self.pdf.rev or k[1] != round(self.z*self.dpr(), 5): continue
            if self.glide.fast and self.heavy > .04: self.timer.start(80); return   # rolling past quickly: a heavy sheet is drawn once it slows down
            a = time.time()
            try: self.tiles[k] = (self.pdf.rev, self._tile(k), time.time()); self.heavy = time.time()-a
            except Exception: self.tiles[k] = (self.pdf.rev, QPixmap(1, 1), time.time())
        if len(self.tiles) > 220:
            for k in sorted(self.tiles, key=lambda k: self.tiles[k][2])[:60]: del self.tiles[k]
        self.viewport().update()
        if self.queue: self.timer.start(0)
    def paintEvent(self, e):
        q = QPainter(self.viewport()); q.fillRect(self.viewport().rect(), QColor(theme.C["desk"])); d = self.dpr(); z = round(self.z*d, 5); self.queue = []; v = QRectF(self.viewport().rect()); shown = self.shown()
        for n in shown:
            r = self.rect(n); [q.fillRect(r.adjusted(-i, -i+2, i, i+2), QColor(24, 34, 66, 6)) for i in (6, 5, 4, 3, 2, 1)]; q.fillRect(r, Qt.white); vis = r.intersected(v); step = TILE/d
            old = [k for k in self.tiles if k[0] == n and k[1] != z] if any((n, z, i, j) not in self.tiles for i in range(int((vis.x()-r.x())/step), int((vis.right()-r.x())/step)+1) for j in range(int((vis.y()-r.y())/step), int((vis.bottom()-r.y())/step)+1)) else []
            if old:
                near = min({k[1] for k in old}, key=lambda a: abs(math.log(a/z)))
                for k in old:
                    if k[1] == near and not self.tiles[k][1].isNull(): f = z/near/d; pm = self.tiles[k][1]; q.drawPixmap(QRectF(r.x()+k[2]*TILE*f, r.y()+k[3]*TILE*f, pm.width()*f, pm.height()*f), pm, QRectF(pm.rect()))
            for i in range(int((vis.x()-r.x())/step), int((vis.right()-r.x())/step)+1):
                for j in range(int((vis.y()-r.y())/step), int((vis.bottom()-r.y())/step)+1):
                    k = (n, z, i, j); t = self.tiles.get(k)
                    if t: q.drawPixmap(QRectF(r.x()+i*step, r.y()+j*step, t[1].width()/d, t[1].height()/d), t[1], QRectF(t[1].rect()))
                    if not t or t[0] != self.pdf.rev: self.queue.append(k)
            q.save(); q.setRenderHint(QPainter.Antialiasing); q.setClipRect(vis.adjusted(-8, -8, 8, 8)); self.app.cfg.get("grid") and self.grid_paint(q, n, r, vis); self.glide.fast or self.overlay(q, n, r); q.restore()
        if self.queue and not self.timer.isActive(): self.timer.start(0)
    def overlay(self, q, n, r):
        s = self.z*UNIT; m = QPen(SEL, 1.4); fs = self.fields(n)
        q.setCompositionMode(QPainter.CompositionMode_Multiply)
        for f in fs:
            if not f["readonly"] and f["kind"] != "button": q.fillRect(self.to_view(n, f["box"]), TINT if not (f["kind"] == "sign" and not f["signed"]) else QColor(224, 230, 252))
        for i, (pn, quad) in enumerate(self.hits):
            if pn == n: q.setPen(Qt.NoPen); q.setBrush(QColor("#8fb4ff" if i == self.hit else "#fff0a8")); q.drawPolygon(self.polyv(r, s, quad))
        q.setPen(Qt.NoPen); q.setBrush(QColor(150, 200, 255))
        for pn, i in self.textsel:
            if pn == n and i < len(self.words(n)): q.drawRect(self.to_view(n, self.words(n)[i][0]).adjusted(-1, -1, 2, 1))
        q.setCompositionMode(QPainter.CompositionMode_SourceOver); q.setBrush(Qt.NoBrush)
        for f in fs:
            if f["kind"] == "combo" and not self.tool.startswith("f:"):
                b = self.to_view(n, f["box"]); w = min(18*max(.6, min(1.4, self.z)), b.width()*.4); c = QPointF(b.right()-w/2, b.center().y()); a = w*.2; q.setPen(QPen(QColor("#17414c"), 1.5)); q.drawPolyline(QPolygonF([c+QPointF(-a, -a/2), c+QPointF(0, a/2), c+QPointF(a, -a/2)]))
            if f["kind"] == "sign" and not f["signed"]:
                b = self.to_view(n, f["box"]); q.setPen(QPen(SEL, 1, Qt.DashLine)); q.drawRect(b); ft = QFont(self.font()); ft.setPixelSize(max(6, int(min(13, b.height()*.5)))); q.setFont(ft); q.drawText(b, Qt.AlignCenter, "Sign here")
        if self.tool in ("fields",) or self.tool.startswith("f:"):
            q.setPen(QPen(SEL, 1)); ft = QFont(self.font()); ft.setPixelSize(10); q.setFont(ft)
            for f in fs:
                b = self.to_view(n, f["box"]); q.drawRect(b)
                if b.width() > 40: q.drawText(b.adjusted(3, 0, -3, 0), Qt.AlignVCenter | Qt.AlignRight, f["name"])
        if self.tool in ("select", "hand") and self.z > .15:
            q.setPen(QPen(theme.clear(150), max(1, min(2, self.z*1.2))))
            for l in self.cache("l", n, self.pdf.links):   # sheets that a click goes to, underlined on screen only
                if l.get("sheet"): b = self.to_view(n, l["box"]); q.drawLine(b.bottomLeft(), b.bottomRight()) if b.width() > b.height()*.8 else q.drawLine(b.topRight(), b.bottomRight())
        if self.tool == "edit":
            q.setPen(QPen(theme.clear(110), 1, Qt.DashLine)); [q.drawPolygon(self.polyv(r, s, c)) for u in self.units(n) for c in u["quads"]] if self.z > .3 else None
            if self.hover and self.hover[0] == n: q.setPen(m); q.setBrush(theme.clear(24)); q.drawRect(self.to_view(n, self.hover[1]["box"]).adjusted(-3, -2, 3, 2)); q.setBrush(Qt.NoBrush)
            if spell.S.on and self.z > .25:
                for b, _, _ in self.misspelled(n): b = self.to_view(n, b); spell.squiggle(q, b.x(), b.right(), b.bottom()-1, max(.8, min(1.6, self.z)))
        if self.tool == "object":
            if self.hover and self.hover[0] == n and not self.drag: q.setPen(QPen(theme.clear(150), 1.2, Qt.DashLine)); q.setBrush(theme.clear(18)); q.drawRect(self.to_view(n, self.hover[1]).adjusted(-2, -2, 2, 2)); q.setBrush(Qt.NoBrush)
        def art(a, op=1): q.save(); q.setOpacity(op); q.translate(r.topLeft()); q.scale(s, s); G.paint(q, G.shapes(a), self.imgs); q.restore()
        if self.ob and self.ob["page"] == n:
            d = self.drag if self.drag and self.drag["what"] in ("omove", "osize") else None; b = d["box"] if d else self.ob["box"]
            if d and d.get("moved") and d.get("pic"): im, pb = d["pic"]; o = d["o"]; fx, fy = b[2]/max(.01, o[2]), b[3]/max(.01, o[3]); q.setOpacity(.8); q.setRenderHint(QPainter.SmoothPixmapTransform); q.drawImage(self.to_view(n, [b[0]+(pb[0]-o[0])*fx, b[1]+(pb[1]-o[1])*fy, pb[2]*fx, pb[3]*fy]), im); q.setOpacity(1)
            self.frame(q, self.to_view(n, b), True)
        if self.fsel and self.fsel[0] == n:
            f = next((f for f in fs if f["xref"] == self.fsel[1]), None)
            if f: b = self.drag["box"] if self.drag and self.drag.get("what") == "field" else f["box"]; self.frame(q, self.to_view(n, b), True)
        if self.sel and self.sel_page == n:
            moving = self.drag and self.drag.get("what") in ("move", "size", "point")
            for a in self.drag.get("also", ()) if moving else (): art(a, .75)
            for a in self.drag["new"] if moving else [x for x in self.marks(n) if x["xref"] in self.sel]:
                if moving and a["type"] != "other": art(a, .75)
                b = self.to_view(n, G.bounds(a)); P = a.get("pts")
                if P and len(self.sel) == 1 and a["type"] != "count":
                    for p in P: self.knob(q, r.topLeft()+QPointF(p[0]*s, p[1]*s))
                else:
                    self.frame(q, b if a.get("tip") is None else self.to_view(n, a["box"]), len(self.sel) == 1 and self.sizable(a))
                    if a.get("tip") and not a.get("cloud") and len(self.sel) == 1: self.knob(q, r.topLeft()+QPointF(a["tip"][0]*s, a["tip"][1]*s))
        dr = self.drag
        if dr and dr.get("page") == n and dr.get("mark"): art(dr["mark"])
        if dr and dr.get("page") == n and dr.get("band"): q.setPen(QPen(SEL, 1.3, Qt.DashLine)); q.setBrush(theme.clear(26)); q.drawRect(self.to_view(n, dr["band"])); q.setBrush(Qt.NoBrush)
        if self.tool in CAD or self.tool in ("perimeter", "area"): self.cad_paint(q, n, r, s, art)
        if self.tool == "symbol" and self.viewport().underMouse():
            h = self.at(self.mouse)
            if h and h[0] == n: art(self.app.symbol_at(n, *h[1:]), .6)
        if self.pts and self.pts_page == n:
            h = self.at(self.mouse, n); P = self.pts+([] if self.tool == "count" else [self.aim(n, h[1:], self.pts[-1])] if self.tool in ("perimeter", "area") else [self.snap(self.pts[-1], h[1:])]); a = self.new({"type": self.tool, "pts": P}, n)
            if self.tool in ("polygon", "polycloud", "area") and len(P) < 3: a["type"] = "polyline"
            art(a)
    def polyv(self, r, s, quad): return QPolygonF([QPointF(r.x()+p[0]*s, r.y()+p[1]*s) for p in quad])
    def knob(self, q, p): q.setPen(QPen(SEL, 1.5)); q.setBrush(Qt.white); q.drawEllipse(p, 4.5, 4.5); q.setBrush(Qt.NoBrush)
    def frame(self, q, b, knobs):
        q.setPen(QPen(SEL, 1.4)); q.setBrush(Qt.NoBrush); q.drawRect(b)
        if knobs:
            for p in self.knobs(b): self.knob(q, p)
    @staticmethod
    def knobs(b): c = b.center(); return [b.topLeft(), QPointF(c.x(), b.top()), b.topRight(), QPointF(b.right(), c.y()), b.bottomRight(), QPointF(c.x(), b.bottom()), b.bottomLeft(), QPointF(b.left(), c.y())]
    @staticmethod
    def sizable(a): return "box" in a and not a.get("lock") and a["type"] != "ref" and not (a["type"] == "other" and a.get("kind") == "Note")

    def misspelled(self, n):
        """Words printed on the page that are not in the word list: (box, word, index)"""
        def go(n):
            out = []
            for i, w in enumerate(self.words(n)):
                x, y, ww, h = w[0]
                if h > ww*1.6 and len(w[1]) > 2: continue  # words that run up the page
                for a, b, t in spell.S.bad(w[1]): k = ww/max(1, len(w[1])); out.append(([x+a*k, y, (b-a)*k, h], t, i))
            return out
        return self.cache("sp", n, go)
    def fix_word(self, n, i, old, new):
        """Swap one misspelled word that is printed on the page."""
        W = self.words(n); x, y, w, h = W[i][0]; u = next((u for u in self.units(n) if any(point_in(q, (x+w/2, y+h/2)) for q in u["quads"]) or G_in(u["box"], x+w/2, y+h/2)), None)
        if not u: self.note.emit("That word is part of a picture, so it can't be changed."); return
        nth = sum(1 for j in range(i) if old in W[j][1] and G_in(u["box"], W[j][0][0]+W[j][0][2]/2, W[j][0][1]+W[j][0][3]/2)); at = -1
        for _ in range(nth+1): at = u["text"].find(old, at+1) if u["text"].find(old, at+1) >= 0 else at
        if at < 0: return
        msg = self.pdf.replace_text(n, u, u["text"][:at]+new+u["text"][at+len(old):]); msg and self.note.emit(msg)

    # ------------------------------------------------------------ making marks
    def k(self, n): return G.page_k(*self.pdf.size(n))
    def new(self, a, n):
        o = self.app.style("cad" if a.get("cad") else a["type"]); k = self.k(n); a = dict(a); a.setdefault("color", o["color"]); a.setdefault("op", o["op"]); a.setdefault("k", k); a["author"] = self.app.author()
        if a["type"] not in ("text", "stamp", "check", "cross", "dot", "ink", "note", "count", "ref", "notes", "scalebox", "scalearea") and "quads" not in a: a.setdefault("width", o["width"]*max(1, k*.8))
        if o.get("fill") and a["type"] in ("rect", "ellipse", "cloud", "polygon", "polycloud", "duct", "text", "callout"):
            if "fill" not in a: a["fill"] = o["fill"]; a["fop"] = o["fop"]; [a.update({q: o[q]}) for q in ("hatch", "bare") if o.get(q) and a["type"] not in ("text", "callout")]
        if o.get("round") and a["type"] == "rect": a.setdefault("round", o["round"])
        if o.get("ends") and a["type"] in ("line", "polyline"): a.setdefault("ends", o["ends"])
        if a["type"] in ("text", "callout"): a.setdefault("size", o["size"]*k); a.setdefault("text", ""); [a.setdefault(q, o[q]) for q in ("font", "bold", "ital") if o.get(q)]
        if o.get("dash") and a["type"] != "length": a.setdefault("dash", o["dash"])
        if G.scaled(a): a["scale"] = self.pdf.scale_for(n, a); a["size"] = o["size"]*.92*k
        if a.get("cad") or a["type"] == "length": a["dim"] = o.get("dim", "above")
        return a
    def snap(self, a, b):
        """Shift keeps lines level, plumb or at 45 degrees."""
        if not QApplication.keyboardModifiers() & Qt.ShiftModifier: return (b[0], b[1])
        t = round(math.atan2(b[1]-a[1], b[0]-a[0])/(math.pi/4))*(math.pi/4); d = G.dist(a, b); return (a[0]+d*math.cos(t), a[1]+d*math.sin(t))
    # ------------------------------------------------------------ drawing to scale
    def sc(self, n):
        """The scale where something is being drawn: where it starts, or else under the pointer."""
        P = self.cp if self.cp and self.cp_page == n else self.pts if self.pts and self.pts_page == n else None; h = None if P or not self.pdf.areas(n) else self.at(self.mouse, n); return self.pdf.scale_at(n, P[0] if P else h and h[1:])
    def inch(self, n): sc = self.sc(n); return sc["k"] if sc else 1/72
    def maps(self, n):
        """What there is to lock onto: the page's own lines and everything drawn on it."""
        key = self.pdf.linework(n)
        if key not in self.geo:
            if len(self.geo) > 6: self.geo.pop(next(iter(self.geo)))
            try: self.geo[key] = self.app.busy(lambda: snap.Map(*snap.lines_of(self.pdf.one_page(n))))
            except Exception as e: self.app.log(e); self.geo[key] = snap.Map([])
        def mine(n):
            S, C = [], []
            for a in self.marks(n): s, c = snap.of_mark(a); S += s; C += c
            return snap.Map(S, C)
        return [self.geo[key], self.cache("snap", n, mine)]
    def aim(self, n, p, last=None, kind="line", own=True):
        """Where a click really lands: on a corner or line close by, on the grid, or level and in even sizes."""
        self.spot = None; mods = QApplication.keyboardModifiers(); on = self.app.cfg.get("snap", True) and not mods & Qt.AltModifier; W, H = self.pdf.size(n); u = 1/self.inch(n)
        if mods & Qt.ShiftModifier and last and kind != "rect": q = self.snap(last, p); return self.even(last, q, n) if on else q
        if on:
            hit = snap.catch(self.maps(n)[:2 if own else 1]+([snap.Map([(a, b) for a, b in zip(self.cp, self.cp[1:])])] if len(self.cp) > 1 else []), p, 9/(self.z*UNIT))
            if hit and len(hit) > 2 and last and kind == "line":  # keep it level or plumb, and still end on the line
                t = math.degrees(math.atan2(p[1]-last[1], p[0]-last[0])); near = math.radians(round(t/45)*45); L = G.dist(last, p)*1.3+20
                if abs(t-math.degrees(near)) < 2.5: q = snap.cross(last, (last[0]+L*round(math.cos(near), 12), last[1]+L*round(math.sin(near), 12)), *hit[2]); hit = ("On line", q) if q and G.dist(p, q) < 18/(self.z*UNIT) else None
            if hit: self.spot = hit[:2]; return hit[1]
            if self.app.cfg.get("grid"): g = self.grid_step(n); return (min(W, round(p[0]/g)*g), min(H, round(p[1]/g)*g))
        if not on or not last: return tuple(p)
        if kind == "rect": g = max(1, G.grain(self.sc(n)))*u if self.inch(n) > .3 else u/4; return tuple(a+round((b-a)/g)*g for a, b in zip(last, p))
        if kind == "line":
            t = math.degrees(math.atan2(p[1]-last[1], p[0]-last[0])); near = round(t/45)*45
            if abs(t-near) < 2.5: d = G.dist(last, p); c, s = round(math.cos(math.radians(near)), 12), round(math.sin(math.radians(near)), 12); p = (last[0]+d*c, last[1]+d*s)
        return self.even(last, p, n)
    def even(self, last, p, n):
        """Round the length to a whole inch, or a quarter inch on detail scales."""
        d = G.dist(last, p); g = (1 if self.inch(n) > .3 else .25)/self.inch(n)
        if (self.sc(n) or {}).get("sys") == "m": g = (10 if self.inch(n) > .3 else 1)/25.4/self.inch(n)
        return tuple(p) if d < g/2 else (last[0]+(p[0]-last[0])*round(d/g)*g/d, last[1]+(p[1]-last[1])*round(d/g)*g/d)
    def grid_step(self, n):
        sc = self.sc(n); L = [v/25.4 for v in (1, 5, 10, 50, 100, 500, 1000, 5000, 10000, 50000)] if sc and sc["sys"] == "m" else (.25, .5, 1, 3, 6, 12, 24, 60, 120, 240, 600, 1200, 6000)
        return next((v/self.inch(n) for v in L if v/self.inch(n)*self.z*UNIT >= 13), 72)
    def grid_paint(self, q, n, r, vis):
        g = self.grid_step(n)*self.z*UNIT; q.save(); q.setRenderHint(QPainter.Antialiasing, False)
        for big in (0, 1):
            c = QColor(SEL); c.setAlpha(70 if big else 26); q.setPen(QPen(c, 1)); i0, i1 = int((vis.left()-r.x())/g), int((vis.right()-r.x())/g)+1; j0, j1 = int((vis.top()-r.y())/g), int((vis.bottom()-r.y())/g)+1; B = 10 if (self.sc(n) or {}).get("sys") == "m" else 4
            for i in range(i0, i1+1): (i % B == 0) == bool(big) and q.drawLine(QPointF(r.x()+i*g, vis.top()), QPointF(r.x()+i*g, vis.bottom()))
            for j in range(j0, j1+1): (j % B == 0) == bool(big) and q.drawLine(QPointF(vis.left(), r.y()+j*g), QPointF(vis.right(), r.y()+j*g))
        q.restore()
    def cad_live(self):
        """The points so far, with the one under the pointer. A typed size wins over the mouse."""
        n = self.cp_page; P = self.cp; m = self.at(self.mouse, n)[1:]; last = P[-1]; T = self.tool; kind = "rect" if T == "cad:rect" else "free" if T == "cad:arc" and len(P) == 2 else "line"; p = self.aim(n, m, last, kind); v = G.parse_sizes(self.typed, self.sc(n)) if self.typed else []
        if v and T == "cad:rect":
            w, h = v[0], v[1] if len(v) > 1 else abs(p[1]-last[1]); p = (last[0]+math.copysign(w, m[0]-last[0]), last[1]+math.copysign(h, m[1]-last[1]))
        elif v and kind == "line": d = G.dist(last, p); L = v[0]/2 if T == "cad:circle" else v[0]; p = (last[0]+(p[0]-last[0])/d*L, last[1]+(p[1]-last[1])/d*L) if d > 1e-6 else (last[0]+L, last[1])
        if v: self.spot = None
        return P+[p]
    def cad_mark(self, P):
        t = CAD[self.tool][0]; n = self.cp_page; a = {"type": t, "pts": P} if t == "length" else {"type": t, "pts": P, "cad": 1}
        if t == "rect": a = {"type": t, "box": box2(P[0], P[1]), "cad": 1}
        if t == "ellipse": d = G.dist(P[0], P[1]); a = {"type": t, "box": [P[0][0]-d, P[0][1]-d, 2*d, 2*d], "cad": 1}
        if t == "duct": a["real"] = self.app.duct_width(); a["gap"] = G.gap_for(a["real"], self.sc(n))
        if t in ("arc", "angle") and len(P) < 3: a["type"] = "line"
        if t == "polyline" and len(P) > 3 and G.dist(P[0], P[-1]) < .01: a.update(type="polygon", pts=P[:-1])
        return self.new(a, n)
    def cad_paint(self, q, n, r, s, art):
        at = lambda p: r.topLeft()+QPointF(p[0]*s, p[1]*s); on = self.at(self.mouse) if self.viewport().underMouse() or self.cp else None; text = ""
        if self.cp and self.cp_page == n:
            P = self.cad_live(); a = self.cad_mark(P)
            if G.dist(P[-1], P[-2]) > 1e-6: art(a)
            for p in self.cp: self.knob(q, at(p))
            sc = self.sc(n); d = G.dist(P[-2], P[-1]); t = self.tool; text = G.measured(a) if t in ("cad:rect", "cad:circle", "cad:arc", "cad:angle") and G.measured(a) else G.fmt_len(d, sc)
            if t not in ("cad:rect", "cad:circle", "cad:angle") and len(P) == 2 or t in ("cad:poly", "cad:duct"): text += f"   {-math.degrees(math.atan2(P[-1][1]-P[-2][1], P[-1][0]-P[-2][0])) % 360:.0f}°"
            if self.typed: text = "Size  "+self.typed+"▏"
        elif on and on[0] == n and not self.pts and not self.drag: self.aim(n, on[1:])
        if self.spot and on and on[0] == n:
            c = at(self.spot[1]); q.setPen(QPen(QColor("#e0232e"), 1.8)); q.setBrush(Qt.NoBrush); k = self.spot[0]; b = 5.5
            if k == "Corner": q.drawRect(QRectF(c.x()-b, c.y()-b, 2*b, 2*b))
            elif k == "Middle": q.drawPolygon(QPolygonF([c+QPointF(0, -b-1), c+QPointF(b+1, b), c+QPointF(-b-1, b)]))
            elif k == "Crossing": q.drawLine(c+QPointF(-b, -b), c+QPointF(b, b)); q.drawLine(c+QPointF(-b, b), c+QPointF(b, -b))
            else: q.drawEllipse(c, b, b)
            text = text or k
        if text:
            f = QFont("Barlow"); f.setPixelSize(13); f.setWeight(QFont.Medium); q.setFont(f); w = q.fontMetrics().horizontalAdvance(text)+18; v = self.viewport().rect(); x = min(self.mouse.x()+18, v.right()-w-6); y = min(self.mouse.y()+20, v.bottom()-32); q.setClipping(False); q.setPen(Qt.NoPen); q.setBrush(SEL if self.typed else QColor(theme.C["tip"])); b = QRectF(x, y, w, 25); q.drawRoundedRect(b, 7, 7); q.setPen(QColor(theme.C["onaccent" if self.typed else "ontip"])); q.drawText(b, Qt.AlignCenter, text); q.setBrush(Qt.NoBrush)
    def cad_point(self, n, x, y):
        need = CAD[self.tool][1]
        if not self.cp: self.cp_page = n; self.cp = [self.aim(n, (x, y))]; self.typed = ""
        else:
            P = self.cad_live(); self.typed = ""
            if G.dist(P[-1], P[-2]) < .05: return
            self.cp = P
            if need and len(P) >= need or not need and len(P) > 3 and G.dist(P[0], P[-1]) < 1e-3: self.cad_finish()
        self.viewport().update()
    def cad_finish(self):
        P, self.cp, self.typed, n = self.cp, [], "", self.cp_page
        if len(P) < 2 or CAD[self.tool][1] and len(P) < CAD[self.tool][1]: self.viewport().update(); return
        self.cp = P; a = self.cad_mark(P); self.cp = []
        if self.calib and self.tool == "length": self.asked.emit("calibrate", (n, G.path_len(P), P[0])); return
        if self.tool == "length": self.add(a, n)
        else: self.pdf.add_mark(n, a)
        self.viewport().update()
    def cad_key(self, e):
        """Typing a size while drawing. True when the key was used."""
        k, t = e.key(), e.text()
        if not self.cp: return False
        if k in (Qt.Key_Return, Qt.Key_Enter):
            if self.typed:
                if not G.parse_sizes(self.typed, self.sc(self.cp_page)): self.note.emit("Type a size such as 12' 6\", 30\" or 10' x 8'."); return True
                h = self.at(self.mouse, self.cp_page); self.cad_point(*h)
            else: self.cad_finish()
        elif k == Qt.Key_Escape: self.typed, self.cp = ("", self.cp) if self.typed else ("", [])
        elif k == Qt.Key_Backspace: self.typed, self.cp = (self.typed[:-1], self.cp) if self.typed else ("", self.cp[:-1])
        elif t and (t in "0123456789.'\"/" or self.typed and t.lower() in " -x*,mcftin"): self.typed += t
        else: return False
        self.viewport().update(); return True
    def set_tool(self, t):
        self.finish_edit(); self.close_field(); self.end_points(True); self.cp, self.typed, self.spot = [], "", None
        if t != self.tool: self.prev_tool = self.tool
        self.tool = t; self.hover = None
        if t not in ("select", "hand"): self.sel = []; self.textsel = []
        if t not in ("fields", "object"): self.fsel = None
        if t != "object": self.ob = None
        self.picked.emit(); self.cursor(); self.viewport().update()
        if t in CAD and not self.calib and self.cur not in self.pdf.scales and not self.pdf.areas(self.cur) and not self.asked_scale: self.asked_scale = True; self.asked.emit("firstscale", self.cur)
    def cursor(self, p=None):
        t = self.tool; c = Qt.ArrowCursor if t in ("select", "fields", "object") else Qt.OpenHandCursor if t == "hand" else Qt.IBeamCursor if t in TEXTY or t in ("edit", "addtext") else Qt.CrossCursor
        if p is not None and t in ("select", "hand", "fields", "object"):
            i = self.knob_at(p)
            if i is not None: c = [Qt.SizeFDiagCursor, Qt.SizeVerCursor, Qt.SizeBDiagCursor, Qt.SizeHorCursor][i % 4] if isinstance(i, int) else Qt.CrossCursor
            else:
                h = self.at(p)
                if h:
                    f = self.field_at(h) if t != "fields" else None
                    if t == "object": c = Qt.SizeAllCursor if f or self.mark_at(h) or self.hover and self.hover[0] == h[0] else c
                    elif f and not f["readonly"]: c = Qt.IBeamCursor if f["kind"] in ("text",) else Qt.PointingHandCursor
                    elif t == "select" and self.mark_at(h): c = Qt.SizeAllCursor
                    elif self.link_at(h): c = Qt.PointingHandCursor
                    elif t == "select" and self.word_at(h) is not None: c = Qt.IBeamCursor
        self.viewport().setCursor(c)
    def pick(self, xrefs, n): self.sel, self.sel_page = list(xrefs), n; self.picked.emit(); self.viewport().update()
    def done_tool(self): self.tool_done.emit()
    def add(self, a, n):
        x = self.pdf.add_mark(n, a)
        if not self.app.keep_tool(): self.done_tool(); self.pick([x], n)
        return x

    # ------------------------------------------------------------ what is under the pointer
    def word_at(self, h):
        for i, w in enumerate(self.words(h[0])):
            x, y, ww, hh = w[0]
            if x-1 <= h[1] <= x+ww+1 and y <= h[2] <= y+hh: return i
    def field_at(self, h): return next((f for f in reversed(self.fields(h[0])) if f["box"][0] <= h[1] <= f["box"][0]+f["box"][2] and f["box"][1] <= h[2] <= f["box"][1]+f["box"][3]), None)
    def link_at(self, h): return next((l for l in self.cache("l", h[0], self.pdf.links) if G_in(l["box"], h[1], h[2])), None)
    def mark_at(self, h):
        t = 5/(self.z*UNIT)
        for a in reversed(self.marks(h[0])):
            b = G.bounds(a)
            if not G_in([b[0]-t, b[1]-t, b[2]+2*t, b[3]+2*t], h[1], h[2]): continue
            ty = a["type"]; p = h[1:]
            if ty in ("line", "arrow", "polyline", "length", "perimeter", "angle") and not near_path(p, a["pts"], t+a.get("width", 1)): continue
            if ty == "arc" and not near_path(p, G.arc_pts(a["pts"]), t+a.get("width", 1)): continue
            if ty == "duct" and not near_path(p, a["pts"], t+a["gap"]/2): continue
            if ty == "pen" and not any(near_path(p, s, t+a.get("width", 1)) for s in a["strokes"]): continue
            if ty in ("rect", "ellipse", "cloud") and not a.get("fill") and G_in([b[0]+t*2, b[1]+t*2, b[2]-4*t, b[3]-4*t], *p): continue
            if ty in ("polygon", "polycloud") and not a.get("fill") and not near_path(p, a["pts"]+a["pts"][:1], t+6*a.get("k", 1)): continue
            if ty == "scalearea" and not G_in(G.area_tag(a)[0], *p) and G_in([b[0]+t, b[1]+t, b[2]-2*t, b[3]-2*t], *p): continue
            if ty == "count" and not any(G.dist(p, c) < 11*a.get("k", 1) for c in a["pts"]): continue
            if ty == "callout" and not G_in(a["box"], *p) and not near_path(p, [(a["box"][0]+a["box"][2]/2, a["box"][1]+a["box"][3]/2), a["tip"]], t+3): continue
            return a
    def roomy(self, b, i, kind=""):
        """On small things only the corners stretch, so the middle can be grabbed."""
        s = self.z*UNIT
        if kind in ("text", "callout") and i in (3, 7): return b[2]*s > 30   # the way to make a line of words wider or narrower
        return i % 2 == 0 and max(b[2], b[3])*s > 24 or i % 2 == 1 and (b[2] if i in (1, 5) else b[3])*s > 60
    def knob_at(self, p):
        p = QPointF(p); near = lambda c: (c-p).manhattanLength() < 9
        if self.ob:
            for i, c in enumerate(self.knobs(self.to_view(self.ob["page"], self.ob["box"])) if self.rects[self.ob["page"]] else []):
                if near(c) and self.roomy(self.ob["box"], i): return i
        if self.fsel:
            f = next((f for f in self.fields(self.fsel[0]) if f["xref"] == self.fsel[1]), None)
            if f and self.rect(self.fsel[0]):
                for i, c in enumerate(self.knobs(self.to_view(self.fsel[0], f["box"]))):
                    if near(c) and self.roomy(f['box'], i): return i
        if len(self.sel) != 1 or not self.rects[self.sel_page]: return None
        a = next((x for x in self.marks(self.sel_page) if x["xref"] == self.sel[0]), None)
        if not a or a.get("lock"): return None
        r = self.rect(self.sel_page); s = self.z*UNIT
        if a.get("tip") and not a.get("cloud") and near(r.topLeft()+QPointF(a["tip"][0]*s, a["tip"][1]*s)): return ("tip", 0)
        if a.get("pts") and a["type"] != "count":
            for i, c in enumerate(a["pts"]):
                if near(r.topLeft()+QPointF(c[0]*s, c[1]*s)): return ("pts", i)
            return None
        if self.sizable(a):
            for i, c in enumerate(self.knobs(self.to_view(self.sel_page, a["box"]))):
                if near(c) and self.roomy(a["box"], i, a["type"]): return i

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, e):
        self.finish_edit(); self.close_field(); self.setFocus(); p = e.position(); self.mouse = p; h = self.at(p); t = self.tool; shift = bool(e.modifiers() & Qt.ShiftModifier)
        if e.button() == Qt.MiddleButton or (e.button() == Qt.LeftButton and t == "hand" and not (h and (self.field_at(h) or self.link_at(h)))): self.drag = {"what": "pan", "from": p, "h": self.horizontalScrollBar().value(), "v": self.verticalScrollBar().value()}; self.viewport().setCursor(Qt.ClosedHandCursor); return
        if e.button() == Qt.RightButton:
            if self.pts: self.end_points(); return
            if self.cp: self.cad_finish() if not CAD[t][1] else setattr(self, "cp", []); self.viewport().update(); return
            if h:
                a = self.mark_at(h)
                if a and a["xref"] not in self.sel: self.pick([a["xref"]], h[0])
                if t == "fields": f = self.field_at(h); self.fsel = (h[0], f["xref"]) if f else None
                self.viewport().update(); self.asked.emit("menu", (h, e.globalPosition().toPoint()))
            return
        if e.button() != Qt.LeftButton: return
        if not h: self.pick([], 0); self.textsel = []; self.fsel = None; self.viewport().update(); return
        n, x, y = h
        if t in ("select", "hand", "fields", "object") or t in WORDY and self.sel:
            i = self.knob_at(p)
            if i is not None:
                if self.ob: self.grab(self.ob["page"], (x, y), i); return
                if self.fsel: f = next(f for f in self.fields(self.fsel[0]) if f["xref"] == self.fsel[1]); self.drag = {"what": "field", "page": self.fsel[0], "knob": i, "o": f["box"], "box": f["box"], "from": (x, y)}; return
                a = next(m for m in self.marks(self.sel_page) if m["xref"] == self.sel[0]); self.drag = {"what": "size" if isinstance(i, int) else "point", "knob": i, "page": self.sel_page, "old": [a], "new": [copy.deepcopy(a)], "from": (x, y)}; return
        if t == "fields":
            f = self.field_at(h); self.fsel = (n, f["xref"]) if f else None; self.picked.emit()
            if f: self.drag = {"what": "field", "page": n, "knob": None, "o": f["box"], "box": f["box"], "from": (x, y)}
            self.viewport().update(); return
        if t in ("select", "hand"):
            f = self.field_at(h)
            if f and not f["readonly"]: self.use_field(n, f, p); return
            a = self.mark_at(h) if t == "select" else None
            if a: self.textsel = []; self.press_mark(a, n, (x, y), shift); return
            l = self.link_at(h)
            if l: self.asked.emit("link", l); return
            self.pick([], n); self.textsel = []; w = self.word_at(h)
            self.drag = {"what": "text", "page": n, "start": self.near_word(h)} if w is not None else {"what": "band", "page": n, "from": (x, y), "band": [x, y, 0, 0]}; return
        if t == "object":
            a = self.mark_at(h); f = None if a else self.field_at(h)
            if a: self.ob = self.fsel = None; self.press_mark(a, n, (x, y), shift); return
            if f: self.ob = None; self.sel = []; self.fsel = (n, f["xref"]); self.picked.emit(); self.drag = {"what": "field", "page": n, "knob": None, "o": f["box"], "box": f["box"], "from": (x, y)}; self.viewport().update(); return
            self.sel, self.fsel = [], None; cur = self.ob["ops"] if self.ob and self.ob["page"] == n else []
            if cur and not shift and G_in(self.ob["box"], x, y) and (len(self.things(n).close(cur)) > 1 or G_in(self.ob["box"], x, y)): self.grab(n, (x, y)); self.drag["again"] = True; return
            O = self.things(n).at((x, y), 4/(self.z*UNIT))
            if shift and cur: O = sorted(set(cur) ^ set(O)) if not set(O) <= set(cur) else sorted(set(cur)-set(O)); self.take(n, O); return
            if O:
                self.take(n, O); self.grab(n, (x, y)); W, H = self.pdf.size(n); b = self.ob and self.ob["box"]
                if b and len(self.things(n).ops) < 4 and b[2]*b[3] > .8*W*H and not self.app.on_page(): self.note.emit("This page is one scanned picture, so the things in it can't be moved one by one.")
                return
            self.take(n, []); self.drag = {"what": "band", "page": n, "from": (x, y), "band": [x, y, 0, 0]}; return
        if t in WORDY:
            a = self.mark_at(h)
            if a and a["type"] in ("text", "callout") and not a.get("lock"): self.press_mark(a, n, (x, y), False); self.drag and self.drag.update(edit=True); return
        if t in TEXTY: self.drag = {"what": "text", "page": n, "start": self.near_word(h), "from": (x, y)}; self.textsel = []; return
        if t == "edit":
            u = self.unit_at(h)
            if u: self.drag = {"what": "words", "page": n, "unit": u, "from": (x, y), "at": p}
            return
        if t == "note": self.asked.emit("note", (n, x, y)); return
        if t in ("stamp", "ink", "picture", "date", "symbol"): self.asked.emit("place", (n, x, y)); return
        if t in CAD:
            if self.cp and n != self.cp_page: return
            self.cdown = p; self.cad_point(n, x, y); return
        if t in CLICKS:
            if self.pts and self.pts_page != n: return
            if not self.pts: self.pts_page = n
            pt = (x, y) if t == "count" else self.aim(n, (x, y), self.pts[-1] if self.pts else None) if t in ("perimeter", "area") else (x, y) if not self.pts else self.snap(self.pts[-1], (x, y))
            if t in ("polygon", "polycloud", "area") and len(self.pts) > 2 and G.dist(pt, self.pts[0]) < 9/(self.z*UNIT): self.end_points(); return
            self.pts.append(pt); self.viewport().update(); return
        if t in DRAG:
            self.drag = {"what": "draw", "page": n, "from": (x, y), "to": (x, y)}
            if t == "pen": self.drag["mark"] = self.new({"type": "pen", "strokes": [[(x, y)]]}, n)
            if t == "eraser": self.drag["gone"] = set(); self.erase(n, (x, y))
            if t == "redact" and self.word_at(h) is not None: self.drag.update(what="text", start=self.near_word(h)); self.textsel = []
    def press_mark(self, a, n, p, shift):
        again = False
        if shift and self.sel_page == n: self.pick([v for v in self.sel if v != a["xref"]] if a["xref"] in self.sel else self.sel+[a["xref"]], n)
        else:
            if a["xref"] not in self.sel or self.sel_page != n: self.pick([a["xref"]], n)
            elif len(self.sel) == 1 and a["type"] in ("text", "callout") and not a.get("lock"): again = True
        ms = [m for m in self.marks(n) if m["xref"] in self.sel and not m.get("lock")]
        if ms: self.drag = {"what": "move", "page": n, "old": ms, "new": copy.deepcopy(ms), "from": p, "edit": again}

    # ------------------------------------------------------------ things in the page itself
    def take(self, n, ops):
        """Pick up things that are part of the page: words, pictures, logos, shapes."""
        b = self.things(n).box(ops) if ops else None; self.ob = {"page": n, "ops": list(ops), "box": b} if b else None; self.hover = None; self.picked.emit(); self.viewport().update()
    def grab(self, n, p, knob=None): b = self.ob["box"]; self.drag = {"what": "omove" if knob is None else "osize", "page": n, "from": p, "o": b, "box": b, "knob": knob, "pic": None, "moved": False}
    def carry(self, d):
        """A picture of what is being dragged, made once the drag really starts."""
        if d["pic"] is None:
            try: pm, b = self.app.busy(self.pdf.carry, d["page"], self.things(d["page"]), self.ob["ops"], self.z*UNIT*self.dpr()); d["pic"] = (QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGBA8888_Premultiplied).copy(), b)
            except Exception: d["pic"] = ()
        d["moved"] = True
    def move_things(self, T, what="Move", **kw):
        """Apply a move, a stretch, or take them away (T is None)."""
        o = self.ob; n = o["page"]
        if not o: return
        self.keep_ob = T is not None and not kw
        try: self.app.busy(lambda: self.pdf.move_objects(n, self.things(n), o["ops"], T, what, **kw))
        except ValueError as e: self.note.emit(str(e)); self.ob = None; return
        finally: self.keep_ob = False
        L = self.things(n)
        if kw.get("order"): o["ops"] = list(range(len(o["ops"]))) if kw["order"] < 0 else list(range(len(L.ops)-len(o["ops"]), len(L.ops)))
        elif kw.get("copy"): o["ops"] = list(range(len(L.ops)-len(o["ops"]), len(L.ops)))
        self.take(n, o["ops"] if T else [])
    def restyle_things(self, **kw):
        """A new font, size or color for the picked words."""
        n = self.ob["page"]; L = self.things(n); U = [L.units[i] for i in L.words(self.ob["ops"])]
        if not U: return
        msg = self.app.busy(lambda: self.pdf.restyle(n, U, **kw)); L = self.things(n); got = []
        for u in U:
            o = u["lines"][0]["o"]; i = min(range(len(L.units)), key=lambda i: G.dist(L.units[i]["lines"][0]["o"], o)+(0 if L.units[i]["text"][:4] == u["text"][:4] else 50), default=None)
            if i is not None: got += [k for q in L.objects if i in q["units"] for k in q["ops"]]
        self.take(n, sorted(set(got))); msg and self.note.emit(msg)
    def unit_at(self, h): return next((u for u in self.units(h[0]) if any(point_in(c, h[1:]) for c in u["quads"]) or G_in(u["box"], h[1], h[2])), None)
    def near_word(self, h):
        W = self.words(h[0]); return min(range(len(W)), key=lambda i: (max(0, W[i][0][1]-h[2], h[2]-W[i][0][1]-W[i][0][3])*4+max(0, W[i][0][0]-h[1], h[1]-W[i][0][0]-W[i][0][2])), default=None)
    def mouseMoveEvent(self, e):
        p = e.position(); self.mouse = p; d = self.drag
        if not d:
            if self.cp: self.edge(p); self.viewport().update()
            elif self.pts or self.tool in CAD or self.tool in ("perimeter", "area", "symbol"): self.viewport().update()
            elif self.tool == "edit":
                h = self.at(p); u = self.unit_at(h) if h else None; new = (h[0], u) if u else None
                if (new and new[1]) is not (self.hover and self.hover[1]): self.hover = new; self.viewport().update()
            elif self.tool == "object" and not e.buttons():
                h = self.at(p); new = None
                if h and not self.mark_at(h) and not self.field_at(h):
                    L = self.things(h[0]); O = L.at(h[1:], 4/(self.z*UNIT)); new = (h[0], L.box(O)) if O and not (self.ob and set(O) <= set(self.ob["ops"])) else None
                if new != self.hover: self.hover = new; self.viewport().update()
                self.cursor(p)
            else:
                self.cursor(p); h = self.at(p) if self.tool == "select" else None; a = self.mark_at(h) if h else None; tip = "\n".join(x for x in ((a or {}).get("text") if (a or {}).get("type") == "other" else "", (a or {}).get("note")) if x)
                if tip: QToolTip.showText(e.globalPosition().toPoint(), tip, self)
            return
        w = d["what"]
        if w == "pan": v = p-d["from"]; self.horizontalScrollBar().setValue(int(d["h"]-v.x())); self.verticalScrollBar().setValue(int(d["v"]-v.y())); return
        n, x, y = self.at(p, d["page"]); self.edge(p)
        if w in ("size", "point") and (d["old"][0].get("cad") or d["old"][0]["type"] == "length"): x, y = self.aim(n, (x, y), own=False)
        if w == "words":
            if (p-d["at"]).manhattanLength() < 6: return
            u = d["unit"]; L = self.things(n); i = next((i for i, q in enumerate(L.units) if q["box"] == u["box"] and q["text"] == u["text"]), None); O = sorted({k for q in L.objects if i in q["units"] for k in q["ops"]}) if i is not None else []
            if not O: self.drag = None; return
            self.take(n, O); self.grab(n, d["from"]); d = self.drag; w = "omove"
        if w == "omove":
            dx, dy = x-d["from"][0], y-d["from"][1]
            if e.modifiers() & Qt.ShiftModifier: dx, dy = (dx, 0) if abs(dx) > abs(dy) else (0, dy)
            o = d["o"]; d["box"] = [o[0]+dx, o[1]+dy, o[2], o[3]]
            if math.hypot(dx, dy)*self.z > 2 or d["moved"]: self.carry(d)
        elif w == "text":
            a, b = d["start"], self.near_word((n, x, y))
            if a is not None and b is not None: self.textsel = [(n, i) for i in range(min(a, b), max(a, b)+1)]
        elif w in ("move", "field") and d.get("knob") is None:
            dx, dy = x-d["from"][0], y-d["from"][1]
            if w == "field": d["box"] = [d["o"][0]+dx, d["o"][1]+dy, d["o"][2], d["o"][3]]
            else:
                d["new"] = copy.deepcopy(d["old"])
                for a in d["new"]: G.transform(a, (1, 0, 0, 1, dx, dy))
            d["moved"] = math.hypot(dx, dy)*self.z > 2
            if w == "move": self.follow(n, d)
        elif w in ("size", "field", "osize"):
            i = d["knob"]; b = d["o"] if w != "size" else d["old"][0]["box"]; x0, y0, x1, y1 = b[0], b[1], b[0]+b[2], b[1]+b[3]
            if i in (0, 6, 7): x0 = min(x, x1-4)
            if i in (2, 3, 4): x1 = max(x, x0+4)
            if i in (0, 1, 2): y0 = min(y, y1-4)
            if i in (4, 5, 6): y1 = max(y, y0+4)
            nb = [x0, y0, x1-x0, y1-y0]
            if w == "size":
                a = copy.deepcopy(d["old"][0])
                if a["type"] in ("stamp", "ink", "picture", "check", "cross", "dot") and i % 2 == 0 and not e.modifiers() & Qt.ShiftModifier: f = max(nb[2]/b[2], nb[3]/b[3]); nb = [x1-b[2]*f if i in (0, 6) else x0, y1-b[3]*f if i in (0, 2) else y0, b[2]*f, b[3]*f]
                if a["type"] in ("notes", "scalebox"): G.resize_box(a, i, nb)
                else: a["box"] = nb
                d["new"] = [a]
                self.follow(n, d)
            elif w == "osize":
                if i % 2 == 0 and not e.modifiers() & Qt.ShiftModifier: f = max(nb[2]/max(b[2], .1), nb[3]/max(b[3], .1)); nb = [x1-b[2]*f if i in (0, 6) else x0, y1-b[3]*f if i in (0, 2) else y0, b[2]*f, b[3]*f]
                d["box"] = nb; self.carry(d)
            else: d["box"] = nb
            d["moved"] = True
        elif w == "point":
            a = copy.deepcopy(d["old"][0]); kind, i = d["knob"]
            if kind == "tip": a["tip"] = (x, y)
            else: o = a["pts"][i-1 if i else min(1, len(a["pts"])-1)]; a["pts"][i] = self.snap(o, (x, y))
            d["new"] = [a]; d["moved"] = True; self.follow(n, d)
        elif w == "band": d["band"] = box2(d["from"], (x, y))
        elif w == "draw":
            t = self.tool; d["to"] = (x, y); f = d["from"]
            if t == "pen":
                s = d["mark"]["strokes"][0]
                if G.dist(s[-1], (x, y))*self.z > 1.2: s.append((x, y))
            elif t == "eraser": self.erase(n, (x, y))
            elif t in ("line", "arrow"): d["mark"] = self.new({"type": t, "pts": [f, self.snap(f, (x, y))]}, n)
            elif t == "callout": d["mark"] = self.new({"type": "arrow", "pts": [(x, y), f]}, n)
            elif t in ("rect", "ellipse") or t in CLOUDY:
                b = box2(f, (x, y))
                if e.modifiers() & Qt.ShiftModifier: m = max(b[2], b[3]); b = [f[0] if x >= f[0] else f[0]-m, f[1] if y >= f[1] else f[1]-m, m, m]
                d["mark"] = self.new({"type": "cloud" if t in CLOUDY else t, "box": b}, n)
            else: d["band"] = box2(f, (x, y))
        self.viewport().update()
    def follow(self, n, d):
        """While something is dragged: callout arrows and note numbers keep up with their clouds."""
        now = {a.get("id"): a for a in d["new"] if a.get("id")}
        if not any(a["type"] in ("cloud", "polycloud") or a.get("cloud") for a in d["new"]): return
        F = G.follow([now.get(a.get("id"), a) for a in self.marks(n)], {a["id"]: a for a in d["old"] if a.get("id")}, now); d["also"] = [b for b in F if b.get("id") not in now]
        for b in F:
            if b.get("id") in now: now[b["id"]].update(b)
    def edge(self, p):
        r = self.viewport().rect(); v, h = self.verticalScrollBar(), self.horizontalScrollBar()
        if p.y() < 12: v.setValue(v.value()-14)
        if p.y() > r.height()-12: v.setValue(v.value()+14)
        if p.x() < 12: h.setValue(h.value()-14)
        if p.x() > r.width()-12: h.setValue(h.value()+14)
    def mouseReleaseEvent(self, e):
        d, self.drag = self.drag, None; c, self.cdown = self.cdown, None
        if c is not None and self.tool in CAD and self.cp and (e.position()-c).manhattanLength() > 8: self.mouse = e.position(); self.cad_point(*self.at(self.mouse, self.cp_page)); return
        if not d: return
        w = d["what"]; t = self.tool
        if w == "pan": self.cursor(); return
        n = d["page"]
        if w == "words": self.edit_unit(n, d["unit"]); return
        if w in ("omove", "osize"):
            if d["moved"]:
                o, b = d["o"], d["box"]; fx, fy = (b[2]/o[2] if o[2] > .01 else 1), (b[3]/o[3] if o[3] > .01 else 1); self.move_things((fx, 0, 0, fy, b[0]-o[0]*fx, b[1]-o[1]*fy), "Move" if w == "omove" else "Resize")
                if t == "edit" and self.ob: self.ob = None; self.picked.emit()
            elif d.get("again"):
                O = self.things(n).at(d["from"], 4/(self.z*UNIT), self.ob["ops"]); self.take(n, O or self.ob["ops"])
            self.viewport().update(); return
        if w == "field":
            if d.get("moved"): self.pdf.move_field(n, self.fsel[1], d["box"])
        elif w in ("move", "size", "point"):
            if d.get("moved"):
                for a in d["new"]:
                    if a["type"] in ("text", "callout") and w == "size":
                        side = d["knob"] in (3, 7); a["tall"] = a.get("tall", 0) if side else G.frame(a)[2]
                        if not (d["knob"] in (1, 5) and a.get("auto")): a.pop("auto", None)
                        G.grow(a)
                self.sel = self.pdf.set_marks(n, d["new"], d["old"]); self.picked.emit()
            elif d.get("edit"): self.edit_mark(n, copy.deepcopy(d["old"][0]), False)
        elif w == "band":
            b = d["band"]
            if t == "object" and (b[2]*self.z > 4 or b[3]*self.z > 4): O = self.things(n).within(b); self.take(n, O); O or self.pick([a["xref"] for a in self.marks(n) if inside(G.bounds(a), b)], n)
            elif b[2]*self.z > 4 or b[3]*self.z > 4: self.pick([a["xref"] for a in self.marks(n) if inside(G.bounds(a), b)], n)
        elif w == "text":
            if t in TEXTY or t == "redact":
                q = self.sel_quads(); self.textsel = []
                if q: self.add_quads(t, q)
                elif t in TEXTY: self.note.emit("There is no selectable text there. On a scanned page, run OCR first (Convert tab).")
        elif w == "draw": self.finish_draw(d, n, t)
        self.viewport().update()
    def add_quads(self, t, quads):
        items = [(n, self.new({"type": t, "quads": q}, n)) for n, q in quads.items()]; self.pdf.add_marks(items)
        if not self.app.keep_tool() and t != "redact": self.done_tool()
    def sel_quads(self):
        out = {}
        for n in {p for p, _ in self.textsel}:
            W = self.words(n); rows = {}
            for p, i in self.textsel:
                if p == n: rows.setdefault(W[i][2:], []).append(W[i][0])
            for bs in rows.values():
                b = G.bbox([c for q in bs for c in G.corners(q)]); tall = b[3] > b[2]*1.6 and len(bs) and bs[0][3] > bs[0][2]*1.3; c = G.corners(b); out.setdefault(n, []).append([c[1], c[2], c[3], c[0]] if tall else c)
        return out
    def sel_text(self):
        out, last = "", None
        for n, i in self.textsel:
            w = self.words(n)[i]; out += ("" if last is None else " " if last == w[2:] else "\n")+w[1]; last = w[2:]
        return out
    def finish_draw(self, d, n, t):
        f, g = d["from"], d["to"]; b = box2(f, g); small = max(b[2], b[3])*self.z < 4; k = self.k(n)
        if t == "pen": self.pdf.add_mark(n, d["mark"]); return
        if t == "eraser":
            if d["gone"]: self.pdf.remove_marks(n, d["gone"])
            return
        if t == "zoombox":
            if small: self.set_zoom(self.z*(.7 if QApplication.keyboardModifiers() & Qt.AltModifier else 1.4), self.mouse); return
            v = self.viewport(); self.fit = None; self.z = min(32, v.width()/b[2]/UNIT, v.height()/b[3]/UNIT)*.96; self.layout_pages(); self.show_box(n, b); self.zoom_changed.emit(); self.done_tool(); return
        if t in ("line", "arrow", "rect", "ellipse") or t in CLOUDY:
            if small or not d.get("mark"): return
            if t in CLOUDY[1:]:
                a = d["mark"]; a["id"] = uuid.uuid4().hex[:12]; self.pdf.add_mark(n, a); (self.add_callout if t == "cloudcall" else self.add_ref)(n, a); return
            self.add(d["mark"], n); return
        if t in ("check", "cross", "dot"):
            s = 14*k
            if small: b = [f[0]-s/2, f[1]-s/2, s, s]
            self.pdf.add_mark(n, self.new({"type": t, "box": b, "color": self.app.style("ink")["color"]}, n)); return
        if t in ("text", "callout"):
            if t == "callout":
                w = 170*k; h = 24*k; 
                if small: g = (f[0]+60*k, f[1]-70*k)
                pw, ph = self.pdf.size(n); x = min(max(2, g[0] if g[0] >= f[0] else g[0]-w), pw-w-2); a = self.new({"type": t, "box": [x, min(max(2, g[1]-h/2), ph-h-2), w, h], "tip": f}, n)
            else: a = self.new({"type": t, "box": [f[0], f[1]-9*k, 200*k, 20*k] if small else b}, n)
            self.edit_mark(n, a, True); return
        if t == "addtext": self.type_new(n, f) if small or b[2]*self.z < 24 else self.edit_mark(n, self.new({"type": "text", "box": b}, n), True); return
        if t == "redact":
            if not small: self.pdf.add_mark(n, self.new({"type": "redact", "quads": [G.corners(b)], "color": "#000000"}, n))
            return
        if t.startswith("f:"):
            kind = t[2:]
            if small: s = {"check": (13, 13), "radio": (13, 13), "list": (150, 60), "button": (90, 22), "sign": (190, 38)}.get(kind, (150, 20)); b = [f[0], f[1]-(s[1]/2 if s[1] < 30 else 0), *s]
            self.asked.emit("field", (n, kind, b)); return
        if not small: self.asked.emit(t, (n, b))
    def erase(self, n, p):
        for a in self.marks(n):
            if a["type"] == "pen" and any(near_path(p, s, 6/self.z+a.get("width", 1)) for s in a["strokes"]) or a["type"] == "other" and a.get("kind") == "Pencil" and G_in(a["box"], *p): self.drag["gone"].add(a["xref"])
    def end_points(self, drop=False):
        P, self.pts = self.pts, []; t = self.tool; need = {"count": 1, "polyline": 2, "perimeter": 2}.get(t, 3)
        while len(P) > 1 and G.dist(P[-1], P[-2])*self.z < 2: P.pop()
        if P and not drop and len(P) >= need:
            n = self.pts_page
            if t in ("perimeter", "area") and not self.pdf.scale_at(n, P[0]): self.asked.emit("scale", n)
            self.add(self.new({"type": t, "pts": P}, n), n)
        self.viewport().update()
    def mouseDoubleClickEvent(self, e):
        if self.pts: self.end_points(); return
        if self.cp: self.cad_finish() if not CAD[self.tool][1] else self.mousePressEvent(e); return
        h = self.at(e.position())
        if not h or e.button() != Qt.LeftButton: return
        if self.tool == "fields":
            f = self.field_at(h)
            if f: self.drag = None; self.asked.emit("fieldprops", (h[0], f))
            return
        if self.tool == "object" and not self.mark_at(h):
            f = self.field_at(h); self.drag = None
            if f: self.asked.emit("fieldprops", (h[0], f)); return
            u = self.unit_at(h)
            if u: self.take(h[0], []); self.edit_unit(h[0], u)
            return
        if self.tool in ("select", "object"):
            a = self.mark_at(h); self.drag = None
            if a and a["type"] in ("text", "callout"): self.edit_mark(h[0], copy.deepcopy(a), False)
            elif a and a["type"] == "ref": self.pick([a["xref"]], h[0]); self.edit_ref(h[0], copy.deepcopy(a))
            elif a and a["type"] == "notes":
                y = G.app(G.inv(G.frame(a)[0]), h[1:])[1]; P = G.notes_plan(a)[0]; self.edit_notes(h[0], a, min(P, key=lambda p: 0 if p[2] <= y <= p[2]+p[4] else min(abs(y-p[2]), abs(y-p[2]-p[4])))[0])
            elif a and a["type"] in ("scalebox", "scalearea"): self.asked.emit("rescale", (h[0], a))
            elif a: self.asked.emit("size" if a["type"] == "symbol" or a.get("cad") and a["type"] != "angle" or a["type"] == "length" else "comment", (h[0], a))
            else:
                w = self.word_at(h)
                if w is not None: self.textsel = [(h[0], w)]; self.viewport().update()
        else: self.mousePressEvent(e)
    def turn_page(self, way):
        """Single pages: the wheel roll goes on to the next page when this one has ended."""
        if "scroll" in self.mode: return
        n = self.cur+way*(2 if "two" in self.mode else 1)
        if 0 <= n < len(self.pdf): self.go(n, 0 if way > 0 else None); v = self.verticalScrollBar(); way < 0 and v.setValue(v.maximum())
    def wheelEvent(self, e):
        if bool(e.modifiers() & Qt.ControlModifier) != bool(self.app.cfg.get("wheel_zoom")) and not e.modifiers() & Qt.ShiftModifier: self.set_zoom(self.z*(1.0015**e.angleDelta().y()), e.position()); return
        if "scroll" not in self.mode:
            v = self.verticalScrollBar(); d = e.angleDelta().y()
            if d < 0 and v.value() == v.maximum() or d > 0 and v.value() == v.minimum():
                n = self.cur+(1 if d < 0 else -1)*(2 if "two" in self.mode else 1)
                if 0 <= n < len(self.pdf): self.go(n, 0 if d < 0 else None); d > 0 and v.setValue(v.maximum())
                return
        if e.modifiers() & Qt.ControlModifier: e = QWheelEvent(e.position(), e.globalPosition(), e.pixelDelta(), e.angleDelta(), e.buttons(), Qt.NoModifier, e.phase(), e.inverted())
        super().wheelEvent(e)
    def keyPressEvent(self, e):
        k = e.key(); v = self.verticalScrollBar(); step = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(k)
        if self.tool in CAD and self.cad_key(e): return
        if self.tool == "symbol" and k in (Qt.Key_R, Qt.Key_Space): self.app.turn_symbol(); self.viewport().update(); return
        if k == Qt.Key_Escape:
            if self.pts: self.pts = []
            elif self.drag: self.drag = None
            elif self.ob or self.tool == "object" and (self.sel or self.fsel): self.ob = self.fsel = None; self.pick([], 0)
            elif self.tool != "select": self.calib = False; self.done_tool()
            else: self.pick([], 0); self.textsel = []
            self.viewport().update()
        elif k in (Qt.Key_Return, Qt.Key_Enter) and self.pts: self.end_points()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            if self.pts: self.pts.pop(); self.viewport().update()
            else: self.delete_picked()
        elif step and self.ob: f = 10 if e.modifiers() & Qt.ShiftModifier else 1; self.move_things((1, 0, 0, 1, step[0]*f, step[1]*f))
        elif step and self.sel:
            f = (10 if e.modifiers() & Qt.ShiftModifier else 1); ms = [m for m in self.marks(self.sel_page) if m["xref"] in self.sel and not m.get("lock")]; new = copy.deepcopy(ms); locked = [q for q in self.sel if q not in {m["xref"] for m in ms}]; [G.transform(a, (1, 0, 0, 1, step[0]*f, step[1]*f)) for a in new]; self.sel = (self.pdf.set_marks(self.sel_page, new, ms) if new else [])+locked
        elif k == Qt.Key_PageDown or step == (1, 0) and self.horizontalScrollBar().maximum() == 0: self.go(self.cur+(2 if "two" in self.mode else 1))
        elif k == Qt.Key_PageUp or step == (-1, 0) and self.horizontalScrollBar().maximum() == 0: self.go(self.cur-(2 if "two" in self.mode else 1))
        elif k == Qt.Key_Home: self.go(0)
        elif k == Qt.Key_End: self.go(len(self.pdf)-1)
        elif k == Qt.Key_Space: v.setValue(v.value()+int(v.pageStep()*.9))
        elif k == Qt.Key_Tab and self.fields(self.cur): self.next_field(None, 1)
        else: super().keyPressEvent(e)
    def leaveEvent(self, e): self.spot = None; self.viewport().update()
    def focusNextPrevChild(self, fwd): return False
    def delete_picked(self):
        if self.ob: self.move_things(None, "Delete")
        elif self.fsel: n, x = self.fsel; self.fsel = None; self.pdf.delete_field(n, x)
        elif self.sel:
            keep = [m["xref"] for m in self.marks(self.sel_page) if m["xref"] in self.sel and m.get("lock")]; s = [q for q in self.sel if q not in keep]; self.sel = []
            if s: self.pdf.remove_marks(self.sel_page, s)
            if keep: self.note.emit("Locked items stay. Right-click one and untick Locked in place first.")
            self.picked.emit()

    # ------------------------------------------------------------ typing on the page
    def place_editors(self):
        if self.editor and hasattr(self.editor, "place"): self.editor.place()
        if self.fedit: self.fedit.place()
    def finish_edit(self):
        if self.editor: ed, self.editor = self.editor, None; ed.finish()
    def open_editor(self, text, place, css, done, one=False, mark=False):
        """one: a single line, so Enter finishes. Everywhere else Enter starts a new line. mark: start with all the words picked."""
        def end(t): self.editor = None; done(t); self.setFocus()
        ed = Editor(self, end); ed.one = one; ed.setPlainText(text); ed.css = css; ed.setStyleSheet(css); ed.place = place.__get__(ed); ed.place(); ed.textChanged.connect(lambda: ed.place()); ed.show(); ed.setFocus(); ed.selectAll() if text and (one or mark) else ed.moveCursor(ed.textCursor().MoveOperation.End); self.editor = ed; spell.watch(ed); return ed
    def edit_mark(self, n, a, new):
        def place(ed):
            if a.get("auto"): a["text"] = ed.toPlainText(); G.grow(a)
            s = self.z*UNIT; b = self.to_view(n, a["box"]); f = G.screen_font(G.face(a), max(6, round(a["size"]*s))); dress(ed, f); p = G.PAD*a.get("k", 1)*s; ed.document().setDocumentMargin(p); lines = max(1, len(G.wrap(ed.toPlainText() or "x", max(20, a["box"][2]-2*G.PAD*a.get("k", 1)), a["size"], G.face(a)))); room = max([ed.fontMetrics().horizontalAdvance(l) for l in ed.toPlainText().split("\n")]+[0])+2*p+10 if a.get("auto") and b.width() < a["auto"]*s-1 else 0; ed.setGeometry(int(b.x()), int(b.y()), int(max(b.width()+2, room, 60 if a.get("auto") else 0)), int(max(b.height(), lines*max(a["size"]*G.LH*s, ed.fontMetrics().lineSpacing())+2*p+4)))
        def done(t):
            if t is not None and t.strip():
                if new and not a.get("auto") and a["type"] == "text": a.setdefault("tall", a["box"][3])
                a["text"] = t.rstrip(); G.grow(a)
                if new:
                    if G.clean(a["text"]) != a["text"].replace("\t", "    ") and a["type"] == "text" and not re.search("[\u2032\u2033\u2300\u2205]", a["text"]): self.write(n, a); return   # letters a text box can't show
                    self.add(a, n); self.app.tip("textbox", "Drag the box to move it. Drag a handle to resize it: the words keep their size. Click it again to change the words.")
                else: self.sel = self.pdf.set_marks(n, [a], [a]); self.picked.emit()
            elif new: self.app.keep_tool() or self.done_tool()
            elif t is not None: self.sel = []; self.pdf.remove_marks(n, [a["xref"]]); self.picked.emit()
            self.viewport().update()
        if a.get("rot"): self.asked.emit("rottext", (n, a, new, done)); return
        def take(key, v): a[key] = v*a.get("k", 1) if key == "size" else v
        self.open_editor(a["text"], place, f"QPlainTextEdit{{padding:0;border-radius:0;background:#fffef4;color:{a['color']};border:1px solid {theme.C['accent']}}}", done); self.editor.take = take
    def write(self, n, a):
        """Words with letters the text box fonts lack go into the page itself, which can hold any font."""
        msg = self.pdf.add_text(n, (a["box"][0], a["box"][1]), a["text"], a["size"], a["color"], a.get("font"), a.get("bold"), a.get("ital")); msg and self.note.emit(msg)
        if not self.app.keep_tool(): self.app.run("t:object"); L = self.things(n); self.take(n, L.objects[-1]["ops"] if L.objects else [])
    def add_callout(self, n, c):
        """A text box for this cloud, with an arrow that finds the cloud by itself."""
        k = self.k(n); w, h, g = 170*k, 24*k, 34*k; x, y, cw, ch = G.bounds(c); W, H = self.pdf.size(n); m = 4*k
        P = [(x+cw+g, y-h-g*.4), (x-w-g, y-h-g*.4), (x+cw+g, y+ch+g*.4), (x-w-g, y+ch+g*.4), (x+cw+g, y+ch/2-h/2), (x-w-g, y+ch/2-h/2), (x+cw/2-w/2, y-h-g), (x+cw/2-w/2, y+ch+g)]
        p = next((p for p in P if p[0] >= m and p[1] >= m and p[0]+w <= W-m and p[1]+h <= H-m), (min(max(m, x+cw/2-w/2), W-w-m), min(max(m, y+m), H-h-m))); b = [*p, w, h]
        self.edit_mark(n, self.new({"type": "callout", "box": b, "tip": G.touch(c, b), "cloud": c["id"], "color": c["color"]}, n), True)
    def add_ref(self, n, c):
        """A numbered hexagon for this cloud. The number is typed right away."""
        k = self.k(n); w = 27*k; h = w*.866; x, y, cw, ch = G.bounds(c); W, H = self.pdf.size(n); b = [min(max(2, x+cw+4*k), W-w-2), min(max(2, y-h*.7), H-h-2), w, h]
        self.edit_ref(n, self.new({"type": "ref", "box": G.near_cloud(c, b), "cloud": c["id"], "color": c["color"], "text": self.pdf.next_number(n)}, n), True)
    def edit_ref(self, n, a, new=False):
        def place(ed):
            s = self.z*UNIT; b = self.to_view(n, a["box"]); f = QFont("Arial"); f.setBold(True); f.setPixelSize(max(9, round(a["box"][3]*.56*s))); dress(ed, f); h = max(b.height(), ed.fontMetrics().height()+4); w = max(b.width(), ed.fontMetrics().horizontalAdvance("00")+12); c = b.center(); ed.setGeometry(int(c.x()-w/2), int(c.y()-h/2), int(w), int(h))
        def only():
            t = ed.toPlainText(); d = re.sub(r"\D", "", t)[:2]
            if d != t: ed.setPlainText(d); ed.moveCursor(ed.textCursor().MoveOperation.End)
        def done(t):
            t = str(int(t)) if t and t.isdigit() else ""
            if t in ("", "0"):
                if t == "0" or not new and t is not None: self.note.emit("Type a number from 1 to 99.")
                if new and not self.app.keep_tool(): self.done_tool()
            elif new:
                had = any(r["n"] == t for m in self.marks(n) if m["type"] == "notes" for r in m["rows"]); a["text"] = t; self.add(a, n); self.note.emit(f"Note {t} is already in the notes box, so this points to the same line." if had else f"Note {t} was added to the notes box. Press Write note to explain it.")
            elif t != a["text"]: self.pick([self.pdf.renumber(n, a, t)], n)
            self.viewport().update()
        ed = self.open_editor(a["text"], place, f"QPlainTextEdit{{padding:0;border-radius:0;background:#ffffff;color:{a['color']};border:1.5px solid {theme.C['accent']}}}", done, True); o = ed.document().defaultTextOption(); o.setAlignment(Qt.AlignCenter); ed.document().setDefaultTextOption(o); ed.textChanged.connect(only); return ed
    def write_note(self, n, num):
        """Go to the line of this number in the page's notes box and type there."""
        a = next((m for m in self.marks(n) if m["type"] == "notes"), None)
        if not a: r = next((m for m in self.marks(n) if m["type"] == "ref" and m["text"] == num), None); r and self.pdf.renumber(n, r, num); a = next((m for m in self.marks(n) if m["type"] == "notes"), None)
        i = next((i for i, r in enumerate(a["rows"]) if r["n"] == num), None) if a else None
        if i is None: return
        if self.z*UNIT*a["size"] < 9: self.fit = None; self.z = min(4, 13/UNIT/a["size"]); self.layout_pages(); self.zoom_changed.emit()
        self.show_box(n, a["box"]); self.pick([a["xref"]], n); self.edit_notes(n, a, i)
    def edit_notes(self, n, a, i):
        """Type in one line of a notes box, or in its title when i is None. Tab goes to the next line."""
        a = copy.deepcopy(a); big = 1.25 if i is None else 1
        def spot(): return next(p for p in G.notes_plan(a)[0] if p[0] == i)
        def place(ed):
            _, x, y, w, h, _ = spot(); m = G.frame(a)[0]; s = self.z*UNIT; z = a["size"]*big; b = self.to_view(n, G.bbox([G.app(m, p) for p in G.corners((x, y, w, h))])); f = G.screen_font(G.face(a, i is None), max(7, round(z*s))); dress(ed, f); ed.document().setDocumentMargin(1); L = max(1, len(G.wrap(ed.toPlainText() or "x", w*.985, z, G.face(a, i is None)))); hh = max(h*s, L*ed.fontMetrics().lineSpacing()+6); ed.setGeometry(int(b.x())-3, int(b.y())-3, int(w*s if not a.get("rot", 0) % 180 else max(b.width(), 160))+8, int(hh)+4)
        def done(t):
            if t is not None:
                t = t.strip()
                if i is None: new = {**a, "title": t or "NOTES:"}
                else: new = {**a, "rows": [{**r, "t": t} if j == i else r for j, r in enumerate(a["rows"])]}
                if new["title"] != a["title"] or new["rows"] != a["rows"]: self.sel = self.pdf.set_marks(n, [G.fit_notes(new)], [a]); self.sel_page = n; self.picked.emit()
            self.viewport().update()
        def more():
            b = next((m for m in self.marks(n) if m["type"] == "notes"), None); j = 0 if i is None else i+1
            if b and j < len(b["rows"]): self.edit_notes(n, b, j)
        ed = self.open_editor(a["title"] if i is None else a["rows"][i]["t"], place, f"QPlainTextEdit{{padding:0;border-radius:0;background:#fffef4;color:{a['color']};border:1px solid {theme.C['accent']}}}", done, i is None, True); ed.next = more; ed.moveCursor(ed.textCursor().MoveOperation.End) if i is not None else None; return ed
    def edit_unit(self, n, u):
        """Edit the words that are already in the page."""
        look = {}; name = fonts.known(u["font"]); b0, i0 = style_of(u["font"], u["flags"])
        def place(ed):
            s = self.z*UNIT; b = self.to_view(n, u["box"]); px = max(7, round(look.get("size", u["size"])*s)); B, I = look.get("bold", b0), look.get("ital", i0); f = fonts.qfont(look.get("font", name), px, B, I)
            if not look.get("font") and name is None: f = QFont("Times New Roman" if u["flags"] & 4 else "Arial"); f.setPixelSize(px); f.setBold(B); f.setItalic(I)
            dress(ed, f); m = ed.fontMetrics(); text = ed.toPlainText()
            if len(u["lines"]) == 1: ed.setLineWrapMode(QPlainTextEdit.NoWrap); w = max(b.width(), m.horizontalAdvance(text))+16; h = m.lineSpacing()+4
            if len(u["lines"]) == 1: h = m.lineSpacing()*(1+text.count("\n"))+4
            else: w = b.width()+14; h = max(b.height(), m.lineSpacing()*(1+text.count("\n")+sum(m.horizontalAdvance(l)//max(1, int(b.width())) for l in text.split("\n"))))+8
            if u["angle"]: w = max(w, m.horizontalAdvance(text)+16)
            ed.setGeometry(int(b.x())-3, int(b.y())-1, int(w), int(h))
        def done(t):
            self.hover = None
            if t is not None and (t != u["text"] or look):
                msg = self.pdf.replace_text(n, u, t, **look); msg and self.note.emit(msg)
        def take(key, v): look[key] = v*self.k(n) if key == "size" else v
        self.open_editor(u["text"], place, f"QPlainTextEdit{{padding:0;border-radius:0;background:#ffffff;color:{u['color'] if QColor(u['color']).lightness() < 215 else '#111111'};border:1px solid {theme.C['accent']}}}", done, mark=len(u["lines"]) == 1); self.editor.take = take; self.editor.now = lambda: {"font": look.get("font", name), "bold": look.get("bold", b0), "ital": look.get("ital", i0), "size": look.get("size", u["size"])/self.k(n), "color": look.get("color", u["color"])}; self.picked.emit()
    def type_new(self, n, at):
        """Click and type: a text box that is as wide as its words until it is resized."""
        W = self.pdf.size(n)[0]; k = self.k(n); at = (max(2, min(at[0], W-90*k)), at[1]); a = self.new({"type": "text", "box": [at[0], at[1], 10, 10]}, n); a["auto"] = W-at[0]-4; G.grow(a); self.edit_mark(n, a, True)

    # ------------------------------------------------------------ form fields: click and type, click and choose
    def close_field(self):
        if self.fedit: f, self.fedit = self.fedit, None; f.commit(); f.hide(); f.deleteLater()
    def use_field(self, n, f, p=None):
        self.close_field(); self.sel = []; k = f["kind"]
        if k in ("check", "radio"):
            on = f["state"] not in ("Off", "", "null"); self.pdf.set_field(n, f["xref"], not on if k == "check" else True); return
        if k == "sign": self.asked.emit("signfield", (n, f)); return
        if k == "button" or k == "other": self.asked.emit("button", (n, f)); return
        if k == "text" and "AFDate" in (f.get("fmt") or "") and not f["value"]: self.asked.emit("datefield", (n, f)); return
        val = f["value"] or ""
        if k == "combo": w = QComboBox(self.viewport()); w.addItems(([""] if "" not in f["choices"] else [])+f["choices"]); w.setEditable(f["edit"]); w.setCurrentText(val) if f["edit"] or val in f["choices"] else None; get = w.currentText
        elif k == "list": w = QListWidget(self.viewport()); w.addItems(f["choices"]); m = w.findItems(val, Qt.MatchExactly); m and w.setCurrentItem(m[0]); get = lambda: w.currentItem().text() if w.currentItem() else val; w.itemClicked.connect(lambda _: QTimer.singleShot(0, self.close_field))
        elif f["multi"]: w = QPlainTextEdit(self.viewport()); w.setPlainText(val); w.document().setDocumentMargin(1); get = w.toPlainText
        else: w = QLineEdit(self.viewport()); w.setText(val); f["max"] and w.setMaxLength(f["max"]); f["password"] and w.setEchoMode(QLineEdit.Password); w.selectAll(); get = w.text; w.returnPressed.connect(lambda: self.next_field(f, 1))
        if k == "text" and not f["password"] or k == "combo" and f["edit"]: spell.watch(w)
        w.setObjectName("live"); w.field = (n, f); w.dead = False
        def place():
            b = self.to_view(n, f["box"]); s = self.z*UNIT; ft = QFont("Arial"); ft.setPixelSize(max(7, round((f["size"] or min(12, f["box"][3]*.62))*s))); dress(w, ft); w.setGeometry(b.adjusted(-1, -1, 1, 1).toRect())
        def commit():
            if w.dead: return
            w.dead = True; v = get()
            if v != val: self.pdf.set_field(n, f["xref"], v)
        w.place, w.commit = place, commit; w.installEventFilter(self); place(); w.show(); w.setFocus(); self.fedit = w
        if k == "combo": w.activated.connect(lambda _: QTimer.singleShot(0, self.close_field)); QTimer.singleShot(0, w.showPopup)
    def next_field(self, f, step):
        n = self.cur if f is None else self.fedit.field[0] if self.fedit else self.cur; self.close_field(); L = [(p, x) for p in range(len(self.pdf)) for x in self.fields(p) if x["kind"] in ("text", "combo", "list") and not x["readonly"]]
        if not L: return
        i = next((i for i, (p, x) in enumerate(L) if f and p == n and x["name"] == f["name"] and x["box"] == f["box"]), None); i = next((i for i, (p, _) in enumerate(L) if p >= n), 0) if i is None else (i+step) % len(L); p, x = L[i]; r = self.rect(p)
        if not r or not QRectF(self.viewport().rect()).contains(self.to_view(p, x["box"]).center()): self.show_box(p, x["box"])
        x["kind"] in ("text", "combo", "list") and self.use_field(p, x)
    def eventFilter(self, o, e):
        if o is self.fedit:
            if e.type() == QEvent.KeyPress:
                if e.key() in (Qt.Key_Tab, Qt.Key_Backtab): self.next_field(o.field[1], 1 if e.key() == Qt.Key_Tab else -1); return True
                if e.key() == Qt.Key_Escape: o.dead = True; self.close_field(); self.setFocus(); return True
            if e.type() == QEvent.FocusOut and e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason): QTimer.singleShot(0, lambda w=o: self.close_field() if self.fedit is w and not (isinstance(w, QComboBox) and w.view().isVisible()) and not w.isAncestorOf(QApplication.focusWidget() or self) else None)
        return super().eventFilter(o, e)
    def dragEnterEvent(self, e): e.acceptProposedAction() if e.mimeData().hasUrls() else None
    def dragMoveEvent(self, e): e.acceptProposedAction()
    def dropEvent(self, e): self.asked.emit("drop", [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])


def dress(w, f):
    """Give a box the font of the page. The window's style sheet would win over a plain setFont."""
    css = f"font-family:'{f.family()}';font-size:{f.pixelSize()}px;font-weight:{700 if f.bold() else 400};font-style:{'italic' if f.italic() else 'normal'};"; base = getattr(w, "css", None); css = base[:-1]+";"+css+"}" if base else "#live{"+css+"}"
    if css != w.styleSheet(): w.setStyleSheet(css)
    w.setFont(f)


def G_in(b, x, y): return b[0] <= x <= b[0]+b[2] and b[1] <= y <= b[1]+b[3]
def inside(a, b): return a[0] >= b[0] and a[1] >= b[1] and a[0]+a[2] <= b[0]+b[2] and a[1]+a[3] <= b[1]+b[3]
def box2(p, q): return [min(p[0], q[0]), min(p[1], q[1]), abs(p[0]-q[0]), abs(p[1]-q[1])]
def point_in(quad, p):
    s = [(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) for a, b in zip(quad, quad[1:]+quad[:1])]; return all(v >= 0 for v in s) or all(v <= 0 for v in s)
def near_path(p, pts, t):
    for a, b in zip(pts, pts[1:] or pts):
        d = G.dist(a, b); u = 0 if not d else max(0, min(1, ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/d/d))
        if G.dist(p, (a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u)) <= t: return True
    return False
