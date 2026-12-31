"""More than one scale on a sheet: areas with a scale of their own, and what is drawn in and out of them."""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz as F
from pmpdf.engine import Pdf
w.resize(1440, 900); wait(200); w.open_path(ROOT+'/app/sample.pdf'); wait(500); v = w.view; p = w.pdf
eighth, half, inch3 = (G.scale_named(s) for s in ('1/8" = 1\'-0"', '1/2" = 1\'-0"', '3" = 1\'-0"')); ok('scales by name', eighth and half and inch3 and eighth["k"] == 96/72, eighth)
near = lambda a, b: abs(a-b) < .02; M = lambda x: next(m for m in p.marks(0) if m["xref"] == x); by = lambda i: next((m for m in p.marks(0) if m.get("id") == i), None)
if 0 not in p.scales: p.set_scale(eighth, [0], False)
S0 = p.scales[0]; duct = lambda i, x, y: {"type": "duct", "id": i, "pts": [[x, y], [x+100, y]], "gap": 24/S0["k"], "real": 24, "scale": S0, "cad": 1, "color": "#1565c0", "width": 2, "size": 9, "op": 1, "k": 2}
p.add_mark(0, duct("in", 500, 500)); p.add_mark(0, duct("out", 500, 900)); p.add_mark(0, {"type": "length", "id": "len", "pts": [[450, 450], [522, 450]], "color": "#1565c0", "width": 2, "size": 9, "op": 1, "k": 2}); w.sync()
g0 = by("in")["gap"]; answer({"s": half["name"], "box": True}); w.run("t:scalearea"); wait(80); shot('sc0'); drag(0, (400, 400), (800, 700)); wait(100)
A = p.areas(0); ok('area made', len(A) == 1 and A[0]["scale"]["name"] == half["name"] and abs(A[0]["box"][0]-400) < 4); ok('and picked', v.sel == [A[0]["xref"]] and w.wscale.isVisible())
ok('a dimension in it reads at its scale', G.measured(by("len")) == "2'-0\"", G.measured(by("len"))); ok('a duct in it keeps its real width', near(by("in")["real"], 24) and near(by("in")["gap"], 24/half["k"]), (g0, by("in")["gap"])); ok('its drawn length is the same', by("in")["pts"][1][0] == 600); ok('one outside does not change', near(by("out")["gap"], g0))
B = [m for m in p.marks(0) if m["type"] == "scalebox" and m.get("area")]; ok('its own scale box', len(B) == 1 and B[0]["scale"]["name"] == half["name"]); shot('sc1')
ok('page scale is the same', p.scales[0] == S0)
def line(a, b):
    w.run("t:cad:line"); click(0, *a); click(0, *b); wait(40); v.done_tool() if v.cp else None; return [m for m in p.marks(0) if m["type"] == "line"][-1]
w.cfg["snap"] = False; a = line((450, 600), (522, 600)); ok('drawn inside', a["scale"]["name"] == half["name"] and abs(G.path_len(a["pts"])*half["k"]-24) < 1.5, G.measured(a)); b = line((900, 1000), (972, 1000)); ok('drawn outside', b["scale"] == S0)
w.run("t:cad:line"); click(0, 450, 650); keys("3'"); QTest.keyClick(v, Qt.Key_Return); wait(60); a = [m for m in p.marks(0) if m["type"] == "line"][-1]; ok('typed size uses the area', near(G.path_len(a["pts"]), 36/half["k"]), G.path_len(a["pts"])); w.run("t:select"); wait(30)
n = len(p.marks(0)); v.pick([by("out")["xref"]], 0); old = [dict(by("out"))]; m = dict(old[0]); m["pts"] = [[500, 560], [600, 560]]; p.set_marks(0, [m], old); w.sync(); ok('moved into it, keeps its width', near(by("out")["gap"], 24/half["k"]) and near(by("out")["real"], 24)); p.undo(); w.sync(); ok('undo', near(by("out")["gap"], g0))
mid = v.mark_at((0, 700, 660)); ok('a click inside does not pick the area', not mid or mid["type"] != "scalearea", mid and mid["type"]); e = v.mark_at((0, 800, 550)); ok('its edge does', e and e["type"] == "scalearea")
answer({"s": inch3["name"]}); click(0, 800, 550); w.wscale.click(); wait(60); ok('change its scale', p.areas(0)[0]["scale"]["name"] == inch3["name"] and near(by("in")["gap"], 24/inch3["k"]) and G.measured(by("len")).startswith("0'-4") , G.measured(by("len"))); B = [m for m in p.marks(0) if m["type"] == "scalebox" and m.get("area")]; ok('its scale box follows', len(B) == 1 and B[0]["scale"]["name"] == inch3["name"])
answer({"d": "10'"}); a = p.areas(0)[0]; w.measure_known(); click(0, 420, 480); click(0, 540, 480); wait(80); ok('measured inside sets the area', abs(p.areas(0)[0]["scale"]["k"]-1) < .02 and p.scales[0] == S0, p.areas(0)[0]["scale"])
answer({"s": eighth["name"], "a": False}); v.pick([], 0); w.c_scale(); wait(40); ok('page scale leaves the area', p.scales[0]["name"] == eighth["name"] and abs(p.areas(0)[0]["scale"]["k"]-1) < .02)
p.add_area(0, [420, 420, 120, 60], half, False); w.sync(); ok('the smaller of two areas counts', by("len")["scale"]["name"] == half["name"])
q = Pdf(data=p.data()); ok('kept in the file', len(q.areas(0)) == 2 and q.scale_at(0, (430, 430))["name"] == half["name"]); q = Pdf(data=p.extract([0])); ok('and in extracted pages', len(q.areas(0)) == 2)
q = Pdf(data=p.data()); q.flatten(); ok('flatten leaves the areas', len(q.areas(0)) == 2 and not any(m["type"] == "duct" for m in q.marks(0)))
from pmpdf.printing import PrintBox
from pmpdf import window as WM
box = PrintBox(w, p, v, WM.ranges); P = lambda dl: (lambda pm: pm.pixel(1, 1))(dl.get_pixmap(clip=F.Rect(798, 598, 802, 602), alpha=0)); K = lambda d: F.Matrix(1, 1)
tag = G.area_tag(max(p.areas(0), key=lambda a: a["box"][2]))[0]; c = F.Rect(tag[0]+2, tag[1]+1, tag[0]+4, tag[1]+3); seen = lambda dl: dl.get_pixmap(clip=c, alpha=0).pixel(1, 1); ok('the outline is not printed', seen(v.list(0)) != seen(box.list(0)) and seen(v.list(0))[1] < 90, (seen(v.list(0)), seen(box.list(0)))); box.close()
big = max(p.areas(0), key=lambda a: a["box"][2]); small = min(p.areas(0), key=lambda a: a["box"][2]); p.remove_marks(0, [small["xref"]]); p.remove_marks(0, [next(a for a in p.areas(0))["xref"]]); w.sync(); ok('deleted: back to the page scale', not p.areas(0) and by("len")["scale"] == p.scales[0] and near(by("in")["gap"], 24/p.scales[0]["k"]) and near(by("in")["real"], 24)); ok('and its scale box is gone', not any(m.get("area") for m in p.marks(0)))
print('errors', len(errs), errs[:3])
