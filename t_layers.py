"""Layers: drawing on them, showing, hiding and printing them, and keeping them in the file and between files."""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz as F
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint
from pmpdf import layers as LY
from pmpdf.engine import Pdf
w.resize(1440, 900); wait(200); w.open_path(ROOT+'/app/sample.pdf'); wait(500); v = w.view; p = w.pdf
R = lambda x, y, c, **k: {"type": "rect", "box": [x, y, 200, 120], "color": c, "fill": c, "fop": 1, "op": 1, "width": 2, **k}
def dot(d, x, y, n=0): pm = d[n].get_pixmap(clip=F.Rect(x-2, y-2, x+2, y+2)); return pm.pixel(1, 1)
red = lambda d, x=500, y=460: dot(d, x, y)[0] > 200 and dot(d, x, y)[1] < 90
names = lambda q=None: [n for n, *_ in (q or p).layers()]; on = lambda q=None: {n: o for n, o, _ in (q or p).layers()}; lay = lambda x, q=None: next(m["layer"] for m in (q or p).marks(0) if m["xref"] == x)
w.show_panel("layers"); wait(80); ok('nothing to list at first', not w.lpan.list.isVisible() and w.lpan.usual.isVisible()); shot('ly0')
w.lpan.usual.click(); wait(80); ok('usual layers', names() == ["Supply", "Return", "Exhaust", "Notes"], names()); ok('drawing on the first', p.layer == "Supply")
a = p.add_mark(0, R(400, 400, "#e0232e")); w.draw_on("Return"); b = p.add_mark(0, R(700, 400, "#1565c0")); w.sync(); wait(60)
ok('each drawing is on its layer', (lay(a), lay(b)) == ("Supply", "Return")); ok('it shows', red(p.doc))
def press(name, what):
    L = w.lpan.list; i = next(L.item(k) for k in range(L.count()) if L.item(k).data(Qt.UserRole)[0] == name); r = L.visualItemRect(i); QTest.mouseClick(L.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint({"eye": r.left()+20, "print": r.right()-22, "draw": r.center().x()}[what], r.center().y())); wait(60)
press("Supply", "eye"); ok('the eye hides it', not on()["Supply"] and not red(p.doc)); ok('and it can not be picked', a not in [m["xref"] for m in v.marks(0)] and a in [m["xref"] for m in p.marks(0)]); shot('ly1')
c = p.add_mark(0, R(1000, 400, "#1b8a3a")); w.sync(); ok('still hidden after an edit', not on()["Supply"] and not red(p.doc)); p.undo(); w.sync(); ok('and after undo', not on()["Supply"])
q = Pdf(data=p.data()); ok('and in the saved file', not on(q)["Supply"] and not red(q.doc) and names(q) == names())
press("Supply", "eye"); ok('and shows again', red(p.doc)); press("Return", "draw"); ok('a click picks the layer to draw on', p.layer == "Return"); press("Return", "eye"); ok('hiding it stops drawing on it', p.layer == ""); press("Return", "eye")
press("Supply", "print"); ok('not printed', not dict((n, o) for n, _, o in p.layers())["Supply"] and red(p.doc))
from pmpdf.printing import PrintBox
from pmpdf import window as WM
box = PrintBox(w, p, v, WM.ranges); pix = lambda: red(type('D', (), {'__getitem__': lambda s, n: type('P', (), {'get_pixmap': lambda t, clip: box.list(n).get_pixmap(clip=clip, matrix=F.Identity, alpha=0)})()})())
ok('left off the paper', not pix()); box.lay.setCurrentIndex(1); ok('all layers on paper', pix()); box.lay.setCurrentIndex(2); box.show(); wait(200); box.grab().save('/tmp/s_ly2.png') if os.name != 'nt' else None; ok('list to choose from', box.llist.isVisible() and not pix()); box.llist.item(0).setCheckState(Qt.Checked); ok('chosen layer prints', pix()); box.llist.item(0).setCheckState(Qt.Unchecked); ok('screen unchanged', not pix() and red(p.doc)); box.marks.setChecked(False); ok('without markups', not pix()); box.close()
press("Supply", "print"); w.set_tool("select") if hasattr(w, "set_tool") else v.set_tool("select"); a = next(m["xref"] for m in p.marks(0) if m["layer"] == "Supply" and m["type"] == "rect"); v.pick([a], 0); wait(80)
ok('the panel names the layer', w.draw.layer.currentText() == "Supply"); shot('ly3'); w.to_layer("Notes"); wait(60); ok('moved to another layer', lay(v.sel[0]) == "Notes"); p.undo(); w.sync(); wait(40); a = next(m["xref"] for m in p.marks(0) if m.get("box", [0])[0] == 400 and m["type"] == "rect"); ok('one undo puts it back', lay(a) == "Supply")
v.pick([a], 0); w.set_opt("color", "#e0232e"); w.set_opt("width", 5); wait(40); ok('changing it keeps the layer', lay(v.sel[0]) == "Supply"); w.marks_copy(); wait(40); ok('so does a duplicate', lay(v.sel[0]) == "Supply"); w.marks_gone()
answer({"n": "Demolition"}); n = w.name_layer(); wait(40); ok('new layer', n == "Demolition" and names()[-1] == n and p.layer == n); answer({"n": "Größe (alt)"}); w.name_layer("Demolition"); wait(40); ok('renamed', names()[-1] == "Größe (alt)" and p.layer == names()[-1]); q = Pdf(data=p.data()); ok('any letters are kept', names(q) == names())
x = p.add_mark(0, R(1000, 700, "#e0232e")); p.drop_layer("Größe (alt)"); w.sync(); ok('deleted, drawing stays', "Größe (alt)" not in names() and red(p.doc, 1100, 760) and lay(next(m["xref"] for m in p.marks(0) if m.get("box", [0])[0] == 1000)) == "")
# other files
q = Pdf(path=ROOT+'/app/sample.pdf'); q.insert_pdf(F.open(stream=p.data(), filetype="pdf"), 0); ok('layers come along to another file', set(names(q)) == {"Supply", "Return"} and any(m["layer"] == "Supply" for m in q.marks(0)), names(q)); q.show_layers({"Supply": False}); ok('and work there', not red(q.doc))
q.insert_pdf(F.open(stream=p.data(), filetype="pdf"), 0); ok('same names count as one', len(names(q)) == 2, names(q)); ok('new pages follow what shows', not red(q.doc)); q.show_layers({"Supply": True}); ok('both pages show', red(q.doc) and dot(q.doc, 500, 460, len(p))[0] > 200)
e = Pdf(data=p.extract([0])); ok('extract keeps layers', "Supply" in names(e) and red(e.doc)); e = Pdf(data=p.extract([0], "flat")); ok('flat too', red(e.doc) and not any(m["type"] == "rect" for m in e.marks(0))); e.show_layers({"Supply": False}); ok('flat parts can be hidden', not red(e.doc))
p.show_layers({"Supply": False}); p.flatten(); w.sync(); ok('flatten does not bring back a hidden layer', not red(p.doc)); p.show_layers({"Supply": True}); ok('it is still there', red(p.doc)); p.undo(); w.sync()
a = next(m["xref"] for m in p.marks(0) if m["layer"] == "Supply" and m["type"] == "rect"); p.settle(0, [a]); w.sync(); p.show_layers({"Supply": False}); ok('make part of the page keeps the layer', not red(p.doc)); p.show_layers({"Supply": True}); ok('and shows', red(p.doc))
m = w.layer_menu("Return"); ok('menu', "Show only this layer" in m.names() and "Rename" in m.names()); w.pdf.show_layers({k: k == "Return" for k in names()}); ok('only one', [k for k, o in on().items() if o] == ["Return"])
[p.show_layers({k: True}) for k in names()]; ok('list survives all that', len(names()) == 4, names())
p.show_layers({"Supply": False}); b = p.add_mark(0, {"type": "redact", "quads": [[[400, 400], [600, 400], [600, 520], [400, 520]]], "color": "#111111"}); p.apply_redactions(); ok('redaction leaves hidden layers off', not on()["Supply"]); p.show_layers({"Supply": True}); ok('and removes what was on them', not red(p.doc, 500, 460))
print('errors', len(errs), errs[:3])
