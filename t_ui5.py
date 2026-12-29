import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
import fitz,io
from pmpdf import fonts as F, look as LK
from PySide6.QtCore import QEvent,QPointF
from PySide6.QtGui import QMouseEvent
from PIL import Image
W.form=lambda *a,**k:None
def key(k,m=Qt.NoModifier): QTest.keyClick(QApplication.focusWidget() or w.view,k,m); wait(30)
def near(a,b,t=1.5): return all(abs(x-y)<=t for x,y in zip(a,b))
def mid(b): return (b[0]+b[2]/2,b[1]+b[3]/2)
def find(t,n=0): r=w.pdf.doc[n].search_for(t); return [r[0].x0,r[0].y0,r[0].width,r[0].height] if r else None
def kind(t,n=0): return [m for m in w.view.marks(n) if m['type']==t]
# a page with words, a logo picture, a drawn shape, in a real file
d=fitz.open(); p=d.new_page(); im=io.BytesIO(); Image.new('RGB',(200,100),(40,56,144)).save(im,'PNG'); p.insert_image(fitz.Rect(60,60,160,110),stream=im.getvalue()); p.insert_text((60,200),'Supply air duct',fontsize=16); p.insert_text((60,260),'Return air grille',fontsize=16); p.draw_rect(fitz.Rect(300,60,400,120),color=(1,0,0),fill=(1,.8,.8),width=2); d.new_page()
P=Pdf(data=d.tobytes(),name='Objects.pdf'); w.add_doc(P); wait(200); v=w.view; v.set_fit('page'); wait(100)
# ---- moving what is printed in the page
w.run('t:object'); b=find('Supply'); drag(0,mid(b),(mid(b)[0]+100,mid(b)[1]+30)); n=find('Supply'); ok('words move',near(n[:2],(b[0]+100,b[1]+30)),(b,n)); ok('nothing else moved',near(find('Return')[:2],(60,243),8)); ok('still picked',bool(v.ob)); ok('font controls show for words',not w.fontb.isHidden() and w.wsize.isVisible() if hasattr(w,'wsize') else not w.fontb.isHidden())
w.pdf.undo(); ok('undo',near(find('Supply'),b)); ok('undo lets go',v.ob is None)
im0=lambda: w.pdf.doc[0].get_image_info()[0]['bbox']
click(0,110,85); ok('picture picked',v.ob and near(v.ob['box'],(60,60,100,50)),v.ob); ok('picture buttons',not w.obs['swap'].isHidden() and w.fontb.isHidden()); drag(0,(110,85),(210,185)); ok('picture moves',near(im0(),(160,160,260,210)),im0())
drag(0,(260,210),(310,235)); q=im0(); ok('picture grows in proportion',near(q,(160,160,310,235),3),q); key(Qt.Key_Right); key(Qt.Key_Down,Qt.ShiftModifier); q2=im0(); ok('arrow keys nudge',near((q2[0]-q[0],q2[1]-q[1]),(1,10),.1),q2)
w.obs['copy'].click(); wait(30); ok('duplicate',len(w.pdf.doc[0].get_image_info())==2); key(Qt.Key_Delete); ok('delete',len(w.pdf.doc[0].get_image_info())==1 and v.ob is None)
click(0,350,90); ok('shape picked',v.ob and near(v.ob['box'],(299,59,102,62),2),v.ob and v.ob['box']); drag(0,(350,90),(450,90)); r=w.pdf.doc[0].get_drawings()[0]['rect']; ok('shape moves',near((r.x0,r.y0),(400,60)),r)
drag(0,(40,170),(330,290)); ok('box picks several',v.ob and len(v.things(0).words(v.ob['ops']))>=2,v.ob and v.ob['box']); a,b=find('Supply'),find('Return'); drag(0,mid(find('Supply')),(mid(a)[0]+20,mid(a)[1]+300)); ok('they move together',near(find('Supply')[:2],(a[0]+20,a[1]+300)) and near(find('Return')[:2],(b[0]+20,b[1]+300)),(find('Supply'),find('Return'))); shot('ob')
key(Qt.Key_Escape); ok('Esc lets go',v.ob is None and v.tool=='object'); key(Qt.Key_Escape); ok('Esc again selects',v.tool=='select')
key(Qt.Key_D); ok('D is Edit object',v.tool=='object')
# ---- adding words, then moving them, and fonts
v.set_tool('addtext'); w.sync(); w.set_opt('font','Pacifico'); w.set_opt('size',24); click(0,100,400); keys('Prime'); QTest.keyClick(QApplication.focusWidget(),Qt.Key_Return,Qt.ControlModifier); wait(50)
if v.editor: v.finish_edit(); wait(50)
ok('added words',bool(find('Prime')),w.pdf.doc[0].get_text()[:80]); ok('ready to drag',v.tool=='object' and bool(v.ob),(v.tool,v.ob)); ok('in the chosen font',any('Pacifico' in s['font'] for bb in w.pdf.doc[0].get_text('dict')['blocks'] for l in bb.get('lines',[]) for s in l['spans']))
b=find('Prime'); drag(0,mid(v.ob['box']),(mid(v.ob['box'])[0]+120,mid(v.ob['box'])[1]+40)); ok('added words move',near(find('Prime')[:2],(b[0]+120,b[1]+40)),find('Prime'))
w.set_opt('font','Oswald'); wait(30); w.set_opt('bold',True); wait(30); sp=[s for bb in w.pdf.doc[0].get_text('dict')['blocks'] for l in bb.get('lines',[]) for s in l['spans'] if 'Prime' in s['text']]; ok('font changes in place',sp and 'Oswald' in sp[0]['font'] and 'Pacifico' not in sp[0]['font'],sp and sp[0]['font']); ok('still picked after a font change',bool(v.ob)); shot('font')
w.resize(1100,760); wait(150); ok('options fit a narrow window',w.opts2.width()<=w.stage.width()+16,(w.opts2.width(),w.stage.width())); shot('nar'); w.resize(1440,900); wait(150); v.set_fit('page'); wait(50)
# ---- edit text: click edits, drag moves
w.run('t:edit'); b=find('Supply'); drag(0,mid(b),(mid(b)[0],mid(b)[1]+60)); ok('Edit text drags words',near(find('Supply')[:2],(b[0],b[1]+60)) and v.editor is None,find('Supply')); b=find('Supply'); click(0,*mid(b)); wait(50); ok('Edit text click edits',v.editor is not None); v.editor.selectAll(); keys('Exhaust air duct'); w.set_opt('size',20); QTest.keyClick(QApplication.focusWidget(),Qt.Key_Return,Qt.ControlModifier); wait(50)
if v.editor: v.finish_edit(); wait(50)
sp=[s for bb in w.pdf.doc[0].get_text('dict')['blocks'] for l in bb.get('lines',[]) for s in l['spans'] if 'Exhaust' in s['text']]; ok('new words, new size',sp and abs(sp[0]['size']-20)<.6 and not find('Supply'),sp and sp[0]['size'])
# ---- text boxes take fonts too, and can be moved with Edit object
v.set_tool('text'); w.sync(); w.set_opt('font','Lobster'); drag(0,(60,650),(260,700)); keys('Check fit'); v.finish_edit(); wait(50); a=kind('text')[0]; ok('text box font',a.get('font')=='Lobster',a.get('font')); w.run('t:object'); b=a['box']; drag(0,mid(b),(mid(b)[0]+80,mid(b)[1]-40)); a=kind('text')[0]['box']; ok('Edit object moves text boxes',near(a[:2],(b[0]+80,b[1]-40)),a)
ok('many fonts',len(F.names())>=75,len(F.names())); ok('every font loads',all(F.path(F.slot(f,b,i)) if False else F.qfont(f,14,b,i).family() for f in F.names() for b,i in ((0,0),(1,1)))); w.pdf.doc.tobytes(); T='/tmp/w/ob.pdf'; ok('saves',w.save_to(T)); q=fitz.open(T); ok('reads back',"Exhaust" in q[0].get_text() and 'Prime' in q[0].get_text())
# ---- notes box and scale box
import pmpdf.geom as G
p=w.pdf; k=v.k(1); sc=next({'k':s[1],'sys':s[2],'name':s[0]} for s in G.SCALES if s[0].startswith('1/4"')); v.go(1); p.set_scale(sc,[1]); wait(50); a=kind('scalebox',1)[0]; plan=lambda a:G.scale_plan(a['scale'],a['paper'],a.get('k',1),a.get('zoom',1),a['box'][2]); true=lambda a:{x:plan(a)[x] for x in ('step','bar','ruler') if x in plan(a)}
v.go(1); wait(50); w.run('t:select'); x,y,ww,h=a['box']; c0=true(a); click(1,x+ww/2,y+4); drag(1,(x,y),(x-80,y-80)); a2=kind('scalebox',1)[0]; X,Y,W2,H2=a2['box']; ok('scale box grows',W2>ww+40 and H2>h+10 and near((X+W2,Y+H2),(x+ww,y+h)),a2['box']); ok('its bar and ruler stay true',true(a2)==c0 and c0,(c0,true(a2))); shot('sb')
v.pick([a2['xref']],1); drag(1,(X,Y),(X+200,Y+200)); a3=kind('scalebox',1)[0]; ok('and shrinks, still true',a3['box'][2]<W2 and true(a3)==c0,a3['box'])
w.run('t:cloudref'); drag(1,(100,300),(200,360)); key(Qt.Key_Return); wait(50); N=kind('notes',1)[0]; w.run('t:select'); x,y,ww,h=N['box']; s0=N['size']; v.pick([N['xref']],1); drag(1,(x,y+h),(x-60,y+h+60)); N2=kind('notes',1)[0]; ok('notes box corner makes it larger',N2['size']>s0*1.1 and N2['box'][2]>ww+20,(s0,N2['size'],N2['box'])); x,y,ww,h=N2['box']; drag(1,(x,y+h/2),(x-50,y+h/2)); N3=kind('notes',1)[0]; ok('notes box side gives room',abs(N3['size']-N2['size'])<.01 and near((N3['box'][2],),(ww+50,),3),N3['box']); x,y,ww,h=N3['box']; drag(1,(x+ww/2,y+h),(x+ww/2,y+h+70)); ok('notes box taller',near((kind('notes',1)[0]['box'][3],),(h+70,),3),kind('notes',1)[0]['box']); shot('nb')
# ---- tabs into windows
w.add_doc(Pdf(data=d.tobytes(),name='Second.pdf')); wait(100); dirty=w.body.widget(1); u=len(w.pdf.undos) if hasattr(w.pdf,'undos') else None
bar=w.bar; first=bar.count()
def pull(bar,i,to):
    a=bar.mapToGlobal(bar.tabRect(i).center()); f=lambda t,g,b,bs: QApplication.sendEvent(bar,QMouseEvent(t,QPointF(bar.mapFromGlobal(g)),QPointF(g),b,bs,Qt.NoModifier))
    f(QEvent.MouseButtonPress,a,Qt.LeftButton,Qt.LeftButton)
    for j in range(1,7): f(QEvent.MouseMove,a+(to-a)*(j/6),Qt.NoButton,Qt.LeftButton); wait(10)
    g=bar.ghost and bar.ghost.apart; f(QEvent.MouseButtonRelease,to,Qt.LeftButton,Qt.NoButton); wait(250); return g
w.move(0,0); wait(50); dirty_pdf=dirty.pdf; dirty_pdf.add_text(0,(80,100),'unsaved',12,'#000000'); g=pull(bar,1,w.mapToGlobal(QPoint(700,500))); A=W.Window.ALL; ok('dragging a tab out opens a second window',len(A)==2 and g,(len(A),g)); w2=A[1]
ok('it has just that tab',w2.bar.count()==2 and not w2.bar.isTabVisible(0) and w2.pdf is dirty_pdf and w2.doc is not None); ok('the first window keeps the other',w.bar.count()==2 and w.pdf.name=='Second.pdf'); ok('unsaved work and undo come along',w2.pdf.dirty and 'unsaved' in w2.pdf.doc[0].get_text()); w2.pdf.undo(); wait(30); ok('undo works there','unsaved' not in w2.pdf.doc[0].get_text())
w2.grab().save('/tmp/s_w2.png'); w.grab().save('/tmp/s_w1.png')
w2.move(100,300); wait(100); g=pull(w.bar,1,w2.bar.mapToGlobal(QPoint(w2.bar.width()-4,15))); ok('a tab moves to the other window',w2.bar.count()==3 and w.bar.count()==1 and not g,(w2.bar.count(),w.bar.count())); ok('the first window shows Start',w.doc is None and w.isVisible())
w2.bar.setCurrentIndex(1); pull(w2.bar,1,w2.bar.mapToGlobal(w2.bar.tabRect(2).center()+QPoint(30,0))); ok('tabs change places',w2.body.widget(2).pdf is dirty_pdf and w2.pdf is dirty_pdf,[w2.body.widget(i).pdf.name for i in (1,2)])
w.open_path(T); ok('an open file is not opened twice',w.bar.count()==1 and w2.pdf.path and os.path.basename(w2.pdf.path)=='ob.pdf')
for i in (2,1):
    m=w2.bar.build_menu(w2.body.widget(i)); act=[x for x in m.actions() if x.text().startswith('Move to the window')]; act[0].trigger(); wait(200)
ok('the empty window closes',len(A)==1 and w.bar.count()==3,(len(A),w.bar.count())); z=w.pdf; w.view.set_zoom(1.7); w.view.go(1); w.send_doc(w.doc); wait(250); w3=A[-1]; ok('page and zoom are kept',abs(w3.view.z-1.7)<.01 and w3.view.cur==1,(w3.view.z,w3.view.cur)); keep=w.cfg.get('theme'); ok('settings are shared',w3.cfg is w.cfg)
for x in A: 
    for i in range(1,x.body.count()): x.body.widget(i).pdf.dirty=False
w.close(); wait(200); ok('the other window stays',len(A)==1 and A[0] is w3 and w3.isVisible() and w3.bar.isTabVisible(0)); w3.close(); wait(100)
print('errors',len(errs))
