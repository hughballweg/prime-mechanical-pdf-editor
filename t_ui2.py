import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
import json,csv
w.run('sample'); wait(500); shot('sample'); O=os.path.abspath('/tmp/w/ui').replace(os.sep,'/')+'/'; shutil.rmtree(O,ignore_errors=True); os.makedirs(O); S={'f':None}
w.ask_save=lambda t,n,f:O+(S['f'] or n); FD=type('FD',(),{}); W.QFileDialog=FD
FD.getOpenFileName=staticmethod(lambda *a,**k:(S['o'],'')); FD.getOpenFileNames=staticmethod(lambda *a,**k:(S['oo'],'')); FD.getExistingDirectory=staticmethod(lambda *a,**k:O); FD.getSaveFileName=staticmethod(lambda *a,**k:(O+(S['f'] or 'x.csv'),''))
N=lambda:len(w.pdf)
def job():
    t=time.time()
    while w.jobs and time.time()-t<60: wait(50)
    wait(50)
def T(n,f):
    try: f()
    except Exception as e: errs.append(e); print('FAIL',n,repr(e))
W.paper=lambda *a:{'w':2592.0,'h':1728.0,'n':2,'at':0}; w.run('insblank'); ok('blank 36x24 x2 at front',N()==4 and w.pdf.size(0)==(2592,1728) and w.pdf.size(1)==(2592,1728) and w.view.cur==0,w.pdf.size(0)); w.run('undo'); ok('one undo',N()==2); PB=D.PaperBox(w,'t','ok'); W.paper=lambda *a:{**PB.result_(),'at':1}; w.view.go(0); w.run('insblank'); ok('blank letter',N()==3 and w.pdf.size(1)==(612,792),w.pdf.size(1)); w.run('duplicate'); ok('dup',N()==4); answer({'p':'2-3'}); w.run('delpages'); ok('del',N()==2,N()); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); w.run('rotR'); w.run('undo')
answer({'p':'2'}); w.run('extract'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('extract',w.bar.count()==3 and N()==1); w.close_doc(2)
answer({'h':'n','n':1}); w.run('split'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('split',sum('part' in f for f in os.listdir(O))==2)
S['o']=ROOT+'/testdata/q.pdf'; answer({'n':'1','m':'1'}); w.run('reppages'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('replace','PROPOSAL' in w.pdf.doc[0].get_text()); w.run('undo')
S['oo']=[ROOT+'/testdata/q.pdf',ROOT+'/app/prime.png']; answer({'w':'front'}); w.run('insfile'); ok('insfile',N()==4 and 'PROPOSAL' in w.pdf.doc[0].get_text()); w.run('undo'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('back',N()==2)
w.run('reverse'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('reverse','Change order' in w.pdf.doc[0].get_text()); w.run('undo')
answer({'p':'all'}); w.a_crop((0,[100,100,800,600])); ok('crop',abs(w.pdf.size(0)[0]-800)<1,w.pdf.size(0)); w.run('uncrop'); print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('uncrop',w.pdf.size(0)[0]==1728)
for c,v in (('header',{'tl':'{file}','bc':'Page {page}'}),('watermark',{'text':'DRAFT'}),('background',{})): answer(v); w.run(c)
print('n',[len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); ok('dress','DRAFT' in w.pdf.doc[1].get_text() and 'Page 2' in w.pdf.doc[1].get_text()); answer({'x':True}); w.run('watermark'); w.run('background'); w.run('header'); ok('undress','DRAFT' not in w.pdf.doc[1].get_text() and 'Page 2' not in w.pdf.doc[1].get_text()); answer({'prefix':'PM-'}); w.run('bates'); ok('bates','PM-000002' in w.pdf.doc[1].get_text())
answer({'t':'Plan'}); w.run('addmark'); w.view.go(1); answer({'t':'Form'}); w.run('addmark'); w.toc.setCurrentItem(w.toc.topLevelItem(1)); w.toc_edit('in'); ok('toc',[x[:2] for x in w.pdf.doc.get_toc()]==[[1,'Plan'],[2,'Form']],w.pdf.doc.get_toc()); shot('toc')
S['o']=ROOT+'/testdata/q.html'; w.run('attach'); ok('attach',w.alist.count()==1 and w.pdf.doc.embfile_names()==['q.html']); w.save_attachment('q.html'); ok('attsave',os.path.exists(O+'q.html'))
w.find.setText('OFFICE'); w.do_find(); ok('find',len(w.view.hits)==6,len(w.view.hits)); shot('find'); w.step_hit(1)
answer({'f':'OFFICE','n':'WORKROOM'}); w.run('replace'); ok('replaceall','WORKROOM' in w.pdf.doc[0].get_text() and 'OFFICE' not in w.pdf.doc[0].get_text())
answer({'s':'1/4" = 1\'-0"','a':True}); w.run('scale'); ok('scale',"-" in G.measured([m for m in w.pdf.marks(0) if m['type']=='length'][0]),G.measured([m for m in w.pdf.marks(0) if m['type']=='length'][0]))
print([len(w.pdf.marks(i)) for i in range(N())],[len(w.pdf.fields(i)) for i in range(N())]); w.run('csv'); ok('csv',len(list(csv.reader(open(O+w.stem()+' markups.csv',encoding='utf-8-sig'))))==6)
# forms
F={f['name']:f for f in w.pdf.fields(1)}; w.pdf.set_field(1,F['number']['xref'],'7'); w.run('exportform'); w.run('reset'); ok('reset',w.pdf.form_values()['number']==''); S['o']=O+w.stem()+' data.csv'; w.run('importform'); ok('import',w.pdf.form_values()['number']=='7')
S['oo']=[ROOT+'/app/sample.pdf']; w.run('formsheet'); ok('sheet',os.path.exists(O+'x.csv'))
n0=len(w.pdf.fields(1)); a=w.pdf.detect_fields(1); print('detect on sample',len(a),[x['name'] for x in a][:5])
f=[f for f in w.pdf.fields(1) if f['name']=='trade'][0]; answer({'name':'trade2','choices':'A\nB'}); w.a_fieldprops((1,f)); ok('fieldprops',any(x['name']=='trade2' and x['choices']==['A','B'] for x in w.pdf.fields(1)))
# sign
s=['ink',[[(0,.5),(.3,.1),(.6,.9),(1,.4)]],3]; w.cfg['signs']['sign']=s; w.arm_sign('sign'); click(1,190,655) if False else None; w.view.go(1); wait(80); click(1,150,500); ok('sign',w.pdf.marks(1)[-1]['type']=='ink'); im=D.png(D.text_picture('Test','Arial')); w.arm('ink',{'sig':['picture',im.hex()],'h':40}); click(1,400,500); mine=lambda: [m for m in w.pdf.marks(1) if m['type']!='scalebox']; ok('picsign',len(mine())==2)
S['o']=ROOT+'/app/prime.png'; w.run('addpic'); click(1,400,300); ok('addpic',len(mine())==3); shot('signed')
# redact
answer({'t':'BREAK ROOM'}); w.run('redactfind'); w.run('redactgo'); ok('redact','BREAK ROOM' not in w.pdf.doc[0].get_text())
S['f']='work.pdf'; w.run('saveas'); ok('save',os.path.exists(O+'work.pdf') and not w.pdf.dirty and w.pdf.path==O+'work.pdf'); b=open(O+'work.pdf','rb').read(); w.pdf.dirty=True; w.run('save'); ok('same bytes',open(O+'work.pdf','rb').read()==b)
S['f']='prot.pdf'; answer({'a':'abc','b':'abc'}); w.run('password'); d=fitz.open(stream=open(O+'prot.pdf','rb').read()); ok('password',d.needs_pass)
answer({'p':'abc'}); w.open_path(O+'prot.pdf'); ok('open pw',w.pdf.name=='prot.pdf'); w.run('nopassword'); w.run('save'); ok('remove pw',not fitz.open(O+'prot.pdf').needs_pass); w.c_close()
S['f']='signed.pdf'; answer({'i':'new','n':'Test Person','p':'secret1','q':'secret1'}); w.run('certsign'); ok('certsign',w.pdf.name=='signed.pdf' and w.doc.sigs and w.doc.sigs[0]['ok'],w.doc.sigs and w.doc.sigs[0]['text']); shot('cert'); w.c_close()

for k in ('word','excel','ppt','images','text'): S['f']='out.'+{'word':'docx','excel':'xlsx','ppt':'pptx','images':'png','text':'txt'}[k]; answer({}); W.sure=lambda *a:False; w.run('to:'+k); job()
ok('exports',{'out.docx','out.xlsx','out.pptx','out.txt','out 1.png'}<=set(os.listdir(O)),sorted(f for f in os.listdir(O) if f.startswith('out')))
W.sure=lambda *a:True; w.open_path(ROOT+'/testdata/scan.pdf'); wait(100); w.run('ocr'); job(); ok('ocr',len(w.pdf.find('OFFICE',0))>3,w.toast.text()); w.pdf.dirty=False; w.c_close()
answer({'q':'96'}); w.run('shrink'); print(w.toast.text()); answer({}); w.run('props'); w.run('flatten'); ok('flatten',not w.pdf.fields(1) and not w.pdf.marks(0)); w.run('sanitize')
for c in ('v:one','v:two','v:twoscroll','v:scroll','fit:page','fit:width','actual','keys','about','settings'): w.run(c); wait(20)
w.run('v:one'); w.view.go(0); w.view.set_fit('page'); QTest.keyClick(w.view,Qt.Key_PageDown); ok('paging',w.view.cur==1)
W.paper=lambda *a:{'w':792,'h':1224,'n':2,'at':0}; w.run('new'); ok('new',N()==2 and w.pdf.size(1)==(792,1224)); S['oo']=[ROOT+'/app/prime.png',ROOT+'/testdata/q.html']; 
w.make_pdf([ROOT+'/app/prime.png']); ok('fromfiles',w.pdf.name=='prime.pdf')
w.recover_save(); ok('recovery',len(os.listdir(HOME+'/recovery'))>=2)
from PySide6.QtPrintSupport import QPrinter
w.bar.setCurrentIndex(1); from pmpdf.printing import PrintBox; b=PrintBox(w,w.pdf,w.view,W.ranges); b.printer.setCurrentIndex(b.printer.count()-1); b.pr.setOutputFileName(O+'print.pdf'); b.run(w); d=fitz.open(O+'print.pdf'); ok('print',len(d)==2,[p.rect for p in d]); d[0].get_pixmap(dpi=50).save('/tmp/print.png')
print('errors',len(errs))
