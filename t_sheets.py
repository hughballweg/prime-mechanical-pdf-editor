"""Sheet numbers and names, and links between sheets: python t_sheets.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz; from pmpdf import pagebox as P, sheets as SH; from pmpdf.engine import Pdf
O='/tmp/w/'; os.makedirs(O,exist_ok=True); NAMES_=['COVER SHEET','MECHANICAL PLAN - FIRST FLOOR','MECHANICAL PLAN - ROOF','ENLARGED PLANS','MECHANICAL DETAILS','SCHEDULES']; NOS=['M000','M101','M102','M201','M501','M601']
def make(f,nos=NOS,title=True,at='low'):
    d=fitz.open()
    for i in range(6):
        W,H=(2592,1728) if i!=3 else (1224,792); p=d.new_page(width=W,height=H); s=p.insert_text; k=W/2592; x=W-300*k; y=1660*k if at=='low' else 860*k; p.draw_rect(fitz.Rect(30*k,30*k,W-30*k,H-30*k)); p.draw_line((x-20*k,30*k),(x-20*k,H-30*k))
        s((x,700*k),'HILLSIDE OFFICE',fontsize=18*k); s((x,740*k),'123 MAIN STREET',fontsize=12*k); s((x,1330*k),'DATE: 03/14/2026',fontsize=11*k); s((x,1360*k),'SCALE: 1/4" = 1\'-0"',fontsize=11*k)
        if title: s((x,1440*k),'SHEET TITLE',fontsize=9*k); [s((x,(1470+j*26)*k),t,fontsize=20*k) for j,t in enumerate(NAMES_[i].split(' - '))]
        s((x,y),nos[i],fontsize=62*k); s((300*k,300*k),'RTU-1',fontsize=14*k); s((500*k,300*k),'VAV-101',fontsize=14*k); s((700*k,300*k),'S-1 12x8 180 CFM',fontsize=14*k)
        if i==0: [s((300*k,(500+30*j)*k),f'{a}   {b}',fontsize=16*k) for j,(a,b) in enumerate(zip(nos,NAMES_))]
        if i==1: s((300*k,700*k),f'SEE {nos[4]} FOR DETAILS. REFER TO SHEET {nos[5]}, AND 3/{nos[3]}.',fontsize=24*k); s((900*k,900*k),nos[2],fontsize=12*k,rotate=90)
    d.save(f)
make(O+'plans.pdf'); w.resize(1440,900); w.open_path(O+'plans.pdf'); wait(400); p=w.pdf; BOX={}
def use(f=None):
    def g(b): BOX['b']=b; f and f(b); return b.result_() if not b.problem() else None
    W.run_box=g
def see(b): b.show(); b.resize(1020,690); wait(500); b.grab().save('/tmp/s_sh1.png'); b.hide()
use(lambda b:(b.look_at(1),see(b))); w.run('sheets'); wait(300); b=BOX['b']
ok('reads every number',[a for a,_ in b.names()]==NOS,b.names()); ok('and every name',[c for _,c in b.names()]==[x.replace(' - ',' ') for x in NAMES_],b.names()); ok('kept on the pages',p.sheet(4)==('M501','MECHANICAL DETAILS'),p.sheet(4))
L=lambda n:sorted(l['page'] for l in p.links(n) if l['sheet']); ok('the sheet list links to each sheet',L(0)==[1,2,3,4,5],L(0)); ok('mentions link, words beside them do not',L(1)==[2,3,4,5] and L(2)==[],(L(1),L(2)))
l=next(l for l in p.links(1) if l['page']==3); wd=next(b for b,t,*_ in p.words(1) if t.startswith('3/')); ok('only the number itself',l['box'][0]>wd[0]+wd[2]*.15 and abs(l['box'][0]+l['box'][2]-(wd[0]+wd[2]*6/7))<8,(l['box'],wd))
ok('bookmarks',[x[1] for x in p.doc.get_toc()][1]=='M101 MECHANICAL PLAN FIRST FLOOR',p.doc.get_toc()[:2]); w.show_panel('pages'); wait(400); ok('under the small pictures',w.thumbs.item(1).text().split()==['2','M101'],w.thumbs.item(1).text())
w.view.go(1); wait(100); ok('beside the page number',w.says[0].startswith('M101 MECHANICAL PLAN') and w.pinfo.text().startswith('M101') and w.foot.width()<=w.stage.width(),(w.pinfo.text(),w.foot.width(),w.stage.width())); shot('sh2')
# clicking and going back
w.run('t:select'); l=next(l for l in p.links(1) if l['page']==4); w.view.set_zoom(.8); w.view.show_box(1,l['box']); wait(200); z,y=w.view.z,w.view.verticalScrollBar().value(); shot('sh3'); bx=l['box']; click(1,bx[0]+bx[2]/2,bx[1]+bx[3]/2); wait(200); ok('a click goes to the sheet',w.view.cur==4,w.view.cur); ok('Back shows',not w.b_back.isHidden() and w.foot.width()<=w.stage.width()); shot('sh4'); w.run('goback'); wait(100); ok('and goes back to the same spot',w.view.cur==1 and abs(w.view.z-z)<1e-6 and abs(w.view.verticalScrollBar().value()-y)<3 and w.b_back.isHidden(),(w.view.cur,w.view.z,z,w.view.verticalScrollBar().value(),y))
for t,n in (('M601',5),('m-102',2),('4',3)): w.pno.setText(t); w.pno.returnPressed.emit(); ok('typing '+t,w.view.cur==n,w.view.cur)
w.pno.setText('X9'); w.pno.returnPressed.emit(); ok('unknown sheet',w.view.cur==3 and w.pno.text()=='4')
# again: nothing doubled; undo
n0=[len(p.links(i)) for i in range(6)]; use(); w.run('sheets'); ok('a second time changes nothing',[len(p.links(i)) for i in range(6)]==n0,n0); w.run('undo'); w.run('undo'); ok('undo',p.sheet(1)==('','') and not p.links(1) and not p.doc.get_toc()); w.run('redo'); ok('redo',p.sheet(1)[0]=='M101')
# names go along
p.move_pages([1],5); ok('moved',[p.sheet(i)[0] for i in range(6)]==['M000','M102','M201','M501','M101','M601'],[p.sheet(i)[0] for i in range(6)]); wait(300); ok('small pictures follow',w.thumbs.item(4).text().endswith('M101'),w.thumbs.item(4).text()); w.run('undo'); p.duplicate([2]); ok('duplicated',p.sheet(3)[0]=='M102' and p.sheet(4)[0]=='M201'); w.run('undo'); p.delete_pages([0]); ok('deleted',p.sheet(0)[0]=='M101'); w.run('undo')
q=Pdf(data=p.data(),name='q'); ok('saved as page labels',[x.get_label() for x in q.doc]==NOS,[x.get_label() for x in q.doc]); r=fitz.open(); r.new_page(); r=Pdf(data=r.tobytes(),name='r'); r.insert_pdf(q,1); ok('into another file',r.sheet(2)[0]=='M101' and r.sheet(0)[0]=='' and [x.get_label() for x in Pdf(data=r.data(),name='').doc][:3]==['1','M000','M101'],[r.sheet(i) for i in range(3)])
f=fitz.open(); [f.new_page() for _ in range(3)]; f.set_page_labels([{'startpage':0,'prefix':'A-1','style':'D','firstpagenum':1}]); f=Pdf(data=f.tobytes(),name='f'); ok('labels from another program',f.sheet(1)[0]=='A-12',f.sheet(1)); f.move_pages([2],0); ok('and they stay with their page',[f.sheet(i)[0] for i in range(3)]==['A-13','A-11','A-12'],[f.sheet(i)[0] for i in range(3)])
f=fitz.open(); [f.new_page() for _ in range(3)]; f.set_page_labels([{'startpage':0,'prefix':'','style':'r','firstpagenum':1}]); f=Pdf(data=f.tobytes(),name='f'); ok('i, ii, iii are not sheets',f.sheet(1)[0]=='',f.sheet(1))
# correcting, and pointing at the number
make(O+'mid.pdf',['7-A','7-B','7-C','7-D','7-E','7-F'],False,'mid'); w.open_path(O+'mid.pdf'); wait(300); b=P.SheetBox(w,w.here(),W.ranges,0,[(w.view.words(n),*w.pdf.size(n)) for n in range(6)],[('','')]*6); b.show(); b.resize(1020,690); wait(300); ok('says when nothing was found',bool(b.problem()) and not b.go.isEnabled(),b.names())
g=b.view.big; b.b_spot.click(); wait(50); t=lambda x,y:QPoint(int(g.at.x()+x*g.k),int(g.at.y()+y*g.k)); QTest.mousePress(g,Qt.LeftButton,Qt.NoModifier,t(2280,790)); QTest.mouseMove(g,t(2500,890)); wait(30); QTest.mouseRelease(g,Qt.LeftButton,Qt.NoModifier,t(2500,890)); wait(100); ok('shows it once, reads every sheet',[a for a,_ in b.names()]==['7-A','7-B','7-C','7-D','7-E','7-F'],b.names()); ok('and stops marking',not g.picking and not b.b_spot.isChecked())
b.list.topLevelItem(2).setText(1,'7-B'); ok('warns about doubles','more than one page' in b.note.text(),b.note.text()); b.list.topLevelItem(2).setText(1,'M-9'); b.list.topLevelItem(2).setText(2,'Roof'); ok('typing corrects',b.names()[2]==('M-9','Roof') and 'more than' not in b.note.text()); b.close()
# other ways title blocks are written
for f,nos in (('a.pdf',['M-0.0','M-1.1','M-1.2','M-2.1','M-5.1','M-6.1']),('b.pdf',['MH-100','MH-101','MH-102','MH-103','MD-101','M-701']),('c.pdf',['H1','H2','H3','H4','H5','H6'])): make(O+f,nos); q=Pdf(path=O+f); F=SH.find([(q.words(n),*q.size(n)) for n in range(6)]); ok('style '+nos[1],[x and x[0] for x in F]==nos,[x and x[:2] for x in F])
q=Pdf(path=O+'c.pdf'); c=q.name_sheets([(x[0],x[1]) for x in SH.find([(q.words(n),*q.size(n)) for n in range(6)])],False,True); ok('short numbers only where the words say sheet',[l['page'] for l in q.links(1) if l['sheet']].count(4)==1,[(l['page'],l['box']) for l in q.links(1)])
print('errors',len(errs))
os._exit(0)
