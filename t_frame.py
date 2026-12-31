"""The window's own frame, on real Windows with real mouse moves: python t_frame.py (installed program)"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import ctypes, threading; from ctypes import wintypes as T
U=ctypes.windll.user32; H=T.HWND(int(w.winId())); log=[]; done=[]
class MI(ctypes.Structure): _fields_=[('size',T.DWORD),('all',T.RECT),('work',T.RECT),('flags',T.DWORD)]
U.MonitorFromWindow.restype=ctypes.c_void_p; U.GetMonitorInfoW.argtypes=[ctypes.c_void_p,ctypes.POINTER(MI)]
def rect(): r=T.RECT(); U.GetWindowRect(H,ctypes.byref(r)); return [r.left,r.top,r.right,r.bottom]
def client(): r=T.RECT(); U.GetClientRect(H,ctypes.byref(r)); p=T.POINT(0,0); U.ClientToScreen(H,ctypes.byref(p)); return [p.x,p.y,p.x+r.right,p.y+r.bottom]
def screen(): m=MI(ctypes.sizeof(MI)); U.GetMonitorInfoW(U.MonitorFromWindow(H,2),ctypes.byref(m)); f=lambda r:[r.left,r.top,r.right,r.bottom]; return f(m.all),f(m.work)
nap=time.sleep
def to(x,y): U.SetCursorPos(int(x),int(y)); U.mouse_event(1,0,0,0,0); nap(.12)
def click(x,y,n=1):
    to(x,y)
    for _ in range(n): U.mouse_event(2,0,0,0,0); nap(.03); U.mouse_event(4,0,0,0,0); nap(.05)
    nap(.9)
def drag(a,b):
    to(*a); U.mouse_event(2,0,0,0,0); nap(.15)
    for i in range(1,9): to(a[0]+(b[0]-a[0])*i/8,a[1]+(b[1]-a[1])*i/8)
    nap(.25); U.mouse_event(4,0,0,0,0); nap(.9)
def keys(*k):
    for c in k: U.keybd_event(c,0,0,0); nap(.05)
    for c in reversed(k): U.keybd_event(c,0,2,0)
    nap(1.2)
def grab(n):
    from PIL import ImageGrab
    try: ImageGrab.grab().save(f'/tmp/s_real_{n}.png')
    except Exception as e: print('no picture',e)
near=lambda a,b,t=2: all(abs(x-y)<=t for x,y in zip(a,b))
def bar(): c=client(); return ((c[0]+c[2])/2,c[1]+76)      # empty part of the file tabs row
def button(i): c=client(); return (c[2]-23-46*(2-i),c[1]+26)  # 0 minimize, 1 full size, 2 close
def work():
    try:
        al,wk=screen(); print('screen',al,'work',wk,'windows',sys.getwindowsversion().build,flush=True); nap(.8); s=rect(); ok('no strip above',client()[1]-s[1]<=1,(s,client())); grab('start')
        x,y=bar(); drag((x,y),(x+60,y+40)); m=rect(); ok('move',near(m,[s[0]+60,s[1]+40,s[2]+60,s[3]+40],6),(s,m))
        drag((m[2]-3,(m[1]+m[3])/2),(m[2]+57,(m[1]+m[3])/2)); z=rect(); ok('resize',abs(z[2]-m[2]-60)<=4 and z[0]==m[0],(m,z))
        to(*button(1)); nap(1.2); grab('hover'); click(*button(1)); c=client(); ok('full size',U.IsZoomed(H)!=0); ok('taskbar stays clear',near(c,wk,1),(c,wk)); grab('full')
        click(*button(1)); ok('smaller again',near(rect(),z),(rect(),z))
        click(*bar(),2); ok('double-click fills',U.IsZoomed(H)!=0 and near(client(),wk,1)); click(*bar(),2); ok('double-click back',near(rect(),z),(rect(),z))
        a,b=spots(); drag(a,b); ok('a page dragged in the sidebar with the mouse',[moves[i:i+2] for i in range(0,len(moves),2)]==[[[0],2]] and first()!=was,(moves,a,b)); grab('dragged')
        x,y=bar(); drag((x,y),(x,al[1])); ok('drag to the top fills',U.IsZoomed(H)!=0,rect()); U.ShowWindow(H,9); nap(.6)
        for _ in range(20):   # the shortcut goes to the window in front, which takes a moment after the restore
            if U.GetForegroundWindow()==(H.value&0xffffffff): break
            U.SetForegroundWindow(H); nap(.2)
        print('in front',U.GetForegroundWindow()==(H.value&0xffffffff),flush=True)
        keys(0x5B,0x25); r=rect(); grab('snapped'); print('snap left',r,flush=True); ok('snap to the side',r[0]<=al[0]+1 and r[3]>=wk[3]-12 and r[2]-r[0]<=max((wk[2]-wk[0])/2+20,1130),r); keys(0x1B); U.ShowWindow(H,9); nap(.6)
        U.SetWindowPos(H,None,wk[0]+60,wk[1]+40,1150,640,4); nap(.8); s=rect(); x,y=top_button(); drag((x,y),(x+70,y+50)); m=rect(); ok('a button in the top bar moves the window too',near(m,[s[0]+70,s[1]+50,s[2]+70,s[3]+50],14) and w.tabs['Pages'].isChecked()==kept[0],(s,m))
        U.SetWindowPos(H,None,wk[0]+40,wk[1]+30,1150,wk[3]-wk[1]+300,4); nap(.5); x,y=bar(); drag((x,y),(x+30,y+20)); nap(1); m=rect(); ok('a window taller than the screen shrinks to it',m[3]-m[1]<=wk[3]-wk[1]+12 and m[3]<=wk[3]+12 and m[1]>=wk[1]-12,(m,wk)); grab('fitted')
        U.SetWindowPos(H,None,wk[0]+60,wk[1]+40,1150,640,4); nap(.6); x,y=page(); to(x,y); U.mouse_event(0x20,0,0,0,0); nap(.05); U.mouse_event(0x40,0,0,0,0); nap(.2); to(x,y+120); nap(1); a=scroll(); grab('wheel'); U.mouse_event(2,0,0,0,0); nap(.05); U.mouse_event(4,0,0,0,0); nap(.3); b=scroll(); nap(.6); ok('the wheel pressed rolls the pages, a click stops it',a>100 and scroll()==b,(a,b,scroll()))
        click(*button(0)); ok('minimize',U.IsIconic(H)!=0); U.ShowWindow(H,9); nap(.8); ok('back from the taskbar',U.IsIconic(H)==0); U.SetForegroundWindow(H); nap(.3)
        click(*button(2)); ok('close',not U.IsWindowVisible(H))
    except Exception as e: errs.append(e); traceback.print_exc()
    done.append(1)
w.run('sample'); wait(500); w.setGeometry(100,60,1200,700); w.raise_(); w.activateWindow(); w.close_doc=lambda i:(w.bar.removeTab(i),True)[1]; app.setQuitOnLastWindowClosed(False); wait(300)
def spots():
    t=w.thumbs; r=[t.visualItemRect(t.item(i)) for i in (0,1)]; p=[t.viewport().mapToGlobal(q) for q in (r[0].center(),r[1].center()+QPoint(0,50))]; k=w.devicePixelRatioF(); return [(q.x()*k,q.y()*k) for q in p]
kept=[w.tabs['Pages'].isChecked()]*2; scroll=lambda: w.view.verticalScrollBar().value()
def top_button(): b=w.tabs['Pages']; k=w.devicePixelRatioF(); c=client(); p=b.mapTo(w,b.rect().center()); kept[:]=[b.isChecked()]*2; return c[0]+p.x()*k,c[1]+p.y()*k
def page(): k=w.devicePixelRatioF(); c=client(); v=w.view.viewport(); p=v.mapTo(w,QPoint(v.width()//2,v.height()//3)); return c[0]+p.x()*k,c[1]+p.y()*k
moves=[]; first=lambda: w.pdf.doc[0].get_text()[:60]; was=first(); w.thumbs.dropped.connect(lambda n,at: moves.extend((n,at)))
threading.Thread(target=work,daemon=True).start(); t=time.time()  # exec, not qWait: moving a window has a loop of its own, and qWait would hold the thread up
def look():
    if done or time.time()-t>130: ok('finished',bool(done)); print('errors',len(errs),flush=True); os._exit(0)
K=QTimer(); K.timeout.connect(look); K.start(100); app.exec()
