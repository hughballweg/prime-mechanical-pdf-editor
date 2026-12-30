"""Signing with certificates, confirming who signed, and timestamps. On Windows it uses the real certificate store and the real timestamp service."""
import os; ROOT = os.path.dirname(os.path.abspath(__file__)); os.makedirs('/tmp/w/ui', exist_ok=True)
exec(open(ROOT+'/t_ui.py').read())
import datetime,hashlib,subprocess,threading,http.server,zipfile,functools,fitz
from cryptography import x509; from cryptography.x509.oid import NameOID as NO, ExtendedKeyUsageOID as EK; from cryptography.hazmat.primitives import hashes,serialization as SER; from cryptography.hazmat.primitives.asymmetric import rsa,ec; from cryptography.hazmat.primitives.serialization import pkcs12,pkcs7
from pmpdf import sign,wincert
from pyhanko.sign.timestamps import DummyTimeStamper; from pyhanko_certvalidator.registry import SimpleCertificateStore; from pyhanko.keys import load_private_key_from_pemder_data
WIN=sys.platform=='win32'; now=datetime.datetime.now(datetime.timezone.utc); D=datetime.timedelta; O=os.path.abspath('/tmp/w/certs'); shutil.rmtree(O,ignore_errors=True); os.makedirs(O)
hits=[]; web=http.server.ThreadingHTTPServer(('127.0.0.1',0),type('Q',(http.server.SimpleHTTPRequestHandler,),{'log_message':lambda s,f,*a:hits.append(a[:2]),'__init__':lambda s,*a,**k:http.server.SimpleHTTPRequestHandler.__init__(s,*a,directory=O,**k)})); threading.Thread(target=web.serve_forever,daemon=True).start(); URL=f'http://127.0.0.1:{web.server_port}/'
tag=os.urandom(3).hex(); nm=lambda t:x509.Name([x509.NameAttribute(NO.COMMON_NAME,f'{t} {tag}'),x509.NameAttribute(NO.ORGANIZATION_NAME,'Test Works')])
def issue(name,by=None,key=None,ca=False,eku=(),a=-30,b=300,crl=None):
    key=key or rsa.generate_private_key(public_exponent=65537,key_size=2048); pk=by[1] if by else key; q=x509.CertificateBuilder().subject_name(nm(name)).issuer_name(by[0].subject if by else nm(name)).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now+D(days=a)).not_valid_after(now+D(days=b)).add_extension(x509.BasicConstraints(ca,None),True).add_extension(x509.KeyUsage(not ca,not ca,False,False,False,ca,ca,False,False),True).add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),False).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(pk.public_key()),False)
    if eku: q=q.add_extension(x509.ExtendedKeyUsage(list(eku)),eku==(EK.TIME_STAMPING,))
    if crl: q=q.add_extension(x509.CRLDistributionPoints([x509.DistributionPoint([x509.UniformResourceIdentifier(URL+crl)],None,None,None)]),False)
    return q.sign(pk,hashes.SHA256()),key
der=lambda c:c[0].public_bytes(SER.Encoding.DER)
def crl(by,file,gone=()):
    q=x509.CertificateRevocationListBuilder().issuer_name(by[0].subject).last_update(now-D(days=2)).next_update(now+D(days=30)).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(by[1].public_key()),False).add_extension(x509.CRLNumber(1),False)
    for c in gone: q=q.add_revoked_certificate(x509.RevokedCertificateBuilder().serial_number(c[0].serial_number).revocation_date(now-D(days=1)).build())
    open(O+'/'+file,'wb').write(q.sign(by[1],hashes.SHA256()).public_bytes(SER.Encoding.DER))
def pfx(c,name,chain=()):
    f=f'{O}/{name}.pfx'; open(f,'wb').write(pkcs12.serialize_key_and_certificates(name.encode(),c[1],c[0],[x[0] for x in chain] or None,SER.PrivateFormat.PKCS12.encryption_builder().kdf_rounds(20000).key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC).hmac_hash(hashes.SHA1()).build(b'pw1234'))); return f
MAIL=(EK.EMAIL_PROTECTION,EK.CLIENT_AUTH)
root=issue('Test Root',ca=True,b=3000); mid=issue('Test Issuing',root,ca=True,b=2000,crl='root.crl'); hugh=issue('Pat Signer',mid,eku=MAIL,crl='mid.crl'); old=issue('Old Signer',mid,eku=MAIL,a=-400,b=-3,crl='mid.crl'); site=issue('www.example.test',mid,eku=(EK.SERVER_AUTH,),crl='mid.crl'); lost=issue('Revoked Signer',mid,eku=MAIL,crl='mid.crl'); tsa=issue('Test Time',root,eku=(EK.TIME_STAMPING,)); crl(root,'root.crl'); crl(mid,'mid.crl',[lost])
pdf=(lambda d:(d.new_page().insert_text((72,72),'Agreement'),d.tobytes())[-1])(fitz.open()); T=sign.Trust(O+'/home')
from asn1crypto import x509 as AX
clockAt=lambda dt=None:DummyTimeStamper(AX.Certificate.load(der(tsa)),load_private_key_from_pemder_data(tsa[1].private_bytes(SER.Encoding.DER,SER.PrivateFormat.PKCS8,SER.NoEncryption()),None),fixed_dt=dt)
def signed(c,clock=None,chain=(mid,),**k): return sign.sign(pdf,sign.load(pfx(c,'x',chain),'pw1234'),box=(50,60,250,120),clock=clock,**k)
def look(b,t=T): r=sign.check(b,t); return r[0]
A=signed(hugh); r=look(A); ok('intact, but nobody vouches yet',r['ok'] and not r['trusted'] and r['state']=='unsure' and ('not on this PC' in r['text'] or 'could not be found' in r['text']),r['text']); ok('it can be trusted from there',bool(r['fix']))
open(O+'/roots.p7b','wb').write(pkcs7.serialize_certificates([root[0],mid[0]],SER.Encoding.DER)); L=sign.read_certs(O+'/roots.p7b'); ok('p7b is read',set(L)=={der(root),der(mid)}); open(O+'/r.pem','wb').write(root[0].public_bytes(SER.Encoding.PEM)); zipfile.ZipFile(O+'/dod.zip','w').write(O+'/r.pem','in/root.cer') or None
z=zipfile.ZipFile(O+'/dod.zip','w'); z.write(O+'/roots.p7b','in/roots.p7b'); z.writestr('readme.txt','x'); z.close(); ok('a zip of them too',len(sign.read_certs(O+'/dod.zip'))==2); ok('pem is read',sign.read_certs(O+'/r.pem')==[der(root)]); open(O+'/no.cer','wb').write(b'nothing'); ok('nonsense is refused',sign.read_certs(O+'/no.cer')==[])
T.add(der(root)); T.add(der(mid),False); ok('kept apart',T.roots()==[der(root)] and T.between()==[der(mid)]); r=look(A); ok('confirmed by the authority that was added',r['state']=='good' and r['trusted'] and 'Test Root' in r['text'],r['text']); ok('time is only the PC\'s','signer\'s own PC' in r['text'] and not r['timed'])
r=look(signed(hugh,chain=())); ok('a missing step is filled in',r['state']=='good',r['text'])
B=signed(hugh,clockAt()); r=look(B); ok('timestamp is confirmed',r['timed'] and r['state']=='good' and 'time is confirmed by Test Works' in r['text'],r['text'])
other=issue('Other Root',ca=True); T2=sign.Trust(O+'/home2'); T2.add(der(other)); r=look(B,T2); ok('an unknown time authority does not count',not r['timed'] and not r['trusted'],r['text'])
past=now-D(days=10); r=look(signed(old)); ok('ran out, no proof of time',not r['trusted'] and 'ran out' in r['text'],r['text']); r=look(signed(old,clockAt(past))); ok('ran out, but signed in time',r['trusted'] and r['timed'] and abs((r['when']-past).total_seconds())<2,r['text'])
r=look(signed(site)); ok('a website\'s certificate is not a signer',not r['trusted'] and 'not made for signing' in r['text'],r['text'])
i=A.find(b'/MediaBox'); X=bytearray(A); X[i+1:i+9]=b'MediaBux'; r=look(bytes(X)); ok('altered shows as bad',r['state']=='bad' and not r['ok'],r['text'])
fake=issue('Test Root',ca=True,b=3000); fm=issue('Test Issuing',fake,ca=True); fs=issue('Pat Signer',fm,eku=MAIL); r=look(signed(fs,chain=(fm,fake))); ok('a copycat authority is not believed',not r['trusted'],r['text'])
sign.make_id(O+'/me.pfx','pw1234','Self Made'); s=sign.sign(pdf,sign.load(O+'/me.pfx','pw1234'),box=(50,60,250,120)); r=look(s); ok('a home made ID says so',r['state']=='unsure' and 'made by the signer' in r['text'] and r['fix']==r['chain'][0],r['text']); T.add(r['fix']); r=look(s); ok('unless you trust that person',r['state']=='good' and 'You trust this signer' in r['text'],r['text']); T.remove(r['chain'][0]); ok('and can take it back',look(s)['state']=='unsure')
two=sign.sign(A,sign.load(O+'/me.pfx','pw1234'),box=(300,60,500,120)); r=sign.check(two,T); ok('two signatures',len(r)==2 and r[0]['state']=='good' and 'added to' in r[0]['text'] and r[1]['state']=='unsure',[q['text'] for q in r])
try: sign.sign(pdf,sign.load(O+'/me.pfx','pw1234'),box=(50,60,250,120),clock=sign.timestamper('http://127.0.0.1:9/',2)); e=None
except Exception as x: e=x
ok('no timestamp service is noticed',e is not None and sign.no_time(e),repr(e))
if WIN:
    run=lambda *a:subprocess.run(a,capture_output=True,text=True)
    p384=issue('Curve Signer',mid,key=ec.generate_private_key(ec.SECP384R1()),eku=MAIL,crl='mid.crl'); csp=issue('Older Signer',mid,eku=MAIL,crl='mid.crl')
    said=[]
    for c,n,by in ((hugh,'pat','Microsoft Software Key Storage Provider'),(p384,'curve','Microsoft Software Key Storage Provider'),(csp,'csp','Microsoft Enhanced RSA and AES Cryptographic Provider')): q=run('certutil','-user','-p','pw1234','-csp',by,'-importpfx','My',pfx(c,n),'NoRoot'); said.append((n,q.returncode,q.stdout[-160:]))
    own={o['name'].replace(' '+tag,''):o for o in sign.windows_ids()}; ok('Windows certificates are listed',{'Pat Signer','Curve Signer','Older Signer'}<=set(own),(list(own),len(wincert.mine()),said))
    for n in [k for k in ('Pat Signer','Curve Signer','Older Signer') if k in own]:
        b=sign.sign(pdf,sign.windows_signer(own[n]['der']),box=(50,60,250,120)); r=look(b); ok('signs with Windows: '+n,r['ok'] and r['state']=='good' and tag in r['name'],r['text'])
    ok('and asked whether it was cancelled','could not be checked' not in r['text'],(r['text'],r.get('codes'),hits)); r=look(signed(lost)); ok('a cancelled ID shows as bad',r['state']=='bad' and 'was cancelled' in r['text'],(r['text'],r.get('codes'),hits))
    b=None
    for _ in range(3):
        try: b=sign.sign(pdf,sign.windows_signer(next(iter(own.values()))['der']),box=(50,60,250,120),clock=sign.timestamper()); break
        except Exception as x: print('try again',repr(x)); wait(3000)
    r=look(b) if b else {}; ok('the real timestamp service, confirmed by Windows',r.get('timed') and 'DigiCert' in r['text'],r.get('text')); empty=sign.Trust(O+'/none'); ok('Windows does not know our test authority',not look(A,empty)['trusted'])
    q=run('certutil','-f','-addstore','Root',O+'/r.pem'); r=look(A,empty); ok('an authority trusted in Windows counts',r['state']=='good' and 'could not be checked' not in r['text'],(r['text'],r.get('codes'),q.returncode)); ok('and a cancelled ID there',look(signed(lost),empty)['state']=='bad'); run('certutil','-delstore','Root',root[0].serial_number.to_bytes(20,'big').hex())
    gone=sign.windows_signer(der(issue('Missing',mid)))
    try: sign.sign(pdf,gone,box=(50,60,250,120)); e=None
    except sign.CardError as x: e=x
    ok('a card that is not there is explained',e is not None and 'card or token' in str(e),e)
# ---- in the window
open(O+'/a.pdf','wb').write(signed(hugh,chain=(mid,root))); w.open_path(O+'/a.pdf'); wait(150); w.run('checksign'); wait(50); ok('panel says unsure',w.doc.sigs[0]['state']=='unsure'); shot('sig1')
seen=[]; W.form=lambda p,t,f,ok='OK',text='',**k:(seen.append((t,f,ok,text)),{})[1]; W.sure=lambda *a:(seen.append(a[1:]),True)[1]; w.show_sig(w.glist.item(0)); ok('details offer to trust the authority',seen and seen[0][2].startswith('Trust Test '),seen and seen[0][2]); ok('with its fingerprint first',len(seen)==2 and re.search(r'([0-9A-F]{4} ){15}',seen[1][1]),seen[1:] ); ok('then it is good',w.doc.sigs[0]['state']=='good',w.doc.sigs[0]['text']); shot('sig2')
W.QFileDialog.getOpenFileName=staticmethod(lambda *a:(O+'/roots.p7b','')); told=[]; W.tell=lambda *a:told.append(a); shutil.rmtree(HOME+'/trusted',ignore_errors=True); w.add_authority(w); ok('authorities are added from a file',w.trust().roots()==[der(root)] and w.trust().between()==[der(mid)]); w.add_authority(w); ok('and not twice',len(told)==1)
B_=D_=__import__('pmpdf.dialogs',fromlist=['x']).Authorities(w,w.trust(),lambda p:None); B_.show(); wait(100); B_.grab().save('/tmp/s_auth.png'); B_.list.setCurrentRow(0); B_.drop(); ok('and removed',w.trust().roots()==[] and B_.list.count()==1); B_.close()
w.c_close(); open(O+'/plain.pdf','wb').write(pdf); w.open_path(O+'/plain.pdf'); wait(100); f1=pfx(hugh,'mine',(mid,)); w.cfg['ids']=[f1]; w.cfg['id']=f1; asked=[]; w.cfg['tsa']='http://127.0.0.1:9/'; w.ask_save=lambda *a:O+'/out.pdf'
def fm_(p,t,f,ok='OK',text='',check=None,**k): r={q[0]:(q[3] if len(q)>3 else None) for q in f}; 'p' in r and r.update(p='pw1234'); 'w' in r and r.update(w='Approved'); return None if check and check(r) else r
W.form=fm_; W.sure=lambda *a:(asked.append(a[1]),True)[1]; w.log=lambda e: None if sign.no_time(e) else log(e); w.run('certsign'); wait(100); ok('signing offers to go on without a timestamp',asked==['No timestamp'] and os.path.exists(O+'/out.pdf') and w.pdf.name=='out.pdf',asked); ok('and checks what it signed',w.doc.sigs and w.doc.sigs[0]['ok'] and w.doc.sigs[0]['reason']=='Approved')
if WIN: [run('certutil','-user','-delstore','My',c[0].serial_number.to_bytes(20,'big').hex()) for c in (hugh,p384,csp)]
errs[:]=[e for e in errs if not sign.no_time(e)]; print('errors',len(errs))
