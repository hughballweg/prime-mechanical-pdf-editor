"""The window for comparing two versions of a drawing set: which files, and which sheets go together."""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
from . import compare, sheets
from .pagebox import Card, Source, Viewer, many
from .theme import C


class CompareBox(QDialog):
    def __init__(self, win, new=None, old=None):
        super().__init__(win); self.win = win; self.setWindowTitle("Compare two versions"); room = win.screen().availableSize(); self.resize(min(1140, room.width()-40), min(740, room.height()-60)); self.side = {"old": None, "new": None}; self.read = {}; self.pairs = []; self.live = False
        o = QHBoxLayout(self); o.setContentsMargins(24, 22, 26, 22); o.setSpacing(26); l = QVBoxLayout(); l.setSpacing(10); o.addLayout(l, 1); self.view = Viewer(); self.view.moved.connect(self.step); l.addWidget(self.view, 1)
        side = QWidget(); side.setFixedWidth(430); o.addWidget(side); r = QVBoxLayout(side); r.setContentsMargins(0, 0, 0, 0); r.setSpacing(11); r.addWidget(QLabel("Compare two versions", objectName="big")); t = QLabel("What was removed shows in red, what was added in blue. Each change gets a cloud and a note.", objectName="dim"); t.setWordWrap(True); r.addWidget(t)
        g = QGridLayout(); g.setHorizontalSpacing(10); g.setVerticalSpacing(8); g.setColumnStretch(1, 1); r.addLayout(g); self.name = {}; self.pick = {}
        for i, (k, t) in enumerate((("old", "Older"), ("new", "Newer"))): g.addWidget(QLabel(t), i, 0); n = self.name[k] = QLabel(); g.addWidget(n, i, 1); b = self.pick[k] = QToolButton(objectName="choose"); b.setText("Choose"); b.setPopupMode(QToolButton.InstantPopup); m = QMenu(b); b.setMenu(m); m.aboutToShow.connect(lambda k=k, m=m: self.fill(k, m)); g.addWidget(b, i, 2)
        b = self.b_swap = QPushButton("Swap older and newer"); b.setAutoDefault(False); b.clicked.connect(self.swap); g.addWidget(b, 2, 1, 1, 2, Qt.AlignRight)
        t = self.list = QTreeWidget(); t.setHeaderLabels(["Newer sheet", "Older sheet"]); t.setRootIsDecorated(False); t.setUniformRowHeights(True); t.setTextElideMode(Qt.ElideRight); h = t.header(); h.setFixedHeight(30); h.setStretchLastSection(True); h.setSectionResizeMode(0, QHeaderView.Interactive); h.resizeSection(0, 226); t.setMinimumHeight(150); r.addWidget(t, 1); t.currentItemChanged.connect(lambda *_: self.draw()); t.itemChanged.connect(lambda *_: self.refresh())
        f = QFormLayout(); f.setHorizontalSpacing(12); self.mate = QComboBox(); self.mate.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); self.mate.setMinimumContentsLength(12); self.mate.setToolTip("Change which older sheet the picked one is compared with"); self.mate.activated.connect(self.rematch); f.addRow("Compare it with", self.mate); r.addLayout(f)
        self.only = QCheckBox("Leave out sheets that did not change"); self.only.setChecked(True); r.addWidget(self.only); self.marks = QCheckBox("Compare markups too"); self.marks.setToolTip("Otherwise only the drawings themselves are compared, without comments and markups"); r.addWidget(self.marks); self.note = QLabel(); self.note.setWordWrap(True); r.addWidget(self.note)
        bb = QDialogButtonBox(); self.go = bb.addButton("Compare", QDialogButtonBox.AcceptRole); self.go.setObjectName("primary"); self.go.setDefault(True); bb.addButton("Cancel", QDialogButtonBox.RejectRole); bb.accepted.connect(lambda: self.problem() or self.accept()); bb.rejected.connect(self.reject); r.addWidget(bb); self.put(old, new)
    # ---- the two files
    def fill(self, k, m):
        m.clear(); m.addAction("Choose a file").triggered.connect(lambda: self.from_file(k))
        for i, p in enumerate(self.win.open_pdfs()):
            i or m.addSeparator(); m.addAction(p.name.replace("&", "&&")).triggered.connect(lambda _=0, p=p: self.set(k, p))
    def from_file(self, k): p = self.win.pick_pdf("Choose the older version" if k == "old" else "Choose the newer version"); p and self.set(k, p)
    def set(self, k, p): self.put(*((p, self.side["new"]) if k == "old" else (self.side["old"], p)))
    def swap(self): self.put(self.side["new"], self.side["old"])
    def put(self, old, new):
        for p in (old, new):
            if p is not None and id(p) not in self.read:
                W = self.win.read_words(p, "Reading the sheets")
                if W is None: self.refresh(); return
                F = sheets.find(W); self.read[id(p)] = (p, [p.sheet(n) if p.sheet(n)[0] else (q[0], q[1]) if q else ("", "") for n, q in enumerate(F)], [{w[1] for w in q[0]} for q in W], Source(p.doc, p.name))
        self.side = {"old": old, "new": new}; self.pairs = []; self.live = False; self.list.clear(); self.mate.clear()
        if old is not None and new is not None: self.match()
        self.live = True; self.refresh(); self.draw()
    def names(self, k): return self.read[id(self.side[k])][1]
    def label(self, k, n): no, name = self.names(k)[n]; return f"{no} {name}".strip() or f"Page {n+1}"
    def match(self):
        self.pairs = [list(q) for q in compare.pair(self.names("old"), self.names("new"), self.read[id(self.side["old"])][2], self.read[id(self.side["new"])][2])]; self.mate.addItem("Nothing, it is a new sheet", -1); [self.mate.addItem(self.label("old", i), i) for i in range(len(self.side["old"]))]; self.rows(0)
    def rows(self, at, off=()):
        """off: the pairs somebody left out."""
        live, self.live = self.live, False; self.list.clear()
        for i, j in self.pairs: it = QTreeWidgetItem([self.label("new", j) if j is not None else "Taken out", self.label("old", i) if i is not None else "New sheet"]); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(0, Qt.Unchecked if (i, j) in off else Qt.Checked); [it.setToolTip(c, it.text(c)) for c in (0, 1)]; self.list.addTopLevelItem(it)
        self.list.setCurrentItem(self.list.topLevelItem(at)); self.live = live
    def row(self): return max(0, self.list.indexOfTopLevelItem(self.list.currentItem())) if self.list.currentItem() else 0
    def rematch(self, c):
        """The older sheet moves here. The one that had it, and the one that was here, are left alone."""
        at = self.row(); i = self.mate.itemData(c); i = None if i < 0 else i; j = self.pairs[at][1]
        if j is None: return
        off = {tuple(p) for k, p in enumerate(self.pairs) if k != at and self.list.topLevelItem(k).checkState(0) != Qt.Checked}; was = self.pairs[at][0]
        for p in self.pairs:
            if i is not None and p[0] == i: p[0] = None
        self.pairs[at][0] = i; self.pairs = [p for p in self.pairs if p != [None, None]]
        if was is not None and was != i: self.pairs.append([was, None])
        self.rows(next(k for k, p in enumerate(self.pairs) if p[1] == j), off); self.refresh(); self.draw()
    # ---- the picture and the words
    def step(self, i): self.list.setCurrentItem(self.list.topLevelItem(i))
    def draw(self):
        if not self.pairs: self.view.show_([], "", 0, "Choose the older and the newer version. Their sheets show here side by side."); return
        if not self.list.currentItem(): return
        at = self.row(); i, j = self.pairs[at]; self.view.at = at; S = lambda k: self.read[id(self.side[k])][3]; L = ([Card(S("old"), i, "Older: "+self.label("old", i))] if i is not None else [])+([Card(S("new"), j, "Newer: "+self.label("new", j))] if j is not None else []); self.view.show_(L, f"{at+1} of {len(self.pairs)}", len(self.pairs)); self.mate.setEnabled(j is not None); self.mate.setCurrentIndex(self.mate.findData(-1 if i is None else i) if j is not None else -1)
    def chosen(self): return [tuple(p) for k, p in enumerate(self.pairs) if self.list.topLevelItem(k).checkState(0) == Qt.Checked]
    def problem(self):
        if self.side["old"] is None or self.side["new"] is None: return "Choose the "+("older" if self.side["old"] is None else "newer")+" version."
        if self.side["old"] is self.side["new"]: return "Both are the same file. Choose another version for one of them."
        return "" if self.chosen() else "Tick at least one sheet."
    def refresh(self, *_):
        if not self.live and self.pairs: return
        for k, n in self.name.items(): p = self.side[k]; t = p.name if p is not None else "Not chosen yet"; n.setText(n.fontMetrics().elidedText(t, Qt.ElideMiddle, 250)); n.setToolTip(p.path or t if p is not None else ""); n.setStyleSheet(f"font-weight:600;color:{'#d3202f' if k == 'old' else '#1565c0'}" if p is not None else f"color:{C['dim']}")
        bad = self.problem(); L = self.chosen() if self.pairs else []; both = sum(1 for i, j in L if i is not None and j is not None); new, gone = sum(1 for i, _ in L if i is None), sum(1 for _, j in L if j is None); self.note.setText(bad or ", ".join(t for t in (f"{many(both, 'sheet')} to compare", f"{new} new" if new else "", f"{gone} taken out" if gone else "") if t)+"."); self.go.setEnabled(not bad); self.b_swap.setEnabled(any(self.side.values())); [w.setEnabled(bool(self.pairs)) for w in (self.list, self.mate)]
    def result_(self): return {"pairs": self.chosen(), "an": self.names("old"), "bn": self.names("new"), "names": [self.side["old"].name, self.side["new"].name], "only": self.only.isChecked(), "markups": self.marks.isChecked()}
