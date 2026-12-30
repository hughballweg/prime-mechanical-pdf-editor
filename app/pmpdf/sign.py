"""Digital IDs and certificate signatures (pyHanko): signing, timestamps, and confirming who signed."""
import datetime, hashlib, io, logging, os, re, zipfile
from . import wincert
from .wincert import CardError

for n in ('pyhanko', 'pyhanko_certvalidator'): logging.getLogger(n).setLevel(logging.CRITICAL)


def make_id(path, password, name, org="", email=""):
    """Create a self-signed digital ID file (.pfx) good for ten years."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID as O
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072); at = [x509.NameAttribute(O.COMMON_NAME, name)]+([x509.NameAttribute(O.ORGANIZATION_NAME, org)] if org else [])+([x509.NameAttribute(O.EMAIL_ADDRESS, email)] if email else []); sub = x509.Name(at); now = datetime.datetime.now(datetime.timezone.utc)
    cert = x509.CertificateBuilder().subject_name(sub).issuer_name(sub).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(days=1)).not_valid_after(now+datetime.timedelta(days=3650)).add_extension(x509.KeyUsage(True, True, False, False, False, False, False, False, False), critical=True).add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True).sign(key, hashes.SHA256())
    data = pkcs12.serialize_key_and_certificates(name.encode(), key, cert, None, serialization.BestAvailableEncryption(password.encode()))
    with open(path, "wb") as f: f.write(data)


def load(path, password):
    from pyhanko.sign import signers
    s = signers.SimpleSigner.load_pkcs12(path, passphrase=password.encode())
    if s is None: raise ValueError("That password does not open this digital ID.")
    return s


TSA = "http://timestamp.digicert.com"
UTC = datetime.timezone.utc


def cert(der): from asn1crypto import x509; return x509.Certificate.load(der)
def who(c):
    n = c.subject.native; v = n.get("common_name") or n.get("organizational_unit_name") or n.get("organization_name") or "Unknown"; return v if isinstance(v, str) else v[-1]
def company(c): v = c.subject.native.get("organization_name", ""); return v if isinstance(v, str) else v[0]
def selfmade(c): return c.subject.dump() == c.issuer.dump()
def dates(c): v = c["tbs_certificate"]["validity"]; return v["not_before"].native, v["not_after"].native
def uses(c): return {u.dotted for u in c.extended_key_usage_value} if c.extended_key_usage_value is not None else set()
DOCS = ("1.3.6.1.5.5.7.3.4", "1.3.6.1.4.1.311.10.3.12", "1.2.840.113583.1.1.5", "1.3.6.1.5.5.7.3.36", "1.3.6.1.4.1.311.20.2.2", "1.3.6.1.5.5.7.3.2")  # mail, documents (three kinds), smart card sign-in, a person's sign-in
def for_people(c):
    """False for a certificate made for something else, such as a website."""
    k = c.key_usage_value
    if k is not None and not k.native & {"digital_signature", "non_repudiation"}: return False
    u = uses(c); return not u or "2.5.29.37.0" in u or bool(u & set(DOCS[:5])) or DOCS[5] in u and "1.3.6.1.5.5.7.3.1" not in u


def windows_ids(now=None):
    """Certificates on a card, a token or this PC that can sign today: [{"key", "name", "by", "card", "until", "der"}], best first"""
    out = []; now = now or datetime.datetime.now(UTC)
    for m in wincert.mine():
        try:
            c = cert(m["der"]); a, b = dates(c)
            if not a <= now <= b or not for_people(c) or c.public_key.algorithm not in ("rsa", "ec") or who_issued(c).startswith("MS-Organization"): continue
            k = c.key_usage_value; out.append({"key": "win:"+hashlib.sha256(m["der"]).hexdigest(), "name": who(c), "by": "made by the signer" if selfmade(c) else who_issued(c), "card": m["card"], "until": b, "der": m["der"], "rank": (not m["card"], selfmade(c), not (k is not None and "non_repudiation" in k.native), who(c))})
        except Exception: continue
    return sorted(out, key=lambda o: o["rank"])
def who_issued(c): n = c.issuer.native; v = n.get("common_name") or n.get("organizational_unit_name") or n.get("organization_name") or "Unknown"; return v if isinstance(v, str) else v[-1]


def windows_signer(der, hwnd=0):
    """Signs with a key that stays on the card or in Windows."""
    from asn1crypto import algos
    from pyhanko.sign.signers import Signer
    from pyhanko_certvalidator.registry import SimpleCertificateStore
    c = cert(der); reg = SimpleCertificateStore(); reg.register(c)
    try: [reg.register(cert(d)) for d, _ in wincert.chain(der, revoked=False)[0][1:]]  # so other people's programs can follow it up to its authority
    except OSError: pass
    ec = c.public_key.algorithm == "ec"; size = (c.public_key.bit_size+7)//8
    class Card(Signer):
        async def async_sign_raw(self, data, digest_algorithm, dry_run=False):  # no thread: Windows' PIN window belongs to ours
            if dry_run: return bytes(size*2+16 if ec else size)
            h = wincert.sign_hash(der, hashlib.new(digest_algorithm, data).digest(), digest_algorithm, ec, hwnd)
            if not ec: return h
            n = len(h)//2; return algos.DSASignature({"r": int.from_bytes(h[:n], "big"), "s": int.from_bytes(h[n:], "big")}).dump()
    return Card(signing_cert=c, cert_registry=reg)


def timestamper(url=TSA, timeout=10):
    """Asks an outside time authority to vouch for the moment of signing. Only a fingerprint of the signature is sent, never the file."""
    import http.client, urllib.request
    from asn1crypto import tsp
    from pyhanko.sign.timestamps import TimeStamper
    from pyhanko.sign.timestamps.common_utils import TimestampRequestError
    class Web(TimeStamper):
        async def async_request_tsa_response(self, req):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, req.dump(), {"Content-Type": "application/timestamp-query", "Accept": "application/timestamp-reply"}), timeout=timeout) as r: b = r.read(1 << 20)
                t = tsp.TimeStampResp.load(b); t.native; return t
            except (OSError, ValueError, http.client.HTTPException) as e: raise TimestampRequestError("no answer") from e
    return Web()


def no_time(e): from pyhanko.sign.timestamps.common_utils import TimestampRequestError; return isinstance(e, TimestampRequestError)


def signer_name(s): return who(s.signing_cert)


def sign(data, signer, field=None, page=0, box=None, reason="", location="", certify=False, pdf_password=None, clock=None):
    """data -> signed bytes. clock: a timestamper(). box is a PDF-space rectangle for a new visible signature."""
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.pdf_utils.text import TextBoxStyle
    from pyhanko.pdf_utils.layout import SimpleBoxLayoutRule, AxisAlignment, Margins, InnerScaling
    from pyhanko.sign import fields, signers
    from pyhanko.sign.fields import MDPPerm, SigFieldSpec
    from pyhanko.stamp import TextStampStyle
    w = IncrementalPdfFileWriter(io.BytesIO(data), strict=False)
    if pdf_password: w.encrypt(pdf_password)
    name = field
    if not name:
        have = {f[0] for f in fields.enumerate_sig_fields(w)}; i = 1
        while f"Signature {i}" in have: i += 1
        name = f"Signature {i}"; fields.append_signature_field(w, SigFieldSpec(name, on_page=page, box=tuple(int(v) for v in box) if box else None))
    meta = signers.PdfSignatureMetadata(field_name=name, md_algorithm="sha384" if signer.signing_cert.public_key.algorithm == "ec" and signer.signing_cert.public_key.bit_size == 384 else "sha256", reason=reason or None, location=location or None, name=signer_name(signer), certify=certify, docmdp_permissions=MDPPerm.FILL_FORMS)
    st = TextStampStyle(stamp_text="Digitally signed by\n%(signer)s\n%(ts)s"+("\nReason: "+reason if reason else ""), timestamp_format="%m/%d/%Y %I:%M %p", border_width=1, background=None, text_box_style=TextBoxStyle(font_size=10, border_width=0), inner_content_layout=SimpleBoxLayoutRule(AxisAlignment.ALIGN_MIN, AxisAlignment.ALIGN_MID, Margins(4, 4, 3, 3), InnerScaling.SHRINK_TO_FIT))
    out = signers.PdfSigner(meta, signer=signer, stamp_style=st, timestamper=clock).sign_pdf(w); return out.getvalue()


# ------------------------------------------------------------ who signed
def read_certs(path):
    """The certificates in a .cer, .crt, .pem, .der, .p7b or .p7c file, or in a .zip of them -> [der]"""
    from asn1crypto import cms, pem
    out = []
    def one(b):
        parts = [x[2] for x in pem.unarmor(b, multiple=True)] if pem.detect(b) else [b]
        for d in parts:
            try: c = cert(d); c.native; out.append(c.dump()); continue
            except (ValueError, TypeError): pass
            try: out.extend(c.chosen.dump() for c in cms.ContentInfo.load(d)["content"]["certificates"] if c.name == "certificate")
            except (ValueError, TypeError, KeyError): pass
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist()[:500]:
                if i.file_size < 4 << 20 and re.search(r"\.(cer|crt|pem|der|p7b|p7c)$", i.filename, re.I): one(z.read(i))
    else:
        with open(path, "rb") as f: one(f.read(4 << 20))
    return list(dict.fromkeys(out))


class Trust:
    """The authorities and signers this person added, kept as files. On Windows, the authorities Windows trusts count too."""
    def __init__(self, home): self.dir, self.mid = os.path.join(home, "trusted"), os.path.join(home, "trusted", "between")
    def _all(self, d):
        try: names = sorted(f for f in os.listdir(d) if f.endswith(".cer"))
        except OSError: return []
        out = []
        for f in names:
            with open(os.path.join(d, f), "rb") as h: out.append(h.read())
        return out
    def roots(self): return self._all(self.dir)
    def between(self): return self._all(self.mid)
    def add(self, der, root=True):
        d = self.dir if root else self.mid; os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, hashlib.sha256(der).hexdigest()+".cer"), "wb") as f: f.write(der)
    def remove(self, der): os.unlink(os.path.join(self.dir, hashlib.sha256(der).hexdigest()+".cer"))


def judge(der, others, when, trust, usages):
    """Is this certificate vouched for? -> {"ok", "root", "why", "gone" (cancelled), "asked" (could be checked for that), "chain"}"""
    c = cert(der); roots = trust.roots() if trust else []; others = list(others)+roots+(trust.between() if trust else []); r = {"ok": False, "root": None, "why": "", "gone": False, "asked": True, "chain": [der], "fix": None}; a, b = dates(c); t = when or datetime.datetime.now(UTC)
    if wincert.WIN:
        L, err = wincert.chain(der, others, when, usages)
        if roots and err & 0x10020:  # not an authority Windows knows: ask again with the ones the person added
            try:
                L2, e2 = wincert.chain(der, others, when, usages, only=roots)
                if not e2 & 0x10020: L, err = L2, e2
            except OSError: pass
        at = None if not err & 0x10020 else next((i for i, (d, _) in enumerate(L) if d in roots), None); r["chain"] = [d for d, _ in L]
        if at is not None:  # added here by the person: nothing above it matters
            err = 0
            for _, e in L[:at+1]: err |= e
            err &= ~(0x20 | 0x10000); L = L[:at+1]
        r["codes"] = [hex(e) for _, e in L]; r["gone"] = bool(err & 0x4000004); r["asked"] = not err & 0x1000040; bad = err & ~0x1000040; r["root"] = L[-1][0]
    else:
        chain = [der]; pool = {cert(d).subject.dump(): d for d in others}
        while not selfmade(cert(chain[-1])) and chain[-1] not in roots and len(chain) < 9 and (d := pool.get(cert(chain[-1]).issuer.dump())): chain.append(d)
        r["chain"], r["root"], r["asked"] = chain, chain[-1], False; bad = path_ok(der, others, roots, t)
    if r["gone"]: r["why"] = "the ID was cancelled by the authority that issued it"
    elif not a <= t <= b: r["why"] = f"the ID {'ran out on' if t > b else 'was not good until'} {(b if t > b else a):%m/%d/%Y}"+("" if when else ", and nothing proves it was used before that" if t > b else "")
    elif usages is not TIME and not for_people(c): r["why"] = "the ID was not made for signing documents"
    elif not bad: r["ok"] = True
    elif bad & 0x20: r["fix"] = r["root"]; r["why"] = "the ID was made by the signer, not by an authority" if selfmade(c) else f"{who(cert(r['root']))} is not on this PC's list of trusted authorities"
    elif bad & 0x10000: r["fix"] = der; r["why"] = f"the certificate of {who_issued(cert(r['chain'][-1]))}, which issued the ID, could not be found"
    elif bad & 0x10: r["why"] = "the ID was not made for signing documents"
    elif bad & 1: r["why"] = "the certificate of an authority above it has run out"
    else: r["why"] = "its certificates do not check out"
    return r


def path_ok(der, others, roots, t):
    """0 when a path to one of the roots holds, for PCs without Windows' own check"""
    import asyncio
    from pyhanko_certvalidator import CertificateValidator, ValidationContext
    top = cert(der)
    try: asyncio.run(CertificateValidator(top, [cert(d) for d in others], ValidationContext(trust_roots=[cert(d) for d in roots], moment=t, allow_fetching=False)).async_validate_usage(set())); return 0
    except Exception:
        pool = {cert(d).subject.dump(): d for d in others}; c, n = top, 0
        while not selfmade(c) and n < 9:
            d = pool.get(c.issuer.dump())
            if not d: return 0x10000
            c, n = cert(d), n+1
        return 0x20 if c.dump() not in roots else 0x100


TIME = ("1.3.6.1.5.5.7.3.8",)


def check(data, trust=None, pdf_password=None):
    """-> [{name, field, ok (not altered), trusted, state (good, unsure or bad), whole, when, timed, reason, text, chain, root, more}]"""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.diff_analysis import ModificationLevel as ML
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko.sign.validation.generic_cms import extract_certs_for_validation, extract_tst_data_iter
    from pyhanko.sign.validation.status import SignatureCoverageLevel as L
    from pyhanko_certvalidator import ValidationContext
    r = PdfFileReader(io.BytesIO(data), strict=False)
    if pdf_password: r.decrypt(pdf_password)
    out = []
    for s in r.embedded_signatures:
        d = {"field": s.field_name, "name": "Unknown", "when": s.self_reported_timestamp, "timed": False, "reason": str(s.sig_object.get("/Reason", "") or ""), "trusted": False, "whole": False, "state": "bad", "chain": [], "root": None, "fix": None, "more": []}
        try:
            c = s.signer_cert; d["name"] = who(c); none = lambda: ValidationContext(trust_roots=[], allow_fetching=False); st = validate_pdf_signature(s, none(), none()); d["ok"] = bool(st.intact and st.valid); d["whole"] = st.coverage in (L.ENTIRE_FILE, L.ENTIRE_REVISION); later = st.coverage != L.ENTIRE_FILE; ts = st.timestamp_validity; when = None; clock = ""
            if ts is not None:
                if ts.intact and ts.valid:
                    tok = next(extract_tst_data_iter(s.signer_info, signed=False), None); more = [x.dump() for x in extract_certs_for_validation(tok).other_certs] if tok is not None else []; q = judge(ts.signing_cert.dump(), more, ts.timestamp, trust, TIME)
                    if q["ok"]: when = d["when"] = ts.timestamp; d["timed"] = True; clock = f"The time is confirmed by {company(ts.signing_cert) or who(ts.signing_cert)}."
                    else: clock = f"It has a timestamp, but its time authority could not be confirmed: {q['why']}."
                else: clock = "Its timestamp is damaged."
            else: clock = "The time comes from the signer's own PC."
            j = judge(c.dump(), [x.dump() for x in s.other_embedded_certs], when, trust, DOCS); d["trusted"] = j["ok"]; d["chain"], d["root"], d["fix"] = j["chain"], j["root"], j["fix"]; d["codes"] = j.get("codes"); changed = later and st.modification_level is not None and st.modification_level > ML.ANNOTATIONS
            d["state"] = "bad" if not d["ok"] or j["gone"] else "good" if j["ok"] and not changed and d["whole"] else "unsure"
            whole = "The document has been changed or damaged since it was signed." if not d["ok"] else "This signature does not cover the whole document." if not d["whole"] else "Not changed since it was signed." if not later else "The signed version is intact, but the file was changed after this signature." if changed else "The signed version is intact. The file was added to after this signature."
            person = (f"Signer confirmed by {who(cert(j['root']))}." if j["root"] != c.dump() else "You trust this signer.") if j["ok"] else f"Signer not confirmed: {j['why']}."
            if j["ok"] and not j["asked"] and j["root"] != c.dump(): person += " It could not be checked whether the ID was cancelled."
            if not d["ok"]: d["trusted"] = d["timed"] = False; d["fix"] = None
            d["text"] = " ".join((whole, person, clock)) if d["ok"] else whole; a, b = dates(c); d["more"] = [("Company", company(c)), ("Issued by", who_issued(c)), ("Good from", f"{a:%m/%d/%Y} to {b:%m/%d/%Y}"), ("Confirmed by", " > ".join(who(cert(x)) for x in j["chain"][1:]) or "Nobody else"), ("Fingerprint (SHA-256)", spell(c.dump()))]
        except Exception as e: d.update(ok=False, trusted=False, whole=False, state="bad", text=f"This signature could not be checked ({type(e).__name__}).")
        out.append(d)
    return out
def spell(der): h = hashlib.sha256(der).hexdigest().upper(); return " ".join(h[i:i+4] for i in range(0, 64, 4))
