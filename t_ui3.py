import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
import fitz,math
from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction
from pmpdf import theme, spell
from pmpdf.spell import S
from pmpdf.spellbox import SpellBox
from pmpdf.printing import PrintBox
O=os.path.abspath('/tmp/w/ui').replace(os.sep,'/')+'/'; os.makedirs(O,exist_ok=True)
none=lambda *a,**k:None; W.form=none
# themes
w.run('sample'); wait(300)
for k in theme.THEMES: w.cfg['theme']=k; w.recolor(); wait(20)
ok('themes',theme.C['accent']==theme.THEMES['evening'][1]['accent']); w.cfg['theme']='sage'; w.recolor(); w.save_cfg(); w2=W.Window(HOME); ok('theme kept',theme.C['accent']==theme.THEMES['sage'][1]['accent']); w2.deleteLater(); w.cfg['theme']='blue'; w.recolor()
# drawing to scale
v=w.view; ft=9.0; last=lambda: v.marks(0)[-1]
def move(x,y): QTest.mouseMove(v.viewport(),at(0,x,y)); wait(10)
def typ(t): v.setFocus(); QTest.keyClicks(v,t); QTest.keyClick(v,Qt.Key_Return); wait(20)
def enter(): v.setFocus(); QTest.keyClick(v,Qt.Key_Return); wait(20)
w.show_tab('Draw'); w.run('t:cad:line'); click(0,300,1040); move(500,1042); typ("12' 6\""); a=last(); ok('line to a typed length',G.measured(a)=="12'-6\"" and abs(a['pts'][0][1]-a['pts'][1][1])<1e-6,a['pts'])
ok('tool stays on',v.tool=='cad:line'); click(0,300,1060); move(400,1060); QTest.keyClicks(v,'9'); QTest.keyClick(v,Qt.Key_Escape); ok('escape clears the typing first',v.cp and not v.typed); QTest.keyClick(v,Qt.Key_Escape); ok('then the line',not v.cp)
w.run('t:cad:rect'); click(0,300,1060); move(400,1100); typ("10' x 4'"); ok('box',G.measured(last())=="10'-0\" × 4'-0\"",G.measured(last()))
w.run('t:cad:circle'); click(0,560,1060); move(590,1060); typ('30"'); ok('circle',G.measured(last())=='Ø 30"',G.measured(last()))
w.run('t:cad:duct'); click(0,700,1060); move(800,1060); typ("20'"); move(880,1100); typ("6'"); enter(); a=last(); ok('duct',a['type']=='duct' and G.measured(a)=="26'-0\", 24\" wide",G.measured(a))
w.run('t:cad:poly'); [click(0,*p) for p in ((950,1040),(1040,1040),(1040,1090),(950,1090))]; click(0,950,1040); ok('closed shape',last()['type']=='polygon',G.measured(last()))
w.run('t:cad:arc'); [click(0,*p) for p in ((1100,1090),(1200,1090))]; move(1150,1050); click(0,1150,1050); ok('arc',last()['type']=='arc',G.measured(last()))
w.run('t:cad:angle'); [click(0,*p) for p in ((1230,1040),(1230,1100),(1290,1100))]; ok('angle',G.measured(last())=='90°',G.measured(last()))
S0=v.maps(0)[0].S; seg=max((s for s in S0 if abs(s[0][1]-s[1][1])<.01 and 300<s[0][1]<900),key=lambda s:G.dist(*s)); w.run('t:length'); v.asked_scale=True
P=at(0,seg[0][0]+2,seg[0][1]+2); QTest.mouseMove(v.viewport(),P); QTest.mouseClick(v.viewport(),Qt.LeftButton,Qt.NoModifier,P); P=at(0,seg[1][0]-2,seg[1][1]-2); QTest.mouseMove(v.viewport(),P); QTest.mouseClick(v.viewport(),Qt.LeftButton,Qt.NoModifier,P); wait(20); m=last(); ok('dimension locks onto corners',abs(G.path_len(m['pts'])-G.dist(*seg))<1e-3,G.measured(m))
# sizes above, below, off; exact size; offset; flips; undo
b=[m for m in v.marks(0) if m['type']=='rect' and m.get('cad')][0]; w.run('t:select'); v.pick([b['xref']],0); w.set_opt('dim','below'); b=[m for m in v.marks(0) if m['type']=='rect' and m.get('cad')][0]; ok('size below',b['dim']=='below'); w.set_opt('dash','dash'); w.set_opt('dim','above'); wait(20)
ans=lambda r: setattr(W,'form',lambda *a,**k:r)
b=[m for m in v.marks(0) if m['xref'] in v.sel][0]; ans({'w':"12' 3\"",'h':"4'-0\"",'c':'Pad'}); w.a_size((0,b)); b=[m for m in v.marks(0) if m['xref'] in v.sel][0]; ok('exact size',G.measured(b)=="12'-3\" × 4'-0\"" and b['dash']=='dash' and b['note']=='Pad',G.measured(b))
n=len(v.marks(0)); ans({'d':"1'",'s':'b','k':2}); w.c_offset(); N=v.marks(0); ok('offset',len(N)==n+2 and abs(N[-1]['box'][2]-(12.25+4)*ft)<1e-6,G.measured(N[-1]))
v.pick([N[-1]['xref']],0); o=N[-1]['box']; w.flip('turn'); r=[m for m in v.marks(0) if m['xref'] in v.sel][0]; ok('quarter turn',abs(r['box'][2]-o[3])<1e-6 and abs(r['box'][3]-o[2])<1e-6)
w.pdf.undo(); w.pdf.undo(); ok('undo',len(v.marks(0))==n); W.form=none
# scale change follows
k=w.pdf.scales[0]; w.put_scale({'k':12/18,'sys':'ft','name':'1/4" = 1\'-0"'},0,False); L=[m for m in v.marks(0) if m['type']=='line' and m.get('cad')][0]; ok('new scale updates sizes',G.measured(L)=="6'-3\"",G.measured(L)); w.put_scale(k,0,False)
data=w.pdf.doc.tobytes(); q=Pdf(data=data); ok('drawing is kept in the file',len([m for m in q.marks(0) if m.get('cad')])>=7); open(O+'cad.pdf','wb').write(data); shot('cad')
# printing: every page at its own size, and a true size line
b=PrintBox(w,w.pdf,w.view,W.ranges); b.printer.setCurrentIndex(b.printer.count()-1); b.pr.setOutputFileName(O+'p1.pdf'); b.run(w); d=fitz.open(O+'p1.pdf'); ok('print matches the pages',[tuple(round(x) for x in p.rect.br) for p in d]==[tuple(round(x) for x in w.pdf.size(i)) for i in range(2)],[p.rect for p in d])
b.paper.setCurrentIndex(b.paper.findText('Letter, 8.5 × 11')); b.pr.setOutputFileName(O+'p2.pdf'); b.show(); wait(80); b.run(w); d.close(); d=fitz.open(O+'p2.pdf'); ok('fit to letter',all(sorted((round(p.rect.width),round(p.rect.height)))==[612,792] for p in d)); b.close(); d.close()
# spelling
d=fitz.open(); p=d.new_page(); p.insert_text((72,100),'Please recieve the new furnce before Friday.',fontsize=14); p.insert_text((72,130),'MAINTAINANCE of rooftop units',fontsize=14); d.new_page().insert_text((72,100),'The furnce is on page two.',fontsize=14); open(O+'sp.pdf','wb').write(d.tobytes()); w.open_path(O+'sp.pdf'); wait(200); v=w.view
ok('finds words on the page',[m[1] for m in v.misspelled(0)]==['recieve','furnce','MAINTAINANCE']); v.fix_word(0,v.misspelled(0)[0][2],'recieve','receive'); ok('fix one word','receive the new furnce' in w.pdf.doc[0].get_text())
b=SpellBox(w,v); r=b.step(); b.show(); wait(50); k=0
while r and k<9: k+=1; b.auto[b.now[3][2]]=b.new.text(); b.put(b.new.text()); r=b.step()
b.close(); t=w.pdf.doc[0].get_text()+w.pdf.doc[1].get_text(); ok('whole file',b.fixed==3 and 'furnce' not in t and 'MAINTENANCE' in t,t)
w.run('t:text'); drag(0,(72,300),(300,330)); e=v.editor; QTest.keyClicks(e,'Chek the ductwrok '); m=QMenu(); hit=e.speller.bad_at(1); ok('right-click finds the word',hit and hit[2]=='Chek'); A=spell.choices(m,'Chek',lambda t:e.speller.swap(0,4,t)); A[0].trigger(); ok('suggestion goes in',e.toPlainText().startswith('Check the'),e.toPlainText()); m=e.createStandardContextMenu(); spell.choices(m,'ductwrok',none,m.actions()[0]); ok('suggestions sit on top',m.actions()[0].text()=='ductwork',m.actions()[0].text()); v.finish_edit(); wait(30)
S.add('Zorbtek'); S.setup(HOME); ok('my words are kept',S.ok('Zorbtek'))
w.run('t:edit'); wait(50); shot('spell'); print('errors',len(errs))
