"""The windows of the page tools, with their previews: python t_preview.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz, glob; from pmpdf import pagebox as P; from PySide6.QtWidgets import QFileDialog as FD
O='/tmp/w/prev/'; shutil.rmtree(O,ignore_errors=True); os.makedirs(O); S={'f':'x.pdf','o':''}
FD.getOpenFileName=staticmethod(lambda *a,**k:(S['o'],'')); FD.getOpenFileNames=staticmethod(lambda *a,**k:(S['oo'],'')); FD.getExistingDirectory=staticmethod(lambda *a,**k:O); FD.getSaveFileName=staticmethod(lambda *a,**k:(S.update(asked=a[2]),O+S['f'],'')[1:]); W.QDesktopServices=type('Q',(),{'openUrl':staticmethod(lambda u:S.update(shown=u.toLocalFile()))})
load=lambda f:fitz.open(stream=open(f,'rb').read(),filetype='pdf')   # Windows won't replace a file that is still open
def make(f,n,word):
    d=fitz.open()
    for i in range(n):
        p=d.new_page(width=1224 if i%4==0 else 612,height=792); p.insert_text((80,330),f'{word}{i+1}',fontsize=150,color=(.16,.22,.56)); p.draw_rect(p.rect+(30,30,-30,-30),color=(.7,.75,.85),width=4)
    d.set_toc([[1,'Plans',2],[2,'Level 1',3],[1,'Details',6]]) if n>8 else None; d.save(f)
make(O+'twelve.pdf',12,'P'); make(O+'new.pdf',3,'N'); w.open_path(O+'twelve.pdf'); wait(400); p0=w.pdf
words=lambda d:[pg.get_text().split()[0] for pg in d]; now=lambda:words(w.pdf.doc); base=now()
w.pdf.add_mark(1,{'type':'rect','box':[100,100,200,100],'color':'#e0232e','width':3,'op':1}); w.pdf.scales[1]={'name':'x','k':1/72,'unit':'ft'} ; BOX={}
def use(vals,look=None):
    def f(b): BOX['b']=b; b.put(vals); look and look(b); return b.result_() if not b.problem() else None
    W.run_box=f
def see(b,n): b.show(); b.resize(1020,690); wait(500); b.grab().save(f'/tmp/s_{n}.png'); b.hide()
# the window itself
b=P.ExtractBox(w,w.here(),W.ranges,[1,2,3,6],1,'Plans'); b.show(); wait(400); v=b.view
ok('starts on the first chosen page',v.label.text()=='Page 2, 1 of 4' and not v.back.isEnabled() and v.next.isEnabled(),v.label.text()); click_=lambda x:QTest.mouseClick(x,Qt.LeftButton)
click_(v.next); click_(v.next); click_(v.next); ok('arrows go through only the chosen pages',v.label.text()=='Page 7, 4 of 4' and not v.next.isEnabled(),v.label.text()); click_(v.back); ok('and back',v.label.text()=='Page 4, 3 of 4')
b.go.setFocus(); QTest.keyClick(b,Qt.Key_Left); ok('arrow keys too',v.label.text()=='Page 3, 2 of 4',v.label.text()); QTest.keyClick(b,Qt.Key_End); ok('End',v.at==3)
st=b.strip; vp=st.viewport(); st.horizontalScrollBar().setValue(0); QTest.mouseClick(vp,Qt.LeftButton,Qt.NoModifier,st.tick_box(4).center().toPoint()); ok('a tick adds a page and shows it',b.ws['p'].e.text()=='2-5, 7' and v.label.text()=='Page 5, 4 of 5',(b.ws['p'].e.text(),v.label.text()))
st.horizontalScrollBar().setValue(0); QTest.mouseClick(vp,Qt.LeftButton,Qt.NoModifier,st.tick_box(4).center().toPoint()); ok('and takes it out',b.ws['p'].e.text()=='2-4, 7'); st.horizontalScrollBar().setValue(0); QTest.mouseClick(vp,Qt.LeftButton,Qt.NoModifier,QPoint(int(st.box(0).center().x()),60)); ok('a click looks at any page',v.label.text()=='Page 1, not chosen' and b.ws['p'].e.text()=='2-4, 7',v.label.text())
click_(v.next); ok('arrows return to the chosen ones',v.label.text().endswith('of 4'),v.label.text()); b.look_at(1); a0=v.big.grab().toImage(); QTest.mouseClick(v.big,Qt.LeftButton,Qt.NoModifier,v.big.rect().center()); ok('a click looks closer',v.big.close_up and v.big.grab().toImage()!=a0); QTest.mouseClick(v.big,Qt.LeftButton); ok('and back out',not v.big.close_up)
b.resize(1020,690); wait(400); b.grab().save('/tmp/s_pv1.png'); q=b.ws['p']; Q=q.quick
for t,x in (('Odd pages','1, 3, 5, 7, 9, 11'),('The other pages instead','2, 4, 6, 8, 10, 12'),('Wide pages','1, 5, 9'),('Backward order','9, 5, 1'),('All pages','all'),('From this page to the end','2-12')): Q[t].trigger(); ok(t,q.e.text()==x,q.e.text())
q.e.setText('40'); ok('a wrong page number stops it',b.problem() and not b.go.isEnabled() and not v.big.cards,b.problem()); q.e.setText(''); ok('so does an empty box',bool(b.problem())); q.e.setText('3-12'); b.put({'as':'few','n':4}); ok('few names',[f for f,_ in b.files()]==['Plans - pages 3-6.pdf','Plans - pages 7-10.pdf','Plans - pages 11-12.pdf'],b.note.text()); b.close()
# extract
use({'p':'2-4','as':'one','o':False}); w.run('extract'); d=load(O+'x.pdf'); ok('one file',words(d)==base[1:4] and w.bar.count()==2 and S['asked'].endswith('twelve pages 2-4.pdf') if 'asked' in S else False,S.get('asked')); ok('markups kept',len(list(d[0].annots()))==1 and not list(d[1].annots()))
use({'p':'2','as':'one','o':False,'c':'out','t':90}); w.run('extract'); d=load(O+'x.pdf'); ok('markups left out, page turned',not list(d[0].annots()) and d[0].rotation==90)
use({'p':'2','as':'one','o':False,'c':'flat'}); w.run('extract'); d=load(O+'x.pdf'); red=lambda pg:any(x.get('color') and x['color'][0]>.8 and x['color'][1]<.3 for x in pg.get_drawings()); ok('markups made part of the page',not list(d[0].annots()) and red(d[0]))
use({'p':'5, 1','as':'each'}); w.run('extract'); ok('a file for each',words(load(O+'twelve - page 5.pdf'))==['P5'] and words(load(O+'twelve - page 1.pdf'))==['P1'])
use({'p':'9, 2','as':'tab','d':True}); w.run('extract'); ok('a new tab in the order typed',w.pdf is not p0 and now()==['P9','P2'] and w.pdf.dirty,now()); ok('and out of this file',words(p0.doc)==[x for x in base if x not in('P9','P2')]); w.pdf.dirty=False; w.close_doc(w.bar.currentIndex()); wait(50); w.run('undo'); ok('undo',now()==base)
use({'p':'all','d':True}); w.run('extract'); ok('never deletes every page',now()==base and BOX['b'].problem())
# split
use({'h':'b'},lambda b:see(b,'pv2')); w.run('split'); F=[f for f,_ in BOX['b'].files()]; ok('by bookmark, with the pages before it',F==['twelve - 01 before the first bookmark.pdf','twelve - 02 Plans.pdf','twelve - 03 Details.pdf'] and [len(load(O+f)) for f in F]==[1,4,7],F); ok('folder shown',os.path.normpath(S.get('shown',''))==os.path.normpath(O))
def pick(b): b.tick(3); b.tick(7); b.tick(3); b.tick(4); b.list.topLevelItem(1).setText(0,'Middle'); b.to_part(1); S['lab']=b.view.label.text(); see(b,'pv3')
use({'h':'s','o':False},pick); w.run('split'); ok('at chosen pages, renamed',[len(ns) for _,ns in BOX['b'].files()]==[4,3,5] and words(load(O+'Middle.pdf'))==base[4:7],BOX['b'].files()); ok('says which file',S['lab']=='Page 5, in file 2 of 3',S['lab'])
use({'h':'r','r':'1-2, 40'}); w.run('split'); ok('bad range',bool(BOX['b'].problem())); use({'h':'r','r':'1-2, 10-end','f':'Set','o':False}); w.run('split'); ok('by range',words(load(O+'Set - 02 pages 10-end.pdf'))==base[9:])
W.sure=lambda *a:S.update(q=a[1]) or False; t0=os.path.getmtime(O+'Middle.pdf'); m0=os.path.getmtime(O+'Set - 02 pages 10-end.pdf'); w.run('split'); ok('asks before replacing files',S.get('q')=='Replace files?' and os.path.getmtime(O+'Set - 02 pages 10-end.pdf')==m0); W.sure=lambda *a:True
# insert
S['oo']=[O+'new.pdf',ROOT+'/app/prime.png']; w.view.go(1); use({'p':'3, 1','w':'before','a':3},lambda b:(S.update(tt=b.cards(b.steps()[0])[0].title,note=b.note.text()),see(b,'pv4'))); w.run('insfile'); ok('chosen pages, in order',now()==base[:2]+['N3','N1']+base[2:],now()[:6]); ok('names the file',S['tt']=='new.pdf, page 3' and S['note'].endswith('between pages 2 and 3.'),(S['tt'],S['note'])); w.run('undo'); ok('one undo',now()==base)
use({'w':'end'}); w.run('insfile'); ok('all, at the end',len(w.pdf)==16); w.run('undo')
# replace
S['o']=O+'new.pdf'; toc=w.pdf.doc.get_toc(); use({'n':'2, 6','m':'1-2','k':True},lambda b:(S.update(c=[c.title for c in b.cards(b.steps()[1])]),see(b,'pv5'))); w.run('reppages'); ok('two swapped',now()==['P1','N1','P3','P4','P5','N2']+base[6:],now()); ok('old beside new',S['c']==['Now, page 6','New, page 2 of new.pdf'],S['c']); ok('markups and scale stay',[a['type'] for a in w.pdf.marks(1)]==['rect'] and w.pdf.scales.get(1)); ok('bookmarks stay',w.pdf.doc.get_toc()==toc,w.pdf.doc.get_toc()); w.run('undo'); ok('undo',now()==base)
use({'n':'2','m':'1-2'}); w.run('reppages'); ok('needs as many new as old',now()==base and BOX['b'].problem())
# delete and move
use({'p':'3-4','s':True},lambda b:see(b,'pv6')); S['f']='gone.pdf'; w.run('delpages'); ok('deleted, saved first',now()==base[:2]+base[4:] and words(load(O+'gone.pdf'))==base[2:4]); w.run('undo')
use({'p':'2-3','w':'after','a':5}); w.run('movepages'); ok('moved',now()==['P1','P4','P5','P2','P3']+base[5:],now()); w.run('undo'); ok('back',now()==base)
W.run_box=lambda b:None
for c in ('extract','split','insfile','reppages','delpages','movepages'): w.run(c)
ok('Cancel changes nothing',now()==base)
c=P.CombineBox(w,'Combine files',[O+'twelve.pdf',O+'new.pdf',O+'a.docx'],W.ANY); c.show(); wait(200); ok('combine shows the first file',c.view.label.text()=='Page 1 of 12',c.view.label.text()); c.view.step(1); ok('and its pages',c.view.label.text()=='Page 2 of 12'); wait(100); c.grab().save('/tmp/s_pv7.png'); c.list.setCurrentRow(2); ok('says so for Office files',not c.view.big.cards and 'Office' in c.view.big.empty); c.reject()
# pages from another open file, with changes that aren't saved
W.run_box=lambda b:S.update(called=1); S.pop('called',None); [w.close_doc(i) for i in range(w.bar.count()-1,0,-1) if w.body.widget(i).pdf is not p0]; w.run('insopen'); ok('says to open another one first','called' not in S)
make(O+'other.pdf',5,'Q'); w.open_path(O+'new.pdf'); w.open_path(O+'other.pdf'); wait(100); q=w.pdf; q.add_mark(3,{'type':'rect','box':[100,100,200,100],'color':'#e0232e','width':3,'op':1}); q.scales[3]={'name':'y','k':1/48,'unit':'ft'}; w.bar.setCurrentIndex(1); wait(60); ok('back on the first file',w.pdf is p0)
def pick2(b): S['from']=[b.ws['s'].itemText(i) for i in range(b.ws['s'].count())]; S['len']=(len(b.src),b.ws['p'].e.text()); b.ws['s'].setCurrentIndex(1); S['len2']=(len(b.src),b.ws['p'].e.text(),len(b.strip.src)); b.put({'p':'4','w':'after','a':2}); S['tt']=b.cards(3)[0].title; see(b,'pv8')
use({},pick2); w.run('insopen'); ok('lists the other open files',S['from']==['new.pdf','other.pdf'],S['from']); ok('changing the file changes the pages',S['len']==(3,'all') and S['len2']==(5,'all',5),(S['len'],S['len2'])); ok('added after page 2',now()==base[:2]+['Q4']+base[2:],now()[:5]); ok('with its unsaved markup and scale',[a['type'] for a in w.pdf.marks(2)]==['rect'] and w.pdf.scales[2]['name']=='y'); ok('the other file is untouched',len(q)==5 and len(q.marks(3))==1); w.run('undo'); ok('undo',now()==base)
real=P.CombineBox.exec
def ex(self): S['m']=[a.text() for a in self.findChild(W.QMenu).actions()]; self.findChild(W.QMenu).actions()[2].trigger(); self.show(); wait(200); self.grab().save('/tmp/s_pv9.png'); S['cf']=[os.path.basename(f) for f in self.files()]; self.hide(); return 1
P.CombineBox.exec=ex; w.run('combine'); wait(100); P.CombineBox.exec=real; ok('Combine offers open files',S['m']==['twelve.pdf','new.pdf','other.pdf','','All open files'],S['m']); ok('and joins them with their changes',len(w.pdf)==17 and len(w.pdf.marks(15))==1 and w.pdf.doc.get_toc()[-1][1]=='other',(S['cf'],w.pdf.doc.get_toc()))
print('errors',len(errs)); [print('FAIL',repr(e)) for e in errs]; os._exit(0)
