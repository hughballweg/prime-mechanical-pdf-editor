"""How the program looks: colors, fonts, floating bars, cards and the paper preview."""
import os, re, sys
from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QStyle, QStyledItemDelegate, QWidget
from . import fonts as fonts_
from .icons import icon
from .theme import C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD = Qt.UserRole+7


def fonts():
    """Barlow ships with the program, so it looks the same on every PC."""
    d = os.path.join(ROOT, "fonts"); [QFontDatabase.addApplicationFont(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".ttf")]
    return "Barlow" if "Barlow" in QFontDatabase.families() else "Segoe UI"


def face(px, weight=QFont.Normal): f = QFont("Barlow"); f.setPixelSize(px); f.setWeight(QFont.Weight(weight)); return f


def tint_title(w, back="bar", ink="barink"):
    """Windows 11 can paint the title bar in the program's own color."""
    if sys.platform != "win32": return
    try:
        import ctypes; c = QColor(C[back]); t = QColor(C[ink]); set_ = ctypes.windll.dwmapi.DwmSetWindowAttribute
        for key, v in ((35, c.red() | c.green() << 8 | c.blue() << 16), (36, t.red() | t.green() << 8 | t.blue() << 16)): x = ctypes.c_uint(v); set_(ctypes.c_void_p(int(w.winId())), key, ctypes.byref(x), 4)
    except Exception: pass


def rounded(m): m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint); m.setAttribute(Qt.WA_TranslucentBackground); return m


class FontBox(QComboBox):
    """The list of fonts, each written in itself."""
    picked = Signal(str)
    class Row(QStyledItemDelegate):
        def paint(self, q, o, i):
            q.save(); on = o.state & (QStyle.State_Selected | QStyle.State_MouseOver); on and q.fillRect(o.rect, QColor(C["tint"])); name = i.data(); f = fonts_.qfont(name, 18); q.setPen(QColor(C["ink"])); q.setFont(f); r = o.rect.adjusted(12, 0, -8, 0); m = q.fontMetrics()
            q.drawText(r, Qt.AlignVCenter | Qt.AlignLeft, name if all(m.inFont(c) for c in name if c != " ") else name); q.restore()
        def sizeHint(self, o, i): return QSize(250, 34)
    def __init__(self):
        super().__init__(); self.setFocusPolicy(Qt.NoFocus); self.setToolTip("Font"); self.setFixedWidth(168); self.setMaxVisibleItems(14); self.setStyleSheet("QComboBox { combobox-popup: 0; }"); self.addItems(fonts_.names()); self.setItemDelegate(self.Row(self)); self.view().setMinimumWidth(270); self.textActivated.connect(self.picked)
    def show_font(self, name): self.blockSignals(True); i = self.findText(name or fonts_.PLAIN); self.setCurrentIndex(i); i < 0 and self.setPlaceholderText(name or ""); self.blockSignals(False)


class Float(QWidget):
    """A white rounded bar with a soft shadow that floats over the page."""
    M = 12
    def __init__(self, parent, name=""):
        super().__init__(parent); self.setObjectName(name); self.row = QHBoxLayout(self); m = self.M; self.row.setContentsMargins(m+8, m+5, m+8, m+5); self.row.setSpacing(3); self.row.setSizeConstraint(QHBoxLayout.SetFixedSize)
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(self.M, self.M, -self.M, -self.M); q.setPen(Qt.NoPen)
        for i in range(9, 0, -1): q.setBrush(QColor(24, 34, 66, 4)); q.drawRoundedRect(r.adjusted(-i, -i+3, i, i+2), 11+i, 11+i)
        q.setBrush(QColor(C["card"])); q.drawRoundedRect(r, 11, 11)
    def mousePressEvent(self, e): e.accept()
    def wheelEvent(self, e): e.accept()


class Cards(QStyledItemDelegate):
    """List rows with an icon, a bold heading, wrapped words and a small gray line."""
    trash = Signal(object)
    def __init__(self, view, bin=False): super().__init__(view); self.view, self.bin = view, bin; view.setMouseTracking(True)
    def boxes(self, d, w):
        x, y, out = 40, 9, []; w = max(60, w-x-(34 if self.bin else 12))
        for k, f, c in (("head", face(14, QFont.DemiBold), C["ink"]), ("body", face(14), C["ink"]), ("meta", face(12), C["dim"])):
            if not d.get(k): continue
            h = QFontMetrics(f).boundingRect(QRect(0, 0, w, 4000), Qt.TextWordWrap, d[k]).height() if k != "meta" else QFontMetrics(f).height(); out.append((k, f, c, QRect(x, y, w, h))); y += h+3
        return out, y+6
    def sizeHint(self, o, i):
        d = i.data(CARD)
        if not d: return super().sizeHint(o, i)
        return QSize(60, 30) if d.get("group") else QSize(60, self.boxes(d, self.view.viewport().width()-12)[1])
    def bin_box(self, r): return QRect(r.right()-31, r.top()+6, 26, 26)
    def paint(self, q, o, i):
        d = i.data(CARD)
        if not d: return super().paint(q, o, i)
        q.save(); q.setRenderHint(QPainter.Antialiasing); r = o.rect.adjusted(6, 1, -6, -1)
        if d.get("group"): q.setFont(face(12, QFont.DemiBold)); q.setPen(QColor(C["dim"])); q.drawText(r.adjusted(8, 6, 0, 0), Qt.AlignVCenter, d["group"]); q.restore(); return
        on, hov = o.state & QStyle.State_Selected, o.state & QStyle.State_MouseOver
        if on or hov: q.setPen(QPen(QColor(C["accent"]), 1.5) if on else Qt.NoPen); q.setBrush(QColor(C["soft"])); q.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 8, 8)
        d["icon"].paint(q, QRect(r.x()+10, r.y()+8, 20, 20))
        for k, f, c, b in self.boxes(d, r.width())[0]:
            q.setFont(f); q.setPen(QColor(c)); b = b.translated(r.topLeft())
            if k == "meta": q.drawText(b, Qt.AlignLeft, QFontMetrics(f).elidedText(d[k], Qt.ElideMiddle, b.width()))
            else: q.drawText(b, Qt.TextWordWrap, d[k])
        if self.bin and (on or hov): icon("trash", 18, "dim").paint(q, self.bin_box(r).adjusted(4, 4, -4, -4))
        q.restore()
    def editorEvent(self, e, model, o, i):
        if self.bin and e.type() == QEvent.MouseButtonRelease and i.data(CARD) and not i.data(CARD).get("group") and self.bin_box(o.rect.adjusted(6, 1, -6, -1)).contains(e.position().toPoint()): self.trash.emit(i.data(Qt.UserRole)); return True
        return False


QSS = """
* { font-family: "@F"; font-size: 14px; color: @ink; }
QMainWindow, QDialog, QMessageBox { background: @card; } View { background: @desk; border: 0; } QDialog QToolButton { background: @card; border: 1px solid @edge; border-radius: 7px; padding: 4px; } QDialog QToolButton:hover { border-color: @edge2; }
#top { background: @bar; border-bottom: 1px solid @barline; } #top QToolButton { color: @barink; border: 0; border-radius: 7px; padding: 7px; font-size: 15px; font-weight: 500; } #top QToolButton:hover, #top QToolButton:pressed, #top QToolButton[on="true"] { background: @barhover; }
#top QToolButton#mode { color: @bardim; border-radius: 0; padding: 3px 0 0; border-bottom: 3px solid transparent; } #top QToolButton#mode:hover { color: @barink; background: transparent; } #top QToolButton#mode:checked { color: @baron; border-bottom: 3px solid @baron; background: transparent; }
#top QToolButton#file { color: @barink; font-weight: 600; padding: 7px 11px; } #top QToolButton::menu-indicator { image: none; width: 0; }
#save { background: @save; color: @onsave; font-weight: 600; font-size: 15px; border: 0; border-top-left-radius: 8px; border-bottom-left-radius: 8px; border-top-right-radius: 0; border-bottom-right-radius: 0; padding: 0; min-width: 72px; max-width: 72px; } #save:hover, #top QToolButton#more:hover { background: @save2; } #top QToolButton#more { background: @save; border-top-left-radius: 0; border-bottom-left-radius: 0; border-top-right-radius: 8px; border-bottom-right-radius: 8px; border-left: 1px solid @save2; padding: 8px 5px; } #save:disabled, #top QToolButton#more:disabled { background: @saveoff; color: @bardim; border-color: @bar; }
#rail { background: @rail; border-right: 1px solid @line; } #rail QScrollArea, #rail QWidget { background: @rail; } #tool { background: transparent; color: @ink; border: 0; border-radius: 8px; text-align: left; padding: 0 9px; font-size: 14px; font-weight: 500; min-width: 0; } #rail #tool:hover { background: @hover; } #rail #tool:pressed { background: @press; } #rail #tool:checked { background: @tint; color: @accent; font-weight: 600; }
#rail #rule { background: @line; } #rail QScrollBar:vertical { width: 7px; background: @rail; } #rail QScrollBar::handle { background: @edge; margin: 0 1px; border-radius: 2px; }
#news { background: @tint; border: 0; border-bottom: 1px solid @tint2; } #newsl { color: @ink; font-size: 14px; } #newsb, #newsgo { min-height: 18px; padding: 5px 14px; border-radius: 6px; font-weight: 600; } #newsb { background: transparent; color: @accent; border: 0; } #newsb:hover { background: @tint2; } #newsgo { background: @accent; color: @onaccent; border: 0; } #newsgo:hover { background: @accent2; } #setleft { background: @rail; border: 0; border-right: 1px solid @line; } #setlist { background: transparent; border: 0; outline: 0; font-size: 15px; font-weight: 500; } #setlist::item { border-radius: 8px; padding: 4px 8px; color: @ink; } #setlist::item:hover { background: @hover; } #setlist::item:selected { background: @tint; color: @accent; } #setpage, #setscroll { background: @card; border: 0; } #setname { font-size: 14px; color: @ink; } #setline { background: @line; border: 0; } #setfoot { background: @card; border-top: 1px solid @line; } #docs { background: @soft; } #docs QToolButton { border: 0; border-radius: 6px; padding: 4px; } #docs QToolButton:hover { background: @hover; } QTabBar { background: transparent; } #docs QTabBar::tab { background: transparent; padding: 7px 13px; margin: 4px 1px 0; border-top-left-radius: 8px; border-top-right-radius: 8px; max-width: 240px; color: @dim; font-weight: 500; } #docs QTabBar::tab:hover { background: @hover; } #docs QTabBar::tab:selected { background: @card; color: @ink; }
#panel, #side { background: @card; } #panel { border-right: 1px solid @line; } #side { border-left: 1px solid @line; } #keys { background: @card; border-bottom: 1px solid @line; } #keys QToolButton { border: 0; border-radius: 0; padding: 9px 0 7px; border-bottom: 2px solid transparent; } #keys QToolButton:hover { background: @soft; } #keys QToolButton:checked { border-bottom: 2px solid @accent; }
#title { font-size: 16px; font-weight: 600; padding: 10px 12px 9px 14px; } #pbar QToolButton { border: 0; border-radius: 7px; padding: 5px; font-weight: 500; } #pbar QToolButton:hover { background: @soft; }
#panel QListWidget, #panel QTreeWidget, #side QListWidget { border: 0; background: @card; outline: 0; } #panel QListWidget::item { border-radius: 7px; padding: 5px; } #panel QListWidget::item:hover, #panel QTreeWidget::item:hover { background: @soft; } #panel QListWidget::item:selected, #panel QTreeWidget::item:selected { background: @tint; color: @ink; } #panel QTreeWidget::item { padding: 5px 2px; } #panel #thumbs::item, #panel #thumbs::item:hover, #panel #thumbs::item:selected { background: transparent; }
#filter { margin: 0 12px 8px; }
QSplitter::handle { background: transparent; } QSplitter::handle:hover, QSplitter::handle:pressed { background: @accent; }
#symbol { background: @card; border: 1px solid @line; border-radius: 9px; font-size: 12px; padding: 4px 2px 5px; } #symbol:hover { border-color: @accent; background: @soft; } #symbol:checked { border: 2px solid @accent; background: @soft; }
#draw, #drawin { background: @card; border: 0; } #drawin QLabel, #drawin QWidget { background: transparent; } #part { font-weight: 600; font-size: 15px; } #sidehead { background: @card; border-bottom: 1px solid @line; } #sidehead QPushButton { background: transparent; border: 0; border-bottom: 2px solid transparent; border-radius: 0; padding: 10px 6px 8px; color: @dim; font-weight: 600; min-width: 0; } #sidehead QPushButton:hover { color: @ink; } #sidehead QPushButton:checked { color: @accent; border-bottom: 2px solid @accent; } #sidehead QToolButton { border: 0; border-radius: 7px; padding: 5px; } #sidehead QToolButton:hover { background: @soft; }
#draw QToolButton#dot { padding: 1px; border: 2px solid transparent; border-radius: 15px; } #draw QToolButton#dot:checked { border-color: @accent; } #draw QPushButton#wide { padding: 7px 10px; font-weight: 500; min-width: 0; background: @card; border: 1px solid @edge; border-radius: 8px; } #draw QPushButton#wide:hover { background: @soft; } #draw QLineEdit, #draw QDoubleSpinBox, #draw QComboBox { background: @card; padding: 5px 8px; }
QSlider { min-height: 22px; background: transparent; } QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: @edge; } QSlider::sub-page:horizontal { height: 4px; border-radius: 2px; background: @accent; } QSlider::handle:horizontal { width: 14px; height: 14px; margin: -6px 0; border-radius: 8px; background: @card; border: 2px solid @accent; } QSlider::handle:horizontal:hover { background: @tint; }
#opts QLabel, #opts QCheckBox, #opts QComboBox, #opts QSpinBox, #opts QDoubleSpinBox, #opts QLineEdit, #opts QToolButton, #zoom QLabel, #zoom QLineEdit, #zoom QToolButton, #finder QLineEdit, #finder QLabel { font-size: 14px; }
#opts QToolButton, #zoom QToolButton, #finder QToolButton { border: 0; border-radius: 7px; padding: 6px; font-weight: 500; } #opts QToolButton:hover, #zoom QToolButton:hover, #finder QToolButton:hover { background: @soft; } #opts QToolButton:pressed, #zoom QToolButton:pressed { background: @hover; } #opts QToolButton#dot { padding: 1px; border: 2px solid transparent; border-radius: 15px; } #opts QToolButton#dot:checked { border-color: @ink; background: @card; } #hint, #dim { color: @dim; } #bit { background: @line; }
#zoom QLineEdit { padding: 3px 4px; } #finder QLineEdit { min-width: 210px; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QDateEdit { background: @card; border: 1px solid @edge; border-radius: 7px; padding: 6px 9px; selection-background-color: @accent; selection-color: @onaccent; } QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover, QDateEdit:hover { border-color: @edge2; } QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QDateEdit:focus { border: 1px solid @accent; }
QComboBox::drop-down, QDateEdit::drop-down { border: 0; width: 26px; } QComboBox::down-arrow, QDateEdit::down-arrow { image: url("@U/down.svg"); width: 16px; height: 16px; } QComboBox QAbstractItemView { background: @card; border: 1px solid @edge; padding: 4px; outline: 0; selection-background-color: @tint; selection-color: @ink; } QComboBox QAbstractItemView::item { min-height: 28px; padding: 0 6px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-position: top right; width: 20px; border: 0; margin: 2px 2px 0 0; } QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-position: bottom right; width: 20px; border: 0; margin: 0 2px 2px 0; } QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url("@U/up.svg"); width: 12px; height: 12px; } QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url("@U/down.svg"); width: 12px; height: 12px; }
QCheckBox { spacing: 8px; padding: 2px; background: transparent; } QCheckBox::indicator, QTreeWidget::indicator, QListWidget::indicator { width: 17px; height: 17px; border: 1.5px solid @edge2; border-radius: 5px; background: @card; } QCheckBox::indicator:hover , QTreeWidget::indicator:hover { border-color: @accent; } QCheckBox::indicator:checked, QTreeWidget::indicator:checked, QListWidget::indicator:checked { background: @accent; border-color: @accent; image: url("@U/check.svg"); }
QWidget#live { border: 1px solid @accent; border-radius: 0; padding: 0 1px; background: #fff; color: #111; } QWidget#live QAbstractItemView { color: @ink; } QListWidget#live::item:selected { background: @accent; color: @onaccent; } QComboBox#live::drop-down { width: 16px; }
QPushButton { background: @soft; border: 0; border-radius: 8px; padding: 9px 17px; min-width: 60px; font-weight: 600; } QPushButton:hover { background: @hover; } QPushButton:pressed { background: @press; } QPushButton:focus { outline: 0; border: 2px solid @accent; padding: 7px 15px; } QPushButton#primary { background: @accent; color: @onaccent; } QPushButton#primary:hover { background: @accent2; } QPushButton:disabled { color: @faint; }
QPushButton#seg { background: @card; border: 1px solid @edge; padding: 7px 12px; font-weight: 500; } QPushButton#seg:hover { background: @soft; } QPushButton#seg:checked { background: @accent; color: @onaccent; border-color: @accent; }
#big { font-size: 21px; font-weight: 600; } #label { font-weight: 500; }
QMenu { background: @card; border: 1px solid @line; border-radius: 10px; padding: 6px; } QMenu::item { padding: 8px 30px 8px 10px; border-radius: 7px; } QMenu::icon { padding-left: 9px; } QMenu::item:selected { background: @tint; } QMenu::item:disabled { color: @faint; } QMenu::separator { height: 1px; background: @line; margin: 6px 5px; }
QToolTip { background: @tip; color: @ontip; border: 1px solid @tip; padding: 5px 8px; font-size: 13px; } #toast { background: @tip; color: @ontip; border-radius: 11px; padding: 12px 18px; font-weight: 500; }
QTabWidget::pane { border: 1px solid @line; background: @card; border-radius: 8px; } QTabWidget QTabBar::tab { padding: 9px 18px; border-bottom: 3px solid transparent; color: @dim; font-weight: 500; } QTabWidget QTabBar::tab:selected { border-bottom: 3px solid @accent; color: @ink; }
QDialog QTreeWidget { border: 1px solid @edge; border-radius: 8px; outline: 0; padding: 4px; background: @card; color: @ink; } QDialog QTreeWidget::item { padding: 6px 4px; border: 0; } QDialog QTreeWidget::item:selected { background: @tint; color: @ink; } QDialog QTreeWidget QHeaderView, QDialog QTreeWidget QHeaderView::section { background: @card; color: @dim; border: 0; padding: 4px; } QToolButton#choose { padding: 7px 12px; } QToolButton#choose::menu-indicator { image: none; width: 0; }
QDialog QListWidget { border: 1px solid @edge; border-radius: 8px; outline: 0; padding: 4px; } QDialog QListWidget::item { padding: 7px; border-radius: 6px; } QDialog QListWidget::item:selected { background: @tint; color: @ink; }
QScrollBar:vertical { background: transparent; width: 12px; } QScrollBar:horizontal { background: transparent; height: 12px; } QScrollBar::handle { background: @edge; border-radius: 4px; margin: 2px; min-height: 36px; min-width: 36px; } QScrollBar::handle:hover { background: @edge2; } QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; } QScrollBar::add-page, QScrollBar::sub-page { background: transparent; } QAbstractScrollArea::corner { background: transparent; }
QProgressBar { border: 0; background: @line; border-radius: 4px; } QProgressBar::chunk { background: @accent; border-radius: 4px; }
#start, #start > QWidget, #startin { background: @soft; } #start QLabel { background: transparent; } #hello { font-size: 30px; font-weight: 600; } #sub { font-size: 16px; color: @dim; } #h2 { font-size: 18px; font-weight: 600; }
#card { background: @card; border: 1px solid @line; border-radius: 14px; padding: 0; text-align: left; } #card:hover { border: 1px solid @accent; background: @card; } #card:focus { border: 2px solid @accent; padding: 0; } #card #ct { font-size: 16px; font-weight: 600; } #card #cs { color: @dim; } #card #badge { background: @tint; border-radius: 12px; }
#recent { background: @card; border: 1px solid @line; border-radius: 14px; padding: 7px 0; outline: 0; }
"""


BARS = ("#top", "#save", "#more", "#rail", "#tool", "#docs", "#opts", "#zoom", "#finder", "#keys", "#pbar", "#title", "#news", "#hint")
def sheet(u=1):
    """u: how much larger the toolbars are than usual. Windows and pages keep their size."""
    def rule(m): return m[1]+"{"+re.sub(r"(\d+(?:\.\d+)?)px", lambda n: n[0] if float(n[1]) < 2 else f"{round(float(n[1])*u)}px", m[2])+"}" if any(b in m[1] for b in BARS) and "#dot" not in m[1] else m[0]
    q = QSS if u == 1 else re.sub(r"([^{}]+)\{([^{}]*)\}", rule, QSS)
    return re.sub(r"@([a-z]\w*)", lambda m: C[m[1]], q.replace("@F", fonts()).replace("@U", os.path.join(ROOT, "ui").replace("\\", "/")))


class Paper(QWidget):
    """A small picture of the sheet, drawn to scale."""
    def __init__(self): super().__init__(); self.w, self.h = 8.5, 11; self.setFixedSize(210, 230)
    def show_size(self, w, h): self.w, self.h = w, h; self.update()
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); q.setPen(Qt.NoPen); q.setBrush(QColor(C["soft"])); q.drawRoundedRect(QRectF(self.rect()), 12, 12); f = min(146/self.w, 158/self.h, 14); w, h = max(6, self.w*f), max(6, self.h*f); r = QRectF((self.width()-w)/2, (self.height()-h)/2-6, w, h)
        for i in range(6, 0, -1): q.setBrush(QColor(24, 34, 66, 9)); q.drawRoundedRect(r.adjusted(-i, -i+2, i, i+2), i, i)
        q.setBrush(Qt.white); q.drawRect(r); q.setPen(QColor(C["dim"])); q.setFont(face(13, QFont.Medium)); q.drawText(QRectF(0, self.height()-27, self.width(), 20), Qt.AlignCenter, f"{self.w:g} × {self.h:g} in")
