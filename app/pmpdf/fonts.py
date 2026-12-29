"""The fonts to choose from: the ones that come with the program, and common ones found on this PC."""
import functools, io, json, os
import fitz

MORE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "more"); PLAIN = "Helvetica"
PC = {"arial": "Arial", "arialnarrow": "Arial Narrow", "calibri": "Calibri", "cambria": "Cambria", "candara": "Candara", "centurygothic": "Century Gothic", "comicsans": "Comic Sans", "consolas": "Consolas", "couriernew": "Courier New", "garamond": "Garamond", "georgia": "Georgia", "segoeui": "Segoe UI", "tahoma": "Tahoma", "timesnewroman": "Times New Roman", "trebuchet": "Trebuchet", "verdana": "Verdana", "aptos": "Aptos"}


@functools.lru_cache(1)
def everything():
    """{name: {"R": path, "B": path, "I": path, "BI": path}}, by name. Plain Helvetica is part of every PDF reader and has no file."""
    from .engine import system_font
    out = {}
    try:
        with open(os.path.join(MORE, "fonts.json"), encoding="utf-8") as f: out = {n: {s: os.path.join(MORE, p) for s, p in v["files"].items()} for n, v in json.load(f).items()}
    except (OSError, ValueError): pass
    for k, name in PC.items():
        F = {s: system_font(k, "B" in s, "I" in s) for s in ("R", "B", "I", "BI")}
        if F["R"]: out[name] = {s: p for s, p in F.items() if p and (s == "R" or p != F["R"])}
    return dict(sorted(out.items(), key=lambda x: x[0].lower()))
def names(): return [PLAIN]+list(everything())
def slot(name, b, i):
    """The nearest style the font has."""
    F = everything().get(name, {}); return next((s for s in {(0, 0): ("R",), (1, 0): ("B", "R"), (0, 1): ("I", "R"), (1, 1): ("BI", "B", "I", "R")}[(int(bool(b)), int(bool(i)))] if s in F), None)
def path(name, b=False, i=False): s = slot(name, b, i); return everything()[name][s] if s else None
@functools.lru_cache(64)
def load(p): return fitz.Font(fontfile=p)


@functools.lru_cache(1)
def _index(): return {"".join(c for c in n.lower() if c.isalnum()): n for n in everything()}
def known(ps):
    """The name in our list for a font name found in a PDF, such as Roboto-BoldItalic."""
    low = "".join(c for c in ps.split("+")[-1].lower() if c.isalnum()); best = max((k for k in _index() if low.startswith(k)), key=len, default=None)
    rest = low[len(best):] if best else ""
    for w in ("regular", "bold", "italic", "oblique", "mt", "ps", "roman", "book", "normal", "ms"): rest = rest.replace(w, "")
    return _index()[best] if best and not rest else PLAIN if low.startswith("helvetica") else None


@functools.lru_cache(200)
def small(p, extra=""):
    """The part of a font file that a PDF needs: the usual letters and any others asked for. Keeps files small."""
    from fontTools import subset, ttLib
    try:
        t = ttLib.TTFont(p, lazy=True); o = subset.Options(layout_features=[], hinting=False, notdef_outline=True, name_IDs=[0, 1, 2, 3, 4, 5, 6, 13, 14], drop_tables=subset.Options._drop_tables_default+["GSUB", "GPOS", "GDEF", "kern", "DSIG", "meta", "FFTM"]); s = subset.Subsetter(o)
        s.populate(unicodes=set(range(0x20, 0x7f)) | set(range(0xa0, 0x100)) | {ord(c) for c in bytes(range(128, 160)).decode("cp1252", "ignore")} | {ord(c) for c in extra}); s.subset(t); b = io.BytesIO(); t.save(b); return b.getvalue()
    except Exception:
        with open(p, "rb") as f: return f.read()
def cut(p, text): return fitz.Font(fontbuffer=small(p, "".join(sorted({c for c in text if ord(c) > 255}))))


# ---------------------------------------------------------------- the same fonts on screen
FAMILY = {}
def family(name):
    """What Qt calls the font, once its files are loaded."""
    from PySide6.QtGui import QFontDatabase
    if name in (None, "", PLAIN) or name not in everything(): return "Arial"
    if name not in FAMILY:
        got = []
        for s in ("R", "B", "I", "BI"):
            p = everything()[name].get(s)
            if p: i = QFontDatabase.addApplicationFont(p); got += QFontDatabase.applicationFontFamilies(i) if i >= 0 else []
        FAMILY[name] = got[0] if got else name
    return FAMILY[name]
def qfont(name, px, b=False, i=False):
    from PySide6.QtGui import QFont
    f = QFont(family(name)); f.setPixelSize(max(1, int(px))); s = slot(name, b, i); f.setBold(bool(b) if s is None else "B" in s); f.setItalic(bool(i) if s is None else "I" in s); f.setHintingPreference(QFont.PreferNoHinting); return f
