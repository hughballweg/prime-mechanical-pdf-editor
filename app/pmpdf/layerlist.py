"""The Layers panel: an eye to show or hide each layer, a click to draw on it, and a printer to keep it off paper."""
from PySide6.QtCore import QEvent, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QStyledItemDelegate, QToolTip, QVBoxLayout, QWidget
from . import layers
from .icons import icon
from .look import face
from .theme import C

ROW = Qt.UserRole


class Rows(QStyledItemDelegate):
    def eye(self, r): return QRect(r.left()+6, r.top(), 34, r.height())
    def printer(self, r): return QRect(r.right()-37, r.top(), 32, r.height())
    def sizeHint(self, o, i): return QSize(100, 38)
    def paint(self, q, o, i):
        name, on, out, now = i.data(ROW); r = o.rect.adjusted(6, 1, -6, -1); hov = o.widget.hover == i.row(); q.save(); q.setRenderHint(QPainter.Antialiasing)
        if now or hov: q.setPen(QPen(QColor(C["accent"]), 1.5) if now else Qt.NoPen); q.setBrush(QColor(C["soft"])); q.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 8, 8)
        x = r.x()+12
        if name: icon("eye" if on else "eyeoff", 19, "icon" if on else "faint", "icon" if on else "faint").paint(q, QRect(r.x()+9, r.center().y()-9, 19, 19)); x = r.x()+38
        right = r.right()-10
        if name and (hov or not out): icon("print" if out else "noprint", 17, "dim" if out else "accent", "dim" if out else "accent").paint(q, QRect(r.right()-28, r.center().y()-8, 17, 17)); right -= 28
        if now: f = face(12, QFont.DemiBold); w = QFontMetrics(f).horizontalAdvance("Drawing"); q.setFont(f); q.setPen(QColor(C["accent"])); q.drawText(QRect(right-w, r.y(), w+2, r.height()), Qt.AlignVCenter, "Drawing"); right -= w+8
        f = face(14, QFont.DemiBold if now else QFont.Normal); q.setFont(f); q.setPen(QColor(C["ink"] if on else C["faint"])); q.drawText(QRect(x, r.y(), right-x, r.height()), Qt.AlignVCenter, QFontMetrics(f).elidedText(name or "No layer", Qt.ElideRight, right-x)); q.restore()


class LayerPanel(QWidget):
    def __init__(self, win):
        super().__init__(); self.win = win; v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        self.empty = QWidget(); e = QVBoxLayout(self.empty); e.setContentsMargins(16, 6, 16, 10); e.setSpacing(12); t = QLabel("Put what you draw on layers, then show, hide or print each one by itself.", objectName="dim"); t.setWordWrap(True); e.addWidget(t); self.usual = QPushButton("Add Supply, Return,\nExhaust and Notes", objectName="wide"); self.usual.clicked.connect(lambda: self.win.add_usual()); e.addWidget(self.usual); v.addWidget(self.empty)
        self.list = L = QListWidget(); L.setObjectName("layers"); L.hover = -1; L.setItemDelegate(Rows(L)); L.setMouseTracking(True); L.viewport().installEventFilter(self); L.setSelectionMode(QListWidget.NoSelection); L.setFocusPolicy(Qt.NoFocus); L.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); L.setVerticalScrollMode(QListWidget.ScrollPerPixel); L.setContextMenuPolicy(Qt.CustomContextMenu); L.customContextMenuRequested.connect(lambda p: (lambda i: i and i.data(ROW)[0] and self.win.layer_menu(i.data(ROW)[0]).exec(L.viewport().mapToGlobal(p)))(L.itemAt(p))); v.addWidget(L, 1)
        self.foot = QWidget(); h = QHBoxLayout(self.foot); h.setContentsMargins(12, 8, 12, 10); h.setSpacing(8)
        for t, on in (("Show all", True), ("Hide all", False)): b = QPushButton(t, objectName="wide"); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0, on=on: self.win.pdf.show_layers({n: on for n, *_ in self.win.pdf.layers()})); h.addWidget(b, 1)
        v.addWidget(self.foot)
    def fill(self, rows, now):
        """rows: [(name, showing, printing)]"""
        at = self.list.verticalScrollBar().value(); self.list.clear(); self.empty.setVisible(not rows); self.foot.setVisible(len(rows) > 1); self.list.setVisible(bool(rows))
        for r in [("", True, True), *rows] if rows else []: i = QListWidgetItem(); i.setData(ROW, (*r, r[0] == now)); i.setData(Qt.AccessibleTextRole, r[0] or "No layer"); self.list.addItem(i)
        self.list.verticalScrollBar().setValue(at)
    def part(self, p):
        """-> (name, 'eye', 'print' or 'draw') under the pointer"""
        i = self.list.itemAt(p)
        if not i: return None
        name, on, out, now = i.data(ROW); d = self.list.itemDelegate(); r = self.list.visualItemRect(i); return i, name, on, out, "eye" if name and d.eye(r).contains(p) else "print" if name and d.printer(r).contains(p) else "draw"
    def eventFilter(self, o, e):
        t = e.type()
        if t in (QEvent.MouseMove, QEvent.Leave):
            i = self.list.indexAt(e.position().toPoint()).row() if t == QEvent.MouseMove else -1
            if i != self.list.hover: self.list.hover = i; o.update()
        elif t == QEvent.ToolTip:
            h = self.part(e.pos())
            if h: QToolTip.showText(e.globalPos(), {"eye": "Hide this layer" if h[2] else "Show this layer", "print": "Don't print this layer" if h[3] else "Print this layer", "draw": "Draw on this layer" if h[1] else "Draw without a layer"}[h[4]])
            return True
        elif t == QEvent.MouseButtonDblClick and e.button() == Qt.LeftButton:
            h = self.part(e.position().toPoint())
            if h and h[1] and h[4] == "draw": self.win.name_layer(h[1])
            elif h: self.press(h)
            return True
        elif t == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
            h = self.part(e.position().toPoint()); h and self.press(h); return True
        return False
    def press(self, h):
        _, name, on, out, what = h; p = self.win.pdf
        if what == "eye": p.show_layers({name: not on})
        elif what == "print": p.print_layer(name, not out)
        else: self.win.draw_on(name)
