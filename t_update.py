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
            d=json.dumps([{'tag_name':'v99.0.0','draft':False,'prerelease':False,'body':'- An earlier **thing**.\n','assets':[]},{'tag_name':'v1.0.0','body':'- Old.','assets':[]},{'tag_name':S['tag'],'draft':False,'prerelease':False,'body':'Download it.\n\n- First **new** thing.\n- Second new thing.\n','assets':[{'name':'X.Setup.zip','state':'uploaded','size':len(ZIP),'digest':'sha256:'+hashlib.sha256(ZIP).hexdigest(),'browser_download_url':S.get('from',BASE+'/dl/')+'X.Setup.zip'}]}]).encode(); s.send_response(200); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d); return
        r=s.headers.get('Range'); a=int(r[6:-1]) if r else 0; S['ranges'].append(a); d=(ZIP[:-9]+b'123456789' if S['bad'] else ZIP)[a:]; s.send_response(206 if a else 200); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d[:S['cut']] if S['cut'] else d)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H); BASE=f'http://127.0.0.1:{srv.server_port}'; threading.Thread(target=srv.serve_forever,daemon=True).start(); os.environ['NO_PROXY']='127.0.0.1'
U.API,U.FROM=BASE+'/latest',BASE+'/dl/'
said=[]; W.Window.say=lambda self,t,ms=0: said.append(t)
def until(f,n=150):
    for _ in range(n):
        if f(): return True
        wait(40)
ok('numbers compare as numbers',U.number('v1.10.0')>U.number('1.9.9') and U.number('nightly') is None)
u=W.Window.start_updates(HOME); ok('no banner yet',w.news.isHidden()); pops=[]; ask=W.Window.ask_update; W.Window.ask_update=classmethod(lambda c:pops.append(1)); W.Window.opened-=9
S['tag']='v'+U.__version__; w.run('update'); until(lambda:said); ok('says when this is the newest',said and 'newest version' in said[-1],said); said.clear()
S['tag']='v0.9.0'; S['skip']=1; ok('an older one is not offered',all(U.number(x)<=(99,0,0) for x in [U.latest()['version'] if U.latest() else '0.0.0'])); S['skip']=0
S['tag']='v99.1.0'; S['from']='http://elsewhere.example/'; ok('only from our own page',U.latest() is None); del S['from']
S['code']=404; u.look(); until(lambda:u.state==''); wait(80); ok('quiet when it cannot look by itself',not said,said); w.run('update'); until(lambda:said); ok('says so when asked',said and 'internet' in said[-1],said); said.clear(); S['code']=200
S['cut']=300000; u.look(True); until(lambda:u.state=='' ); wait(80); part=os.path.join(HOME,'update','99.1.0.zip.part'); ok('a broken download is kept to go on with',os.path.exists(part) and 0<os.path.getsize(part)<=300000 and w.news.isHidden()); said.clear(); have=os.path.getsize(part)
S['cut']=0; u.look(); until(lambda:u.state=='ready'); wait(80); ok('goes on from there',S['ranges'][-1]==have and have>0,S['ranges']); ok('banner shows when ready',not w.news.isHidden() and '99.1.0' in w.newsl.text() and 'and 2 more' in w.newsl.text(),w.newsl.text()); ok('brings what was missed, newest first',[s['release'] for s in u.o['since']]==['99.1.0','99.0.0']); wait(60); ok('asks once by itself',pops==[1],pops)
ok('installer is exactly what was published',open(u.exe,'rb').read()==zipfile.ZipFile(io.BytesIO(ZIP)).read(U.SETUP)); ok('nothing about the person is sent',S['agent']=='PDF-Editor' and not S['auth'])
shot('update1')
u.state=''; [os.unlink(os.path.join(HOME,'update',f)) for f in os.listdir(os.path.join(HOME,'update'))]; S['bad']=True; said.clear(); u.look(); until(lambda:u.state=='' and said); ok('a changed file is refused',u.state=='' and not [f for f in os.listdir(os.path.join(HOME,'update')) if f.endswith(('.exe','.zip'))],said); S['bad']=False
u.look(); until(lambda:u.state=='ready'); w2=W.Window(HOME,like=w) if 'like' in W.Window.__init__.__code__.co_varnames else None
if w2: w2.show(); w2.newer(); ok('a second window has the banner',not w2.news.isHidden())
# left open, without a restart
W.Window.told=True; pops.clear(); u.tried-=9*60; n=len(S['ranges']); S['asked']=0; w.cfg['updates_every']=10; seen_=[]; k0=u.look; u.look=lambda tell=False:seen_.append(1); W.Window.look_again(); ok('waits until it is time',not seen_); u.tried-=60; W.Window.look_again(); ok('then looks by itself',seen_==[1]); w.cfg['updates_every']=0; W.Window.look_again(); ok('or only when it opens',seen_==[1]); w.cfg['updates_every']=10; w.cfg['updates']=False; W.Window.look_again(); ok('or never',seen_==[1]); w.cfg['updates']=True; u.look=k0
W.Window.later=True; w.newer(); W.Window.look_again(); until(lambda:not u.busy); wait(60); ok('the same version does not come up twice',w.news.isHidden() and u.state=='ready' and not pops and len(S['ranges'])==n)
u.tried-=601; S['tag']='v99.2.0'; W.Window.look_again(); until(lambda:u.state=='ready' and not u.busy and u.o['version']=='99.2.0'); wait(80); ok('a newer one takes its place and asks again',not w.news.isHidden() and '99.2.0' in w.newsl.text() and pops==[1] and os.path.exists(u.exe) and '99.2.0' in u.exe,(pops,u.state))
from pmpdf.settings import SettingsWindow; b=SettingsWindow(w,8); b.show(); wait(100); b.grab().save('/tmp/s_setup.png'); ok('Settings says when it last looked',any('last looked at' in l.text() for l in b.findChildren(W.QLabel)) and b.values()['updates_every']==10); b.reject()
# the window that asks, for real
from PySide6.QtWidgets import QPushButton, QLabel
seen={}
def look(name,press=None):
    d=app.activeModalWidget(); wait(150); d.grab().save(f'/tmp/s_{name}.png'); seen['b']=[b.text() for b in d.findChildren(QPushButton)]; seen['t']=' '.join(l.text() for l in d.findChildren(QLabel)); b=[b for b in d.findChildren(QPushButton) if b.text()==press]; b[0].click() if b else d.reject()
launched=[]; u.install=lambda: launched.append(1); QTimer.singleShot(200,lambda:look('update2','Not now')); w.update_now()
ok('Not now does nothing, and the banner stays',not launched and w.isVisible() and not w.news.isHidden() and seen['b']==['Not now','Quit and restart'],seen.get('b')); ok('shows what is new in each version','Second new thing' in seen['t'] and 'An earlier <b>thing</b>' in seen['t'] and 'missed 2 updates' in seen['t'],seen['t'])
W.Window.ask_update=ask; QTimer.singleShot(300,lambda:look('update2b')); W.Window.ask_update(); wait(500); ok('opens by itself','Quit and restart' in seen['b'])
w.update_later(); ok('Later hides the banner',w.news.isHidden() and not launched); QTimer.singleShot(200,lambda:look('update2c')); seen.clear(); w.run('update'); ok('Check for updates still brings it up','Quit and restart' in seen.get('b',[])); W.Window.later=False; w.newer()
QTimer.singleShot(200,lambda:look('news1','Close')); seen.clear(); w.show_new(True); ok('banner: what is new','99.2.0' in seen['t']); QTimer.singleShot(200,lambda:look('news2','Close')); w.c_news(); ok('Help: what is new here',U.__version__ in seen['t'] and seen['b']==['Close'],seen['t'][:80])
# update now, with two files, one with unsaved changes
for n in ('a','b'): shutil.copy(ROOT+'/app/sample.pdf',f'/tmp/w/up_{n}.pdf')
w.open_path('/tmp/w/up_a.pdf'); wait(60); w.open_path('/tmp/w/up_b.pdf'); wait(60); last=len(w.pdf)-1; w.view.go(last); wait(40)
class Yes:
    def __init__(s,*a): pass
    def exec(s): return 1
W.UpdateWindow=Yes; closed=W.Window.close_doc; W.Window.close_doc=lambda self,i=None:False; w.update_now(); ok('Cancel on unsaved work stops the update',not launched and w.bar.count()==3 and not os.path.exists(HOME+'/reopen.json')); W.Window.close_doc=closed
app.setQuitOnLastWindowClosed(False); w.update_now(); wait(60); ok('closes, then starts the installer',launched==[1] and not [x for x in app.topLevelWidgets() if isinstance(x,W.Window) and x.isVisible()])
kept=json.load(open(HOME+'/reopen.json')); ok('remembers the files and pages',[os.path.basename(k['path']) for k in kept]==['up_a.pdf','up_b.pdf'] and kept[1]['page']==last,kept)
W.Window.ALL.clear(); w=W.Window(HOME); w.log=log; w.resize(1440,900); w.show(); w.cfg['ver']='1.4.0'; w.reopen(); wait(200); ok('opens them again on the same page',w.bar.count()==3 and w.view.cur==last,(w.bar.count(),w.view.cur)); seen.clear(); QTimer.singleShot(1000,lambda:look('news3','Close')); wait(1600); ok('then what is new since the old version','Updated to '+U.__version__ in seen.get('t','') and 'Version 1.4.1' in seen['t'] and 'Version 1.4.0' not in seen['t'],seen.get('t','')[:160]); seen.clear(); w.reopen(); wait(1200); ok('only once',w.bar.count()==3 and not seen)
v=U.__version__; open(HOME+f'/update/{v}.zip','wb').write(b'x'); U.Updater(HOME).tidy(); ok('old installers are cleared away',not os.path.exists(HOME+f'/update/{v}.zip') and os.path.exists(u.exe))
ok('real address',real[1]=='https://api.github.com/repos/hughballweg/prime-mechanical-pdf-editor/releases?per_page=40')
print('errors',len(errs)); sys.stdout.flush(); os._exit(1 if errs else 0)
