"""The strip of open files. A tab can be dragged along the strip, out into a window of its own, or onto another window's strip."""
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QTabBar, QWidget
from .theme import C


class Ghost(QWidget):
    """The tab being carried, with a small picture of its page."""
    def __init__(self, title, page):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput); self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.title, self.page, self.apart = title, page, False; self.shape(False)
    def shape(self, apart):
        self.apart = apart; h = min(200, 210*self.page.height()/max(1, self.page.width())) if apart and self.page else 0; self.resize(QSize(230, int(36+(h+10 if h else 0)))); self.update()
    def follow(self, p): self.move(p-QPoint(40, 18))
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); r = QRectF(self.rect()).adjusted(.75, .75, -.75, -.75); q.setPen(QPen(QColor(C["accent"]), 1.5)); q.setBrush(QColor(C["card"])); q.drawRoundedRect(r, 9, 9); q.setPen(QColor(C["ink"])); q.drawText(QRect(14, 0, self.width()-28, 36), Qt.AlignVCenter, q.fontMetrics().elidedText(self.title, Qt.ElideMiddle, self.width()-28))
        if self.apart and self.page:
            a = QRectF(10, 36, self.width()-20, self.height()-46); s = min(a.width()/self.page.width(), a.height()/self.page.height()); w, h = self.page.width()*s, self.page.height()*s; b = QRectF(a.center().x()-w/2, a.y(), w, h); q.drawImage(b, self.page); q.setPen(QPen(QColor(C["line"]), 1)); q.setBrush(Qt.NoBrush); q.drawRect(b)


class Tabs(QTabBar):
    moved = Signal(int, int)   # along this strip
    def __init__(self, win): super().__init__(); self.win = win; self.held = None; self.first = None; self.ghost = None; self.mark = None; self.setContextMenuPolicy(Qt.CustomContextMenu); self.customContextMenuRequested.connect(self.menu)
    def mousePressEvent(self, e):
        super().mousePressEvent(e); i = self.tabAt(e.position().toPoint())
        if e.button() == Qt.LeftButton and i > 0: self.held = (self.win.body.widget(i), e.globalPosition().toPoint())
        elif e.button() == Qt.LeftButton and i == 0: self.first = e.globalPosition().toPoint()
        elif e.button() == Qt.MiddleButton and i > 0: self.win.close_doc(i)
    def mouseMoveEvent(self, e):
        if self.first and e.buttons() & Qt.LeftButton and self.win.win and (e.globalPosition().toPoint()-self.first).manhattanLength() > QApplication.startDragDistance(): self.first = None; self.win.win.carry(); return   # the Start tab carries the window
        if not self.held or not e.buttons() & Qt.LeftButton: return super().mouseMoveEvent(e)
        g = e.globalPosition().toPoint()
        if not self.ghost:
            if (g-self.held[1]).manhattanLength() < QApplication.startDragDistance()+2: return
            d = self.held[0]; self.ghost = Ghost(d.pdf.name, d.view.little()); self.ghost.show(); self.grabKeyboard()
        self.track(g)
    def track(self, g):
        """Where the tab would land if it were let go here."""
        to = next((w for w in self.win.front_first() if w.strip().contains(g)), None); [w.bar.show_gap(None) for w in self.win.ALL if w is not to]
        if to is self.win:
            i = self.tabAt(self.mapFromGlobal(QPoint(g.x(), self.mapToGlobal(QPoint(0, self.height()//2)).y()))); j = self.win.body.indexOf(self.held[0])
            if i > 0 and i != j:
                r = self.tabRect(i); x = self.mapFromGlobal(g).x()
                if (x > r.center().x()) == (i > j): self.moved.emit(j, i)
        elif to: to.bar.show_gap(to.bar.gap_at(g))
        if self.ghost.apart != (to is None): self.ghost.shape(to is None)
        self.ghost.follow(g); return to
    def gap_at(self, g):
        x = self.mapFromGlobal(g).x(); return next((i for i in range(1, self.count()) if x < self.tabRect(i).center().x()), self.count())
    def show_gap(self, i):
        if i != self.mark: self.mark = i; self.update()
    def let_go(self):
        if self.ghost: self.ghost.close(); self.ghost.deleteLater(); self.releaseKeyboard()
        self.held = self.ghost = None; [w.bar.show_gap(None) for w in self.win.ALL]
    def mouseReleaseEvent(self, e):
        self.first = None
        if not self.ghost: self.held = None; return super().mouseReleaseEvent(e)
        g = e.globalPosition().toPoint(); d = self.held[0]; to = self.track(g); i = to.bar.gap_at(g) if to else 0; self.let_go(); super().mouseReleaseEvent(e)
        if to is self.win: return
        self.win.send_doc(d, to, i, g)
    def keyPressEvent(self, e): self.let_go() if self.ghost and e.key() == Qt.Key_Escape else super().keyPressEvent(e)
    def paintEvent(self, e):
        super().paintEvent(e)
        if self.mark: x = self.tabRect(self.mark).left() if self.mark < self.count() else self.tabRect(self.count()-1).right()+1; q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.setPen(Qt.NoPen); q.setBrush(QColor(C["accent"])); q.drawRoundedRect(QRectF(max(0, min(self.width()-3, x-1.5)), 6, 3, self.height()-9), 1.5, 1.5)
    def menu(self, p):
        i = self.tabAt(p)
        if i < 1: return
        m = self.build_menu(self.win.body.widget(i)); m.exec(self.mapToGlobal(p))
    def build_menu(self, d):
        from .icons import icon
        from .look import rounded
        w = self.win; m = rounded(QMenu(self)); others = [o for o in w.front_first() if o is not w]
        if w.bar.count() > 2 or not others: a = m.addAction(icon("window"), "Move to a new window"); a.setEnabled(w.bar.count() > 2 or w is w.ALL[0]); a.triggered.connect(lambda: w.send_doc(d))
        for o in others: m.addAction(icon("window"), "Move to the window with "+(o.doc.pdf.name if o.doc else "the start page")).triggered.connect(lambda _=0, o=o: w.send_doc(d, o, o.bar.count()))
        m.addSeparator(); m.addAction(icon("close"), "Close").triggered.connect(lambda: w.close_doc(w.body.indexOf(d))); return m
