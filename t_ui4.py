import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
import fitz,math
none=lambda *a,**k:None; W.form=none; ans=lambda r: setattr(W,'form',lambda *a,**k:r)
def kind(t,n=0): return [m for m in w.view.marks(n) if m['type']==t]
def esc(): QTest.keyClick(QApplication.focusWidget(),Qt.Key_Escape); wait(20)
def ret(k=Qt.NoModifier): QTest.keyClick(QApplication.focusWidget(),Qt.Key_Return,k); wait(30)
near=lambda c,p: G.dist(G.nearest(p,G.outline(c)),p)
sc=lambda t: next({'k':s[1],'sys':s[2],'name':s[0]} for s in G.SCALES if s[0].startswith(t))
# ---- cloud with a callout
P=Pdf(data=(lambda d:(d.new_page(width=36*72,height=24*72),d.new_page(width=17*72,height=11*72),d.new_page(),d.tobytes())[-1])(fitz.open()),name='Sheets.pdf'); w.add_doc(P); wait(200); v=w.view; v.set_fit('page'); wait(100)
w.run('t:cloudcall'); drag(0,(700,700),(1000,900)); keys('Move this duct up'); ret(Qt.ControlModifier); c=kind('cloud')[0]; b=kind('callout')[0]
ok('cloud and callout',b['cloud']==c['id'] and b['text']=='Move this duct up'); ok('arrow meets the cloud',near(c,b['tip'])<20,near(c,b['tip'])); ok('callout is clear of the cloud',not(b['box'][0]<1000 and b['box'][0]+b['box'][2]>700 and b['box'][1]<900 and b['box'][1]+b['box'][3]>700),b['box'])
x,y,ww,h=b['box']; v.set_tool('select'); drag(0,(x+ww/2-20,y+h/2-6),(400,1300)); b2=kind('callout')[0]; ok('arrow follows a moved callout',b2['box'][0]<300 and near(c,b2['tip'])<20 and G.dist(b2['tip'],b['tip'])>100,(b['tip'],b2['tip']))
v.pick([],0); drag(0,(700,800),(1200,500)); c2=kind('cloud')[0]; b3=kind('callout')[0]; ok('arrow follows a moved cloud',c2['box'][0]>1100 and b3['box']==b2['box'] and near(c2,b3['tip'])<20,b3['tip']); shot('call')
# ---- note numbers
w.run('t:cloudref'); drag(0,(1500,900),(1700,1000)); ok('next number is offered',QApplication.focusWidget().toPlainText()=='1'); ret(); r=kind('ref')[0]; N=kind('notes'); ok('hexagon and notes box',r['text']=='1' and len(N)==1 and N[0]['title']=='NOTES:' and [q['n'] for q in N[0]['rows']]==['1']); nb=N[0]['box']; ok('notes start top right',nb[0]+nb[2]>36*72*.9 and nb[1]<24*72*.1,nb)
w.run('t:cloudref'); drag(0,(1500,1200),(1700,1300)); keys('123x'); ok('two digits at most',QApplication.focusWidget().toPlainText()=='12',QApplication.focusWidget().toPlainText()); ret(); ok('a line for each new number',[q['n'] for q in kind('notes')[0]['rows']]==['1','12'])
w.run('t:cloudref'); drag(0,(1900,1200),(2100,1300)); keys('1'); ret(); ok('the same number shares its line',len(kind('ref'))==3 and [q['n'] for q in kind('notes')[0]['rows']]==['1','12'])
w.view.pick([kind('ref')[0]['xref']],0); wait(20); ok('write note is offered',not w.wnote.isHidden()); w.go_note(); wait(50); keys('Verify the height in the field'); QTest.keyClick(QApplication.focusWidget(),Qt.Key_Tab); wait(80); keys('Reuse the hanger'); ret(); ok('explanations',[q['t'] for q in kind('notes')[0]['rows']]==['Verify the height in the field','Reuse the hanger'],kind('notes')[0]['rows'])
v.set_fit('page'); wait(50); n=kind('notes')[0]; v.edit_notes(0,n,None); v.editor.selectAll(); keys('KEYED NOTES:'); ret(); ok('title',kind('notes')[0]['title']=='KEYED NOTES:')
# moving a hexagon: free nearby, held close
c=kind('cloud')[1]; r=[q for q in kind('ref') if q['cloud']==c['id']][0]; x,y,ww,h=r['box']; v.pick([],0); drag(0,(x+ww/2,y+h/2),(1600,1090)); r=[q for q in kind('ref') if q['cloud']==c['id']][0]; m=(r['box'][0]+ww/2,r['box'][1]+h/2); ok('hexagon moves nearby',abs(m[0]-1600)<6 and abs(m[1]-1090)<6,m)
drag(0,m,(1600,1500)); r=[q for q in kind('ref') if q['cloud']==c['id']][0]; m=(r['box'][0]+ww/2,r['box'][1]+h/2); ok('but not far away',near(c,m)<=58*2.61,near(c,m))
v.pick([],0); drag(0,(1500,950),(1300,1450)); c2=[q for q in kind('cloud') if q['id']==c['id']][0]; r2=[q for q in kind('ref') if q['cloud']==c['id']][0]; ok('hexagon goes with its cloud',abs((r2['box'][0]-r['box'][0])-(c2['box'][0]-c['box'][0]))<.1 and abs((r2['box'][1]-r['box'][1])-(c2['box'][1]-c['box'][1]))<.1 and G.dist(c['box'][:2],c2['box'][:2])>100)
# numbers changed and removed
r12=[q for q in kind('ref') if q['text']=='12'][0]; v.edit_ref(0,dict(r12)); v.editor.selectAll(); keys('7'); ret(); R=kind('notes')[0]['rows']; ok('a new number keeps its words',[(q['n'],q['t']) for q in R]==[('1','Verify the height in the field'),('7','Reuse the hanger')],R)
r1=[q for q in kind('ref') if q['text']=='1'][0]; v.edit_ref(0,dict(r1)); v.editor.selectAll(); keys('9'); ret(); ok('the other 1 keeps its line',[q['n'] for q in kind('notes')[0]['rows']]==['1','7','9'],[q['n'] for q in kind('notes')[0]['rows']])
r9=[q for q in kind('ref') if q['text']=='9'][0]; v.pick([[q for q in kind('cloud') if q['id']==r9['cloud']][0]['xref']],0); v.delete_picked(); ok('deleting a cloud takes its number and empty line',[q['n'] for q in kind('notes')[0]['rows']]==['1','7'] and len(kind('ref'))==2); w.pdf.undo(); ok('undo brings both back',len(kind('ref'))==3 and [q['n'] for q in kind('notes')[0]['rows']]==['1','7','9'])
n=kind('notes')[0]; x,y,ww,h=n['box']; v.pick([],0); drag(0,(x+ww*.6,y+8),(x+ww*.6-300,y+108)); q=kind('notes')[0]['box']; ok('notes box moves',abs(q[0]-x+300)<6 and abs(q[1]-y-100)<6,q)
c0=kind('cloud')[0]; v.pick([c0['xref']],0); wait(20); ok('buttons for a plain cloud',not w.wcall.isHidden() and not w.wref.isHidden()); w.on_cloud('add_ref'); ret(); ok('number added to an existing cloud',len(kind('ref'))==4)
# each page has its own
v.go(1); wait(50); w.run('t:cloudref'); drag(1,(300,300),(420,380)); ok('numbers start again on a page',QApplication.focusWidget().toPlainText()=='1'); ret(); ok('its own notes box',[q['n'] for q in kind('notes',1)[0]['rows']]==['1'] and len(kind('notes',0))==1)
# copying a cloud keeps its number linked
v.pick([m['xref'] for m in v.marks(1) if m['type'] in('cloud','ref')],1); w.c_copy(); w.paste_at(1,700,300); C=kind('cloud',1); R=kind('ref',1); ok('copy keeps the pair',len(C)==2 and {q['cloud'] for q in R}=={q['id'] for q in C} and len(kind('notes',1)[0]['rows'])==1)
shot('notes1'); v.go(0); wait(50); shot('notes0')
# ---- scale: ducts, sizes and the scale box
ok('no scale box before a scale',not any(kind('scalebox',i) for i in range(3)))
v.asked_scale=True; w.wide.setText('24"'); w.set_duct(); a=v.new({'type':'duct','pts':[(300,300),(800,300)],'cad':1,'real':24,'gap':G.gap_for(24,None)},0); w.pdf.add_mark(0,a); d=kind('duct')[0]; ok('duct before a scale',G.wide(d)=='24"' and d['gap']==18,G.measured(d))
w.put_scale(sc('1/8'),0,False); d=kind('duct')[0]; ok('1/8 scale',abs(d['gap']-18)<1e-6 and G.path_len(d['pts'])==500 and G.measured(d)=="55'-6 1/2\", 24\" wide",G.measured(d))
w.put_scale(sc('1/4'),0,False); d=kind('duct')[0]; ok('1/4 scale: wider duct, same length',abs(d['gap']-36)<1e-6 and G.path_len(d['pts'])==500 and G.measured(d)=="27'-9 1/2\", 24\" wide",G.measured(d))
B=kind('scalebox'); ok('one scale box, bottom right',len(B)==1 and B[0]['box'][0]+B[0]['box'][2]>36*72*.9 and B[0]['box'][1]+B[0]['box'][3]>24*72*.9 and not kind('scalebox',1),B[0]['box'])
w.put_scale(sc('1" = 20'),1,False); w.put_scale({'k':3.21,'sys':'ft','name':'set by hand'},2,False)
def proof(n):
    """read the saved drawing: the ruler and the bar as they really are on the sheet"""
    a=kind('scalebox',n)[0]; q=G.scale_plan(a['scale'],a['paper'],a['k']); d=fitz.open(stream=w.pdf.data(),filetype='pdf'); d.bake(); pg=d[n]; R=fitz.Rect(a['box'][0],a['box'][1],a['box'][0]+a['box'][2],a['box'][1]+a['box'][3])
    D=[i for g in pg.get_drawings() for i in g['items'] if i[0]=='l' and R.contains(i[1]) and abs(i[1].y-i[2].y)<.01]; L=[abs(i[1].x-i[2].x) for i in D]; return any(abs(l-q['n']*72)<.05 for l in L), abs(q['bar']*a['scale']['k']-q['step'])<1e-6, q['labels'], G.scale_words(a['scale'])
for n,t in ((0,'SCALE: 1/4" = 1\'-0"'),(1,'SCALE: 1" = 20\''),(2,'measured')): r=proof(n); ok(f'scale box {n+1} is true',r[0] and r[1] and t in r[3],r)
b=kind('scalebox')[0]['box']; v.pick([],0); drag(0,(b[0]+b[2]/2,b[1]+6),(b[0]+b[2]/2-500,b[1]-394)); q=kind('scalebox')[0]['box']; ok('scale box moves',abs(q[0]-b[0]+500)<6,q); w.put_scale(sc('1/8'),0,False); q2=kind('scalebox')[0]['box']; ok('and stays put when the scale changes',abs(q2[0]+q2[2]-q[0]-q[2])<1 and len(kind('scalebox'))==1,q2)
e=Pdf(data=w.pdf.extract([1])); ok('an extracted sheet keeps its scale',e.scales.get(0,{}).get('name','').startswith('1" = 20')); w.pdf.insert_pdf(fitz.open(stream=w.pdf.extract([1]),filetype='pdf'),0); ok('and an inserted one',w.pdf.scales[0]['name'].startswith('1" = 20') and w.pdf.scales[1]['name'].startswith('1/8')); w.pdf.undo()
w.pdf.rotate([1],90); wait(50); ok('turned page keeps the parts together',near(kind('cloud',1)[0],(lambda z:(z[0]+z[2]/2,z[1]+z[3]/2))(kind('ref',1)[0]['box']))<120); shot('turned'); w.pdf.undo()
w.put_scale(None,1,False); ok('clearing the scale clears the box',not kind('scalebox',1))
v.go(2); wait(50); shot('scale2'); v.go(0); wait(50); shot('scale0')
# ---- on a real sheet nothing gets covered
w.run('sample'); wait(300); v=w.view; before=[q[0] for q in v.words(0)]; w.run('t:cloudref'); drag(0,(300,420),(420,480)); ret(); w.put_scale(sc('1/8'),0,False); wait(50)
hit=lambda b,q: b[0]<q[0]+q[2] and q[0]<b[0]+b[2] and b[1]<q[1]+q[3] and q[1]<b[1]+b[3]
ok('new boxes keep off the printed words',not any(hit(kind(t)[0]['box'],q) for t in ('notes','scalebox') for q in before),(kind('notes')[0]['box'],kind('scalebox')[0]['box'])); shot('real'); v.set_zoom(1.6); v.show_box(0,kind('scalebox')[0]['box']); shot('real_scale'); v.show_box(0,kind('notes')[0]['box']); shot('real_notes'); v.set_zoom(3); v.show_box(0,kind('scalebox')[0]['box']); shot('big')
print('errors',len(errs))
