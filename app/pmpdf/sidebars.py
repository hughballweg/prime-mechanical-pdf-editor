"""The drawing options on the right, and the grip that makes the left toolbar wider or narrower."""
from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSlider, QToolButton, QVBoxLayout, QWidget
from . import fonts, geom as G
from .dialogs import Swatch
from .icons import icon
from .look import FontBox
from .theme import C

PALETTE = ["#e0232e", "#f08c00", "#ffd60a", "#1b8a3a", "#12a5a5", "#1565c0", "#1f2f7a", "#8e24aa", "#d81b72", "#7a4a21", "#111111", "#5f6b7a", "#b8c0cc", "#ffffff"]
STYLES = [("Solid", None), ("Dashed", "dash"), ("Long dashes", "long"), ("Dotted", "dot"), ("Center line", "center"), ("Phantom line", "phantom")]
ENDS = [("Plain", None), ("Arrow at the end", "end"), ("Arrow at the start", "start"), ("Arrows at both ends", "both"), ("Dots at both ends", "dots"), ("Ticks at both ends", "ticks")]
HATCH = [("Solid color", None), ("Diagonal lines", "diag"), ("Crossed lines", "cross"), ("Horizontal lines", "flat"), ("Square grid", "grid")]
SHOWN = [("Above the line", "above"), ("Below the line", "below"), ("On the line", "on"), ("Don't show it", "off")]
CLOSED = {"rect", "ellipse", "cloud", "polycloud", "polygon", "duct", "text", "callout", "cad:rect", "cad:circle", "cad:duct", "cad:poly"}
STROKED = {"symbol", "pen", "line", "arrow", "rect", "ellipse", "cloud", "polycloud", "polyline", "polygon", "callout", "length", "perimeter", "area", "duct", "angle", "arc"}
DASHED = {"line", "rect", "ellipse", "polyline", "polygon", "arc", "duct", "angle"}


class Points(QDoubleSpinBox):
    """A line width in points."""
    def __init__(self): super().__init__(); self.setRange(.25, 40); self.setDecimals(2); self.setSingleStep(.5); self.setSuffix(" pt"); self.setKeyboardTracking(False)
    def textFromValue(self, v): return f"{v:g}"
    def stepBy(self, n): v = self.value(); self.setValue(.5 if n > 0 and v < .5 else .25 if n < 0 and v <= .5 else v+n*.5)


class Dial(QWidget):
    """A slider and a box for one number. Dragging the slider applies as it goes, without piling up work."""
    changed = Signal(float)
    def __init__(self, lo, hi, box=None):
        super().__init__(); self.setAccessibleName("Slider"); h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8); self.s = QSlider(Qt.Horizontal); self.s.setFocusPolicy(Qt.NoFocus); self.s.setMinimumWidth(60); self.pct = box is None
        if self.pct: self.b = QDoubleSpinBox(); self.b.setDecimals(0); self.b.setRange(lo, hi); self.b.setSuffix(" %"); self.b.setSingleStep(5); self.b.setKeyboardTracking(False)
        else: self.b = box
        self.k = 1 if self.pct else 4; self.s.setRange(round(lo*self.k), round(hi*self.k)); self.b.setFixedWidth(84); self.b.setFocusPolicy(Qt.ClickFocus); self.s.wheelEvent = self.b.wheelEvent = lambda e: e.ignore(); h.addWidget(self.s, 1); h.addWidget(self.b)
        self.wait = QTimer(self, singleShot=True, interval=60, timeout=lambda: self.changed.emit(self.b.value())); self.s.valueChanged.connect(self.slid); self.s.sliderReleased.connect(lambda: self.wait.isActive() and (self.wait.stop(), self.changed.emit(self.b.value()))); self.b.valueChanged.connect(self.typed)
    def slid(self, v): self.quiet(self.b, v/self.k); self.wait.isActive() or self.wait.start()
    def typed(self, v): self.quiet(self.s, round(v*self.k)); self.wait.stop(); self.changed.emit(v)
    def quiet(self, w, v): w.blockSignals(True); w.setValue(v); w.blockSignals(False)
    def show_value(self, v):
        if not self.s.isSliderDown() and not self.wait.isActive(): self.quiet(self.s, round(v*self.k)); self.quiet(self.b, v)


class Colors(QWidget):
    """Fourteen colors and a way to any other."""
    picked = Signal(str)
    def __init__(self):
        super().__init__(); g = QGridLayout(self); g.setContentsMargins(0, 0, 0, 0); g.setSpacing(3); self.dots = []; self.now = "#111111"
        for i, c in enumerate(PALETTE): b = Swatch(c); b.setObjectName("dot"); b.clicked.disconnect(); b.setCheckable(True); b.setToolTip("Use this color"); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0, c=c: self.picked.emit(c)); g.addWidget(b, i//7, i % 7); self.dots.append(b)
        self.other = QPushButton("Other color", objectName="wide"); self.other.setFocusPolicy(Qt.NoFocus); self.other.clicked.connect(self.ask); g.addWidget(self.other, 2, 0, 1, 7); g.setColumnStretch(7, 1)
    def show_value(self, c):
        self.now = c or self.now; [b.setChecked(b.color == c) for b in self.dots]; own = bool(c) and c not in PALETTE; self.other.setText(f"Other color, now {c}" if own else "Other color")
    def ask(self):
        c = QColorDialog.getColor(QColor(self.now), self.window(), "Choose a color")
        if c.isValid(): self.picked.emit(c.name())


class DrawPanel(QScrollArea):
    """Everything that can be set for what is being drawn, or for the drawing that is picked. The window owns the values: this shows them and hands back changes."""
    def __init__(self, win):
        super().__init__(objectName="draw"); self.win = win; self.setWidgetResizable(True); self.setFrameShape(QFrame.NoFrame); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); w = QWidget(objectName="drawin"); self.setWidget(w); self.v = v = QVBoxLayout(w); v.setContentsMargins(16, 12, 14, 18); v.setSpacing(9); self.name = QLabel(objectName="h2"); self.what = QLabel(objectName="dim"); self.what.setWordWrap(True); v.addWidget(self.name); v.addWidget(self.what); self.parts = {}; self.rows = {}; tell = lambda k: (lambda x: win.set_opt(k, x))
        def part(key, title): b = QWidget(); f = QFormLayout(b); f.setContentsMargins(0, 10, 0, 0); f.setVerticalSpacing(9); f.setHorizontalSpacing(12); f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter); f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow); title and f.addRow(QLabel(title, objectName="part")); v.addWidget(b); self.parts[key] = b; return f
        def row(f, key, label, w): f.addRow(w) if label is None else f.addRow(label, w); self.rows[key] = (f, w); return w
        def combo(L, k): c = QComboBox(); [c.addItem(t, x) for t, x in L]; c.setFocusPolicy(Qt.NoFocus); c.setMinimumWidth(90); c.wheelEvent = lambda e: e.ignore(); c.activated.connect(lambda _: win.set_opt(k, c.currentData())); return c
        def check(t, k): c = QCheckBox(t); c.setFocusPolicy(Qt.NoFocus); c.clicked.connect(tell(k)); return c
        f = part("layer", None); self.layer = row(f, "layer", "Layer", QComboBox()); self.layer.setFocusPolicy(Qt.NoFocus); self.layer.setMinimumWidth(90); self.layer.wheelEvent = lambda e: e.ignore(); self.layer.activated.connect(lambda _: win.to_layer(self.layer.currentData()))
        f = part("line", "Line"); self.color = row(f, "color", None, Colors()); self.color.picked.connect(tell("color")); self.op = row(f, "op", "Opacity", Dial(5, 100)); self.op.changed.connect(tell("op")); self.width_ = row(f, "width", "Width", Dial(.25, 20, Points())); self.width_.changed.connect(tell("width")); self.dash = row(f, "dash", "Style", combo(STYLES, "dash")); self.ends = row(f, "ends", "Ends", combo(ENDS, "ends")); self.bare = row(f, "bare", None, check("Fill only, no outline", "bare"))
        f = part("fill", "Fill"); self.fill = row(f, "fill", None, check("Fill the shape", "fill")); self.fcol = row(f, "fcol", None, Colors()); self.fcol.picked.connect(tell("fill")); self.fop = row(f, "fop", "Opacity", Dial(5, 100)); self.fop.changed.connect(tell("fop")); self.hatch = row(f, "hatch", "Pattern", combo(HATCH, "hatch"))
        f = part("text", "Text"); self.font_ = row(f, "font", "Font", FontBox()); self.font_.setMinimumWidth(90); self.font_.setMaximumWidth(400); self.font_.picked.connect(lambda t: win.set_opt("font", None if t == fonts.PLAIN else t)); s = self.size_ = QDoubleSpinBox(); s.setDecimals(0); s.setRange(1, 300); s.setSuffix(" pt"); s.setKeyboardTracking(False); s.setFocusPolicy(Qt.ClickFocus); s.wheelEvent = lambda e: e.ignore(); s.valueChanged.connect(tell("size")); row(f, "size", "Size", s); b = QWidget(); h = QHBoxLayout(b); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(16); self.bold, self.ital = check("Bold", "bold"), check("Italic", "ital"); h.addWidget(self.bold); h.addWidget(self.ital); h.addStretch(); row(f, "looks", None, b)
        f = part("size", "Size"); self.edits = {}
        for k, t in (("w", "Across"), ("h", "Up and down"), ("len", "Length"), ("duct", "Duct width")): e = QLineEdit(); e.setMinimumWidth(80); e.editingFinished.connect(lambda k=k, e=e: self.sized(k, e)); row(f, k, t, e); self.edits[k] = e
        r = Dial(0, 100, Points()); r.b.setRange(0, 100); r.changed.connect(tell("round")); self.round = row(f, "round", "Round corners", r); self.dim = row(f, "dim", "Written size", combo(SHOWN, "dim"))
        f = part("aid", "While you draw"); self.stay = row(f, "stay", None, QCheckBox("Keep this tool on")); self.snap = row(f, "snap", None, QCheckBox("Lock onto corners and lines")); self.grid = row(f, "grid", None, QCheckBox("Show a grid"))
        for c, q in ((self.stay, "stay"), (self.snap, "snapb"), (self.grid, "gridb")): c.setFocusPolicy(Qt.NoFocus); c.clicked.connect(lambda _=0, q=q: getattr(win, q).click())
        f = part("do", "Arrange"); b = QWidget(); g = QGridLayout(b); g.setContentsMargins(0, 0, 0, 0); g.setSpacing(7); self.acts = {}
        for i, (k, ic, t, c) in enumerate((("front", "front", "To front", "marks_front"), ("back", "behind", "To back", "marks_back"), ("copy", "copy", "Duplicate", "marks_copy"), ("gone", "trash", "Delete", "marks_gone"))): q = QPushButton(t, objectName="wide"); win.dye(lambda q=q, ic=ic: q.setIcon(icon(ic, 17))); q.setFocusPolicy(Qt.NoFocus); q.clicked.connect(lambda _=0, c=c: getattr(win, c)()); g.addWidget(q, i//2, i % 2); self.acts[k] = q
        f.addRow(b); v.addStretch(1)
    def sized(self, k, e):
        if e.isModified(): e.setModified(False); self.win.set_dim(k, e.text())
    def show_state(self, name, picked, what, s, sizes):
        """what: the kind of drawing or tool. s: its values. sizes: {field: text} for what can be typed."""
        kind = what.split(":")[-1]; kind = {"circle": "ellipse", "poly": "polyline"}.get(kind, kind); closed = what in CLOSED; words = kind in ("text", "callout", "notes"); on = lambda k, x: self.rows[k][0].setRowVisible(self.rows[k][1], bool(x)); pick = lambda c, x: c.setCurrentIndex(max(0, c.findData(x)))
        self.name.setText(name); self.what.setText("These change the drawing you picked, and the next one you draw." if picked else "Choose how it looks, then draw it on the page."); flat = kind in ("stamp", "picture", "redact"); L = [k for k, *_ in self.win.pdf.layers()]; on_ = {a["layer"] for a in self.win.opt_target()[0]} if picked else {self.win.pdf.layer}; c = self.layer; c.clear(); [c.addItem(k or "No layer", k) for k in ("", *L)]; len(on_) > 1 and c.addItem("Several", "several"); c.addItem("New layer", None); c.setCurrentIndex(c.findData("several" if len(on_) > 1 else next(iter(on_), "")))
        self.parts["line"].setVisible(not flat); self.color.show_value(s["color"]); self.op.show_value(round(s["op"]*100)); on("op", kind not in ("count", "ref", "notes", "scalebox")); on("width", kind in STROKED); self.width_.show_value(s["width"]); on("dash", kind in DASHED); pick(self.dash, s.get("dash")); on("ends", kind in ("line", "polyline")); pick(self.ends, s.get("ends")); on("bare", closed and not words and s.get("fill")); self.bare.setChecked(bool(s.get("bare")))
        f = bool(s.get("fill")); self.parts["fill"].setVisible(closed); self.fill.setText("Fill the box" if words else "Fill the shape"); self.fill.setChecked(f); [on(k, f) for k in ("fcol", "fop")]; on("hatch", f and not words); self.fcol.show_value(s.get("fill")); self.fop.show_value(round(s["fop"]*100)); pick(self.hatch, s.get("hatch"))
        sz = words or kind in ("length", "area", "perimeter", "angle", "duct") or bool(s.get("cad")); self.parts["text"].setVisible(sz); on("font", words); on("looks", words); self.font_.show_font(s.get("font")); self.size_.blockSignals(True); self.size_.setValue(round(s["size"])); self.size_.blockSignals(False); self.bold.setChecked(bool(s.get("bold"))); self.ital.setChecked(bool(s.get("ital")))
        for k, e in self.edits.items():
            on(k, k in sizes)
            if k in sizes and not (e.hasFocus() and e.isModified()): e.setText(sizes[k])
        can = kind == "rect"; on("round", can); self.round.show_value(s.get("round") or 0); dim = (bool(s.get("cad")) or kind == "length") and kind != "angle"; on("dim", dim); pick(self.dim, s.get("dim")); self.parts["size"].setVisible(bool(sizes) or can or dim)
        cad = bool(s.get("cad")) or kind in ("length", "perimeter", "area"); self.parts["aid"].setVisible(not picked); on("stay", not s.get("cad")); on("snap", cad); on("grid", cad); [c.setChecked(q.isChecked()) for c, q in ((self.stay, self.win.stay), (self.snap, self.win.snapb), (self.grid, self.win.gridb))]; self.parts["do"].setVisible(picked)


class Grip(QWidget):
    """The edge of the left toolbar. Drag it to make the toolbar wider or narrower, down to icons only."""
    def __init__(self, win, rail): super().__init__(rail.parentWidget()); self.win, self.rail = win, rail; self.hot = self.held = False; self.setCursor(Qt.SplitHCursor); self.setToolTip("Drag to resize the toolbar"); self.setAccessibleName("Toolbar edge"); rail.installEventFilter(self); self.follow()
    def follow(self): g = self.rail.geometry(); self.setGeometry(g.right()-3, g.y(), 8, g.height()); self.setVisible(self.rail.isVisibleTo(self.parentWidget())); self.raise_()
    def eventFilter(self, o, e):
        if e.type() in (QEvent.Resize, QEvent.Move, QEvent.Show, QEvent.Hide): self.follow()
        return False
    def enterEvent(self, e): self.hot = True; self.update()
    def leaveEvent(self, e): self.hot = False; self.update()
    def mousePressEvent(self, e): self.held = e.button() == Qt.LeftButton; self.update()
    def mouseMoveEvent(self, e):
        if self.held: self.win.rail_width(self.parentWidget().mapFromGlobal(e.globalPosition().toPoint()).x()-self.rail.x())
    def mouseReleaseEvent(self, e): self.held = False; self.update()
    def mouseDoubleClickEvent(self, e): self.win.rail_width(None)
    def paintEvent(self, e):
        if self.hot or self.held: QPainter(self).fillRect(3, 0, 2, self.height(), QColor(C["accent"]))
