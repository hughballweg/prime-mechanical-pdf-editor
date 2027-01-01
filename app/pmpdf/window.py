"""The main window: tool rail, document tabs, side panels and every command."""
import copy, datetime, json, os, re, subprocess, sys, tempfile, threading, time, uuid
import fitz
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QEvent, QItemSelectionModel, QEventLoop, QMimeData, QPoint, QPointF, QProcess, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QImage, QKeySequence, QPageLayout, QPageSize, QPainter, QPen, QPixmap, QShortcut, QTransform
from PySide6.QtWidgets import QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QProgressBar, QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter, QStackedWidget, QStyle, QTabBar, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
from . import fonts, forms, geom as G, theme, __version__
from .canvas import UNIT, View
from .dialogs import COLORS, Authorities, SignBox, Swatch, form, paper, sure, tell
from .engine import NAMES, Locked, Pdf, page_scales, style_of, write_file
from .frame import WIN, Frame
from .icons import icon, logo
from . import spell
from .tabs import Tabs
from .thumbs import Thumbs
from .pagebox import CombineBox, DeleteBox, ExtractBox, InsertBox, MoveBox, ReplaceBox, SheetBox, Source, SplitBox, run_box
from . import compare, fit, layers, menus
from .comparebox import CompareBox
from .layerlist import LayerPanel
from .manybox import DoneBox, ManyBox
from .symbolbox import SymbolPanel
from . import symbols
from .glide import Glide
from .settings import SettingsWindow
from .sidebars import CLOSED, DrawPanel, Grip, Points
from .update import Updater, history, quiet
from .whatsnew import UpdateWindow, WhatsNew
from .look import CARD, Cards, Float, FontBox, face, rounded, sheet, tint_title

APP = "Prime Mechanical PDF Editor"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDFS = "PDF files (*.pdf)"
ANY = "PDFs, pictures and Office files (*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.gif *.docx *.doc *.rtf *.xlsx *.xls *.pptx *.ppt *.txt *.xps *.epub *.svg)"
OFFICE = (".docx", ".doc", ".rtf", ".xlsx", ".xls", ".pptx", ".ppt")
HOME = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), APP)
STYLE0 = {"color": "#e0232e", "op": 1, "width": 1.5, "size": 12, "fill": None, "font": None, "bold": False, "ital": False, "fop": .35, "hatch": None, "bare": False, "round": 0, "ends": None}
STYLES = {"highlight": {"color": "#ffd60a", "op": .5}, "underline": {"color": "#1b8a3a"}, "ink": {"color": "#12262b"}, "check": {"color": "#12262b"}, "note": {"color": "#f08c00"}, "text": {"color": "#111111", "fop": 1}, "callout": {"fop": 1}, "count": {"color": "#1565c0"}, "notes": {"color": "#111111", "size": 8}, "scalebox": {"color": "#111111"}, "symbol": {"color": "#1565c0", "width": 1}, "length": {"color": "#1565c0"}, "perimeter": {"color": "#1565c0"}, "area": {"color": "#1565c0"}, "redact": {"color": "#000000"}, "cad": {"color": "#1f2f7a", "size": 11}}
SAME = {"cloudcall": "cloud", "cloudref": "cloud", "cad:line": "cad", "cad:poly": "cad", "cad:rect": "cad", "cad:circle": "cad", "cad:arc": "cad", "cad:duct": "cad", "cad:angle": "cad", "cross": "check", "dot": "check", "addtext": "text", "date": "text"}
STAMPS = [("APPROVED", "#1b8a3a"), ("APPROVED AS NOTED", "#1b8a3a"), ("REVISE AND RESUBMIT", "#e0232e"), ("REJECTED", "#e0232e"), ("FOR REVIEW", "#1565c0"), ("FOR CONSTRUCTION", "#1565c0"), ("NOT FOR CONSTRUCTION", "#e0232e"), ("AS BUILT", "#1565c0"), ("FIELD VERIFY", "#f08c00"), ("RECEIVED", "#1565c0"), ("VOID", "#e0232e"), ("DRAFT", "#5b6b70"), ("CONFIDENTIAL", "#e0232e"), ("PAID", "#1b8a3a")]
# (icon, label, command, tip) or None for a divider. "t:x" picks a tool, "m:x" opens a menu.
T = {"object": ("object", "Edit object", "t:object", "Move, resize or delete anything: words, logos, pictures, shapes (D)"), "hand": ("hand", "Hand", "t:hand", "Move the page (H)"), "select": ("select", "Select", "t:select", "Select text and markups, fill in fields (V)"), "blank": ("new", "Blank page", "insblank", "Add an empty sheet in any size")}
TOOLS = {
    "Home": [T["select"], T["hand"], None, ("edit", "Edit text", "t:edit", "Change words that are in the page (E)"), ("text", "Add text", "t:addtext", "Click and type. The box can be moved, resized and changed later."), T["object"], T["blank"], ("spell", "Spelling", "spelling", "Check every word in this PDF (F7)"), None, ("highlight", "Highlight", "t:highlight", "U"), ("cloud", "Cloud", "t:cloud", "C"), ("cloudcall", "Cloud + callout", "t:cloudcall", "Drag a cloud, then type in its text box. The arrow finds the cloud."), ("cloudref", "Cloud + note", "t:cloudref", "Drag a cloud, then type its note number"), ("callout", "Callout", "t:callout", "Q"), ("textbox", "Text box", "t:text", "T"), ("note", "Note", "t:note", "N"), ("stamp", "Stamp", "m:stamp", "S"), ("length", "Length", "t:length", "M"), None, ("sign", "Fill && sign", "m:sign", "Add your signature (G)"), ("merge", "Combine", "combine", "Join files into one PDF"), ("ocr", "OCR", "ocr", "Make scanned pages searchable"), ("word", "To Word", "to:word", "Save as a Word document"), ("excel", "To Excel", "to:excel", "Save as an Excel workbook that looks like the page")],
    "Comment": [T["select"], T["hand"], None, ("highlight", "Highlight", "t:highlight", "U"), ("underline", "Underline", "t:underline", ""), ("strike", "Strikeout", "t:strike", ""), ("squiggly", "Squiggly", "t:squiggly", ""), None, ("cloud", "Cloud", "t:cloud", "C"), ("cloudcall", "Cloud + callout", "t:cloudcall", "Drag a cloud, then type in its text box. The arrow finds the cloud."), ("cloudref", "Cloud + note", "t:cloudref", "Drag a cloud, then type its note number"), ("polycloud", "Free cloud", "t:polycloud", ""), ("callout", "Callout", "t:callout", "Q"), ("textbox", "Text box", "t:text", "T"), ("note", "Note", "t:note", "N"), ("stamp", "Stamp", "m:stamp", "S"), None, ("pen", "Pencil", "t:pen", "P"), ("eraser", "Eraser", "t:eraser", "Rub out pencil lines"), ("line", "Line", "t:line", "L"), ("arrow", "Arrow", "t:arrow", "A"), ("rect", "Rectangle", "t:rect", "R"), ("ellipse", "Oval", "t:ellipse", "O"), ("polyline", "Polyline", "t:polyline", ""), ("polygon", "Polygon", "t:polygon", ""), None, ("sheet", "Export list", "csv", "Save all markups to a spreadsheet file")],
    "Draw": [T["select"], T["hand"], ("scale", "Set scale", "scale", "Tell the program the drawing's scale"), ("area2", "Scale area", "t:scalearea", "Drag a box around a detail or enlarged plan that has a scale of its own"), None, ("line", "Line", "t:cad:line", "Click the start and the end, or type a length"), ("polyline", "Joined lines", "t:cad:poly", "Click each corner, press Enter to finish"), ("rect", "Box", "t:cad:rect", "Click two corners, or type a size such as 10' x 8'"), ("circle", "Circle", "t:cad:circle", "Click the center, then the edge, or type how wide it is"), ("arc", "Arc", "t:cad:arc", "Click the start, the end, then a point it passes through"), ("duct", "Duct", "t:cad:duct", "Two parallel lines, for ducts, walls and pipes"), ("offset", "Offset", "offset", "Copy what is selected at an exact distance"), ("symbols", "Symbols", "symbols", "Diffusers, VAV boxes, dampers and tags, placed with a click"), None, ("length", "Dimension", "t:length", "Measure between two points (M)"), ("angle", "Angle", "t:cad:angle", "Click a leg, the corner, then the other leg"), ("perimeter", "Path", "t:perimeter", "Click each corner, double-click to finish"), ("area", "Area", "t:area", "Click each corner, double-click to finish"), ("count", "Count", "t:count", "Click each item, press Enter to finish"), None, ("compare", "Compare", "compare", "Line up two versions of a drawing set and mark every change"), ("layers", "Layers", "layers", "Show, hide and print what you draw by layer"), ("sheet", "Export list", "csv", "Save all markups to a spreadsheet file")],
    "Edit": [T["select"], T["hand"], None, ("edit", "Edit text", "t:edit", "Change words that are in the page (E)"), ("text", "Add text", "t:addtext", "Click and type. The box can be moved, resized and changed later."), T["object"], ("replace", "Replace", "replace", "Find and replace words everywhere (Ctrl+H)"), ("spell", "Spelling", "spelling", "Check every word in this PDF (F7)"), None, ("image", "Add picture", "addpic", ""), None, ("link", "Link", "t:linkbox", "Drag a box, then choose where it goes"), ("bookmark", "Bookmark", "addmark", "Add a bookmark to this page (Ctrl+B)"), ("attach", "Attach file", "attach", "")],
    "Pages": [T["blank"], ("insert", "Insert file", "insfile", "Add pages from another file or a picture"), ("copy", "From open files", "insopen", "Add pages from another PDF that is open, before or after any page"), ("extract", "Extract", "extract", "Save pages as a new file"), ("split", "Split", "split", "Cut the file into several files"), ("replace", "Replace", "reppages", "Swap a page for one from another file"), ("copy", "Duplicate", "duplicate", ""), ("pages", "Move", "movepages", "Or drag pages in the Pages sidebar"), ("sheets", "Sheet names", "sheets", "Read sheet numbers such as M-101 from the title blocks, and make mentions of them clickable"), ("reverse", "Reverse", "reverse", "Turn the page order around"), ("trash", "Delete", "delpages", ""), None, ("rotL", "Rotate left", "rotL", ""), ("rotR", "Rotate right", "rotR", ""), ("crop", "Crop", "m:crop", ""), None, ("header", "Header", "header", "Header and footer"), ("bates", "Bates", "bates", "Number every page in order"), ("water", "Watermark", "watermark", ""), ("back", "Background", "background", ""), ("flatten", "Flatten", "flatten", "Make markups and fields part of the page")],
    "Form": [T["select"], ("fields", "Edit fields", "t:fields", "Move, resize, rename or delete fields"), ("detect", "Find fields", "detect", "Turn blank lines and boxes into fields"), None, ("field", "Text field", "t:f:text", ""), ("cbox", "Check box", "t:f:check", ""), ("radio", "Radio button", "t:f:radio", ""), ("drop", "Drop-down", "t:f:combo", ""), ("listbox", "List", "t:f:list", ""), ("date", "Date", "t:f:date", ""), ("button", "Button", "t:f:button", ""), ("signfield", "Signature", "t:f:sign", ""), None, ("reset", "Clear form", "reset", ""), ("import", "Import data", "importform", ""), ("export", "Export data", "exportform", ""), ("sheet", "To sheet", "formsheet", "Collect many filled forms into one spreadsheet")],
    "Protect": [("sign", "Signature", "m:sign", "Add your drawn or typed signature (G)"), ("cert", "Certify sign", "certsign", "Sign with a smart card, a token or a digital ID"), ("check", "Check", "checksign", "Check the signatures in this file and who signed"), ("authority", "Authorities", "trusted", "The certificate authorities you trust"), None, ("lock", "Password", "password", ""), ("unlock", "Unlock", "nopassword", "Take the password off"), None, ("redact", "Redact", "t:redact", "Mark what must be removed for good"), ("find", "Find && mark", "redactfind", "Mark every place a word appears"), ("trash", "Apply", "redactgo", "Remove everything that is marked"), ("broom", "Clean file", "sanitize", "Remove hidden information")],
    "Convert": [("word", "To Word", "to:word", ""), ("excel", "To Excel", "to:excel", "A workbook that looks like the page"), ("ppt", "PowerPoint", "to:ppt", ""), ("pics", "To pictures", "to:images", ""), ("txt", "To text", "to:text", ""), None, ("ocr", "OCR", "ocr", "Make scanned pages searchable"), ("shrink", "Reduce size", "shrink", "Make the file smaller"), None, ("new", "Blank PDF", "new", "Ctrl+N"), ("frompdf", "From files", "fromfiles", "Make a PDF from pictures, Word, Excel or PowerPoint files"), ("clip", "Clipboard", "fromclip", "Make a PDF from a copied picture"), ("merge", "Combine", "combine", "Join files into one PDF"), ("many", "Many files", "many", "Stamp, add headers, make searchable or combine a whole folder at once")],
    "View": [T["select"], T["hand"], ("zoom", "Zoom box", "t:zoombox", "Drag a box to zoom in (Z)"), ("snap", "Snapshot", "t:snap", "Copy part of a page as a picture"), None, ("fit", "Fit page", "fit:page", "Ctrl+0"), ("width", "Fit width", "fit:width", "Ctrl+2"), ("one", "Actual size", "actual", "Ctrl+1"), None, ("one", "Single page", "v:one", ""), ("scroll", "Scrolling", "v:scroll", ""), ("two", "Two pages", "v:two", ""), ("twoscroll", "Two, scroll", "v:twoscroll", ""), None, ("compare", "Compare", "compare", "Line up two versions of a drawing set and mark every change"), ("layers", "Layers", "layers", "Show or hide the layers in this PDF"), ("full", "Full screen", "full", "F11")],
}
RAILC, RAILON = ("icon", "accent"), ("accent", "accent")
KEYS = {"V": "select", "H": "hand", "Z": "zoombox", "E": "edit", "D": "object", "U": "highlight", "C": "cloud", "Q": "callout", "N": "note", "T": "text", "R": "rect", "O": "ellipse", "L": "line", "A": "arrow", "P": "pen", "M": "length"}
HINT = {"symbol": "Click where it goes. Press R to turn it, Esc to stop.", "scalearea": "Drag a box around the detail or enlarged plan, then pick its scale.", "cloudcall": "Drag a cloud around the spot, then type the words.", "cloudref": "Drag a cloud around the spot, then type a note number, 1 to 99.", "cad:line": "Click the start, then the end. Or type a length such as 12' 6\" and press Enter.", "cad:poly": "Click each corner, or type each length. Press Enter to finish.", "cad:rect": "Click two corners, or type a size such as 10' x 8'.", "cad:circle": "Click the center, then the edge. Or type how wide it is.", "cad:arc": "Click the start, the end, then a point it passes through.", "cad:duct": "Click along the middle of the duct. Press Enter to finish.", "cad:angle": "Click one leg, the corner, then the other leg.", "edit": "Click words to change them, or drag them to move them.", "polyline": "Click each point. Double-click or press Enter to finish.", "polygon": "Click each corner. Double-click or press Enter to finish.", "polycloud": "Click each corner. Double-click or press Enter to finish.", "perimeter": "Click each corner. Double-click or press Enter to finish.", "area": "Click each corner. Double-click or press Enter to finish.", "count": "Click each item. Press Enter when done.", "callout": "Press on the thing you are pointing at, then drag to where the words go.", "redact": "Drag over words or areas to mark them, then press Apply on the Protect tab.", "fields": "Drag fields to move them. Double-click one to change it. Press Delete to remove it.", "object": "Click anything on the page, then drag it. Drag a box around several things to pick them all.", "crop": "Drag a box around the part to keep.", "linkbox": "Drag a box where the link should be.", "snap": "Drag a box to copy that part as a picture.", "text": "Click or drag where the words should go.", "addtext": "Click where the words should start.", "picture": "Click where the picture should go.", "ink": "Click where the signature should go.", "stamp": "Click where the stamp should go.", "date": "Click where the date should go.", "eraser": "Drag over pencil lines to remove them."}


def run_many(b): return b.exec() == QDialog.Accepted


def ranges(s, n):
    """'1-3, 7' -> [0, 1, 2, 6]; None when it can't be read."""
    out = []
    if s.strip().lower() in ("", "all"): return list(range(n))
    for p in s.replace(";", ",").split(","):
        m = re.fullmatch(r"\s*(\d+)\s*(?:(?:-|to)\s*(\d+|end)?)?\s*", p.lower())
        if not m: return None
        a = int(m[1]); b = n if m[2] == "end" or (not m[2] and "-" in p) else int(m[2] or a)
        if not 1 <= a <= n or not 1 <= b <= n: return None
        out += range(a-1, b) if a <= b else range(a-1, b-2, -1)
    return list(dict.fromkeys(out))


def say(ns):
    out = []
    for n in sorted(ns):
        if out and out[-1][1] == n-1: out[-1][1] = n
        else: out.append([n, n])
    return ", ".join(str(a+1) if a == b else f"{a+1}-{b+1}" for a, b in out)


def on_paper(path):
    """The company logo. A dark theme gets a white card behind it, so the blue stays readable."""
    pm = QPixmap(path).scaledToWidth(900, Qt.SmoothTransformation); dark = QColor(theme.C["card"]).lightness() < 128; m = 54 if dark else 0; o = QPixmap(pm.width()+2*m, pm.height()+2*m); o.fill(Qt.transparent); q = QPainter(o); q.setRenderHint(QPainter.Antialiasing); q.setPen(Qt.NoPen); q.setBrush(Qt.white); dark and q.drawRoundedRect(o.rect(), 36, 36); q.drawPixmap(m, m, pm); q.end(); o.setDevicePixelRatio(3); return o


class Rail(QScrollArea):
    """One tab's tools, one under the other."""
    def __init__(self, win, items):
        super().__init__(); self.setWidgetResizable(True); self.setFrameShape(QFrame.NoFrame); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); w = QWidget(); v = QVBoxLayout(w); self.bs = []; self.setWidget(w); win.dye(lambda: (v.setContentsMargins(8, 8, 8, 8), v.setSpacing(win.gap())))
        for it in items:
            if it is None: l = QFrame(objectName="rule"); l.setFixedHeight(1); v.addSpacing(6); v.addWidget(l); v.addSpacing(6)
            else: b = win.button(*it); v.addWidget(b); self.bs.append((b, it[1]))
        v.addStretch()
    def wide(self, on): [b.setText("  "+t if on else "") for b, t in self.bs]


class Doc(QWidget):
    """An open file."""
    def __init__(self, win, pdf): super().__init__(); self.pdf = pdf; l = QVBoxLayout(self); l.setContentsMargins(0, 0, 0, 0); self.view = View(pdf, win); l.addWidget(self.view); self.tok = uuid.uuid4().hex[:10]; self.saved_rev = -1; self.sigs = None


class Window(QMainWindow):
    win = None; ALL = []; moving = False
    def __init__(self, home=HOME, like=None):
        super().__init__(); self.home = home; os.makedirs(os.path.join(home, "recovery"), exist_ok=True); self.cfg = {"name": "", "styles": {}, "recent": [], "stay": False, "signs": {}, "stamps": [], "ids": []}; Window.ALL.append(self)
        self.fresh = not os.path.exists(os.path.join(home, "settings.json"))
        try: self.cfg.update(json.load(open(os.path.join(home, "settings.json"), encoding="utf-8")))
        except Exception: pass
        if like: self.cfg = like.cfg
        theme.use(self.cfg.get("theme")); self.win = Frame(self) if WIN or os.environ.get("PM_FRAME") else None; spell.S.setup(home, self.cfg.get("spell", True), self.cfg.get("caps", False)); self.dyed = []; self.hinted = ""; self.u = 1; self.drawing = False; self.side_pick = ""; self.from_list = None; self.mix = None; self.place = None; self.slim = None; self.jobs = []; self.tools = {}; self.setWindowTitle(APP); self.setWindowIcon(logo()); self.setStyleSheet(sheet()); self.resize(1360, 860); self.trouble = False; self.setMinimumSize(1000, 440); self.build(); self.keys(); self.rt = QTimer(self, timeout=self.recover_save, interval=30000); self.rt.start(); self.use_settings()

    # ------------------------------------------------------------ building the window
    def button(self, ic, label, cmd, tip=""):
        b = QPushButton("  "+label, objectName="tool"); self.dye(lambda: (b.setIcon(icon(ic, self.px(20), *RAILC, on=RAILON)), b.setIconSize(QSize(self.px(20), self.px(20))), b.setFixedHeight(self.px(32)))); b.setFocusPolicy(Qt.NoFocus); b.setCursor(Qt.PointingHandCursor); t = label.replace("&&", "&"); b.setAccessibleName(t); b.setToolTip(t+(f" ({tip})" if tip and len(tip) < 9 else f". {tip}" if tip else ""))
        if cmd.startswith("t:"): b.setCheckable(True); self.tools.setdefault(cmd[2:], []).append(b)
        if cmd.startswith("v:"): b.setCheckable(True); self.tools.setdefault(cmd, []).append(b)
        if cmd.startswith("m:"): b.clicked.connect(lambda: self.menu_for(cmd[2:]).exec(b.mapToGlobal(QPoint(b.width()+6, 0))))
        else: b.clicked.connect(lambda: self.run(cmd))
        return b
    def dye(self, f): f(); self.dyed.append(f)
    def px(self, n): return round(n*self.u)
    def gap(self): g = self.cfg.get("bar_gap"); return 1 if g is None and self.u == 1 else 4 if g is None else g
    def fixed(self, w, wide=None, high=None): self.dye(lambda: (wide and w.setFixedWidth(self.px(wide)), high and w.setFixedHeight(self.px(high)))); return w
    def bar_scale(self):
        """How large the toolbars are: as chosen, or by the room there is. Never so large that the top bar runs out of space."""
        w = self.width(); s = self.cfg.get("bar_size") or (1 if w < 1700 else 1.15 if w < 2300 else 1.3 if w < 3000 else 1.5); return max(u for u in (1, 1.15, 1.3, 1.5) if u == 1 or u <= s and w >= 1300*u)
    def rescale(self):
        self.look_ = (self.u, self.gap()); keep = []
        for f in self.dyed:
            try: f(); keep.append(f)
            except RuntimeError: pass
        self.dyed = keep; self.setStyleSheet(sheet(self.u)); self.slim = None
    def rail_width(self, w):
        """Dragging the edge of the left toolbar. Narrow means icons only. None: back to the usual."""
        if w is None: self.cfg.pop("rail_w", None); self.cfg["slim"] = None
        else:
            self.cfg["slim"] = w < self.px(100)
            if not self.cfg["slim"]: self.cfg["rail_w"] = max(self.px(124), min(420, w))
        self.slim = None; self.fit_rail(); self.put_floats()
    def rail_menu(self, g):
        m = rounded(QMenu(self))
        for key, title, L in (("bar_size", "Toolbar size", [(None, "Fits the window"), (1, "Small"), (1.15, "Medium"), (1.3, "Large"), (1.5, "Extra large")]), ("bar_gap", "Space between tools", [(None, "Fits the size"), (1, "Close together"), (5, "Some space"), (10, "Spread out")])):
            q = rounded(m.addMenu(title))
            for v, t in L: a = q.addAction(t); a.setCheckable(True); a.setChecked(self.cfg.get(key) == v); a.triggered.connect(lambda _=0, k=key, v=v: (self.cfg.update({k: v}), self.save_cfg(), [w.fit_rail() for w in self.ALL]))
        m.addSeparator(); m.addAction("Show labels" if self.slim else "Hide labels").triggered.connect(self.flip_rail); m.exec(g)
    def recolor(self):
        """Put the chosen theme on everything that is already on the screen."""
        theme.use(self.cfg.get("theme")); keep = []
        for f in self.dyed:
            try: f(); keep.append(f)
            except RuntimeError: pass  # that button is gone
        self.dyed = keep; self.setStyleSheet(sheet(self.u)); tint_title(self); self.slim = None; self.fill_recent(); self.sync()
        if self.doc: self.fill_panel(); self.fill_marks(); self.tq.start(20)
        [QWidget.update(w) for w in self.findChildren(QWidget)]; self.view and self.view.viewport().update()
    def flat(self, ic, tip, f, ink="icon", size=20, check=False, accent="accent", on=None):
        b = QToolButton(); self.dye(lambda: (b.setIcon(icon(ic, self.px(size), ink, accent, on=on)), b.setIconSize(QSize(self.px(size), self.px(size))))); b.setToolTip(tip); b.setAccessibleName(tip); b.setFocusPolicy(Qt.NoFocus); b.setCheckable(check); b.clicked.connect(lambda: f()); return b
    def drop(self, b, k, right=False): m = self.menu_for(k); m.exec(b.mapToGlobal(QPoint(b.width()-m.sizeHint().width() if right else 0, b.height()+5)))
    def build(self):
        root = QWidget(); self.setCentralWidget(root); v = QVBoxLayout(root); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); white = lambda ic, tip, f: self.flat(ic, tip, f, "barink", accent="barink")
        # the top bar: file, tabs, and the few buttons that are always needed
        top = self.top = self.fixed(QWidget(objectName="top"), high=54); h = QHBoxLayout(top); h.setContentsMargins(12, 0, 0 if self.win else 12, 0); h.setSpacing(3); self.mark = QLabel(); self.dye(lambda: self.mark.setPixmap(logo().pixmap(QSize(self.px(30), self.px(30)), self.devicePixelRatioF()))); h.addWidget(self.mark); h.addSpacing(4); f = QToolButton(objectName="file"); f.setText("File"); self.dye(lambda: f.setIcon(icon("down", 16, "barink"))); f.setIconSize(QSize(16, 16)); f.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); f.setLayoutDirection(Qt.RightToLeft); f.clicked.connect(lambda: self.drop(f, "file")); h.addWidget(f); self.b_open = white("open", "Open (Ctrl+O)", lambda: self.run("open")); h.addWidget(self.b_open); h.addStretch(1); self.tabs = {}; self.modes = QWidget(); mh = QHBoxLayout(self.modes); mh.setContentsMargins(0, 0, 0, 0); mh.setSpacing(0); self.stack = QStackedWidget(); h.addWidget(self.modes)
        for name, items in TOOLS.items(): b = QToolButton(objectName="mode"); b.setText(name); b.setCheckable(True); b.setAutoExclusive(True); b.setFocusPolicy(Qt.NoFocus); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda _=0, n=name: self.show_tab(n)); self.fixed(b, high=54); mh.addWidget(b); self.tabs[name] = b; self.stack.addWidget(Rail(self, items))
        b = self.b_set = QToolButton(objectName="mode"); b.setText("Settings"); b.setFocusPolicy(Qt.NoFocus); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda: self.run("settings")); self.fixed(b, high=54); mh.addWidget(b)
        h.addStretch(1); self.b_undo, self.b_redo = white("undo", "Undo (Ctrl+Z)", lambda: self.run("undo")), white("redo", "Redo (Ctrl+Y)", lambda: self.run("redo")); self.b_find = white("find", "Find in this PDF (Ctrl+F)", lambda: self.show_find(self.finder.isHidden())); self.b_print = white("print", "Print (Ctrl+P)", lambda: self.run("print")); self.railb = {}; self.b_panel = white("panel", "Show or hide the left panel", lambda: self.show_panel(self.key(), True)); self.b_side = white("side", "Show or hide comments", lambda: self.show_panel("marks", True)); self.b_gear = white("gear", "Settings and colors", lambda: self.run("settings")); hb = white("help", "Help", lambda: self.drop(hb, "help", True))
        for b in (self.b_undo, self.b_redo, self.b_find, self.b_print, self.b_panel, self.b_side, self.b_gear, hb): h.addWidget(b)
        h.addSpacing(6); g = QHBoxLayout(); g.setSpacing(0); self.b_save = QPushButton("Save", objectName="save"); self.b_save.setToolTip("Save (Ctrl+S)"); self.b_save.setFocusPolicy(Qt.NoFocus); self.fixed(self.b_save, 72, 36); self.b_save.clicked.connect(lambda: self.run("save")); self.b_more = QToolButton(objectName="more"); self.dye(lambda: self.b_more.setIcon(icon("down", 18, "onsave"))); self.b_more.setIconSize(QSize(18, 18)); self.fixed(self.b_more, high=36); self.b_more.setToolTip("More ways to save"); self.b_more.setFocusPolicy(Qt.NoFocus); self.b_more.clicked.connect(lambda: self.drop(self.b_more, "save", True)); g.addWidget(self.b_save); g.addWidget(self.b_more); h.addLayout(g); v.addWidget(top)
        if self.win: h.addSpacing(10); [(self.fixed(b, high=53), h.addWidget(b, 0, Qt.AlignTop)) for b in (self.win.min, self.win.max, self.win.shut)]; self.win.add(top)
        # tools down the left, then the open files, panels and page
        mid = QHBoxLayout(); mid.setContentsMargins(0, 0, 0, 0); mid.setSpacing(0); v.addLayout(mid, 1); self.rail = QWidget(objectName="rail"); l = QVBoxLayout(self.rail); l.setContentsMargins(0, 0, 0, 6); l.setSpacing(0); l.addWidget(self.stack, 1); self.b_slim = QPushButton(objectName="tool"); self.dye(lambda: self.b_slim.setIconSize(QSize(self.px(20), self.px(20)))); self.fixed(self.b_slim, high=32); self.b_slim.setFocusPolicy(Qt.NoFocus); self.b_slim.clicked.connect(self.flip_rail); k = QHBoxLayout(); k.setContentsMargins(8, 4, 8, 0); k.addWidget(self.b_slim); l.addLayout(k); mid.addWidget(self.rail); col = QVBoxLayout(); col.setContentsMargins(0, 0, 0, 0); col.setSpacing(0); mid.addLayout(col, 1)
        self.news = QWidget(objectName="news"); h = QHBoxLayout(self.news); h.setContentsMargins(18, 7, 12, 7); h.setSpacing(8); self.newsl = QLabel(objectName="newsl"); self.newsl.setTextFormat(Qt.RichText); self.newsl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); h.addWidget(self.newsl, 1)
        for t, name, act in (("What's new", "newsb", lambda: self.show_new(True)), ("Update now", "newsgo", lambda: self.update_now()), ("Later", "newsb", lambda: self.update_later())): k = QPushButton(t, objectName=name); k.setFocusPolicy(Qt.NoFocus); k.setCursor(Qt.PointingHandCursor); k.clicked.connect(act); h.addWidget(k)
        root.layout().insertWidget(1, self.news); self.news.hide()
        self.docs = QWidget(objectName="docs"); h = QHBoxLayout(self.docs); h.setContentsMargins(6, 0, 8, 0); h.setSpacing(2); self.bar = Tabs(self); self.bar.moved.connect(self.slide_doc); self.bar.setExpanding(False); self.bar.setTabsClosable(False); self.bar.setMovable(False); self.bar.setElideMode(Qt.ElideMiddle); self.bar.setDrawBase(False); self.bar.setFocusPolicy(Qt.NoFocus); self.bar.setIconSize(QSize(17, 17)); self.bar.addTab("Start"); self.bar.setTabVisible(0, self is self.ALL[0]); self.dye(lambda: self.bar.setTabIcon(0, icon("house", 17))); self.bar.currentChanged.connect(self.show_doc); self.bar.tabCloseRequested.connect(self.close_doc); h.addWidget(self.bar); nb = self.flat("add", "New or open", lambda: self.drop(nb, "new"), size=17); h.addWidget(nb, 0, Qt.AlignVCenter); h.addStretch(1); col.addWidget(self.docs); self.win and self.win.add(self.docs)
        self.split = QSplitter(); self.split.setHandleWidth(5); col.addWidget(self.split, 1); self.panel = QWidget(objectName="panel"); self.panel.setAttribute(Qt.WA_StyledBackground); self.panel.setMinimumWidth(216); self.stage = QWidget(); sl = QVBoxLayout(self.stage); sl.setContentsMargins(0, 0, 0, 0); self.body = QStackedWidget(); sl.addWidget(self.body); self.side = QWidget(objectName="side"); self.side.setAttribute(Qt.WA_StyledBackground); self.side.setMinimumWidth(262); [self.split.addWidget(w) for w in (self.panel, self.stage, self.side)]; self.split.setStretchFactor(1, 1); self.split.setCollapsible(1, False); self.split.setSizes([self.cfg.get("w_panel", 232), 1000, self.cfg.get("w_side", 286)]); self.shutting = QTimer(self, singleShot=True, timeout=self.shut); self.split.splitterMoved.connect(self.dragged_side)
        self.build_panels(); self.build_start(); self.body.addWidget(self.start); self.build_floats(); self.stage.installEventFilter(self)
        self.toast = QLabel(root, objectName="toast"); self.toast.setWordWrap(True); self.toast.hide(); self.tt = QTimer(self, singleShot=True, timeout=self.toast.hide); self.setAcceptDrops(True); self.show_tab("Home"); self.look_ = (self.u, self.gap()); self.grip = Grip(self, self.rail); self.rail.setContextMenuPolicy(Qt.CustomContextMenu); self.rail.customContextMenuRequested.connect(lambda p: self.rail_menu(self.rail.mapToGlobal(p))); self.fit_rail()
    def key(self): return next(k for k, w in self.pi.items() if w is self.pstack.currentWidget())
    def flip_rail(self): self.cfg["slim"] = not self.slim; self.fit_rail()
    def fit_rail(self):
        """Labels show when there is room, and the choice made with the arrow wins."""
        if not self.isVisible(): self.regrow(False)
        elif self.look_ != (self.bar_scale(), self.gap()): self.gt.start(40)   # never in the middle of a resize: it takes a moment
        slim = self.cfg.get("slim", None); slim = self.width() < 1180 if slim is None else slim
        if slim != self.slim: self.slim = slim; self.rail.setFixedWidth(self.px(54) if slim else max(self.cfg.get("rail_w", 0), self.px(124)) if self.cfg.get("rail_w") else self.px(158)); [self.stack.widget(i).wide(not slim) for i in range(self.stack.count())]; self.b_slim.setText("" if slim else "  Hide labels"); self.b_slim.setToolTip("Show labels" if slim else "Hide labels"); self.b_slim.setIcon(icon("wider" if slim else "narrower", self.px(20), "dim", "dim"))
        room = (self.width()-(148 if self.win else 0))/self.u; tight = room < 1240; self.mark.setVisible(not tight); self.b_open.setVisible(not tight); small = room < 1130; self.b_print.setVisible(bool(self.doc) and not small); self.b_gear.setVisible(not self.doc); [b.setVisible(room >= 950) for b in (self.b_undo, self.b_redo, self.b_panel, self.b_side)]; self.b_set.setVisible(room >= 1040); fm = QFontMetrics(face(self.px(15), QFont.Medium)); [b.setFixedWidth(fm.horizontalAdvance(b.text())+self.px(14 if small else 20 if tight else 28)) for b in (*self.tabs.values(), self.b_set)]
    def regrow(self, fit=True):
        if Window.moving: return
        self.u = self.bar_scale()
        if self.look_ != (self.u, self.gap()): self.rescale(); fit and (self.fit_rail(), self.put_floats())
    def held(self, on):
        """The mouse holds a window to move or resize it. Slow work waits until it lets go, so the window keeps up with the mouse."""
        Window.moving = on
        if not on:
            for w in list(Window.ALL): w.gt.start(40); w.tq.start(60); w.view and w.view.timer.start(0)
    def resizeEvent(self, e): super().resizeEvent(e); hasattr(self, "toast") and self.fit_rail()
    def showEvent(self, e): super().showEvent(e); self.win and self.win.changed(); tint_title(self)
    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow(): self.seen = time.monotonic()
        if e.type() == QEvent.WindowStateChange and self.win: self.win.changed()
    def nativeEvent(self, kind, message):
        if self.win and WIN and getattr(self, "toast", None) is not None:
            try: a = self.win.native(message)
            except Exception as e: a = None; self.trouble or self.log(e); self.trouble = True   # one bad message must not take the moving away
            if a: return a
        return False, 0
    def build_floats(self):
        """Bars that float over the page: tool options on top, find on the right, page and zoom at the bottom."""
        bit = lambda: (lambda f: (f.setFixedSize(1, 22), f)[1])(QFrame(objectName="bit"))
        self.build_opts(); self.finder = Float(self.stage, "finder"); h = self.finder.row; self.find = QLineEdit(); self.find.setPlaceholderText("Find in this PDF"); self.find.returnPressed.connect(self.do_find); h.addWidget(self.find); self.found = QLabel(objectName="dim"); h.addWidget(self.found); [h.addWidget(self.flat(ic, tip, lambda k=k: self.step_hit(k))) for ic, tip, k in (("left", "Previous match (Shift+F3)", -1), ("right", "Next match (F3)", 1))]; h.addWidget(self.flat("close", "Close", lambda: self.show_find(False))); self.finder.hide(); self.find.installEventFilter(self)
        self.foot = Float(self.stage, "zoom"); h = self.foot.row; go = lambda f: (lambda: self.view and self.view.go(f())); step = lambda: 2 if "two" in self.view.mode else 1; h.addWidget(self.flat("first", "First page", go(lambda: 0))); h.addWidget(self.flat("left", "Previous page", go(lambda: self.view.cur-step()))); self.pno = QLineEdit(); self.fixed(self.pno, 46); self.pno.setAlignment(Qt.AlignCenter); self.pno.setToolTip("Type a page number, or a sheet number such as M-101"); self.pno.returnPressed.connect(self.go_typed); h.addWidget(self.pno); self.pof = QLabel(); h.addWidget(self.pof); h.addWidget(self.flat("right", "Next page", go(lambda: self.view.cur+step()))); h.addWidget(self.flat("last", "Last page", go(lambda: 9**9))); h.addWidget(bit())
        h.addWidget(self.flat("minus", "Zoom out (Ctrl+-)", lambda: self.view and self.view.set_zoom(self.view.z/1.2))); self.zl = QToolButton(); self.zl.setMinimumWidth(54); self.zl.setToolTip("Choose a zoom"); self.zl.clicked.connect(self.zoom_menu); h.addWidget(self.zl); h.addWidget(self.flat("add", "Zoom in (Ctrl++)", lambda: self.view and self.view.set_zoom(self.view.z*1.2)))
        for t, tip, c in (("Width", "Fit width (Ctrl+2)", "fit:width"), ("Page", "Fit page (Ctrl+0)", "fit:page")): b = QToolButton(); b.setText(t); b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0, c=c: self.run(c)); h.addWidget(b)
        self.b_view = self.flat("scroll", "Page layout", lambda: self.menu_for("view").exec(self.b_view.mapToGlobal(QPoint(0, -self.menu_for("view").sizeHint().height()-8)))); h.addWidget(self.b_view); self.b_back = QToolButton(); self.b_back.setText("Back"); self.b_back.setToolTip("Go back to where you clicked the link (Alt+Left)"); self.b_back.setFocusPolicy(Qt.NoFocus); self.b_back.clicked.connect(self.c_goback); self.b_back.hide(); h.addWidget(self.b_back); self.bit = bit(); h.addWidget(self.bit); self.pinfo = QLabel(objectName="dim"); h.addWidget(self.pinfo)
        self.jobbar = Float(self.stage, "opts"); h = self.jobbar.row; h.setSpacing(10); self.status = QLabel(); h.addWidget(self.status); self.prog = QProgressBar(); self.prog.setFixedSize(170, 8); self.prog.setTextVisible(False); h.addWidget(self.prog); self.stopb = QToolButton(); self.stopb.setText("Stop"); self.stopb.clicked.connect(self.stop_job); h.addWidget(self.stopb); self.cmp = Float(self.stage, "zoom"); h = self.cmp.row; self.cmp_b = [self.flat("left", "Previous change (Shift+F8)", self.c_prevchange), self.flat("right", "Next change (F8)", self.c_nextchange)]; self.cmp_t = QLabel(alignment=Qt.AlignCenter); self.cmp_t.setMinimumWidth(118); h.addWidget(self.cmp_b[0]); h.addWidget(self.cmp_t); h.addWidget(self.cmp_b[1]); h.addWidget(bit()); self.cmp_v = {}
        for k, t, tip in zip(compare.VIEWS, ("Both", "Older", "Newer"), ("Red was removed, blue was added, black is the same", "Only the older version, in its own colors", "Only the newer version, in its own colors")): b = QToolButton(); b.setText(t); b.setToolTip(tip); b.setCheckable(True); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0, k=k: self.show_version(k)); h.addWidget(b); self.cmp_v[k] = b
        self.cmp.hide(); self.jobbar.hide(); self.foot.hide(); self.opts.hide(); self.opts2.hide()
    def working(self, text): self.status.setText(text); self.prog.setMaximum(0); self.stopb.setVisible(bool(self.jobs)); self.jobbar.show(); self.put_floats()
    def put_floats(self):
        w, h = self.stage.width(), self.stage.height(); shown = [f for f in (self.opts, self.opts2, self.finder, self.foot, self.cmp, self.jobbar) if not f.isHidden()]
        for t in (*getattr(self, "says", ()), ""):   # as much about the page as there is room for
            self.pinfo.setText(t); self.pinfo.setVisible(bool(t)); self.bit.setVisible(bool(t)); self.foot.row.invalidate()
            if self.foot.row.sizeHint().width() <= w-12: break
        for b in (self.cust, self.fillc, self.o["size"][0], self.o["op"][0], self.fillb, *self.cols[:2:-1]):  # a narrow window drops the least needed options
            if self.opts not in shown or self.opts.row.sizeHint().width() <= w+16: break
            b.hide(); self.opts.row.invalidate()
        for style in (Qt.ToolButtonTextBesideIcon, Qt.ToolButtonIconOnly):  # and these keep only their icons
            [b.setToolButtonStyle(style) for b in self.obs.values()]; self.opts2.row.invalidate()
            if self.opts2.row.sizeHint().width() <= w: break
        for f in shown: f.row.activate(); f.adjustSize(); f.raise_()
        ow, fw = self.opts.width() if self.opts in shown else 0, self.finder.width() if self.finder in shown else 0; self.opts.move((w-ow)//2, 0); self.opts2.move(max(-8, (w-self.opts2.width())//2), max(47, self.opts.height()-21) if ow else 0); clash = ow and (w+ow)//2 > w-fw; self.finder.move(w-fw-10, max(50, self.opts.height()-18) if clash else 0); self.foot.move((w-self.foot.width())//2, h-self.foot.height()-4); self.cmp.move((w-self.cmp.width())//2, h-self.cmp.height()-56); self.jobbar.move((w-self.jobbar.width())//2, h-self.jobbar.height()-(108 if self.cmp in shown else 56 if self.foot in shown else 6))
    def show_find(self, on):
        if on and not self.doc: self.say("Open a PDF first."); return
        self.finder.setVisible(on); self.put_floats()
        if on: self.find.setFocus(); self.find.selectAll()
        elif self.view: self.view.hits = []; self.view.found = ""; self.found.setText(""); self.view.viewport().update(); self.view.setFocus()
    def build_opts(self):
        self.opts = Float(self.stage, "opts"); self.opts2 = Float(self.stage, "opts"); h = self.opts.row; self.hint = QLabel(objectName="hint"); self.o = {}; self.cols = []
        for c in COLORS: b = Swatch(c); b.setObjectName("dot"); b.clicked.disconnect(); b.setCheckable(True); b.setToolTip("Use this color"); b.clicked.connect(lambda _=0, c=c: self.set_opt("color", c)); h.addWidget(b); self.cols.append(b)
        self.cust = QToolButton(); self.cust.setText("More"); self.cust.setToolTip("Any color"); self.cust.clicked.connect(self.any_color); h.addWidget(self.cust)
        def box(key, label, lo, hi, suf=""): w = QWidget(); l = QHBoxLayout(w); l.setContentsMargins(8, 0, 2, 0); l.setSpacing(6); l.addWidget(QLabel(label)); s = Points() if key == "width" else QSpinBox(); key != "width" and (s.setRange(lo, hi), s.setSuffix(suf)); s.setFocusPolicy(Qt.ClickFocus); self.fixed(s, 82 if suf else 66); s.valueChanged.connect(lambda v: self.set_opt(key, v)); l.addWidget(s); h.addWidget(w); self.o[key] = (w, s)
        box("width", "Line", 1, 40, " pt"); box("size", "Text size", 1, 300); box("op", "Opacity", 5, 100, " %"); self.dash = QComboBox(); [self.dash.addItem(t, k) for t, k in (("Solid", None), ("Dashed", "dash"), ("Long dashes", "long"), ("Dotted", "dot"), ("Center line", "center"), ("Phantom line", "phantom"))]; self.dimb = QComboBox(); [self.dimb.addItem(t, k) for t, k in (("Size above", "above"), ("Size below", "below"), ("Size on line", "on"), ("No size", "off"))]
        for b, k, tip in ((self.dash, "dash", "Line style"), (self.dimb, "dim", "Where the size is written")): b.setFocusPolicy(Qt.NoFocus); b.setToolTip(tip); self.fixed(b, 138); b.activated.connect(lambda _, b=b, k=k: self.set_opt(k, b.currentData())); self.opts2.row.addWidget(b); self.opts2.row.addSpacing(6)
        self.wideb = QWidget(); l = QHBoxLayout(self.wideb); l.setContentsMargins(8, 0, 2, 0); l.setSpacing(6); l.addWidget(QLabel("Width")); self.wide = QLineEdit(self.cfg.get("duct", '24"')); self.wide.setFixedWidth(64); self.wide.editingFinished.connect(self.set_duct); l.addWidget(self.wide); self.opts2.row.addWidget(self.wideb)
        self.fontb = FontBox(); self.fontb.picked.connect(lambda t: self.set_opt("font", None if t == fonts.PLAIN and not self.on_page() else t)); self.opts2.row.addWidget(self.fontb); self.looks = {}
        for key, t, tip in (("bold", "B", "Bold"), ("ital", "I", "Italic")): b = QToolButton(objectName="look"); b.setText(t); b.setToolTip(tip); b.setCheckable(True); b.setFixedSize(32, 32); b.setFocusPolicy(Qt.NoFocus); f = face(16, QFont.Bold if key == "bold" else QFont.Medium); f.setItalic(key == "ital"); b.setFont(f); b.setStyleSheet("font-weight:700;font-size:16px" if key == "bold" else "font-style:italic;font-size:16px"); b.clicked.connect(lambda v, key=key: self.set_opt(key, v)); self.opts2.row.addWidget(b); self.looks[key] = b
        self.fillb = QCheckBox("Fill"); self.fillb.setFocusPolicy(Qt.NoFocus); self.fillb.clicked.connect(lambda v: self.set_opt("fill", v)); h.addSpacing(6); h.addWidget(self.fillb); self.fillc = Swatch("#e0232e"); self.fillc.setObjectName("dot"); self.fillc.setToolTip("Fill color"); self.fillc.setFocusPolicy(Qt.NoFocus); self.fillc.changed.connect(lambda c: self.set_opt("fill", c)); h.addWidget(self.fillc); self.stay = QCheckBox("Keep tool on"); self.stay.setToolTip("Stay on this tool after each markup"); self.stay.setChecked(self.cfg["stay"]); self.stay.setFocusPolicy(Qt.NoFocus); self.stay.clicked.connect(lambda v: self.cfg.update(stay=v)); h.addWidget(self.stay)
        self.snapb, self.gridb = QCheckBox("Snap"), QCheckBox("Grid")
        for b, k, tip, d in ((self.snapb, "snap", "Lock onto corners and lines, and keep sizes even. Hold Alt to skip it.", True), (self.gridb, "grid", "Show a grid drawn to scale", False)): b.setToolTip(tip); b.setChecked(self.cfg.get(k, d)); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda v, k=k: (self.cfg.update({k: v}), self.view and self.view.viewport().update())); self.opts2.row.addWidget(b)
        self.allb = self.flat("side", "All drawing options", self.open_draw); h.addWidget(self.allb)
        def act(text, tip, f, ic): b = QToolButton(); b.setText(text); self.dye(lambda: b.setIcon(icon(ic, 18))); b.setIconSize(QSize(18, 18)); b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0: f()); self.opts2.row.addWidget(b); return b
        self.wcall = act("Add callout", "A text box with an arrow to this cloud", lambda: self.on_cloud("add_callout"), "callout"); self.wref = act("Add note number", "A numbered hexagon, explained in the notes box", lambda: self.on_cloud("add_ref"), "ref"); self.wnote = act("Write note", "Type the explanation in the notes box", self.go_note, "notes"); self.wscale = act("Change scale", "Pick another scale, or measure a known distance", lambda: (lambda a: a and self.a_rescale((self.view.sel_page, a[0])))(self.picked_marks()), "scale"); self.wedit = act("Edit words", "Change the words in this box. Clicking the picked box again does the same.", lambda: (lambda a: a and self.view.edit_mark(self.view.sel_page, copy.deepcopy(a[0]), False))(self.picked_marks()), "edit")
        ob = lambda f: (lambda: self.view and self.view.ob and f()); self.obs = {"swap": act("Replace picture", "Put another picture in the same place", ob(self.swap_picture), "replace"), "copy": act("Duplicate", "Make a copy next to it", ob(lambda: self.view.move_things((1, 0, 0, 1, 14, 14), "Duplicate", copy=True)), "copy"), "front": act("To front", "Put it in front of everything else", ob(lambda: self.view.move_things((1, 0, 0, 1, 0, 0), "Bring to front", order=1)), "front"), "back": act("To back", "Put it behind everything else", ob(lambda: self.view.move_things((1, 0, 0, 1, 0, 0), "Send to back", order=-1)), "behind"), "gone": act("Delete", "Take it off the page (Delete)", ob(lambda: self.view.delete_picked()), "trash")}
        self.opts2.row.addWidget(self.hint); self.opts2.hide()
    def head(self, title, *acts):
        w = QWidget(objectName="pbar"); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 6, 0); h.setSpacing(0); l = QLabel(title, objectName="title"); h.addWidget(l, 1)
        for ic, tip, f in acts: h.addWidget(self.flat(ic, tip, f, "icon", 18, accent="icon"))
        return w
    def build_panels(self):
        self.pi = {}; o = QVBoxLayout(self.panel); o.setContentsMargins(0, 0, 1, 0); o.setSpacing(0); keys = QWidget(objectName="keys"); kh = QHBoxLayout(keys); kh.setContentsMargins(4, 0, 4, 0); kh.setSpacing(0); self.pstack = QStackedWidget(); o.addWidget(keys); o.addWidget(self.pstack, 1); so = QVBoxLayout(self.side); so.setContentsMargins(1, 0, 0, 0); so.setSpacing(0)
        for key, ic, tip in (("pages", "pages", "Pages"), ("toc", "bookmark", "Bookmarks"), ("search", "find", "Search results"), ("fields", "fields", "Form fields"), ("sigs", "cert", "Signatures"), ("files", "attach", "Attached files"), ("layers", "layers", "Layers"), ("symbols", "symbols", "Symbols")): b = self.flat(ic, tip, lambda k=key: self.show_panel(k), "dim", 19, True, "dim", ("accent", "accent")); b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); kh.addWidget(b, 1); self.railb[key] = b
        kh.addWidget(self.flat("close", "Hide this panel", lambda: self.show_panel(self.key(), True), "dim", 15, accent="dim")); self.sidehead = QWidget(objectName="sidehead"); sh = QHBoxLayout(self.sidehead); sh.setContentsMargins(10, 0, 6, 0); sh.setSpacing(4); self.st = {}
        for key, t in (("draw", "Drawing"), ("marks", "Comments")): b = QPushButton(t); b.setCheckable(True); b.setAutoExclusive(True); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=0, k=key: (setattr(self, "side_pick", k), self.fit_side())); sh.addWidget(b); self.st[key] = b
        sh.addStretch(1); sh.addWidget(self.flat("close", "Hide the drawing options", lambda: (self.cfg.update(drawside=False), self.fit_side()), "dim", 16, accent="dim")); so.addWidget(self.sidehead); self.sstack = QStackedWidget(); so.addWidget(self.sstack, 1); self.draw = DrawPanel(self)
        def page(key, title, w, *acts, extra=None):
            p = QWidget(); v = QVBoxLayout(p); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); v.addWidget(self.head(title, *acts)); extra and v.addWidget(extra); v.addWidget(w, 1)
            if key == "marks": self.mpage = p; self.sstack.addWidget(p); self.sstack.addWidget(self.draw)
            else: self.pi[key] = p; self.pstack.addWidget(p)
        b = QPixmap(304, 304); b.fill(Qt.transparent); b.setDevicePixelRatio(2); self.blank = QIcon(b)
        self.thumbs = Thumbs(); t = self.thumbs; self.thumb_glide = Glide(t); self.thumb_area = t.viewport(); t.dropped.connect(self.drop_thumbs); t.itemClicked.connect(lambda i: self.view and self.view.go(i.data(Qt.UserRole))); t.verticalScrollBar().valueChanged.connect(lambda: self.tq.start(20)); t.setContextMenuPolicy(Qt.CustomContextMenu); t.customContextMenuRequested.connect(lambda p: self.menu_for("pages").exec(t.mapToGlobal(p))); self.tq = QTimer(self, singleShot=True, timeout=self.draw_thumbs); self.gt = QTimer(self, singleShot=True, timeout=self.regrow); t.viewport().installEventFilter(self); page("pages", "Pages", t, ("insert", "Add pages", lambda: self.menu_for("insert").exec(self.cursor().pos())), ("rotR", "Rotate right", lambda: self.run("rotR")), ("trash", "Delete pages", lambda: self.run("delpages")))
        self.toc = QTreeWidget(); self.toc.setHeaderHidden(True); self.toc.itemClicked.connect(lambda i: self.view and i.data(0, Qt.UserRole)[1] > 0 and self.view.go(i.data(0, Qt.UserRole)[1]-1, 0)); self.toc.setContextMenuPolicy(Qt.CustomContextMenu); self.toc.customContextMenuRequested.connect(self.toc_menu); page("toc", "Bookmarks", self.toc, ("add", "Add a bookmark here", lambda: self.run("addmark")), ("edit", "Rename", lambda: self.toc_edit("name")), ("trash", "Delete bookmark", lambda: self.toc_edit("del")))
        self.mlist = QListWidget(); self.mlist.setWordWrap(True); self.mlist.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.mlist.itemClicked.connect(self.to_mark); self.mlist.itemDoubleClicked.connect(lambda i: self.comment(*self.mark_of(i))); self.mfilter = QLineEdit(); self.mfilter.setPlaceholderText("Filter comments"); self.mfilter.textChanged.connect(lambda: self.fill_marks()); fb = QWidget(); fl = QHBoxLayout(fb); fl.setContentsMargins(12, 0, 12, 8); fl.addWidget(self.mfilter); self.mcards = Cards(self.mlist, True); self.mcards.trash.connect(self.drop_mark); self.mlist.setItemDelegate(self.mcards); self.mlist.setResizeMode(QListView.Adjust); self.mlist.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel); self.mt = QTimer(self, singleShot=True, timeout=self.fill_marks); page("marks", "Comments", self.mlist, ("sheet", "Export list to a spreadsheet", lambda: self.run("csv")), ("close", "Hide comments", lambda: self.show_panel("marks", True)), extra=fb)
        self.slist = QListWidget(); self.slist.setWordWrap(True); self.slist.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.slist.itemClicked.connect(lambda i: self.show_hit(i.data(Qt.UserRole))); page("search", "Search results", self.slist)
        self.flist = QListWidget(); self.flist.itemClicked.connect(lambda i: (lambda d: self.view.show_box(d[0], d[1]))(i.data(Qt.UserRole))); page("fields", "Form fields", self.flist); self.glist = QListWidget(); self.glist.setWordWrap(True); self.glist.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.glist.setCursor(Qt.PointingHandCursor); self.glist.itemClicked.connect(self.show_sig); page("sigs", "Signatures", self.glist, ("authority", "Trusted authorities", lambda: self.run("trusted")), ("check", "Check signatures", lambda: self.run("checksign")))
        self.alist = QListWidget(); self.alist.itemDoubleClicked.connect(lambda i: self.save_attachment(i.text())); page("files", "Attached files", self.alist, ("add", "Attach a file", lambda: self.run("attach")), ("save", "Save a copy", lambda: self.alist.currentItem() and self.save_attachment(self.alist.currentItem().text())), ("trash", "Remove", self.del_attachment)); self.lpan = LayerPanel(self); page("layers", "Layers", self.lpan, ("add", "Add a layer", lambda: self.name_layer())); self.span = SymbolPanel(self); page("symbols", "Symbols", self.span, ("add", "Save the picked drawings as a symbol", self.own_symbol)); self.dye(self.span.fill)
    def build_start(self):
        self.start = QScrollArea(objectName="start"); self.start.setWidgetResizable(True); self.start.setFrameShape(QFrame.NoFrame); box = QWidget(objectName="startin"); self.start.setWidget(box); oh = QHBoxLayout(box); oh.setContentsMargins(36, 0, 36, 0); oh.addStretch(1); inner = QWidget(objectName="startin"); inner.setMaximumWidth(1060); oh.addWidget(inner, 30); oh.addStretch(1); o = QVBoxLayout(inner); o.setContentsMargins(0, 44, 0, 28); o.setSpacing(16)
        l = QLabel(); self.dye(lambda: l.setPixmap(on_paper(os.path.join(ROOT, "logo.png")))); o.addWidget(l); o.addSpacing(6); o.addWidget(QLabel("What would you like to work on?", objectName="hello")); b = QLabel("Open a PDF to mark it up, fill it in, sign it or change it. You can also drop a file anywhere in this window.", objectName="sub"); b.setWordWrap(True); o.addWidget(b); o.addSpacing(8); g = QGridLayout(); g.setSpacing(14); o.addLayout(g)
        for n, (ic, name, sub, c) in enumerate((("open", "Open a PDF", "Pick a file on this PC", "open"), ("new", "New blank PDF", "Letter, 11 × 17, 24 × 36 or any size", "new"), ("frompdf", "Make a PDF from files", "Pictures, Word, Excel or PowerPoint", "fromfiles"), ("merge", "Combine files", "Join several files into one PDF", "combine"), ("compare", "Compare two versions", "See what changed on a drawing", "compare"), ("length", "Try the sample drawing", "A plan and a form to practice on", "sample"))):
            b = QPushButton(objectName="card"); b.setMinimumHeight(88); b.setCursor(Qt.PointingHandCursor); b.setAccessibleName(name); h = QHBoxLayout(b); h.setContentsMargins(18, 14, 16, 14); h.setSpacing(15); q = QLabel(objectName="badge"); q.setFixedSize(48, 48); q.setAlignment(Qt.AlignCenter); self.dye(lambda q=q, ic=ic: q.setPixmap(icon(ic, 26).pixmap(QSize(26, 26), max(2, self.devicePixelRatioF())))); h.addWidget(q); t = QVBoxLayout(); t.setSpacing(1); t.addStretch(); t.addWidget(QLabel(name, objectName="ct")); x = QLabel(sub, objectName="cs"); x.setWordWrap(True); t.addWidget(x); t.addStretch(); h.addLayout(t, 1); [k.setAttribute(Qt.WA_TransparentForMouseEvents) for k in b.findChildren(QLabel)]; b.clicked.connect(lambda _=0, c=c: self.run(c)); g.addWidget(b, n//3, n%3)
        [g.setColumnStretch(i, 1) for i in range(3)]; o.addSpacing(12); o.addWidget(QLabel("Recent files", objectName="h2")); self.recent = QListWidget(objectName="recent"); self.recent.setItemDelegate(Cards(self.recent)); self.recent.setMinimumHeight(170); self.recent.setCursor(Qt.PointingHandCursor); self.recent.itemClicked.connect(lambda i: i.data(Qt.UserRole) and self.open_path(i.data(Qt.UserRole))); o.addWidget(self.recent, 1)

    # ------------------------------------------------------------ small helpers
    @property
    def doc(self): w = self.body.currentWidget(); return w if isinstance(w, Doc) else None
    @property
    def view(self): return self.doc.view if self.doc else None
    @property
    def pdf(self): return self.doc.pdf if self.doc else None
    def save_cfg(self):
        try: write_file(os.path.join(self.home, "settings.json"), json.dumps(self.cfg, indent=1).encode())
        except OSError: pass
    def author(self): return self.cfg["name"] or os.environ.get("USERNAME") or os.environ.get("USER") or "Me"
    def style(self, t): t = SAME.get(t, t); return {**STYLE0, **STYLES.get(t, {}), **self.cfg["styles"].get(t, {})}
    def keep_tool(self): return self.cfg["stay"]
    def say(self, text, ms=5200):
        self.toast.setText(text); self.toast.setMaximumWidth(max(300, self.width()-300)); self.toast.setMinimumWidth(min(620, 60+self.toast.fontMetrics().horizontalAdvance(text))); self.toast.adjustSize(); r = self.centralWidget().rect(); self.toast.move((r.width()-self.toast.width())//2, r.height()-self.toast.height()-(124 if self.cmp.isVisible() else 72)); self.toast.show(); self.toast.raise_(); self.tt.start(ms)
    def tip(self, key, text):
        """Something worth knowing, said the first few times only."""
        T = self.cfg.setdefault("tips", {}); T[key] = T.get(key, 0)+1
        if T[key] <= 4: self.say(text, 9000)
    def busy(self, f, *a):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try: return f(*a)
        finally: QApplication.restoreOverrideCursor()
    def run(self, c):
        need = c.split(":")[0] not in ("open", "new", "fromfiles", "fromclip", "combine", "many", "sample", "keys", "settings", "about", "full", "compare", "formsheet", "trusted", "update", "news", "quit")
        if need and not self.doc: self.say("Open a PDF first."); return
        if self.view: self.view.finish_edit(); self.view.close_field()
        try:
            if c.startswith("t:"): self.view.set_tool(c[2:]); self.sync()
            elif c.startswith("v:"): self.view.set_mode(c[2:]); self.sync()
            elif c.startswith("fit:"): self.view.set_fit(c[4:])
            elif c.startswith("to:"): self.convert(c[3:])
            else: getattr(self, "c_"+c)()
        except Locked: self.say("That file has a password. Open it and remove the password first.")
        except PermissionError: self.say("Windows did not allow that file to be written. It may be open in another program.")
        except Exception as e:
            self.log(e); self.say("That did not work: "+(str(e) or type(e).__name__)[:200])
    def log(self, e):
        import traceback
        try:
            with open(os.path.join(self.home, "errors.log"), "a", encoding="utf-8") as f: f.write(f"\n{datetime.datetime.now():%Y-%m-%d %H:%M}\n"+"".join(traceback.format_exception(e))[-3000:])
        except OSError: pass
    def keys(self):
        for k, c in {"Ctrl+O": "open", "Ctrl+S": "save", "Ctrl+Shift+S": "saveas", "Ctrl+P": "print", "Ctrl+N": "new", "Ctrl+Z": "undo", "Ctrl+Y": "redo", "Ctrl+Shift+Z": "redo", "Ctrl+W": "close", "Ctrl+H": "replace", "Ctrl+B": "addmark", "Ctrl+0": "fit:page", "Ctrl+2": "fit:width", "Ctrl+1": "actual", "F11": "full", "Ctrl+C": "copy", "Ctrl+X": "cut", "Ctrl+V": "paste", "Ctrl+A": "all", "Ctrl+D": "props", "F7": "spelling", "Alt+Left": "goback", "F8": "nextchange", "Shift+F8": "prevchange"}.items(): QShortcut(QKeySequence(k), self, activated=lambda c=c: self.shortcut(c))
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.show_find(True)); QShortcut(QKeySequence("Ctrl+Shift+N"), self, activated=lambda: self.run("insblank")); QShortcut(QKeySequence("F3"), self, activated=lambda: self.step_hit(1)); QShortcut(QKeySequence("Shift+F3"), self, activated=lambda: self.step_hit(-1)); QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: self.view and self.view.set_zoom(self.view.z*1.2)); QShortcut(QKeySequence("Ctrl++"), self, activated=lambda: self.view and self.view.set_zoom(self.view.z*1.2)); QShortcut(QKeySequence("Ctrl+-"), self, activated=lambda: self.view and self.view.set_zoom(self.view.z/1.2)); QApplication.instance().installEventFilter(self)
    def shortcut(self, c):
        w = QApplication.focusWidget()
        if isinstance(w, QLineEdit) or hasattr(w, "toPlainText"):
            f = {"copy": "copy", "cut": "cut", "paste": "paste", "all": "selectAll", "undo": "undo", "redo": "redo"}.get(c)
            if f: getattr(w, f)(); return
        self.run(c)
    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.KeyPress and self.view and o is self.view and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier) and not self.view.pts and not self.view.cp:
            k = e.text().upper()
            if k == "R" and self.view.tool == "symbol": self.turn_symbol(); self.view.viewport().update(); return True
            if k in KEYS: self.run("t:"+KEYS[k]); return True
            if k == "S": self.menu_for("stamp").exec(self.cursor().pos()); return True
            if k == "G": self.menu_for("sign").exec(self.cursor().pos()); return True
        if t == QEvent.Show and self is self.ALL[0] and o.isWidgetType() and isinstance(o, QDialog) and not e.spontaneous(): fit.popup(o)
        if t == QEvent.Show and WIN and o.isWidgetType() and isinstance(o, QDialog): tint_title(o, "card", "ink")
        if t == QEvent.FileOpen: self.open_path(e.file()); return True
        if o is getattr(self, "thumb_area", None) and t in (QEvent.Resize, QEvent.Show):
            self.fit_thumbs()
            self.tq.start(20)
        if hasattr(self, "jobbar") and o is self.stage and t in (QEvent.Resize, QEvent.Show): self.sync_opts() if self.doc else self.put_floats()
        if hasattr(self, "find") and o is self.find and t == QEvent.KeyPress and e.key() == Qt.Key_Escape: self.show_find(False); return True
        return False
    def show_tab(self, n):
        self.tabs[n].setChecked(True); self.stack.setCurrentIndex(list(TOOLS).index(n))
        if n == "Pages" and self.doc: self.show_panel("pages")
    def show_panel(self, k, toggle=False):
        """Comments sit on the right. Everything else shares the panel on the left."""
        if k == "marks":
            on = not (toggle and self.side.isVisible()); drew = self.side.isVisible() and self.sstack.currentWidget() is self.draw; self.cfg["side"] = on; toggle and (on or drew) and self.cfg.update(drawside=on); self.side_pick = "" if toggle else "marks"; self.fit_side(); on and self.fill_marks()
        elif toggle and self.panel.isVisible(): self.cfg["panel"] = ""; self.panel.hide()
        else: self.pstack.setCurrentWidget(self.pi[k]); self.cfg["panel"] = k; self.panel.setVisible(bool(self.doc)); self.open_up(); self.fill_panel()
        [b.setChecked(self.pstack.currentWidget() is self.pi[q]) for q, b in self.railb.items()]
    def fit_side(self):
        """What is on the right: drawing options while drawing or with a drawing picked, otherwise comments, or nothing."""
        d = bool(self.doc); was = self.side.isVisible() and self.sstack.currentWidget() is self.draw; can = d and self.drawing and self.cfg.get("drawside", True); side = bool(self.cfg.get("side", self.width() >= 1280)); tool = bool(self.view and not self.view.sel)
        want = d and (side or can and (tool and self.width() >= 1240 or was))   # picking a drawing never moves the page under the mouse
        if want != self.side.isVisible() and QApplication.mouseButtons() != Qt.NoButton: QTimer.singleShot(60, self.fit_side); return
        draw = can and self.side_pick != "marks"; self.sidehead.setVisible(can); self.sstack.setCurrentWidget(self.draw if draw else self.mpage); self.st["draw" if draw else "marks"].setChecked(True); self.side.setVisible(want); want and self.open_up()
    def open_draw(self): self.cfg["drawside"] = True; self.side_pick = ""; self.drawing and not self.side.isVisible() and self.side.show(); self.sstack.setCurrentWidget(self.draw); self.fit_side()
    def dragged_side(self, pos, i):
        """Keep the widths. A panel dragged shut is hidden, and its button brings it back at its old width."""
        self.shutting.start(60)
    def shut(self):
        if QApplication.mouseButtons() != Qt.NoButton: self.shutting.start(60); return
        s = self.split.sizes(); s[0] and self.panel.isVisible() and self.cfg.update(w_panel=s[0]); s[2] and self.side.isVisible() and self.cfg.update(w_side=s[2]); self.save_cfg()
        if self.panel.isVisible() and not s[0]: self.show_panel(self.key(), True)
        if self.side.isVisible() and not s[2]: self.show_panel("marks", True)
    def open_up(self):
        s = self.split.sizes(); a = self.panel.isVisible() and not s[0]; b = self.side.isVisible() and not s[2]
        if (a or b) and QApplication.mouseButtons() == Qt.NoButton: w = self.cfg.get("w_panel", 232) if a else s[0]; e = self.cfg.get("w_side", 286) if b else s[2]; self.split.setSizes([w, max(200, sum(s)-w-e), e])
    def sync(self):
        """Match buttons, labels and panels to the open file."""
        d, v, p = self.doc, self.view, self.pdf; self.rail.setVisible(bool(d)); self.modes.setVisible(bool(d)); self.docs.setVisible(self.bar.count() > 1); self.foot.setVisible(bool(d)); self.jobbar.setVisible(bool(self.jobs)); self.jobs and self.status.setText(self.job_text())
        for b in (self.b_find, self.b_panel, self.b_side, self.b_more, self.b_undo, self.b_redo, self.b_print, self.b_save): b.setVisible(bool(d))
        if not d: self.panel.hide(); self.side.hide(); self.opts.hide(); self.opts2.hide(); self.finder.hide(); self.fill_recent()
        for t, bs in self.tools.items():
            for b in bs: b.setChecked(bool(v) and (v.mode == t[2:] if t.startswith("v:") else v.tool == t))
        self.b_save.setEnabled(bool(d)); self.b_print.setEnabled(bool(d)); self.b_undo.setEnabled(bool(p and p.past)); self.b_redo.setEnabled(bool(p and p.future)); self.b_undo.setToolTip("Undo "+p.past[-1][0].lower()+" (Ctrl+Z)" if p and p.past else "Undo (Ctrl+Z)")
        for i in range(1, self.bar.count()): q = self.body.widget(i).pdf; self.bar.setTabText(i, ("● " if q.dirty else "")+q.name.replace("&", "&&")); self.bar.setTabToolTip(i, q.path or q.name)
        self.setWindowTitle((("● " if p.dirty else "")+p.name+" - " if p else "")+APP)
        self.fit_rail()
        self.sync_compare()
        if d: self.page_label(); self.zoom_label(); self.sync_opts(); self.b_view.setIcon(icon(v.mode, 20))
        self.put_floats()
    def page_label(self):
        n = self.view.cur; no, name = self.pdf.sheet(n); self.pno.setText(str(n+1)); self.pof.setText(f"of {len(self.pdf)}"); w, h = self.pdf.size(n); t = getattr(self, "says", ()), self.b_back.isHidden(); s = self.pdf.scales.get(n, {}).get("name"); name = name if len(name) < 34 else name[:32].rstrip()+"\u2026"
        size = f"{w/72:.4g} × {h/72:.4g} in"; put = lambda *q: "   ".join(k for k in q if k); s = f"Scale {s}" if s else ""; self.says = [put(f"{no} {name}".strip(), size, s), put(no, size, s), put(no, s or size), no or size]; self.b_back.setHidden(not self.trail()); t != (self.says, self.b_back.isHidden()) and self.put_floats()
    def trail(self): return self.view.__dict__.setdefault("trail", [])
    def go_typed(self):
        if not self.doc: return
        t = self.pno.text().strip(); n = int(t)-1 if t.isdigit() else self.pdf.sheet_at(t)
        if n is None: self.say(f"No sheet is called {t}." if any(self.pdf.sheet(i)[0] for i in range(len(self.pdf))) else "Use \u201cSheet names\u201d on the Pages tab first, then you can type sheet numbers here."); self.page_label(); return
        self.view.go(n); self.view.setFocus()
    def c_goback(self):
        t = self.trail()
        if not t: return
        n, z, f, x, y = t.pop(); v = self.view
        if n < len(self.pdf): v.set_fit(f) if f else v.set_zoom(z); v.go(n); v.horizontalScrollBar().setValue(x); v.verticalScrollBar().setValue(y)
        self.page_label()
    def zoom_label(self):
        z = self.view.z; self.zl.setText(f"{z*100:.0f}%");
    def zoom_menu(self):
        if not self.view: return
        m = rounded(QMenu(self))
        for z in (25, 50, 75, 100, 125, 150, 200, 400, 800): m.addAction(f"{z}%").triggered.connect(lambda _=0, z=z: self.view.set_zoom(z/100))
        m.exec(self.zl.mapToGlobal(QPoint(0, -m.sizeHint().height())))

    # ------------------------------------------------------------ colour, line and text options
    def opt_target(self):
        v = self.view; ms = [m for m in v.marks(v.sel_page) if m["xref"] in v.sel and m["type"] != "other"] if v.sel else []; return ms, (("cad" if ms[0].get("cad") else ms[0]["type"]) if ms else v.tool)
    def on_page(self):
        """The words being changed when they are part of the page itself: what they look like now."""
        v = self.view
        if not v: return None
        if v.editor and hasattr(v.editor, "now"): return v.editor.now()
        if v.tool != "object" or not v.ob: return None
        L = v.things(v.ob["page"]); U = [L.units[i] for i in L.words(v.ob["ops"])]
        if not U: return None
        u = U[0]; b, i = style_of(u["font"], u["flags"]); return {"font": fonts.known(u["font"]) or u["font"].split("+")[-1], "bold": b, "ital": i, "size": u["size"]/v.k(v.ob["page"]), "color": u["color"]}
    def swap_picture(self):
        v = self.view; L = v.things(v.ob["page"]); n = v.ob["page"]; b = v.ob["box"]; p = min(self.pdf.pictures(n), key=lambda q: sum(abs(x-y) for x, y in zip(q["box"], b)), default=None)
        f = p and QFileDialog.getOpenFileName(self, "Choose a picture", self.folder(), "Pictures (*.png *.jpg *.jpeg *.bmp *.tif)")[0]
        if f: ops = v.ob["ops"]; self.pdf.replace_picture(n, p["xref"], f); v.take(n, ops)
    def on_cloud(self, what):
        ms, _ = self.opt_target(); v = self.view
        if len(ms) == 1: getattr(v, what)(v.sel_page, ms[0])
    def go_note(self):
        ms, _ = self.opt_target()
        if ms and ms[0]["type"] == "ref": self.view.write_note(self.view.sel_page, ms[0]["text"])
    def duct_width(self): return G.parse_len(self.wide.text()) or 24
    def set_duct(self):
        t = self.wide.text().strip(); t += '"' if re.fullmatch(r"[\d.]+", t) else ""
        if not G.parse_len(t): self.say('Type a width such as 24" or 2\' 6".'); t = self.cfg.get("duct", '24"')
        self.wide.setText(t); self.cfg["duct"] = t; ms, _ = self.opt_target(); ms = [m for m in ms if m["type"] == "duct"] if self.view else []
        w = self.duct_width(); g = G.gap_for(w, ms[0].get("scale")) if ms else 0
        if ms and abs(ms[0]["gap"]-g) > .01:
            old = copy.deepcopy(ms); [m.update(gap=g, real=w) for m in ms]; self.view.sel = self.pdf.set_marks(self.view.sel_page, ms, old)
        self.view and self.view.setFocus()
    def sync_opts(self):
        self.view.tool != "symbol" and self.span.mark(None); ms, t = self.opt_target(); kinds = set(NAMES)-{"stamp", "ink", "picture", "redact", "scalearea"}; cad = SAME.get(t) == "cad" or t == "cad"; what = ms[0]["type"] if ms else t; hint = "" if ms else HINT.get(t, ""); tool = t; t, what = ("cloud", "cloud") if t in ("cloudcall", "cloudref") else (t, what); show = t in kinds or cad or t in ("addtext", "date")
        s = dict(self.style(t)); now = self.on_page(); v = self.view; live = bool(v.editor and hasattr(v.editor, "now")); words = now is not None; ob = v.ob if v.tool == "object" else None; show = show or words; now and s.update(now)
        if v.tool == "object" and (ob or ms or v.fsel): hint = ""
        if ms: a = ms[0]; k = a.get("k", 1); s.update({q: a.get(q) for q in ("font", "bold", "ital")}); s.update({q: a[q] for q in ("color", "op", "width", "size") if q in a}); s.update(fill=a.get("fill"), dash=a.get("dash"), dim=a.get("dim", "on"), size=s["size"]/k, width=s["width"]/max(1, k*.8) if "width" in a else s["width"], fop=a.get("fop", s["op"]*(1 if a["type"] in ("text", "callout") else .35)), hatch=a.get("hatch"), bare=a.get("bare"), round=a.get("round", 0), ends=a.get("ends"))
        for b in self.cols+[self.cust]: b.setVisible(show)
        for b in self.cols: b.setChecked(b.color == s["color"])
        for key, (w, sp) in self.o.items(): use = show and {"width": cad or t in ("symbol", "pen", "line", "arrow", "rect", "ellipse", "cloud", "polycloud", "polyline", "polygon", "callout", "length", "perimeter", "area"), "size": cad or words or t in ("text", "callout", "addtext", "date", "length", "area", "perimeter", "notes"), "op": not cad and not words and t not in ("addtext", "note", "count", "ref", "notes", "scalebox")}[key]; w.setVisible(use); sp.blockSignals(True); sp.setValue(round(s[key], 2) if key == "width" else round(s[key]*(100 if key == "op" else 1))); sp.blockSignals(False)
        self.fillb.setVisible(show and what in ("rect", "ellipse", "cloud", "polycloud", "polygon", "duct", "cad:rect", "cad:circle", "cad:duct", "cad:poly")); self.fillb.setChecked(bool(s.get("fill"))); self.fillc.setVisible(not self.fillb.isHidden() and bool(s.get("fill"))); s.get("fill") and self.fillc.set(s["fill"]); self.stay.setVisible(show and not ms and not cad)
        self.dash.setVisible(show and (cad or t in ("line", "rect", "ellipse", "polyline", "polygon"))); self.dash.setCurrentIndex(max(0, self.dash.findData(s.get("dash")))); self.dimb.setVisible(show and (cad and what not in ("angle", "cad:angle") or t == "length")); self.dimb.setCurrentIndex(self.dimb.findData(s.get("dim", "above"))); self.wideb.setVisible(what in ("cad:duct", "duct")); self.snapb.setVisible(show and not ms and (cad or t in ("length", "perimeter", "area"))); self.gridb.setVisible(not self.snapb.isHidden())
        if what == "duct": self.wide.setText(G.wide(ms[0]))
        elif what == "cad:duct": self.wide.setText(self.cfg.get("duct", '24"'))
        text = words or t in ("text", "callout", "addtext", "notes"); [w.setVisible(text) for w in (self.fontb, *self.looks.values())]; text and self.fontb.show_font(s.get("font")); [(b.blockSignals(True), b.setChecked(bool(s.get(key))), b.blockSignals(False)) for key, b in self.looks.items()]
        kind = {q["kind"] for q in v.things(ob["page"]).objects if set(q["ops"]) & set(ob["ops"])} if ob else set(); [b.setVisible(bool(ob) and (key != "swap" or kind == {"image"})) for key, b in self.obs.items()]
        one = len(ms) == 1; self.wcall.setVisible(one and what in ("cloud", "polycloud")); self.wref.setVisible(one and what in ("cloud", "polycloud")); self.wnote.setVisible(one and what == "ref"); self.wscale.setVisible(one and what in ("scalebox", "scalearea")); self.wedit.setVisible(one and what in ("text", "callout") and not ms[0].get("lock") and not v.editor)
        if v.sel and self.from_list != tuple(v.sel): self.from_list = None
        was, self.drawing = self.drawing, show and not words and t not in ("addtext", "date", "note") and not (ms and self.from_list); self.allb.setVisible(self.drawing and not (self.side.isVisible() and self.sstack.currentWidget() is self.draw and self.cfg.get("drawside", True)))
        if self.drawing:
            if not was: self.side_pick = ""
            one = ms[0] if len(ms) == 1 else None; label = next((it[1] for L in TOOLS.values() for it in L if it and it[2] == "t:"+tool), "Drawing"); self.draw.show_state((NAMES.get(what, "Drawing") if one else f"{len(ms)} drawings") if ms else label.replace("&&", "&"), bool(ms), what, {**s, "cad": cad}, self.dims(one) if one else {"duct": self.cfg.get("duct", '24"')} if what == "cad:duct" else {})
        self.fit_side()
        self.hint.setText("" if cad else hint); self.hint.setVisible(bool(hint) and not cad); self.opts.setVisible(show); self.opts2.setVisible(any(not w.isHidden() for w in (self.hint, self.dash, self.dimb, self.wideb, self.snapb, self.wcall, self.wref, self.wnote, self.wscale, self.wedit, self.fontb, *self.obs.values()))); self.put_floats()
        if cad and hint and self.hinted != tool: self.say(hint, 6000)
        self.hinted = tool
    def dims(self, a):
        """The sizes of a drawing that can be typed: {field: text}"""
        sc = a.get("scale") if G.scaled(a) else self.pdf.scale_for(self.view.sel_page, a); t = a["type"]
        if t == "symbol" and not a.get("real"): return {}
        if t in ("rect", "ellipse", "cloud", "symbol"): return {"w": G.fmt_len(a["box"][2], sc), "h": G.fmt_len(a["box"][3], sc)}
        if t in ("line", "arrow", "length", "duct") and len(a["pts"]) == 2: return {"len": G.fmt_len(G.path_len(a["pts"]), sc), **({"duct": G.wide(a)} if t == "duct" else {})}
        return {"duct": G.wide(a)} if t == "duct" else {}
    def set_dim(self, key, text):
        """A size typed in the drawing options."""
        if key == "duct": self.wide.setText(text); self.set_duct(); self.sync_opts(); return
        ms, _ = self.opt_target(); x = G.parse_len(text)
        if len(ms) != 1: return
        if not x: self.say("Type a size such as 12' 6\" or 30\"."); self.sync_opts(); return
        a = ms[0]; old = copy.deepcopy(ms); d = x*(1/sc["k"] if (sc := self.pdf.scale_for(self.view.sel_page, a)) else 72)
        if key == "len":
            p, q = a["pts"]; L = G.dist(p, q)
            if not L: return
            a["pts"] = [p, [p[0]+(q[0]-p[0])*d/L, p[1]+(q[1]-p[1])*d/L]]
        else: b = list(a["box"]); b[2 if key == "w" else 3] = d; a["box"] = b
        self.view.sel = self.pdf.set_marks(self.view.sel_page, ms, old); self.sync_opts()
    def marks_front(self, front=True): v = self.view; v.sel and (self.pdf.order_marks(v.sel_page, v.sel, front), self.sync())
    def marks_back(self): self.marks_front(False)
    def marks_gone(self): self.view.sel and self.view.delete_picked()
    def marks_copy(self):
        keep = self.cfg.get("clip"); self.c_copy(); self.cfg.get("clip") and self.paste_at(self.view.sel_page); self.cfg["clip"] = keep; self.say("Duplicated.")
    def any_color(self):
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(self.style(self.opt_target()[1])["color"]), self, "Choose a color"); c.isValid() and self.set_opt("color", c.name())
    def set_opt(self, key, val):
        if not self.view: return
        w = self.view; ed = w.editor
        if ed and hasattr(ed, "take"):
            ed.take(key, val)
            if key == "color": ed.css = re.sub(r";color:#\w+", ";color:"+val, ed.css)
            ed.place()
            if hasattr(ed, "now"): self.sync_opts(); return
        elif w.tool == "object" and w.ob:
            if self.on_page(): w.restyle_things(**{key: val*w.k(w.ob["page"]) if key == "size" else val})
            return
        ms, t = self.opt_target(); v = val/100 if key in ("op", "fop") else val; st = self.cfg["styles"].setdefault(SAME.get(t, t), {}); col = ms[0].get("color") if ms else self.style(t)["color"]
        if key == "fill": v = val if isinstance(val, str) else (st.get("fcol") or col) if val else None; v and st.update(fcol=v)
        st[key] = v
        if ms:
            old = copy.deepcopy(ms)
            for a in ms:
                if key == "fill":
                    if a["type"] not in CLOSED: continue
                    if v and not a.get("fill"): a["fop"] = self.style(t)["fop"]
                    a.pop("fill", None); v and a.update(fill=v)
                elif key == "fop": a.get("fill") and a.update(fop=v)
                elif key in ("hatch", "bare", "round", "ends"):
                    a.pop(key, None); v and a["type"] in {"hatch": CLOSED-{"text", "callout"}, "bare": CLOSED-{"text", "callout"}, "round": {"rect"}, "ends": {"line", "polyline"}}[key] and a.update({key: v})
                elif key == "size" and "size" in a: a["size"] = v*a.get("k", 1); a["type"] in ("text", "callout") and G.grow(a); a["type"] == "notes" and G.fit_notes(a)
                elif key in ("font", "bold", "ital"): a[key] = v; a["type"] in ("text", "callout") and G.grow(a); a["type"] == "notes" and G.fit_notes(a)
                elif key == "dash": a.pop("dash", None); v and a.update(dash=v)
                elif key == "dim": a["dim"] = v
                elif key == "width" and "width" in a: a["width"] = v*max(1, a.get("k", 1)*.8)
                elif key in ("color", "op"):
                    if key == "op" and a.get("fill") and "fop" not in a: a["fop"] = a.get("op", 1)*(1 if a["type"] in ("text", "callout") else .35)
                    a[key] = v
            kept = self.from_list == tuple(self.view.sel); again = self.mix and self.mix[:2] == (key, self.pdf.rev) and time.monotonic()-self.mix[2] < 1.5; self.view.sel = self.pdf.set_marks(self.view.sel_page, ms, old)
            if kept: self.from_list = tuple(self.view.sel)
            if again and len(self.pdf.past) > 1: self.pdf.past.pop()   # one undo step for a run of small changes
            self.mix = (key, self.pdf.rev, time.monotonic())
        self.sync_opts()

    # ------------------------------------------------------------ opening, saving, closing
    def add_doc(self, pdf):
        d = Doc(self, pdf); v = d.view; pdf.author = self.author(); pdf.on_change = lambda d=d: self.changed(d); v.page_changed.connect(lambda n, d=d: self.doc is d and self.page_moved()); v.zoom_changed.connect(lambda d=d: self.doc is d and self.zoom_label()); v.picked.connect(lambda d=d: self.doc is d and self.sync()); v.tool_done.connect(lambda: self.run("t:select")); v.asked.connect(self.asked); v.note.connect(self.say); self.body.addWidget(d); i = self.bar.addTab(pdf.name.replace("&", "&&")); c = self.flat("close", "Close", lambda d=d: self.close_doc(self.body.indexOf(d)), size=15); c.setParent(self.bar); self.bar.setTabButton(i, QTabBar.RightSide, c); self.bar.setCurrentIndex(i); self.show_doc(i)
        k = self.cfg.get("panel", "pages"); k in self.pi and self.show_panel(k); v.setFocus(); m = self.cfg.get("open_mode", "scroll"); m != "scroll" and v.set_mode(m); v.verticalScrollBar().setSingleStep(int(40*self.cfg.get("wheel", 1))); f = self.cfg.get("open_fit", "page"); QTimer.singleShot(0, lambda: v.set_zoom(1) if f == "actual" and v.fit else v.set_fit(v.fit and f or "page")); return d
    def changed(self, d):
        d.view.refresh(); d.sigs = None
        if self.doc is d: self.sync(); self.fill_panel()
    def page_moved(self):
        self.page_label(); t = self.thumbs
        if t.count() == len(self.pdf) and len(t.selectedItems()) < 2: t.blockSignals(True); t.setCurrentRow(self.view.cur); t.blockSignals(False)
    # several windows: the first has the start page, the others only the files dragged into them
    def front_first(self): f = [w for w in self.ALL if w.isVisible() and not w.isMinimized()]; return sorted(f, key=lambda w: -getattr(w, "seen", 0))
    @classmethod
    def front(cls): return max(cls.ALL, key=lambda w: getattr(w, "seen", 0))
    def strip(self):
        """Where on the screen a tab can be let go: the row of tabs, or the whole top when no file is open."""
        w = self.docs if self.docs.isVisible() else self.top; a = w.mapToGlobal(QPoint(0, 0)); return QRect(a, w.size()).adjusted(0, -8, 0, 12)
    def slide_doc(self, a, b): d = self.body.widget(a); self.bar.blockSignals(True); self.bar.moveTab(a, b); self.body.removeWidget(d); self.body.insertWidget(b, d); self.bar.blockSignals(False); self.body.setCurrentIndex(self.bar.currentIndex()); self.sync()
    def send_doc(self, d, to=None, at=0, g=None):
        """Move an open file, with its unsaved changes and undo steps, to another window. Without one it gets a new window."""
        if self.jobs: self.say("Wait until the job that is running has finished, then move the tab."); return None
        v = d.view; v.finish_edit(); v.close_field()
        if to is None and self.bar.count() == 2 and self is not self.ALL[0]:
            if g: self.isMaximized() and self.showNormal(); self.move(g-QPoint(120, 60))
            return self
        i = self.body.indexOf(d); pdf = d.pdf; n, z, fit, mode = v.cur, v.z, v.fit, v.mode; y, x = (b.value()/max(1, b.maximum()) for b in (v.verticalScrollBar(), v.horizontalScrollBar())); self.bar.blockSignals(True); self.body.removeWidget(d); self.bar.removeTab(i); self.bar.blockSignals(False)
        if to is None:
            to = type(self)(self.home, self); to.log = self.log; big = self.isMaximized() or self.win and (self.win.big() or self.win.full); s = self.screen() if g is None else QApplication.screenAt(g) or self.screen(); r = s.availableGeometry(); size = QSize(min(r.width()*3//4 if big else self.width(), r.width()), min(r.height()*4//5 if big else self.height(), r.height())).expandedTo(to.minimumSize()); to.resize(size)
            p = g-QPoint(120, 60) if g else self.pos()+QPoint(48, 48); to.move(max(r.left(), min(p.x(), r.right()-min(size.width(), r.width()))), max(r.top(), min(p.y(), r.bottom()-min(size.height(), r.height())))); to.show()
        new = to.add_doc(pdf); new.tok, new.saved_rev, new.sigs = d.tok, d.saved_rev, d.sigs; j = to.body.indexOf(new)
        if 0 < at < j: to.slide_doc(j, at)
        w = new.view; w.fit = None
        def settle():
            w.set_mode(mode); w.set_fit(fit) if fit else w.set_zoom(z); w.go(n); [b.setValue(round(q*b.maximum())) for b, q in ((w.verticalScrollBar(), y), (w.horizontalScrollBar(), x))]
        QTimer.singleShot(0, settle); d.pdf = None; v.timer.stop(); v.hide(); d.deleteLater(); to.raise_(); to.activateWindow(); to.seen = time.monotonic(); self.show_doc(max(0, self.bar.currentIndex())); self.emptied(); return to
    def emptied(self):
        """A second window closes when its last file has gone."""
        first = self is self.ALL[0]; self.bar.setTabVisible(0, first)
        if not first and self.bar.count() == 1 and not self.closing: QTimer.singleShot(0, self.close)
    def show_doc(self, i):
        if i < 0 or i >= self.body.count(): return
        self.body.setCurrentIndex(i)
        if self.doc: self.panel.setVisible(bool(self.cfg.get("panel", "pages"))); self.open_up(); self.fit_side()
        self.sync(); self.fill_panel(); self.view and self.view.setFocus()
    def open_path(self, path, forget=False):
        path = os.path.abspath(path)
        for w in self.ALL:
            for i in range(1, w.body.count()):
                if w.body.widget(i).pdf.path and os.path.normcase(os.path.abspath(w.body.widget(i).pdf.path)) == os.path.normcase(path): w.bar.setCurrentIndex(i); w is self or (w.raise_(), w.activateWindow()); return
        if not path.lower().endswith(".pdf"): self.make_pdf([path]); return
        pdf = self.load_pdf(path)
        if pdf is None: return
        self.cfg["recent"] = [path]+[x for x in self.cfg["recent"] if x != path][:14]; self.save_cfg(); return self.add_doc(pdf)
    def load_pdf(self, path):
        """Read a file, and ask for its password if it has one. -> Pdf, or None"""
        pw, msg = None, "This file has a password. Type it to open the file."
        while True:
            try: return self.busy(lambda: Pdf(path=path, password=pw))
            except Locked:
                r = form(self, os.path.basename(path), [("p", "Password", "password")], "Open", msg)
                if not r: return
                pw, msg = r["p"], "That password did not work. Try again."
            except FileNotFoundError: self.say("That file is no longer there."); self.cfg["recent"] = [x for x in self.cfg["recent"] if x != path]; self.fill_recent(); return
            except Exception as e: self.log(e); self.say(f"{os.path.basename(path)} could not be opened. It may be damaged or not a PDF."); return
    def c_open(self):
        for p in QFileDialog.getOpenFileNames(self, "Open", self.folder(), ANY+";;"+PDFS)[0]: self.open_path(p)
    def folder(self): p = self.pdf.path if self.pdf and self.pdf.path else next(iter(self.cfg["recent"]), ""); return os.path.dirname(p) if p else os.path.expanduser("~/Documents")
    def stem(self): return os.path.splitext(self.pdf.name)[0]
    def ask_save(self, title, name, filt): return QFileDialog.getSaveFileName(self, title, os.path.join(self.folder(), name), filt)[0]
    def c_save(self):
        if not self.pdf.path: return self.c_saveas()
        return self.save_to(self.pdf.path)
    def c_saveas(self):
        p = self.ask_save("Save as", self.pdf.name, PDFS); return self.save_to(p if p.lower().endswith(".pdf") else p+".pdf") if p else False
    def save_to(self, path):
        p = self.pdf
        if p.dirty and p.signed() and not sure(self, "This file is signed", "Saving your changes will break the digital signatures in this file. To keep the signed copy, use Save as and choose another name.", "Save anyway"): return False
        try: self.busy(p.save, path)
        except OSError as e: self.log(e); self.say("The file could not be saved there. It may be open in another program, or the folder is read-only. Try Save as."); return False
        self.drop_recovery(self.doc); self.cfg["recent"] = [path]+[x for x in self.cfg["recent"] if x != path][:14]; self.save_cfg(); self.sync(); self.say("Saved."); return True
    def close_doc(self, i):
        if i < 1: return True
        d = self.body.widget(i); self.bar.setCurrentIndex(i); d.view.finish_edit(); d.view.close_field()
        if d.pdf.dirty:
            m = QMessageBox(QMessageBox.NoIcon, APP, f"Save your changes to {d.pdf.name}?", parent=self); s = m.addButton("Save", QMessageBox.AcceptRole); s.setObjectName("primary"); n = m.addButton("Don't save", QMessageBox.DestructiveRole); m.addButton("Cancel", QMessageBox.RejectRole); m.exec()
            if m.clickedButton() is s:
                if not self.c_save(): return False
            elif m.clickedButton() is not n: return False
        self.drop_recovery(d); self.body.removeWidget(d); self.bar.blockSignals(True); self.bar.removeTab(i); self.bar.blockSignals(False); d.deleteLater(); self.show_doc(self.bar.currentIndex()); self.emptied(); return True
    def c_close(self): self.close_doc(self.bar.currentIndex())
    def open_files(self): return [{"path": d.pdf.path, "page": d.view.cur} for w in self.ALL for d in (w.body.widget(i) for i in range(1, w.body.count())) if d.pdf.path]
    def c_quit(self):
        self.cfg["last"] = self.open_files(); Window.quitting = True
        try: return self.close_all()
        finally: Window.quitting = False
    quitting = False
    def close_all(self):
        for w in list(self.ALL):
            if not w.close(): return False
        return True
    closing = False
    def closeEvent(self, e):
        self.closing = True
        if len(self.ALL) == 1 and not Window.quitting: self.cfg["last"] = self.open_files()
        while self.bar.count() > 1:
            if not self.close_doc(self.bar.count()-1): e.ignore(); self.closing = False; self.emptied(); return
        for j in list(self.jobs): j["stop"] = True; j["p"].kill()
        self.save_cfg(); e.accept()
        if len(self.ALL) > 1 and self in self.ALL: self.ALL.remove(self); self.ALL[0].emptied(); self.ALL[0].fill_recent(); QTimer.singleShot(0, self.deleteLater)
    def dragEnterEvent(self, e): e.acceptProposedAction() if e.mimeData().hasUrls() else None
    def dropEvent(self, e): self.asked("drop", [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
    def fill_recent(self):
        self.recent.clear()
        for p in self.cfg["recent"]: i = QListWidgetItem(); i.setData(CARD, {"icon": icon("open", 20), "head": os.path.basename(p), "meta": os.path.dirname(p)}); i.setToolTip(p); i.setData(Qt.UserRole, p); self.recent.addItem(i)
        if not self.cfg["recent"]: i = QListWidgetItem(); i.setData(CARD, {"icon": icon("open", 20, "faint", "faint"), "head": "Nothing here yet", "meta": "Files you open will be listed here."}); i.setFlags(Qt.NoItemFlags); self.recent.addItem(i)
    # crash recovery
    def rpath(self, d): return os.path.join(self.home, "recovery", d.tok)
    def recover_save(self):
        if Window.moving: QTimer.singleShot(3000, self.recover_save); return
        for i in range(1, self.body.count()):
            d = self.body.widget(i)
            if d.pdf.dirty and d.saved_rev != d.pdf.rev and not d.pdf.keep_pw and not (d.view.editor or d.view.fedit or d.view.drag):
                try: write_file(self.rpath(d)+".pdf", d.pdf.data(garbage=1)); write_file(self.rpath(d)+".json", json.dumps({"path": d.pdf.path, "name": d.pdf.name}).encode()); d.saved_rev = d.pdf.rev
                except Exception as e: self.log(e)
    def drop_recovery(self, d):
        for x in (".pdf", ".json"):
            try: os.unlink(self.rpath(d)+x)
            except OSError: pass
    def recover(self):
        r = os.path.join(self.home, "recovery"); found = [f[:-5] for f in os.listdir(r) if f.endswith(".json") and os.path.exists(os.path.join(r, f[:-5]+".pdf"))]
        if not found: return
        yes = sure(self, "Unsaved work was found", f"The program closed before {'a file was' if len(found) == 1 else str(len(found))+' files were'} saved. Open the recovered cop{'y' if len(found) == 1 else 'ies'}?", "Open")
        for f in found:
            p = os.path.join(r, f)
            try:
                if yes: o = json.load(open(p+".json", encoding="utf-8")); q = Pdf(path=p+".pdf"); q.path, q.name, q.dirty, q.saved_rev = o["path"], o["name"], True, -1; self.add_doc(q); self.sync()
                os.unlink(p+".json"); os.unlink(p+".pdf")
            except Exception as e: self.log(e)

    # ------------------------------------------------------------ menus
    def menu_for(self, k):
        m = rounded(QMenu(self)); add = lambda ic, t, c, key="": (lambda a: (a.triggered.connect((lambda: self.run(c)) if isinstance(c, str) else (lambda _=0: c())), key and a.setShortcut(key), a)[-1])(m.addAction(icon(ic), t))
        if k == "file":
            for it in (("new", "New blank PDF", "new"), ("open", "Open", "open"), ("frompdf", "Make a PDF from files", "fromfiles"), ("clip", "Make a PDF from a copied picture", "fromclip"), ("merge", "Combine files", "combine"), ("many", "Work on many files", "many"), None, ("save", "Save", "save"), ("save", "Save as", "saveas"), ("mail", "Email this file", "mail"), None, ("word", "Export to Word", "to:word"), ("excel", "Export to Excel", "to:excel"), ("ppt", "Export to PowerPoint", "to:ppt"), ("pics", "Export to pictures", "to:images"), ("txt", "Export to text", "to:text"), ("shrink", "Reduce file size", "shrink"), None, ("print", "Print", "print"), ("info", "Document details", "props"), ("gear", "Settings", "settings"), None, ("close", "Close file", "close"), ("close", "Exit", "quit")): m.addSeparator() if it is None else add(*it)
        elif k == "new": add("open", "Open a PDF", "open", "Ctrl+O"); add("new", "New blank PDF", "new", "Ctrl+N"); add("frompdf", "Make a PDF from files", "fromfiles"); add("merge", "Combine files", "combine")
        elif k == "save": 
            for it in (("save", "Save as", "saveas"), ("lock", "Save a protected copy", "password"), ("shrink", "Reduce file size", "shrink"), None, ("word", "Export to Word", "to:word"), ("excel", "Export to Excel", "to:excel"), ("ppt", "Export to PowerPoint", "to:ppt"), ("pics", "Export to pictures", "to:images"), ("txt", "Export to text", "to:text"), None, ("mail", "Email this file", "mail")): m.addSeparator() if it is None else add(*it)
        elif k == "help": add("info", "Shortcuts", "keys"); add("length", "Sample file", "sample"); add("gear", "Settings", "settings"); m.addSeparator(); add("update", "Check for updates", "update"); add("info", "What's new", "news"); add("info", "About", "about")
        elif k == "view": [add(ic, t, "v:"+ic) for ic, t in (("one", "Single page"), ("scroll", "Scrolling"), ("two", "Two pages"), ("twoscroll", "Two pages, scrolling"))]
        elif k == "insert": add("new", "Blank page", "insblank"); add("insert", "Pages from a file", "insfile"); add("copy", "Add from open files", "insopen"); add("image", "A picture as a page", "insfile")
        elif k == "crop": add("crop", "Crop by dragging a box", "t:crop"); add("reset", "Remove crop", "uncrop")
        elif k == "pages":
            for it in (("insert", "Insert blank page", "insblank"), ("insert", "Insert from file", "insfile"), ("copy", "Add from open files", "insopen"), ("copy", "Duplicate", "duplicate"), ("extract", "Extract", "extract"), None, ("rotL", "Rotate left", "rotL"), ("rotR", "Rotate right", "rotR"), None, ("trash", "Delete", "delpages")): m.addSeparator() if it is None else add(*it)
        elif k == "stamp":
            for t, c in self.cfg["stamps"]+STAMPS: p = QPixmap(14, 14); p.fill(QColor(c)); a = m.addAction(QIcon(p), t); a.triggered.connect(lambda _=0, t=t, c=c: self.arm("stamp", {"text": t, "color": c}))
            m.addSeparator(); add("add", "Make your own stamp", self.own_stamp)
        elif k == "sign":
            S = self.cfg["signs"]; add("sign", "Place my signature" if "sign" in S else "Signature", lambda: self.arm_sign("sign")); add("text", "Place my initials" if "init" in S else "Initials", lambda: self.arm_sign("init")); add("date", "Today's date", lambda: self.arm("date", {})); m.addSeparator(); add("check", "Check mark", "t:check"); add("cross", "Cross", "t:cross"); add("dot", "Dot", "t:dot"); add("textbox", "Text", "t:text"); m.addSeparator(); add("edit", "Make a new signature", lambda: self.arm_sign("sign", True)); add("edit", "Make new initials", lambda: self.arm_sign("init", True)); add("cert", "Sign with a digital ID", "certsign")
        return m
    def arm(self, tool, o): self.place = o; self.view and (self.view.set_tool(tool), self.sync())
    # symbols
    def c_symbols(self): self.show_panel("symbols")
    def take_symbol(self, key):
        """Pick a symbol to place. It keeps its last size and words."""
        if not self.view: self.say("Open a PDF first."); return
        a = {**symbols.start(key, self.cfg.get("symbols", [])), **self.cfg.get("symkept", {}).get(key, {})}; self.view.set_tool("symbol"); self.arm("symbol", a); self.span.mark(key)
        if a.get("real") and not self.pdf.scales.get(self.view.cur) and not self.pdf.areas(self.view.cur) and not self.view.asked_scale: self.view.asked_scale = True; self.a_firstscale(self.view.cur)
    def turn_symbol(self): symbols.turned(self.place)
    def symbol_at(self, n, x, y):
        """The symbol being placed, with its middle here, or on a corner or line close by."""
        v = self.view; a = copy.deepcopy(self.place); x, y = v.aim(n, (x, y)); sc = self.pdf.scale_at(n, (x, y)); f = 1/(sc["k"] if sc else G.PLAN) if a.get("real") else 1 if a.get("art") else v.k(n); w, h = a.get("real") or a["paper"]; w, h = w*f, h*f; a.pop("paper", None)
        if a.get("rot", 0) % 180: w, h = h, w
        return v.new({**a, "type": "symbol", "box": [x-w/2, y-h/2, w, h]}, n)
    def own_symbol(self):
        """Keep the picked drawings as a symbol of one's own."""
        v = self.view; ms = [m for m in v.marks(v.sel_page) if m["xref"] in v.sel and m["type"] not in ("other", "picture", "ref", "notes", "scalebox", "scalearea", "redact", "note")] if v else []
        if not ms: self.say("Draw the symbol first, select all of it, then save it here."); return
        sc = self.pdf.scale_for(v.sel_page, ms[0]); r = form(self, "Save as a symbol", [("n", "Name", "text", "", "Such as Linear diffuser 4 ft")]+([("s", "Size", "choice", "real", [("real", "Real size, drawn to each sheet's scale"), ("paper", "Same size on every sheet")])] if sc else []), "Save", check=lambda r: None if r["n"].strip() else "Type a name.")
        if not r: return
        s = symbols.make(r["n"].strip(), ms, sc["k"] if sc and r["s"] == "real" else None); self.cfg["symbols"] = self.cfg.get("symbols", [])+[s]; self.save_cfg(); [x.span.fill() for x in Window.ALL]; self.show_panel("symbols"); self.say(f"Saved. {s['name']} is under My symbols.")
    def symbol_menu(self, key):
        L = self.cfg["symbols"]; s = next(q for q in L if "my:"+q["id"] == key); m = menus.Menu(self); again = lambda: (self.save_cfg(), [x.span.fill() for x in Window.ALL])
        def name():
            r = form(self, "Rename symbol", [("n", "Name", "text", s["name"])], "Save")
            if r and r["n"].strip(): s["name"] = r["n"].strip(); again()
        m.add("edit", "Rename", name); m.add("trash", "Delete", lambda: sure(self, "Delete symbol", f"{s['name']} is taken off the list. The ones already placed stay.", "Delete") and (L.remove(s), again())); return m
    def symbol_form(self, n, a):
        F = []; two = symbols.TWO.get(a.get("sym"), ("Words",)); ft = {"k": 1, "sys": "ft"}; S = lambda x: G.fmt_len(x, ft); ok = lambda s: (G.parse_sizes(s, ft) or [0])[0]
        if "text" in a: F.append(("t", two[0], "text", a["text"]))
        if "sub" in a: F.append(("u", two[-1], "text", a["sub"]))
        if a.get("real"): F += [("w", "Width", "text", S(a["real"][0])), ("h", "Height", "text", S(a["real"][1]))]
        r = form(self, a.get("name") or "Symbol", F+[("c", "Comment", "long", a.get("note"))], "Save", check=lambda r: next(("Type a size such as 24\" or 2'." for k in "wh" if k in r and not ok(r[k])), None))
        if not r: return
        b = copy.deepcopy(a); b["note"] = r["c"].strip(); kept = {}
        if "t" in r: b["text"] = kept["text"] = r["t"].strip()
        if "u" in r: b["sub"] = kept["sub"] = r["u"].strip()
        if "w" in r:
            old = list(a["real"]); b["real"] = [ok(r["w"]) if r["w"] != S(old[0]) else old[0], ok(r["h"]) if r["h"] != S(old[1]) else old[1]]; kept["real"] = list(b["real"]); x, y, w, h = b["box"]; sc = self.pdf.scale_for(n, a); k = sc["k"] if sc else G.PLAN; W, H = [q/k for q in (b["real"][::-1] if b.get("rot", 0) % 180 else b["real"])]; b["box"] = [x+(w-W)/2, y+(h-H)/2, W, H]
        if a.get("sym"): self.cfg.setdefault("symkept", {})[a["sym"]] = {**self.cfg.get("symkept", {}).get(a["sym"], {}), **{k: v for k, v in kept.items() if k != "text" or not v[-1:].isdigit()}}
        self.view.sel = self.pdf.set_marks(n, [b], [a])
    def own_stamp(self):
        r = form(self, "Make a stamp", [("t", "Words", "text", "", "FIELD COPY"), ("c", "Color", "color", "#1565c0"), ("k", "Keep in the list", "check", True)], check=lambda r: None if r["t"].strip() else "Type the words for the stamp.")
        if r: s = [r["t"].strip().upper(), r["c"]]; r["k"] and self.cfg["stamps"].insert(0, s); self.save_cfg(); self.arm("stamp", {"text": s[0], "color": s[1]})
    def arm_sign(self, k, new=False):
        if not self.doc: self.say("Open a PDF first."); return
        s = None if new else self.cfg["signs"].get(k)
        if not s:
            n = self.author(); b = SignBox(self, n if k == "sign" else "".join(w[0] for w in n.split()).upper(), "Make your signature" if k == "sign" else "Make your initials")
            if not b.exec(): return
            r = b.result_; s = list(r) if r[0] == "ink" else ["picture", r[1].hex()]
            if b.keep.isChecked(): self.cfg["signs"][k] = s; self.save_cfg()
        self.arm("ink", {"sig": s, "h": 40 if k == "sign" else 28})

    # ------------------------------------------------------------ things the page view asks for
    def asked(self, what, o): 
        try: getattr(self, "a_"+what)(o)
        except Exception as e: self.log(e); self.say("That did not work: "+str(e)[:200])
    def a_drop(self, fs):
        for f in fs: self.open_path(f)
    def a_link(self, l):
        if l.get("kind") == fitz.LINK_GOTO and l.get("page", -1) >= 0: v = self.view; self.trail().append((v.cur, v.z, v.fit, v.horizontalScrollBar().value(), v.verticalScrollBar().value())); del self.trail()[:-30]; v.go(l["page"]); self.page_label()
        elif l.get("uri") and re.match(r"(https?|mailto):", l["uri"], re.I): sure(self, "Open this link?", l["uri"], "Open") and QDesktopServices.openUrl(QUrl(l["uri"]))
        else: self.say("This link points to something the program does not open.")
    def a_note(self, o):
        n, x, y = o; r = form(self, "Note", [("t", "Note", "long", "")], "Add")
        if r and r["t"].strip(): self.view.add(self.view.new({"type": "note", "at": (x, y), "note": r["t"].strip()}, n), n)
        elif not self.keep_tool(): self.run("t:select")
    def a_comment(self, o): self.comment(*o)
    def comment(self, n, a):
        if a["type"] == "other" and a.get("kind") not in ("Note", "Text box"): r = form(self, a["kind"], [("t", "Comment", "long", a.get("text"))], "Save"); key = "text"
        elif a["type"] == "other": r = form(self, a["kind"], [("t", "Comment", "long", a.get("text"))], "Save"); key = "text"
        else: r = form(self, NAMES.get(a["type"], "Comment"), [("t", "Comment", "long", a.get("note"))], "Save"); key = "note"
        if r and r["t"] != (a.get(key) or ""): b = copy.deepcopy(a); b[key] = r["t"].strip(); self.pdf.set_marks(n, [b], [a])
    def a_rottext(self, o):
        n, a, new, done = o; r = form(self, "Text", [("t", "Words", "long", a["text"])]); done(r["t"] if r else None)
    def a_place(self, o):
        n, x, y = o; v = self.view; k = v.k(n); P = self.place or {}; t = v.tool; W, H = self.pdf.size(n); fit = lambda w, h: [min(max(0, x-w/2), max(0, W-w)), min(max(0, y-h/2), max(0, H-h)), w, h]
        if t == "stamp": w = max(130, G.text_w(P["text"], 25, "sansB")+34); w, h = min(w, 300)*k*.9, 46*k*.9; v.add(v.new({"type": "stamp", "box": fit(w, h), "text": P["text"], "color": P["color"], "sub": f"{self.author()}  {datetime.date.today():%m/%d/%Y}"}, n), n)
        elif t == "symbol":
            a = self.symbol_at(n, x, y); self.pdf.add_mark(n, a); self.sync()
            if "text" in P and P["text"][-1:].isdigit() and P["sym"] != "dtag": P["text"] = symbols.following(P["text"])
        elif t == "date": s = self.style("text")["size"]*k; d = f"{datetime.date.today():%m/%d/%Y}"; b = fit(G.text_w(d, s)+2*G.PAD*k+2, s*G.LH+2*G.PAD*k); v.add(v.new({"type": "text", "box": b, "text": d}, n), n)
        elif t == "ink":
            s = P["sig"]; self.put_sign(n, s, fit, P["h"]*k)
            if not self.keep_tool(): self.run("t:select")
        elif t == "picture": w = min(W*.4, P["w"]*.75); self.pdf.add_mark(n, v.new({"type": "picture", "box": fit(w, w*P["h"]/P["w"]), "img": P["key"]}, n)); self.run("t:select")
    def put_sign(self, n, s, fit, h):
        v = self.view
        if s[0] == "ink": self.pdf.add_mark(n, v.new({"type": "ink", "strokes": s[1], "box": fit(h*s[2], h), "color": self.style("ink")["color"]}, n))
        else: key, w0, h0 = self.pdf.add_image(bytes.fromhex(s[1])); self.pdf.add_mark(n, v.new({"type": "picture", "img": key, "box": fit(h*w0/h0, h)}, n))
    def a_signfield(self, o):
        n, f = o
        if f["signed"]: self.show_panel("sigs"); self.c_checksign(); return
        m = rounded(QMenu(self)); a = m.addAction(icon("cert"), "Sign with a digital ID"); b = m.addAction(icon("sign"), "Place my drawn signature here"); c = m.exec(self.cursor().pos())
        if c is a: self.sign_with_id(field=f["name"])
        elif c is b:
            if "sign" not in self.cfg["signs"]: self.arm_sign("sign"); self.place and self.run("t:select")
            s = self.cfg["signs"].get("sign") or (self.place or {}).get("sig")
            if s: q = f["box"]; r = s[2] if s[0] == "ink" else (lambda p: p.width/p.height)(fitz.Pixmap(bytes.fromhex(s[1]))); h = min(q[3]*.9, q[2]*.9/r); self.put_sign(n, s, lambda w, hh: [q[0]+(q[2]-w)/2, q[1]+(q[3]-hh)/2, w, hh], h)
    def a_button(self, o): self.say("This button runs a script made for another program, so it does nothing here.")
    def a_datefield(self, o):
        n, f = o; r = form(self, f["name"], [("d", "Date", "date")]); r and self.pdf.set_field(n, f["xref"], f"{r['d']:%m/%d/%Y}")
    def a_field(self, o):
        """A new field. It is ready to use at once."""
        n, kind, b = o; stem = {"text": "Text", "check": "Check", "radio": "Choice", "combo": "Drop-down", "list": "List", "button": "Button", "date": "Date", "sign": "Signature"}[kind]; q = {"kind": kind, "box": b, "name": self.pdf.free_name(stem), "multi": kind == "text" and b[3] > 40}
        if kind in ("combo", "list", "radio", "button"):
            r = self.field_form(q, new=True)
            if not r: return
            q.update(r)
        self.pdf.add_field(n, q)
        if not self.keep_tool(): self.run("t:select"); self.say("The field is ready to use. Click it to try it." if kind != "sign" else "Signature field added. Click it to sign.")
    def field_form(self, q, new=False):
        k = q["kind"]; F = [("name", "Name", "text", q["name"])]
        if k in ("combo", "list"): F.append(("choices", "Choices, one per line", "long", "\n".join(q.get("choices") or ["Option 1", "Option 2", "Option 3"]))); k == "combo" and F.append(("edit", "Let people type their own answer", "check", q.get("edit")))
        if k == "radio": have = sorted({f["name"] for p in range(len(self.pdf)) for f in self.view.fields(p) if f["kind"] == "radio"}); F = [("name", "Group", "text", have[-1] if have and new else q["name"]), ("value", "This choice means", "text", q.get("value") or "", "Yes")]
        if k == "button": F.append(("label", "Words on the button", "text", q.get("label") or "Button"))
        if k == "text": F += [("multi", "More than one line", "check", q.get("multi")), ("total", "Adds up these fields (names, comma between)", "text", ", ".join(q.get("total") or []))]
        used = self.pdf.field_names()-{q["name"]}
        r = form(self, "Form field", F, "Add" if new else "Save", "Buttons in the same group switch each other off." if k == "radio" else "", check=lambda r: "Give the field a name." if not r["name"].strip() else "Another field already has that name." if k != "radio" and r["name"].strip() in used else None)
        if r:
            r["name"] = r["name"].strip()
            if "choices" in r: r["choices"] = [c.strip() for c in r["choices"].split("\n") if c.strip()] or ["Option 1"]
            if "total" in r: r["total"] = [c.strip() for c in r["total"].split(",") if c.strip()] or None
        return r
    def a_fieldprops(self, o):
        n, f = o
        if f["kind"] in ("sign", "other"): self.say("This field can be moved or deleted, but its settings can't be changed here."); return
        q = {**f}; m = re.findall(r'"([^"]*)"', f["calc"]); q["total"] = [x for x in m[1:]] if "AFSimple_Calculate" in f["calc"] else None; q["value"] = f["on"] if f["kind"] == "radio" else f["value"]
        if "AFDate" in f["fmt"]: q["kind"] = "date"
        r = self.field_form(q)
        if r: q.update(r); self.view.fsel = None; self.pdf.change_field(n, f["xref"], q)
    def a_linkbox(self, o):
        n, b = o; r = form(self, "Link", [("u", "Web address", "text", "", "https://"), ("p", "Or page number", "int", 0, (0, len(self.pdf)))], check=lambda r: None if r["u"].strip() or r["p"] else "Type a web address or a page number.")
        if r: u = r["u"].strip(); self.pdf.add_link(n, b, uri=(u if re.match(r"\w+:", u) else "https://"+u) if u else None, page_to=r["p"]-1)
        self.run("t:select")
    def a_crop(self, o):
        n, b = o; r = form(self, "Crop pages", [("p", "Pages", "text", str(n+1), "1-3, 7 or all")], "Crop", "Everything outside your box is hidden. Remove crop brings it back.", check=self.chk)
        if r: self.pdf.crop(ranges(r["p"], len(self.pdf)), b, n)
        self.run("t:select")
    def chk(self, r): return None if ranges(r["p"], len(self.pdf)) else f"Type page numbers from 1 to {len(self.pdf)}, such as 1-3, 7."
    def a_snap(self, o):
        n, b = o; pm = self.pdf.doc[n].get_pixmap(dpi=max(72, min(300, int(5000/max(b[2], b[3])*72))), clip=self.clip_rect(n, b)); QApplication.clipboard().setImage(QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy()); self.say("Copied. Paste it into an email or document."); self.run("t:select")
    def clip_rect(self, n, b): return fitz.Rect(b[0], b[1], b[0]+b[2], b[1]+b[3])
    def save_picture(self):
        v = self.view; n, b = v.ob["page"], v.ob["box"]; p = min(self.pdf.pictures(n), key=lambda q: sum(abs(x-y) for x, y in zip(q["box"], b)), default=None)
        if p: d = self.pdf.doc.extract_image(p["xref"]); f = self.ask_save("Save picture", "picture."+d["ext"], f"Picture (*.{d['ext']})"); f and write_file(f, d["image"])
    def a_scale(self, n): QTimer.singleShot(0, lambda: self.view and n not in self.pdf.scales and self.say("No scale is set for this page, so sizes are shown as they are on paper. Use Set scale on the Draw tab.", 8000))
    def a_firstscale(self, n): QTimer.singleShot(0, lambda: self.view and self.view.tool != "select" and self.c_scale())
    def a_size(self, o):
        """Type the exact size of something drawn to scale."""
        if o[1]["type"] == "symbol": self.symbol_form(*o); return
        n, a = o; v = self.view; sc = self.pdf.scale_for(n, a); t = a["type"]; L = lambda x: G.fmt_len(x, sc); ok = lambda s: (G.parse_sizes(s, sc) or [0])[0]; b = copy.deepcopy(a)
        if t in ("line", "length") or t == "duct" and len(a["pts"]) == 2: F = [("l", "Length", "text", L(G.path_len(a["pts"])))]
        elif t in ("rect", "ellipse"): F = [("w", "Width", "text", L(a["box"][2])), ("h", "Height", "text", L(a["box"][3]))]
        else: F = []
        if t == "ellipse" and abs(a["box"][2]-a["box"][3]) < .05: F = [("w", "Across", "text", L(a["box"][2]))]
        if t == "duct": F.append(("g", "Duct width", "text", G.wide(a)))
        r = form(self, NAMES[t], F+[("c", "Comment", "long", a.get("note"))], "Save", "" if F else "Size: "+G.measured(a), check=lambda r: next(("Type a size such as 12' 6\"." for k in "lwhg" if k in r and not ok(r[k])), None))
        if not r: return
        if r.get("l") not in (None, F[0][3]): p, q = b["pts"]; d = G.dist(p, q); e = ok(r["l"]); b["pts"][1] = (p[0]+(q[0]-p[0])/d*e, p[1]+(q[1]-p[1])/d*e)
        if "w" in r and "h" in r: b["box"] = b["box"][:2]+[ok(r["w"]) if r["w"] != F[0][3] else a["box"][2], ok(r["h"]) if r["h"] != F[1][3] else a["box"][3]]
        elif "w" in r and r["w"] != F[0][3]: x, y, w, h = b["box"]; e = ok(r["w"]); b["box"] = [x+(w-e)/2, y+(h-e)/2, e, e]
        if "g" in r and r["g"] != F[-1][3]: b["real"] = (G.parse_sizes(r["g"], {"k": 1, "sys": (sc or {}).get("sys", "ft")}) or [24])[0]; b["gap"] = G.gap_for(b["real"], sc)
        b["note"] = r["c"].strip()
        if b != {**a, "note": a.get("note") or ""}: v.sel = self.pdf.set_marks(n, [b], [a])
    def c_offset(self):
        v = self.view; n = v.sel_page; ms = [m for m in v.marks(n) if m["xref"] in v.sel and m["type"] in ("line", "polyline", "polygon", "duct", "rect", "ellipse")]
        if not ms: self.run("t:select"); self.say("Select a line, box, circle or duct first, then press Offset."); return
        flat = ms[0]["type"] in ("line", "polyline", "duct"); r = form(self, "Offset", [("d", "Distance", "text", self.cfg.get("offset", "1'-0\"")), ("s", "Side", "choice", None, [("b", "Below or right"), ("a", "Above or left")] if flat else [("b", "Outside"), ("a", "Inside")]), ("k", "Copies", "int", 1, (1, 200))], "Make copies", check=lambda r: None if G.parse_sizes(r["d"], self.pdf.scale_for(n, ms[0])) else "Type a distance such as 2' 6\".")
        if not r: return
        self.cfg["offset"] = r["d"]; d = G.parse_sizes(r["d"], self.pdf.scale_for(n, ms[0]))[0]*(1 if r["s"] == "b" else -1); out = []
        for a in ms:
            for i in range(1, r["k"]+1):
                b = {k: q for k, q in copy.deepcopy(a).items() if k not in ("xref", "id", "note")}; e = d*i
                if "box" in b:
                    x, y, w, h = b["box"]; b["box"] = [x-e, y-e, w+2*e, h+2*e]
                    if b["box"][2] < 1 or b["box"][3] < 1: break
                elif b["type"] == "polygon": P = b["pts"]; s = 1 if sum(p[0]*q[1]-q[0]*p[1] for p, q in zip(P, P[1:]+P[:1])) > 0 else -1; b["pts"] = G.beside([P[-1]]+P+P[:1], -e*s)[1:-1]
                else: p, q = b["pts"][0], b["pts"][-1]; s = 1 if q[0]-p[0] > .01 or abs(q[0]-p[0]) <= .01 and q[1] < p[1] else -1; b["pts"] = G.beside(b["pts"], e*s)
                out.append((n, b))
        if out: v.pick(self.pdf.add_marks(out), n)
    def flip(self, how):
        """Turn or mirror what is selected about its own middle."""
        v = self.view; n = v.sel_page; ms = [m for m in v.marks(n) if m["xref"] in v.sel and m["type"] != "other"]; old = copy.deepcopy(ms)
        if not ms: return
        b = G.bbox([c for a in ms for c in G.corners(G.bounds(a))]); x, y = b[0]+b[2]/2, b[1]+b[3]/2; m = {"turn": (0, 1, -1, 0, x+y, y-x), "h": (-1, 0, 0, 1, 2*x, 0), "v": (1, 0, 0, -1, 0, 2*y), "left": (0, -1, 1, 0, x-y, x+y), "half": (-1, 0, 0, -1, 2*x, 2*y)}[how]
        for a in ms: rot = a.get("rot", 0); G.transform(a, m); (how not in ("turn", "left", "half") or a.get("cad")) and a.update(rot=rot)
        v.sel = self.pdf.set_marks(n, ms, old)
    def a_calibrate(self, o):
        n, pt, at = o; self.view.calib = False; ar = self.pdf.area_at(n, at); r = form(self, "Set scale", [("d", "That distance is really", "text", "", "25' 6\" or 8 m")]+([] if ar else [("a", "Use for every page", "check", False)]), check=lambda r: None if G.parse_len(r["d"]) else "Type a length such as 25' 6\" or 8 m.")
        if r:
            L = G.parse_len(r["d"]); sc = {"k": L/pt, "sys": "m" if re.search(r"\dm|m$", r["d"].replace(" ", "")) else "ft", "name": "set by hand"}
            if ar: self.pdf.set_area(n, ar, sc); self.say("Scale set for this area.")
            else: self.put_scale(sc, n, r["a"])
        self.run("t:select")
    def put_scale(self, sc, n, every):
        self.busy(lambda: self.pdf.set_scale(sc, range(len(self.pdf)) if every else [n], self.cfg.get("scalebox", True)))
        if sc: self.say("Scale set. The scale box can be dragged anywhere."+(" Every page has one." if every and len(self.pdf) > 1 else ""))
    def a_rescale(self, o):
        n, a = o; ar = a if a["type"] == "scalearea" else next((q for q in self.pdf.areas(n) if q["id"] == a.get("area")), None)
        if not ar: self.view.cur = n; self.c_scale(); return
        r = self.pick_scale("Scale of this area", ar["scale"].get("name"))
        if r and r["s"] == "*": self.measure_known()
        elif r and r["s"]: self.view.sel = self.pdf.set_area(n, ar, G.scale_named(r["s"])); self.say("Scale changed. What is drawn in this area shows its new sizes.")
    def a_scalearea(self, o):
        """A box was dragged around a part of the sheet with its own scale."""
        n, b = o; r = self.pick_scale("Scale of this area", None, [("box", "Add a scale box under it", "check", self.cfg.get("scalebox", True))]); self.run("t:select")
        if not r or not r["s"]: return
        page = self.pdf.scales.get(n); x = self.pdf.add_area(n, b, G.scale_named(r["s"]) or page or {"k": 1/72, "sys": "ft", "name": "set by hand"}, r["box"] and r["s"] != "*"); self.sync(); self.view.pick([x], n)
        if r["s"] == "*": self.measure_known()
        else: self.say("Scale set for this area. What you draw in it measures at its own scale.")
    def pick_scale(self, title, cur, more=(), none=False): return form(self, title, [("s", "Drawing scale", "choice", cur, [("*", "Measure a known distance")]+([("", "No scale (size on paper)")] if none else [])+[s[0] for s in G.SCALES]), *more], text="Pick the scale printed on the drawing, or measure something whose size you know. If the sheet was printed smaller or larger than it was drawn, measure a known distance.")
    def measure_known(self): self.run("t:length"); self.view.calib = True; self.say("Draw a line along a distance you know.", 8000)
    def a_menu(self, o): menus.build(self, o[0]).exec(o[1])
    obclip = look_kept = None   # shared by all windows
    def ask(self, title, fields, ok="OK", text="", check=None): return form(self, title, fields, ok, text, check=check)
    def to_clip(self, t): QApplication.clipboard().setText(t); self.say("Copied.")
    def look_for(self, t): self.find.setText(t.strip()[:120]); self.show_panel("search"); self.do_find()
    def mark_box(self, t, n, b): v = self.view; v.add_quads(t, {n: [G.corners(b)]})
    def highlight_in(self, c):
        v = self.view; v.pdf.add_marks([(n, {**v.new({"type": "highlight", "quads": q}, n), "color": c}) for n, q in v.sel_quads().items()]); v.textsel = []; v.viewport().update()
    def copy_picture(self):
        v = self.view; n, b = v.ob["page"], v.ob["box"]; p = min(self.pdf.pictures(n), key=lambda q: sum(abs(x-y) for x, y in zip(q["box"], b)), default=None)
        if p: QApplication.clipboard().setImage(QImage.fromData(self.pdf.doc.extract_image(p["xref"])["image"])); self.say("Copied.")
    def picked_marks(self): v = self.view; return [m for m in v.marks(v.sel_page) if m["xref"] in v.sel and m["type"] != "other"]
    def another(self, a):
        """A copy that stands on its own."""
        b = {k: q for k, q in copy.deepcopy(a).items() if k not in ("xref", "lock", "cloud")}; b["id"] = uuid.uuid4().hex[:12]; return b
    def marks_to_pages(self):
        v = self.view; n = v.sel_page; ms = [a for a in self.picked_marks() if a["type"] not in menus.FIXED+("picture",)]; r = ms and form(self, "Copy to other pages", [("p", "Pages", "text", "all", "1-3, 7 or all")], "Copy", "The copies go in the same place on each page.", check=self.chk)
        if not r: return
        P = [p for p in ranges(r["p"], len(self.pdf)) if p != n]
        if P: self.pdf.add_marks([(p, self.another(a)) for p in P for a in ms]); self.say(f"Copied to {len(P)} page{'s' if len(P) != 1 else ''}.")
        else: self.say("Choose at least one other page.")
    def wear_look(self, ms):
        old = [a for a in ms if a["type"] not in menus.PLAIN]; new = [menus.wear(copy.deepcopy(a), Window.look_kept) for a in old]; [G.grow(a) for a in new if a["type"] in ("text", "callout")]
        if new: self.view.sel = self.pdf.set_marks(self.view.sel_page, new, old); self.sync_opts()
    def keep_look(self, a): t = ("cad:"+{"ellipse": "circle", "polyline": "poly"}.get(a["type"], a["type"])) if a.get("cad") else a["type"]; self.cfg["styles"].setdefault(SAME.get(t, t), {}).update(menus.look_of(a)); self.save_cfg(); self.say("New ones will look like this.")
    def lock_marks(self, on):
        v = self.view; old = self.picked_marks(); new = copy.deepcopy(old); [a.update(lock=True) if on else a.pop("lock", None) for a in new]; new and setattr(v, "sel", self.pdf.set_marks(v.sel_page, new, old)); self.sync(); self.say("Locked. It can't be moved or deleted until you unlock it." if on else "Unlocked.")
    def settle_marks(self): v = self.view; s, v.sel = v.sel, []; k = self.pdf.settle(v.sel_page, s); self.sync(); self.say("Now part of the page. Edit object can still move it." if k else "This one can't be made part of the page.")
    def change_link(self, n, l):
        r = form(self, "Link", [("u", "Web address", "text", l.get("uri") or "", "https://"), ("p", "Or page number", "int", l["page"]+1 if l.get("page", -1) >= 0 and not l.get("uri") else 0, (0, len(self.pdf)))], check=lambda r: None if r["u"].strip() or r["p"] else "Type a web address or a page number.")
        if r: u = r["u"].strip(); self.pdf.drop_link(n, l["xref"]); self.pdf.add_link(n, l["box"], uri=(u if re.match(r"\w+:", u) else "https://"+u) if u else None, page_to=r["p"]-1); len(self.pdf.past) > 1 and self.pdf.past.pop()

    # ------------------------------------------------------------ edit commands
    def c_undo(self): self.pdf.undo()
    def c_redo(self): self.pdf.redo()
    def c_copy(self):
        v = self.view
        if v.ob:
            n = v.ob["page"]; L = v.things(n); Window.obclip = {**self.busy(lambda: self.pdf.lift(n, L, v.ob["ops"])), "page": n, "pdf": self.pdf}; self.cfg["clip"] = None; t = "\n".join(L.units[i]["text"] for i in L.words(v.ob["ops"])); t and QApplication.clipboard().setText(t); self.say("Copied."); return
        if v.sel: Window.obclip = None; self.cfg["clip"] = [{k: q for k, q in m.items() if k not in ("xref", "lock")} for m in copy.deepcopy(v.marks(v.sel_page)) if m["xref"] in v.sel and m["type"] not in ("other", "picture", "scalebox", "scalearea")]; self.say("Copied." if self.cfg["clip"] else "This item can't be copied.")
        elif v.textsel: QApplication.clipboard().setText(v.sel_text()); self.say("Copied.")
    def c_cut(self):
        v = self.view; had = len(v.sel); self.c_copy()
        if v.ob: v.delete_picked()
        elif had and self.cfg.get("clip"): v.delete_picked()
    def c_paste(self):
        c = Window.obclip; n = self.view.cur
        if c: self.paste_any(n, same=not (c["page"] == n and c["pdf"] is self.pdf), step=c["page"] == n and c["pdf"] is self.pdf)
        elif self.cfg.get("clip"): self.paste_at(n)
        elif not QApplication.clipboard().image().isNull(): b = QBuffer(); b.open(QIODevice.WriteOnly); QApplication.clipboard().image().save(b, "PNG"); key, w, h = self.pdf.add_image(bytes(b.data())); self.arm("picture", {"key": key, "w": w, "h": h}); self.say("Click where the picture goes.")
    def paste_any(self, n, x=None, y=None, same=False, step=False):
        """Put back what was copied last: at a point, or where it was on its own page."""
        c = Window.obclip; v = self.view
        if not c:
            if self.cfg.get("clip"): self.paste_at(n, x, y, same)
            return
        b = c["box"]; w, h = self.pdf.size(n); at = [b[0], b[1]] if same or x is None else [x-b[2]/2, y-b[3]/2]
        if step: at = [at[0]+14, at[1]+14]
        at = [min(max(0, at[0]), max(0, w-b[2])), min(max(0, at[1]), max(0, h-b[3]))] if not same else at; self.run("t:object"); k = len(v.things(n).ops); self.busy(lambda: self.pdf.place_things(n, c, (1, 0, 0, 1, at[0]-b[0], at[1]-b[1]))); v.take(n, [i for i in range(k, len(v.things(n).ops))])
    def paste_at(self, n, x=None, y=None, same=False):
        C = copy.deepcopy(self.cfg["clip"]); b = G.bbox([c for a in C for c in G.corners(G.bounds(a))]); w, h = self.pdf.size(n); dx, dy = (0, 0) if same else (x-b[0], y-b[1]) if x is not None else (12, 12); dx = min(max(-b[0], dx), w-b[0]-b[2]) if b[2] < w else 0; dy = min(max(-b[1], dy), h-b[1]-b[3]) if b[3] < h else 0
        if any(m["type"] == "notes" for m in self.view.marks(n)): C = [a for a in C if a["type"] != "notes"]
        if not C: self.say("This page has a notes box already."); return
        new = {a["id"]: uuid.uuid4().hex[:12] for a in C if a.get("id")}
        for a in C: G.transform(a, (1, 0, 0, 1, dx, dy)); a["id"] = new.get(a.get("id")) or uuid.uuid4().hex[:12]; a.get("cloud") and a.update(cloud=new.get(a["cloud"]))
        xs = self.pdf.add_marks([(n, a) for a in C]); self.cfg["clip"] = C; self.view.set_tool("select"); self.view.pick(xs, n)
    def c_all(self):
        v = self.view
        if v.tool == "object" and not v.sel: v.take(v.cur, sorted(i for o in v.things(v.cur).objects if not o["big"] for i in o["ops"])); return
        if v.sel: v.pick([m["xref"] for m in v.marks(v.sel_page)], v.sel_page)
        else: v.textsel = [(v.cur, i) for i in range(len(v.words(v.cur)))]; v.viewport().update()
    def c_addpic(self):
        f = QFileDialog.getOpenFileName(self, "Choose a picture", self.folder(), "Pictures (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.gif)")[0]
        if f: key, w, h = self.pdf.add_image(open(f, "rb").read()); self.arm("picture", {"key": key, "w": w, "h": h})
    def c_replace(self):
        r = form(self, "Find and replace", [("f", "Find", "text", self.find.text()), ("n", "Replace with", "text"), ("c", "Match capitals", "check"), ("p", "Pages", "text", "all")], "Replace all", "The old words are removed from the file and the new ones put in their place.", check=lambda r: "Type the words to find." if not r["f"] else self.chk(r))
        if r: k = self.busy(lambda: self.pdf.replace_all(r["f"], r["n"], r["c"], ranges(r["p"], len(self.pdf)))); self.say(f"Replaced {k} place{'s' if k != 1 else ''}." if k else "Those words were not found.")
    def c_spelling(self):
        from .spellbox import SpellBox
        b = SpellBox(self, self.view)
        if b.step(): b.exec()
        self.view.hits = []; self.view.refresh(); self.say(b.report())
    def do_find(self):
        t = self.find.text().strip(); v = self.view
        if not v: return
        if v.hits and getattr(v, "found", "") == (t, self.pdf.rev): self.step_hit(1); return
        v.hits = [(n, q) for n in range(len(self.pdf)) for q in self.pdf.find(t, n)] if t else []; v.found = (t, self.pdf.rev); v.hit = -1; self.slist.clear()
        for i, (n, q) in enumerate(v.hits[:2000]): b = G.bbox(q); W = v.words(n); near = [w for w in W if abs(w[0][1]+w[0][3]/2-b[1]-b[3]/2) < b[3]*.5 and b[0]-120 < w[0][0] < b[0]+b[2]+140]; it = QListWidgetItem(f"Page {n+1}\n"+(" ".join(w[1] for w in sorted(near, key=lambda w: w[0][0]))[:110] or t)); it.setData(Qt.UserRole, i); self.slist.addItem(it)
        if v.hits: self.show_panel("search"); v.hit = next((i for i, h in enumerate(v.hits) if h[0] >= v.cur), 0)-1; self.step_hit(1)
        elif t: self.found.setText("None"); self.put_floats(); scan = not any(self.pdf.doc[n].get_text().strip() for n in range(min(5, len(self.pdf)))); self.say("Not found. These pages look scanned, so run OCR first." if scan else "Not found.")
        v.viewport().update()
    def step_hit(self, k):
        v = self.view
        if v and v.hits: self.show_hit((v.hit+k) % len(v.hits)); self.slist.setCurrentRow(v.hit)
        elif v: self.do_find()
    def show_hit(self, i): v = self.view; v.hit = i; n, q = v.hits[i]; v.show_box(n, G.bbox(q)); self.found.setText(f"{i+1} of {len(v.hits)}"); self.put_floats()
    def c_attach(self):
        f = QFileDialog.getOpenFileName(self, "Attach a file", self.folder())[0]
        if f:
            with self.pdf.change("Attach file"): n = os.path.basename(f); have = self.pdf.doc.embfile_names(); n = n if n not in have else f"{len(have)+1} {n}"; self.pdf.doc.embfile_add(n, open(f, "rb").read(), filename=n)
            self.show_panel("files")
    def save_attachment(self, name): f = self.ask_save("Save attached file", os.path.basename(name), "All files (*)"); f and write_file(f, self.pdf.doc.embfile_get(name))
    def del_attachment(self):
        i = self.alist.currentItem()
        if i and i.flags() & Qt.ItemIsEnabled:
            with self.pdf.change("Remove attachment"): self.pdf.doc.embfile_del(i.text())
    def c_addmark(self):
        t = self.view.sel_text().replace("\n", " ")[:80]; n = self.view.cur; r = form(self, "Bookmark", [("t", "Name", "text", t or f"Page {n+1}")], "Add")
        if r and r["t"].strip():
            toc = self.pdf.doc.get_toc(); i = next((i for i, x in enumerate(toc) if x[2] > n+1), len(toc)); lv = 1 if i == 0 or i >= len(toc) else min(toc[i][0], toc[i-1][0]+1); toc.insert(i, [lv, r["t"].strip(), n+1]); self.pdf.set_toc(toc); self.show_panel("toc")
    def toc_edit(self, what):
        i = self.toc.currentItem()
        if not i: return
        k = i.data(0, Qt.UserRole)[0]; toc = self.pdf.doc.get_toc(); end = k+1
        while end < len(toc) and toc[end][0] > toc[k][0]: end += 1
        if what == "name": r = form(self, "Rename bookmark", [("t", "Name", "text", toc[k][1])], "Save"); 
        if what == "name":
            if not r or not r["t"].strip(): return
            toc[k][1] = r["t"].strip()
        elif what == "del": del toc[k:end]
        elif what == "here": toc[k][2] = self.view.cur+1
        elif what == "in" and k: d = min(1, toc[k-1][0]+1-toc[k][0]); [x.__setitem__(0, x[0]+d) for x in toc[k:end]]
        elif what == "out" and toc[k][0] > 1: [x.__setitem__(0, x[0]-1) for x in toc[k:end]]
        elif what == "up":
            p = k-1
            while p >= 0 and toc[p][0] > toc[k][0]: p -= 1
            if p < 0 or toc[p][0] < toc[k][0]: return
            toc = toc[:p]+toc[k:end]+toc[p:k]+toc[end:]
        self.pdf.set_toc(toc)
    def toc_menu(self, p):
        if not self.toc.itemAt(p): return
        m = rounded(QMenu(self))
        for t, c in (("Rename", "name"), ("Point to the page I'm on", "here"), ("Move up", "up"), ("Put inside the one above", "in"), ("Move out a level", "out"), ("Delete", "del")): m.addAction(t).triggered.connect(lambda _=0, c=c: self.toc_edit(c))
        m.exec(self.toc.mapToGlobal(p))

    # ------------------------------------------------------------ panels
    def fill_panel(self):
        if self.doc and self.side.isVisible(): self.mt.start(0 if len(self.pdf) < 60 else 400)
        if not self.doc or not self.panel.isVisible(): return
        k = self.key(); p = self.pdf
        if k == "pages":
            t = self.thumbs; key = (id(self.doc), len(p), tuple(p.sheet(i) for i in range(len(p))))
            if getattr(self, "tkey", None) != key: self.tkey = key; t.clear(); [t.addItem(self.thumb_item(i)) for i in range(len(p))]; t.setCurrentRow(self.view.cur)
            self.tq.start(20)
        elif k == "toc":
            self.toc.clear(); par = {0: self.toc.invisibleRootItem()}
            for i, (lv, t, n) in enumerate(p.doc.get_toc()): q = QTreeWidgetItem([t]); q.setData(0, Qt.UserRole, (i, n)); par[max(x for x in par if x < lv)].addChild(q); par = {x: w for x, w in par.items() if x < lv}; par[lv] = q
            self.toc.expandToDepth(0)
        elif k == "fields":
            self.flist.clear()
            for n in range(len(p)):
                for f in self.view.fields(n): i = QListWidgetItem(icon({"text": "field", "check": "cbox", "radio": "radio", "combo": "drop", "list": "listbox", "button": "button", "sign": "signfield"}.get(f["kind"], "field")), f["name"]+(f": {f['value']}" if f["value"] and f["kind"] in ("text", "combo", "list") else "")); i.setData(Qt.UserRole, (n, f["box"])); self.flist.addItem(i)
            self.none(self.flist, "This file has no form fields.")
        elif k == "sigs":
            self.glist.clear()
            for s in self.doc.sigs or []:
                ic, c = {"good": ("check", "#1b8a3a"), "unsure": ("warn", "#b7791f"), "bad": ("cross", "#d92d3a")}[s["state"]]; i = QListWidgetItem(icon(ic, accent=c, ink=c), f"{s['name']}\n"+(f"{s['when'].astimezone():%m/%d/%Y %I:%M %p}\n" if s["when"] else "")+s["text"]); i.setData(Qt.UserRole, s); i.setToolTip("Click for details"); self.glist.addItem(i)
            self.none(self.glist, "Press Check to look at the signatures in this file." if p.signed() and self.doc.sigs is None else "This file has no digital signatures.")
        elif k == "files": self.alist.clear(); [self.alist.addItem(QListWidgetItem(icon("attach"), n)) for n in p.doc.embfile_names()]; self.none(self.alist, "No files are attached.")
        elif k == "layers":
            self.lpan.fill(p.layers(), p.layer)
    def none(self, w, t):
        if not w.count(): i = QListWidgetItem("" if w is self.mlist else t); i.setFlags(Qt.NoItemFlags); w is self.mlist and i.setData(CARD, {"icon": icon("comments", 20, "faint", "faint"), "body": t}); w.addItem(i)
    # layers
    def add_usual(self): self.pdf.add_layers(layers.USUAL); self.draw_on(layers.USUAL[0])
    def draw_on(self, name):
        """What is drawn from here on goes on this layer."""
        p = self.pdf
        if name and not dict((k, on) for k, on, _ in p.layers()).get(name, True): p.show_layers({name: True})
        p.layer = name; self.fill_panel(); self.sync_opts(); self.say(f"What you draw now goes on {name}." if name else "What you draw now goes on no layer.")
    def name_layer(self, old=None):
        """Add a layer, or give one another name. -> its name"""
        if not self.view: return None
        have = [k for k, *_ in self.pdf.layers()]; r = form(self, "Rename layer" if old else "New layer", [("n", "Name", "text", old or "", "Such as Supply or Demolition")], "Save" if old else "Add", check=lambda r: "Type a name." if not r["n"].strip() else "There is already a layer with this name." if r["n"].strip() in have and r["n"].strip() != old else None)
        if not r or r["n"].strip() == old: return None
        n = r["n"].strip(); old and self.pdf.rename_layer(old, n); old or (self.pdf.add_layers([n]), self.draw_on(n)); return n
    def drop_layer(self, name):
        if sure(self, "Delete layer", f"The layer {name} is deleted. What is on it stays in the file and always shows.", "Delete"): self.pdf.drop_layer(name)
    def layer_menu(self, name):
        m = menus.Menu(self); on, out = next((o, q) for k, o, q in self.pdf.layers() if k == name); m.add("edit", "Draw on this layer", lambda: self.draw_on(name), tick=self.pdf.layer == name); m.line(); m.add("eye", "Show", lambda: self.pdf.show_layers({name: not on}), tick=on); m.add("eye", "Show only this layer", lambda: self.pdf.show_layers({k: k == name for k, *_ in self.pdf.layers()})); m.add("print", "Print", lambda: self.pdf.print_layer(name, not out), tick=out)
        m.line(); v = self.view; mine = [a["xref"] for a in v.marks(v.cur) if a["layer"] == name]; m.add("select", "Select what's on it on this page", lambda: (v.set_tool("select"), v.pick(mine, v.cur)), on=mine); m.line(); m.add("edit", "Rename", lambda: self.name_layer(name)); m.add("trash", "Delete layer", lambda: self.drop_layer(name)); return m
    def to_layer(self, name):
        """Moves what is picked to a layer, or picks the layer to draw on when nothing is."""
        v = self.view
        if name is None: name = self.name_layer(); 
        if name is None: self.sync_opts(); return
        xs = list(v.sel)
        if not xs: self.draw_on(name); return
        self.pdf.put_on_layer(v.sel_page, xs, name); hid = not {k: on for k, on, _ in self.pdf.layers()}.get(name, True); v.sel = [] if hid else xs; self.sync(); self.say(f"Moved to {name or 'no layer'}."+(" That layer is hidden." if hid else ""))
    def c_layers(self): self.show_panel("layers")
    def thumb_size(self, n):
        t = self.thumbs
        if t.iconSize().width() == n: return
        b = QPixmap(2*n, 2*n); b.fill(Qt.transparent); b.setDevicePixelRatio(2); self.blank = QIcon(b); t.setIconSize(QSize(n, n)); self.fit_thumbs(); [(t.item(i).setIcon(self.blank), t.item(i).setData(Qt.UserRole+1, -1)) for i in range(t.count())]; self.tq.start(20)
    def fit_thumbs(self):
        t = self.thumbs; n = t.iconSize().width(); W = t.viewport().width(); g = QSize(max(n+14, W//max(1, W//(n+20))-1), n+36)
        if g != t.gridSize(): t.setGridSize(g); [t.item(i).setSizeHint(QSize(g.width()-2, g.height()-4)) for i in range(t.count())]
    def thumb_item(self, i): no, name = self.pdf.sheet(i); it = QListWidgetItem(self.blank, f"{i+1}   {no}" if no else str(i+1)); name and it.setToolTip(f"{no} {name}".strip()); g = self.thumbs.gridSize(); it.setSizeHint(QSize(g.width()-2, g.height()-4)); it.setData(Qt.UserRole, i); it.setTextAlignment(Qt.AlignHCenter); it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled); it.setData(Qt.UserRole+1, -1); return it
    def draw_thumbs(self):
        if Window.moving or not self.doc or not self.thumbs.isVisible(): return
        t, start = self.thumbs, time.time(); area = t.viewport().rect().adjusted(0, -100, 0, 200); rev = f"{self.pdf.rev} {theme.C['accent']}"
        for i in range(t.count()):
            it = t.item(i)
            if it.data(Qt.UserRole+1) == rev or not t.visualItemRect(it).intersects(area): continue
            if time.time()-start > .04: self.tq.start(15); return
            it.setData(Qt.UserRole+1, rev)
            try:
                k = max(2, self.devicePixelRatioF()); S = t.iconSize().width(); N = int(S*k); w, h = self.pdf.size(i); f = k*(S-14)/max(w, h); pm = self.view.list(i).get_pixmap(matrix=fitz.Matrix(f, f), alpha=0); img = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888); ic = QIcon()
                for how in (QIcon.Normal, QIcon.Selected):
                    im = QPixmap(N, N); im.fill(Qt.transparent); q = QPainter(im); q.setRenderHint(QPainter.Antialiasing); x, y = (N-pm.width)//2, (N-pm.height)//2; R = QRectF(x, y, pm.width, pm.height); q.setPen(Qt.NoPen)
                    for j in range(5, 0, -1): q.setBrush(QColor(24, 34, 66, 13)); q.drawRoundedRect(R.adjusted(-j, -j+2, j, j+2), j, j)
                    q.drawImage(x, y, img)
                    if how == QIcon.Selected: q.setBrush(Qt.NoBrush); q.setPen(QPen(QColor(theme.C["accent"]), 3*k)); q.drawRoundedRect(R.adjusted(-2.5*k, -2.5*k, 2.5*k, 2.5*k), 3*k, 3*k)
                    q.end(); im.setDevicePixelRatio(k); ic.addPixmap(im, how)
                it.setIcon(ic)
            except Exception as e: self.log(e)
    def drop_thumbs(self, ns, at):
        t, N = self.thumbs, len(self.pdf); rest = [i for i in range(N) if i not in ns]; k = sum(i < at for i in rest); order = rest[:k]+ns+rest[k:]
        if order == list(range(N)): return
        self.view.finish_edit(); self.view.close_field(); pics = [t.item(i).icon() for i in range(N)]; new = self.pdf.move_pages(ns, at); [t.item(i).setIcon(pics[o]) for i, o in enumerate(order)]
        t.blockSignals(True); t.clearSelection(); t.setCurrentItem(t.item(new[0]), QItemSelectionModel.NoUpdate); [t.item(i).setSelected(True) for i in new]; t.blockSignals(False); self.view.go(new[0]); self.view.fit and self.view.set_fit(self.view.fit); t.scrollToItem(t.item(new[0])); self.say(f"Page {ns[0]+1} is now page {new[0]+1}. Ctrl+Z puts it back." if len(ns) == 1 else f"{len(ns)} pages moved. Ctrl+Z puts them back.")
    def fill_marks(self):
        if not self.doc: return
        at = self.mlist.verticalScrollBar().value(); self.mlist.clear(); f = self.mfilter.text().lower(); last = -1
        for n in range(len(self.pdf)):
            for a in self.view.marks(n):
                if (a.get("cad") or a["type"] in ("scalebox", "scalearea", "symbol")) and not a.get("note"): continue  # drawing, not a comment
                ty = a["type"]; name = a.get("kind") if ty == "other" else NAMES.get(ty, ty); body = " ".join(x for x in (a.get("text") or G.measured(a), a.get("note")) if x)[:400]; when = (a.get("at_time") or "")[:16]
                try: t = datetime.datetime.fromisoformat(when); when = f"{t:%b} {t.day}{f', {t.year}' if t.year != datetime.date.today().year else ''}, {t.hour%12 or 12}:{t:%M %p}"
                except ValueError: when = when.replace("T", " ")
                meta = ", ".join(x for x in (a.get("author"), when) if x)
                if f and f not in f"{name} {body} {meta}".lower(): continue
                if n != last: g = QListWidgetItem(); g.setFlags(Qt.NoItemFlags); g.setData(CARD, {"group": f"Page {n+1}"}); self.mlist.addItem(g); last = n
                c = a.get("color") or "icon"; c = "#d9a400" if QColor(c).lightness() > 125 and QColor(c).hue() in range(40, 65) else c; i = QListWidgetItem(); i.setData(CARD, {"icon": icon({"ink": "sign", "picture": "image", "other": "note", "text": "textbox"}.get(ty, ty), 20, c, c), "head": name, "body": body, "meta": meta}); i.setData(Qt.UserRole, (n, a["xref"])); self.mlist.addItem(i)
        self.none(self.mlist, "No comments match." if f else "Markups you add will be listed here."); self.mlist.verticalScrollBar().setValue(at)
    def drop_mark(self, k): n, x = k; self.view.pick([], n); self.pdf.remove_marks(n, [x]); self.say("Comment deleted. Undo brings it back.")
    def mark_of(self, i): n, x = i.data(Qt.UserRole); return n, next(a for a in self.view.marks(n) if a["xref"] == x)
    def to_mark(self, i):
        if not i.data(Qt.UserRole): return
        n, a = self.mark_of(i); self.view.set_tool("select"); self.view.show_box(n, G.bounds(a)); self.from_list = (a["xref"],); self.view.pick([a["xref"]], n)

    # ------------------------------------------------------------ pages
    def picked_pages(self):
        s = sorted(i.data(Qt.UserRole) for i in self.thumbs.selectedItems()) if self.thumbs.isVisible() and self.thumbs.count() == len(self.pdf) else []; return s if len(s) > 1 or s == [self.view.cur] else [self.view.cur]
    def ask_pages(self, title, ok, text="", extra=()):
        r = form(self, title, [("p", "Pages", "text", say(self.picked_pages()), "1-3, 7 or all"), *extra], ok, text, check=self.chk); return (ranges(r["p"], len(self.pdf)), r) if r else (None, None)
    def c_insblank(self):
        n = self.view.cur; w, h = self.pdf.size(n); o = paper(self, "Add a blank page", "Add page", n, len(self.pdf), (round(w/72, 2), round(h/72, 2)))
        if o: self.pdf.insert_blank(o["at"], o["w"], o["h"], o["n"]); self.view.go(o["at"]); self.say(f"Added {o['n']} blank page{'s' if o['n'] > 1 else ''}.")
    def c_insfile(self):
        fs = QFileDialog.getOpenFileNames(self, "Insert pages from", self.folder(), ANY)[0]
        if fs: self.to_pdfs(fs, self.insert_all)
    def insert_all(self, L):
        out = fitz.open(); names = []; sc = {}
        for f, data in L: s = fitz.open(stream=data, filetype="pdf"); sc.update({k+len(out): v for k, v in page_scales(s).items()}); names += [(os.path.basename(f), k) for k in range(len(s))]; forms.join(out, s)
        r = run_box(InsertBox(self, Source(out, names=names), ranges, self.view.cur, len(self.pdf)))
        if not r: return
        q = Pdf(data=out.tobytes()); q.scales = sc; self.pdf.insert_pdf(fitz.open(stream=q.extract(r["ns"], r["c"], r["t"]), filetype="pdf"), r["at"]); self.view.go(r["at"]); self.say(f"{len(r['ns'])} page{'s' if len(r['ns']) > 1 else ''} inserted.")
    def open_pdfs(self):
        """Every open PDF, in every window, in the order of the tabs."""
        D = [w.body.widget(i) for w in self.ALL for i in range(1, w.body.count())]; [(d.view.finish_edit(), d.view.close_field()) for d in D]   # what is still being typed counts too
        return [d.pdf for d in D]
    def c_insopen(self):
        L = [p for p in self.open_pdfs() if p is not self.pdf]
        if not L: self.say("Open the other PDF first. Then come back to this tab and choose its pages.", 7000); return
        S = [Source(p.doc, p.name) for p in L]; r = run_box(InsertBox(self, S[0], ranges, self.view.cur, len(self.pdf), S))
        if r: q = L[r["s"]]; self.pdf.insert_pdf(fitz.open(stream=q.extract(r["ns"], r["c"], r["t"]), filetype="pdf"), r["at"]); self.view.go(r["at"]); self.say(f"{len(r['ns'])} page{'s' if len(r['ns']) > 1 else ''} added from {q.name}.")
    def here(self): return Source(self.pdf.doc, self.pdf.name)
    def write_files(self, L, marks="keep", turn=0):
        """Make several files in a folder. -> the folder, or None"""
        d = QFileDialog.getExistingDirectory(self, "Choose a folder for the new files", self.folder())
        if not d: return None
        there = [f for f, _ in L if os.path.exists(os.path.join(d, f))]
        if there and not sure(self, "Replace files?", f"{there[0]} is already in that folder."+(f" So are {len(there)-1} more of the new files." if len(there) > 1 else ""), "Replace"): return None
        self.busy(lambda: [write_file(os.path.join(d, f), self.pdf.extract(ns, marks, turn)) for f, ns in L]); return d
    def c_delpages(self):
        r = run_box(DeleteBox(self, self.here(), ranges, self.picked_pages(), self.view.cur))
        if not r: return
        ns = r["ns"]
        if r["s"]:
            f = self.ask_save("Save the pages", f"{self.stem()} pages {say(ns)}.pdf", PDFS)
            if not f: return
            write_file(f if f.lower().endswith(".pdf") else f+".pdf", self.pdf.extract(ns))
        self.pdf.delete_pages(ns); self.say(f"Deleted {len(ns)} page{'s' if len(ns) > 1 else ''}. Undo brings {'them' if len(ns) > 1 else 'it'} back.")
    def c_extract(self):
        r = run_box(ExtractBox(self, self.here(), ranges, self.picked_pages(), self.view.cur, self.stem()))
        if not r: return
        L, ns, pdf = r["files"], r["ns"], self.pdf; made = None
        if r["as"] == "tab": q = Pdf(data=pdf.extract(ns, r["c"], r["t"]), name=L[0][0]); q.dirty = True
        elif r["as"] == "one":
            made = self.ask_save("Save the extracted pages", L[0][0], PDFS)
            if not made: return
            made = made if made.lower().endswith(".pdf") else made+".pdf"; write_file(made, pdf.extract(ns, r["c"], r["t"]))
        elif not self.write_files(L, r["c"], r["t"]): return
        if r["d"]: pdf.delete_pages(ns)
        if r["as"] == "tab": self.add_doc(q); self.sync()
        elif made and r["o"]: self.open_path(made)
        self.say("Opened in a new tab. Save to keep it." if r["as"] == "tab" else f"Saved {len(L)} new file{'s' if len(L) > 1 else ''}.")
    def c_split(self):
        r = run_box(SplitBox(self, self.here(), ranges, self.view.cur, self.stem()))
        if not r: return
        d = self.write_files(r["files"], r["c"])
        if d: r["o"] and QDesktopServices.openUrl(QUrl.fromLocalFile(d)); self.say(f"Made {len(r['files'])} file{'s' if len(r['files']) > 1 else ''}.")
    def read_words(self, p, text):
        """[(words, width, height)] of every page, or None when it was stopped"""
        N = len(p); out = []; bar = QProgressDialog(text, "Cancel", 0, N, self); bar.setWindowTitle(p.name); bar.setWindowModality(Qt.WindowModal); bar.setMinimumDuration(600)
        for n in range(N):
            bar.setValue(n)
            if bar.wasCanceled(): return None
            out.append((p.words(n), *p.size(n)))
        bar.setValue(N); bar.deleteLater(); return out
    def c_sheets(self):
        p = self.pdf; N = len(p); words = self.read_words(p, "Reading the title blocks")
        if words is None: return
        r = run_box(SheetBox(self, self.here(), ranges, self.view.cur, words, [p.sheet(n) for n in range(N)]))
        if not r: return
        c = self.busy(p.name_sheets, r["names"], r["toc"], r["links"]); k = sum(1 for q in r["names"] if q[0]); self.page_label(); self.say(f"Named {k} sheet{'s' if k != 1 else ''}"+(f" and made {c} link{'s' if c != 1 else ''}. Click one to go to its sheet." if c else ". No mentions of other sheets were found." if r["links"] else "."))
    def c_reppages(self):
        f = QFileDialog.getOpenFileName(self, "Take the new pages from", self.folder(), PDFS)[0]
        if not f: return
        s = fitz.open(stream=open(f, "rb").read(), filetype="pdf")   # read whole, so the file on disk stays free
        if s.needs_pass: raise Locked()
        r = run_box(ReplaceBox(self, self.here(), Source(s, os.path.basename(f)), ranges, self.picked_pages(), self.view.cur))
        if r: ns = ranges(r["n"], len(self.pdf)); self.pdf.replace_pages(ns, s, r["ns"], r["k"], r["t"]); self.view.go(ns[0]); self.say(f"Replaced {len(ns)} page{'s' if len(ns) > 1 else ''}.")
    def c_duplicate(self): self.pdf.duplicate(self.picked_pages())
    def c_movepages(self):
        r = run_box(MoveBox(self, self.here(), ranges, self.picked_pages(), self.view.cur))
        if r: new = self.pdf.move_pages(r["ns"], r["at"]); self.view.go(new[0]); self.view.set_fit(self.view.fit)
    def c_reverse(self): self.pdf.order_pages(list(range(len(self.pdf)))[::-1])
    def c_rotL(self): self.pdf.rotate(self.picked_pages(), -90)
    def c_rotR(self): self.pdf.rotate(self.picked_pages(), 90)
    def c_uncrop(self): ns, _ = self.ask_pages("Remove crop", "Remove"); ns and self.pdf.uncrop(ns)
    def c_flatten(self):
        if sure(self, "Flatten", "Markups and form fields become part of the page. They can no longer be changed one by one.", "Flatten"): self.pdf.flatten()
    def c_header(self):
        c = self.cfg.get("hf", {}); T_ = [("tl", "Top left"), ("tc", "Top middle"), ("tr", "Top right"), ("bl", "Bottom left"), ("bc", "Bottom middle"), ("br", "Bottom right")]; r = form(self, "Header and footer", [(k, t, "text", c.get(k, "Page {page} of {pages}" if k == "bc" and not c else "")) for k, t in T_]+[("size", "Text size", "int", c.get("size", 9), (4, 60)), ("color", "Color", "color", "#1c1c1c"), ("p", "Pages", "text", "all"), ("x", "Take the current header and footer off", "check")], "Apply", "You can use {page}, {pages}, {date} and {file}.", check=self.chk)
        if not r: return
        if r["x"]: self.say("Removed." if self.pdf.undress("PMhf", "header") else "There was no header to remove."); return
        self.cfg["hf"] = {k: r[k] for k in ("tl", "tc", "tr", "bl", "bc", "br", "size")}; self.pdf.header(r, ranges(r["p"], len(self.pdf)))
    def c_bates(self):
        r = form(self, "Bates numbering", [("prefix", "Before the number", "text", "", "PM-"), ("start", "Start at", "int", 1), ("digits", "Digits", "int", 6, (1, 12)), ("suffix", "After the number", "text"), ("at", "Where", "choice", "br", [("bl", "Bottom left"), ("bc", "Bottom middle"), ("br", "Bottom right"), ("tl", "Top left"), ("tr", "Top right")]), ("size", "Text size", "int", 10, (4, 60)), ("p", "Pages", "text", "all")], "Number pages", "This takes the place of any header or footer added before.", check=self.chk)
        if r: r[r["at"]] = "{bates}"; self.pdf.header(r, ranges(r["p"], len(self.pdf)))
    def c_watermark(self):
        r = form(self, "Watermark", [("text", "Words", "text", "DRAFT"), ("color", "Color", "color", "#e0232e"), ("o", "Strength (percent)", "int", 18, (3, 100)), ("diagonal", "Corner to corner", "check", True), ("under", "Behind the page contents", "check"), ("p", "Pages", "text", "all"), ("x", "Take the current watermark off", "check")], "Apply", check=self.chk)
        if r and r["x"]: self.say("Removed." if self.pdf.undress("PMwm", "watermark") else "There was no watermark made by this program.")
        elif r and r["text"].strip(): r["op"] = r["o"]/100; self.pdf.watermark(r, ranges(r["p"], len(self.pdf)))
    def c_background(self):
        r = form(self, "Background", [("c", "Color", "color", "#fff8e0"), ("p", "Pages", "text", "all"), ("x", "Take the current background off", "check")], "Apply", check=self.chk)
        if r and r["x"]: self.pdf.undress("PMbg", "background")
        elif r: self.pdf.background(r["c"], ranges(r["p"], len(self.pdf)))

    # ------------------------------------------------------------ measuring and lists
    def c_scale(self):
        n = self.view.cur; a = next((q for q in self.pdf.areas(n) if self.view.sel == [q["xref"]] and self.view.sel_page == n), None)
        if a: self.a_rescale((n, a)); return
        r = self.pick_scale("Set scale", self.pdf.scales.get(n, {}).get("name"), [("a", "Use for every page", "check", False)], True)
        if r and r["s"] == "*": self.measure_known()
        elif r: self.put_scale(G.scale_named(r["s"]), n, r["a"])
    def c_csv(self):
        import csv, io
        f = self.ask_save("Export list", self.stem()+" markups.csv", "Spreadsheet (*.csv)")
        if not f: return
        o = io.StringIO(); w = csv.writer(o); w.writerow(["Page", "Type", "Text", "Comment", "Measured", "Layer", "Author", "Date"]); safe = lambda s: "'"+s if s[:1] in "=+-@" and s else s
        for n in range(len(self.pdf)):
            for a in [m for m in self.view.marks(n) if m["type"] not in ("scalebox", "scalearea")]: w.writerow([n+1, a.get("kind") or a.get("name") or NAMES.get(a["type"], a["type"]), safe(a.get("text") or ""), safe(a.get("note") or ""), G.measured(a), safe(a.get("layer") or ""), safe(a.get("author") or ""), (a.get("at_time") or "").replace("T", " ")])
        write_file(f, o.getvalue().encode("utf-8-sig")); self.say("List saved. It opens in Excel.")
    def pick_pdf(self, title):
        f = QFileDialog.getOpenFileName(self, title, self.folder(), PDFS)[0]
        if not f: return None
        return next((p for p in self.open_pdfs() if p.path and os.path.normcase(os.path.abspath(p.path)) == os.path.normcase(os.path.abspath(f))), None) or self.load_pdf(f)
    def c_compare(self):
        if self.jobs: self.say("Another job is still running."); return
        b = CompareBox(self, self.pdf if self.pdf and not self.pdf._cat("PMCompare") else None); r = run_box(b)
        if not r: return
        d = tempfile.mkdtemp(prefix="pm-"); spec = {"task": "compare", "a": os.path.join(d, "a.pdf"), "b": os.path.join(d, "b.pdf"), "out": os.path.join(d, "compare.pdf"), **r}
        for k, s in (("a", "old"), ("b", "new")): write_file(spec[k], b.side[s].doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE))
        name = f"{os.path.splitext(r['names'][1])[0]} compared.pdf"
        def done(f):
            import shutil; data = open(f, "rb").read(); shutil.rmtree(d, ignore_errors=True); q = Pdf(data=data, name=name); q.dirty = True; self.add_doc(q); self.sync(); self.say(json.loads(q._cat("PMCompare"))["total"], 9000)
        self.job(spec, "Comparing", done)
    # a comparison has a bar to go from change to change, and to look at one version alone
    def changes(self):
        """[(page, mark)] in reading order, without the spots that changed on most sheets"""
        p = self.pdf; k = (id(p), p.rev)
        if getattr(self, "ckey", None) != k: self.ckey = k; self.clist = [(n, a) for n in range(len(p)) for a in sorted((a for a in self.view.marks(n) if a.get("cmp") and a["cmp"] != "repeat"), key=lambda a: (round(G.bounds(a)[1]/60), G.bounds(a)[0]))] if p._cat("PMCompare") else []
        return self.clist
    def sync_compare(self):
        on = bool(self.doc) and bool(self.pdf._cat("PMCompare")); self.cmp.setVisible(on)
        if not on: return
        L = self.changes(); v = self.view; i = next((i for i, (n, a) in enumerate(L) if n == v.sel_page and v.sel == [a["xref"]]), None); self.cmp_t.setText(f"Change {i+1} of {len(L)}" if i is not None else f"{len(L)} change{'s' if len(L) != 1 else ''}" if L else "No changes"); [b.setEnabled(bool(L)) for b in self.cmp_b]; S = {k: o for k, o, _ in self.pdf.layers()}; [b.setChecked(S.get(k, False)) for k, b in self.cmp_v.items()]
    def step_change(self, k):
        L = self.changes()
        if not L: return
        v = self.view; i = next((i for i, (n, a) in enumerate(L) if n == v.sel_page and v.sel == [a["xref"]]), None)
        if i is None: i = next((i for i, (n, _) in enumerate(L) if n >= v.cur), 0) if k > 0 else next((i for i in range(len(L)-1, -1, -1) if L[i][0] <= v.cur), len(L)-1)
        else: i = (i+k) % len(L)
        n, a = L[i]; b = G.bounds(a); w, h = v.viewport().width(), v.viewport().height(); W, H = self.pdf.size(n); fit = min(w/W, h/H)/UNIT*.95; v.set_tool("select"); v.set_zoom(max(fit, min(2, w*.45/UNIT/b[2], h*.45/UNIT/b[3]))); v.show_box(n, b); self.from_list = (a["xref"],); v.pick([a["xref"]], n); self.sync_compare()
    def c_nextchange(self): self.step_change(1)
    def c_prevchange(self): self.step_change(-1)
    def show_version(self, k): self.pdf.show_layers({q: q == k for q in compare.VIEWS}); self.sync_compare()

    # ------------------------------------------------------------ forms
    def c_detect(self):
        items = [(n, o) for n in range(len(self.pdf)) for o in self.pdf.detect_fields(n)]
        if not items: self.say("No blank lines or boxes were found."); return
        if sure(self, "Find fields", f"Found {len(items)} places that look like form fields. Add them? You can move or delete any of them after.", "Add fields"): self.busy(self.pdf.add_fields, items); self.run("t:fields"); self.show_panel("fields")
    def c_reset(self): self.pdf.reset_form()
    def c_exportform(self):
        f = self.ask_save("Export form data", self.stem()+" data.csv", "Spreadsheet (*.csv);;JSON (*.json)")
        if f: self.write_rows(f, [(self.pdf.name, self.pdf.form_values())]); self.say("Form data saved.")
    def write_rows(self, f, rows):
        import csv, io
        if f.endswith(".json"): write_file(f, json.dumps(rows[0][1], indent=1).encode()); return
        ks = list(dict.fromkeys(k for _, v in rows for k in v)); o = io.StringIO(); w = csv.writer(o); w.writerow(["File"]+ks); safe = lambda s: "'"+s if re.match(r"[=@]|[+-](?![\d.])", s) else s; [w.writerow([n]+[safe(str(v.get(k, ""))) for k in ks]) for n, v in rows]; write_file(f, o.getvalue().encode("utf-8-sig"))
    def c_importform(self):
        import csv
        f = QFileDialog.getOpenFileName(self, "Import form data", self.folder(), "Form data (*.csv *.json)")[0]
        if not f: return
        if f.endswith(".json"): v = json.load(open(f, encoding="utf-8-sig"))
        else: v = next(csv.DictReader(open(f, encoding="utf-8-sig", newline="")), {})
        k = self.pdf.fill_values(v); self.say(f"Filled in {k} fields." if k else "No field names matched.")
    def c_formsheet(self):
        fs = QFileDialog.getOpenFileNames(self, "Choose the filled-in forms", self.folder(), PDFS)[0]
        if not fs: return
        f = QFileDialog.getSaveFileName(self, "Save the sheet", os.path.join(self.folder(), "Form answers.csv"), "Spreadsheet (*.csv)")[0]
        if f: self.write_rows(f, [(os.path.basename(p), Pdf(path=p).form_values()) for p in fs]); self.say(f"Collected {len(fs)} forms.")

    # ------------------------------------------------------------ protecting and signing
    def c_password(self):
        r = form(self, "Password", [("a", "Password to open", "password"), ("b", "Type it again", "password"), ("o", "Password to change permissions (optional)", "password"), ("pr", "Allow printing", "check", True), ("cp", "Allow copying text", "check", True), ("ed", "Allow changes", "check", True)], "Save a protected copy", "Keep the password somewhere safe. A lost password can't be recovered.", check=lambda r: "The two passwords are not the same." if r["a"] != r["b"] else "Type a password." if not r["a"] and not r["o"] else "Limits on printing, copying or changes need the second password." if not all((r["pr"], r["cp"], r["ed"])) and not r["o"] else None)
        if not r: return
        f = self.ask_save("Save protected copy", self.stem()+" protected.pdf", PDFS)
        if f: perm = fitz.PDF_PERM_ACCESSIBILITY | (fitz.PDF_PERM_PRINT | fitz.PDF_PERM_PRINT_HQ if r["pr"] else 0) | (fitz.PDF_PERM_COPY if r["cp"] else 0) | (fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_ANNOTATE | fitz.PDF_PERM_FORM | fitz.PDF_PERM_ASSEMBLE if r["ed"] else 0); write_file(f, self.pdf.data(password=r["a"], owner=r["o"] or None, perm=perm)); self.say("The protected copy is saved. The file you have open is unchanged.", 7000)
    def c_nopassword(self):
        if not self.pdf.protected: self.say("This file has no password."); return
        self.pdf.new_pw = ""; self.pdf.dirty = True; self.sync(); self.say("The password comes off when you save.")
    def c_redactfind(self):
        r = form(self, "Find and mark", [("t", "Words to remove", "text", self.find.text())], "Mark all")
        if not r or not r["t"].strip(): return
        L = [(n, self.view.new({"type": "redact", "quads": [q], "color": "#000000"}, n)) for n in range(len(self.pdf)) for q in self.pdf.find(r["t"].strip(), n)]
        if L: self.pdf.add_marks(L); self.say(f"Marked {len(L)} places. Check them, then press Apply.")
        else: self.say("Those words were not found.")
    def c_redactgo(self):
        k = sum(m["type"] == "redact" for n in range(len(self.pdf)) for m in self.view.marks(n))
        if not k: self.say("Mark something with Redact first."); return
        if sure(self, "Apply redactions", f"Remove what is under {k} mark{'s' if k > 1 else ''}? Text, pictures and lines there are taken out of the file. Once you save, they can't be brought back.", "Remove"): self.busy(self.pdf.apply_redactions); self.say("Removed. Save under a new name to keep your original.", 7000)
    def c_sanitize(self):
        if sure(self, "Clean file", "This removes hidden information: author and title details, attached files, scripts, and thumbnails.", "Clean"): self.pdf.sanitize(); self.say("Hidden information removed.")
    def digital_id(self):
        """-> a loaded signer, or None"""
        from . import sign
        ids = [p for p in self.cfg["ids"] if os.path.exists(p)]; own = self.busy(sign.windows_ids); last = self.cfg.get("id"); keys = [o["key"] for o in own]+ids; how = last if last in keys else keys[0] if keys else "new"; need = lambda k: k not in ("new", "file") and not k.startswith("win:")
        r = form(self, "Digital ID", [("i", "Sign with", "choice", how, [(o["key"], ("Card: " if o["card"] else "Windows: ")+f"{o['name']}, {o['by']}") for o in own]+[(p, os.path.basename(p)) for p in ids]+[("file", "Use an ID file I have (.pfx or .p12)"), ("new", "Make a new digital ID")]), ("p", "Password, for ID files", "password")], "Next", "Plug in your smart card or USB token first and it will be listed here. Windows will ask for its PIN when you sign. An ID made in this program is not confirmed by an outside authority, so other people's programs will show the signer as not verified.", check=lambda r: "Type the password for this ID." if need(r["i"]) and not r["p"] else None)
        if not r: return
        if r["i"].startswith("win:"): self.cfg["id"] = r["i"]; self.save_cfg(); return sign.windows_signer(next(o for o in own if o["key"] == r["i"])["der"], int(self.winId()))
        path, pw = r["i"], r["p"]
        if path == "file":
            path = QFileDialog.getOpenFileName(self, "Choose your digital ID", "", "Digital ID (*.pfx *.p12)")[0]
            if not path: return
            if not pw:
                q = form(self, "Digital ID", [("p", "Password", "password")]); pw = q["p"] if q else None
                if pw is None: return
        if path == "new":
            q = form(self, "Make a digital ID", [("n", "Your name", "text", self.author()), ("o", "Company", "text"), ("e", "Email (optional)", "text"), ("p", "Choose a password", "password"), ("q", "Type it again", "password")], "Make ID", check=lambda q: "Type your name." if not q["n"].strip() else "Use a password of at least 6 characters." if len(q["p"]) < 6 else "The two passwords are not the same." if q["p"] != q["q"] else None)
            if not q: return
            d = os.path.join(self.home, "ids"); os.makedirs(d, exist_ok=True); path = os.path.join(d, re.sub(r"[^\w .-]", "_", q["n"].strip())+".pfx"); i = 2
            while os.path.exists(path): path = re.sub(r"( \d+)?\.pfx$", f" {i}.pfx", path); i += 1
            pw = q["p"]; self.busy(sign.make_id, path, pw, q["n"].strip(), q["o"].strip(), q["e"].strip())
        s = sign.load(path, pw); self.cfg["id"] = path; self.cfg["ids"] = [path]+[x for x in self.cfg["ids"] if x != path]; self.save_cfg(); return s
    def c_certsign(self): self.sign_with_id()
    def sign_with_id(self, field=None):
        from . import sign
        try: s = self.digital_id()
        except ValueError as e: self.say(str(e)); return
        if not s: return
        r = form(self, "Sign", [("w", "Reason (optional)", "text"), ("t", "Add a trusted timestamp (needs the internet)", "check", self.cfg.get("stamp_time", True)), ("c", "Certify: allow only form filling and signing after this", "check")], "Sign and save", ("The signature goes in the field you clicked. " if field else "The signature goes at the bottom left of the page you are on. ")+"The signed file is saved as a new file. A timestamp proves when you signed. Only a fingerprint of the signature is sent for it, never your file.")
        if not r: return
        self.cfg["stamp_time"] = r["t"]; self.save_cfg()
        f = self.ask_save("Save signed file", self.stem()+" signed.pdf", PDFS)
        if not f: return
        p = self.pdf; n = self.view.cur; w, h = p.size(n); page = p.doc[n]; k = self.view.k(n); b = G.bbox([G.app(p.M(page), c) for c in G.corners([24*k, h-84*k, 210*k, 60*k])]); data = p.current(); pw = p.new_pw if p.new_pw is not None else p.keep_pw
        go = lambda clock: self.busy(lambda: sign.sign(data, s, field, n, (b[0], b[1], b[0]+b[2], b[1]+b[3]), r["w"].strip(), certify=r["c"], pdf_password=pw, clock=clock))
        try:
            try: out = go(sign.timestamper(self.cfg.get("tsa") or sign.TSA) if r["t"] else None)
            except Exception as e:
                if not sign.no_time(e): raise
                self.log(e)
                if not sure(self, "No timestamp", "The timestamp service could not be reached, so nothing has been signed yet. Sign without a timestamp? The time will then come from this PC.", "Sign without it"): return
                out = go(None)
        except sign.CardError as e: self.say("Nothing was signed." if str(e) == "cancel" else str(e), 7000); return
        write_file(f, out); self.say("Signed and saved."); i = next((i for i in range(1, self.body.count()) if self.body.widget(i).pdf.path == f), None)
        if i: self.body.widget(i).pdf.dirty = False; self.close_doc(i)
        self.open_path(f) if not pw else self.add_doc(Pdf(path=f, password=pw)); self.c_checksign()
    def aside(self, f, *a):
        """Run something that may wait on the internet, and keep the window alive meanwhile."""
        got = {}; loop = QEventLoop()
        def go():
            try: got["v"] = f(*a)
            except BaseException as e: got["e"] = e
        t = threading.Thread(target=go, daemon=True); k = QTimer(); k.timeout.connect(lambda: t.is_alive() or loop.quit()); k.start(30); QApplication.setOverrideCursor(Qt.WaitCursor); t.start()
        try: loop.exec(QEventLoop.ExcludeUserInputEvents)
        finally: k.stop(); QApplication.restoreOverrideCursor()
        if "e" in got: raise got["e"]
        return got["v"]
    def trust(self): from . import sign; return sign.Trust(self.home)
    def c_checksign(self):
        from . import sign
        d = self.doc; p = d.pdf; p.signed() and self.say("Checking the signatures."); d.sigs = self.aside(sign.check, p.raw, self.trust(), p.keep_pw); S = d.sigs; self.show_panel("sigs"); n = sum(s["state"] == "good" for s in S)
        if p.dirty and S: self.say("You have changed this file since opening it. The check covers the saved version.")
        elif not S: self.say("This file has no digital signatures.")
        else: self.say("The signature is good." if n == len(S) == 1 else f"All {n} signatures are good." if n == len(S) else "Read the notes beside the signature." if len(S) == 1 else f"{n} of {len(S)} signatures are good. Read the notes beside the others.")
    def show_sig(self, i):
        """Everything known about one signature, and a way to trust who signed."""
        from . import sign
        s = i.data(Qt.UserRole)
        if not s: return
        fix = s["fix"] if s["ok"] else None; c = sign.cert(fix) if fix else None; own = fix and (not s["chain"] or fix == s["chain"][0])
        r = form(self, s["name"], [(str(n), k, "label", v) for n, (k, v) in enumerate(([("Reason", s["reason"])] if s["reason"] else [])+[m for m in s["more"] if m[1]])], ("Trust this signer" if own else "Trust "+sign.who(c)) if fix else "Close", s["text"], no="Close")
        if r is None or not fix: return
        if sure(self, "Trust this signer" if own else "Trust this authority", f"{'Signatures made with this ID' if own else 'Everyone whose ID was issued by '+sign.who(c)} will show as confirmed on this PC. First compare this fingerprint with one you got another way, such as by phone or from the {'signer' if own else 'agency'}'s own website:\n\n{sign.spell(fix)}", "Trust"): self.trust().add(fix); self.c_checksign()
    def add_authority(self, parent):
        from . import sign
        f = QFileDialog.getOpenFileName(parent, "Choose a certificate file", "", "Certificates (*.cer *.crt *.pem *.der *.p7b *.p7c *.zip)")[0]
        if not f: return
        try: L = sign.read_certs(f)
        except Exception as e: self.log(e); L = []
        T = self.trust(); have = T.roots(); tops = [d for d in L if sign.selfmade(sign.cert(d))]; new = [d for d in tops if d not in have]
        if not tops: tell(parent, "Trusted authorities", "No top-level authority was found in that file. Choose the root certificate, which is often named Root CA."); return
        if not new: tell(parent, "Trusted authorities", "You already trust what is in that file."); return
        if sure(parent, "Trust this authority" if len(new) == 1 else f"Trust {len(new)} authorities", "Compare each fingerprint with the one on the authority's own website before you go on.\n\n"+"\n\n".join(sign.who(sign.cert(d))+"\n"+sign.spell(d) for d in new[:8])+(f"\n\nand {len(new)-8} more" if len(new) > 8 else ""), "Trust"): [T.add(d) for d in new]; [T.add(d, False) for d in L if d not in tops]
    def c_trusted(self):
        Authorities(self, self.trust(), self.add_authority).exec()
        if self.doc and self.doc.sigs: self.c_checksign()

    # ------------------------------------------------------------ background jobs: OCR and conversion
    def job_text(self): return self.jobs[0]["text"] if self.jobs else ""
    def job(self, spec, text, done, data=None):
        d = tempfile.mkdtemp(prefix="pm-"); src = os.path.join(d, "in.pdf")
        if data is not None:
            with open(src, "wb") as f: f.write(data)
            spec["file"] = src
        spec.setdefault("out", os.path.join(d, "out.json")); j = os.path.join(d, "job.json"); json.dump(spec, open(j, "w", encoding="utf-8")); p = QProcess(self); o = {"p": p, "text": text, "stop": False, "err": ""}; self.jobs.append(o); p.setWorkingDirectory(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); exe = sys.executable
        if exe.lower().endswith("pythonw.exe"): exe = exe[:-5]+".exe"
        def read():
            for l in bytes(p.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
                m = re.match(r"P (\d+) (\d+)", l)
                if m: self.prog.setMaximum(int(m[2])); self.prog.setValue(int(m[1])); o["text"] = f"{text}: page {min(int(m[1])+1, int(m[2]))} of {m[2]}"; self.status.setText(o["text"]); self.put_floats()
                if l.startswith("E "): o["err"] = l[2:]
        def end(code, *_):
            if o not in self.jobs: return
            read(); self.jobs.remove(o); self.sync(); import shutil
            try:
                if o["stop"]: self.say("Stopped.")
                elif code: self.log(RuntimeError(o["err"]+bytes(p.readAllStandardError()).decode("utf-8", "replace")[-1500:])); self.say("That did not work: "+(o["err"] or "the job ended early")[:200])
                else: done(spec["out"])
            except Exception as e: self.log(e); self.say("That did not work: "+str(e)[:200])
            finally: shutil.rmtree(d, ignore_errors=True)
        p.readyReadStandardOutput.connect(read); p.finished.connect(end); p.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and end(1)); self.working(text); p.start(exe, ["-m", "pmpdf.worker", j])
    def stop_job(self):
        for o in list(self.jobs): o["stop"] = True; o["p"].kill()
    def c_ocr(self):
        if self.jobs: self.say("Another job is still running."); return
        N = len(self.pdf); langs = sorted(f[:-12] for f in os.listdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tessdata")) if f.endswith(".traineddata")); r = form(self, "Recognize text (OCR)", [("p", "Pages", "text", "all"), ("s", "Skip pages that already have text", "check", True)]+([("l", "Language", "choice", "eng", langs)] if len(langs) > 1 else []), "Start", "This reads scanned pages so you can search, copy and highlight the words. How the pages look does not change.", check=self.chk)
        if not r: return
        d, rev = self.doc, self.pdf.rev
        def done(out):
            res = {int(k): v for k, v in json.load(open(out, encoding="utf-8")).items() if v["words"]}
            if d not in [self.body.widget(i) for i in range(1, self.body.count())]: return
            if d.pdf.rev != rev and len(d.pdf) != N: self.say("The pages changed while the text was being read. Please run OCR again."); return
            if not res: self.say("No new text was found on those pages."); return
            self.busy(d.pdf.add_ocr, res); self.say(f"Done. Read {sum(len(v['words']) for v in res.values())} words on {len(res)} page{'s' if len(res) > 1 else ''}.")
        self.job({"task": "ocr", "pages": ranges(r["p"], N), "skip": r["s"], "lang": r.get("l", "eng")}, "Reading text", done, self.pdf.data(password="", garbage=0))
    def convert(self, k):
        if self.jobs: self.say("Another job is still running."); return
        name, filt, ext = {"word": ("Word", "Word document (*.docx)", ".docx"), "excel": ("Excel", "Excel workbook (*.xlsx)", ".xlsx"), "ppt": ("PowerPoint", "PowerPoint (*.pptx)", ".pptx"), "images": ("pictures", "PNG picture (*.png);;JPEG picture (*.jpg);;TIFF picture (*.tif)", ".png"), "text": ("text", "Text (*.txt)", ".txt")}[k]
        r = form(self, f"Export to {name}", [("p", "Pages", "text", "all")]+([("d", "Sharpness (dots per inch)", "int", 200, (36, 600))] if k == "images" else []), "Next", {"word": "Text, tables and pictures are rebuilt for editing. Simple pages come out closest. Drawings are kept as pictures.", "excel": "Each page becomes a sheet laid out like the page, with real numbers you can add up. Schedules on large drawings get their own sheets.", "ppt": "Each page becomes a slide with words you can edit."}.get(k, ""), check=self.chk)
        if not r: return
        f = self.ask_save(f"Export to {name}", self.stem()+ext, filt)
        if not f: return
        f = f if os.path.splitext(f)[1] else f+ext
        def done(out):
            if k != "images" and sure(self, "Export finished", f"{os.path.basename(out)} is ready.", "Open it"): QDesktopServices.openUrl(QUrl.fromLocalFile(out))
            elif k == "images": self.say("Pictures saved.")
        self.job({"task": k, "pages": ranges(r["p"], len(self.pdf)), "out": f, "dpi": r.get("d", 200)}, f"Exporting to {name}", done, self.with_words(k, ranges(r["p"], len(self.pdf))))
    def with_words(self, k, P):
        """The file to export, with typed text boxes made part of the pages of a copy so their words come along."""
        d = self.pdf.data(password="", garbage=0); L = [(n, [a["xref"] for a in self.pdf.marks(n) if a["type"] in ("text", "callout", "notes")]) for n in P] if k != "images" else []
        if not any(m for _, m in L): return d
        c = Pdf(data=d)
        for n, _ in L:
            m = [a["xref"] for a in c.marks(n) if a["type"] in ("text", "callout", "notes")]; m and c.settle(n, m)
        return c.data(garbage=0)
    def c_shrink(self):
        r = form(self, "Reduce file size", [("q", "Pictures", "choice", "150", [("200", "Good for printing (200 dpi)"), ("150", "Balanced (150 dpi)"), ("96", "Smallest, for email (96 dpi)")])], "Reduce")
        if r: a, b = self.busy(self.pdf.shrink, int(r["q"]), 60 if r["q"] == "96" else 75); self.say(f"{a/1e6:.2f} MB is now {b/1e6:.2f} MB. Save to keep it." if b < a*.98 else "This file is already about as small as it can be.", 8000)

    # ------------------------------------------------------------ making PDFs
    def c_new(self):
        o = paper(self, "New blank PDF", "Create")
        if o: d = fitz.open(); [d.new_page(width=o["w"], height=o["h"]) for _ in range(o["n"])]; q = self.add_doc(Pdf(data=d.tobytes())); q.view.set_fit("page")
    def c_fromfiles(self): fs = QFileDialog.getOpenFileNames(self, "Choose files", self.folder(), ANY)[0]; fs and self.make_pdf(fs)
    def make_pdf(self, fs):
        def done(L):
            for f, (name, data) in zip(fs, L): q = Pdf(data=data, name=os.path.splitext(os.path.basename(f))[0]+".pdf"); q.dirty = True; self.add_doc(q); self.sync()
        self.to_pdfs(fs, done)
    def c_fromclip(self):
        im = QApplication.clipboard().image()
        if im.isNull(): self.say("Copy a picture first."); return
        from .dialogs import png
        self.add_doc(Pdf(data=self.pic_pdf(png(im)), name="Clipboard.pdf")).pdf.dirty = True; self.sync()
    def pic_pdf(self, data, kind=None):
        i = fitz.open(stream=data, filetype=kind or "png"); out = fitz.open("pdf", i.convert_to_pdf()); return out.tobytes(garbage=3, deflate=True)
    def open_as(self, f):
        """This file as it is on screen, when it is open here with changes that are only there."""
        same = lambda a: a and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(f)); return next((p for p in self.open_pdfs() if same(p.path) and p.dirty), None)
    def to_pdfs(self, fs, done):
        """Turn any mix of files into PDFs. Office files need Word, Excel or PowerPoint on this PC."""
        got = {}
        off = [f for f in fs if f.lower().endswith(OFFICE)]; tmp = tempfile.mkdtemp(prefix="pm-") if off else None
        def finish():
            import shutil; bad = [f for f in off if f not in got]; tmp and shutil.rmtree(tmp, ignore_errors=True); self.sync()
            if bad: tell(self, "Office file not converted", "Could not convert: "+", ".join(os.path.basename(f) for f in bad)+".\n\nTurning Word, Excel and PowerPoint files into a PDF uses Microsoft Office, so it has to be installed on this PC.")
            L = [(f, got[f]) for f in fs if f in got]; L and done(L)
        for f in fs:
            if f in off: continue
            e = os.path.splitext(f)[1].lower()
            if e == ".pdf":
                p = self.open_as(f)
                if p: got[f] = p.extract(range(len(p))); self.say(f"{p.name} has changes that aren't saved yet. They come along.", 7000); continue
                d = fitz.open(f)
                if d.needs_pass: raise Locked()
                got[f] = open(f, "rb").read()
            else: got[f] = self.busy(lambda: fitz.open("pdf", fitz.open(f, filetype="txt" if e == ".txt" else None).convert_to_pdf()).tobytes(garbage=3, deflate=True))
        if not off: finish(); return
        ps = os.path.join(tmp, "go.ps1"); lst = os.path.join(tmp, "list.txt"); open(lst, "w", encoding="utf-8-sig").write("\n".join(f"{os.path.abspath(f)}|{os.path.join(tmp, str(i)+'.pdf')}" for i, f in enumerate(off)))
        open(ps, "w", encoding="utf-8-sig").write(r"""param($list)
$w=$null;$x=$null;$p=$null
foreach($l in Get-Content -LiteralPath $list -Encoding UTF8){ $a,$b=$l.Split('|'); $e=[IO.Path]::GetExtension($a).ToLower()
 try {
  if($e -in '.docx','.doc','.rtf'){ if(!$w){$w=New-Object -ComObject Word.Application;$w.Visible=$false;$w.DisplayAlerts=0;$w.AutomationSecurity=3}; $d=$w.Documents.Open($a,$false,$true); $d.ExportAsFixedFormat($b,17); $d.Close($false) }
  elseif($e -in '.xlsx','.xls'){ if(!$x){$x=New-Object -ComObject Excel.Application;$x.Visible=$false;$x.DisplayAlerts=$false;$x.AutomationSecurity=3}; $d=$x.Workbooks.Open($a,0,$true); $d.ExportAsFixedFormat(0,$b); $d.Close($false) }
  else { if(!$p){$p=New-Object -ComObject PowerPoint.Application;$p.AutomationSecurity=3}; $d=$p.Presentations.Open($a,-1,0,0); $d.SaveAs($b,32); $d.Close() }
 } catch { Write-Output $_.Exception.Message }
}
if($w){$w.Quit()}; if($x){$x.Quit()}; if($p){$p.Quit()}
""")
        q = QProcess(self); self.working("Converting with Microsoft Office"); fired = []
        def end(*_):
            if fired: return
            fired.append(1)
            for i, f in enumerate(off):
                p = os.path.join(tmp, f"{i}.pdf")
                if os.path.exists(p): got[f] = open(p, "rb").read()
            finish()
        q.finished.connect(end); q.errorOccurred.connect(lambda e: end()); q.start("powershell.exe", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps, lst])
    def c_combine(self):
        import shutil; tmp = tempfile.mkdtemp(prefix="pm-"); made = {}
        def copy_of(p):   # as it is on screen, with changes that aren't saved yet
            if p not in made: d = os.path.join(tmp, str(len(made))); os.mkdir(d); n = re.sub(r'[\\/:*?"<>|]', " ", p.name); made[p] = os.path.join(d, n if n.lower().endswith(".pdf") else n+".pdf"); write_file(made[p], p.extract(range(len(p))))
            return made[p]
        b = CombineBox(self, "Combine files", [copy_of(self.pdf)] if self.pdf else [], ANY, others=[(p.name, lambda p=p: copy_of(p)) for p in self.open_pdfs()])
        if not b.exec() or not b.files(): shutil.rmtree(tmp, ignore_errors=True); return
        def done(L):
            shutil.rmtree(tmp, ignore_errors=True)
            out = fitz.open(); toc = []
            for f, data in L: s = fitz.open(stream=data, filetype="pdf"); toc.append([1, os.path.splitext(os.path.basename(f))[0], len(out)+1]); toc += [[x[0]+1, x[1], x[2]+len(out)] for x in s.get_toc() if x[2] > 0]; forms.join(out, s)
            out.set_toc(toc); q = Pdf(data=out.tobytes(garbage=3, deflate=True), name="Combined.pdf"); q.dirty = True; self.add_doc(q); self.sync(); self.say(f"Combined {len(L)} files. Save to keep the result.")
        self.to_pdfs(b.files(), done)
    def c_many(self):
        if self.jobs: self.say("Another job is still running."); return
        b = ManyBox(self, [tuple(s) for s in self.cfg["stamps"]]+STAMPS, self.folder(), self.cfg.get("many"), self.author())
        if not run_many(b): return
        j = b.job(); self.cfg["many"] = {"sub": b.sub.isChecked(), "hf": {k: v for k, v in j["header"].items() if k in ("tl", "tc", "tr", "bl", "bc", "br")} if "header" in j else (self.cfg.get("many") or {}).get("hf", {})}; self.save_cfg(); d = tempfile.mkdtemp(prefix="pm-"); f = os.path.join(d, "result.json")
        j["as"] = {}
        for i, q in enumerate(j["files"]):   # a file that is open goes in as it is on screen
            p = self.open_as(q)
            if p: j["as"][q] = os.path.join(d, f"{i}.pdf"); write_file(j["as"][q], p.extract(range(len(p)))); self.say(f"{p.name} has changes that aren't saved yet. They come along.", 7000)
        def done(_):
            res = json.load(open(f, encoding="utf-8")); import shutil; shutil.rmtree(d, ignore_errors=True); q = DoneBox(self, res, j["out"]); self.many_done = res
            if run_many(q): self.open_path(res["made"]) if res.get("made") else QDesktopServices.openUrl(QUrl.fromLocalFile(j["out"]))
        self.job({"task": "many", "result": f, **j}, f"Working on {len(j['files'])} file{'s' if len(j['files']) > 1 else ''}", done)
    def c_sample(self):
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample.pdf"); q = Pdf(data=open(p, "rb").read(), name="Sample drawing and form.pdf"); self.add_doc(q)

    # ------------------------------------------------------------ printing and the rest
    def c_print(self):
        from .printing import PrintBox
        b = self.busy(lambda: PrintBox(self, self.pdf, self.view, ranges))
        if b.exec() != PrintBox.Accepted: return
        self.print_with(b)
    def print_with(self, b):
        to = None
        if not b.printer.currentData():
            to = self.ask_save("Save the printed copy", os.path.splitext(self.pdf.name)[0]+" printed.pdf", PDFS)
            if not to: return
            b.pr.setOutputFileName(to)
        done = b.run(self); self.say("Stopped." if not done else "Saved." if to else "Sent to the printer.")
    def c_mail(self):
        if self.pdf.dirty or not self.pdf.path: self.say("Save the file first, then email it."); return
        s = f"$o=New-Object -ComObject Outlook.Application;$m=$o.CreateItem(0);[void]$m.Attachments.Add('{self.pdf.path.replace(chr(39), chr(39)*2)}');$m.Display()"; p = QProcess(self)
        def end(c, *_): c and (subprocess.Popen(["explorer", "/select,", os.path.normpath(self.pdf.path)]), self.say("Outlook could not be started, so the file's folder was opened. Drag the file into your email.", 8000))
        p.finished.connect(end); p.start("powershell.exe", ["-NoProfile", "-Command", "$ErrorActionPreference='Stop';"+s])
    def c_props(self):
        p = self.pdf; m = p.doc.metadata or {}; when = lambda s: Pdf._when(s).replace("T", " ") or "Not given"; fonts = sorted({f[3].split("+")[-1] for n in range(min(len(p), 60)) for f in p.doc[n].get_fonts()}); size = os.path.getsize(p.path) if p.path and os.path.exists(p.path) else 0
        r = form(self, "Document details", [("title", "Title", "text", m.get("title")), ("author", "Author", "text", m.get("author")), ("subject", "Subject", "text", m.get("subject")), ("keywords", "Keywords", "text", m.get("keywords")), ("a", "File", "label", p.path or "Not saved yet"), ("b", "Pages", "label", f"{len(p)}"+(f", {size/1e6:.2f} MB" if size else "")), ("c", "Made", "label", when(m.get("creationDate"))+(f" with {m['creator']}" if m.get("creator") else "")), ("d", "Fonts", "label", ", ".join(fonts)[:400] or "None"), ("e", "Password", "label", "Yes" if p.protected else "No")], "Save")
        if r and any(r[k] != (m.get(k) or "") for k in ("title", "author", "subject", "keywords")):
            with p.change("Change details"): p.doc.set_metadata({**m, **{k: r[k] for k in ("title", "author", "subject", "keywords")}})
    def c_actual(self): self.view.set_zoom(1.0)
    def c_full(self):
        if self.win.full if self.win else self.isFullScreen(): self.leave_full()
        else:
            self.was_big = self.win.big() if self.win else self.isMaximized()
            if self.win: self.win.full = True
            self.showFullScreen()
    def leave_full(self):
        if self.win: self.win.full = False
        self.showNormal(); getattr(self, "was_big", False) and (self.win.fill() if self.win else self.showMaximized())
    def c_settings(self, section=0):
        b = SettingsWindow(self, section); r = self.ask_settings(b)
        if r is None: return
        if not re.match(r"https?://", r["tsa"]): r["tsa"] = ""
        self.cfg.update(r); self.save_cfg(); spell.S.setup(self.home, r["spell"], r["caps"]); spell.refresh(); [w.use_settings() for w in self.ALL]; b.after and self.run(b.after)
    def ask_settings(self, b): return b.values() if b.exec() == QDialog.Accepted else None
    def pick_theme(self, k): self.cfg["theme"] = k; [w.recolor() for w in self.ALL]
    def use_settings(self):
        """Put the settings to work in this window."""
        c = self.cfg; self.stay.setChecked(bool(c["stay"])); self.snapb.setChecked(c.get("snap", True)); self.gridb.setChecked(bool(c.get("grid"))); self.rt.setInterval(1000*c.get("recover", 30)); self.thumbs.turn = c.get("wheel_thumbs", 1); self.thumb_size(c.get("size_thumbs", 152)); self.fit_rail()
        for i in range(1, self.body.count()): v = self.body.widget(i).view; v.verticalScrollBar().setSingleStep(int(40*c.get("wheel", 1))); v.caches.clear(); v.viewport().update()
        self.sync()
    def c_keys(self): tell(self, "Shortcuts", "Tools: V select, H hand, Z zoom, E edit text, D edit object, U highlight, C cloud, Q callout, N note, T text box, R rectangle, O oval, L line, A arrow, P pencil, M length, S stamp, G sign.\n\nFiles: Ctrl+N new blank PDF, Ctrl+Shift+N add a blank page, Ctrl+O open, Ctrl+S save, Ctrl+Shift+S save as, Ctrl+P print, Ctrl+W close.\n\nEditing: Ctrl+Z undo, Ctrl+Y redo, Ctrl+X cut, Ctrl+C copy, Ctrl+V paste, Ctrl+F find, Ctrl+H replace, F7 spelling, F8 next change when you compare, Delete removes what is selected. Arrow keys nudge it.\n\nView: Ctrl and the mouse wheel zooms, Ctrl+0 fits the page, Ctrl+2 fits the width, F11 full screen, Alt+Left goes back after a click on a link. Click the wheel, then move the mouse up or down to roll through the pages. Click again to stop, or hold the wheel down and let go. Drag a tab out of its row for a second window, or onto another window to put it there.\n\nDrawing to scale: type a size such as 12' 6\" or 10' x 8' while you draw, then press Enter. Hold Shift to keep lines straight, or Alt to turn off snapping for a moment.")
    # new versions, the way Prime's estimating launcher does it: a banner, a window that asks, a restart, then what's new. One updater serves every window.
    up = None; later = told = False; opened = 0; about = None
    @classmethod
    def start_updates(cls, home):
        cls.up = u = Updater(home); cls.later = cls.told = False; cls.about = None; cls.opened = time.monotonic(); u.tidy(); u.changed.connect(lambda: cls.update_ready()); u.said.connect(lambda t: cls.front().say(t, 7000)); return u
    @classmethod
    def look_again(cls, now=False):
        """Called every minute. Looks as often as Settings says, without a restart."""
        c = cls.front().cfg; m = c.get("updates_every", 10)
        if c.get("updates", True) and cls.up and (now or m and cls.up.due(m)): cls.up.look()
    @classmethod
    def update_ready(cls):
        u = cls.up
        if u.state == "ready" and u.o["version"] != cls.about:
            if cls.about: cls.later = cls.told = False   # Not now and Later were about the one before
            cls.about = u.o["version"]
        [w.newer() for w in cls.ALL]
        if u.state == "ready" and not cls.told: cls.told = True; QTimer.singleShot(int(max(0, 5-(time.monotonic()-cls.opened))*1000), lambda: cls.ask_update())
    def newer(self):
        u = Window.up; on = bool(u and u.state == "ready" and not Window.later)
        if on: n = [t for s in u.o["since"] for t in s["notes"]]; self.newsl.setText(f"<b>Version {u.o['version']} is ready.</b> &nbsp;"+(re.split(r"(?<=[.]) ", n[0].replace("*", ""))[0].replace("&", "&amp;").replace("<", "&lt;")+(f" (and {len(n)-1} more)" if len(n) > 1 else "") if n else ""))
        self.news.setVisible(on)
    @classmethod
    def ask_update(cls):
        """Once each time the program opens. It waits while another window asks something or work is under way."""
        w = cls.front(); d = w.doc
        if Window.closing_all or w.isMinimized() or QApplication.activeModalWidget() or QApplication.activePopupWidget() or QApplication.mouseButtons() != Qt.NoButton or w.jobs or quiet() < 1.5 or d and (d.view.editor or d.view.fedit or d.view.drag): QTimer.singleShot(2000, lambda: cls.ask_update()); return
        w.update_now()
    closing_all = False
    def update_later(self): Window.later = True; [w.newer() for w in self.ALL]; self.say("The update waits. It comes up again the next time the program opens, or under Help, Check for updates.", 7000)
    def c_update(self):
        u = Window.up or self.start_updates(self.home); Window.told = True
        if u.state == "ready": self.update_now()
        else: Window.told = u.state != ""; u.look(True)
    def update_now(self):
        u = Window.up
        if u.state != "ready": self.say("A newer version just came out and is downloading. It says so here when it is ready."); return
        if UpdateWindow(self, __version__, u.o).exec() != QDialog.Accepted:
            if not Window.later: self.say("The update waits. Press Update now whenever you like.")
            return
        if u.state != "ready": self.say("A newer version just came out and is downloading. It says so here when it is ready.", 7000); return
        files = self.open_files()
        u.keep(files); self.save_cfg(); Window.closing_all = True
        if not self.c_quit(): Window.closing_all = False; u.forget(); return
        try: u.install()
        except OSError as e: self.log(e); u.forget(); QMessageBox.warning(None, APP, "The update could not be started. Nothing was changed. Open the program again and try once more.")
    def reopen(self, others=False):
        """After an update: the files that were open, on the same pages, and once, what came with it."""
        L = self.up.kept()
        if not L and not others and self.cfg.get("reopen"): L = [(o["path"], o["page"]) for o in self.cfg.get("last", []) if os.path.exists(o["path"])]
        for p, n in L:
            self.open_path(p); d = self.doc
            if d and d.pdf.path and os.path.normcase(d.pdf.path) == os.path.normcase(os.path.abspath(p)): QTimer.singleShot(50, lambda v=d.view, n=n: v.go(n))
        was = self.cfg.get("ver") or ("" if self.fresh else "old")
        if was != __version__: self.cfg["ver"] = __version__; self.save_cfg(); was and QTimer.singleShot(900, lambda: self.after_update(was))
    def after_update(self, was):
        if QApplication.activeModalWidget(): QTimer.singleShot(1500, lambda: self.after_update(was)); return
        s = history(was if was != "old" else None); s and WhatsNew(self, f"Updated to {__version__}", f"What\u2019s new in the {len(s)} versions since {was}." if len(s) > 1 else "Here\u2019s what\u2019s new.", s).exec()
    def show_new(self, ready=False):
        if ready and self.up and self.up.state == "ready": o = self.up.o; WhatsNew(self, f"What\u2019s new in {o['version']}", "Ready to install. Update now puts it in.", o["since"]).exec()
        else: WhatsNew(self, f"What\u2019s new in {__version__}", "Installed on this PC.", history()).exec()
    def c_news(self): self.show_new()
    def c_about(self): tell(self, "About", f"<img src='{ROOT}/logo.png' width=300>\n\n{APP}\nVersion {__version__}\n\nWritten in Python. Your files stay on this PC.\n\nIt uses PyMuPDF and MuPDF (AGPL 3), Tesseract, Qt and PySide6 (LGPL 3), pyHanko, the SCOWL word list, fonts from Google Fonts (OFL and Apache) and other open source parts. Their licenses, and this program's own source code, are in the folder where the program is installed.")
