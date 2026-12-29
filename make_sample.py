import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
import sys; sys.path.insert(0,ROOT+'/app')
from pmpdf.engine import *; from pmpdf import geom as G
d=fitz.open(ROOT+'/testdata/x1.pdf'); 
for n,x in ((0,7),(1,10)):
    d.xref_set_key(d[n].xref,'Contents',f'{x} 0 R')
    if n==0: d.xref_set_key(d[n].xref,'Annots','null')
d.set_metadata({'title':'Sample drawing and form'}); q=Pdf(data=d.tobytes(garbage=4,deflate=True)); s=G.SCALES[2]; q.scales={0:{'k':s[1],'sys':s[2],'name':s[0]}}
for f in q.fields(1):
    if f['name'] in ('Extra field','Extra check','Pick'): q.delete_field(1,f['xref'])
B=dict(color='#e5391f',op=1,k=1.8,width=2.2,author='Sample reviewer')
q.add_marks([(0,dict(B,type='cloud',box=[630,308,210,174],note='Conference room airflow looks low for 14 people. Please check.')),(0,dict(B,type='callout',box=[880,30,270,54],tip=(800,312),size=19,text='Check CFM for 14 people.\nIs VAV 1-3 big enough?')),(0,dict(B,type='length',color='#1565c0',pts=[(513,820),(795,820)],size=20)),(0,dict(B,type='stamp',color='#1565c0',box=[1476,560,224,72],text='FOR REVIEW',sub='Sample stamp')),(0,dict(B,type='highlight',color='#ffd60a',op=.5,quads=[G.corners((1470,211,206,16))]))])
q.add_field(1,{'kind':'sign','box':[48,640,282,36],'name':'Signature 1'})
for f in q.fields(1): print(f['name'],f['kind'],f['value'])
open(ROOT+'/app/sample.pdf','wb').write(q.data(garbage=4)); d=fitz.open(ROOT+'/app/sample.pdf'); a=d[0].get_pixmap(dpi=45); a.save('/tmp/a.png'); d[1].get_pixmap(dpi=60).save('/tmp/b.png')
