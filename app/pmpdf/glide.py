"""Press the mouse wheel, then move the mouse: the pages roll that way, faster the farther it goes from where it was pressed.
A click leaves it rolling until the next click. Holding the wheel down rolls until it is let go."""
import time
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QWidget
from .theme import C


class Anchor(QWidget):
    """The mark where the wheel was pressed, with an arrow for each way that can be rolled."""
    def __init__(self, area, wide): super().__init__(area); self.wide = wide; self.way = 0; self.setAttribute(Qt.WA_TransparentForMouseEvents); self.resize(38, 38)
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.setPen(QPen(QColor(C["line"]), 1.2)); q.setBrush(QColor(C["card"])); q.drawEllipse(QRectF(1, 1, 36, 36)); q.translate(19, 19); q.setPen(Qt.NoPen); ink, on = QColor(C["dim"]), QColor(C["accent"]); q.setBrush(ink); q.drawEllipse(QPointF(0, 0), 2.2, 2.2)
        for i in range(4):
            if i % 2 == 0 or self.wide: q.setBrush(on if i == 0 and self.way < 0 or i == 2 and self.way > 0 else ink); q.drawPolygon(QPolygonF([QPointF(0, -13), QPointF(4.4, -7.6), QPointF(-4.4, -7.6)]))
            q.rotate(90)


class Glide(QObject):
    """turn(way): goes to the next page where pages are shown one at a time. quick: how much faster than usual."""
    STILL = 12
    def __init__(self, area, turn=None, on=lambda: True, quick=lambda: 1):
        super().__init__(area); self.area, self.turn, self.on, self.quick = area, turn, on, quick; self.mark = None; self.speed = 0; self.timer = QTimer(self, interval=12, timeout=self.step); self.timer.setTimerType(Qt.PreciseTimer); self.vp = area.viewport(); self.vp.installEventFilter(self)
    where = staticmethod(QCursor.pos)
    @property
    def fast(self): return self.mark is not None and abs(self.speed) > 3500
    def eventFilter(self, o, e):
        t = e.type()
        if self.mark is None:
            if o is self.vp and t == QEvent.MouseButtonPress and e.button() == Qt.MiddleButton and self.on(): return self.start(e.globalPosition().toPoint())
            return False
        if t == QEvent.MouseButtonRelease and e.button() == Qt.MiddleButton:
            if self.pulled or time.monotonic()-self.began > .6: self.stop()   # it was held down
            return True
        if t in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick): self.stop(); return True
        if t == QEvent.Wheel or t == QEvent.ApplicationDeactivate: self.stop(); return t == QEvent.Wheel
        if t in (QEvent.KeyPress, QEvent.ShortcutOverride): self.stop(); return e.key() == Qt.Key_Escape
        return t == QEvent.MouseMove
    def start(self, g):
        v, h = self.area.verticalScrollBar(), self.area.horizontalScrollBar(); wide = h.maximum() > h.minimum()
        if v.maximum() <= v.minimum() and not wide and not self.turn: return True
        self.at, self.began, self.last, self.pulled, self.rest, self.over, self.speed = g, time.monotonic(), time.monotonic(), False, [0, 0], 0, 0
        self.mark = Anchor(self.area, wide); self.mark.move(self.area.mapFromGlobal(g)-QPoint(19, 19)); self.mark.show(); self.mark.raise_(); QApplication.instance().installEventFilter(self); QApplication.setOverrideCursor(Qt.SizeAllCursor if wide else Qt.SizeVerCursor); self.timer.start(); return True
    def pace(self, d, still):
        """Points a second for a mouse this far from the mark: gentle near it, several pages a second farther out."""
        d, s = abs(d)-still, 1 if d > 0 else -1; return 0 if d <= 0 else s*min(40000, 60+9*d+2.6*d**1.5)*self.quick()
    def step(self):
        if not self.area.isVisible(): self.stop(); return
        now = time.monotonic(); dt = min(.1, now-self.last); self.last = now; p = self.where()-self.at; self.pulled = self.pulled or p.manhattanLength() > self.STILL
        self.speed = self.pace(p.y(), self.STILL); way = (self.speed > 0)-(self.speed < 0)
        if way != self.mark.way: self.mark.way = way; self.mark.update()
        for i, (b, s) in enumerate(((self.area.verticalScrollBar(), self.speed), (self.area.horizontalScrollBar(), self.pace(p.x(), 40) if self.mark.wide else 0))):
            self.rest[i] += s*dt; n = int(self.rest[i]); self.rest[i] -= n
            if not n: continue
            old = b.value(); b.setValue(old+n); left = n-(b.value()-old)
            if i == 0 and self.turn:
                self.over = self.over+left if left and (self.over > 0) == (left > 0) else left
                if abs(self.over) >= max(300, self.area.viewport().height()*.6): self.turn(1 if self.over > 0 else -1); self.over = 0
    def stop(self):
        if self.mark is None: return
        self.timer.stop(); self.speed = 0; m, self.mark = self.mark, None; m.hide(); m.deleteLater(); QApplication.instance().removeEventFilter(self); QApplication.restoreOverrideCursor(); self.area.viewport().update()
