"""Updates, against a small server of our own: python t_update.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import http.server, threading, io, zipfile, hashlib, json, pmpdf.update as U
real=U.latest, U.API, U.FROM
b=io.BytesIO(); z=zipfile.ZipFile(b,'w'); z.writestr(U.SETUP,b'MZ'+os.urandom(900000)); z.close(); ZIP=b.getvalue(); S={'cut':0,'bad':False,'tag':'v99.1.0','code':200,'ranges':[]}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s):
        S['agent']=s.headers.get('User-Agent'); S['auth']=s.headers.get('Authorization')
        if s.path=='/latest':
            if S['code']!=200: s.send_error(S['code']); return
            d=json.dumps({'tag_name':S['tag'],'draft':False,'prerelease':False,'body':'Download it.\n\n- First **new** thing.\n- Second new thing.\n','assets':[{'name':'X.Setup.zip','state':'uploaded','size':len(ZIP),'digest':'sha256:'+hashlib.sha256(ZIP).hexdigest(),'browser_download_url':S.get('from',BASE+'/dl/')+'X.Setup.zip'}]}).encode(); s.send_response(200); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d); return
        r=s.headers.get('Range'); a=int(r[6:-1]) if r else 0; S['ranges'].append(a); d=(ZIP[:-9]+b'123456789' if S['bad'] else ZIP)[a:]; s.send_response(206 if a else 200); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d[:S['cut']] if S['cut'] else d)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H); BASE=f'http://127.0.0.1:{srv.server_port}'; threading.Thread(target=srv.serve_forever,daemon=True).start(); os.environ['NO_PROXY']='127.0.0.1'
U.API,U.FROM=BASE+'/latest',BASE+'/dl/'
said=[]; W.Window.say=lambda self,t,ms=0: said.append(t)
def until(f,n=150):
    for _ in range(n):
        if f(): return True
        wait(40)
ok('numbers compare as numbers',U.number('v1.10.0')>U.number('1.9.9') and U.number('nightly') is None)
u=W.Window.start_updates(HOME); ok('no button yet',w.b_new.isHidden())
S['tag']='v'+U.__version__; w.run('update'); until(lambda:said); ok('says when this is the newest',said and 'newest version' in said[-1],said); said.clear()
S['tag']='v0.9.0'; ok('an older one is not offered',U.latest() is None)
S['tag']='v99.1.0'; S['from']='http://elsewhere.example/'; ok('only from our own page',U.latest() is None); del S['from']
S['code']=404; u.look(); until(lambda:u.state==''); wait(80); ok('quiet when it cannot look by itself',not said,said); w.run('update'); until(lambda:said); ok('says so when asked',said and 'internet' in said[-1],said); said.clear(); S['code']=200
S['cut']=300000; u.look(True); until(lambda:u.state=='' ); wait(80); part=os.path.join(HOME,'update','99.1.0.zip.part'); ok('a broken download is kept to go on with',os.path.exists(part) and 0<os.path.getsize(part)<=300000 and w.b_new.isHidden()); said.clear(); have=os.path.getsize(part)
S['cut']=0; u.look(); until(lambda:u.state=='ready'); wait(80); ok('goes on from there',S['ranges'][-1]==have and have>0,S['ranges']); ok('button shows when ready',not w.b_new.isHidden() and said and '99.1.0' in said[-1],said)
ok('installer is exactly what was published',open(u.exe,'rb').read()==zipfile.ZipFile(io.BytesIO(ZIP)).read(U.SETUP)); ok('nothing about the person is sent',S['agent']=='PDF-Editor' and not S['auth'])
shot('update1')
u.state=''; [os.unlink(os.path.join(HOME,'update',f)) for f in os.listdir(os.path.join(HOME,'update'))]; S['bad']=True; said.clear(); u.look(); until(lambda:u.state=='' and said); ok('a changed file is refused',u.state=='' and not [f for f in os.listdir(os.path.join(HOME,'update')) if f.endswith(('.exe','.zip'))],said); S['bad']=False
u.look(); until(lambda:u.state=='ready'); w2=W.Window(HOME,like=w) if 'like' in W.Window.__init__.__code__.co_varnames else None
if w2: w2.show(); w2.newer(); ok('a second window has the button',not w2.b_new.isHidden())
# the window that asks, for real
from PySide6.QtWidgets import QDialog, QPushButton, QLabel
seen={}
def look():
    d=app.activeModalWidget(); d.grab().save('/tmp/s_update2.png'); seen['b']=[b.text() for b in d.findChildren(QPushButton)]; seen['t']=' '.join(l.text() for l in d.findChildren(QLabel)); d.reject()
stub=W.form; W.form=D.form; QTimer.singleShot(300,look); launched=[]; u.install=lambda: launched.append(1); w.c_update(); W.form=stub
ok('Later does nothing',not launched and w.isVisible() and 'Later' in seen['b'] and 'Update now' in seen['b'],seen.get('b')); ok('shows what is new','Second new thing' in seen['t'])
# update now, with two files, one with unsaved changes
for n in ('a','b'): shutil.copy(ROOT+'/app/sample.pdf',f'/tmp/w/up_{n}.pdf')
w.open_path('/tmp/w/up_a.pdf'); wait(60); w.open_path('/tmp/w/up_b.pdf'); wait(60); last=len(w.pdf)-1; w.view.go(last); wait(40)
W.form=lambda *a,**k:{}; closed=W.Window.close_doc; W.Window.close_doc=lambda self,i=None:False; w.c_update(); ok('Cancel on unsaved work stops the update',not launched and w.bar.count()==3 and not os.path.exists(HOME+'/reopen.json')); W.Window.close_doc=closed
app.setQuitOnLastWindowClosed(False); w.c_update(); wait(60); ok('closes, then starts the installer',launched==[1] and not [x for x in app.topLevelWidgets() if isinstance(x,W.Window) and x.isVisible()])
kept=json.load(open(HOME+'/reopen.json')); ok('remembers the files and pages',[os.path.basename(k['path']) for k in kept]==['up_a.pdf','up_b.pdf'] and kept[1]['page']==last,kept)
W.Window.ALL.clear(); w=W.Window(HOME); w.log=log; w.resize(1440,900); w.show(); w.cfg['ver']='1.0.0'; said.clear(); w.reopen(); wait(200); ok('opens them again on the same page',w.bar.count()==3 and w.view.cur==last,(w.bar.count(),w.view.cur)); ok('says it was updated',said and 'updated to version' in said[-1],said); said.clear(); w.reopen(); ok('only once',w.bar.count()==3 and not said)
v=U.__version__; open(HOME+f'/update/{v}.zip','wb').write(b'x'); U.Updater(HOME).tidy(); ok('old installers are cleared away',not os.path.exists(HOME+f'/update/{v}.zip') and os.path.exists(u.exe))
ok('real address',real[1]=='https://api.github.com/repos/hughballweg/prime-mechanical-pdf-editor/releases/latest')
print('errors',len(errs)); sys.stdout.flush(); os._exit(1 if errs else 0)
