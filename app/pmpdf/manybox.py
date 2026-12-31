"""The window for working on many files at once, with a preview of the result."""
import datetime, os
import fitz
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
from . import batch
from .engine import Locked, Pdf
from .pagebox import Card, Source, Viewer, combo, many

SPOTS = [("Top right", "tr"), ("Top left", "tl"), ("Bottom right", "br"), ("Bottom left", "bl"), ("Middle", "c")]
CELLS = [("tl", "Top left"), ("tc", "Top middle"), ("tr", "Top right"), ("bl", "Bottom left"), ("bc", "Bottom middle"), ("br", "Bottom right")]


class ManyBox(QDialog):
    def __init__(self, win, stamps, folder="", kept=None, author=""):
        super().__init__(win); k = kept or {}; self.setWindowTitle("Many files at once"); room = win.screen().availableSize(); self.resize(min(1120, room.width()-40), min(760, room.height()-60)); self.author = author; self.stamps = stamps; self.start = folder; self.root = ""; self.out = ""; self.own_out = False; self.open_ = (None, None); self.wait = QTimer(self, singleShot=True, interval=250, timeout=self.draw)
        o = QHBoxLayout(self); o.setContentsMargins(24, 22, 26, 22); o.setSpacing(26); l = QVBoxLayout(); l.setSpacing(12); o.addLayout(l, 1); self.view = Viewer(); self.view.moved.connect(lambda _: self.draw())
        h = QHBoxLayout(); h.setSpacing(8); l.addLayout(h)
        for t, f, tip in (("Choose a folder", self.pick_folder, "Every PDF and picture in it"), ("Add files", self.pick_files, ""), ("Remove", self.drop, "Take the picked files off this list")): b = QPushButton(t); b.setToolTip(tip); b.setAutoDefault(False); b.clicked.connect(lambda _=0, f=f: f()); h.addWidget(b)
        h.addStretch(); self.sub = QCheckBox("Folders inside too"); self.sub.setChecked(k.get("sub", True)); self.sub.toggled.connect(lambda _: self.root and self.use_folder(self.root)); l.addWidget(self.sub)
        t = self.list = QTreeWidget(); t.setHeaderLabels(["File", "Folder"]); t.setRootIsDecorated(False); t.setUniformRowHeights(True); t.setSelectionMode(QTreeWidget.ExtendedSelection); t.setDragDropMode(QTreeWidget.InternalMove); t.setMinimumHeight(150); e = t.header(); e.setFixedHeight(30); e.setStretchLastSection(True); e.setSectionResizeMode(0, QHeaderView.Interactive); e.resizeSection(0, 300); t.setTextElideMode(Qt.ElideMiddle); l.addWidget(t, 2); t.currentItemChanged.connect(lambda *_: (setattr(self.view, "at", 0), self.wait.start())); t.itemChanged.connect(lambda *_: self.refresh()); l.addWidget(self.view, 3)
        side = QWidget(); side.setFixedWidth(404); o.addWidget(side); r = QVBoxLayout(side); r.setContentsMargins(0, 0, 0, 0); r.setSpacing(10); r.addWidget(QLabel("Many files at once", objectName="big")); d = QLabel("Choose what to do to all of them. Your own files stay as they are; the finished copies go in a new folder.", objectName="dim"); d.setWordWrap(True); r.addWidget(d); r.addSpacing(4)
        self.ocr = QCheckBox("Make scanned pages searchable"); self.ocr.setToolTip("Pages that already have words are left alone"); r.addWidget(self.ocr)
        self.stamp = QCheckBox("Stamp"); r.addWidget(self.stamp); self.stampw = QWidget(); g = QGridLayout(self.stampw); g.setContentsMargins(28, 0, 0, 4); g.setSpacing(8); self.s_text = combo([(t, i) for i, (t, _) in enumerate(stamps)]); self.s_at = combo(SPOTS); self.s_pages = combo([("On the first page", "first"), ("On every page", "all")]); g.addWidget(self.s_text, 0, 0, 1, 2); g.addWidget(self.s_at, 1, 0); g.addWidget(self.s_pages, 1, 1); [c.setMinimumWidth(120) for c in (self.s_at, self.s_pages)]; self.s_date = QCheckBox("With your name and today's date"); self.s_date.setChecked(True); g.addWidget(self.s_date, 2, 0, 1, 2); r.addWidget(self.stampw)
        self.head = QCheckBox("Header and footer"); r.addWidget(self.head); self.headw = QWidget(); g = QGridLayout(self.headw); g.setContentsMargins(28, 0, 0, 4); g.setSpacing(8); self.cells = {}
        for i, (c, tip) in enumerate(CELLS): q = QLineEdit(k.get("hf", {}).get(c, "Page {page} of {pages}" if c == "bc" and not k.get("hf") else "")); q.setPlaceholderText(tip); q.setToolTip(tip); q.textChanged.connect(self.refresh); g.addWidget(q, i % 3, i//3); self.cells[c] = q
        q = QLabel("You can use {page}, {pages}, {date} and {file}.", objectName="dim"); g.addWidget(q, 3, 0, 1, 2); r.addWidget(self.headw)
        self.comb = QCheckBox("Combine them into one PDF"); self.comb.setToolTip("In the order of the list, with a bookmark for each file. Drag the files to change the order."); r.addWidget(self.comb); self.combw = QWidget(); g = QHBoxLayout(self.combw); g.setContentsMargins(28, 0, 0, 4); self.c_name = QLineEdit("Combined.pdf"); self.c_name.setToolTip("The name of the new file"); g.addWidget(self.c_name); r.addWidget(self.combw); r.addStretch(1)
        h = QHBoxLayout(); h.setSpacing(8); self.to = QLabel(); self.to.setWordWrap(True); h.addWidget(self.to, 1); b = QPushButton("Change"); b.setAutoDefault(False); b.setToolTip("Choose where the finished files go"); b.clicked.connect(self.pick_out); h.addWidget(b, 0, Qt.AlignTop); r.addLayout(h); self.note = QLabel(); self.note.setWordWrap(True); r.addWidget(self.note)
        bb = QDialogButtonBox(); self.go = bb.addButton("Start", QDialogButtonBox.AcceptRole); self.go.setObjectName("primary"); self.go.setDefault(True); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(lambda: self.problem() or self.accept()); bb.rejected.connect(self.reject); r.addWidget(bb)
        for c in (self.ocr, self.stamp, self.head, self.comb, self.s_date): c.toggled.connect(self.refresh)
        for c in (self.s_text, self.s_at, self.s_pages): c.currentIndexChanged.connect(self.refresh)
        self.c_name.textChanged.connect(self.refresh); self.refresh(); self.draw()
    # ---- the files
    def pick_folder(self): d = QFileDialog.getExistingDirectory(self, "Choose a folder", self.start); d and self.use_folder(d)
    def use_folder(self, d):
        d = os.path.normpath(d); self.root = self.start = d
        if not self.own_out: self.out = os.path.join(d, "Finished")
        self.list.clear(); self.add(batch.collect(d, self.sub.isChecked(), [self.out]))
    def pick_files(self): self.add(QFileDialog.getOpenFileNames(self, "Add files", self.start, "PDFs and pictures (*"+" *".join(batch.KINDS)+")")[0])
    def add(self, fs):
        have = {os.path.normcase(f) for f in self.files(True)}; self.list.blockSignals(True)
        for f in fs:
            f = os.path.normpath(f)
            if os.path.normcase(f) in have: continue
            have.add(os.path.normcase(f)); d = os.path.dirname(f); rel = os.path.relpath(d, self.root) if self.root and os.path.splitdrive(d)[0].lower() == os.path.splitdrive(self.root)[0].lower() else d; it = QTreeWidgetItem([os.path.basename(f), "" if rel == "." else d if rel.startswith("..") else rel]); it.setData(0, Qt.UserRole, f); it.setToolTip(0, f); it.setFlags((it.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsDropEnabled); it.setCheckState(0, Qt.Checked); self.list.addTopLevelItem(it)
        self.list.blockSignals(False)
        if fs and not self.out: self.start = os.path.dirname(os.path.normpath(fs[0])); self.out = os.path.join(self.start, "Finished")
        if self.list.topLevelItemCount() and not self.list.currentItem(): self.list.setCurrentItem(self.list.topLevelItem(0))
        self.refresh()
    def drop(self): [self.list.takeTopLevelItem(self.list.indexOfTopLevelItem(i)) for i in self.list.selectedItems()]; self.refresh()
    def files(self, every=False): L = [self.list.topLevelItem(i) for i in range(self.list.topLevelItemCount())]; return [i.data(0, Qt.UserRole) for i in L if every or i.checkState(0) == Qt.Checked]
    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, "Where should the finished files go?", self.start)
        if d: self.out = os.path.normpath(d); self.own_out = True; self.refresh()
    # ---- the choices
    def job(self):
        j = {"files": self.files(), "root": self.root, "out": self.out, "ocr": self.ocr.isChecked(), "author": self.author}
        if self.stamp.isChecked(): t, c = self.stamps[self.s_text.currentData()]; j["stamp"] = {"text": t, "color": c, "at": self.s_at.currentData(), "pages": self.s_pages.currentData(), "sub": f"{self.author}  {datetime.date.today():%m/%d/%Y}".strip() if self.s_date.isChecked() else ""}
        if self.head.isChecked(): j["header"] = {**{k: q.text() for k, q in self.cells.items()}, "size": 9, "color": "#1c1c1c"}
        if self.comb.isChecked(): n = "".join(" " if c in '\\/:*?"<>|' else c for c in self.c_name.text()).strip(); j["combine"] = n if n.lower().endswith(".pdf") or not n else n+".pdf"
        return j
    def problem(self):
        j = self.job(); n = len(j["files"])
        if not self.list.topLevelItemCount(): return "Choose a folder or add files."
        if not n: return "Tick at least one file."
        if not (j["ocr"] or "stamp" in j or "header" in j or "combine" in j): return "Tick what you want done."
        if "header" in j and not any(j["header"][k].strip() for k, _ in CELLS): return "Type something for the header or footer."
        if "combine" in j and not j["combine"]: return "Type a name for the combined file."
        return ""
    def refresh(self, *_):
        for c, w in ((self.stamp, self.stampw), (self.head, self.headw), (self.comb, self.combw)): w.setVisible(c.isChecked())
        bad = self.problem(); n = len(self.files()); self.to.setText(f"Goes in: {self.out}" if self.out else ""); self.to.setToolTip(self.out); self.note.setText(bad or (f"{many(n, 'file')} become one PDF." if self.comb.isChecked() and n > 1 else f"{many(n, 'file')} ready.")); self.go.setEnabled(not bad); self.wait.start()
    # ---- the picture
    def draw(self):
        it = self.list.currentItem()
        if not it: self.view.show_([], "", 0, "The files you choose show here, with the stamp and header already on them."); return
        f = it.data(0, Qt.UserRole)
        try:
            if self.open_[0] != f: self.open_ = (f, None); self.open_ = (f, batch.load(f))
            p = self.open_[1]
            if p is None: raise Locked()
            n = self.view.at = min(self.view.at, len(p)-1); q = Pdf(data=p.extract([n]), name=p.name); j = self.job(); s = j.get("stamp")
            if s and s["pages"] == "first" and n: j.pop("stamp")
            if s or "header" in j: batch.dress(q, j, n, len(p))
            self.view.show_([Card(Source(q.doc), 0, os.path.basename(f))], f"Page {n+1} of {len(p)}", len(p))
        except Locked: self.view.show_([], "", 0, "This file needs a password, so it will be left out.")
        except Exception: self.view.show_([], "", 0, "This file can't be opened, so it will be left out.")


class DoneBox(QDialog):
    """What became of each file."""
    def __init__(self, win, res, out):
        super().__init__(win); self.setWindowTitle("Many files at once"); L = res["files"]; good = [r for r in L if r["ok"]]; bad = [r for r in L if not r["ok"]]; self.resize(720, 460); v = QVBoxLayout(self); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(12); v.addWidget(QLabel("All done" if not bad else f"{many(len(bad), 'file')} left out", objectName="big")); t = QLabel((f"Combined {many(len(good), 'file')} into {os.path.basename(res['made'])}." if res.get("made") else f"{many(len(good), 'file')} finished.")+f"\nThey are in {out}" if good else "Nothing was made."); t.setWordWrap(True); v.addWidget(t)
        q = self.list = QTreeWidget(); q.setHeaderLabels(["File", "Result"]); q.setRootIsDecorated(False); q.header().setFixedHeight(30); q.header().resizeSection(0, 280); q.setTextElideMode(Qt.ElideMiddle)
        for r in bad+good: i = QTreeWidgetItem([os.path.basename(r["file"]), ("Done. " if r["ok"] else "Left out. ")+r["note"]]); i.setToolTip(0, r["file"]); i.setToolTip(1, r["note"]); q.addTopLevelItem(i)
        v.addWidget(q, 1); bb = QDialogButtonBox(); self.b_open = None
        if good: self.b_open = bb.addButton("Open the combined PDF" if res.get("made") else "Open the folder", QDialogButtonBox.AcceptRole); self.b_open.setObjectName("primary"); bb.accepted.connect(self.accept)
        bb.addButton("Close", QDialogButtonBox.RejectRole); bb.rejected.connect(self.reject); v.addWidget(bb)
