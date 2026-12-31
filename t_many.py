"""Working on many files at once: python t_many.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz, glob; from pmpdf import manybox as M, batch as B; from pmpdf.engine import Pdf
R='/tmp/w/many/'; shutil.rmtree(R,ignore_errors=True); os.makedirs(R+'Mech'); S={}
def make(f,word,n=1,wide=True,**kw):
    d=fitz.open()
    for i in range(n): p=d.new_page(width=1224 if wide else 612,height=792); p.insert_text((90,400),f'{word} sheet {i+1}',fontsize=60)
    d.save(R+f,**kw)
make('M10.pdf','Ten'); make('M2.pdf','Two',3); make('Mech/M1.pdf','Inner',2,False); make('locked.pdf','Secret',encryption=fitz.PDF_ENCRYPT_AES_256,user_pw='x',owner_pw='y'); open(R+'broken.pdf','wb').write(b'not a pdf'); open(R+'notes.txt','w').write('x')
s=fitz.open(); g=s.new_page(width=612,height=792); [g.insert_text((60,120+i*50),t,fontsize=26) for i,t in enumerate(('Supply air duct schedule','Return grilles and diffusers','Exhaust fan on the roof'))]; g.get_pixmap(dpi=150).save(R+'scan.png')
names=lambda L:[os.path.basename(x) for x in L]
ok('finds PDFs and pictures, 2 before 10',names(B.collect(R))==['broken.pdf','locked.pdf','M2.pdf','M10.pdf','scan.png','M1.pdf'],names(B.collect(R))); ok('without the folders inside','M1.pdf' not in names(B.collect(R,False)))
W.QDesktopServices=type('Q',(),{'openUrl':staticmethod(lambda u:S.update(shown=u.toLocalFile()))})
def go(set_,press=True):
    def f(b):
        if isinstance(b,M.DoneBox): S['done']=b; b.show(); wait(200); b.grab().save('/tmp/s_mn_done.png'); b.hide(); return press
        S['box']=b; set_(b); wait(350); S['bad']=b.problem(); return not S['bad']
    W.run_many=f; S.pop('done',None); w.run('many')
    for _ in range(900):
        if 'done' in S or not w.jobs: break
        wait(100)
    wait(200)
def see(b,n): b.show(); wait(700); b.grab().save(f'/tmp/s_{n}.png'); b.hide()
# the window
b=M.ManyBox(w,W.STAMPS,'',None,'Pat'); b.show(); wait(200); ok('asks for files first','folder' in b.note.text() and not b.go.isEnabled(),b.note.text()); b.use_folder(R); wait(400); ok('then for something to do',b.problem()=='Tick what you want done.',b.problem()); ok('goes in a new folder',b.out==os.path.normpath(R+'Finished'),b.out)
b.sub.setChecked(False); ok('folders inside left out',b.list.topLevelItemCount()==5,b.list.topLevelItemCount()); b.sub.setChecked(True); b.stamp.setChecked(True); b.head.setChecked(True); b.list.setCurrentItem(b.list.topLevelItem(2)); wait(500); ok('preview goes through the pages',b.view.count==3 and 'of 3' in b.view.label.text(),b.view.label.text()); a=b.view.big.grab().toImage(); b.stamp.setChecked(False); wait(500); ok('preview shows the stamp',b.view.big.grab().toImage()!=a)
b.stamp.setChecked(True); b.comb.setChecked(True); see(b,'mn1'); b.list.setCurrentItem(b.list.topLevelItem(1)); wait(500); ok('says when a file needs a password','password' in b.view.big.empty,b.view.big.empty); b.list.topLevelItem(0).setCheckState(0,Qt.Unchecked); ok('a tick leaves a file out',len(b.files())==5); [q.setText('') for q in b.cells.values()]; ok('an empty header is no header',bool(b.problem())); b.close()
# separate files, all kinds of work
def one(b): b.use_folder(R); b.ocr.setChecked(True); b.stamp.setChecked(True); b.s_text.setCurrentIndex([t for t,_ in b.stamps].index('FOR REVIEW')); b.head.setChecked(True); b.cells['bc'].setText('Page {page} of {pages}'); b.cells['tl'].setText('{file}')
before={f:open(f,'rb').read() for f in glob.glob(R+'**/*.pdf',recursive=True)}; go(one); D=S['done']; res=w.many_done; F=R+'Finished/'
ok('reports what was left out',sorted(names(r['file'] for r in res['files'] if not r['ok']))==['broken.pdf','locked.pdf'] and any('password' in r['note'] for r in res['files']),[(names([r['file']]),r['note']) for r in res['files']]); ok('folders kept',sorted(os.listdir(F))==['M10.pdf','M2.pdf','Mech','scan.pdf'] and os.listdir(F+'Mech')==['M1.pdf'],os.listdir(F)); ok('originals not touched',all(open(f,'rb').read()==d for f,d in before.items())); ok('folder opens',os.path.normpath(S.get('shown',''))==os.path.normpath(F),S.get('shown'))
q=Pdf(path=F+'M2.pdf'); ok('stamped on the first page only',[[m['text'] for m in q.marks(i) if m['type']=='stamp'] for i in range(3)]==[['FOR REVIEW'],[],[]]); x=q.marks(0)[0]['box']; ok('top right',x[0]+x[2]>1224*.9 and x[1]<100,x); t=[q.doc[i].get_text() for i in range(3)]; ok('header and footer','Page 3 of 3' in t[2] and 'M2.pdf' in t[0],t[2])
q=Pdf(path=F+'scan.pdf'); t=q.doc[0].get_text(); ok('the scan can be searched','Return grilles' in t and 'Exhaust' in t,t)
n=len(res['files']); go(one); ok('a second time keeps the first results',sorted(os.listdir(F))==['M10 (2).pdf','M10.pdf','M2 (2).pdf','M2.pdf','Mech','scan (2).pdf','scan.pdf'] and len(w.many_done['files'])==n,os.listdir(F)); shutil.rmtree(F)
# one file, with changes that are only on screen
w.open_path(R+'M10.pdf'); wait(200); w.pdf.add_mark(0,{'type':'rect','box':[100,100,200,100],'color':'#e0232e','width':3,'op':1}); k=w.bar.count()
def two(b): b.use_folder(R); b.head.setChecked(True); b.cells['bc'].setText('Page {page} of {pages}'); b.cells['tl'].setText(''); b.comb.setChecked(True); b.c_name.setText('Whole set')
go(two); q=w.pdf; ok('opens the combined file',w.bar.count()==k+1 and q.name=='Whole set.pdf' and len(q)==7,(q.name,len(q))); t=[q.doc[i].get_text() for i in range(len(q))]; ok('page numbers run through',all(f'Page {i+1} of 7' in t[i] for i in range(7)),t); ok('a bookmark for each file',[x[1:] for x in q.doc.get_toc()]==[['M2',1],['M10',4],['scan',5],['M1',6]],q.doc.get_toc()); ok('changes on screen come along',any(m['type']=='rect' for m in q.marks(3)))
ok('the header is remembered',w.cfg['many']['hf']['bc']=='Page {page} of {pages}'); go(lambda b:None); ok('nothing without files',S['bad']!='' and 'done' not in S)
print('errors',len(errs))
os._exit(0)
