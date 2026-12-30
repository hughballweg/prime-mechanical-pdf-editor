"""Two windows on real Windows, moved about with a real mouse, over and over: python t_two.py (installed program)"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
import faulthandler, gc; faulthandler.enable()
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
calls = []; tidied = [time.time()]; worst = [0]
def gui(f):
    """Run on the window's own thread and wait for the answer."""
    box = []; calls.append((f, box)); t = time.time()
    while not box and time.time()-t < 20: nap(.01)
    if not box: raise RuntimeError('the window did not answer during '+stage_[0])
    if isinstance(box[0], Exception): raise box[0]
    return box[0]
def pump():
    if time.time()-tidied[0] > 4: tidied[0] = time.time(); gc.collect()   # as main.py does: only on this thread
    beat[0] = time.time()
    while calls:
        f, box = calls.pop(0)
        try: box.append(f() or 0)
        except Exception as e: box.append(e)
def spot(o):
    """An empty part of the row of tabs, and the first file's tab, in screen pixels"""
    def f(): k = o.devicePixelRatioF(); g = lambda q, p: (lambda s: (s.x(), s.y()))(q.mapToGlobal(p)); r = rect(int(o.winId())); t = o.bar.tabRect(1); a, b = o.mapToGlobal(QPoint(0, 0)), o.bar.mapToGlobal(t.center()); return int(o.winId()), (r[0]+(r[2]-r[0])*.62, r[1]+76*k), (r[0]+(b.x()-a.x())*k, r[1]+(b.y()-a.y())*k), o.bar.count()
    return gui(f)
scale = {}
def dpi(h, v):
    """What Windows sends when a window lands on a screen with another scaling, with the size it suggests"""
    old = scale.get(h, 96); scale[h] = v; r = rect(h); q = T.RECT(r[0], r[1], r[0]+(r[2]-r[0])*v//old, r[1]+(r[3]-r[1])*v//old); t = time.time(); U.SendMessageW(T.HWND(h), 0x02E0, v | v << 16, ctypes.addressof(q)); print('  scaling', old, 'to', v, 'took', round(time.time()-t, 2), 's, size', [r[2]-r[0], r[3]-r[1]], 'to', [q.right-q.left, q.bottom-q.top], 'became', (lambda z: [z[2]-z[0], z[3]-z[1]])(rect(h)), flush=True)
beat = [time.time()]; slow = {}
def watch():
    """Notes where the program is whenever its window does not answer for a while."""
    me = threading.main_thread().ident
    while not done:
        nap(.05); g = time.time()-beat[0]
        if stage_[0].startswith('held'): worst[0] = max(worst[0], g)
        if g > .35:
            f = sys._current_frames().get(me); at = [f'{os.path.basename(x.filename)}:{x.lineno} {x.name}' for x in traceback.extract_stack(f)][-7:]; k = (stage_[0], ' < '.join(at[::-1])); slow[k] = max(slow.get(k, 0), g)
def carried(o, name, start, steps, v=None):
    """Holds the window with the mouse the whole way, onto a screen with another scaling and back, and times the longest silence."""
    h = spot(o)[0]; to(*start); nap(.05); worst[0] = 0; U.mouse_event(2, 0, 0, 0, 0); nap(.1); stage_[0] = 'held '+name
    for i, (x, y) in enumerate(steps):
        to(x, y); nap(.03)
        if v and i in v: dpi(h, v[i])
    t = time.time(); gui(lambda: 0); worst[0] = max(worst[0], time.time()-t); stage_[0] = name+' let go'; U.mouse_event(4, 0, 0, 0, 0); nap(1.5); print('LONGEST SILENCE', name, round(worst[0], 2), 's', flush=True); return worst[0]
def work():
    try:
        a = gui(lambda: Window.ALL[0]); h, e, t, n = spot(a); drag(t, (t[0]+300, t[1]+300), 14, .8); b = gui(lambda: Window.ALL[1]); gui(lambda: (b.setGeometry(60, 40, 1250, 700), b.raise_(), b.activateWindow()) and 0); nap(1.5); L = []
        h, e, t, n = spot(b); walk = [(e[0]+i*4, e[1]+i*3) for i in range(60)]; L.append(carried(b, 'plain move', e, walk)); gui(lambda: b.setGeometry(60, 40, 1250, 700)); nap(1)
        h, e, t, n = spot(b); walk = [(e[0]+i*4, e[1]+i*3) for i in range(60)]; L.append(carried(b, 'between screens', e, walk, {10: 144, 25: 96, 40: 144, 55: 96})); gui(lambda: b.setGeometry(60, 40, 1250, 700)); nap(1)
        for size in (None, 1.5): gui(lambda: b.cfg.update(bar_size=size)); r = rect(h); p = (r[2]-3, (r[1]+r[3])/2); L.append(carried(b, f'made wider, toolbar size {size}', p, [(p[0]+i*9, p[1]) for i in range(60)])); print('width', rect(h)[2]-rect(h)[0], 'u', gui(lambda: b.u)); gui(lambda: b.setGeometry(60, 40, 1250, 700)); nap(1)
        gui(lambda: b.cfg.update(bar_size=None) or 0); ok('the window keeps up with the mouse', max(L) < .6, L); gui(lambda: (b.send_doc(b.doc, a, 1), a.setGeometry(40, 30, 1250, 700)) and 0); nap(.5); gui(lambda: len(Window.ALL) > 1 and b.close() and 0)
        for turn in range(int(os.environ.get('TURNS', '2'))):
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
            if gui(lambda: len(Window.ALL)) == 1: continue   # let go over the other window's tabs
            stage_[0] = f'{turn} menu open while moved'; h, e, t, n = spot(b); drag(e, (e[0]+30, e[1]+20), 4, .05)
            stage_[0] = f'{turn} tab back'; gui(lambda: (a.move(20, 10), a.resize(1200, 640), b.move(180, 330), b.raise_(), b.activateWindow()) and 0); nap(.3); h, e, t, n = spot(b); s = spot(a)
            if turn % 2: drag(t, (s[1][0], s[1][1]), 14, .5)
            else: gui(lambda: b.send_doc(b.doc, a, 1)); nap(.3)
            stage_[0] = f'{turn} one window again'; k = gui(lambda: len(Window.ALL)); k == 1 or gui(lambda: [b.close_doc(1), b.close()] and 0); gui(lambda: a.bar.count() < 3 and a.open_path(BIG) and 0); nap(.1)
        ok('two windows moved about without trouble', True)
    except Exception as e: errs.append(e); traceback.print_exc(); print('during', stage_[0], flush=True)
    done.append(1)
w.cfg.update(side=True); w.setGeometry(40, 30, 1250, 700); BIG = '/tmp/w/big.pdf'
def big():
    import fitz; d = fitz.open(); p = d.new_page(width=2592, height=1728); R2 = random.Random(1); out = []
    for i in range(90000): x, y = R2.random()*2500, R2.random()*1700; out.append(f'{x:.1f} {y:.1f} m {x+R2.random()*60:.1f} {y+R2.random()*60:.1f} l S')
    p.insert_text((100, 100), 'BIG PLAN', fontsize=40); x = d.get_new_xref(); d.update_object(x, '<<>>'); d.update_stream(x, ('.3 w '+'\n'.join(out)).encode()); c = p.get_contents(); d.xref_set_key(p.xref, 'Contents', '['+' '.join(f'{q} 0 R' for q in (*c, x))+']'); d.save(BIG, deflate=True)
big(); w.open_path(BIG); w.open_path(BIG); w.raise_(); w.activateWindow(); wait(500); app.setQuitOnLastWindowClosed(False)
gc.disable(); threading.Thread(target=watch, daemon=True).start(); threading.Thread(target=work, daemon=True).start(); t0 = time.time(); K = QTimer(); K.timeout.connect(pump); K.start(5)
def look():
    if done or time.time()-t0 > 200: ok('finished', bool(done), stage_[0]); [print(round(v, 1), 's', *k) for k, v in sorted(slow.items(), key=lambda q: -q[1])[:14]]; print('errors', len(errs), flush=True); os._exit(0)
Z = QTimer(); Z.timeout.connect(look); Z.start(100); app.exec()
