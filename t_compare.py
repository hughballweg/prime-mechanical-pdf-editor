"""Comparing two versions of a drawing set: python t_compare.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz, json; from pmpdf import compare as C, comparebox as B, sheets; from pmpdf.engine import Pdf
R=os.path.abspath('/tmp/w/cmp').replace(os.sep,'/')+'/'; shutil.rmtree(R,ignore_errors=True); os.makedirs(R); S={}
def draw(p,v,no,shift=0,date='03/14/2026',k=1,number=True,ox=0,oy=0):
    r=lambda x,y,w,h,**q:p.draw_rect(fitz.Rect(ox+x*k,oy+y*k,ox+(x+w)*k,oy+(y+h)*k),**q); T=lambda x,y,t,s:p.insert_text((ox+x*k,oy+y*k),t,fontsize=s*k); i=int(no[-1]); X=shift
    r(20,20,1184,752,width=2); r(1000,20,204,752); number and T(1014,750,no,40); T(1014,660,'MECHANICAL PLAN',13); T(1014,620,'DATE: '+date,9)
    for a in range(4):
        for b in range(2): r(60+a*220+X,80+b*320,220,320,width=2); T(70+a*220+X,380+b*320,f'ROOM {100+a+b*4+i*20}',10)
        T(90+a*220+X,150,f'{12 if not(v==2 and no=="M101" and a==1) else 16}x{8+a*2}',10); r(80+a*220+X,156,160,16); r(150+a*220+X,210,16,16); T(172+a*220+X,222,f'S-{a+1} 180 CFM',8)
    if v==2 and no=='M101': r(320+X,500,300,22); T(340+X,495,'14x10',10)
    if v==1 and no=='M101': r(760+X,560,36,36); T(760+X,553,'EF-3',10)
    if v==2 and no=='M103': T(90+X,690,'PROVIDE ACCESS PANELS. ADDENDUM 2.',11)
def make(f,v,nos,size=(1224,792),**q):
    d=fitz.open(); [draw(d.new_page(width=size[0],height=size[1]),v,n,**q) for n in nos]; d.save(R+f); return fitz.open(R+f)
a=make('old.pdf',1,['M101','M102','M103','M104','M501']); b=make('new.pdf',2,['M101','M102','M103','M104','M105'],shift=5.3,date='04/02/2026')
kinds=lambda d:[m['kind'] for m in d['marks']]; words=lambda d:' | '.join(m['was']+'>'+m['now'] for m in d['marks'])
# pairs
N=lambda L:[(x,'') for x in L]
ok('pairs by number',C.pair(N(['M101','M102','M501']),N(['M-102','M101','M105']))==[(1,0),(0,1),(None,2),(2,None)],C.pair(N(['M101','M102','M501']),N(['M-102','M101','M105'])))
ok('pairs by order without numbers',C.pair(N(['','']),N(['','']))==[(0,0),(1,1)]); ok('pairs by words when one was put in',C.pair(N(['','']),N(['','','']),[{'a','b','c'},{'d','e','f'}],[{'a','b','c'},{'x','y'},{'d','e','f','g'}])==[(0,0),(None,1),(1,2)],C.pair(N(['','']),N(['','','']),[{'a','b','c'},{'d','e','f'}],[{'a','b','c'},{'x','y'},{'d','e','f','g'}]))
# finding
d=C.differ(a[0],b[0]); ok('finds how far the plan moved',abs(d['fit'][1]-5.3)<.2 and abs(d['fit'][2])<.1 and d['fit'][0]==1,d['fit']); ok('duct size, new duct and fan','12x10>16x10' in words(d) and '14x10' in words(d) and 'EF-3>' in words(d),words(d)); ok('only those and the date',len(d['marks'])==4,words(d))
d=C.differ(a[1],a[1]); ok('the same sheet has no changes',not d['marks'] and not d['other'] and d['fit']==(1,0,0),d)
h=make('half.pdf',2,['M101'],(612,396),k=.5); d=C.differ(a[0],h[0]); ok('a half size print still lines up',abs(d['fit'][0]-.5)<.01 and '16x10' in words(d) and len(d['marks'])<=4,(d['fit'],words(d)))
g=make('bigger.pdf',2,['M101'],(1296,864),ox=36,oy=36); d=C.differ(a[0],g[0]); ok('a bigger sheet with the same drawing',d['fit'][0]==1 and abs(d['fit'][1]-36)<.3 and '16x10' in words(d),(d['fit'],words(d)))
e=fitz.open(); p=e.new_page(width=1224,height=792); [p.draw_circle((150+i*97,200+i*47),60+i*7,width=5) for i in range(10)]; d=C.differ(a[0],e[0]); ok('a different drawing is called redrawn',d['other'],len(d['marks']))
# a scan: a picture, slightly off, without words
def scan(src,f,off=(3,-2)):
    o=fitz.open()
    for q in src: pm=q.get_pixmap(dpi=150,colorspace=fitz.csGRAY); n=o.new_page(width=q.rect.width,height=q.rect.height); n.insert_image(n.rect+(off[0],off[1],off[0],off[1]),pixmap=pm)
    o.save(R+f); return fitz.open(R+f)
o2=make('o2.pdf',1,['M101']); n2=make('n2.pdf',2,['M101']); s2=scan(n2,'scan.pdf'); d=C.differ(o2[0],s2[0]); ok('a scan lines up',abs(d['fit'][1]-3)<.8 and abs(d['fit'][2]+2)<.8,d['fit']); ok('and shows its changes only',3<=len(d['marks'])<=5,[(m['kind'],[round(x) for x in m['box']]) for m in d['marks']])
# turned pages
t=fitz.open(R+'n2.pdf'); t[0].set_rotation(90); t.save(R+'turned0.pdf'); t=fitz.open(); q=t.new_page(width=792,height=1224); q.show_pdf_page(q.rect,n2,0,rotate=90); q.set_rotation(90); t.save(R+'turned.pdf'); u=C.upright(R+'turned.pdf',False); ok('a turned page is read upright',u[0].rect.width==1224 and u[0].rotation==0,u[0].rect)
i90=u[0].get_pixmap(dpi=30).samples; d=C.differ(o2[0],u[0]); d2=C.differ(o2[0],C.upright(R+'turned.pdf',False)[0]); ok('and compared that way',len(d['marks'])==3 or d['other'],words(d)[:200])
# the whole job
def job(x,y,pairs,an,bn,**k): J={'a':R+x,'b':R+y,'names':['Old.pdf','New.pdf'],'pairs':pairs,'an':an,'bn':bn,'only':True,'out':R+'out.pdf',**k}; C.run(J,lambda *_:0); return Pdf(path=R+'out.pdf')
NN=lambda L:[(x,'PLAN') for x in L]; q=job('old.pdf','old.pdf',[(i,i) for i in range(5)],N(['']*5),N(['']*5)); ok('two equal files give one page that says so',len(q)==1 and 'No changes' in q.doc[0].get_text(),len(q)); q=job('old.pdf','old.pdf',[(0,0)],N(['']*5),N(['']*5),only=False); ok('unless every sheet was asked for',len(q)==2)
# ---- the window
w.open_path(R+'new.pdf'); wait(300); ok('two files to begin with',w.pdf.name=='new.pdf')
def go(b):
    S['box']=b; b.show(); wait(200); S['first']=b.problem(); b.set('old',w.load_pdf(R+'old.pdf')); wait(700); b.grab().save('/tmp/s_cmp_box.png'); S['pairs']=list(map(tuple,b.pairs)); S['say']=b.note.text(); b.hide(); return b.result_()
W.run_box=go; w.run('compare')
ok('asks for the older one',S['first']=='Choose the older version.',S['first']); ok('the open one is the newer',S['box'].name['new'].text()=='new.pdf'); ok('pairs the sheets',S['pairs']==[(0,0),(1,1),(2,2),(3,3),(None,4),(4,None)],S['pairs']); ok('says what it will do',S['say']=='4 sheets to compare, 1 new, 1 taken out.',S['say'])
for _ in range(600):
    if not w.jobs: break
    wait(100)
wait(400); p=w.pdf; ok('opens as a new tab, not saved yet',p._cat('PMCompare') and p.dirty and p.path is None and p.name=='new compared.pdf',p.name); ok('first page sums it up','4 changes on 2 sheets, 1 new sheet, 1 sheet taken out, 2 sheets the same.' in p.doc[0].get_text().replace('\n',' '),p.doc[0].get_text()[:400]); ok('leaves out what is the same',[p.sheet(n)[0] for n in range(len(p))]==['','M101','M103','M105','M501'],[p.sheet(n)[0] for n in range(len(p))])
ok('the bar is there',w.cmp.isVisible() and w.cmp_t.text()=='6 changes' and w.cmp_v['Both versions'].isChecked(),w.cmp_t.text()); L=w.changes(); ok('dates are not stepped through',not any('DATE' in a['note'] for _,a in L),[a['note'] for _,a in L])
w.run('nextchange'); wait(300); v=w.view; ok('goes to the first change',v.sel_page==1 and w.cmp_t.text()=='Change 1 of 6',(v.sel_page,w.cmp_t.text())); m=G.bounds(L[0][1]); r=v.rect(1); z=v.z*W.UNIT; ok('and shows it',v.viewport().rect().contains(QPoint(int(r.x()+(m[0]+m[2]/2)*z),int(r.y()+(m[1]+m[3]/2)*z)))); shot('cmp_step'); w.run('prevchange'); wait(100); ok('back from the first is the last',w.cmp_t.text()=='Change 6 of 6' and v.sel_page==4,(w.cmp_t.text(),v.sel_page)); w.run('nextchange'); w.run('nextchange'); w.run('nextchange'); wait(100); ok('goes on',w.cmp_t.text()=='Change 3 of 6',w.cmp_t.text())
def colors(n):
    i=p.doc[n].get_pixmap(dpi=60,annots=False); s=i.samples; c=[s[k:k+3] for k in range(0,len(s),i.n)]; return sum(x[0]>x[2]+60 for x in c),sum(x[2]>x[0]+60 for x in c),sum(max(x)<110 for x in c)
n=p.rev; red,blue,dark=colors(1); ok('red, blue and black together',red>40 and blue>40 and dark>400,(red,blue,dark)); past=len(p.past); w.cmp_v['Older version'].click(); wait(200); red,blue,_=colors(1); ok('the older one alone has its own colors',red==0 and blue==0 and [b.isChecked() for b in w.cmp_v.values()]==[False,True,False],(red,blue)); ok('words of the older one','EF-3' in p.doc[1].get_text()); w.cmp_v['Newer version'].click(); wait(200); shot('cmp_new'); w.cmp_v['Both versions'].click(); wait(200); ok('looking is not a change to undo',len(p.past)==past)
p.save(R+'saved.pdf'); z=Pdf(path=R+'saved.pdf'); ok('saved and opened again it still works',z._cat('PMCompare') and len(z)==5 and [k for k,_,_ in z.layers()][:3]==list(C.VIEWS)); w.sync(); D0=w.doc; w.bar.setCurrentIndex(1); wait(150); ok('no bar on other files',not w.cmp.isVisible())
# changing which sheets go together
b=B.CompareBox(w,w.pdf,w.load_pdf(R+'old.pdf')); b.show(); wait(200); b.list.topLevelItem(1).setCheckState(0,Qt.Unchecked); b.list.setCurrentItem(b.list.topLevelItem(4)); wait(100); ok('a new sheet has no partner',b.mate.currentData()==-1); b.mate.setCurrentIndex(b.mate.findData(4)); b.rematch(b.mate.currentIndex()); wait(100); ok('can be given one',b.pairs==[[0,0],[1,1],[2,2],[3,3],[4,4]],b.pairs); ok('ticks stay',(1,1) not in b.chosen() and len(b.chosen())==4,b.chosen()); b.mate.setCurrentIndex(b.mate.findData(0)); b.rematch(b.mate.currentIndex()); ok('taken from another',b.pairs==[[None,0],[1,1],[2,2],[3,3],[0,4],[4,None]],b.pairs); b.swap(); wait(100); ok('swapped',b.name['new'].text()=='old.pdf' and len(b.pairs)==6); b.set('old',b.side['new']); ok('not with itself','same file' in b.problem() and not b.go.isEnabled(),b.problem()); b.hide()
# password
x=fitz.open(R+'old.pdf'); x.save(R+'lock.pdf',encryption=fitz.PDF_ENCRYPT_AES_256,user_pw='pw',owner_pw='o'); answer({'p':'pw'}); S.clear(); P=w.load_pdf(R+'lock.pdf'); ok('a file with a password',P is not None and len(P)==5)
def go2(b): b.set('old',P); wait(200); return b.result_()
W.run_box=go2; w.run('compare')
for _ in range(600):
    if not w.jobs: break
    wait(100)
wait(200); ok('compares too',w.pdf._cat('PMCompare') and len(w.pdf)==5,len(w.pdf))
print('errors',len(errs)); os._exit(0)
