"""Keeps every window and popup inside the screen it is on, with its buttons in reach."""
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QFrame, QScrollArea, QVBoxLayout, QWidget

SIDE, TITLE = 24, 48   # room kept for a popup's own frame and title


def screen_of(w):
    """The screen a popup should open on: the one that shows most of the window it belongs to."""
    p = w.parentWidget(); p = p.window() if p else w; r = p.frameGeometry(); area = lambda s: (lambda c: max(0, c.width())*max(0, c.height()))(s.geometry() & r)
    s = max(QApplication.screens(), key=area); return s if area(s) else p.screen()


def room(w): a = screen_of(w).availableGeometry(); return QSize(a.width()-SIDE, a.height()-TITLE)


def roll(d):
    """Let the choices scroll and keep the buttons below them, for a popup that is taller than the screen allows."""
    old = d.layout(); bb = d.findChild(QDialogButtonBox); inner = QWidget(); m = old.contentsMargins(); old.setContentsMargins(m.left(), m.top(), m.right()-6 if m.right() > 12 else m.right(), 8); wide = max(d.width(), d.minimumWidth())
    if bb: bb.setParent(None)
    inner.setLayout(old); s = QScrollArea(); s.setFrameShape(QFrame.NoFrame); s.setWidgetResizable(True); s.setWidget(inner); s.viewport().setAutoFillBackground(False); inner.setAutoFillBackground(False); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff if inner.minimumSizeHint().width() <= room(d).width() else Qt.ScrollBarAsNeeded)
    v = QVBoxLayout(d); v.setContentsMargins(0, 0, 0, m.bottom()); v.setSpacing(10); v.addWidget(s, 1); d.rolled = s
    if bb: b = QVBoxLayout(); b.setContentsMargins(m.left(), 0, m.right(), 0); b.addWidget(bb); v.addLayout(b); bb.show()
    d.resize(wide+16, d.height())


def place(d, x, y):
    """Put a popup here, or as near as the screen allows."""
    a = screen_of(d).availableGeometry(); s = d.geometry().size(); d.move(max(a.left()+SIDE//2, min(x, a.right()-SIDE//2-s.width())), max(a.top()+4, min(y, a.bottom()-(TITLE-4)-s.height())))


def popup(d):
    """Called as a popup opens: small enough for its screen, and wholly on it."""
    if isinstance(d, QFileDialog): return
    a = screen_of(d).availableGeometry(); top = room(d); lay = d.layout(); size = d.geometry().size()   # some popups have a "size" of their own
    if d.minimumWidth() != d.maximumWidth(): d.setMinimumWidth(min(d.minimumWidth(), top.width()))
    if d.minimumHeight() != d.maximumHeight(): d.setMinimumHeight(min(d.minimumHeight(), top.height()))
    if lay and not hasattr(d, "rolled") and type(d).__name__ != "QMessageBox" and d.objectName() != "prime":
        w = min(size.width(), top.width()); need = max(lay.totalMinimumSize().height(), lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else 0)
        if need > top.height(): roll(d); size = QSize(d.width(), top.height())
    d.resize(size.boundedTo(top)); p = d.parentWidget(); c = (p.window().frameGeometry() if p else a).center(); s = d.geometry().size()
    place(d, c.x()-s.width()//2, c.y()-(s.height()+TITLE-8)//2)


def inside(r, a, slack=0, bar=60):
    """The place for a main window r on a screen whose free part is a: never larger than the screen, and with its top bar in reach.
    slack: how far a window that Windows itself has put at the edge may stick out. Moves nothing that is already fine."""
    w = a.width() if r.width() > a.width()+slack else r.width(); h = a.height() if r.height() > a.height()+slack else r.height()
    x, y = r.x(), r.y()
    if w != r.width(): x = a.x()
    if h != r.height(): y = a.y()
    x = max(a.x()-w+3*bar, min(x, a.x()+a.width()-3*bar)); y = max(a.y()-slack, min(y, a.y()+a.height()-bar)); return QRect(x, y, w, h)
