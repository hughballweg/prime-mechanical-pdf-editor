import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
import sys; sys.path.insert(0,(os.environ.get('PM_INSTALLED') or ROOT)+'/app'); import fitz, math
from pmpdf.engine import *; from pmpdf import geom as G
ok=lambda n,c,x='': print('PASS' if c else 'FAIL',n,x)
T=ROOT+'/testdata/'
p=Pdf(path=T+'saved.pdf'); print(len(p),[len(p.marks(i)) for i in range(2)],[ (f['kind'],f['name'],f['value'],f['state']) for f in p.fields(1)])
B={"color":"#e5391f","width":2,"k":1.6,"author":"H"}
def ms(w,h): return [dict(B,type="cloud",box=[w*.1,h*.1,w*.2,h*.1]),dict(B,type="callout",box=[w*.5,h*.1,150,40],tip=(w*.4,h*.3),text="Check this “duct” Ø12",size=12),dict(B,type="length",pts=[(w*.1,h*.5),(w*.4,h*.5)]),dict(B,type="area",pts=[(w*.6,h*.5),(w*.8,h*.5),(w*.8,h*.7)]),dict(B,type="stamp",box=[w*.1,h*.7,160,50],text="APPROVED",sub="H 12/29/2026"),dict(B,type="note",at=(w*.5,h*.8),note="hey"),dict(B,type="highlight",color="#ffd60a",op=.5,quads=[G.corners((w*.1,h*.3,100,15))]),dict(B,type="pen",strokes=[[(w*.6,h*.3),(w*.65,h*.35),(w*.7,h*.3)]]),dict(B,type="count",pts=[(w*.2,h*.6),(w*.3,h*.6)]),dict(B,type="squiggly",quads=[G.corners((w*.1,h*.35,100,15))])]
for rot in (0,90,180,270):
    d=fitz.open(); pg=d.new_page(width=612,height=792); pg.insert_text((100,100),"Hello world this is text",fontsize=14); pg.set_cropbox(fitz.Rect(20,30,600,780)); pg.set_rotation(rot)
    q=Pdf(data=d.tobytes()); w,h=q.size(0); L=ms(w,h); q.add_marks([(0,m) for m in L]); R=q.marks(0); ok(f'marks rot{rot}',len(R)==10 and all(max(abs(a-b) for a,b in zip(G.bounds(x),G.bounds(y)))<.01 for x,y in zip(L,R)))
    q.doc[0].get_pixmap(dpi=60).save(f'/tmp/r{rot}.png')
    q.rotate([0],90); R2=q.marks(0); w2,h2=q.size(0); ok('turn',R2[0]['type']=='cloud' and abs(R2[0]['box'][2]-L[0]['box'][3])<.01)
    # text edit on rotated page
    u=q.text_units(0); ok('unit',len(u)==1,(u[0]['text'],u[0]['angle'])); q.replace_text(0,u[0],'Replaced words'); t=q.doc[0].get_text(); ok('text swap','Hello' not in t and 'Replaced words' in t); u2=q.text_units(0)[0]; ok('same place',math.dist(u2['box'][:2],u[0]['box'][:2])<3 or (u[0]['angle'] and u2['angle']==u[0]['angle'] and max(abs((a[0]+a[2]*(u[0]['angle']==180)+a[2]*0)-(c[0]+c[2]*(u[0]['angle']==180))) for a,c in [(u[0]['box'],u2['box'])])<3),(u[0]['box'],u2['box'],u2['angle']))
    raw=q.data(); ok('gone from file',b'Hello' not in fitz.open(stream=raw).tobytes(expand=255,garbage=4))
    q.undo(); ok('undo','Hello' in q.doc[0].get_text())
# fields
d=fitz.open(); d.new_page(); q=Pdf(data=d.tobytes())
for i,k in enumerate(['text','check','combo','list','date','button','sign']): q.add_field(0,{"kind":k,"box":[50,50+i*60,14 if k=='check' else 200,14 if k=='check' else 40 if k=='list' else 22],"name":k+'1',"choices":["Mechanical","Plumbing"]})
for v in 'AB': q.add_field(0,{"kind":"radio","box":[300+40*(v=='B'),50,14,14],"name":"rg","value":v})
for i in range(3): q.add_field(0,{"kind":"text","box":[300,100+i*30,80,20],"name":f"n{i}","total":["n0","n1"] if i==2 else None})
F={f['name']+(f['on'] or ''):f for f in q.fields(0)}; print(list(F))
q.set_field(0,F['text1']['xref'],'typed'); q.set_field(0,F['combo1']['xref'],'Plumbing'); q.set_field(0,F['check1Yes']['xref'],True); q.set_field(0,F['rgB']['xref'],True); q.set_field(0,F['n0']['xref'],'10.5'); q.set_field(0,F['n1']['xref'],'4'); print(q.form_values()); q.doc[0].get_pixmap(dpi=90).save('/tmp/fields.png')
r=Pdf(data=q.data()); ok('persist',r.form_values()==q.form_values())
# dress
r.header({"bc":"Page {page} of {pages}","br":"{bates}","prefix":"PM-","size":9}); r.watermark({"text":"DRAFT","color":"#e5391f","op":.2}); r.background("#fff8e0"); t=r.doc[0].get_text(); ok('dress','PM-000001' in t and 'DRAFT' in t); r.undress('PMwm','x'); ok('undress','DRAFT' not in r.doc[0].get_text() and 'PM-0' in r.doc[0].get_text())
# redact
p.add_mark(0,{"type":"redact","quads":[G.corners((1460,780,230,25))],"color":"#000000"}); p.apply_redactions(); ok('redact','SAMPLE OFFICE' not in p.doc[0].get_text() and 'MECHANICAL' in p.doc[0].get_text())
x=Pdf(data=p.data(password='abc'),password='abc'); ok('pw',x.locked)
print('count',Pdf(path=T+'saved.pdf').replace_all('office','WORKROOM'))

# text written with a Windows style font is found again, and letters the font lacks still work
import glob
f=glob.glob(os.environ.get('WINDIR','/none')+'/Fonts/arial.ttf')
p=Pdf(path=T+'x1.pdf'); u=next(x for x in p.text_units(0) if 'MECHANICAL PLAN' in x['text']); p.replace_text(0,u,'A ROOF-TOP PLAN, 45 µ/Ω, naïve “Ø12”'); t=p.doc[0].get_text(); ok('edited text is found again','A ROOF-TOP PLAN, 45 µ/Ω, naïve “Ø12”' in t.replace('\u2126','Ω') and '\xa0' not in t,'Windows font' if f else 'built-in font')
p.add_text(0,(200,300),'Checked ✓ 中文 done-now',14,'#000000'); t=p.doc[0].get_text(); ok('letters the font lacks','Checked ✓ 中文 done-now' in t); p=Pdf(data=p.data(garbage=4)); ok('kept in the saved file','A ROOF-TOP PLAN' in p.doc[0].get_text() and 'done-now' in p.doc[0].get_text())
