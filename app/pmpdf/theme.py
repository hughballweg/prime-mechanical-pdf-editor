"""Color themes. C holds the colors in use, so everything that draws asks for them by name."""
from PySide6.QtGui import QColor


def mix(a, b, t):
    a, b = ([int(c[i:i+2], 16) for i in (1, 3, 5)] for c in (a, b)); return "#"+"".join(f"{round(x+(y-x)*t):02x}" for x, y in zip(a, b))


def light(accent, ink, rail, desk, bar="#ffffff"):
    """A whole light theme from a few colors."""
    W = "#ffffff"; own = bar != W; dim = mix(ink, W, .36)
    return {"accent": accent, "accent2": mix(accent, "#000000", .14), "onaccent": W, "tint": mix(accent, W, .89), "tint2": mix(accent, W, .8), "ink": ink, "dim": dim, "faint": mix(ink, W, .62), "card": W, "soft": mix(rail, desk, .16), "hover": mix(rail, desk, .5), "press": mix(rail, desk, .9), "line": mix(rail, desk, .8), "edge": mix(desk, ink, .13), "edge2": mix(desk, ink, .38), "desk": desk,
            "bar": bar, "barink": W if own else mix(ink, W, .14), "bardim": mix(bar, W, .76) if own else dim, "barhover": mix(bar, W, .16) if own else mix(rail, desk, .5), "barline": bar if own else mix(rail, desk, .8), "baron": W if own else accent, "save": W if own else accent, "save2": mix(bar, W, .87) if own else mix(accent, "#000000", .14), "onsave": bar if own else W, "saveoff": mix(bar, W, .25) if own else mix(rail, desk, .6),
            "rail": rail, "tip": ink, "ontip": W, "icon": mix(ink, W, .12), "iconoff": mix(ink, W, .62)}


THEMES = {
    "blue": ("Clear blue", light("#3457d5", "#1d2747", "#f7f9fd", "#dfe5f0")),
    "prime": ("Prime blue", light("#283890", "#1b2450", "#f6f7fc", "#dde1ee", "#283890")),
    "lagoon": ("Lagoon", light("#0f7f8c", "#17363d", "#f4fafa", "#d9e6e7")),
    "sage": ("Sage", light("#3f7d62", "#1f3329", "#f6f9f6", "#dde6df")),
    "lavender": ("Lavender", light("#6b57c8", "#2b2648", "#f9f8fd", "#e3e1ee")),
    "rose": ("Rose", light("#b9476b", "#3d2430", "#fdf8f9", "#ecdfe3")),
    "sky": ("Sky", light("#2279b5", "#1c3245", "#f4f9fd", "#d8e5ee", "#2f86c1")),
    "evening": ("Evening", {"accent": "#7d9bff", "accent2": "#96afff", "onaccent": "#141a2e", "tint": "#2f3a5c", "tint2": "#3a4770", "ink": "#e8ecf7", "dim": "#a4aec7", "faint": "#6d7793", "card": "#232a3e", "soft": "#2a3249", "hover": "#333c56", "press": "#3d4766", "line": "#353e58", "edge": "#465070", "edge2": "#6a769b", "desk": "#161b29", "bar": "#1d2335", "barink": "#dde3f3", "bardim": "#a4aec7", "barhover": "#303954", "barline": "#30384f", "baron": "#7d9bff", "save": "#7d9bff", "save2": "#96afff", "onsave": "#141a2e", "saveoff": "#343d57", "rail": "#1f2538", "tip": "#e8ecf7", "ontip": "#1b2133", "icon": "#cfd7ea", "iconoff": "#5d6785"}),
}
C = dict(THEMES["blue"][1]); LIVE = []


def live(key): q = QColor(C[key]); LIVE.append((q, key)); return q
def use(name):
    C.update(THEMES.get(name, THEMES["blue"])[1])
    for q, k in LIVE: q.setRgb(QColor(C[k]).rgb())
def get(c): return C.get(c, c)
def clear(a): q = QColor(C["accent"]); q.setAlpha(a); return q
