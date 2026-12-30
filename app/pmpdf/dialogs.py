"""Dialog boxes and small reusable widgets."""
import datetime, os, re
from PySide6.QtCore import QBuffer, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QTabWidget, QToolButton, QVBoxLayout, QWidget
from . import geom as G, theme
from .look import Paper, face
from .spell import watch

COLORS = ["#e0232e", "#1565c0", "#1b8a3a", "#f08c00", "#8e24aa", "#111111", "#ffd60a"]


class Swatch(QToolButton):
    changed = Signal(str)
    def __init__(self, color): super().__init__(); self.set(color); self.clicked.connect(self.ask); self.setToolTip("Choose a color")
    def set(self, c): self.color = c; p = QPixmap(88, 88); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.setBrush(QColor(c)); q.setPen(QPen(QColor(0, 0, 0, 45), 4)); q.drawEllipse(5, 5, 78, 78); q.end(); p.setDevicePixelRatio(4); self.setIcon(QIcon(p)); self.setIconSize(QSize(22, 22))
    def ask(self):
        c = QColorDialog.getColor(QColor(self.color), self, "Choose a color")
        if c.isValid(): self.set(c.name()); self.changed.emit(c.name())


class PathBox(QWidget):
    def __init__(self, value, filt): super().__init__(); l = QHBoxLayout(self); l.setContentsMargins(0, 0, 0, 0); self.e = QLineEdit(value or ""); b = QPushButton("Browse"); l.addWidget(self.e, 1); l.addWidget(b); b.clicked.connect(lambda: (lambda p: p and self.e.setText(p))(QFileDialog.getOpenFileName(self, "Choose a file", "", filt)[0]))


PLAIN = re.compile(r"name|pages|author|group|adds up|format|email|address|length|width|height|across|distance|really|date|folder|server|service|start|prefix|suffix", re.I)  # boxes that do not hold ordinary words


class ThemeCard(QPushButton):
    """A small picture of the window in one theme."""
    def __init__(self, key): super().__init__(); self.key = key; self.name, self.c = theme.THEMES[key]; self.setCheckable(True); self.setAutoDefault(False); self.setFixedSize(148, 112); self.setCursor(Qt.PointingHandCursor); self.setAccessibleName(self.name)
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); c = {k: QColor(v) for k, v in self.c.items()}; r = QRectF(4, 4, 140, 80); p = QPainterPath(); p.addRoundedRect(r, 9, 9); q.save(); q.setClipPath(p); q.fillRect(r, c["desk"]); q.fillRect(QRectF(4, 4, 140, 17), c["bar"]); q.fillRect(QRectF(4, 21, 32, 63), c["rail"]); q.setPen(Qt.NoPen)
        for i in range(3): q.setBrush(c["baron" if i == 0 else "bardim"]); q.drawRoundedRect(QRectF(44+i*20, 11, 14, 3), 1.5, 1.5)
        q.setBrush(c["save"]); q.drawRoundedRect(QRectF(120, 8, 18, 9), 3, 3); q.setBrush(c["tint2"]); q.drawRoundedRect(QRectF(8, 27, 24, 9), 3, 3)
        for i in range(4): q.setBrush(c["accent" if i == 0 else "faint"]); q.drawRoundedRect(QRectF(12, 30+i*11, 15, 3), 1.5, 1.5)
        q.setBrush(Qt.white); q.drawRect(QRectF(54, 30, 72, 54)); q.setBrush(QColor("#d5dae4")); [q.drawRect(QRectF(62, 38+i*8, w, 2.5)) for i, w in enumerate((40, 54, 48, 30))]; q.restore(); on = self.isChecked(); q.setBrush(Qt.NoBrush); q.setPen(QPen(QColor(theme.C["accent" if on or self.hasFocus() else "edge"]), 2.6 if on else 1)); q.drawRoundedRect(r.adjusted(-1, -1, 1, 1) if on else r, 10, 10); q.setPen(QColor(theme.C["accent" if on else "ink"])); q.setFont(face(14, QFont.DemiBold if on else QFont.Medium)); q.drawText(QRectF(0, 88, self.width(), 22), Qt.AlignCenter, self.name)


class ThemeGrid(QWidget):
    def __init__(self, now, pick):
        super().__init__(); g = QGridLayout(self); g.setContentsMargins(0, 0, 0, 4); g.setSpacing(8); grp = QButtonGroup(self); self.cards = {}
        for i, k in enumerate(theme.THEMES): b = ThemeCard(k); b.setChecked(k == now); grp.addButton(b); g.addWidget(b, i//4, i%4); b.clicked.connect(lambda _=0, k=k: pick(k)); self.cards[k] = b


def settings(parent, now, pick, fields): return form(parent, "Settings", fields, "Save", top=("Colors", ThemeGrid(now, pick)))


def form(parent, title, fields, ok="OK", text="", check=None, top=None, no="Cancel", ask=False):
    """fields: [(key, label, kind, value, extra)]. Returns {key: value} or None when cancelled."""
    d = QDialog(parent); d.setWindowTitle(title); d.setMinimumWidth(690 if top else 460); v = QVBoxLayout(d); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(14); v.addWidget(QLabel(title, objectName="big"))
    if text: l = QLabel(text.replace("\n", "<br>") if text.startswith("<img") else text); l.setWordWrap(True); l.setObjectName("dim"); v.addWidget(l)
    if top: v.addWidget(QLabel(top[0], objectName="label")); v.addWidget(top[1])
    f = QFormLayout(); f.setVerticalSpacing(12); f.setHorizontalSpacing(16); f.setLabelAlignment(Qt.AlignLeft); v.addLayout(f); get = {}; ws = {}
    for key, label, kind, *r in fields:
        val = r[0] if r else None; ex = r[1] if len(r) > 1 else None
        if kind == "text": w = QLineEdit(str(val or "")); g = w.text; ex and w.setPlaceholderText(ex)
        elif kind == "password": w = QLineEdit(); w.setEchoMode(QLineEdit.Password); g = w.text
        elif kind == "long": w = QPlainTextEdit(val or ""); w.setFixedHeight(ex or 92); w.setTabChangesFocus(True); g = w.toPlainText
        elif kind == "int": w = QSpinBox(); w.setRange(*(ex or (0, 999999))); w.setValue(val or 0); g = w.value
        elif kind == "num": w = QDoubleSpinBox(); w.setRange(*(ex or (0, 9999))); w.setValue(val or 0); g = w.value
        elif kind == "choice":
            w = QComboBox(); items = [(o, o) if isinstance(o, str) else o for o in ex]; [w.addItem(t, k) for k, t in items]; i = next((i for i, (k, _) in enumerate(items) if k == val), 0); w.setCurrentIndex(i); w.setMinimumWidth(min(440, max((w.fontMetrics().horizontalAdvance(t) for _, t in items), default=0)+64)); g = w.currentData
        elif kind == "check": w = QCheckBox(label); w.setChecked(bool(val)); g = w.isChecked; label = ""
        elif kind == "color": w = Swatch(val); g = lambda w=w: w.color
        elif kind == "file": w = PathBox(val, ex or "All files (*)"); g = w.e.text
        elif kind == "date": w = QDateEdit(datetime.date.today()); w.setCalendarPopup(True); w.setDisplayFormat("MM/dd/yyyy"); g = lambda w=w: w.date().toPython()
        else: w = QLabel(str(val)); w.setWordWrap(True); w.setTextInteractionFlags(Qt.TextSelectableByMouse); g = lambda: None
        if kind == "long" or kind == "text" and not PLAIN.search(label): watch(w)
        f.addRow(label, w); get[key] = g; ws[key] = w
    err = QLabel(); err.setStyleSheet("color:#c43a22"); err.setWordWrap(True); err.hide(); v.addWidget(err); bb = QDialogButtonBox(); b = bb.addButton(ok, QDialogButtonBox.AcceptRole); b.setObjectName("primary"); b.setDefault(True); (fields or ask) and ok != "Close" and bb.addButton(no, QDialogButtonBox.RejectRole); v.addWidget(bb)
    def go():
        m = check({k: g() for k, g in get.items()}) if check else None
        if m: err.setText(m); err.show()
        else: d.accept()
    bb.accepted.connect(go); bb.rejected.connect(d.reject); d.widgets = ws
    return {k: g() for k, g in get.items()} if d.exec() == QDialog.Accepted else None


def tell(parent, title, text): form(parent, title, [], "Close", text)
def sure(parent, title, text, yes="Continue"):
    m = QMessageBox(QMessageBox.NoIcon, title, text, parent=parent); b = m.addButton(yes, QMessageBox.AcceptRole); m.addButton("Cancel", QMessageBox.RejectRole); b.setObjectName("primary"); m.exec(); return m.clickedButton() is b


class Pad(QWidget):
    def __init__(self): super().__init__(); self.strokes = []; self.setMinimumSize(520, 190); self.setCursor(Qt.CrossCursor)
    def mousePressEvent(self, e): self.strokes.append([(e.position().x(), e.position().y())]); self.update()
    def mouseMoveEvent(self, e):
        if e.buttons() and self.strokes: self.strokes[-1].append((e.position().x(), e.position().y())); self.update()
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.fillRect(self.rect(), Qt.white); q.setPen(QPen(QColor("#c5d0d3"), 1)); q.drawRect(self.rect().adjusted(0, 0, -1, -1)); y = self.height()*.74; q.drawLine(QPointF(24, y), QPointF(self.width()-24, y))
        G.paint(q, [{"d": G.smooth(s), "stroke": "#12262b", "w": 3} for s in self.strokes if s])
        if not self.strokes: q.setPen(QColor("#7b8d92")); q.drawText(self.rect(), Qt.AlignCenter, "Sign here with your mouse, finger or pen")


def script_fonts():
    have = set(QFontDatabase.families()); return [f for f in ("Segoe Script", "Lucida Handwriting", "Brush Script MT", "Ink Free", "Gabriola", "Freestyle Script", "Monotype Corsiva", "Comic Sans MS") if f in have] or [QFont().family()]


def text_picture(text, family, color="#12262b"):
    f = QFont(family); f.setPixelSize(150); p = QPainterPath(); p.addText(0, 0, f, text); b = p.boundingRect().adjusted(-8, -8, 8, 8); im = QImage(max(2, int(b.width())), max(2, int(b.height())), QImage.Format_ARGB32); im.fill(Qt.transparent); q = QPainter(im); q.setRenderHint(QPainter.Antialiasing); q.translate(-b.topLeft()); q.fillPath(p, QColor(color)); q.end(); return im


def png(im): b = QBuffer(); b.open(QBuffer.ReadWrite); im.save(b, "PNG"); return bytes(b.data())


class SignBox(QDialog):
    """Make a signature by drawing, typing or choosing a picture. Result: ('ink', strokes, ratio) or ('picture', png bytes)."""
    def __init__(self, parent, name, title="Make your signature"):
        super().__init__(parent); self.setWindowTitle(title); v = QVBoxLayout(self); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(14); v.addWidget(QLabel(title, objectName="big")); self.tabs = QTabWidget(); v.addWidget(self.tabs); self.pad = Pad(); a = QWidget(); l = QVBoxLayout(a); l.addWidget(self.pad); c = QPushButton("Clear"); c.clicked.connect(lambda: (self.pad.strokes.clear(), self.pad.update())); l.addWidget(c, 0, Qt.AlignLeft); self.tabs.addTab(a, "Draw")
        b = QWidget(); l = QVBoxLayout(b); self.name = QLineEdit(name); self.list = QListWidget(); l.addWidget(self.name); l.addWidget(self.list); self.tabs.addTab(b, "Type"); self.name.textChanged.connect(self.fill); self.fill()
        d = QWidget(); l = QVBoxLayout(d); self.pic = QLabel("Choose a photo or scan of your signature on white paper. The white is removed."); self.pic.setWordWrap(True); self.pic.setAlignment(Qt.AlignCenter); p = QPushButton("Choose picture"); p.clicked.connect(self.choose); l.addWidget(self.pic, 1); l.addWidget(p, 0, Qt.AlignCenter); self.tabs.addTab(d, "Picture"); self.im = None; self.keep = QCheckBox("Keep it on this PC for next time"); self.keep.setChecked(True); v.addWidget(self.keep)
        bb = QDialogButtonBox(); ok = bb.addButton("Use signature", QDialogButtonBox.AcceptRole); ok.setObjectName("primary"); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(self.done_); bb.rejected.connect(self.reject); v.addWidget(bb); self.result_ = None
    def fill(self):
        r = max(0, self.list.currentRow()); self.list.clear()
        for f in script_fonts(): i = QListWidgetItem(self.name.text() or "Your name"); ft = QFont(f); ft.setPixelSize(30); i.setFont(ft); i.setData(Qt.UserRole, f); self.list.addItem(i)
        self.list.setCurrentRow(min(r, self.list.count()-1))
    def choose(self):
        p = QFileDialog.getOpenFileName(self, "Choose a picture", "", "Pictures (*.png *.jpg *.jpeg *.bmp)")[0]
        if not p: return
        from PIL import Image, ImageOps
        im = Image.open(p); im.thumbnail((1400, 1400)); rgba = im.convert("RGBA")
        if rgba.getextrema()[3][0] > 250: g = ImageOps.autocontrast(im.convert("L")); rgba.putalpha(g.point(lambda v: 0 if v > 190 else min(255, int((190-v)*2.6))))
        b = rgba.getchannel("A").getbbox(); rgba = rgba.crop(b) if b else rgba; import io; o = io.BytesIO(); rgba.save(o, "PNG"); self.im = o.getvalue(); q = QPixmap(); q.loadFromData(self.im); self.pic.setPixmap(q.scaled(480, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    def done_(self):
        t = self.tabs.currentIndex()
        if t == 0:
            S = [s if len(s) > 1 else [s[0], (s[0][0]+1, s[0][1])] for s in self.pad.strokes]
            if not S: return
            x, y, w, h = G.bbox([p for s in S for p in s]); w, h = max(w, 8), max(h, 8); self.result_ = ("ink", [[(round((a-x)/w, 4), round((b-y)/h, 4)) for a, b in s] for s in S], w/h)
        elif t == 1:
            if not self.name.text().strip(): return
            self.result_ = ("picture", png(text_picture(self.name.text(), self.list.currentItem().data(Qt.UserRole))))
        else:
            if not self.im: return
            self.result_ = ("picture", self.im)
        self.accept()


class OrderBox(QDialog):
    """Choose files and put them in order."""
    def __init__(self, parent, title, files, filt, ok="Combine"):
        super().__init__(parent); self.setWindowTitle(title); self.resize(580, 460); v = QVBoxLayout(self); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(12); v.addWidget(QLabel(title, objectName="big")); v.addWidget(QLabel("Drag the files into the order you want.")); self.list = QListWidget(); self.list.setDragDropMode(QListWidget.InternalMove); self.list.setSelectionMode(QListWidget.ExtendedSelection); v.addWidget(self.list); h = QHBoxLayout(); v.addLayout(h)
        for t, f in (("Add files", lambda: self.add(QFileDialog.getOpenFileNames(self, "Add files", "", filt)[0])), ("Remove", lambda: [self.list.takeItem(self.list.row(i)) for i in self.list.selectedItems()])): b = QPushButton(t); b.clicked.connect(f); h.addWidget(b)
        h.addStretch(); bb = QDialogButtonBox(); b = bb.addButton(ok, QDialogButtonBox.AcceptRole); b.setObjectName("primary"); bb.addButton("Cancel", QDialogButtonBox.RejectRole); h.addWidget(bb); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); self.add(files)
    def add(self, fs):
        for f in fs: i = QListWidgetItem(os.path.basename(f) or f); i.setData(Qt.UserRole, f); i.setToolTip(f); self.list.addItem(i)
    def files(self): return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]


SIZES = [("Letter", 8.5, 11), ("Legal", 8.5, 14), ("Tabloid", 11, 17), ("Arch C", 18, 24), ("Arch D", 24, 36), ("Arch E1", 30, 42), ("Arch E", 36, 48), ("ANSI C", 17, 22), ("ANSI D", 22, 34), ("ANSI E", 34, 44), ("A4", 8.27, 11.69), ("A3", 11.69, 16.54)]


class Inches(QDoubleSpinBox):
    def __init__(self): super().__init__(); self.setRange(.5, 200); self.setDecimals(2); self.setSuffix(" in"); self.setSingleStep(.5); self.setMinimumWidth(116)
    def textFromValue(self, v): return f"{v:g}"


class PaperBox(QDialog):
    """Pick a sheet size. It starts on Letter, and any width and height can be typed."""
    def __init__(self, parent, title, ok, cur=None, count=0, same=None):
        super().__init__(parent); self.setWindowTitle(title); o = QVBoxLayout(self); o.setContentsMargins(26, 22, 26, 22); o.setSpacing(16); o.addWidget(QLabel(title, objectName="big")); h = QHBoxLayout(); h.setSpacing(24); o.addLayout(h); self.pic = Paper(); h.addWidget(self.pic, 0, Qt.AlignTop); g = QFormLayout(); g.setVerticalSpacing(12); g.setHorizontalSpacing(14); h.addLayout(g, 1); self.off = False
        self.size_ = QComboBox(); self.size_.setMinimumWidth(270); self.size_.setMaxVisibleItems(16); [self.size_.addItem(f"{n}, {w:g} × {t:g}", (w, t)) for n, w, t in SIZES]
        if same: self.size_.addItem(f"Same as this page, {same[0]:g} × {same[1]:g}", same)
        self.size_.addItem("Custom size", None); g.addRow("Size", self.size_); self.size_.currentIndexChanged.connect(self.preset)
        q = QHBoxLayout(); q.setSpacing(8); self.up, self.side = QPushButton("Portrait", objectName="seg"), QPushButton("Landscape", objectName="seg"); grp = QButtonGroup(self)
        for b in (self.up, self.side): b.setCheckable(True); grp.addButton(b); q.addWidget(b, 1); b.clicked.connect(self.turn)
        self.up.setChecked(True); g.addRow("Direction", q); q = QHBoxLayout(); q.setSpacing(8); self.w, self.h = Inches(), Inches(); q.addWidget(self.w, 1); q.addWidget(QLabel("×")); q.addWidget(self.h, 1); g.addRow("Width × height", q); self.w.valueChanged.connect(self.typed); self.h.valueChanged.connect(self.typed)
        self.n = QSpinBox(); self.n.setRange(1, 500); g.addRow("Number of pages", self.n); self.at = None
        if count: self.at = QComboBox(); [self.at.addItem(t, k) for t, k in ((f"After page {cur+1}", cur+1), (f"Before page {cur+1}", cur), ("At the front", 0), ("At the end", count))]; g.addRow("Where", self.at)
        bb = QDialogButtonBox(); b = bb.addButton(ok, QDialogButtonBox.AcceptRole); b.setObjectName("primary"); b.setDefault(True); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); o.addWidget(bb); self.preset()
    def put(self, w, h): self.off = True; self.w.setValue(w); self.h.setValue(h); self.off = False; (self.side if w > h else self.up).setChecked(True); self.pic.show_size(self.w.value(), self.h.value())
    def preset(self, *_):
        s = self.size_.currentData()
        if s and not self.off: w, h = s; self.put(w, h) if self.size_.currentText().startswith("Same") else self.put(max(w, h), min(w, h)) if self.side.isChecked() else self.put(min(w, h), max(w, h))
        elif not s: self.w.setFocus(); self.w.selectAll()
    def turn(self): w, h = self.w.value(), self.h.value(); (w > h) != self.side.isChecked() and self.put(h, w)
    def typed(self, *_):
        if self.off: return
        w, h = self.w.value(), self.h.value(); k = next((i for i in range(self.size_.count()) if (s := self.size_.itemData(i)) and abs(min(s)-min(w, h)) < .006 and abs(max(s)-max(w, h)) < .006), self.size_.count()-1); self.off = True; self.size_.blockSignals(True); self.size_.setCurrentIndex(k); self.size_.blockSignals(False); self.off = False; w != h and (self.side if w > h else self.up).setChecked(True); self.pic.show_size(w, h)
    def result_(self): return {"w": self.w.value()*72, "h": self.h.value()*72, "n": self.n.value(), "at": self.at.currentData() if self.at else 0}


def paper(parent, title, ok, cur=None, count=0, same=None):
    d = PaperBox(parent, title, ok, cur, count, same); return d.result_() if d.exec() == QDialog.Accepted else None


class Authorities(QDialog):
    """The certificate authorities and signers this person added."""
    def __init__(self, parent, trust, add):
        super().__init__(parent); self.trust = trust; self.setWindowTitle("Trusted authorities"); self.setMinimumWidth(620); v = QVBoxLayout(self); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(14); v.addWidget(QLabel("Trusted authorities", objectName="big"))
        l = QLabel("A signature shows as confirmed when it leads back to an authority you trust. Windows already trusts many of them. Add others here, such as the DoD and ECA roots, using certificate files from the agency's own website."); l.setWordWrap(True); l.setObjectName("dim"); v.addWidget(l)
        self.list = QListWidget(); self.list.setMinimumHeight(190); self.list.setWordWrap(True); v.addWidget(self.list); bb = QDialogButtonBox(); a = bb.addButton("Add from a file", QDialogButtonBox.ActionRole); self.gone = bb.addButton("Remove", QDialogButtonBox.ActionRole); b = bb.addButton("Close", QDialogButtonBox.RejectRole); b.setObjectName("primary"); b.setDefault(True)
        a.clicked.connect(lambda: (add(self), self.fill())); self.gone.clicked.connect(self.drop); bb.rejected.connect(self.reject); v.addWidget(bb); self.list.currentRowChanged.connect(lambda i: self.gone.setEnabled(i >= 0 and bool(self.ders))); self.fill()
    def fill(self):
        from . import sign
        self.ders = self.trust.roots(); self.list.clear(); self.gone.setEnabled(False)
        for d in self.ders: c = sign.cert(d); self.list.addItem(QListWidgetItem(f"{sign.who(c)}\n{sign.company(c)+', ' if sign.company(c) else ''}good until {sign.dates(c)[1]:%m/%d/%Y}"))
        if not self.ders: i = QListWidgetItem("None added yet."); i.setFlags(Qt.NoItemFlags); self.list.addItem(i)
    def drop(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.ders): self.trust.remove(self.ders[i]); self.fill()
