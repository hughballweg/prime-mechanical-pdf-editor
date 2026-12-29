"""Digital IDs and certificate signatures (pyHanko)."""
import datetime, io, logging, os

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


def signer_name(s): return s.signing_cert.subject.native.get("common_name", "Unknown")


def sign(data, signer, field=None, page=0, box=None, reason="", location="", certify=False, pdf_password=None):
    """data -> signed bytes. box is a PDF-space rectangle for a new visible signature."""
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
    meta = signers.PdfSignatureMetadata(field_name=name, md_algorithm="sha256", reason=reason or None, location=location or None, name=signer_name(signer), certify=certify, docmdp_permissions=MDPPerm.FILL_FORMS)
    st = TextStampStyle(stamp_text="Digitally signed by\n%(signer)s\n%(ts)s"+("\nReason: "+reason if reason else ""), timestamp_format="%m/%d/%Y %I:%M %p", border_width=1, background=None, text_box_style=TextBoxStyle(font_size=10, border_width=0), inner_content_layout=SimpleBoxLayoutRule(AxisAlignment.ALIGN_MIN, AxisAlignment.ALIGN_MID, Margins(4, 4, 3, 3), InnerScaling.SHRINK_TO_FIT))
    out = signers.PdfSigner(meta, signer=signer, stamp_style=st).sign_pdf(w); return out.getvalue()


def check(data, trusted=(), pdf_password=None):
    """-> [{name, field, ok, trusted, whole, when, reason, text}]"""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko.sign.validation.status import SignatureCoverageLevel as L
    from pyhanko_certvalidator import ValidationContext
    from pyhanko.keys import load_cert_from_pemder
    r = PdfFileReader(io.BytesIO(data), strict=False)
    if pdf_password: r.decrypt(pdf_password)
    roots = [load_cert_from_pemder(p) for p in trusted if os.path.exists(p)]; out = []
    for s in r.embedded_signatures:
        d = {"field": s.field_name, "name": "Unknown", "when": s.self_reported_timestamp, "reason": str(s.sig_object.get("/Reason", "") or "")}
        try:
            d["name"] = s.signer_cert.subject.native.get("common_name", "Unknown"); st = validate_pdf_signature(s, ValidationContext(trust_roots=roots, allow_fetching=False)); d["ok"] = st.intact and st.valid; d["trusted"] = st.trusted; d["whole"] = st.coverage == L.ENTIRE_FILE or st.coverage == L.ENTIRE_REVISION; later = st.coverage != L.ENTIRE_FILE
            d["text"] = "The document has been changed or damaged since it was signed." if not d["ok"] else ("Not changed since it was signed." if not later else "The signed version is intact. The file was added to after this signature.")+(" The signer's identity is trusted on this PC." if st.trusted else " The signer's identity has not been confirmed by a certificate authority.")
        except Exception as e: d.update(ok=False, trusted=False, whole=False, text=f"This signature could not be checked ({type(e).__name__}).")
        out.append(d)
    return out
