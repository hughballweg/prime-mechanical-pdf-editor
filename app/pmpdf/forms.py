"""Keeps a PDF's list of form fields right when pages come, go or change places. Without it other programs, and the next insert, don't see the fields."""
import re
import fitz
from . import layers, sheets

refs = lambda s: [int(x) for x in re.findall(r"(\d+) 0 R", s)]


def spot(doc):
    """Where the form's settings are kept: (object number, start of the key), or None"""
    c = doc.pdf_catalog(); t, v = doc.xref_get_key(c, "AcroForm")
    return (int(v.split()[0]), "") if t == "xref" else (c, "AcroForm/") if t == "dict" else None


def mend(doc, prune=False):
    """Make the list of fields match the fields that are really on the pages. prune: pages went away, so fields without a place go too."""
    live = [x for n in range(len(doc)) if doc.xref_get_key(doc.page_xref(n), "Annots")[0] != "null" for x, kind, _ in doc[n].annot_xrefs() if kind == fitz.PDF_ANNOT_WIDGET]; at = spot(doc)
    if not live and not at: return
    if not at: doc.xref_set_key(doc.pdf_catalog(), "AcroForm", "<</Fields[]/DA(/Helv 0 Tf 0 g)/DR<</Font<</Helv<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>"); at = spot(doc)
    a, k = at; get = lambda x, key: doc.xref_get_key(x, key); used, tops = {}, []
    for x in live:
        seen = {x}
        while True:
            t, v = get(x, "Parent"); up = int(v.split()[0]) if t == "xref" else 0
            if not up or up in seen: break
            used.setdefault(up, []); x in used[up] or used[up].append(x); seen.add(up); x = up
        if x not in used.get(0, []): used.setdefault(0, []).append(x)
    tops = used.pop(0, []); alive = set(live) | set(used)
    for up, new in used.items():
        old = refs(get(up, "Kids")[1]); L = [x for x in old if x in alive]; L += [x for x in new if x not in L]
        if L != old: doc.xref_set_key(up, "Kids", "["+" ".join(f"{x} 0 R" for x in L)+"]")
    t, v = get(a, k+"Fields"); v = doc.xref_object(int(v.split()[0])) if t == "xref" else v; old = refs(v); have = set(tops)
    L = [x for x in old if x in have or not prune and x not in alive]; L += [x for x in tops if x not in L]
    if L != old or t == "null": doc.xref_set_key(a, k+"Fields", "["+" ".join(f"{x} 0 R" for x in L)+"]")
    names = {}
    for x in L:   # two fields with one name would share one value
        t, s = get(x, "T")
        if t == "null": continue
        if s in names and names[s] != x: doc.xref_set_key(x, "T", text(f"{s} [{x}]"))
        else: names[s] = x
    t, v = get(a, k+"CO")
    if t == "array" and prune: L = [x for x in refs(v) if x in alive]; L != refs(v) and doc.xref_set_key(a, k+"CO", "["+" ".join(f"{x} 0 R" for x in L)+"]")
    if get(a, k+"XFA")[0] != "null": doc.xref_set_key(a, k+"XFA", "null")   # an older description of the form, no longer true for these pages


def text(s): return "<feff"+s.encode("utf-16-be").hex()+">"


def select(doc, order):
    """Keep these pages, in this order, with their form."""
    sheets.settle(doc); at = doc.xref_get_key(doc.pdf_catalog(), "AcroForm"); doc.select(order)
    if at[0] in ("xref", "dict") and doc.xref_get_key(doc.pdf_catalog(), "AcroForm")[0] == "null": doc.xref_set_key(doc.pdf_catalog(), "AcroForm", at[1])
    mend(doc, True)


def join(doc, src, frm=0, to=-1, at=-1, fields=True):
    """Put pages of another file into this one, with filled in fields and what is typed in them."""
    sheets.settle(src); sheets.settle(doc); last = len(src)-1 if to < 0 else to; names = [sheets.get(src, n) for n in range(frm, last+1)]; N = len(doc)
    mend(src); mend(doc); doc.insert_pdf(src, from_page=frm, to_page=to, start_at=at, widgets=fields); mend(doc); layers.adopt(doc, src)
    for i, q in enumerate(names): any(q) and sheets.put(doc, (N if at < 0 else at)+i, *q)
