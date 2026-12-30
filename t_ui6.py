import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
import fitz
from pmpdf.canvas import TOP,BOTTOM
def made(*S): d=fitz.open(); [d.new_page(width=a*72,height=b*72) for a,b in S]; return d.tobytes()
def seen(v,n=0):
    """the whole page shows, clear of the bars, and its middle is the middle of the free space"""
    r=v.rect(n); W0,H0=v.viewport().width(),v.viewport().height(); inside=r.left()>=0 and r.right()<=W0+1 and r.top()>=TOP-2 and r.bottom()<=H0-BOTTOM+2; return inside and abs(r.center().x()-W0/2)<2 and abs(r.center().y()-(TOP+H0-BOTTOM)/2)<2,[round(x) for x in (r.left(),r.top(),r.right(),r.bottom(),W0,H0)]
F={'letter':[(8.5,11)]*3,'one letter':[(8.5,11)],'11x17 sideways':[(17,11)]*2,'36x24':[(36,24)]*4,'24x36':[(24,36)],'small page then large':[(8.5,11),(36,24),(36,24)],'large page then small':[(36,24),(8.5,11)],'long strip':[(36,6)]*3,'card':[(3.5,2)]*2}
for size in ((1440,900),(1100,700)):
    w.resize(*size); wait(80)
    for name,S in F.items():
        p='/tmp/w/'+name.replace(' ','_')+'.pdf'; open(p,'wb').write(made(*S)); w.open_path(p); wait(120); v=w.view; ok(f'{name} opens whole and centered at {size[0]}',v.cur==0 and v.fit=='page' and seen(v)[0],seen(v)[1])
        if name=='small page then large' and size[0]==1440: shot('open1')
        if name=='36x24' and size[0]==1440: shot('open2'); v.go(2); wait(40); ok('going to a page centers it',v.cur==2 and seen(v,2)[0],seen(v,2)[1]); v.go(3); wait(40); ok('the last page too',v.cur==3 and seen(v,3)[0],seen(v,3)[1]); v.go(0)
        if name=='letter': w.resize(size[0]+150,size[1]+60); wait(100); ok('still whole after the window changes size',seen(v)[0],seen(v)[1]); w.resize(*size); wait(80)
        if name=='large page then small': v.set_fit('width'); wait(30); r=v.rect(0); ok('fit width is centered',abs(r.center().x()-v.viewport().width()/2)<2); v.set_mode('one'); v.set_fit('page'); wait(30); ok('single page view',seen(v)[0],seen(v)[1])
        w.close_doc(w.bar.currentIndex()); wait(20)
w.open_path(ROOT+'/app/sample.pdf'); wait(150); ok('sample',seen(w.view)[0],seen(w.view)[1]); shot('open3')
print('errors',len(errs))
