import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True); HOME = os.path.abspath('/tmp').replace(os.sep,'/')+'/pmhome-'+os.path.basename(__file__)
import sys,os,time,shutil,traceback
if os.environ.get('PM_INSTALLED'):  # test the installed program, with the QtTest part it leaves out
    sys.path.insert(0,os.environ['PM_INSTALLED']+'/app'); import PySide6; X=os.environ['PM_QTTEST']; PySide6.__path__.append(X); os.add_dll_directory(X); os.add_dll_directory(os.path.dirname(PySide6.__file__))
else: sys.path.insert(0,ROOT+'/app'); os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication; from PySide6.QtTest import QTest; from PySide6.QtCore import Qt,QPoint,QTimer
from PySide6.QtGui import QFontDatabase

from pmpdf.engine import *; from pmpdf import geom as G
import pmpdf.window as W, pmpdf.dialogs as D
app=QApplication([]); app.setStyle('Fusion'); shutil.rmtree(HOME,ignore_errors=True)
errs=[]; w=W.Window(HOME); L=w.log
def log(e): errs.append(e); traceback.print_exception(e)
w.log=log; sys.excepthook=lambda t,e,tb:(errs.append(e),traceback.print_exception(t,e,tb))
w.resize(1440,900); w.show(); wait=QTest.qWait; ok=lambda n,c,x='':print('PASS' if c else 'FAIL',n,x)
shot=lambda n:(wait(250),w.grab().save(f'/tmp/s_{n}.png'))
def answer(vals):
    """stub dialogs"""
    def f(parent,title,fields,okk='OK',text='',check=None):
        r={k:(v[0] if v else None) for k,_,kind,*v in fields}; r={k:({'text':'','long':'','password':''}.get(kind,r[k]) if r[k] is None else r[k]) for k,_,kind,*v in fields}; r.update({k:v for k,v in vals.items() if k in r}); m=check(r) if check else None; m and print('CHECK',title,m); return None if m else r
    W.form=f; W.run_box=lambda b:(b.put(vals), b.result_() if not b.problem() else print('CHECK',b.title,b.problem()))[1]
W.form=lambda *a,**k:None; W.run_box=lambda b:None; W.Window.ask_settings=lambda self,b:b.values()
W.sure=lambda *a:True; W.tell=lambda *a:print('TELL',a[1])
def at(n,x,y): v=w.view; r=v.rect(n); s=v.z*W.UNIT; return QPoint(int(r.x()+x*s),int(r.y()+y*s))
def click(n,x,y,k=Qt.NoModifier): QTest.mouseClick(w.view.viewport(),Qt.LeftButton,k,at(n,x,y)); wait(20)
def drag(n,a,b,steps=4):
    vp=w.view.viewport(); QTest.mousePress(vp,Qt.LeftButton,Qt.NoModifier,at(n,*a))
    for i in range(1,steps+1): QTest.mouseMove(vp,at(n,a[0]+(b[0]-a[0])*i/steps,a[1]+(b[1]-a[1])*i/steps)); wait(5)
    QTest.mouseRelease(vp,Qt.LeftButton,Qt.NoModifier,at(n,*b)); wait(20)
def keys(t): QTest.keyClicks(QApplication.focusWidget(),t); wait(10)
