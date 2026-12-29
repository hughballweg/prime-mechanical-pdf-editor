"""The program's own icon set: thin line drawings on a 20 x 20 grid. The part after | is drawn in the accent colour."""
from functools import lru_cache
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .theme import get
P = {
    "open": "M3 15V5h5l2 2h7v2M3 15l2.500-6H18l-2.500 6z", "save": "M4 4h10l2.500 2.500V16H4zM7 4v4h5V4|M7 16v-4.500h6V16", "undo": "M7 5 3.500 8.500 7 12M4 8.500h7.500a4 4 0 0 1 0 8H8", "redo": "M13 5l3.500 3.500L13 12M16 8.500H8.500a4 4 0 0 0 0 8H12", "find": "M8.500 14a5.500 5.500 0 1 0 0-11 5.500 5.500 0 0 0 0 11z|M12.500 12.500 17 17", "print": "M6 8V3h8v5M4 8h12v6h-2M6 14H4V8|M6 11.500h8V17H6z", "new": "M5 3h7l3 3v11H5zM12 3v3h3|M10 9v5M7.500 11.500h5", "mail": "M3 5h14v10H3z|M3 5.500l7 5.500 7-5.500",
    "select": "M5 3l10 7-4.500 1L8 15.500z", "hand": "M6 10V5.500a1.200 1.200 0 0 1 2.400 0V9M8.400 9V4a1.200 1.200 0 0 1 2.400 0v5M10.800 9V5a1.200 1.200 0 0 1 2.400 0v5.500M13.200 8a1.200 1.200 0 0 1 2.400 0v4c0 3-1.800 5-4.800 5-2.600 0-3.600-1.200-5.200-4L4 10.500c.6-1 1.600-.8 2 0", "zoom": "M8.500 14a5.500 5.500 0 1 0 0-11 5.500 5.500 0 0 0 0 11zM12.500 12.500 17 17|M8.500 6v5M6 8.500h5", "snap": "M3 7V4h3M14 4h3v3M17 13v3h-3M6 16H3v-3|M7 8h6v4.500H7z", "clip": "M6 4.500H4.500V17h11V4.500H14M7.500 3h5v3h-5z|M7 10h6M7 13h4",
    "highlight": "M5 12.500 11.500 4l3.500 2.700-6.500 8.300H5z|M3 17.500h14", "underline": "M6 3v6a4 4 0 0 0 8 0V3|M4 17h12", "strike": "M14 6c-.6-1.600-2-2.500-4-2.500-2.300 0-4 1.200-4 3M6 14c.6 1.600 2 2.500 4 2.500 2.300 0 4-1.200 4-3|M3 10h14", "squiggly": "M6 3v5a4 4 0 0 0 8 0V3|M3 16.500l2-2 2 2 2-2 2 2 2-2 2 2 2-2", "pen": "M4 16l1-4 8.500-8.500 3 3L8 15z|M12 5l3 3", "eraser": "M8 16l-4.500-4.500L11 4l5.500 5.500L10 16z|M7.200 7.800l5.500 5.500M10 16.500h7", "line": "M4 16 16 4", "arrow": "M4 16 15.500 4.500|M9 4.500h6.500V11", "rect": "M3 5h14v10H3z", "ellipse": "M10 15.500c4 0 7-2.400 7-5.500s-3-5.500-7-5.500S3 6.900 3 10s3 5.500 7 5.500z", "cloud": "|M6 15a3 3 0 0 1-.8-5.900A3 3 0 0 1 8.600 5.500a3.600 3.600 0 0 1 5.800 2.200A3.700 3.700 0 0 1 14 15z", "polycloud": "M4 17l3-1M16 17l-3-1|M6 14a3 3 0 0 1-.8-5.900A3 3 0 0 1 8.600 4.500a3.600 3.600 0 0 1 5.800 2.200A3.700 3.700 0 0 1 14 14z", "polyline": "M3 15l4-8 5 5 5-8", "polygon": "M10 3l7 5-2.500 8h-9L3 8z",
    "text": "M4 5V3.500h12V5M10 3.500v13M7.500 16.500h5", "textbox": "M3 4h14v12H3z|M7 8V7h6v1M10 7v6", "callout": "M7 3h10v7H7z|M7 8l-4 8M3 16l.4-3M3 16l2.700-1.400", "note": "M3 4h14v9H9l-4 4v-4H3z|M6.500 7.500h7M6.500 10h4", "stamp": "M8 9V5.500a2 2 0 0 1 4 0V9l1 3H7zM4 12h12v3H4z|M4 17.500h12", "image": "M3 4h14v12H3z|M3 13l4-4 4 4 2-2 4 4M13 7.500h.1",
    "cloudcall": "M5 16a2.700 2.700 0 0 1-.300-5.300 3.600 3.600 0 0 1 6.800-1 3 3 0 0 1 1.500 6.300z|M10 2.500h7.500V7H10zM12 7l-1.500 2", "cloudref": "M5 17a2.700 2.700 0 0 1-.300-5.300 3.600 3.600 0 0 1 6.800-1 3 3 0 0 1 1.500 6.300z|M11.500 5.500l1.600-2.800h3.200l1.600 2.800-1.600 2.800h-3.200z", "ref": "M2.500 10 6.250 3.500h7.500L17.500 10l-3.750 6.500h-7.500z|M9 8l1.500-1v6", "notes": "M3 3h14v14H3z|M6 6.500h5M6 10h.1M8.500 10H14M6 13.500h.1M8.500 13.500H14",
    "length": "M3 7h14v6H3z|M6 7v3M9 7v2M12 7v3M15 7v2", "perimeter": "M3 16l3-9 6 4 5-8|M3 16h.1M6 7h.1M12 11h.1M17 3h.1", "area": "M4 4h9v5h4v7H4z|M4 9l5-5M4 14l9-9M7 16l7-7", "count": "M8 5h9M8 10h9M8 15h9|M4 5h.1M4 10h.1M4 15h.1", "scale": "M10 3v14M6 17h8M4 6h12|M4 6l-2 5h4zM16 6l-2 5h4z",
    "sign": "M3 17h14|M3 13c4-9 6-9 5-4s0 5 2 2 2 2 3 2 2-1 4-1", "cert": "M4 3h12v9H4z|M10 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM8.500 14.500V18l1.500-1 1.500 1v-3.500", "check": "M4 11l4 4 8-10", "cross": "M5 5l10 10M15 5 5 15", "dot": "M10 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", "date": "M3 5h14v12H3zM7 3v4M13 3v4|M3 9h14M7 13h2",
    "edit": "M3 5h9M7.500 5v10M6 15h3|M12 15l1-3 4-4 1.500 1.500-4 4z", "object": "M4 4h12v12H4z|M4 4h.1M16 4h.1M4 16h.1M16 16h.1M8 12l2-3 2.500 3z", "replace": "M3 4h6v5H3zM11 11h6v5h-6z|M12 5h3v3M8 15H5v-3", "redact": "M3 5h14v10H3z|M5 12.500l5-5M9 12.500l5-5M13 12.500l2-2", "broom": "M12 3 9.500 9|M6 9h7l1.500 8H4.500zM8 13v4M11 13v4",
    "window": "M3 4h11v9H3z|M3 7h11|M6 16h11V8", "front": "M4 4h12|M10 16.500V8M6.500 11.500L10 8l3.500 3.500", "behind": "M4 16h12|M10 3.500V12M6.500 8.500L10 12l3.500-3.500", "field": "M3 6h14v8H3z|M6 8.500v3", "cbox": "M4 4h12v12H4z|M7 10l2.200 2.200L13 7.500", "radio": "M10 16.500a6.500 6.500 0 1 0 0-13 6.500 6.500 0 0 0 0 13z|M10 12a2 2 0 1 0 0-4 2 2 0 0 0 0 4z", "drop": "M3 6h14v8H3z|M11 9l1.700 2L14.500 9", "listbox": "M3 4h14v12H3z|M6 7.500h6M6 10h6M6 12.500h4", "button": "M3 6.500h14v7H3z|M7 10h6", "signfield": "M3 5h14v10H3z|M5.500 12c2-5 3.500-5 3-2s1 2 2 1 1.500 1 4 .5", "detect": "M3 7V4h3M14 4h3v3M17 13v3h-3M6 16H3v-3|M6 8h8M6 12h5", "fields": "M3 4h14v5H3zM3 12h14v4H3z|M5.500 6.500h4M5.500 14h2", "reset": "M4 8a6.500 6.500 0 1 1-.5 4|M4 4v4h4", "import": "M4 12v5h12v-5|M10 3v9M6.500 8.500 10 12l3.500-3.500", "export": "M4 12v5h12v-5|M10 12V3M6.500 6.500 10 3l3.500 3.500",
    "header": "M4 3h12v14H4z|M6.500 5.500h7M6.500 14.500h3", "bates": "M4 3h12v14H4z|M7 14.500h.1M9 14.500h.1M11 14.500h.1M13 14.500h.1M7 6h6", "water": "M4 3h12v14H4z|M6.500 13.500l7-7", "back": "M4 3h12v14H4z|M4 13 14 3M4 8l5-5M7 17l9-9M12 17l4-4", "trash": "M4 6h12M6 6l.6 11h6.800L14 6|M8 6V4h4v2", "copy": "M7 7h10v10H7z|M13 7V3H3v10h4", "rotL": "M4 8a6.500 6.500 0 1 1-.5 4|M4 4v4h4", "rotR": "M16 8a6.500 6.500 0 1 0 .5 4|M16 4v4h-4", "crop": "M6 2v12h12M2 6h12v12|M8 12l4-4", "insert": "M4 3h7l3 3v3M4 3v14h5M11 3v3h3|M14 11v6M11 14h6", "extract": "M4 3h7l3 3v3M4 3v14h5M11 3v3h3|M11 14h6M14.500 11.500 17 14l-2.500 2.500", "split": "M4 3h12v5H4zM4 12h12v5H4z|M3 10h2M7 10h2M11 10h2M15 10h2", "merge": "M3 3h6v6H3zM3 11h6v6H3z|M11 10h6M14.500 7.500 17 10l-2.500 2.500", "reverse": "M6 4v12M14 16V4|M3.500 13.500 6 16l2.500-2.500M11.500 6.500 14 4l2.500 2.500", "flatten": "M3 8l7-4 7 4-7 4z|M3 13l7 4 7-4", "pages": "M3 3h6v6H3zM11 3h6v6h-6zM3 11h6v6H3z|M11 11h6v6h-6z",
    "ocr": "M3 7V4h3M14 4h3v3M17 13v3h-3M6 16H3v-3|M7 13l3-7 3 7M8 11h4", "word": "M5 3h7l3 3v11H5zM12 3v3h3|M7 9l1.300 5L10 10.500l1.700 3.500L13 9", "excel": "M5 3h7l3 3v11H5zM12 3v3h3|M7.500 9l5 5.500M12.500 9l-5 5.500", "ppt": "M5 3h7l3 3v11H5zM12 3v3h3|M8 15V9h2.500a1.800 1.800 0 0 1 0 3.600H8", "txt": "M5 3h7l3 3v11H5zM12 3v3h3|M7.500 9h5M7.500 11.500h5M7.500 14h3", "pics": "M6 3h11v9H6zM3 6v11h11|M6 10l3-3 3 3 1.500-1.500L17 12", "frompdf": "M5 3h7l3 3v11H5zM12 3v3h3|M10 8.500V15M7.500 12.500 10 15l2.500-2.500", "shrink": "M4 3h12v14H4z|M10 5v4M8 7.500 10 9.500l2-2M10 15v-3.500M8 13l2-2 2 2",
    "lock": "M5 9h10v8H5zM7 9V6.500a3 3 0 0 1 6 0V9|M10 12v2", "unlock": "M5 9h10v8H5zM7 9V6.500a3 3 0 0 1 5.500-1.600|M10 12v2", "compare": "M3 4h9v9H3z|M8 8h9v9H8z", "link": "M8.500 11.500a3 3 0 0 0 4.200 0l2.600-2.600a3 3 0 0 0-4.200-4.200L10 5.800|M11.500 8.500a3 3 0 0 0-4.200 0l-2.600 2.600a3 3 0 0 0 4.200 4.200L10 14.200", "bookmark": "M6 3h8v14l-4-3.500L6 17z", "attach": "M14 8.500 8.700 13.800a2 2 0 0 1-2.900-2.900l6-6a3.200 3.200 0 0 1 4.600 4.600l-6.500 6.500a4.500 4.500 0 0 1-6.400-6.400L8.500 4.600", "layers": "M3 7l7-4 7 4-7 4z|M3 10.500l7 4 7-4M3 14l7 4 7-4", "comments": "M3 3h11v7H8l-3 3v-3H3z|M8 13h4.500l3 3v-3H17V7", "sheet": "M3 4h14v12H3z|M3 8h14M8 4v12M12.500 4v12", "info": "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14z|M10 9.500v4M10 6.500h.1", "gear": "M10 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z|M10 2.500V5M10 15v2.500M2.500 10H5M15 10h2.500M4.700 4.700l1.800 1.800M13.500 13.500l1.800 1.800M15.300 4.700l-1.800 1.800M6.500 13.500l-1.800 1.800", "folder": "M3 15V5h5l2 2h7v8z", "close": "M6 6l8 8M14 6l-8 8", "sum": "M15 6V4H5l5 6-5 6h10v-2",
    "first": "M6 5v10M14 5l-5 5 5 5", "left": "M12 5l-5 5 5 5", "right": "M8 5l5 5-5 5", "last": "M14 5v10M6 5l5 5-5 5", "one": "M5 3h10v14H5z", "scroll": "M5 2v6h10V2M5 18v-6h10v6", "two": "M2.500 4h7v12h-7zM10.500 4h7v12h-7z", "twoscroll": "M3 2v6h6V2M11 2v6h6V2M3 18v-6h6v6M11 18v-6h6v6", "minus": "M4 10h12", "add": "M10 4v12M4 10h12", "full": "M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4", "width": "M3 4v12M17 4v12M6 10h8M8 8l-2 2 2 2M12 8l2 2-2 2", "fit": "M5 3h10v14H5z|M10 6v8M8 8l2-2 2 2M8 12l2 2 2-2", "turn": "M5 14a6 6 0 1 1 9 1|M14 18v-3.500h-3.500", "more": "M5 10h.1M10 10h.1M15 10h.1", "down": "M6 8l4 4 4-4", "arc": "M3 15A12 12 0 0 1 17 15|M3 15h.1M17 15h.1M10 11.400h.1", "duct": "M3 6h14M3 14h14|M3 10h3M8.500 10h3M14 10h3", "angle": "M16.500 16H3.500L13 4.500|M9.500 16a6 6 0 0 0-2.200-4.600", "circle": "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14z|M10 10l5-5", "offset": "M3 7h14|M3 13h14M10 8.500v3", "spell": "M3 11 6.500 3 10 11M4.300 8.200h4.400|M9 14.500l2.500 2.500L17 10.500", "grid": "M3 3h14v14H3zM7.700 3v14M12.300 3v14M3 7.700h14M3 12.300h14", "house": "M3.500 9.500 10 4l6.500 5.500M5.500 8.500V16h9V8.500|M8.500 16v-4.500h3V16", "panel": "M3 4h14v12H3zM8 4v12|M5 7h1M5 9.500h1", "side": "M3 4h14v12H3zM12 4v12|M14 7h1M14 9.500h1", "help": "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14z|M8 8a2 2 0 1 1 3 1.800c-.7.4-1 .8-1 1.500M10 13.600h.1", "wider": "M4 4v12|M8 10h9M13.500 6.500 17 10l-3.500 3.500", "narrower": "M4 4v12|M17 10H8M11.500 6.500 8 10l3.500 3.500",
}


def pixmap(name, size=20, ink="#444444", accent="#444444", ratio=2):
    a, _, b = P.get(name, P["dot"]).partition("|"); w = 1.5 if size < 24 else 1.35
    f = lambda d, c: f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{2.2 if name in ("more",) else w}" stroke-linecap="round" stroke-linejoin="round"/>' if d else ""
    r = QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">{f(a, ink)}{f(b, accent)}</svg>'.encode())); n = round(size*ratio); pm = QPixmap(n, n); pm.fill(Qt.transparent); q = QPainter(pm); q.setRenderHint(QPainter.Antialiasing); r.render(q, QRectF(0, 0, n, n)); q.end(); pm.setDevicePixelRatio(ratio); return pm


@lru_cache(None)
def ratios():
    """Every screen scale in use, so a line is drawn on exact pixels instead of being stretched."""
    from PySide6.QtGui import QGuiApplication
    return sorted({1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0} | {round(s.devicePixelRatio(), 2) for s in QGuiApplication.screens()})


def icon(name, size=20, ink="icon", accent="accent", on=None):
    """on: a second (ink, accent) for when the button is switched on. Colors can be theme names."""
    return _icon(name, size, get(ink), get(accent), on and tuple(get(c) for c in on), get("iconoff"))


@lru_cache(None)
def _icon(name, size, ink, accent, on, off):
    i = QIcon()
    for k in ratios():
        def add(c, *how): pm = pixmap(name, size, *c, ratio=k); pm.setDevicePixelRatio(1); i.addPixmap(pm, *how)
        add((ink, accent)); add((off, off), QIcon.Disabled)
        if on: add(on, QIcon.Normal, QIcon.On); add(on, QIcon.Active, QIcon.On)
    return i


def logo():
    import os
    return QIcon(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prime.ico"))
