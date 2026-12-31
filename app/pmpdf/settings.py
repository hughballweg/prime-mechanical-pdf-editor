"""The Settings window: everything that can be set, in sections. Colors change at once, the rest when saved."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget
from . import __version__, theme
from .dialogs import ThemeGrid, sure
from .icons import icon

# (key, label, kind, usual value, choices, help). A "do" row is a button: key names what it does.
SECTIONS = [
    ("Look", "sheet", [("theme", "Colors", "theme", "blue", None, ""), ("slim", "Tools on the left", "choice", None, [(None, "Names when there is room"), (False, "Always show names"), (True, "Icons only")], ""), ("bar_size", "Toolbar size", "choice", None, [(None, "Fits the window"), (1, "Small"), (1.15, "Medium"), (1.3, "Large"), (1.5, "Extra large")], "Larger buttons and words along the top and left."), ("bar_gap", "Space between tools", "choice", None, [(None, "Fits the size"), (1, "Close together"), (5, "Some space"), (10, "Spread out")], ""), ("size_thumbs", "Page pictures in the sidebar", "choice", 152, [(104, "Small"), (152, "Medium"), (208, "Large")], "")]),
    ("Opening files", "folder", [("open_fit", "A PDF opens showing", "choice", "page", [("page", "The whole page"), ("width", "The full width"), ("actual", "Actual size")], ""), ("open_mode", "Page layout", "choice", "scroll", [("scroll", "Scrolling"), ("one", "Single page"), ("two", "Two pages"), ("twoscroll", "Two pages, scrolling")], ""), ("reopen", "Open the files I had open last time", "check", False, None, "")]),
    ("Scrolling", "scroll", [("wheel_thumbs", "Pages sidebar, for each turn of the wheel", "choice", 1, [(1, "1 page"), (2, "2 pages"), (3, "3 pages"), (5, "5 pages"), (10, "10 pages")], ""), ("wheel", "Main page speed", "choice", 1, [(.5, "Slow"), (1, "Normal"), (2, "Fast"), (3, "Very fast")], ""), ("wheel_click", "Pressing the wheel down", "choice", "roll", [("roll", "Rolls through the pages"), ("drag", "Drags the page")], "Press the wheel, then move the mouse up or down. The farther you move it, the faster the pages go. Click to stop."), ("wheel_zoom", "The wheel zooms, like in a CAD program", "check", False, None, "Hold Ctrl to scroll instead. When this is off, Ctrl and the wheel zooms.")]),
    ("Markups", "cloud", [("name", "Your name on markups", "text", "", "", ""), ("stay", "Keep a tool on after each markup", "check", False, None, ""), ("drawside", "Show drawing options on the right while I draw", "check", True, None, "They take the place of the comments until you are done."), ("styles", "Colors and sizes", "do", None, "Go back to the original ones", "")]),
    ("Drawing", "duct", [("snap", "Lock onto corners and lines", "check", True, None, "Hold Alt while you draw to skip it for a moment."), ("grid", "Show a grid drawn to scale", "check", False, None, ""), ("scalebox", "Add a scale box when I set a sheet's scale", "check", True, None, "The box shows the scale with a bar people can measure by hand.")]),
    ("Spelling", "spell", [("spell", "Check spelling as I type", "check", True, None, ""), ("caps", "Skip words in capital letters", "check", False, None, "Useful on drawings, where many abbreviations are in capitals.")]),
    ("Safety", "lock", [("recover", "Keep a recovery copy of unsaved work", "choice", 30, [(15, "Every 15 seconds"), (30, "Every 30 seconds"), (60, "Every minute"), (300, "Every 5 minutes")], "If the program or the PC stops, it offers the copy the next time it opens."), ("recent", "Recent files", "do", None, "Clear the list", ""), ("signs", "Saved signature and initials", "do", None, "Forget them", "")]),
    ("Signing", "cert", [("tsa", "Timestamp service", "text", "", "http://timestamp.digicert.com", "Proves when you signed. Leave it empty to use DigiCert's free service."), ("trusted", "Certificate authorities", "do", None, "Choose who to trust", "")]),
    ("Updates", "update", [("updates", "Get new versions automatically", "check", True, None, "They download while you work. You choose when to install."), ("updates_every", "Look for a new version", "choice", 10, [(5, "Every 5 minutes"), (10, "Every 10 minutes"), (30, "Every 30 minutes"), (60, "Every hour"), (0, "Only when the program opens")], "It looks while the program is open, so there is no need to restart it."), ("update", f"Version {__version__}", "do", None, "Check for updates", "")]),
]
USUAL = {k: d for _, _, rows in SECTIONS for k, _, kind, d, *_ in rows if kind != "do"}


class SettingsWindow(QDialog):
    def __init__(self, win, section=0):
        super().__init__(win); self.win = win; self.setWindowTitle("Settings"); self.setMinimumSize(900, 560); o = QVBoxLayout(self); o.setContentsMargins(0, 0, 0, 0); o.setSpacing(0); h = QHBoxLayout(); h.setSpacing(0); o.addLayout(h, 1); self.w = {}; self.after = None; self.was = win.cfg.get("theme", "blue")
        left = QWidget(objectName="setleft"); left.setAttribute(Qt.WA_StyledBackground); left.setFixedWidth(208); v = QVBoxLayout(left); v.setContentsMargins(12, 20, 12, 12); v.setSpacing(12); v.addWidget(QLabel(" Settings", objectName="big")); self.list = QListWidget(objectName="setlist"); self.list.setIconSize(QSize(20, 20)); v.addWidget(self.list, 1); h.addWidget(left); self.pages = QStackedWidget(); h.addWidget(self.pages, 1)
        for name, ic, rows in SECTIONS:
            i = QListWidgetItem(icon(ic, 20), name); i.setSizeHint(QSize(170, 40)); self.list.addItem(i); p = QWidget(objectName="setpage"); q = QVBoxLayout(p); q.setContentsMargins(30, 24, 30, 20); q.setSpacing(0); q.addWidget(QLabel(name, objectName="h2")); q.addSpacing(10); [self.row(q, r, n == len(rows)-1) for n, r in enumerate(rows)]; q.addStretch(1); s = QScrollArea(objectName="setscroll"); s.setWidgetResizable(True); s.setFrameShape(QFrame.NoFrame); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setWidget(p); self.pages.addWidget(s)
        self.list.currentRowChanged.connect(self.pages.setCurrentIndex); self.list.setCurrentRow(section); f = QWidget(objectName="setfoot"); f.setAttribute(Qt.WA_StyledBackground); b = QHBoxLayout(f); b.setContentsMargins(20, 12, 20, 14); b.setSpacing(10); o.addWidget(f)
        for t, name, act in (("Use the original settings", "", self.usual), (None, "", None), ("Cancel", "", self.reject), ("Save", "primary", self.accept)):
            if not t: b.addStretch(1); continue
            k = QPushButton(t, objectName=name); k.setAutoDefault(name != ""); k.setDefault(name != ""); k.clicked.connect(act); b.addWidget(k)
    def row(self, q, r, last):
        key, label, kind, usual, ex, tip = r; now = self.win.cfg.get(key, usual); box = QVBoxLayout(); box.setContentsMargins(0, 12, 0, 12); box.setSpacing(4)
        if key == "name": now = self.win.author()
        if key == "update" and self.win.up and self.win.up.when: label += f", last looked at {self.win.up.when.strftime('%I:%M %p').lstrip('0')}"
        if kind == "theme": w = ThemeGrid(now, self.win.pick_theme); box.addWidget(QLabel(label, objectName="setname")); box.addSpacing(6); box.addWidget(w)
        elif kind == "check": w = QCheckBox(label); w.setChecked(bool(now)); box.addWidget(w)
        else:
            h = QHBoxLayout(); h.addWidget(QLabel(label, objectName="setname"), 1)
            if kind == "choice":
                w = QComboBox(); [w.addItem(t) for _, t in ex]; w.vals = [k for k, _ in ex]; w.setCurrentIndex(w.vals.index(now) if now in w.vals else w.vals.index(usual)); w.setFixedWidth(230); w.wheelEvent = lambda e: e.ignore()
            elif kind == "text": w = QLineEdit(str(now or "")); w.setPlaceholderText(ex); w.setFixedWidth(270)
            else: w = QPushButton(ex); w.setAutoDefault(False); w.clicked.connect(lambda _=0, k=key: self.do(k))
            h.addWidget(w); box.addLayout(h)
        if tip: t = QLabel(tip, objectName="dim"); t.setWordWrap(True); kind == "check" and t.setContentsMargins(27, 0, 0, 0); box.addWidget(t)
        q.addLayout(box); self.w[key] = (kind, w)
        if not last: l = QFrame(objectName="setline"); l.setFixedHeight(1); q.addWidget(l)
    def values(self): return {k: w.isChecked() if kind == "check" else w.vals[w.currentIndex()] if kind == "choice" else w.text().strip() for k, (kind, w) in self.w.items() if kind not in ("theme", "do")}
    def usual(self):
        """Show the original settings. Nothing is kept until Save."""
        for k, (kind, w) in self.w.items():
            if kind == "check": w.setChecked(USUAL[k])
            elif kind == "choice": w.setCurrentIndex(w.vals.index(USUAL[k]))
            elif k == "tsa": w.setText("")
            elif kind == "theme": w.cards[USUAL[k]].click()
    def do(self, k):
        c = self.win.cfg
        if k in ("update", "trusted"): self.after = k; self.accept(); return
        if not sure(self, *{"styles": ("Original colors and sizes", "New markups go back to the colors and sizes the program came with. Markups already in your files stay as they are."), "recent": ("Clear recent files", "The list on the start screen is emptied. The files themselves stay where they are."), "signs": ("Forget signature", "Your saved signature and initials are removed from this PC. Files you have signed stay signed.")}[k], "Go back" if k == "styles" else "Clear" if k == "recent" else "Forget"): return
        c[k].clear(); self.win.save_cfg(); [w.fill_recent() for w in self.win.ALL]; self.win.sync(); self.w[k][1].setText("Done"); self.w[k][1].setEnabled(False)
    def reject(self):
        if self.win.cfg.get("theme", "blue") != self.was: self.win.pick_theme(self.was)
        super().reject()
