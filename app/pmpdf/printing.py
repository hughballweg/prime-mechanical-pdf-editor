"""The print screen: a live picture of each sheet beside the choices, and the printing itself."""
import math
import fitz
from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPen
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrinterInfo
from PySide6.QtWidgets import QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QProgressDialog, QPushButton, QSpinBox, QToolButton, QVBoxLayout, QWidget
from . import fit, layers
from .icons import icon
from .look import face
from .theme import C

TO_FILE = "Save as a PDF file"
COMMON = [("Letter", 8.5, 11), ("Legal", 8.5, 14), ("Tabloid", 11, 17), ("Arch C", 18, 24), ("Arch D", 24, 36), ("Arch E1", 30, 42), ("Arch E", 36, 48), ("A4", 8.27, 11.69), ("A3", 11.69, 16.54)]
page_size = lambda n, w, h: QPageSize(QSizeF(w*72, h*72), QPageSize.Point, n, QPageSize.FuzzyMatch)
pts = lambda s: (lambda z: (min(z.width(), z.height()), max(z.width(), z.height())))(s.size(QPageSize.Point))
same = lambda a, b: abs(a[0]-b[0]) < 9 and abs(a[1]-b[1]) < 9


class Preview(QWidget):
    def __init__(self, box): super().__init__(); self.box = box; self.setMinimumSize(430, 470); self.cache = {}
    def wheelEvent(self, e): self.box.turn(-1 if e.angleDelta().y() > 0 else 1)
    def paintEvent(self, e):
        q = QPainter(self); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); q.setPen(Qt.NoPen); q.setBrush(QColor(C["soft"])); q.drawRoundedRect(QRectF(self.rect()), 12, 12); b = self.box; S = b.sheets()
        if not S: q.setPen(QColor(C["dim"])); q.setFont(face(15)); q.drawText(self.rect(), Qt.AlignCenter, "Type page numbers such as 1-3, 7."); return
        W, H, area, items = b.sheet(S[min(b.at, len(S)-1)]); k = min((self.width()-56)/W, (self.height()-56)/H); R = QRectF((self.width()-W*k)/2, (self.height()-H*k)/2, W*k, H*k); d = self.devicePixelRatioF()
        for i in range(8, 0, -1): q.setBrush(QColor(24, 34, 66, 7)); q.drawRoundedRect(R.adjusted(-i, -i+3, i, i+3), i, i)
        q.setBrush(Qt.white); q.drawRect(R); q.setClipRect(QRectF(R.x()+area.x()*k, R.y()+area.y()*k, area.width()*k, area.height()*k))
        for n, r in items:
            f = r.width()/b.size(n)[0]*k*d; key = (n, round(f, 4), b.gray.isChecked(), b.marks.isChecked(), b.layers_on())
            if key not in self.cache:
                if len(self.cache) > 40: self.cache.clear()
                pm = b.list(n).get_pixmap(matrix=fitz.Matrix(f, f), colorspace=fitz.csGRAY if key[2] else fitz.csRGB, alpha=0); self.cache[key] = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_Grayscale8 if key[2] else QImage.Format_RGB888).copy()
            q.drawImage(QRectF(R.x()+r.x()*k, R.y()+r.y()*k, r.width()*k, r.height()*k), self.cache[key])


class PrintBox(QDialog):
    def __init__(self, parent, pdf, view, ranges):
        super().__init__(parent); self.pdf, self.view, self.ranges = pdf, view, ranges; self.at = 0; self.copy = {}; self.L = pdf.layers(); self.pr = QPrinter(QPrinter.HighResolution); self.pr.setDocName(pdf.name); self.setWindowTitle("Print"); self.resize(900, 640)
        o = QHBoxLayout(self); o.setContentsMargins(24, 22, 26, 22); o.setSpacing(26); l = QVBoxLayout(); l.setSpacing(10); o.addLayout(l, 1); self.pic = Preview(self); l.addWidget(self.pic, 1); h = QHBoxLayout(); l.addLayout(h); self.b = {}
        def arrow(ic, tip, k): b = QToolButton(); b.setIcon(icon(ic, 18)); b.setToolTip(tip); b.setAccessibleName(tip); b.clicked.connect(lambda: self.turn(k)); return b
        self.count = QLabel(); self.count.setAlignment(Qt.AlignCenter); self.count.setMinimumWidth(120); h.addStretch(); h.addWidget(arrow("left", "Previous sheet", -1)); h.addWidget(self.count); h.addWidget(arrow("right", "Next sheet", 1)); h.addStretch(); self.note = QLabel(objectName="dim"); self.note.setAlignment(Qt.AlignCenter); self.note.setWordWrap(True); self.note.setMinimumHeight(38); l.addWidget(self.note)
        r = QVBoxLayout(); r.setSpacing(14); o.addLayout(r); r.addWidget(QLabel("Print", objectName="big")); g = QFormLayout(); g.setVerticalSpacing(11); g.setHorizontalSpacing(16); r.addLayout(g); combo = lambda L: (lambda c: ([c.addItem(t, k) for t, k in L], c.setMinimumWidth(270), c)[-1])(QComboBox())
        self.names = [i.printerName() for i in QPrinterInfo.availablePrinters()]; self.printer = combo([(n, n) for n in self.names]+[(TO_FILE, None)]); d = QPrinterInfo.defaultPrinterName(); d in self.names and self.printer.setCurrentIndex(self.names.index(d)); g.addRow("Printer", self.printer); self.more = QPushButton("Printer settings", objectName="seg"); self.more.setAutoDefault(False); self.more.clicked.connect(self.native); g.addRow("", self.more)
        c = QHBoxLayout(); self.copies = QSpinBox(); self.copies.setRange(1, 999); c.addWidget(self.copies, 1); self.collate = QCheckBox("Keep sets together"); self.collate.setChecked(True); c.addWidget(self.collate); g.addRow("Copies", c)
        c = QHBoxLayout(); c.setSpacing(8); self.which = combo([("All", "all"), ("This page", "cur"), ("Pages", "some")]); self.which.setMinimumWidth(110); self.pages = QLineEdit(); self.pages.setPlaceholderText("1-3, 7"); c.addWidget(self.which); c.addWidget(self.pages, 1); g.addRow("Pages", c)
        self.paper = QComboBox(); self.paper.setMinimumWidth(270); self.paper.setMaxVisibleItems(18); g.addRow("Paper", self.paper); self.way = combo([("Turn to suit each page", None), ("Portrait", False), ("Landscape", True)]); g.addRow("Direction", self.way)
        c = QHBoxLayout(); c.setSpacing(8); self.fit = combo([("Fit to the paper", "fit"), ("Actual size", "real"), ("Shrink only if too big", "shrink"), ("Custom", "own")]); self.fit.setMinimumWidth(170); self.pct = QSpinBox(); self.pct.setRange(5, 800); self.pct.setValue(100); self.pct.setSuffix(" %"); c.addWidget(self.fit, 1); c.addWidget(self.pct); g.addRow("Size", c)
        self.up = combo([("1", 1), ("2", 2), ("4", 4)]); g.addRow("Pages per sheet", self.up); self.two = combo([("Off", QPrinter.DuplexNone), ("Flip on the long edge", QPrinter.DuplexLongSide), ("Flip on the short edge", QPrinter.DuplexShortSide)]); g.addRow("Two-sided", self.two)
        c = QHBoxLayout(); c.setSpacing(8); self.col, self.gray = QPushButton("Color", objectName="seg"), QPushButton("Black and white", objectName="seg"); grp = QButtonGroup(self)
        for b in (self.col, self.gray): b.setCheckable(True); b.setAutoDefault(False); grp.addButton(b); c.addWidget(b, 1); b.toggled.connect(self.show_)
        self.col.setChecked(True); g.addRow("Ink", c); self.marks = QCheckBox("Print comments and markups"); self.marks.setChecked(True); g.addRow("", self.marks)
        self.lay = combo([("As they show now", "now"), ("All layers", "all"), ("Choose layers", "some")]); self.llist = QListWidget(); self.llist.setFixedHeight(min(150, 34*len(self.L)+10)); self.llist.setSelectionMode(QListWidget.NoSelection)
        for name, on, out in self.L: i = QListWidgetItem(name); i.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled); i.setCheckState(Qt.Checked if on and out else Qt.Unchecked); self.llist.addItem(i)
        if self.L: g.addRow("Layers", self.lay); g.addRow("", self.llist); self.llist.hide(); self.lay.currentIndexChanged.connect(lambda _: (self.llist.setVisible(self.lay.currentData() == "some"), self.show_(), self.isVisible() and (self.layout().activate(), self.resize(self.width(), max(self.height(), self.layout().totalMinimumSize().height())), fit.popup(self)))); self.llist.itemChanged.connect(self.show_)
        r.addStretch()
        bb = QDialogButtonBox(); self.ok = bb.addButton("Print", QDialogButtonBox.AcceptRole); self.ok.setObjectName("primary"); self.ok.setDefault(True); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); r.addWidget(bb)
        self.printer.currentIndexChanged.connect(self.set_printer); self.pages.textEdited.connect(lambda: self.which.setCurrentIndex(2)); self.pages.textChanged.connect(self.reset)
        for w in (self.which, self.up): w.currentIndexChanged.connect(self.reset)
        for w in (self.paper, self.way, self.fit): w.currentIndexChanged.connect(self.show_)
        self.pct.valueChanged.connect(self.show_); self.marks.toggled.connect(self.show_); self.set_printer()
    # -------------------------------------------------- the printer
    def set_printer(self, *_):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            n = self.printer.currentData(); i = QPrinterInfo.printerInfo(n) if n else None; self.pr.setOutputFormat(QPrinter.NativeFormat if n else QPrinter.PdfFormat); n and self.pr.setPrinterName(n); L = [s for s in i.supportedPageSizes() if s.isValid()] if i else []; self.own = not n or bool(i and i.supportsCustomPageSizes()); self.sizes = L or [page_size(*c) for c in COMMON]; self.usual = i.defaultPageSize() if i and i.defaultPageSize().isValid() else self.sizes[0]
            old = self.paper.currentText(); self.paper.blockSignals(True); self.paper.clear(); self.paper.addItem("Match the PDF page", None); seen = set()
            for s in self.sizes:
                a, b = pts(s); t = f"{s.name()}, {a/72:.4g} × {b/72:.4g}" if not any(c.isdigit() for c in s.name()) or len(s.name()) < 4 else s.name()
                if t not in seen: seen.add(t); self.paper.addItem(t, s)
            self.paper.setCurrentIndex(max(0, self.paper.findText(old))); self.paper.blockSignals(False); D = i.supportedDuplexModes() if i else []; self.two.setEnabled(len(D) > 1); self.two.isEnabled() or self.two.setCurrentIndex(0); self.more.setEnabled(bool(n)); self.copies.setEnabled(bool(n)); self.collate.setEnabled(bool(n)); self.ok.setText("Print" if n else "Save")
        finally: QApplication.restoreOverrideCursor()
        self.show_()
    def native(self):
        """Trays, staples and the like live in the printer's own window. What is picked there is kept."""
        self.setup(); d = QPrintDialog(self.pr, self)
        if d.exec() != QPrintDialog.Accepted: return
        n = self.pr.printerName(); self.copies.setValue(self.pr.copyCount()); self.collate.setChecked(self.pr.collateCopies()); k = self.two.findData(self.pr.duplex()); k >= 0 and self.two.setCurrentIndex(k); (self.gray if self.pr.colorMode() == QPrinter.GrayScale else self.col).setChecked(True)
        if n in self.names and n != self.printer.currentData(): self.printer.setCurrentIndex(self.names.index(n))
    def setup(self):
        p = self.pr; p.setCopyCount(self.copies.value()); p.setCollateCopies(self.collate.isChecked()); p.setColorMode(QPrinter.GrayScale if self.gray.isChecked() else QPrinter.Color); self.two.isEnabled() and p.setDuplex(self.two.currentData())
    # -------------------------------------------------- what goes on each sheet
    def size(self, n): return self.pdf.size(n)
    def layers_on(self):
        """The names of the layers that go on paper."""
        k = self.lay.currentData(); return frozenset(self.llist.item(i).text() for i in range(self.llist.count()) if self.llist.item(i).checkState() == Qt.Checked) if k == "some" else frozenset(n for n, on, out in self.L if k == "all" or on and out)
    def list(self, n):
        on, marks = self.layers_on(), self.marks.isChecked()
        areas = any(self.pdf.areas(n))
        if marks and not areas and on == {n for n, o, _ in self.L if o}: return self.view.list(n)
        if marks not in self.copy:  # a copy, so nothing changes on the screen. Without markups, the form answers are kept
            d = self.copy[marks] = fitz.open(stream=self.pdf.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf")
            for p in d: [p.delete_annot(a) for a in list(p.annots() or []) if not marks or '"scalearea"' in d.xref_get_key(a.xref, "PMData")[1]]   # the outline of a scale area is never printed
        d = self.copy[marks]; self.L and layers.show(d, {k: k in on for k, *_ in self.L}); return d[n].get_displaylist()
    def chosen(self):
        k = self.which.currentData(); return list(range(len(self.pdf))) if k == "all" else [self.view.cur] if k == "cur" else (self.ranges(self.pages.text(), len(self.pdf)) or []) if self.pages.text().strip() else []
    def sheets(self): L, k = self.chosen(), self.up.currentData(); return [L[i:i+k] for i in range(0, len(L), k)]
    def paper_for(self, ns):
        s = self.paper.currentData()
        if s is not None: return s
        w, h = self.size(ns[0]); want = (min(w, h), max(w, h)); hit = next((s for s in self.sizes if same(pts(s), want)), None); return hit or (page_size("Custom", want[0]/72, want[1]/72) if self.own else self.usual)
    def layout_for(self, ns):
        s = self.paper_for(ns); w, h = self.size(ns[0]); wide = (w > h) != (len(ns) == 2 or self.up.currentData() == 2); land = self.way.currentData(); land = wide if land is None else land; z = s.size(QPageSize.Point); land = land != (z.width() > z.height()); p = self.pr; p.setPageSize(s); p.setPageOrientation(QPageLayout.Landscape if land else QPageLayout.Portrait); p.setFullPage(True); return s
    def sheet(self, ns):
        """-> paper width, height, the part the printer can reach, [(page, where it lands)], in points"""
        self.layout_for(ns); lay = self.pr.pageLayout(); F = lay.fullRect(QPageLayout.Point); m = lay.minimumMargins() if self.printer.currentData() else QMarginsF(); u = {QPageLayout.Millimeter: 72/25.4, QPageLayout.Inch: 72}.get(lay.units(), 1); A = QRectF(m.left()*u, m.top()*u, F.width()-(m.left()+m.right())*u, F.height()-(m.top()+m.bottom())*u); k = self.up.currentData(); cols, rows = (1, 1) if k == 1 else (2, 2) if k == 4 else (2, 1) if A.width() > A.height() else (1, 2); gap = 0 if k == 1 else 10; cw, ch = (A.width()-gap*(cols-1))/cols, (A.height()-gap*(rows-1))/rows; out = []; how = self.fit.currentData()
        for i, n in enumerate(ns):
            w, h = self.size(n); x, y = A.x()+(i % cols)*(cw+gap), A.y()+(i//cols)*(ch+gap); whole = k == 1 and F.width() > w-1 and F.height() > h-1; best = min(cw/w, ch/h); f = {"fit": best, "real": 1, "shrink": 1 if whole else min(1, best), "own": self.pct.value()/100}[how]
            if k == 1 and how != "fit" and not (how == "shrink" and f < 1): x, y, bw, bh = 0, 0, F.width(), F.height()  # true sizes sit in the middle of the whole sheet
            else: bw, bh = cw, ch
            if how == "fit" and k == 1 and abs(w-F.width()) < 9 and abs(h-F.height()) < 9 and (not self.printer.currentData() or best > .995): f, x, y, bw, bh = 1, 0, 0, F.width(), F.height()
            out.append((n, QRectF(x+(bw-w*f)/2, y+(bh-h*f)/2, w*f, h*f)))
        return F.width(), F.height(), A, out
    # -------------------------------------------------- keeping the picture up to date
    def reset(self, *_): self.at = 0; self.show_()
    def turn(self, k): self.at = max(0, min(len(self.sheets())-1, self.at+k)); self.show_()
    def show_(self, *_):
        if not hasattr(self, "ok"): return
        S = self.sheets(); self.pct.setVisible(self.fit.currentData() == "own"); self.ok.setEnabled(bool(S)); self.pic.update(); self.at = min(self.at, max(0, len(S)-1)); self.count.setText(f"Sheet {self.at+1} of {len(S)}" if S else "")
        if not S: self.note.setText(""); return
        ns = S[self.at]; W, H, A, items = self.sheet(ns); n, r = items[0]; w, h = self.size(n); f = r.width()/w; t = f"{W/72:.4g} × {H/72:.4g} in paper, printed at {f*100:.0f}%"; m = 3
        if any(q.width() > W+m or q.height() > H+m for _, q in items): t += ". The edges will be cut off."
        elif abs(f-1) > .01 and self.pdf.scales.get(n, {}).get("name"): t += f". The {self.pdf.scales[n]['name']} scale won't measure true."
        self.note.setText(t)
    # -------------------------------------------------- printing
    def run(self, parent):
        self.setup(); S = self.sheets(); p = self.pr; again = 1; real = bool(self.printer.currentData()); size = lambda ns: tuple(round(v) for v in pts(self.paper_for(ns)))
        if real and self.copies.value() > 1 and self.collate.isChecked() and len({size(ns) for ns in S}) > 1: again = self.copies.value(); p.setCopyCount(1)
        if real and again == 1 and self.copies.value() > 1 and not p.supportsMultipleCopies(): again = self.copies.value(); p.setCopyCount(1)
        if again > 1: S = S*again if self.collate.isChecked() else [s for s in S for _ in range(again)]
        self.layout_for(S[0]); bar = QProgressDialog("Printing", "Stop", 0, len(S), parent); bar.setWindowTitle("Print"); bar.setWindowModality(Qt.WindowModal); bar.setMinimumDuration(700); q = QPainter(); gray = self.gray.isChecked()
        def start():
            if not q.begin(p): raise RuntimeError("the printer did not start. Check that it is on and connected")
        start()
        try:
            for i, ns in enumerate(S):
                bar.setLabelText(f"Printing sheet {i+1} of {len(S)}"); bar.setValue(i)
                if bar.wasCanceled(): p.abort(); return False
                new = real and i and size(ns) != size(S[i-1])
                if new: q.end()  # another paper size goes as its own print job, because many printers keep the first size for a whole job
                W, H, A, items = self.sheet(ns)
                if new: start()
                elif i: p.newPage()
                dp = p.resolution()/72; q.setClipRect(QRectF(A.x()*dp, A.y()*dp, A.width()*dp, A.height()*dp))
                for n, r in items:
                    w, h = self.size(n); k = r.width()/w; f = min(300/72*k, dp*k, 14000/max(w, h)); y, H_ = 0, math.ceil(h*f); dl = self.list(n)
                    while y < H_:  # in bands, so a big drawing does not fill the memory
                        y1 = min(H_, y+1200); pm = dl.get_pixmap(matrix=fitz.Matrix(f, f), clip=fitz.Rect(0, y/f, w, y1/f), colorspace=fitz.csGRAY if gray else fitz.csRGB, alpha=0); g = k*dp/f; q.drawImage(QRectF(r.x()*dp, r.y()*dp+y*g, pm.width*g, pm.height*g), QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_Grayscale8 if gray else QImage.Format_RGB888)); y = y1
            return True
        finally: q.isActive() and q.end(); bar.close()
