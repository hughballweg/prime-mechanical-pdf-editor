"""Layers, kept the way PDFs themselves keep them, so other programs can turn them on and off too. Layers with the same name count as one."""
import re
import fitz
from fitz import mupdf

USUAL = ("Supply", "Return", "Exhaust", "Notes")
refs = lambda s: [int(x) for x in re.findall(r"(\d+) 0 R", s or "")]
get = lambda doc, x, k: doc.xref_get_key(x, k)
low = lambda doc: fitz._as_pdf_document(doc)


def text(s): return "("+s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")+")" if s.isascii() else "<"+("\ufeff"+s).encode("utf-16-be").hex()+">"
def spot(doc, make=False):
    """-> where the list of layers is, and where its usual state is, as (object, start of the key)"""
    c = doc.pdf_catalog(); t, v = get(doc, c, "OCProperties")
    if t not in ("xref", "dict"):
        if not make: return None
        doc.xref_set_key(c, "OCProperties", "<</OCGs[]/D<</Order[]/ON[]/OFF[]>>>>"); t = "dict"
    a = (int(v.split()[0]), "") if t == "xref" else (c, "OCProperties/"); t, v = get(doc, a[0], a[1]+"D")
    if t not in ("xref", "dict"): doc.xref_set_key(a[0], a[1]+"D", "<</Order[]/ON[]/OFF[]>>"); t = "dict"
    return a, (int(v.split()[0]), "") if t == "xref" else (a[0], a[1]+"D/")
def array(doc, at, key):
    t, v = get(doc, at[0], at[1]+key); return doc.xref_object(int(v.split()[0]), compressed=True) if t == "xref" else v if t == "array" else "[]"
def put(doc, at, key, xs): doc.xref_set_key(at[0], at[1]+key, "["+" ".join(f"{x} 0 R" for x in xs)+"]")


def groups(doc):
    """[(object, name)] in the file's own order"""
    s = spot(doc); out = []
    for x in refs(array(doc, s[0], "OCGs")) if s else []:
        t, v = get(doc, x, "Name"); out.append((x, v if t == "string" else "Layer"))
    return out
def state(doc):
    """{name: is it showing}"""
    G = groups(doc)
    if not G: return {}
    p = low(doc); live = {}   # MuPDF keeps them in an order of its own, so they are matched by name
    for i in range(mupdf.pdf_count_layers(p)): n = mupdf.pdf_layer_name(p, i); live[n] = live.get(n, False) or bool(mupdf.pdf_layer_is_enabled(p, i))
    return {n: live.get(n, True) for _, n in G}
def prints(doc):
    """{name: does it print when it shows}"""
    out = {}
    for x, n in groups(doc): out[n] = out.get(n, False) or get(doc, x, "Usage/Print/PrintState") != ("name", "/OFF")
    return out


def show(doc, want):
    """want: {name: on or off}. Works at once, and is remembered in the file."""
    s = spot(doc); G = groups(doc); p = low(doc); now = state(doc); now.update({k: v for k, v in want.items() if k in now})
    if not s: return
    for i in range(mupdf.pdf_count_layers(p)):
        n = mupdf.pdf_layer_name(p, i); n in now and mupdf.pdf_enable_layer(p, i, int(now[n]))
    t, v = get(doc, s[1][0], s[1][1]+"BaseState"); t == "name" and doc.xref_set_key(s[1][0], s[1][1]+"BaseState", "/ON"); put(doc, s[1], "ON", [x for x, k in G if now[k]]); put(doc, s[1], "OFF", [x for x, k in G if not now[k]])


def add(doc, name, on=True):
    """-> the layer's object. One that is there already is used again."""
    x = next((x for x, n in groups(doc) if n == name), None)
    if x: return x
    x = doc.get_new_xref(); doc.update_object(x, f"<</Type/OCG/Name{text(name)}/Intent/View>>"); register(doc, [x], on); return x
def register(doc, xs, on=True):
    a, d = spot(doc, True); put(doc, a, "OCGs", refs(array(doc, a, "OCGs"))+xs); o = array(doc, d, "Order"); doc.xref_set_key(d[0], d[1]+"Order", o.rstrip()[:-1]+" "+" ".join(f"{x} 0 R" for x in xs)+"]"); k = "ON" if on else "OFF"; put(doc, d, k, refs(array(doc, d, k))+xs)
def rename(doc, old, new): [doc.xref_set_key(x, "Name", text(new)) for x, n in groups(doc) if n == old]
def printing(doc, name, on):
    """Other programs follow this too, by way of the list of automatic states."""
    a, d = spot(doc); xs = [x for x, n in groups(doc) if n == name]
    for x in xs: doc.xref_set_key(x, "Usage/Print/PrintState" if get(doc, x, "Usage")[0] == "dict" and get(doc, x, "Usage/Print")[0] == "dict" else "Usage/Print" if get(doc, x, "Usage")[0] == "dict" else "Usage", ("/ON" if on else "/OFF") if get(doc, x, "Usage/Print")[0] == "dict" else f"<</PrintState/{'ON' if on else 'OFF'}>>" if get(doc, x, "Usage")[0] == "dict" else f"<</Print<</PrintState/{'ON' if on else 'OFF'}>>>>")
    if get(doc, d[0], d[1]+"AS")[0] == "null": doc.xref_set_key(d[0], d[1]+"AS", "[<</Event/Print/Category[/Print]/OCGs["+" ".join(f"{x} 0 R" for x, _ in groups(doc))+"]>>]")
def remove(doc, name):
    """The layer goes. What was on it stays in the file and always shows."""
    a, d = spot(doc); gone = {x for x, n in groups(doc) if n == name}; put(doc, a, "OCGs", [x for x in refs(array(doc, a, "OCGs")) if x not in gone])
    for k in ("ON", "OFF", "Order", "Locked", "AS"):
        o = array(doc, d, k)
        for x in gone: o = re.sub(rf"(?<!\d){x} 0 R", "", o)
        get(doc, d[0], d[1]+k)[0] != "null" and doc.xref_set_key(d[0], d[1]+k, o)
    for n in range(len(doc)):
        for x, _, _ in doc[n].annot_xrefs() if get(doc, doc.page_xref(n), "Annots")[0] != "null" else []:
            if of(doc, x) in gone: doc.xref_set_key(x, "OC", "null")
    for x in gone: doc.update_object(x, "<</Type/OCG/Name(Removed)/Intent/Design>>")   # not in the list any more, so nothing hides what is still marked with it


def of(doc, x):
    """The layer object something is on, or 0"""
    t, v = get(doc, x, "OC")
    if t != "xref": return 0
    o = int(v.split()[0])
    if get(doc, o, "Type")[1] == "/OCMD": o = (refs(get(doc, o, "OCGs")[1]) or [0])[0]
    return o
def adopt(doc, src):
    """After pages came in from another file: list their layers here, on or off as they were there."""
    if not spot(src): return
    was = state(src); mine = groups(doc); have = {x for x, _ in mine}; names = state(doc)
    new = [x for x in range(1, doc.xref_length()) if x not in have and get(doc, x, "Type") == ("name", "/OCG")]; N = {x: get(doc, x, "Name")[1] for x in new}; new = [x for x in new if N[x] in was]
    for on in (True, False): xs = [x for x in new if names.get(N[x], was[N[x]]) == on]; xs and register(doc, xs, on)
def bake(doc, annots=True, widgets=True):
    """Make markups part of the page. They keep their layers."""
    L = {}
    if annots and spot(doc):
        for n in range(len(doc)):
            if get(doc, doc.page_xref(n), "Annots")[0] != "null": L[n] = {x: get(doc, x, "OC")[1] for x, k, _ in doc[n].annot_xrefs() if of(doc, x)}
    A = {}   # scale areas are a help for drawing, so they stay as they are
    for n in range(len(doc)) if annots else []:
        p = doc[n]; p = p if get(doc, p.xref, "Annots")[0] != "null" else None; xs = [x for x, _, _ in p.annot_xrefs() if '"scalearea"' in get(doc, x, "PMData")[1]] if p else []
        if xs: A[n] = xs; doc.xref_set_key(p.xref, "Annots", "["+" ".join(f"{x} 0 R" for x, _, _ in p.annot_xrefs() if x not in xs)+"]")
    doc.bake(annots=annots, widgets=widgets)
    for n, xs in A.items(): x = doc.page_xref(n); t, v = get(doc, x, "Annots"); v = doc.xref_object(int(v.split()[0]), compressed=True) if t == "xref" else v if t == "array" else "[]"; doc.xref_set_key(x, "Annots", v.rstrip()[:-1]+" "+" ".join(f"{q} 0 R" for q in xs)+"]")
    for n, m in L.items():
        for x, oc in m.items():
            p = doc.page_xref(n); t, v = get(doc, p, "Resources"); r, k = (int(v.split()[0]), "") if t == "xref" else (p, "Resources/"); t, v = get(doc, r, k+"XObject")
            f = get(doc, *((int(v.split()[0]), f"Annot{x}") if t == "xref" else (r, k+f"XObject/Annot{x}")))
            if f[0] == "xref": doc.xref_set_key(int(f[1].split()[0]), "OC", oc)
