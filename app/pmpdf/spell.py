"""Spell check: the word list, suggestions, red underlines in every box you type in, and the right-click menu."""
import gzip, os, re
from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QComboBox, QLineEdit, QMenu, QPlainTextEdit, QWidget

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORD = re.compile(r"(?<![\w@./\\#&-])[A-Za-z]+(?:['’][A-Za-z]+)*(?![\w@\\/]|\.\w|-\d|&\w)")
RED = QColor("#e0232e")


class Speller:
    def __init__(self): self.words = None; self.on = True; self.caps = False; self.path = None; self.mine, self.skip, self.known = set(), set(), {}
    def setup(self, home, on=True, caps=False):
        self.on, self.caps, self.known = on, caps, {}; self.path = os.path.join(home, "my words.txt")
        try: self.mine = {w.strip() for w in open(self.path, encoding="utf-8") if w.strip()}
        except OSError: self.mine = set()
    def load(self):
        if self.words is not None: return
        self.words, self.low = {}, {}
        with gzip.open(os.path.join(ROOT, "spell", "en_US.txt.gz"), "rt", encoding="utf-8") as f:
            for l in f: w, n = l.split(); n = int(n); self.words[w] = n; k = w.lower(); self.low.setdefault(k, []).append(w)
    def ok(self, w):
        w = w.replace("’", "'")
        if w not in self.known: self.known[w] = self._ok(w)
        return self.known[w]
    def _ok(self, w):
        self.load(); mine = lambda x: x in self.mine or x.lower() in self.mine or x in self.skip
        if len(w) < 2 or mine(w): return True
        if w.endswith(("'s", "'S")) and len(w) > 3: return self.ok(w[:-2])
        if w in self.words or w.lower() in self.words: return True
        if w.isupper(): return self.caps or len(w) < 5 or w.lower() in self.low  # short capitals are nearly always abbreviations
        if w[0].isupper() and w[1:].islower() and w.lower() in self.low: return True
        return bool(re.search(r"[a-z][A-Z]|[A-Z]{2}[a-z]$", w))  # names such as McGraw, VAVs
    def bad(self, text):
        """[(start, end, word)] for the misspelled words in text"""
        return [(m.start(), m.end(), m[0]) for m in WORD.finditer(text) if not self.ok(m[0]) and text[m.end():m.end()+2] != "-\n" and text[max(0, m.start()-2):m.start()] != "-\n"]
    def suggest(self, w, most=6):
        self.load(); w = w.replace("’", "'"); s = w.lower(); A = "abcdefghijklmnopqrstuvwxyz'"; out = {}
        def near(s): return {x for i in range(len(s)+1) for x in ((s[:i]+s[i+1:],) if i < len(s) else ())+((s[:i]+s[i+1]+s[i]+s[i+2:],) if i < len(s)-1 else ())+tuple(s[:i]+c+s[i+1:] for c in A if i < len(s))+tuple(s[:i]+c+s[i:] for c in A)}
        def score(x, base):
            n = max(self.words[v] for v in self.low[x]); k = base*(n+20)
            if x[0] != s[0]: k *= .12
            if len(x) == len(s) and sorted(x) == sorted(s): k *= 25  # two letters swapped
            if re.sub(r"(.)\1", r"\1", x) == re.sub(r"(.)\1", r"\1", s): k *= 9  # a doubled letter missed or added
            if [c for c in x if c not in "aeiouy"] == [c for c in s if c not in "aeiouy"]: k *= 6  # only a vowel is wrong
            return k
        one = near(s)
        for x in one:
            if x in self.low: out[x] = score(x, 1000)
        for i in range(3, len(s)-2):
            a, b = s[:i], s[i:]
            if a in self.low and b in self.low and min(self.words.get(a, 0), self.words.get(b, 0)) > 1500: out[a+" "+b] = min(self.words[a], self.words[b])*40
        if s in COMMON: out[COMMON[s]] = 1e15
        if len(out) < most and len(s) > 3:
            for y in one:
                for x in near(y) if len(s) < 14 else ():
                    if x in self.low and x not in out: out[x] = score(x, 1)
        fix = lambda x: x.upper() if w.isupper() else " ".join(max(self.low[p], key=lambda v: (self.words[v], v.islower())) if p in self.low else p for p in x.split(" ")) if not w[0].isupper() else (lambda y: y[0].upper()+y[1:])(" ".join(max(self.low[p], key=lambda v: (self.words[v], v.islower())) if p in self.low else p for p in x.split(" ")))
        return list(dict.fromkeys(fix(x) for x in sorted(out, key=out.get, reverse=True)))[:most]
    def add(self, w):
        w = w.replace("’", "'"); w = w if w[1:] != w[1:].lower() and not w.isupper() else w.lower() if not w[0].isupper() or w.isupper() else w; self.mine.add(w); self.known = {}
        try:
            with open(self.path, "a", encoding="utf-8") as f: f.write(w+"\n")
        except (OSError, TypeError): pass
    def ignore(self, w): self.skip.add(w.replace("’", "'")); self.known = {}


COMMON = {"alot": "a lot", "wich": "which", "occured": "occurred", "thru": "through", "noone": "no one", "aswell": "as well"}
S = Speller(); WATCH = []


def refresh():
    for o in WATCH[:]:
        try: o.again()
        except RuntimeError: WATCH.remove(o)


def squiggle(q, x0, x1, y, k=1):
    n = max(2, int((x1-x0)/(2*k))); q.setPen(QPen(RED, 1.1*k)); q.drawPolyline(QPolygonF([QPointF(x0+(x1-x0)*i/n, y+(k if i % 2 else -k)*.9) for i in range(n+1)]))


class Marker(QSyntaxHighlighter):
    """Red wavy lines in boxes that hold many lines. The word being typed is left alone until it is finished."""
    def __init__(self, w): super().__init__(w.document()); self.w = w; self.last = -1; self.f = QTextCharFormat(); self.f.setUnderlineStyle(QTextCharFormat.WaveUnderline); self.f.setUnderlineColor(RED); w.cursorPositionChanged.connect(self.moved); self.typing = -1; w.textChanged.connect(self.typed); WATCH.append(self)
    def again(self): self.rehighlight()
    def typed(self): self.typing = self.w.textCursor().position()
    def moved(self):
        c = self.w.textCursor()
        if self.typing >= 0 and c.position() != self.typing: self.typing = -1; self.rehighlight()
    def highlightBlock(self, text):
        if not S.on: return
        c = self.w.textCursor(); here = c.position()-self.currentBlock().position() if self.w.hasFocus() else -1
        for a, b, _ in S.bad(text):
            if b == here and self.typing != -1: continue
            self.setFormat(a, b-a, self.f)
    def bad_at(self, i): t = self.w.toPlainText(); return next(((a, b, w) for a, b, w in S.bad(t) if a <= i <= b), None)
    def spot(self, p): return self.w.cursorForPosition(p).position()
    def swap(self, a, b, t): c = self.w.textCursor(); c.setPosition(a); c.setPosition(b, c.MoveMode.KeepAnchor); c.insertText(t)


class Under(QWidget):
    """The same red lines for a one-line box, drawn on a clear sheet over it."""
    def __init__(self, w): super().__init__(w); self.w = w; self.setAttribute(Qt.WA_TransparentForMouseEvents); self.setAttribute(Qt.WA_NoSystemBackground); self.bads = []; self.typing = False; w.installEventFilter(self); w.textEdited.connect(lambda: setattr(self, "typing", True)); w.textChanged.connect(self.again); w.cursorPositionChanged.connect(self.moved); self.resize(w.size()); self.show(); self.again(); WATCH.append(self)
    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize: self.resize(self.w.size())
        elif e.type() == QEvent.FocusOut: self.typing = False; self.update()
        return False
    def again(self, *_): self.bads = S.bad(self.w.text()) if S.on and self.w.echoMode() == QLineEdit.Normal else []; self.update()
    def moved(self, a, b):
        if b != a+1: self.typing = False
        self.update()
    def left(self): r = self.w.inputMethodQuery(Qt.ImCursorRectangle); r = r.toRectF() if hasattr(r, "toRectF") else r; return r.center().x()-self.w.fontMetrics().horizontalAdvance(self.w.text()[:self.w.cursorPosition()])
    def paintEvent(self, e):
        if not self.bads: return
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); m = self.w.fontMetrics(); x = self.left(); y = (self.height()+m.ascent()-m.descent())/2+2.6; t = self.w.text(); q.setClipRect(self.rect().adjusted(6, 0, -6, 0) if self.width() > 40 else self.rect())
        for a, b, _ in self.bads:
            if self.typing and b == self.w.cursorPosition(): continue
            squiggle(q, x+m.horizontalAdvance(t[:a]), x+m.horizontalAdvance(t[:b]), min(y, self.height()-2))
        q.end()
    def bad_at(self, i): return next(((a, b, w) for a, b, w in S.bad(self.w.text()) if a <= i <= b), None)
    def spot(self, p): return self.w.cursorPositionAt(p)
    def swap(self, a, b, t): self.w.setSelection(a, b-a); self.w.insert(t)


def choices(menu, word, swap, first=None):
    """Put the suggestions for one word at the top of a menu."""
    L = S.suggest(word); acts = []; before = first
    def put(t, f, bold=False): a = menu.addAction(t) if before is None else (lambda a: (menu.insertAction(before, a), a)[1])(type(before)(t, menu)); a.triggered.connect(lambda _=0: f()); ft = a.font(); ft.setBold(bold); a.setFont(ft); acts.append(a)
    for t in L: put(t, lambda t=t: swap(t), True)
    if not L: put("No suggestions", lambda: None); acts[-1].setEnabled(False)
    menu.insertSeparator(before) if before else menu.addSeparator(); put(f"Add “{word}” to my words", lambda: (S.add(word), refresh())); put("Ignore it", lambda: (S.ignore(word), refresh())); menu.insertSeparator(before) if before else menu.addSeparator(); return acts


def watch(w):
    """Check spelling in a box: QLineEdit, QPlainTextEdit or an editable QComboBox."""
    if isinstance(w, QComboBox): w = w.lineEdit()
    if w is None or getattr(w, "speller", None): return
    s = w.speller = Marker(w) if isinstance(w, QPlainTextEdit) else Under(w); w.setContextMenuPolicy(Qt.CustomContextMenu)
    def ask(p):
        from .look import rounded
        m = rounded(w.createStandardContextMenu()); hit = s.bad_at(s.spot(p)) if S.on else None
        if hit: a, b, word = hit; choices(m, word, lambda t: s.swap(a, b, t), m.actions()[0] if m.actions() else None)
        w.asking = True
        try: m.exec(w.mapToGlobal(p))
        finally: w.asking = False
    w.customContextMenuRequested.connect(ask)
