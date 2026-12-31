"""The windows of the page tools: a large picture of the pages concerned, with arrows, a strip of all pages, and the choices beside it."""
import os, re
import fitz
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractScrollArea, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QSpinBox, QToolButton, QToolTip, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
from . import sheets
from .dialogs import OrderBox
from .icons import icon
from .look import face
from .theme import C, clear

many = lambda n, w="page": f"{n} {w}{'' if n == 1 else 's'}"


def spell_out(ns):
    """[6, 0, 1] -> '7, 1-2', in the order given."""
    out = []
    for n in ns:
        if out and out[-1][1] == n-1: out[-1][1] = n
        else: out.append([n, n])
    return ", ".join(str(a+1) if a == b else f"{a+1}-{b+1}" for a, b in out)


class Source:
    """Pages that can be shown: the open file, or one that is about to come in."""
    def __init__(self, doc, name="", names=None): self.doc, self.name, self.names = doc, name, names; self.sizes = {}; self.lists = {}; self.pics = {}
    def __len__(self): return self.doc.page_count
    def size(self, n, turn=0):
        if n not in self.sizes: r = self.doc[n].rect; self.sizes[n] = (r.width, r.height)
        w, h = self.sizes[n]; return (h, w) if turn % 180 else (w, h)
    def list(self, n, bare):
        k = (n, bare)
        if k not in self.lists:
            if len(self.lists) > 12: self.lists.pop(next(iter(self.lists)))
            self.lists[k] = self.doc[n].get_displaylist(annots=0 if bare else 1)
        return self.lists[k]
    def picture(self, n, f, turn=0, bare=False):
        k = (n, round(f, 4), turn, bare)
        if k not in self.pics:
            if len(self.pics) > 24: self.pics.pop(next(iter(self.pics)))
            pm = self.list(n, bare).get_pixmap(matrix=fitz.Matrix(f, f)*fitz.Matrix(turn), colorspace=fitz.csRGB, alpha=0); self.pics[k] = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy()
        return self.pics[k]


class Card:
    """One page in the large picture."""
    def __init__(self, src, n, title="", turn=0, bare=False, mark=None): self.src, self.n, self.title, self.turn, self.bare, self.mark = src, n, title, turn, bare, mark


class Big(QWidget):
    """The large picture. A click looks closer, and moving the mouse then moves over the page."""
    CLOSER = 3
    stepped = Signal(int); boxed = Signal(list)
    def __init__(self): super().__init__(); self.picking = False; self.corner = self.now = None; self.at = QRectF(); self.k = 1; self.setMinimumSize(360, 270); self.setMouseTracking(True); self.cards = []; self.empty = ""; self.close_up = False; self.eye = (.5, .5); self.setCursor(Qt.PointingHandCursor); self.setAccessibleName("Page preview")
    def show_cards(self, cards, empty=""): self.cards, self.empty = cards, empty; self.close_up = self.close_up and bool(cards); self.update()
    def wheelEvent(self, e): d = e.angleDelta().y(); d and self.stepped.emit(-1 if d > 0 else 1); e.accept()
    def mousePressEvent(self, e):
        if self.picking and e.button() == Qt.LeftButton and self.cards: self.corner = self.now = e.position(); return
        if e.button() == Qt.LeftButton and self.cards: self.close_up = not self.close_up; self.look(e.position()); self.update()
    def mouseMoveEvent(self, e):
        if self.corner is not None: self.now = e.position(); self.update()
        elif self.close_up: self.look(e.position()); self.update()
    def mouseReleaseEvent(self, e):
        if self.corner is None: return
        r = QRectF(self.corner, e.position()).normalized().intersected(self.at); self.corner = None; self.update()
        if r.width() > 4 and r.height() > 4: self.pick(False); self.boxed.emit([(r.x()-self.at.x())/self.k, (r.y()-self.at.y())/self.k, r.width()/self.k, r.height()/self.k])
    def pick(self, on):
        """The next drag marks a place on the page."""
        self.picking = on; self.close_up = False; self.setCursor(Qt.CrossCursor if on else Qt.PointingHandCursor); self.update()
    def look(self, p): w = self.width()/max(1, len(self.cards)); self.eye = (min(1, max(0, ((p.x() % w)/w-.12)/.76)), min(1, max(0, (p.y()/self.height()-.12)/.76)))
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); all_ = QRectF(self.rect()); q.setPen(Qt.NoPen); q.setBrush(QColor(C["soft"])); q.drawRoundedRect(all_, 12, 12)
        if not self.cards: q.setPen(QColor(C["dim"])); q.setFont(face(15)); q.drawText(self.rect().adjusted(24, 0, -24, 0), Qt.AlignCenter | Qt.TextWordWrap, self.empty); return
        clip = QPainterPath(); clip.addRoundedRect(all_, 12, 12); q.setClipPath(clip); d = self.devicePixelRatioF(); cw = self.width()/len(self.cards)
        for i, c in enumerate(self.cards):
            top = 34 if c.title else 0; W, H = c.src.size(c.n, c.turn); k = min((cw-44)/W, (self.height()-40-top)/H); a = QRectF(i*cw, top, cw, self.height()-top)
            if self.close_up: k *= self.CLOSER
            w, h = W*k, H*k; x = a.x()+(a.width()-w)/2 if w <= a.width() else a.x()+20-(w+40-a.width())*self.eye[0]; y = a.y()+(a.height()-h)/2 if h <= a.height() else a.y()+20-(h+40-a.height())*self.eye[1]; R = QRectF(x, y, w, h); q.save(); q.setClipRect(a, Qt.IntersectClip); q.setPen(Qt.NoPen)
            for j in range(8, 0, -1): q.setBrush(QColor(24, 34, 66, 7)); q.drawRoundedRect(R.adjusted(-j, -j+3, j, j+3), j, j)
            q.setBrush(Qt.white); q.drawRect(R); q.drawImage(R, c.src.picture(c.n, k*d, c.turn, c.bare)); self.at, self.k = R, k
            if c.mark: b = c.mark; f = QColor(C["accent"]); f.setAlpha(45); q.setBrush(f); q.setPen(QPen(QColor(C["accent"]), 2)); q.drawRoundedRect(QRectF(R.x()+b[0]*k, R.y()+b[1]*k, b[2]*k, b[3]*k).adjusted(-4, -4, 4, 4), 4, 4)
            q.restore()
            if c.title: q.setPen(QColor(C["dim"])); q.setFont(face(14, 600)); r = QRectF(i*cw+12, 8, cw-24, 24); q.drawText(r, Qt.AlignCenter, q.fontMetrics().elidedText(c.title, Qt.ElideMiddle, int(r.width())))


class Viewer(QWidget):
    """The large picture with its arrows and a line that says which page it is."""
    moved = Signal(int)
    def __init__(self):
        super().__init__(); v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8); self.big = Big(); v.addWidget(self.big, 1); h = QHBoxLayout(); h.setSpacing(6); v.addLayout(h); self.at = 0; self.count = 0; self.jump = None
        def arrow(ic, tip, k): b = QToolButton(); b.setIcon(icon(ic, 20)); b.setToolTip(tip); b.setAccessibleName(tip); b.clicked.connect(lambda: self.step(k)); return b
        self.back, self.next = arrow("left", "Previous page", -1), arrow("right", "Next page", 1); self.label = QLabel(alignment=Qt.AlignCenter); self.label.setMinimumWidth(230); h.addStretch(); h.addWidget(self.back); h.addWidget(self.label); h.addWidget(self.next); h.addStretch(); self.big.stepped.connect(self.step)
    def step(self, k): self.jump(k) if self.jump else self.go(self.at+k)
    def go(self, i): self.at = max(0, min(self.count-1, i)); self.moved.emit(self.at)
    def show_(self, cards, text, count, empty=""): self.count = count; self.big.show_cards(cards, empty); self.label.setText(text); self.back.setEnabled(self.at > 0); self.next.setEnabled(self.at < count-1)


class Strip(QAbstractScrollArea):
    """Every page, small, in a row. The tick on a page chooses it; a click on the page looks at it."""
    looked, ticked, reached = Signal(int), Signal(int), Signal(int)
    W, H = 82, 104
    def __init__(self, src):
        super().__init__(); self.src = src; self.chosen = set(); self.cur = -1; self.groups = {}; self.ticks = True; self.turn = 0; self.pics = {}; self.setFixedHeight(self.H+18); self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.setFrameShape(QAbstractScrollArea.NoFrame); self.viewport().setAutoFillBackground(False); self.viewport().setMouseTracking(True); self.setFocusPolicy(Qt.NoFocus); self.make = QTimer(self, singleShot=True, interval=0, timeout=self.draw_one); self.horizontalScrollBar().setSingleStep(self.W)
    def resizeEvent(self, e): b = self.horizontalScrollBar(); b.setRange(0, max(0, len(self.src)*self.W-self.viewport().width())); b.setPageStep(self.viewport().width())
    def wheelEvent(self, e): d = e.angleDelta(); b = self.horizontalScrollBar(); b.setValue(b.value()-round((d.y() or d.x())/120*self.W)); e.accept()
    def seen(self): x = self.horizontalScrollBar().value(); return range(max(0, x//self.W), min(len(self.src), (x+self.viewport().width())//self.W+1))
    def box(self, n): return QRectF(n*self.W-self.horizontalScrollBar().value(), 0, self.W, self.H)
    def tick_box(self, n): b = self.box(n); return QRectF(b.right()-27, 5, 20, 20)
    def show_(self, chosen, cur, groups=None, ticks=True):
        moved = cur != self.cur; self.chosen, self.cur, self.groups, self.ticks = set(chosen), cur, groups or {}, ticks; b = self.horizontalScrollBar()
        if moved and cur >= 0 and self.viewport().width() > self.W:
            r = self.box(cur)
            if r.left() < self.W/2 or r.right() > self.viewport().width()-self.W/2: b.setValue(int(cur*self.W-(self.viewport().width()-self.W)/2))
        self.viewport().update()
    def draw_one(self):
        """Pictures are made one at a time, so a large drawing set never holds up the window."""
        n = next((i for i in self.seen() if i not in self.pics), None)
        if n is None: return
        w, h = self.src.size(n); f = min(60/w, 72/h)*self.devicePixelRatioF(); pm = self.src.doc[n].get_pixmap(matrix=fitz.Matrix(f, f), colorspace=fitz.csRGB, alpha=0); self.pics[n] = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy(); self.viewport().update(); self.make.start()
    def paintEvent(self, e):
        q = QPainter(self.viewport()); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); d = self.devicePixelRatioF()
        for n in self.seen():
            b = self.box(n); on = n in self.chosen; g = self.groups.get(n); q.setPen(Qt.NoPen)
            if g is not None:   # the files of a split, told apart by their shade
                first, last = self.groups.get(n-1) != g, self.groups.get(n+1) != g; q.setBrush(QColor(C["tint2" if g % 2 else "tint"])); q.drawRoundedRect(b.adjusted(3 if first else -8, 1, -3 if last else 8, -1), 8, 8) if first and last else (q.save(), q.setClipRect(b), q.drawRoundedRect(b.adjusted(3 if first else -12, 1, -3 if last else 12, -1), 8, 8), q.restore())
            elif n == self.cur: q.setBrush(QColor(C["tint"])); q.drawRoundedRect(b.adjusted(3, 1, -3, -1), 8, 8)
            w, h = self.src.size(n); k = min(60/w, 72/h); r = QRectF(b.center().x()-w*k/2, 8+(72-h*k)/2, w*k, h*k); q.setOpacity(1 if on or g is not None else .5); q.setBrush(Qt.white); q.drawRect(r)
            if n in self.pics: q.drawImage(r, self.pics[n])
            q.setBrush(Qt.NoBrush); q.setPen(QPen(QColor(C["accent"] if n == self.cur else C["faint"]), 2 if n == self.cur else 1)); q.drawRect(r); q.setOpacity(1); q.setPen(QColor(C["accent"] if n == self.cur else C["dim"])); q.setFont(face(12, 600 if n == self.cur else 400)); q.drawText(QRectF(b.x(), 83, b.width(), 18), Qt.AlignCenter, str(n+1))
            if self.ticks:
                t = self.tick_box(n); q.setPen(QPen(QColor(C["accent"] if on else C["faint"]), 1.4)); q.setBrush(QColor(C["accent"] if on else C["card"])); q.drawRoundedRect(t, 5, 5)
                if on: q.setPen(QPen(QColor(C["onaccent"]), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); q.drawPolyline([QPointF(t.x()+5, t.y()+10.5), QPointF(t.x()+8.8, t.y()+14), QPointF(t.x()+15, t.y()+6.5)])
        if any(n not in self.pics for n in self.seen()): self.make.start()
    def at(self, p): n = int((p.x()+self.horizontalScrollBar().value())//self.W); return n if 0 <= n < len(self.src) and p.y() < self.H else -1
    def mousePressEvent(self, e):
        n = self.at(e.position())
        if n < 0 or e.button() != Qt.LeftButton: return
        if self.ticks and e.modifiers() & Qt.ShiftModifier: self.reached.emit(n)
        elif self.ticks and (e.modifiers() & Qt.ControlModifier or self.tick_box(n).adjusted(-5, -5, 7, 5).contains(e.position())): self.ticked.emit(n)
        else: self.looked.emit(n)
    def mouseMoveEvent(self, e):
        n = self.at(e.position()); on = n >= 0 and self.ticks and self.tick_box(n).adjusted(-5, -5, 7, 5).contains(e.position()); QToolTip.showText(e.globalPosition().toPoint()+QPoint(0, 12), ("Leave this page out" if n in self.chosen else "Choose this page") if on else "", self)


class PagesField(QWidget):
    """Page numbers to type, with a menu of quick choices."""
    changed = Signal()
    def __init__(self, src, cur, ranges):
        super().__init__(); self.src, self.cur, self.ranges = src, cur, ranges; h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6); self.e = QLineEdit(); self.e.setPlaceholderText("1-3, 7"); h.addWidget(self.e, 1); b = QToolButton(objectName="choose"); b.setText("Choose"); b.setPopupMode(QToolButton.InstantPopup); b.setToolTip("Quick choices"); h.addWidget(b); m = QMenu(b); b.setMenu(m); self.e.textChanged.connect(self.changed); wide = lambda n: src.size(n)[0] > src.size(n)[1]; self.quick = {}
        for t, f in (("All pages", lambda: range(len(src))), (f"The page on screen, {cur+1}" if cur is not None else None, lambda: [cur]), ("Odd pages", lambda: range(0, len(src), 2)), ("Even pages", lambda: range(1, len(src), 2)), ("Wide pages", lambda: [n for n in range(len(src)) if wide(n)]), ("Tall pages", lambda: [n for n in range(len(src)) if not wide(n)]), ("From this page to the end", lambda: range(cur, len(src))) if cur is not None else (None, None), ("The other pages instead", lambda: [n for n in range(len(src)) if n not in set(self.pages())]), ("Backward order", lambda: self.pages()[::-1])):
            if t: a = m.addAction(t); a.triggered.connect(lambda _=0, f=f: self.put(list(f()))); self.quick[t] = a
    def pages(self): t = self.e.text().strip(); return (self.ranges(t, len(self.src)) or []) if t else []
    def put(self, ns): self.e.setText("all" if ns and list(ns) == list(range(len(self.src))) else spell_out(ns))
    def flip(self, n):
        ns = self.pages()
        if n in ns: ns.remove(n)
        elif ns == sorted(ns): ns = sorted(ns+[n])
        else: ns.append(n)
        self.put(ns)


def combo(L):
    c = QComboBox(); [c.addItem(t, k) for t, k in L]; c.setMinimumWidth(220); return c
def value(w):
    return w.currentData() if isinstance(w, QComboBox) else w.value() if isinstance(w, QSpinBox) else w.isChecked() if isinstance(w, QCheckBox) else w.e.text() if isinstance(w, PagesField) else w.text()
def set_value(w, v):
    if isinstance(w, QComboBox): w.setCurrentIndex(w.findData(v))
    elif isinstance(w, QSpinBox): w.setValue(v)
    elif isinstance(w, QCheckBox): w.setChecked(v)
    elif isinstance(w, PagesField): w.e.setText(v)
    else: w.setText(v)


MARKS = [("Keep as they are", "keep"), ("Make them part of the page", "flat"), ("Leave them out", "out")]
TURNS = [("As they are", 0), ("Turn right", 90), ("Turn left", 270), ("Upside down", 180)]


class PageBox(QDialog):
    """What the page tools share. Each tool adds its own choices, and says which pages the arrows go through."""
    title = ok = hint = ""
    def __init__(self, win, src, ranges, chosen=(), cur=None):
        super().__init__(win); self.src, self.ranges, self.cur = src, ranges, cur; self.setWindowTitle(self.title); room = (win.screen() if win else self.screen()).availableSize(); self.resize(min(1020, room.width()-40), min(700, room.height()-60)); self.ws = {}; self.live = False; self.peek = None
        o = QHBoxLayout(self); o.setContentsMargins(24, 22, 26, 22); o.setSpacing(26); l = QVBoxLayout(); l.setSpacing(10); o.addLayout(l, 1); self.view = Viewer(); l.addWidget(self.view, 1); self.view.moved.connect(self.walked); self.strip = Strip(src); l.addWidget(self.strip); self.strip.looked.connect(self.look_at); self.strip.ticked.connect(self.tick); self.strip.reached.connect(self.reach)
        side = QWidget(); side.setFixedWidth(372); o.addWidget(side); r = QVBoxLayout(side); r.setContentsMargins(0, 0, 0, 0); r.setSpacing(12); r.addWidget(QLabel(self.title, objectName="big"))
        if self.hint: t = QLabel(self.hint, objectName="dim"); t.setWordWrap(True); r.addWidget(t)
        self.g = QFormLayout(); self.g.setVerticalSpacing(11); self.g.setHorizontalSpacing(14); r.addLayout(self.g); self.more = QVBoxLayout(); r.addLayout(self.more); self.note = QLabel(); self.note.setWordWrap(True); r.addWidget(self.note)
        bb = QDialogButtonBox(); self.go = bb.addButton(self.ok, QDialogButtonBox.AcceptRole); self.go.setObjectName("primary"); self.go.setDefault(True); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(self.finish); bb.rejected.connect(self.reject); r.addWidget(bb)
        self.build(); self.more.count() or self.more.addStretch(1); r.setStretchFactor(self.more, 1); "p" in self.ws and self.ws["p"].put(list(chosen)); self.live = True; self.refresh(); self.go.setFocus()
    # ---- the choices
    def row(self, key, label, w, tip=""):
        self.ws[key] = w; self.g.addRow("" if isinstance(w, QCheckBox) else label, w); tip and w.setToolTip(tip)
        for s in ("changed", "currentIndexChanged", "valueChanged", "toggled", "textChanged"):
            if hasattr(w, s): getattr(w, s).connect(self.refresh); break
        return w
    def show_row(self, key, on): self.g.setRowVisible(self.ws[key], on)
    def v(self, k): return value(self.ws[k])
    def put(self, vals): [set_value(self.ws[k], v) for k, v in vals.items() if k in self.ws]; self.refresh(); return self
    def pages_row(self, label="Pages"): return self.row("p", label, PagesField(self.src, self.cur, self.ranges))
    def where_row(self, n, cur):
        self.row("w", "Where", combo([("After page", "after"), ("Before page", "before"), ("At the front", "front"), ("At the end", "end")])); s = QSpinBox(); s.setRange(1, n); s.setValue(cur+1); self.row("a", "Page", s); self.total = n
    def spot(self): w = self.v("w"); return 0 if w == "front" else self.total if w == "end" else self.v("a")-(w == "before")
    def spot_text(self): a = self.spot(); return "at the front" if a == 0 else "at the end" if a == self.total else f"between pages {a} and {a+1}"
    def build(self): self.pages_row()
    def pages(self): return self.ws["p"].pages()
    # ---- what each tool answers
    def steps(self): return self.pages()                       # what the arrows go through
    def page_of(self, step): return step                       # its page in the strip
    def cards(self, step): return [Card(self.src, step, "", self.turn(), self.bare())]
    def turn(self): return self.v("t") if "t" in self.ws else 0
    def bare(self): return "c" in self.ws and self.v("c") == "out"
    def name(self, step, i, n): return f"Page {self.page_of(step)+1}, {i+1} of {n}"
    def groups(self): return None
    def ticks(self): return True
    def chosen(self): return self.pages()
    def problem(self): return "" if self.pages() else f"Choose at least one page, from 1 to {len(self.src)}."
    def summary(self): return ""
    def refresh(self, *_):
        if not self.live: return
        self.live = False; self.arrange(); self.live = True; self.peek = None; S = self.steps(); self.view.at = min(self.view.at, max(0, len(S)-1)); bad = self.problem(); self.note.setText(bad or self.summary()); self.note.setStyleSheet("color:#c43a22" if bad else ""); self.go.setEnabled(not bad); self.draw()
    def arrange(self): pass
    def draw(self):
        S = self.steps(); i = self.view.at; self.view.jump = self.walk if self.peek is not None and S else None
        if self.peek is not None: self.view.show_([Card(self.src, self.peek)], f"Page {self.peek+1}, not chosen", len(S)); [b.setEnabled(bool(S)) for b in (self.view.back, self.view.next)]; cur = self.peek
        elif S: self.view.show_(self.cards(S[i]), self.name(S[i], i, len(S)), len(S)); cur = self.page_of(S[i])
        else: self.view.show_([], "", 0, "Type page numbers such as 1-3, 7, or tick pages below."); cur = -1
        self.strip.show_(self.chosen(), cur, self.groups(), self.ticks())
    def walk(self, k):
        """From a page that isn't chosen, an arrow goes to the nearest chosen one on that side."""
        P = [self.page_of(s) for s in self.steps()]; L = [(abs(p-self.peek), i) for i, p in enumerate(P) if (p-self.peek)*k > 0] or [(0, self.view.at)]; self.view.go(min(L)[1])
    def walked(self, i): self.peek = None; self.draw()
    def look_at(self, n):
        i = next((i for i, s in enumerate(self.steps()) if self.page_of(s) == n), None)
        if i is None: self.peek = n
        else: self.peek = None; self.view.at = i
        self.draw()
    def tick(self, n):
        self.ws["p"].flip(n); S = [self.page_of(s) for s in self.steps()]
        if n in S: self.view.at = S.index(n); self.draw()
    def reach(self, n):
        """Shift and a click choose every page up to there."""
        f = self.ws["p"]; ns = f.pages(); a = min(ns, key=lambda m: abs(m-n)) if ns else n; f.put(sorted(set(ns) | set(range(min(a, n), max(a, n)+1)))); self.look_at(n)
    def keyPressEvent(self, e):
        k = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_PageUp: -1, Qt.Key_PageDown: 1}.get(e.key())
        if k: self.view.step(k)
        elif e.key() == Qt.Key_Home: self.view.go(0)
        elif e.key() == Qt.Key_End: self.view.go(self.view.count-1)
        else: super().keyPressEvent(e)
    def finish(self): self.problem() or self.accept()
    def result_(self): return {**{k: self.v(k) for k in self.ws}, "ns": self.chosen(), "at": self.spot() if "w" in self.ws else None}


class ExtractBox(PageBox):
    title, ok, hint = "Extract pages", "Extract", "Copy pages out into new files. This file stays as it is unless you choose to delete them."
    def __init__(self, win, src, ranges, chosen, cur, stem): self.stem = stem; super().__init__(win, src, ranges, chosen, cur)
    def build(self):
        self.pages_row(); self.row("as", "Save as", combo([("One new file", "one"), ("A file for each page", "each"), ("A file for every few pages", "few"), ("A new tab, to save later", "tab")])); s = QSpinBox(); s.setRange(2, 9999); s.setSuffix(" pages"); self.row("n", "In each file", s); self.row("f", "File name", QLineEdit(), "The start of each file's name"); self.row("c", "Markups", combo(MARKS), "Comments and markups on the pages"); self.row("t", "Direction", combo(TURNS)); self.row("o", "", QCheckBox("Open the new file")).setChecked(True); self.row("d", "", QCheckBox("Delete these pages from this file")); self.typed = False; self.ws["f"].textEdited.connect(lambda: setattr(self, "typed", True))
    def arrange(self):
        a = self.v("as"); self.show_row("n", a == "few"); self.show_row("o", a == "one"); ns = self.pages()
        if not self.typed: self.ws["f"].setText(f"{self.stem} {'page' if len(ns) == 1 else 'pages'} {spell_out(ns)}" if a in ("one", "tab") else self.stem)
    def files(self):
        ns, a = self.pages(), self.v("as"); f = re.sub(r'[\\/:*?"<>|]', " ", self.v("f")).strip() or self.stem; f = f[:-4] if f.lower().endswith(".pdf") else f
        if a in ("one", "tab"): return [(f+".pdf", ns)]
        k = 1 if a == "each" else self.v("n"); L = [ns[i:i+k] for i in range(0, len(ns), k)]; return [(f"{f} - {'page' if len(p) == 1 else 'pages'} {spell_out(p)}.pdf", p) for p in L]
    def problem(self): return super().problem() or ("This would delete every page. A PDF needs at least one." if self.v("d") and len(set(self.pages())) >= len(self.src) else "")
    def summary(self): n = len(self.pages()); L = self.files(); return f"{many(n)}, saved as {many(len(L), 'file')}: {L[0][0]}"+(f" to {L[-1][0]}" if len(L) > 1 else "")+"." if self.v("as") != "tab" else f"{many(n)}, opened in a new tab."
    def result_(self): return {**super().result_(), "files": self.files()}


class SplitBox(PageBox):
    title, ok, hint = "Split file", "Split", "Cut this file into several new ones. This file stays as it is."
    def __init__(self, win, src, ranges, cur, stem): self.stem = stem; self.starts = {0}; self.own = {}; self.toc = [x for x in src.doc.get_toc() if x[0] == 1 and x[2] > 0]; super().__init__(win, src, ranges, (), cur)
    def build(self):
        self.row("h", "How", combo([("Every so many pages", "n"), ("At pages I choose", "s"), ("At each top bookmark", "b"), ("By page ranges", "r")])); s = QSpinBox(); s.setRange(1, 9999); s.setValue(1); self.row("n", "Pages in each file", s); e = QLineEdit(); e.setPlaceholderText("1-4, 5-9, 10-end"); self.row("r", "One file for each", e); self.row("f", "File name", QLineEdit(self.stem), "The start of each file's name"); self.row("c", "Markups", combo(MARKS)); self.row("o", "", QCheckBox("Show the folder when done")).setChecked(True)
        self.list = QTreeWidget(); self.list.setColumnCount(2); self.list.setHeaderLabels(["New files, double-click to rename", "Pages"]); self.list.setRootIsDecorated(False); h = self.list.header(); h.setStretchLastSection(False); h.setFixedHeight(30); h.setSectionResizeMode(0, QHeaderView.Stretch); h.setSectionResizeMode(1, QHeaderView.ResizeToContents); self.list.setMinimumHeight(110); self.list.setEditTriggers(QTreeWidget.NoEditTriggers); self.more.addWidget(self.list, 1)
        self.list.currentItemChanged.connect(lambda it, _: it and self.live and self.to_part(self.list.indexOfTopLevelItem(it))); self.list.itemDoubleClicked.connect(lambda it, c: c == 0 and self.list.editItem(it, 0)); self.list.itemChanged.connect(self.renamed)
    def parts(self):
        N = len(self.src); h = self.v("h")
        if h == "n": k = self.v("n"); return [(f"part {i//k+1}", list(range(i, min(N, i+k)))) for i in range(0, N, k)]
        if h == "s": s = sorted(self.starts)+[N]; return [(f"part {i+1}", list(range(a, b))) for i, (a, b) in enumerate(zip(s, s[1:]))]
        if h == "b":
            t = self.toc; L = [(re.sub(r'[\\/:*?"<>|]', " ", x[1]).strip()[:60], list(range(x[2]-1, max(x[2], t[i+1][2]-1) if i+1 < len(t) else N))) for i, x in enumerate(t)]
            return ([("before the first bookmark", list(range(t[0][2]-1)))] if t and t[0][2] > 1 else [])+L
        return [(f"pages {p.strip()}", self.ranges(p, N) or []) for p in self.v("r").split(",") if p.strip()]
    def files(self):
        f = re.sub(r'[\\/:*?"<>|]', " ", self.v("f")).strip() or self.stem; L = []
        for i, (t, ns) in enumerate(self.parts()): L.append((self.own.get(i) or f"{f} - {i+1:02d} {t}.pdf", ns))
        return L
    def arrange(self):
        h = self.v("h"); self.show_row("n", h == "n"); self.show_row("r", h == "r"); key = (h, self.v("n"), self.v("r"), tuple(sorted(self.starts)), self.v("f"))
        if key != getattr(self, "was", None): self.was = key; self.own = {}
        self.list.clear()
        for f, ns in self.files(): it = QTreeWidgetItem([f, spell_out(ns)]); it.setToolTip(0, f); it.setFlags(it.flags() | Qt.ItemIsEditable); self.list.addTopLevelItem(it)
    def renamed(self, it, c):
        if not self.live or c: return
        i = self.list.indexOfTopLevelItem(it); t = re.sub(r'[\\/:*?"<>|]', " ", it.text(0)).strip()
        if t: self.own[i] = t if t.lower().endswith(".pdf") else t+".pdf"
        else: self.own.pop(i, None)
        self.live = False; it.setText(0, self.files()[i][0]); self.live = True
        self.note.setText(self.problem() or self.summary()); self.go.setEnabled(not self.problem()); self.draw()
    def steps(self): return [(i, n) for i, (_, ns) in enumerate(self.parts()) for n in ns]
    def page_of(self, s): return s[1]
    def cards(self, s): return [Card(self.src, s[1], self.files()[s[0]][0], 0, self.bare())]
    def name(self, s, i, n): return f"Page {s[1]+1}, in file {s[0]+1} of {len(self.parts())}"
    def groups(self): g = {}; [g.setdefault(n, i) for i, n in self.steps()]; return g
    def chosen(self): return self.starts if self.v("h") == "s" else {n for _, n in self.steps()}
    def ticks(self): return self.v("h") == "s"
    def tick(self, n):
        if n: self.starts ^= {n}
        self.refresh(); self.look_at(n)
    def reach(self, n): self.tick(n)
    def draw(self):
        super().draw(); S = self.steps()
        if S and self.peek is None: self.live, was = False, self.live; self.list.setCurrentItem(self.list.topLevelItem(S[self.view.at][0])); self.live = was
    def to_part(self, i): self.view.at = next((k for k, s in enumerate(self.steps()) if s[0] == i), 0); self.peek = None; self.draw()
    def problem(self):
        h, P = self.v("h"), self.parts()
        if h == "b" and not self.toc: return "This file has no bookmarks to split at."
        if h == "r" and (not P or any(not ns for _, ns in P)): return f"Type a range for each file, from 1 to {len(self.src)}, such as 1-4, 5-9."
        L = [f.lower() for f, _ in self.files()]; return "Two files have the same name." if len(set(L)) < len(L) else ""
    def summary(self): return "Tick each page below that should start a new file." if self.v("h") == "s" and len(self.starts) == 1 else f"Makes {many(len(self.parts()), 'file')}."
    def result_(self): return {**super().result_(), "files": self.files()}


class SheetBox(PageBox):
    title, ok, hint = "Sheet numbers and names", "Name the sheets", "Read from the title blocks. Double-click anything to correct it."
    def __init__(self, win, src, ranges, cur, words, had): self.words = words; self.had = had; self.own = {}; self.spot_ = None; self.found = sheets.find(words); super().__init__(win, src, ranges, (), cur)
    def build(self):
        t = self.list = QTreeWidget(); t.setColumnCount(3); t.setHeaderLabels(["Page", "Number", "Name"]); t.setRootIsDecorated(False); t.setUniformRowHeights(True); h = t.header(); h.setStretchLastSection(True); h.setFixedHeight(30); h.setSectionResizeMode(0, QHeaderView.ResizeToContents); h.setSectionResizeMode(1, QHeaderView.Interactive); h.resizeSection(1, 92); t.setMinimumHeight(170); t.setEditTriggers(QTreeWidget.NoEditTriggers); self.more.addWidget(t, 1)
        for n in range(len(self.src)): it = QTreeWidgetItem([str(n+1), "", ""]); it.setFlags(it.flags() | Qt.ItemIsEditable); t.addTopLevelItem(it)
        t.currentItemChanged.connect(lambda it, _: it and self.live and self.look_at(t.indexOfTopLevelItem(it))); t.itemDoubleClicked.connect(lambda it, c: c and t.editItem(it, c)); t.itemChanged.connect(self.typed)
        b = self.b_spot = QToolButton(objectName="choose"); b.setText("Show where the number is"); b.setCheckable(True); b.setToolTip("Drag a box around the sheet number on the large picture. The same place is then read on every sheet."); b.toggled.connect(self.view.big.pick); self.view.big.boxed.connect(self.pointed); self.more.addWidget(b)
        l = QCheckBox("Make mentions of other sheets clickable"); l.setChecked(True); l.setToolTip("A click on words such as See M501 then goes to that sheet"); self.ws["l"] = l; c = QCheckBox("Make a bookmark for each sheet"); c.setChecked(not self.src.doc.get_toc()); self.src.doc.get_toc() and c.setToolTip("This replaces the bookmarks the file has now"); self.ws["b"] = c; self.more.addWidget(l); self.more.addWidget(c); c.toggled.connect(self.refresh)
    def names(self):
        """[(number, name)] for every page: what was typed, else what was read, else what the file had."""
        out = []
        for n in range(len(self.src)): f = self.found[n]; q = (f[0], f[1] or (self.had[n][1] if self.had[n][0] == f[0] else "")) if f else self.had[n]; o = self.own.get(n, {}); out.append((o.get(1, q[0]), o.get(2, q[1])))
        return out
    def typed(self, it, c):
        if not self.live or not c: return
        n = self.list.indexOfTopLevelItem(it); self.own.setdefault(n, {})[c] = it.text(c).strip(); self.refresh()
    def pointed(self, b):
        """The same place on every sheet, measured from the corner nearest to it, so sheets of other sizes work too."""
        self.b_spot.setChecked(False); n = self.steps()[self.view.at]; W, H = self.src.size(n); right, low = b[0]+b[2]/2 > W/2, b[1]+b[3]/2 > H/2; hit = 0
        for i, (words, w, h) in enumerate(self.words):
            k = min(w/W, h/H); k = 1 if .8 < k < 1.25 else k; q = [w-(W-b[0])*k if right else b[0]*k, h-(H-b[1])*k if low else b[1]*k, b[2]*k, b[3]*k]; no = sheets.read_box(words, q)
            if no: self.found[i] = (no, sheets.title(words, q, w, h), q); self.own.pop(i, None); hit += 1
        self.refresh()
        if not hit: self.note.setText("There are no words in that box. If these are scans, run OCR on the Convert tab first."); self.note.setStyleSheet("color:#c43a22")
    def arrange(self):
        for n, (no, name) in enumerate(self.names()): it = self.list.topLevelItem(n); it.setText(1, no); it.setText(2, name); it.setToolTip(2, name)
    def twice(self):
        seen, bad = {}, []
        for no, _ in self.names(): k = sheets.same(no); k and (seen.get(k) and no not in bad and bad.append(no), seen.update({k: 1}))
        return bad
    def problem(self): return "" if any(no for no, _ in self.names()) else ("These pages have no words to read. Run OCR on the Convert tab first, or type the numbers." if not any(w for w, *_ in self.words) else "No sheet numbers were found. Click \u201cShow where the number is\u201d, or type them.")
    def summary(self):
        k = sum(1 for no, _ in self.names() if no); N = len(self.src); t = f"{k} of {many(N)} have a number."; d = self.twice()
        if d: t += f" {', '.join(d[:3])} is on more than one page; links go to the first." if len(d) == 1 else f" {', '.join(d[:3])} are on more than one page; links go to the first."
        if self.v("b") and self.src.doc.get_toc(): t += " The bookmarks in this file will be replaced."
        return t
    def steps(self): return list(range(len(self.src)))
    def chosen(self): return {n for n, (no, _) in enumerate(self.names()) if no}
    def ticks(self): return False
    def cards(self, n): no, name = self.names()[n]; return [Card(self.src, n, f"{no} {name}".strip() or "No number yet", mark=self.found[n][2] if self.found[n] else None)]
    def draw(self): super().draw(); live, self.live = self.live, False; self.list.setCurrentItem(self.list.topLevelItem(self.view.at)); self.live = live
    def result_(self): return {"names": self.names(), "links": self.v("l"), "toc": self.v("b")}


class DeleteBox(PageBox):
    title, ok, hint = "Delete pages", "Delete", "These pages come out of this file. Undo brings them back."
    def build(self): self.pages_row(); self.row("s", "", QCheckBox("Save them as a new file first"))
    def problem(self): return super().problem() or ("A PDF needs at least one page, so keep one." if len(set(self.pages())) >= len(self.src) else "")
    def summary(self): n = len(set(self.pages())); return f"{many(n)} out, {many(len(self.src)-n)} left."


class MoveBox(PageBox):
    title, ok, hint = "Move pages", "Move", "You can also drag pages in the Pages sidebar."
    def build(self): self.pages_row(); self.where_row(len(self.src), len(self.src)-1); set_value(self.ws["w"], "end")
    def arrange(self): self.show_row("a", self.v("w") in ("after", "before"))
    def summary(self): return f"{many(len(self.pages()))} will go {self.spot_text()}."


class InsertBox(PageBox):
    title, ok, hint = "Insert pages", "Insert", "Choose which pages to bring in, and where they go."
    def __init__(self, win, src, ranges, cur, total, opens=()):
        """opens: the other open files to choose from. src is then the first of them."""
        self.here = (total, cur); self.opens = list(opens)
        if self.opens: self.title = "Add from open files"
        super().__init__(win, src, ranges, range(len(src)))
    def swap(self, i):
        s = self.opens[i]; self.src = self.strip.src = s; self.strip.pics = {}; self.strip.cur = -1; self.strip.resizeEvent(None); self.strip.horizontalScrollBar().setValue(0); f = self.ws["p"]; f.src = s; self.view.at = 0; f.e.setText(""); f.put(range(len(s)))
    def build(self):
        if self.opens: c = combo([(s.name, i) for i, s in enumerate(self.opens)]); c.setMinimumWidth(120); c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); self.row("s", "From", c); c.currentIndexChanged.connect(self.swap)
        self.pages_row("Pages to insert"); self.where_row(*self.here); self.row("c", "Markups", combo(MARKS)); self.row("t", "Direction", combo(TURNS))
    def arrange(self): self.show_row("a", self.v("w") in ("after", "before"))
    def cards(self, n): f, k = self.src.names[n] if self.src.names else (self.src.name, n); return [Card(self.src, n, f"{f}, page {k+1}", self.turn(), self.bare())]
    def summary(self): return f"{many(len(self.pages()))} will go {self.spot_text()} of this file." if self.spot() in (0, self.total) else f"{many(len(self.pages()))} will go {self.spot_text()}."


class ReplaceBox(PageBox):
    title, ok, hint = "Replace pages", "Replace", "Swap pages for new ones, such as a revised drawing. Each old page is shown beside the new one."
    def __init__(self, win, old, src, ranges, chosen, cur): self.old = old; self.first = list(chosen); self.now = cur; super().__init__(win, src, ranges)
    def build(self):
        n = min(len(self.first), len(self.src)); f = PagesField(self.old, self.now, self.ranges); f.put(self.first[:n]); self.row("n", "Pages to replace", f); self.row("m", "With new pages", PagesField(self.src, None, self.ranges)).put(list(range(n))); self.row("k", "", QCheckBox("Keep markups made in this editor")); self.row("t", "Direction", combo(TURNS)); self.ws["p"] = self.ws["m"]
    def chosen(self): return self.ws["m"].pages()
    def steps(self): return list(zip(self.ws["n"].pages(), self.ws["m"].pages()))
    def page_of(self, s): return s[1]
    def cards(self, s): return [Card(self.old, s[0], f"Now, page {s[0]+1}"), Card(self.src, s[1], f"New, page {s[1]+1} of {self.src.name}", self.turn())]
    def name(self, s, i, n): return f"Swap {i+1} of {n}"
    def problem(self):
        a, b = len(self.ws["n"].pages()), len(self.ws["m"].pages())
        if not a or not b: return "Choose the pages on both sides."
        return f"Choose the same number of pages on both sides. Now it's {a} old and {b} new." if a != b else ""
    def summary(self): return f"Replaces {many(len(self.steps()))}."


class CombineBox(OrderBox):
    """The list of files to combine, with a picture of the chosen one."""
    def __init__(self, *a, others=()):
        """others: (name, a function that gives a file) for each PDF that is open."""
        self.srcs = {}; self.view = Viewer(); self.others = others; super().__init__(*a); self.setMinimumWidth(820); self.side.addWidget(self.view, 1); self.list.currentItemChanged.connect(lambda *_: self.look()); self.view.moved.connect(lambda i: self.draw()); self.list.setCurrentRow(0); self.draw()
        if others:
            b = QToolButton(objectName="choose"); b.setText("Add open files"); b.setPopupMode(QToolButton.InstantPopup); m = QMenu(b); b.setMenu(m); self.buttons.insertWidget(1, b)
            for t, f in others: m.addAction(t).triggered.connect(lambda _=0, f=f: self.add([f()]))
            if len(others) > 1: m.addSeparator(); m.addAction("All open files").triggered.connect(lambda: self.add([f() for _, f in others]))
    def add(self, fs):
        n = self.list.count(); super().add(fs)
        if self.list.count() > n: self.list.clearSelection(); self.list.setCurrentRow(n)
    def look(self): self.view.at = 0; self.draw()
    def source(self, f):
        if f not in self.srcs:
            try: d = fitz.open(f); self.srcs[f] = None if d.needs_pass or not d.page_count else Source(d, os.path.basename(f))
            except Exception: self.srcs[f] = None
        return self.srcs[f]
    def draw(self):
        it = self.list.currentItem()
        if not it: self.view.show_([], "", 0, "Add files to see their pages here."); return
        f = it.data(Qt.UserRole); s = None if f.lower().endswith((".docx", ".doc", ".rtf", ".xlsx", ".xls", ".pptx", ".ppt")) else self.source(f)
        if s: self.view.show_([Card(s, self.view.at, s.name)], f"Page {self.view.at+1} of {len(s)}", len(s))
        else: self.view.show_([], "", 0, "This file can't be shown here. Office files are turned into PDF pages when you combine.")
    def done(self, r):
        super().done(r)
        for s in self.srcs.values(): s and s.doc.close()


def run_box(b): return b.result_() if b.exec() == QDialog.Accepted else None
