import os,re,glob,json,shutil,sys
from concurrent.futures import ProcessPoolExecutor
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset
R='/home/user/fontwork/raw'; O='/home/user/repo/app/fonts/more'
def keep():
    u=set(range(0x20,0x7f))|set(range(0xa0,0x250))|{0x2c6,0x2c7,0x2d8,0x2d9,0x2da,0x2db,0x2dc,0x2dd}|set(range(0x370,0x530))|set(range(0x1e00,0x1f00))|set(range(0x2000,0x2070))|set(range(0x2070,0x20c0))|set(range(0x2100,0x2215))|set(range(0x2215,0x2270))|{0x25a0,0x25a1,0x25b2,0x25bc,0x25cb,0x25cf,0x25ca,0x2713,0x2717,0xfb01,0xfb02}
    return u
def one(f):
    d=f'{R}/{f}'; meta=open(d+'/METADATA.pb').read(); name=re.search(r'^name: "(.*?)"',meta,re.M)[1]; cat=re.search(r'^category: "(.*?)"',meta,re.M)[1]; L=open(d+'/LICENSE','rb').read(); rfn=b"reserved font name" in L[:900].lower()
    vs=glob.glob(glob.escape(d)+'/*[[]*.ttf')
    if vs and rfn: return None
    out={}; k=re.sub(r'\W','',name)
    def save(t,slot,mod):
        fn=f'{k}-{slot}.ttf'
        if mod:
            s=subset.Subsetter(subset.Options(layout_features=['kern','liga','mark','mkmk','ccmp','locl'],name_IDs=['*'],name_languages=['*'],notdef_outline=True,glyph_names=False,hinting=False,legacy_kern=False)); s.populate(unicodes=keep()); s.subset(t)
            fam=name; sub={'R':'Regular','B':'Bold','I':'Italic','BI':'Bold Italic'}[slot]
            for r in list(t['name'].names):
                if r.nameID in (1,2,3,4,6,16,17,21,22,25): t['name'].removeNames(nameID=r.nameID)
            for i,v in ((1,fam),(2,sub),(3,f'{k}-{slot}'),(4,f'{fam} {sub}' if slot!='R' else fam),(6,f"{k}-{sub.replace(' ','')}")): t['name'].setName(v,i,3,1,0x409)
            b='B' in slot; i='I' in slot; t['OS/2'].usWeightClass=700 if b else 400; fs=t['OS/2'].fsSelection&~0b1100001; t['OS/2'].fsSelection=fs|(32 if b else 0)|(1 if i else 0)|(0 if b or i else 64); t['head'].macStyle=(1 if b else 0)|(2 if i else 0)
            if 'STAT' in t: del t['STAT']
        t['OS/2'].fsType=0 if mod else t['OS/2'].fsType
        if mod: t.save(f'{O}/{fn}')
        out[slot]=fn
    if vs:
        for v in vs:
            it='Italic' in os.path.basename(v)
            ax={a.axisTag:(a.minValue,a.defaultValue,a.maxValue) for a in TTFont(v)['fvar'].axes}
            for w,s in ((400,'R'),(700,'B')):
                if 'wght' in ax and not ax['wght'][0]<=w<=ax['wght'][2]: 
                    if w==700: continue
                    w=max(w,ax['wght'][0])
                loc={a:x[1] for a,x in ax.items()}; loc['wght']=w; t=instancer.instantiateVariableFont(TTFont(v),{a:loc[a] for a in ax}); save(t,('' if it and s=='R' else s)+('I' if it else ''),True)
    else:
        for fn in glob.glob(d+'/*.ttf'):
            m=os.path.basename(fn).lower(); s=('B' if 'bold' in m else '')+('I' if 'italic' in m else '') or 'R'
            if rfn: shutil.copy(fn,f'{O}/{k}-{s}.ttf'); out[s]=f'{k}-{s}.ttf'
            else: save(TTFont(fn),s,True)
    if 'R' not in out: return None
    open(f'{O}/licenses/{k}.txt','wb').write(L)
    q=TTFont(f"{O}/{out['R']}")['name']; return name,{'cat':cat,'files':out,'real':q.getDebugName(1)}
if __name__=='__main__':
    shutil.rmtree(O,ignore_errors=True); os.makedirs(O+'/licenses')
    with ProcessPoolExecutor(6) as ex: r=[x for x in ex.map(one,sorted(os.listdir(R))) if x]
    json.dump(dict(sorted(r)),open(O+'/fonts.json','w'),indent=0); print(len(r)); print([ (n,v['cat'],''.join(v['files'])) for n,v in sorted(r)])
