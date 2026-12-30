"""The update's own windows, like the ones in Prime's estimating launcher: "is ready" with Not now and Quit and restart,
and what's new in a version, a card for each version, under Prime's navy band."""
import html, os, re
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

NAVY, RED, INK, MUTED, WIDTH, TALL = "#283890", "#f01f24", "#1d2650", "#5b6275", 780, 450
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QSS = f"""
QDialog#prime {{ background: #f3f5fa; }} QDialog#prime QLabel {{ background: transparent; border: 0; padding: 0; margin: 0; }}
QLabel#uband {{ color: white; font-size: 15px; }} QLabel#utitle {{ color: white; font-size: 27px; font-weight: 600; }} QLabel#usub {{ color: #dfe4f7; font-size: 15px; }}
QDialog#prime QLabel#uchip {{ background: rgba(255,255,255,36); color: white; border: 1px solid rgba(255,255,255,72); border-radius: 12px; padding: 3px 12px; font-size: 13px; }}
QFrame#ucard {{ background: white; border: 1px solid #e0e4ee; border-radius: 10px; }} QLabel#uhead {{ color: {NAVY}; font-size: 17px; font-weight: 600; }} QLabel#ucount {{ color: {MUTED}; font-size: 13px; }}
QLabel#uitem {{ color: {INK}; font-size: 14px; }} QLabel#udot {{ color: {NAVY}; font-size: 9px; }} QFrame#ufoot {{ background: white; border: 0; border-top: 1px solid #e0e4ee; }} QLabel#uinfo {{ color: {MUTED}; font-size: 13px; }}
QPushButton#ulater, QPushButton#ugo {{ min-height: 20px; padding: 9px 22px; font-size: 14px; border-radius: 6px; min-width: 96px; font-weight: 600; }}
QPushButton#ulater {{ background: white; color: {INK}; border: 1px solid #c8cedd; }} QPushButton#ulater:hover {{ background: #f1f3f9; }}
QPushButton#ugo {{ background: {NAVY}; color: white; border: 1px solid {NAVY}; }} QPushButton#ugo:hover {{ background: #33449f; }} QPushButton#ugo:focus, QPushButton#ulater:focus {{ border: 1px solid #7f8fe0; }}
QScrollArea#unotes, QScrollArea#unotes > QWidget > QWidget {{ background: transparent; border: 0; }}
"""


def label(text, name, rich=False, wrap=True): l = QLabel(text, objectName=name); l.setTextFormat(Qt.RichText if rich else Qt.PlainText); l.setWordWrap(wrap); return l
def rich(t): return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(t, quote=False))


class Band(QFrame):
    """navy over a red rule, with the program's own mark faintly on the right"""
    def __init__(self): super().__init__(); self.pic = QPixmap(ROOT+"/prime.png")
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); r = self.rect(); g = QLinearGradient(0, 0, r.width(), r.height()); g.setColorAt(0, QColor(NAVY)); g.setColorAt(1, QColor("#3a4cae")); q.fillRect(r, g); q.fillRect(0, r.height()-3, r.width(), 3, QColor(RED))
        k = self.devicePixelRatioF(); p = self.pic.scaled(int(72*k), int(72*k), Qt.KeepAspectRatio, Qt.SmoothTransformation); p.setDevicePixelRatio(k); q.drawPixmap(r.width()-28-72, (r.height()-3-72)//2, p)


def card(version, items):
    c = QFrame(objectName="ucard"); v = QVBoxLayout(c); v.setContentsMargins(20, 14, 20, 16); v.setSpacing(8); h = QHBoxLayout(); h.addWidget(label(f"Version {version}", "uhead", wrap=False)); h.addStretch(1); h.addWidget(label(f"{len(items)} change{'' if len(items) == 1 else 's'}", "ucount", wrap=False)); v.addLayout(h)
    for t in items:
        r = QHBoxLayout(); r.setSpacing(9); d = label("\u25cf", "udot", wrap=False); d.setFixedWidth(10); d.setContentsMargins(0, 5, 0, 0); r.addWidget(d, 0, Qt.AlignTop); r.addWidget(label(rich(t), "uitem", True), 1); v.addLayout(r)
    return c


class PrimeWindow(QDialog):
    def __init__(self, parent, name, title, sub="", chip="", since=()):
        super().__init__(parent, objectName="prime"); self.setWindowTitle(name); self.setStyleSheet(QSS); self.setFixedWidth(WIDTH); o = QVBoxLayout(self); o.setContentsMargins(0, 0, 0, 0); o.setSpacing(0)
        b = Band(); v = QVBoxLayout(b); v.setContentsMargins(28, 18, 124, 20); v.setSpacing(5); v.addWidget(label("<b>PRIME</b>&nbsp; <span style='color:#c9d0ee'>Mechanical &middot; PDF Editor</span>", "uband", True)); v.addWidget(label(title, "utitle"))
        if sub: v.addWidget(label(sub, "usub"))
        if chip: h = QHBoxLayout(); h.setContentsMargins(0, 5, 0, 0); h.addWidget(label(chip, "uchip", wrap=False)); h.addStretch(1); v.addLayout(h)
        b.setMinimumHeight(122); o.addWidget(b); inner = QWidget(); l = QVBoxLayout(inner); l.setContentsMargins(24, 18, 24, 18); l.setSpacing(12); self.items = [t for s in since for t in s["notes"]]
        for s in since: s["notes"] and l.addWidget(card(s["release"], s["notes"]))
        if not self.items: l.addWidget(label("Small improvements.", "uinfo"))
        l.addStretch(1); self.notes = QScrollArea(objectName="unotes"); self.notes.setWidgetResizable(True); self.notes.setFocusPolicy(Qt.NoFocus); self.notes.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.notes.setWidget(inner); o.addWidget(self.notes); f = QFrame(objectName="ufoot"); self.foot = QHBoxLayout(f); self.foot.setContentsMargins(24, 14, 24, 16); self.foot.setSpacing(10); o.addWidget(f)
    def button(self, text, name, f): b = QPushButton(text, objectName=name); b.clicked.connect(f); b.setCursor(Qt.PointingHandCursor); b.setDefault(name == "ugo"); b.setAutoDefault(name == "ugo"); self.foot.addWidget(b); return b
    def showEvent(self, e):
        super().showEvent(e); l = self.notes.widget().layout(); room = max(180, self.screen().availableSize().height()-360); self.notes.setFixedHeight(max(90, min(TALL, room, l.totalHeightForWidth(WIDTH-14)+2))); o = self.layout(); o.activate(); self.setFixedHeight(o.totalHeightForWidth(WIDTH))
        if p := self.parentWidget(): self.move(p.window().frameGeometry().center()-self.rect().center())


class UpdateWindow(PrimeWindow):
    """accepted: quit and restart now. Rejected: not now, the banner stays."""
    def __init__(self, parent, now, o):
        n = len(o["since"]); super().__init__(parent, "Update ready", f"Version {o['version']} is ready", f"This PC missed {n} updates. This one brings them all." if n > 1 else "Here\u2019s what\u2019s new.", f"{now} \u2192 {o['version']}", o["since"])
        self.foot.addWidget(label("Quit and restart closes the program, puts the update in and opens it again with your files. It asks about unsaved work first.", "uinfo"), 1); self.foot.addSpacing(8); self.later = self.button("Not now", "ulater", self.reject); self.go = self.button("Quit and restart", "ugo", self.accept); self.go.setFocus()


class WhatsNew(PrimeWindow):
    def __init__(self, parent, title, sub, since): super().__init__(parent, "What\u2019s new", title, sub, "", since); self.foot.addStretch(1); self.button("Close", "ugo", self.accept).setFocus()
