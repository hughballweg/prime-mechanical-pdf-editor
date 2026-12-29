import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
import sys,json,subprocess,os,fitz; sys.path.insert(0,ROOT+'/app')
from pmpdf.engine import Pdf; from pmpdf import sign
T=ROOT+'/testdata/saved.pdf'; O='/tmp/w/'; os.makedirs(O,exist_ok=True)
d=fitz.open(T); s=fitz.open()
for p in d: pm=p.get_pixmap(dpi=150 if p.rect.width>1000 else 220); q=s.new_page(width=p.rect.width,height=p.rect.height); q.insert_image(q.rect,stream=pm.tobytes('jpg'))
s[1].set_rotation(90); s.save(O+'scan.pdf')
def run(**j):
    json.dump(j,open(O+'j.json','w')); r=subprocess.run([sys.executable,'-m','pmpdf.worker',O+'j.json'],cwd=ROOT+'/app',capture_output=True,text=True); print(j['task'],r.returncode,r.stderr[-600:],os.path.getsize(j['out']) if os.path.exists(j['out']) else '')
run(task='ocr',file=O+'scan.pdf',out=O+'o.json',pages=[0,1])
o={int(k):v for k,v in json.load(open(O+'o.json')).items()}; print([(v['turn'],len(v['words'])) for v in o.values()],[w[4] for w in o[1]['words']][:20]); p=Pdf(path=O+'scan.pdf'); p.add_ocr(o); f=p.find('Change order',1); print('find',f,'office',len(p.find('OFFICE',0)),'vs',len(Pdf(path=T).find('OFFICE',0)), Pdf(path=T).find('Change order',1)); open(O+'ocr.pdf','wb').write(p.data())
for t,e in (('word','docx'),('excel','xlsx'),('ppt','pptx'),('text','txt'),('images','png')): run(task=t,file=T,out=O+'x.'+e,pages=[0,1])
run(task='word',file=O+'scan.pdf',out=O+'scan.docx',pages=[1])
sign.make_id(O+'me.pfx','pw','Test Person','Acme'); g=sign.load(O+'me.pfx','pw'); b=sign.sign(open(T,'rb').read(),g,page=1,box=(50,60,250,110),reason='Approved'); open(O+'signed.pdf','wb').write(b); print(sign.check(b)); bad=b.replace(b'Contents',b'Contentz',1); print(sign.check(b[:3000]+b'X'+b[3001:])[0]['ok'])
