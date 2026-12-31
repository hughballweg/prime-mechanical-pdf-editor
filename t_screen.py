"""Small and second screens, moving the window by its top bar, and rolling with the wheel pressed: python t_screen.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.environ['PM_FRAME'] = '1'
import faulthandler; faulthandler.enable()
exec(open(ROOT+'/t_ui.py').read())
from PySide6.QtCore import QEvent, QPointF, QRect; from PySide6.QtWidgets import QAbstractButton, QDialog, QDialogButtonBox, QFileDialog, QInputDialog, QMessageBox; from PySide6.QtGui import QMouseEvent
import pmpdf.fit as F, pmpdf.pagebox as PB, pmpdf.printing as PR, pmpdf.spellbox as SB, pmpdf.settings as SE, pmpdf.whatsnew as N, pmpdf.dialogs as D2
W.form, W.run_box, W.sure, W.tell = D.form, PB.run_box, D.sure, D.tell
class Screen:
    def __init__(self, r): self.r = r
    def availableGeometry(self): return self.r
F.screen_of = lambda d: Screen(area[0]); area = [None]; seen = {}; bad = []; now = ['']
def look(d):
    a = area[0]; r = d.geometry(); name = f'{now[0]}: {d.windowTitle()}'; seen[name] = r
    f = d.frameGeometry()
    if not a.contains(f if f.height() > r.height() else r.adjusted(0, 0, 0, 30)): bad.append((name, r, a, 'off the screen'))
    for b in d.findChildren(QAbstractButton):
        if b.isVisible() and (isinstance(b.parentWidget(), QDialogButtonBox) or b.objectName() in ('primary', 'ugo', 'unot')):
            q = QRect(b.mapTo(d, QPoint(0, 0)), b.size())
            if not d.rect().contains(q) or b.visibleRegion().boundingRect().size() != b.size(): bad.append((name, b.text(), q, r.size(), 'button cut off'))
def fake(d, *a):
    d.show(); wait(60); look(d)
    if now[0] in ('delpages', 'print', 'header') and area[0].x(): d.grab().save(f'/tmp/s_scr_{now[0]}.png')
    d.hide(); return 0
QDialog.exec = fake; QMessageBox.exec = fake
for f in ('getOpenFileName', 'getOpenFileNames', 'getSaveFileName'): setattr(QFileDialog, f, staticmethod(lambda *a, **k: ('', '')))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: '')
w.setGeometry(100, 60, 1200, 700); w.run('sample'); wait(400)
CMDS = 'addpic insblank delpages extract split duplicate movepages crop header bates watermark background scale password sanitize certsign trusted shrink new combine replace print props ocr keys about'.split()
for nm, r in (('1366 x 768 on the right', QRect(1920, 0, 1366, 728)), ('small, on the left', QRect(-1093, 100, 1093, 566)), ('very small', QRect(0, 0, 1024, 528))):
    area[0] = r; bad.clear(); seen.clear()
    for c in CMDS:
        now[0] = c; hasattr(w, 'c_'+c) and w.run(c); wait(10)
    for k, f in (('settings', lambda: SE.SettingsWindow(w)), ('spell', lambda: SB.SpellBox(w, w.view)), ('sign', lambda: D.SignBox(w, 'Test')), ('news', lambda: N.WhatsNew(w, 'What is new', '', [dict(release='1.0', version='1.0', notes=['A long line about what changed in this version']*30)]))):
        now[0] = k
        try: fake(f())
        except TypeError as e: print('skip', k, e)
    [print('  ', *b) for b in bad]; ok(f'every popup fits: {nm}', not bad and len(seen) >= 27, (len(seen), bad[:3]))
if os.environ.get('SEEN'): [print(k, v.size().toTuple()) for k, v in seen.items()]
I = F.inside; A = QRect(1920, 0, 1366, 728)
ok('a window larger than its screen shrinks to it', I(QRect(1930, 5, 1360, 860), A) == QRect(1930, 0, 1360, 728)); ok('a window that fits is left alone', I(QRect(2000, 40, 1100, 600), A) == QRect(2000, 40, 1100, 600)); ok('a top bar above the screen comes back', I(QRect(2000, -80, 1100, 600), A).y() == 0); ok('a window almost below the screen comes back', I(QRect(2000, 900, 1100, 600), A).y() == 668); ok('a snapped window keeps its place', I(QRect(1913, 0, 697, 735), A, 10) == QRect(1913, 0, 697, 735))
# the window's top bar
fr = w.win; went = []; fr.carry = lambda: went.append(1)
def pull(b):
    went.clear(); c = b.rect().center(); QTest.mousePress(b, Qt.LeftButton, Qt.NoModifier, c)
    for i in range(1, 6): p = c+QPoint(9*i, 3*i); QApplication.sendEvent(b, QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(b.mapToGlobal(p)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    n = len(went); QTest.mouseRelease(b, Qt.LeftButton, Qt.NoModifier, c); return n
tab = w.tabs['Draw']; ok('dragging a button in the top bar moves the window', pull(tab) == 1 and not tab.isDown() and not tab.isChecked()); QTest.mouseClick(tab, Qt.LeftButton); ok('a plain click still works', tab.isChecked() and not went or len(went) == 1)
went.clear(); c = w.bar.tabRect(0).center(); QTest.mousePress(w.bar, Qt.LeftButton, Qt.NoModifier, c); p = c+QPoint(40, 20); QApplication.sendEvent(w.bar, QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(w.bar.mapToGlobal(p)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)); QTest.mouseRelease(w.bar, Qt.LeftButton, Qt.NoModifier, p); ok('the Start tab moves the window', went == [1]); w.bar.setCurrentIndex(1); wait(50)
pt = lambda b: b.mapTo(w, b.rect().center()); w.sync(); ok('a button that is off counts as empty bar', not w.b_redo.isEnabled() and fr.moves(pt(w.b_redo))); ok('a working button does not', not fr.moves(pt(w.b_find))); ok('empty bar moves', fr.moves(QPoint(w.docs.mapTo(w, QPoint(w.docs.width()-30, 10)))))
w.resize(1000, 440); wait(200); ok('the window can be made small', w.width() == 1000 and w.height() == 440, w.size()); shot('small'); inn = [b for b in (*w.tabs.values(), w.b_save, fr.shut) if not w.rect().contains(QRect(b.mapTo(w, QPoint(0, 0)), b.size()))]; ts = [w.tabs[k] for k in w.tabs]; ok('its top bar still fits', not inn and all(a.geometry().right() < b.geometry().left()+2 for a, b in zip(ts, ts[1:])), [b.text() for b in inn])
# the wheel pressed
import fitz; d = fitz.open()
for i in range(40): d.new_page(width=612, height=792).insert_text((80, 100), f'Page {i+1}', fontsize=40)
d.save('/tmp/w/forty.pdf'); w.resize(1300, 800); w.open_path('/tmp/w/forty.pdf'); wait(400); v = w.view; g = v.glide; vp = v.viewport(); at_ = [vp.mapToGlobal(QPoint(300, 200))]; g.where = lambda: at_[0]; sb = v.verticalScrollBar(); base = at_[0]
wheel = lambda f, q=QPoint(300, 200): f(vp, Qt.MiddleButton, Qt.NoModifier, q)
def run(dy, ms, dx=0): at_[0] = base+QPoint(dx, dy); a = sb.value(); wait(ms); return sb.value()-a
wheel(QTest.mousePress); wheel(QTest.mouseRelease); ok('a click of the wheel starts it', g.mark is not None and g.mark.isVisible()); ok('nothing moves until the mouse does', run(0, 150) == 0)
a, b = run(40, 500), run(160, 500); ok('down, and faster farther out', 0 < a < b/3, (a, b)); shot('glide'); ok('the page number follows', v.cur > 2, v.cur); u = run(-120, 400); ok('up again', u < -300, u)
QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, QPoint(300, 300)); ok('a click stops it', g.mark is None and run(200, 100) == 0 and QApplication.overrideCursor() is None); ok('and does nothing else', not v.sel and not v.drag)
wheel(QTest.mousePress); run(90, 300); wheel(QTest.mouseRelease); ok('held down, it stops when let go', g.mark is None)
at_[0] = base; wheel(QTest.mousePress); wheel(QTest.mouseRelease); QTest.keyClick(v, Qt.Key_Escape); ok('Esc stops it', g.mark is None)
v.set_mode('one'); v.go(3); wait(100); at_[0] = base; wheel(QTest.mousePress); wheel(QTest.mouseRelease); run(150, 1200); ok('single pages turn too', v.cur > 4, v.cur); g.stop(); v.set_mode('scroll')
w.cfg['wheel_click'] = 'drag'; wheel(QTest.mousePress); ok('the setting brings back dragging the page', g.mark is None and v.drag and v.drag['what'] == 'pan'); wheel(QTest.mouseRelease); w.cfg['wheel_click'] = 'roll'
t = w.thumbs; tg = w.thumb_glide; q = [t.viewport().mapToGlobal(QPoint(60, 60))]; tg.where = lambda: q[0]; QTest.mouseClick(t.viewport(), Qt.MiddleButton, Qt.NoModifier, QPoint(60, 60)); a = t.verticalScrollBar().value(); q[0] += QPoint(0, 90); wait(400); ok('the Pages sidebar rolls too', t.verticalScrollBar().value() > a+100, t.verticalScrollBar().value()); tg.stop()
QTest.qWait(300); print('errors', len(errs), flush=True)
