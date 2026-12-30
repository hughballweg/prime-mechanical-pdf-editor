"""Two windows on real Windows, moved about with a real mouse, over and over: python t_two.py (installed program)"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
import faulthandler; faulthandler.enable()
exec(open(ROOT+'/t_ui.py').read())
import ctypes, threading, random; from ctypes import wintypes as T
from pmpdf.window import Window
U = ctypes.windll.user32; U.SendMessageW.argtypes = [T.HWND, T.UINT, T.WPARAM, T.LPARAM]; nap = time.sleep; done = []; stage_ = ['start']; R = random.Random(7)
def rect(h): r = T.RECT(); U.GetWindowRect(T.HWND(h), ctypes.byref(r)); return [r.left, r.top, r.right, r.bottom]
def to(x, y): U.SetCursorPos(int(x), int(y)); U.mouse_event(1, 0, 0, 0, 0); nap(.012)
def drag(a, b, n=12, after=.12):
    to(*a); nap(.05); U.mouse_event(2, 0, 0, 0, 0); nap(.06)
    for i in range(1, n+1): to(a[0]+(b[0]-a[0])*i/n, a[1]+(b[1]-a[1])*i/n)
    U.mouse_event(4, 0, 0, 0, 0); nap(after)
calls = []
def gui(f):
    """Run on the window's own thread and wait for the answer."""
    box = []; calls.append((f, box)); t = time.time()
    while not box and time.time()-t < 20: nap(.01)
    if not box: raise RuntimeError('the window did not answer during '+stage_[0])
    if isinstance(box[0], Exception): raise box[0]
    return box[0]
def pump():
    while calls:
        f, box = calls.pop(0)
        try: box.append(f() or 0)
        except Exception as e: box.append(e)
def spot(o):
    """An empty part of the row of tabs, and the first file's tab, in screen pixels"""
    def f(): k = o.devicePixelRatioF(); g = lambda q, p: (lambda s: (s.x(), s.y()))(q.mapToGlobal(p)); r = rect(int(o.winId())); t = o.bar.tabRect(1); a, b = o.mapToGlobal(QPoint(0, 0)), o.bar.mapToGlobal(t.center()); return int(o.winId()), (r[0]+(r[2]-r[0])*.62, r[1]+76*k), (r[0]+(b.x()-a.x())*k, r[1]+(b.y()-a.y())*k), o.bar.count()
    return gui(f)
def dpi(h, v):
    r = rect(h); q = T.RECT(r[0], r[1], r[0]+int((r[2]-r[0])), r[3]); U.SendMessageW(T.HWND(h), 0x02E0, v | v << 16, ctypes.addressof(q))
def work():
    try:
        for turn in range(int(os.environ.get('TURNS', '14'))):
            stage_[0] = f'{turn} tab out'; a = gui(lambda: Window.ALL[0]); gui(lambda: (a.raise_(), a.activateWindow())); h, e, t, n = spot(a); print(turn, 'files', n-1, 'windows', gui(lambda: len(Window.ALL)), flush=True)
            drag(t, (t[0]+R.randint(120, 400), t[1]+R.randint(250, 420)), 14, .5); two = gui(lambda: len(Window.ALL))
            if two != 2: print('windows', two, spot(a), flush=True); ok('second window', False); return
            b = gui(lambda: Window.ALL[1])
            for i in range(8):
                o = b if i % 3 else a; stage_[0] = f'{turn} move {i}'; gui(lambda: (o.raise_(), o.activateWindow())); h, e, t, n = spot(o); drag(e, (e[0]+R.randint(-250, 250), max(90, e[1]+R.randint(-150, 250))), R.choice((4, 10, 25)), R.choice((.01, .1)))
            stage_[0] = f'{turn} scale change'; H = [spot(o)[0] for o in (a, b)]
            for v in (144, 96, 120, 96): [dpi(q, v) for q in H]; nap(.15); h, e, t, n = spot(b); drag(e, (e[0]+40, e[1]+30), 6, .05)
            stage_[0] = f'{turn} full size and off again'; h, e, t, n = spot(b); drag(e, (e[0], 0), 10, .5); h, e, t, n = spot(b); drag(e, (e[0]-80, e[1]+200), 12, .3); gui(lambda: (b.showNormal(), b.resize(1200, 700), b.move(60, 40)) and 0)
            stage_[0] = f'{turn} window carried by its only tab'; h, e, t, n = spot(b); drag(t, (t[0]+200, t[1]+180), 12, .4)
            stage_[0] = f'{turn} menu open while moved'; h, e, t, n = spot(b); drag(e, (e[0]+30, e[1]+20), 4, .05)
            stage_[0] = f'{turn} tab back'; gui(lambda: (a.move(20, 10), a.resize(1200, 640), b.move(180, 330), b.raise_(), b.activateWindow()) and 0); nap(.3); h, e, t, n = spot(b); s = spot(a)
            if turn % 2: drag(t, (s[1][0], s[1][1]), 14, .5)
            else: gui(lambda: b.send_doc(b.doc, a, 1)); nap(.3)
            stage_[0] = f'{turn} one window again'; k = gui(lambda: len(Window.ALL)); k == 1 or gui(lambda: [b.close_doc(1), b.close()] and 0); gui(lambda: a.bar.count() < 3 and a.open_path(ROOT+'/app/sample.pdf') and 0); nap(.1)
        ok('two windows moved about without trouble', True)
    except Exception as e: errs.append(e); traceback.print_exc(); print('during', stage_[0], flush=True)
    done.append(1)
w.cfg.update(side=True); w.setGeometry(40, 30, 1250, 700); w.open_path(ROOT+'/app/sample.pdf'); w.open_path(ROOT+'/testdata/q.pdf'); w.raise_(); w.activateWindow(); wait(500); app.setQuitOnLastWindowClosed(False)
threading.Thread(target=work, daemon=True).start(); t0 = time.time(); K = QTimer(); K.timeout.connect(pump); K.start(5)
def look():
    if done or time.time()-t0 > 200: ok('finished', bool(done), stage_[0]); print('errors', len(errs), flush=True); os._exit(0)
Z = QTimer(); Z.timeout.connect(look); Z.start(100); app.exec()
