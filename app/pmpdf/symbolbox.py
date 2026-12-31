"""The Symbols panel: click a symbol, then click the page."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontMetrics, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QScrollArea, QToolButton, QVBoxLayout, QWidget
from . import geom as G, symbols
from .look import face
from .theme import C


def picture(a, size=52, color=None):
    """A symbol as an icon."""
    w, h = a.get("real") or a["paper"]; f = (size-10)/max(w, h); W, H = w*f, h*f; p = QPixmap(size*2, size*2); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing); q.scale(2, 2)
    G.paint(q, G.shapes({**a, "type": "symbol", "box": [(size-W)/2, (size-H)/2, W, H], "rot": 0, "color": color or C["icon"], "width": 1.3})); q.end(); p.setDevicePixelRatio(2); return QIcon(p)


class SymbolPanel(QScrollArea):
    CELL = 88
    def __init__(self, win):
        super().__init__(); self.win = win; self.setWidgetResizable(True); self.setFrameShape(QScrollArea.NoFrame); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); w = QWidget(); self.setWidget(w); v = QVBoxLayout(w); v.setContentsMargins(10, 0, 8, 12); v.setSpacing(8); self.viewport().setAutoFillBackground(False); w.setAutoFillBackground(False)
        self.find = QLineEdit(); self.find.setPlaceholderText("Find a symbol"); self.find.setClearButtonEnabled(True); self.find.textChanged.connect(lambda: self.lay()); v.addWidget(self.find); self.tip = QLabel(objectName="dim"); self.tip.setWordWrap(True); v.addWidget(self.tip); self.box = QVBoxLayout(); self.box.setSpacing(6); v.addLayout(self.box); v.addStretch(1); self.parts = []; self.buttons = {}; self.cols = 0; self.setProperty("on", ""); self.fill()
    def fill(self):
        """Make the buttons again, after the person's own symbols or the colors changed."""
        for t, g, _ in self.parts: t.deleteLater(); g.deleteLater()
        self.parts, self.buttons = [], {}; own = self.win.cfg.get("symbols", [])
        for title, items in symbols.groups(own):
            t = QLabel(title, objectName="part"); g = QWidget(); QGridLayout(g).setContentsMargins(0, 0, 0, 6); g.layout().setSpacing(4); self.box.addWidget(t); self.box.addWidget(g); B = []
            for key, name in items:
                b = QToolButton(objectName="symbol"); a = symbols.start(key, own); b.setIcon(picture(a)); b.setIconSize(QSize(52, 52)); b.setText(name); b.setToolTip(name); b.setAccessibleName(name); b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon); b.setCheckable(True); b.setFocusPolicy(Qt.NoFocus); b.setFixedHeight(84); b.clicked.connect(lambda _=0, k=key: self.win.take_symbol(k)); B.append(b); self.buttons[key] = b
                if key.startswith("my:"): b.setContextMenuPolicy(Qt.CustomContextMenu); b.customContextMenuRequested.connect(lambda p, b=b, k=key: self.win.symbol_menu(k).exec(b.mapToGlobal(p)))
            self.parts.append((t, g, B))
        self.cols = 0; self.lay()
    def lay(self):
        n = max(2, (self.viewport().width()-18)//self.CELL); f = self.find.text().strip().lower(); any_ = False
        for t, g, B in self.parts:
            l = g.layout(); show = [b for b in B if f in b.toolTip().lower()]; [(l.removeWidget(b), b.setVisible(b in show)) for b in B]; [l.addWidget(b, i//n, i % n) for i, b in enumerate(show)]; [l.setColumnStretch(i, 1 if i < n else 0) for i in range(12)]; t.setVisible(bool(show)); g.setVisible(bool(show)); any_ |= bool(show)
        for _, _, B in self.parts:
            for b in B: w = max(60, (self.viewport().width()-18)//n-6); b.setFixedWidth(w); b.setText(QFontMetrics(face(12)).elidedText(b.toolTip(), Qt.ElideRight, w-8))
        self.tip.setText("Click a symbol, then click the page. Press R to turn it and Esc to stop." if any_ else "No symbol has that name."); self.cols = n
    def mark(self, key): [b.setChecked(k == key) for k, b in self.buttons.items()]
    def resizeEvent(self, e): super().resizeEvent(e); self.lay()
