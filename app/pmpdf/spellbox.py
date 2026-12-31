"""Goes through the whole PDF one misspelled word at a time: words on the page, comments, text boxes and filled-in fields."""
import copy
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout
from . import fit
from . import geom as G, theme
from .spell import S, refresh


class SpellBox(QDialog):
    def __init__(self, win, view):
        super().__init__(win); self.win, self.view, self.pdf = win, view, view.pdf; self.at = view.cur; self.passed = set(); self.start = view.cur; self.auto, self.fixed, self.seen, self.now, self.wrapped = {}, 0, 0, None, False; self.setWindowTitle("Spelling"); self.setMinimumWidth(430)
        v = QVBoxLayout(self); v.setContentsMargins(26, 22, 26, 22); v.setSpacing(12); v.addWidget(QLabel("Spelling", objectName="big")); self.where = QLabel(objectName="dim"); v.addWidget(self.where); self.line = QLabel(); self.line.setWordWrap(True); self.line.setTextFormat(Qt.RichText); self.line.setMinimumHeight(48); v.addWidget(self.line); v.addWidget(QLabel("Change it to", objectName="label")); self.new = QLineEdit(); v.addWidget(self.new); self.list = QListWidget(); self.list.setFixedHeight(172); self.list.currentTextChanged.connect(lambda t: t and self.list.currentItem().flags() & Qt.ItemIsEnabled and self.new.setText(t)); self.list.itemDoubleClicked.connect(lambda _: self.change()); v.addWidget(self.list)
        def row(*bs):
            h = QHBoxLayout(); h.setSpacing(8); v.addLayout(h)
            for t, f, main in bs: b = QPushButton(t); b.setAutoDefault(False); main and (b.setObjectName("primary"), b.setDefault(True)); b.clicked.connect(lambda _=0, f=f: f()); h.addWidget(b, 1)
        row(("Change", self.change, True), ("Change all", lambda: self.change(True), False)); row(("Skip", self.go, False), ("Skip all", self.skip_all, False), ("Add word", self.add, False)); row(("Done", self.reject, False))
    def items(self, n):
        """[(kind, thing, words)] on one page, always in the same order"""
        v = self.view; L = [("page", u, u["text"]) for u in v.units(n)]
        for a in v.marks(n):
            if a["type"] in ("text", "callout"): L.append(("text", a, a["text"]))
            if a.get("note"): L.append(("note", a, a["note"]))
            if a["type"] == "other" and a.get("kind") == "Note": L.append(("text", a, a.get("text") or ""))
        return L+[("field", f, f["value"]) for f in v.fields(n) if f["kind"] == "text" and not f["readonly"] and not f["password"] and isinstance(f["value"], str) and f["value"]]
    def key(self, n, it, b):
        """Names one place in the file, so a skipped word is not asked about twice even after other words change."""
        x = it[1]["box"] if "box" in it[1] else G.bounds(it[1]); return n, it[0], round(x[0]/4), round(x[1]/4), b[2], it[2][:b[0]].count(b[2])
    def step(self):
        """Find the next misspelled word. False at the end."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            while True:
                n = self.at
                if n >= len(self.pdf):
                    if self.wrapped or not self.start: return False
                    self.wrapped = True; self.at = 0; continue
                if self.wrapped and n >= self.start: return False
                hit = next(((it, b) for it in self.items(n) for b in S.bad(it[2]) if self.key(n, it, b) not in self.passed), None)
                if not hit: self.at = n+1; continue
                self.now = (n, 0, *hit); self.seen += 1
                if hit[1][2] in self.auto: self.put(self.auto[hit[1][2]]); continue
                self.show_(); return True
        finally: QApplication.restoreOverrideCursor()
    def show_(self):
        n, i, (kind, o, t), (a, b, w) = self.now; esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace("\n", " "); x, y = max(0, a-60), b+60; self.where.setText(f"Page {n+1}, in "+{"page": "the page itself", "text": "a text box or note", "note": "a comment", "field": "a form field"}[kind]); self.line.setText(("… " if x else "")+esc(t[x:a])+f"<b style='color:#e0232e'>{esc(w)}</b>"+esc(t[b:y])+(" …" if y < len(t) else "")); self.list.clear(); L = S.suggest(w); self.list.addItems(L or ["No suggestions"])
        if L: self.list.setCurrentRow(0)
        else: self.list.item(0).setFlags(Qt.NoItemFlags); self.new.setText(w)
        box = o["box"] if "box" in o else G.bounds(o)
        if kind == "page": box = next((m[0] for m in self.view.misspelled(n) if m[1] == w and box[0]-2 <= m[0][0] <= box[0]+box[2]+2 and box[1]-3 <= m[0][1] <= box[1]+box[3]+3), box)
        self.view.show_box(n, box); self.view.hits = [(n, G.corners([box[0]-2, box[1]-1, box[2]+4, box[3]+2]))]; self.view.hit = 0; self.view.viewport().update(); self.new.setFocus()
    def showEvent(self, e):
        super().showEvent(e); r = self.win.stage; p = r.mapToGlobal(QPoint(r.width()-self.width()-24, 70)); fit.place(self, p.x(), p.y())
    def put(self, new):
        n, i, (kind, o, t), (a, b, w) = self.now; t2 = t[:a]+new+t[b:]
        if kind == "page": msg = self.pdf.replace_text(n, o, t2); msg and self.view.note.emit(msg)
        elif kind == "field": self.pdf.set_field(n, o["xref"], t2)
        else:
            m = copy.deepcopy(o); m["note" if kind == "note" else "text"] = t2
            if kind == "text" and "size" in m: G.grow(m)
            self.pdf.set_marks(n, [m], [o])
        self.fixed += 1; it = (kind, o, t2); self.passed |= {self.key(n, it, q) for q in S.bad(t2) if a <= q[0] < a+len(new)}
    def change(self, every=False):
        new = self.new.text()
        if every: self.auto[self.now[3][2]] = new
        self.put(new); self.next_()
    def go(self): self.passed.add(self.key(self.now[0], self.now[2], self.now[3])); self.next_()
    def skip_all(self): S.ignore(self.now[3][2]); refresh(); self.go()
    def add(self): S.add(self.now[3][2]); refresh(); self.go()
    def next_(self):
        if not self.step(): self.accept()
    def report(self):
        if not self.seen: return "No misspelled words were found."
        return "Spelling check finished."+(f" {self.fixed} word{'s' if self.fixed != 1 else ''} changed." if self.fixed else "")
