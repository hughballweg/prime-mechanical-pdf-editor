"""Rearranging pages by dragging them in the sidebar: python t_pages.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz
N=30; d=fitz.open()
for i in range(N):
    p=d.new_page(width=612 if i%4 else 1224,height=792); p.insert_text((90,330),str(i+1),fontsize=220,color=(.16,.22,.56)); i%4==0 and p.draw_rect(fitz.Rect(60,60,1164,732),color=(.7,.75,.85),width=6)
d[0].insert_link({'kind':fitz.LINK_GOTO,'page':3,'from':fitz.Rect(70,60,200,100),'to':fitz.Point(0,0)}); d.set_toc([[1,'One',1],[1,'Four',4]]); f=fitz.Widget(); f.field_name='a'; f.field_type=fitz.PDF_WIDGET_TYPE_TEXT; f.rect=fitz.Rect(72,20,200,50); f.field_value='hi'; d[4].add_widget(f); d.save('/tmp/w/thirty.pdf')
w.open_path('/tmp/w/thirty.pdf'); wait(500); t=w.thumbs; V=t.viewport()
order=lambda: [int(w.pdf.doc[i].get_text().split()[0]) for i in range(len(w.pdf))]; base=list(range(1,N+1))
mid=lambda i: t.visualItemRect(t.item(i)).center()
def half(i,after): r=t.visualItemRect(t.item(i)); return QPoint(r.center().x(),r.center().y()+(50 if after else -50)) if t.one() else QPoint(r.center().x()+(45 if after else -45),r.center().y())
def pull(a,b,mods=Qt.NoModifier,see=None,drop=True):
    QTest.mousePress(V,Qt.LeftButton,mods,a); [(QTest.mouseMove(V,a+(b-a)*k/6),wait(8)) for k in range(1,7)]
    if see: see()
    if drop: QTest.mouseRelease(V,Qt.LeftButton,Qt.NoModifier,b); wait(60)
ok('one page wide to start',t.one())
gaps=[]; pull(mid(0),half(2,True),see=lambda:(gaps.append(t.gap),shot('pg1'),t.ghost.grab().save('/tmp/s_pg1g.png')))
ok('line shows under page 3',gaps==[3],gaps); ok('page 1 goes after page 3',order()[:5]==[2,3,1,4,5],order()[:5]); ok('sidebar and page follow',[t.row(i) for i in t.selectedItems()]==[2] and w.view.cur==2,(w.view.cur,)); ok('changed, and can be undone',w.pdf.dirty and w.pdf.undo is not None); w.run('undo'); wait(60); ok('undo puts it back',order()==base)
pull(mid(2),half(0,False)); ok('page 3 goes first',order()[:4]==[3,1,2,4],order()[:4]); ok('bookmarks and links follow',w.pdf.doc.get_toc()==[[1,'One',2],[1,'Four',4]] and w.pdf.doc[1].get_links()[0]['page']==3,w.pdf.doc.get_toc()); ok('fields stay on their page',[i for i in range(N) if list(w.pdf.doc[i].widgets())]==[4]); w.run('undo'); wait(60)
rev=w.pdf.rev; pull(mid(1),half(1,True)); pull(mid(1),half(0,True)); ok('dropping it where it was changes nothing',w.pdf.rev==rev and order()==base)
pull(mid(0),half(2,True),drop=False); QTest.keyClick(t,Qt.Key_Escape); QTest.mouseRelease(V,Qt.LeftButton,Qt.NoModifier,half(2,True)); wait(40); ok('Esc lets it go',order()==base and not t.ghost and t.gap is None)
pull(mid(0),QPoint(V.width()+400,200)); ok('letting go away from the sidebar changes nothing',order()==base and not t.ghost)
# several
QTest.mouseClick(V,Qt.LeftButton,Qt.NoModifier,mid(0)); QTest.mouseClick(V,Qt.LeftButton,Qt.ControlModifier,mid(2)); ok('two chosen',len(t.selectedItems())==2); pull(mid(2),half(1,True),see=lambda:shot('pg2')); ok('both move, in order',order()[:5]==[2,1,3,4,5],order()[:5]); ok('both stay chosen',sorted(t.row(i) for i in t.selectedItems())==[1,2]); QTest.mouseClick(V,Qt.LeftButton,Qt.NoModifier,mid(2)); wait(30); ok('a plain click chooses just one',[t.row(i) for i in t.selectedItems()]==[2] and w.view.cur==2,(w.view.cur,)); w.run('undo'); wait(60); t.scrollToTop(); wait(30)
# rolls down while held at the bottom, then lands far away
low=QPoint(V.width()//2,V.height()-6); QTest.mousePress(V,Qt.LeftButton,Qt.NoModifier,mid(0)); QTest.mouseMove(V,mid(0)+QPoint(0,40)); QTest.mouseMove(V,low)
if QApplication.platformName()!='offscreen': from PySide6.QtGui import QCursor; QCursor.setPos(V.mapToGlobal(low))
for _ in range(100):
    if t.verticalScrollBar().value()==t.verticalScrollBar().maximum(): break
    wait(60)
ok('rolls to the end by itself',t.verticalScrollBar().value()==t.verticalScrollBar().maximum(),(t.verticalScrollBar().value(),t.verticalScrollBar().maximum())); QTest.mouseMove(V,half(N-1,True)); QTest.mouseRelease(V,Qt.LeftButton,Qt.NoModifier,half(N-1,True)); wait(80); ok('page 1 goes to the end',order()==base[1:]+[1],order()[-3:]); w.run('undo'); wait(60); t.scrollToTop()
# the wheel
from PySide6.QtGui import QWheelEvent
def roll(o,d,mods=Qt.NoModifier): c=QPointF(o.width()/2,o.height()/2); QApplication.sendEvent(o,QWheelEvent(c,o.mapToGlobal(c),QPoint(),QPoint(0,d),Qt.NoButton,mods,Qt.NoScrollPhase,False)); wait(230)
from PySide6.QtCore import QPointF
top=lambda: t.verticalScrollBar().value()/t.gridSize().height(); wait(200); t.verticalScrollBar().setValue(0); roll(V,-120); ok('one turn is one page',top()==1,top()); roll(V,-120); roll(V,120); ok('back up one',top()==1,top()); t.verticalScrollBar().setValue(90); roll(V,-120); ok('ends with a page at the top',top()==1,top())
w.cfg['wheel_thumbs']=2; w.use_settings(); roll(V,-120); ok('two pages when set',top()==3,top()); w.cfg['wheel_thumbs']=1; w.use_settings(); QApplication.sendEvent(V,QWheelEvent(QPointF(50,50),QPointF(50,50),QPoint(),QPoint(0,-240),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)); wait(230); ok('two turns at once',top()==5,top()); t.verticalScrollBar().setValue(0)
# settings
from pmpdf.settings import SettingsWindow,SECTIONS,USUAL
z=w.view.z; vp=w.view.viewport(); roll(vp,120,Qt.ControlModifier); ok('Ctrl and wheel zooms',w.view.z>z); w.cfg['wheel_zoom']=True; z=w.view.z; roll(vp,-120); ok('wheel zooms when set',w.view.z<z); z=w.view.z; y=w.view.verticalScrollBar().value(); roll(vp,-120,Qt.ControlModifier); ok('and Ctrl scrolls',w.view.z==z and w.view.verticalScrollBar().value()>y); w.cfg['wheel_zoom']=False; w.run('fit:page')
b=SettingsWindow(w); b.resize(900,600); b.show()
for i,(n,_,rows) in enumerate(SECTIONS): b.list.setCurrentRow(i); wait(60); b.grab().save(f'/tmp/s_set{i}.png')
v0=b.values(); ok('starts from what is set',v0['wheel_thumbs']==1 and v0['snap'] is True and v0['recover']==30,v0)
def put(k,x): kind,q=b.w[k]; q.setChecked(x) if kind=='check' else q.setCurrentIndex(q.vals.index(x)) if kind=='choice' else q.setText(x)
new={'bar_size':1.15,'bar_gap':5,'drawside':False,'slim':True,'size_thumbs':208,'open_fit':'width','open_mode':'two','reopen':True,'wheel_thumbs':3,'wheel':2,'wheel_zoom':True,'wheel_click':'drag','name':'Pat','stay':True,'snap':False,'grid':True,'scalebox':False,'spell':False,'caps':True,'recover':300,'tsa':'http://example.test/t','updates':False}
new['updates_every']=30; [put(k,x) for k,x in new.items()]; ok('every setting is here',set(new)==set(b.values())==set(USUAL)-{'theme'},set(USUAL)^set(new)); ask=W.Window.ask_settings; W.Window.ask_settings=lambda self,q:b.values(); w.run('settings'); W.Window.ask_settings=ask; wait(300)
import json; J=json.load(open(HOME+'/settings.json')); ok('saved',all(J[k]==x for k,x in new.items()),{k:J.get(k) for k in new if J.get(k)!=new[k]}); ok('put to work',t.turn==3 and t.iconSize().width()==208 and w.slim and w.rt.interval()==300000 and not w.snapb.isChecked() and w.gridb.isChecked() and w.author()=='Pat' and w.view.verticalScrollBar().singleStep()==80); shot('set_on')
shutil.copy(ROOT+'/app/sample.pdf','/tmp/w/two.pdf'); w.open_path('/tmp/w/two.pdf'); wait(150); ok('opens the chosen way',w.view.mode=='two' and w.view.fit=='width',(w.view.mode,w.view.fit)); sc=next({'k':s[1],'sys':s[2],'name':s[0]} for s in W.G.SCALES); w.put_scale(sc,0,False); ok('no scale box when turned off',not [a for a in w.pdf.marks(0) if a['type']=='scalebox'] and 0 in w.pdf.scales); w.pdf.dirty=False; w.close_doc(w.bar.currentIndex())
b.usual(); ok('original settings come back',{k:x for k,x in b.values().items() if k!='name'}=={k:x for k,x in USUAL.items() if k not in ('name','theme')},b.values()); W.Window.ask_settings=lambda self,q:b.values(); w.run('settings'); W.Window.ask_settings=ask; b.close(); wait(200); ok('and work',t.iconSize().width()==152 and t.turn==1 and not w.view.app.cfg['wheel_zoom'])
b=SettingsWindow(w); b.w['theme'][1].cards['sage'].click(); ok('colors change at once',w.cfg['theme']=='sage'); b.reject(); ok('Cancel puts them back',w.cfg['theme']=='blue')
w.cfg['reopen']=True; w.cfg['last']=[{'path':ROOT+'/app/sample.pdf','page':0},{'path':'/tmp/gone.pdf','page':0}]; W.Window.start_updates(HOME); n=w.bar.count(); w.reopen(True); ok('a file opened by hand comes alone',w.bar.count()==n); w.reopen(); wait(100); ok('files from last time open',w.bar.count()==n+1); w.close_doc(w.bar.currentIndex()); w.cfg['reopen']=False
tight=lambda q: q.width()<q.fontMetrics().horizontalAdvance(q.text())+8
for W0 in (1100,1190,1290,1440,1700):
    w.resize(W0,900); wait(150); shot(f'top{W0}'); L=[q for q in (*w.tabs.values(),w.b_set) if q.isVisible()]; bad=[q.text() for q in L if tight(q)]+[a.text() for a,b in zip(L,L[1:]) if a.geometry().right()>b.geometry().left()]; e=w.modes.mapTo(w,QPoint(L[-1].geometry().right(),0)).x(); ok(f'top bar fits at {W0}',not bad and e<w.b_undo.mapTo(w,QPoint(0,0)).x() and w.width()<=W0+1,(bad,e,w.width()))
w.resize(1440,900); wait(200); t.scrollToTop(); w.view.go(0)
# a wide sidebar shows pages side by side
sp=next(x for x in w.findChildren(W.QSplitter) if x.isAncestorOf(t)); s=sp.sizes(); s[0]+=260; s[1]-=260; sp.setSizes(s); wait(300); ok('two across',not t.one(),V.width()); QApplication.platformName()!='offscreen' and (QCursor.setPos(V.mapToGlobal(half(3,True))),wait(50)); pull(mid(0),half(3,True),see=lambda:(gaps.append(t.gap),shot('pg3'))); ok('lands beside page 4',gaps[-1]==4 and order()[:5]==[2,3,4,1,5],(gaps,order()[:5]))
w.pdf.save('/tmp/w/moved.pdf') if hasattr(w.pdf,'save') else open('/tmp/w/moved.pdf','wb').write(w.pdf.data()); q=fitz.open('/tmp/w/moved.pdf'); ok('saved that way',[int(p.get_text().split()[0]) for p in q][:5]==[2,3,4,1,5])
print('errors',len(errs))
