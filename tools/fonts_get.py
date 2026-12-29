import os,re,sys,urllib.request,concurrent.futures as cf
OUT='/home/user/fontwork/raw'
F="""roboto opensans lato montserrat inter poppins nunito raleway worksans barlow barlowcondensed sourcesans3 notosans ptsans_ oswald bebasneue robotocondensed archivonarrow arimo carlito exo2 rajdhani firasans ibmplexsans josefinsans quicksand dmsans karla cabin leaguespartan titilliumweb sairacondensed anton tinos merriweather playfairdisplay lora ebgaramond librebaskerville crimsontext ptserif_ gelasio caladea bitter robotoslab zillaslab arvo cinzel cousine robotomono sourcecodepro jetbrainsmono courierprime ibmplexmono sharetechmono architectsdaughter patrickhand caveat kalam permanentmarker indieflower shadowsintolight coveredbyyourgrace dancingscript pacifico greatvibes sacramento allura satisfy alexbrush orbitron blackopsone sairastencilone allertastencil lobster alfaslabone specialelite staatliches teko""".replace('ptsans_','ptsans').replace('ptserif_','ptserif').split()
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen('https://raw.githubusercontent.com/google/fonts/main/'+u.replace('[','%5B').replace(']','%5D'),timeout=40).read()
        except Exception as e: err=e
    return None
def one(f):
    for lic in ('ofl','apache'):
        m=get(f'{lic}/{f}/METADATA.pb')
        if m: break
    else: return f,'MISSING'
    d=f'{OUT}/{f}'; os.makedirs(d,exist_ok=True); open(d+'/METADATA.pb','wb').write(m); t=m.decode(); L=get(f"{lic}/{f}/{'OFL.txt' if lic=='ofl' else 'LICENSE.txt'}"); open(d+'/LICENSE','wb').write(L or b'')
    names=[]
    for b in re.findall(r'fonts \{(.*?)\n\}',t,re.S):
        fn=re.search(r'filename: "(.*?)"',b)[1]; w=int(re.search(r'weight: (\d+)',b)[1])
        if '[' in fn or w in (400,700): names.append(fn)
    for fn in dict.fromkeys(names): x=get(f'{lic}/{f}/{fn}'); x and open(f'{d}/{fn}','wb').write(x)
    return f,lic,'RFN' if L and re.search(rb'with Reserved Font Name',L[:900]) else '',list(dict.fromkeys(names))
with cf.ThreadPoolExecutor(12) as ex:
    for r in ex.map(one,F): print(*r)
