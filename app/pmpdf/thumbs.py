"""The small pages in the sidebar. Press one and drag it to its new place; a line shows where it lands. Several chosen pages move together."""
from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QApplication, QListView, QListWidget, QWidget
from .theme import C


class Carried(QWidget):
    """The page in hand, with how many when there are several."""
    def __init__(self, pix, n):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput); self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.pix, self.n = pix, n; self.resize(136, 136); self.setWindowOpacity(.9)
    def follow(self, g): self.move(g-QPoint(68, 60))
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        for i in range(min(2, self.n-1), -1, -1): q.setOpacity(1 if i == 0 else .55); q.drawPixmap(QRectF(4+i*6, 4+i*6, 116, 116), self.pix, QRectF(self.pix.rect()))
        if self.n > 1: q.setOpacity(1); q.setPen(QPen(QColor(C["card"]), 2)); q.setBrush(QColor(C["accent"])); t = str(self.n); f = QFont(self.font()); f.setPixelSize(13); f.setWeight(QFont.DemiBold); q.setFont(f); r = QRectF(94, 6, max(26, q.fontMetrics().horizontalAdvance(t)+16), 26); q.drawRoundedRect(r, 13, 13); q.setPen(QColor(C["onaccent"])); q.drawText(r, Qt.AlignCenter, t)


class Thumbs(QListWidget):
    dropped = Signal(list, int)   # page numbers, and the page they go in front of
    def __init__(self):
        super().__init__(objectName="thumbs"); self.setViewMode(QListView.IconMode); self.setResizeMode(QListView.Adjust); self.setMovement(QListView.Static); self.setDragEnabled(False); self.setDragDropMode(QAbstractItemView.NoDragDrop); self.setAcceptDrops(False); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel); self.verticalScrollBar().setSingleStep(40); self.setIconSize(QSize(152, 152)); self.setGridSize(QSize(172, 188)); self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.turn = 1; self.goal = None; self.glide = QPropertyAnimation(self.verticalScrollBar(), b"value", self); self.glide.setEasingCurve(QEasingCurve.OutCubic); self.glide.setDuration(140); self.glide.finished.connect(lambda: setattr(self, "goal", None))
        self.held = self.kept = self.ghost = self.gap = self.beside = None; self.moving = []; self.roll = QTimer(self, interval=16, timeout=self.scroll_on)
    def wheelEvent(self, e):
        """A turn of the wheel moves a set number of pages and stops with a page at the top. A touchpad moves smoothly."""
        d = e.angleDelta().y(); b = self.verticalScrollBar(); row = self.gridSize().height()
        if not d or e.modifiers() & Qt.ControlModifier: return e.accept()
        cols = max(1, self.viewport().width()//self.gridSize().width()); rows = max(1, -(-self.turn//cols))
        if abs(d) < 120: b.setValue(b.value()-round(d/120*rows*row) or b.value()); return e.accept()
        now = b.value() if self.goal is None else self.goal; at = now/row; at = (int(at+.999) if d > 0 else int(at+.001))-round(d/120)*rows; self.goal = max(0, min(b.maximum(), at*row)); self.glide.stop(); self.glide.setStartValue(b.value()); self.glide.setEndValue(self.goal); g = self.goal; self.glide.start(); self.goal = g; e.accept()
    def mousePressEvent(self, e):
        it = self.itemAt(e.position().toPoint()); self.kept = None
        if e.button() != Qt.LeftButton or not it: return super().mousePressEvent(e)
        self.held = e.globalPosition().toPoint()
        if it.isSelected() and len(self.selectedItems()) > 1 and e.modifiers() == Qt.NoModifier: self.kept = QMouseEvent(e.type(), e.position(), e.globalPosition(), e.button(), e.buttons(), e.modifiers())   # a chosen group stays chosen until it is clear this is a click
        else: super().mousePressEvent(e)
    def mouseMoveEvent(self, e):
        if self.held is None or not e.buttons() & Qt.LeftButton: self.held is None and super().mouseMoveEvent(e); return
        g = e.globalPosition().toPoint()
        if not self.ghost:
            if (g-self.held).manhattanLength() < QApplication.startDragDistance() or self.count() < 2: return
            self.moving = sorted(self.row(i) for i in self.selectedItems())
            if not self.moving: return
            k = self.devicePixelRatioF(); it = self.itemAt(self.viewport().mapFromGlobal(self.held)) or self.item(self.moving[0]); self.ghost = Carried(it.icon().pixmap(self.iconSize(), k), len(self.moving)); self.ghost.show(); self.grabKeyboard(); self.viewport().setCursor(Qt.ClosedHandCursor); self.roll.start()
        self.track(g)
    def track(self, g):
        self.ghost.follow(g); was = (self.gap, self.beside); self.gap = self.gap_at(self.viewport().mapFromGlobal(g))
        if was != (self.gap, self.beside): self.viewport().update()
    def one(self): return self.viewport().width() < 2*self.gridSize().width()
    def gap_at(self, p):
        """The page number the pages would go in front of. None away from the sidebar."""
        v = self.viewport().rect()
        if not v.adjusted(-60, -60, 60, 60).contains(p): return None
        p = QPoint(min(max(p.x(), 0), v.width()-1), p.y()); best = None
        for i in range(self.count()):
            r = self.visualItemRect(self.item(i))
            if r.bottom() < p.y()-self.gridSize().height() or r.top() > p.y()+self.gridSize().height(): continue
            c = r.center(); d = (abs(c.y()-p.y()), abs(c.x()-p.x()))
            d = d[0] if self.one() else (0 if r.top() <= p.y() <= r.bottom() else d[0], d[1])
            if best is None or d < best[0]: best = (d, i, c)
        if best is None: self.beside = None; return self.count()
        after = p.y() > best[2].y() if self.one() else p.x() > best[2].x(); self.beside = (best[1], after); return best[1]+after
    def scroll_on(self):
        """Near the top or bottom the list rolls by itself, faster further out."""
        g = QCursor.pos() if QApplication.platformName() != "offscreen" else self.ghost.pos()+QPoint(68, 60); p = self.viewport().mapFromGlobal(g); H = self.viewport().height(); by = p.y()-44 if p.y() < 44 else p.y()-(H-44) if p.y() > H-44 else 0; b = self.verticalScrollBar(); was = b.value()
        if by and self.gap is not None: b.setValue(was+int(max(-40, min(40, by*.6))) or was)
        if b.value() != was: self.track(g); self.viewport().update()
    def let_go(self):
        if self.ghost: self.ghost.close(); self.ghost.deleteLater(); self.releaseKeyboard(); self.viewport().unsetCursor(); self.roll.stop()
        self.held = self.kept = self.ghost = self.gap = None; self.moving = []; self.viewport().update()
    def mouseReleaseEvent(self, e):
        if not self.ghost:
            k = self.kept; self.held = self.kept = None
            if k: super().mousePressEvent(k)
            return super().mouseReleaseEvent(e)
        self.track(e.globalPosition().toPoint()); ns, at = self.moving, self.gap; self.let_go(); self.setState(QAbstractItemView.NoState)
        if at is not None: self.dropped.emit(ns, at)
    def keyPressEvent(self, e): (e.key() == Qt.Key_Escape and self.let_go()) if self.ghost else super().keyPressEvent(e)
    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.ghost: return
        q = QPainter(self.viewport()); q.setRenderHint(QPainter.Antialiasing); veil = QColor(C["card"]); veil.setAlpha(165); q.setPen(Qt.NoPen)
        for i in self.moving:
            if i < self.count(): q.fillRect(self.visualItemRect(self.item(i)), veil)
        if self.gap is None or not self.count(): return
        q.setBrush(QColor(C["accent"])); i, last = self.beside or (self.count()-1, True); r = self.visualItemRect(self.item(i))
        if self.one(): y = min(self.viewport().height()-5, max(5, r.bottom()+1 if last else r.top())); a, b = QPointF(r.left()+16, y), QPointF(r.right()-16, y); line = QRectF(a.x(), y-1.5, b.x()-a.x(), 3)
        else: x = min(self.viewport().width()-5, max(5, r.right()+1 if last else r.left())); a, b = QPointF(x, r.top()+10), QPointF(x, r.bottom()-10); line = QRectF(x-1.5, a.y(), 3, b.y()-a.y())
        q.drawRoundedRect(line, 1.5, 1.5); q.drawEllipse(a, 4.5, 4.5); q.drawEllipse(b, 4.5, 4.5)
