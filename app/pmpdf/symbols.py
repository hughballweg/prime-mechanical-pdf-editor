"""Symbols that are placed with a click: air devices, equipment and dampers at their real size, and tags at a size that suits the sheet.
Each one is drawn in a box W by H, upright; what it says stays level when the symbol is turned."""
import copy, math
from . import geom as G


class Pen:
    """Collects the lines of one symbol."""
    def __init__(self, a, W, H): self.a, self.W, self.H = a, W, H; self.c, self.w, self.op, self.out = a.get("color", "#1565c0"), a.get("width", 1), a.get("op", 1), []
    def path(self, d, fill=None, thin=1): self.out.append({"d": d, "stroke": self.c, "w": self.w*thin, "op": self.op, **({"fill": self.c if fill == "c" else fill, "fop": self.op} if fill else {})})
    def line(self, *p, thin=1): self.path(G.poly([(x*self.W, y*self.H) for x, y in p]), thin=thin)
    def shape(self, *p, fill=None): self.path(G.poly([(x*self.W, y*self.H) for x, y in p], True), fill)
    def box(self, x=0, y=0, w=1, h=1, fill=None): self.shape((x, y), (x+w, y), (x+w, y+h), (x, y+h), fill=fill)
    def oval(self, x=0, y=0, w=1, h=1, fill=None): self.path(G.oval(x*self.W, y*self.H, w*self.W, h*self.H), fill)
    def dashed(self, *p): self.line(*p); self.out[-1]["dash"] = [self.w*4, self.w*2.5]
    def say(self, t, x=.5, y=.5, size=.3, wide=.86, color=None):
        """Words centered at a point. size is a part of the height; they shrink to fit the width."""
        if not t: return
        turned = self.a.get("rot", 0) % 180; W = self.H if turned and wide <= 1 else self.W; s = min(size*min(self.H, self.W*1.4), wide*W/max(.01, G.text_w(t, 1, "sansB"))); self.out.append({"g": G.turn((360-self.a.get("rot", 0)) % 360, x*self.W, y*self.H), "items": [{"text": t, "x": -G.text_w(t, s, "sansB")/2, "y": s*.36, "size": s, "font": "sansB", "color": color or self.c, "op": self.op}]})


def supply(p): p.box(); p.box(.25, .25, .5, .5); [p.line(*q) for q in (((0, 0), (.25, .25)), ((1, 0), (.75, .25)), ((0, 1), (.25, .75)), ((1, 1), (.75, .75)))]
def supplyx(p): p.box(); p.line((0, 0), (1, 1)); p.line((1, 0), (0, 1))
def round_(p): p.oval(); p.oval(.18, .18, .64, .64); p.oval(.36, .36, .28, .28)
def ret(p): p.box(); p.line((0, 1), (1, 0))
def exh(p): p.box(); p.line((0, 1), (1, 0)); p.box(.12, .12, .76, .76)
def slot(p): p.box(); p.line((0, .33), (1, .33), thin=.7); p.line((0, .67), (1, .67), thin=.7)
def wall(p):
    p.box(0, 0, 1, .4); [p.line((i/6, 0), (i/6, .4), thin=.6) for i in range(1, 6)]; p.line((.5, .4), (.5, .85)); p.shape((.5, 1), (.44, .8), (.56, .8), fill="c")
def door(p): p.box(); [p.line((.08, y), (.5, y-.13), (.92, y), thin=.7) for y in (.32, .5, .68, .86)]
def vav(p): p.box(0, 0, 1, 1, "#ffffff"); p.say(p.a.get("text"), size=.34)
def fpb(p): p.box(0, 0, 1, 1, "#ffffff"); p.oval(.06, .5, .4*p.H/max(p.W, .01), .4); p.say(p.a.get("text"), y=.27, size=.26)
def unit(p): p.box(0, 0, 1, 1, "#ffffff"); p.box(.04, .06, .92, .88); p.say(p.a.get("text"), size=.26, wide=.8)
def fan(p):
    p.oval(0, 0, 1, 1, "#ffffff"); [p.path([("M", .5*p.W, .5*p.H), ("C", *[v for d, r in ((0, .28), (.55, .46), (.95, .4)) for v in ((.5+r*math.cos(t+d))*p.W, (.5+r*math.sin(t+d))*p.H)]), ("Z",)], thin=.7) for t in (0, 2.0944, 4.1888)]; p.oval(.44, .44, .12, .12, "c")
def heater(p): p.box(0, 0, 1, 1, "#ffffff"); p.line((0, .75), (.17, .25), (.33, .75), (.5, .25), (.67, .75), (.83, .25), (1, .75), thin=.7); p.say(p.a.get("text"), y=.5, size=.3, color=None)
def pump(p): p.oval(0, 0, 1, 1, "#ffffff"); p.shape((.93, .5), (.28, .13), (.28, .87))
def blade(p): p.line((.5, 0), (.5, 1)); p.line((.2, .82), (.8, .18)); p.oval(.5-.05*p.H/p.W, .45, .1*p.H/p.W, .1, "c")
def lettered(p): p.line((.5, 0), (.5, 1)); r = .36; f = p.H/p.W; p.oval(.5-r*f, .5-r, 2*r*f, 2*r, "#ffffff"); p.say(p.a.get("text"), size=.34, wide=2*r*f*.8 if not p.a.get("rot", 0) % 180 else .58)
def back(p): p.line((.15, 0), (.15, 1)); p.line((.15, .08), (.85, .5)); p.line((.15, .5), (.85, .92))
def flex(p): n = 5; p.box(); p.line(*[(i/(2*n), .0 if i % 2 else 1) for i in range(2*n+1)], thin=.7)
def riser_s(p): p.box(0, 0, 1, 1, "#ffffff"); p.line((0, 0), (1, 1)); p.line((1, 0), (0, 1)); p.box(.06, .06, .88, .88)
def riser_r(p): p.box(0, 0, 1, 1, "#ffffff"); p.line((0, 1), (1, 0)); p.box(.06, .06, .88, .88)
def vanes(p): p.line((0, 0), (1, 1)); [p.path([("M", (t-.09)*p.W, (t+.09)*p.H), ("C", (t+.02)*p.W, (t+.1)*p.H, (t+.1)*p.W, (t+.02)*p.H, (t+.09)*p.W, (t-.09)*p.H)], thin=.8) for t in (.2, .4, .6, .8)]
def letter(p): p.oval(0, 0, 1, 1, "#ffffff"); p.say(p.a.get("text"), size=.55, wide=.7)
def square(p): p.box(0, 0, 1, 1, "#ffffff"); p.say(p.a.get("text"), size=.5, wide=.8)
def device_tag(p): p.oval(0, 0, 1, 1, "#ffffff"); p.line((0, .5), (1, .5)); p.say(p.a.get("text"), y=.3, size=.27, wide=.7); p.say(p.a.get("sub"), y=.7, size=.24, wide=.74)
def equip_tag(p): r = min(p.W, p.H)*.5; p.path(G.rounded(0, 0, p.W, p.H, r), "#ffffff"); p.say(p.a.get("text"), size=.52, wide=.8)
def delta(p): p.shape((.5, 0), (1, 1), (0, 1), fill="#ffffff"); p.say(p.a.get("text"), y=.66, size=.42, wide=.42)
def section(p): p.shape((.5, -.22), (1.03, .32), (-.03, .32), fill="c"); p.oval(0, 0, 1, 1, "#ffffff"); p.line((0, .5), (1, .5)); p.say(p.a.get("text"), y=.29, size=.3, wide=.6); p.say(p.a.get("sub"), y=.7, size=.24, wide=.74)
def north(p): p.oval(.1, .2, .8, .8); p.shape((.5, .1), (.72, .86), (.5, .7), (.28, .86), fill="#ffffff"); p.shape((.5, .1), (.5, .7), (.28, .86), fill="c"); p.say("N", y=.03, size=.2)
def flow(p): p.line((0, .5), (.7, .5)); p.shape((1, .5), (.66, .15), (.66, .85), fill="c")
def cutmark(p): p.line((.5, 0), (.5, .3), (.1, .42), (.9, .58), (.5, .7), (.5, 1))


# key: (group, name, drawing, real size in inches or None, size on paper in points or None, words, second words)
L = {
    "supply": ("Air devices", "Supply diffuser", supply, (24, 24)), "supplyx": ("Air devices", "Supply, X", supplyx, (24, 24)), "round": ("Air devices", "Round diffuser", round_, (20, 20)), "return": ("Air devices", "Return grille", ret, (24, 24)), "exhaust": ("Air devices", "Exhaust grille", exh, (12, 12)), "slot": ("Air devices", "Slot diffuser", slot, (48, 6)), "wall": ("Air devices", "Wall register", wall, (24, 16)), "door": ("Air devices", "Door grille", door, (24, 12)),
    "vav": ("Equipment", "VAV box", vav, (36, 24), None, "VAV-1"), "fpb": ("Equipment", "Fan VAV box", fpb, (48, 36), None, "FPB-1"), "rtu": ("Equipment", "Air unit", unit, (120, 84), None, "RTU-1"), "fan": ("Equipment", "Fan", fan, (24, 24)), "heater": ("Equipment", "Unit heater", heater, (30, 24), None, ""), "pump": ("Equipment", "Pump", pump, (18, 18)),
    "vd": ("Dampers and duct", "Volume damper", blade, (10, 24)), "fd": ("Dampers and duct", "Fire damper", lettered, (20, 24), None, "FD"), "sd": ("Dampers and duct", "Smoke damper", lettered, (20, 24), None, "SD"), "fsd": ("Dampers and duct", "Fire and smoke", lettered, (24, 24), None, "FSD"), "md": ("Dampers and duct", "Motor damper", lettered, (20, 24), None, "M"), "bd": ("Dampers and duct", "Backdraft", back, (12, 24)), "flex": ("Dampers and duct", "Flex connection", flex, (8, 24)), "vanes": ("Dampers and duct", "Turning vanes", vanes, (24, 24)), "rise": ("Dampers and duct", "Supply riser", riser_s, (24, 24)), "riser": ("Dampers and duct", "Return riser", riser_r, (24, 24)),
    "dtag": ("Tags", "Air device tag", device_tag, None, (30, 30), "S-1", "200"), "etag": ("Tags", "Equipment tag", equip_tag, None, (44, 16), "EF-1"), "tstat": ("Tags", "Thermostat", letter, None, (13, 13), "T"), "sensor": ("Tags", "Sensor", square, None, (13, 13), "S"), "smoke": ("Tags", "Smoke detector", letter, None, (15, 15), "SD"), "rev": ("Tags", "Revision", delta, None, (17, 15), "1"), "section": ("Tags", "Section or detail", section, None, (28, 28), "1", "M-501"), "north": ("Tags", "North arrow", north, None, (30, 34)), "flow": ("Tags", "Airflow arrow", flow, None, (30, 10)), "cut": ("Tags", "Break line", cutmark, None, (12, 40)),
}
TWO = {"dtag": ("Tag", "Airflow"), "section": ("Number", "Sheet")}


def groups(own=()):
    """[(group, [(key, name)])], the person's own symbols first"""
    out = {}
    for k, v in L.items(): out.setdefault(v[0], []).append((k, v[1]))
    return ([("My symbols", [("my:"+s["id"], s["name"]) for s in own])] if own else [])+list(out.items())


def start(key, own=()):
    """What a new symbol of this kind begins with: its real size in inches, or its size on paper."""
    if key.startswith("my:"): s = next(q for q in own if q["id"] == key[3:]); return {"sym": key, "name": s["name"], "art": s["art"], "of": s["of"], **({"real": list(s["real"])} if s.get("real") else {"paper": list(s["paper"])})}
    v = (*L[key], None, None, None, None)[:7]; a = {"sym": key, "name": v[1]}
    if v[3]: a["real"] = list(v[3])
    else: a["paper"] = list(v[4])
    if v[5] is not None: a["text"] = v[5]
    if v[6] is not None: a["sub"] = v[6]
    return a


def drawn(a, W, H):
    if a.get("art"): w, h = a["of"]; return [{"g": (W/w, 0, 0, H/h, 0, 0), "items": a["art"]}]
    p = Pen(a, W, H); L.get(a.get("sym"), L["supplyx"])[2](p); return p.out


def following(t):
    """VAV-1 is followed by VAV-2."""
    i = len(t)
    while i and t[i-1].isdigit(): i -= 1
    return t[:i]+str(int(t[i:])+1).zfill(len(t)-i) if t[i:] else t


def turned(a): a["rot"] = (a.get("rot", 0)+90) % 360


def make(name, marks, k):
    """A symbol of one's own from drawings on the page. k: real inches per point, or None when it should keep its size on paper."""
    import uuid
    b = G.bbox([c for a in marks for c in G.corners(G.bounds(a))]); w = max([a.get("width", 0) for a in marks]+[0])/2; b = [b[0]-w, b[1]-w, b[2]+2*w, b[3]+2*w]; art = [{"g": (1, 0, 0, 1, -b[0], -b[1]), "items": [q for a in marks for q in G.shapes(a)]}]
    return {"id": uuid.uuid4().hex[:8], "name": name, "art": copy.deepcopy(art), "of": [b[2], b[3]], **({"real": [b[2]*k, b[3]*k]} if k else {"paper": [b[2], b[3]]})}
