"""Symbols: placing them at their real size, tags, turning, words, own symbols."""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
from pmpdf import symbols as SY
from pmpdf.engine import Pdf
w.resize(1440, 900); wait(200); w.open_path(ROOT+'/app/sample.pdf'); wait(500); v = w.view; p = w.pdf; near = lambda a, b, e=.05: abs(a-b) < e; S = lambda: [m for m in p.marks(0) if m["type"] == "symbol"]
p.set_scale(G.scale_named('1/8" = 1\'-0"'), [0], False); w.sync(); K = p.scales[0]["k"]; w.cfg["snap"] = False
w.show_panel("symbols"); wait(150); ok('every symbol has a button', len(w.span.buttons) == len(SY.L), len(w.span.buttons)); shot('sy0')
w.span.find.setText("vav"); wait(50); ok('search', [k for k, b in w.span.buttons.items() if b.isVisible()] == ["vav", "fpb"], [k for k, b in w.span.buttons.items() if b.isVisible()]); w.span.find.setText("")
wait(30); w.span.buttons["supply"].click(); wait(60); ok('ready to place', v.tool == "symbol" and w.span.buttons["supply"].isChecked()); QTest.mouseMove(v.viewport(), at(0, 500, 800)); wait(30)
click(0, 500, 800); click(0, 600, 800); wait(60); ok('one click each', len(S()) == 2 and v.tool == "symbol", len(S())); a = S()[0]; ok('real size', near(a["box"][2]*K, 24) and a["real"][0] == 24 and G.measured(a) == '24" × 24"', (a["box"], G.measured(a))); ok('where I clicked', near(a["box"][0]+a["box"][2]/2, 500, 3))
w.take_symbol("vav"); click(0, 700, 800); click(0, 800, 800); QTest.keyClick(v, Qt.Key_R); click(0, 900, 800); wait(60); s = [m for m in S() if m["sym"] == "vav"]; ok('numbers count up', [m["text"] for m in s] == ["VAV-1", "VAV-2", "VAV-3"], [m["text"] for m in s]); ok('R turns it', s[2]["rot"] == 90 and near(s[2]["box"][3]*K, 36) and near(s[2]["box"][2]*K, 24), s[2]["box"])
w.take_symbol("dtag"); click(0, 500, 860); wait(40); t = [m for m in S() if m["sym"] == "dtag"][0]; ok('tags do not depend on the scale', not t.get("real") and near(t["box"][2], 30*G.page_k(*p.size(0))))
QTest.keyClick(v, Qt.Key_Escape); wait(30); ok('Esc stops', v.tool == "select" and not w.span.buttons["dtag"].isChecked())
answer({"t": "S-2", "u": "350", "c": ""}); w.symbol_form(0, t); wait(40); t = [m for m in S() if m["sym"] == "dtag"][0]; ok('words changed', (t["text"], t["sub"]) == ("S-2", "350"))
a = S()[0]; answer({"w": "12\"", "h": "2'"}); w.a_size((0, a)); wait(40); a = next(m for m in S() if near(m["box"][0]+m["box"][2]/2, 500, 3) and m["sym"] == "supply"); ok('typed size', a["real"] == [12, 24] and near(a["box"][2]*K, 12) and near(a["box"][3]*K, 24), a["real"])
w.take_symbol("supply"); ok('the next one is the same size', w.place["real"] == [12, 24]); v.set_tool("select")
c = lambda m: (m["box"][0]+m["box"][2]/2, m["box"][1]+m["box"][3]/2); s0 = [(m["sym"], c(m), m["real"]) for m in S() if m.get("real")]; p.set_scale(G.scale_named('1/4" = 1\'-0"'), [0], False); w.sync(); s1 = [(m["sym"], c(m), m["real"]) for m in S() if m.get("real")]; ok('a new scale keeps real sizes and places', all(x[0] == y[0] and near(x[1][0], y[1][0]) and all(near(i, j, .2) for i, j in zip(x[2], y[2])) for x, y in zip(s0, s1)) and near(next(m for m in S() if m["sym"] == "vav")["box"][2]*p.scales[0]["k"], 36)); p.undo(); w.sync()
a = next(m for m in S() if m["sym"] == "vav"); v.pick([a["xref"]], 0); wait(60); ok('sizes can be typed on the right', w.dims(a) == {"w": "3'-0\"", "h": "2'-0\""}, w.dims(a)); w.set_dim("w", "4'"); wait(40); ok('and change it', near(next(m for m in S() if m["xref"] == v.sel[0])["real"][0], 48)); w.set_opt("color", "#e0232e"); ok('color', next(m for m in S() if m["xref"] == v.sel[0])["color"] == "#e0232e"); shot('sy1')
# one's own
x = p.add_marks([(0, {"type": "rect", "box": [1000, 800, 40, 20], "color": "#e0232e", "op": 1, "width": 1, "k": 1}), (0, {"type": "ellipse", "box": [1010, 800, 20, 20], "color": "#1b8a3a", "fill": "#1b8a3a", "fop": .5, "op": 1, "width": 1, "k": 1})]); w.sync(); v.pick(x, 0); answer({"n": "My unit", "s": "real"}); w.own_symbol(); wait(80); own = w.cfg["symbols"][0]; ok('saved my own', own["name"] == "My unit" and near(own["real"][0], 41*K, .2) and "my:"+own["id"] in w.span.buttons, own.get("real")); shot('sy2')
import json; json.dumps(w.cfg); w.take_symbol("my:"+own["id"]); click(0, 1100, 900); wait(50); m = S()[-1]; ok('and placed it', m["name"] == "My unit" and near(m["box"][2], 41, .2)); f = p.doc[0].get_pixmap(clip=__import__("fitz").Rect(1098, 898, 1102, 902)).pixel(1, 1); ok('it is drawn', f[1] > f[0], f)
v.set_tool("select"); q = Pdf(data=p.data()); ok('kept in the file', sum(m["type"] == "symbol" for m in q.marks(0)) == len(S()) and any(m.get("art") for m in q.marks(0)))
from pmpdf import menus as MN
m = S()[0]; h = (0, *c(m)); v.pick([m["xref"]], 0); M = MN.build(w, h) if hasattr(MN, "build") else None; ok('menu', M.find("Size and words") is not None, M.names()[:4]); n0 = len(S()); w.marks_copy(); wait(30); ok('duplicate', len(S()) == n0+1)
for i, k in enumerate(SY.L): a = SY.start(k); p.place = None; w.place = a; b = w.symbol_at(0, 100+i*50, 1050); G.shapes(b); b["rot"] = 90; G.shapes(b)
ok('all of them can be drawn', True); m = w.symbol_menu("my:"+own["id"]); m.find("Delete").trigger(); wait(40); ok('deleted from the list', not w.cfg["symbols"] and "my:"+own["id"] not in w.span.buttons)
print('errors', len(errs), errs[:3])
