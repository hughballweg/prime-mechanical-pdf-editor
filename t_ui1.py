import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
shot('start')
w.open_path(ROOT+'/testdata/x1.pdf'); wait(400); shot('home')
for t in ('Pages','Comment','Form'): w.show_tab(t); shot(t.lower())
w.show_panel('marks'); w.view.set_fit('page'); wait(200)
n0=len(w.pdf.marks(0))
for t,a,b in (('rect',(200,200),(300,260)),('cloud',(400,200),(520,280)),('ellipse',(600,200),(700,260)),('line',(200,300),(300,340)),('arrow',(400,300),(500,340)),('length',(200,900),(500,900)),('pen',(600,300),(680,330))): w.run('t:'+t); drag(0,a,b); 
ok('draw',len(w.pdf.marks(0))==n0+7,len(w.pdf.marks(0))-n0)
w.run('t:select'); m=w.pdf.marks(0)[-7]; b=m['box']; w.view.pick([],0); click(0,b[0],b[1]+20); ok('pick',w.view.sel==[m['xref']]); w.set_opt('color','#1b8a3a'); ok('recolour',any(x.get('color')=='#1b8a3a' for x in w.pdf.marks(0)))
drag(0,(b[0],b[1]+20),(b[0]+50,b[1]+60)); mm=[x for x in w.pdf.marks(0) if x['xref'] in w.view.sel][0]; ok('move',abs(mm['box'][0]-b[0]-50)<4,mm['box'])
w.run('t:text'); click(0,800,300); keys('Typed on page'); QTest.keyClick(QApplication.focusWidget(),Qt.Key_Return,Qt.ControlModifier); wait(30); ok('text',any(x.get('text')=='Typed on page' for x in w.pdf.marks(0)))
w.run('t:callout'); drag(0,(900,400),(1000,320)); keys('Check'); w.run('t:select'); ok('callout',any(x['type']=='callout' and x['text']=='Check' for x in w.pdf.marks(0)))
w.run('t:area'); [click(0,*p) for p in ((200,600),(300,600),(300,700))]; QTest.keyClick(w.view,Qt.Key_Return); wait(20); ok('area',any(x['type']=='area' for x in w.pdf.marks(0)))
w.run('t:highlight'); u=[x for x in w.pdf.words(0) if x[1]=='GENERAL'][0][0]; drag(0,(u[0]+2,u[1]+5),(u[0]+70,u[1]+5)); ok('highlight',[x for x in w.pdf.marks(0)][-1]['type']=='highlight')
w.arm('stamp',{'text':'APPROVED','color':'#1b8a3a'}); click(0,1550,900); ok('stamp',w.pdf.marks(0)[-1]['type']=='stamp')
shot('marked')
# edit text
w.run('t:edit'); u=next(x for x in w.pdf.text_units(0) if 'MECHANICAL PLAN' in x['text']); b=u['box']; click(0,b[0]+b[2]/2,b[1]+b[3]/2); shot('editing'); e=QApplication.focusWidget(); e.selectAll(); keys('FIRST FLOOR PIPING PLAN'); w.run('t:select'); wait(50); t=w.pdf.doc[0].get_text(); ok('edit text','PIPING PLAN' in t and u['text'] not in t); w.pdf.undo(); ok('undo',u['text'] in w.pdf.doc[0].get_text())
# fields: add and use
w.view.set_fit('width'); w.view.go(1); wait(100); answer({'choices':'Red\nBlue','name':'Colour'})
w.run('t:f:text'); drag(1,(60,700),(220,720)); ok('now select',w.view.tool=='select'); click(1,100,710); ok('own field live',w.view.fedit is not None); keys('hello'); w.view.close_field(); F=[f for f in w.pdf.fields(1) if f['name'].startswith('Text')]; ok('own field typed',F and F[-1]['value']=='hello')
w.run('t:f:combo'); drag(1,(260,700),(400,720)); click(1,300,710); c=w.view.fedit; wait(50); shot('combo'); ok('own dropdown',c is not None and c.count()>=2,c and [c.itemText(i) for i in range(c.count())]); c.hidePopup(); c.setCurrentText('Blue'); w.view.close_field(); ok('chosen',[f['value'] for f in w.pdf.fields(1) if f['name']=='Colour']==['Blue'])
shot('fields')
answer({}); w.run('t:f:check'); click(1,450,710); 
k=[f for f in w.pdf.fields(1) if f['kind']=='check'][-1]; click(1,k['box'][0]+5,k['box'][1]+5); ok('check',[f for f in w.pdf.fields(1) if f['kind']=='check'][-1]['state']=='Yes')
w.run('t:fields'); shot('designer'); 
print('errors',len(errs))
