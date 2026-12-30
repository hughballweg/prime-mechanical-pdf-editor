"""Windows' own certificates: those on a smart card or USB token (Windows lists them while plugged in) and those installed on the PC.
The private key never leaves the card or Windows. Windows itself asks for the PIN."""
import ctypes, datetime, hashlib, sys
from ctypes import POINTER, byref, c_char_p, c_int, c_void_p, c_wchar_p

WIN = sys.platform == "win32"


class CardError(Exception):
    """The card, token or Windows could not sign. The text is for the person."""


SAY = {0x8010006E: "cancel", 0x80090036: "cancel", 0x800704C7: "cancel", 1223: "cancel",
       0x8010000C: "Put your card or token in, then try again.", 0x80100069: "Put your card or token in, then try again.", 0x80100017: "No card reader was found. Plug in your card reader or token, then try again.", 0x8010002E: "No card reader was found. Plug in your card reader or token, then try again.",
       0x8010006B: "That PIN is not right.", 0x8010006C: "The card is locked after too many wrong PINs. Whoever issued it can unlock it.",
       0x80090016: "The key for this certificate was not found. Put your card or token in, then try again.", 0x8009000D: "The key for this certificate was not found. Put your card or token in, then try again.", 0x80090010: "Windows did not allow this certificate's key to be used for signing.", 0x80090008: "This card's software can't make SHA-256 signatures. Ask its maker for a newer driver."}

if WIN:
    from ctypes import wintypes as W
    C, N, A = ctypes.WinDLL("crypt32", use_last_error=True), ctypes.WinDLL("ncrypt"), ctypes.WinDLL("advapi32", use_last_error=True)
    class Cert(ctypes.Structure): _fields_ = [("enc", W.DWORD), ("der", POINTER(ctypes.c_ubyte)), ("n", W.DWORD), ("info", c_void_p), ("store", c_void_p)]
    P = POINTER(Cert)
    class Prov(ctypes.Structure): _fields_ = [("container", c_wchar_p), ("name", c_wchar_p), ("type", W.DWORD), ("flags", W.DWORD), ("np", W.DWORD), ("p", c_void_p), ("spec", W.DWORD)]
    class Pad(ctypes.Structure): _fields_ = [("alg", c_wchar_p)]
    class Use(ctypes.Structure): _fields_ = [("n", W.DWORD), ("ids", POINTER(c_char_p))]
    class Match(ctypes.Structure): _fields_ = [("any", W.DWORD), ("use", Use)]
    class Para(ctypes.Structure): _fields_ = [("size", W.DWORD), ("use", Match), ("policy", Match), ("ms", W.DWORD), ("fresh", W.BOOL), ("freshs", W.DWORD), ("resync", c_void_p)]
    class Status(ctypes.Structure): _fields_ = [("err", W.DWORD), ("info", W.DWORD)]
    class Element(ctypes.Structure): _fields_ = [("size", W.DWORD), ("cert", P), ("st", Status)]
    class Simple(ctypes.Structure): _fields_ = [("size", W.DWORD), ("st", Status), ("n", W.DWORD), ("el", POINTER(POINTER(Element)))]
    class Chain(ctypes.Structure): _fields_ = [("size", W.DWORD), ("st", Status), ("n", W.DWORD), ("ch", POINTER(POINTER(Simple)))]
    class Engine(ctypes.Structure): _fields_ = [("size", W.DWORD), ("r", c_void_p), ("t", c_void_p), ("o", c_void_p), ("n", W.DWORD), ("more", c_void_p), ("flags", W.DWORD), ("ms", W.DWORD), ("keep", W.DWORD), ("cycle", W.DWORD), ("only", c_void_p), ("people", c_void_p), ("oflags", W.DWORD)]
    def sig(f, res, *args): f.restype, f.argtypes = res, args
    sig(C.CertOpenStore, c_void_p, c_void_p, W.DWORD, c_void_p, W.DWORD, c_void_p); sig(C.CertCloseStore, W.BOOL, c_void_p, W.DWORD); sig(C.CertEnumCertificatesInStore, P, c_void_p, P); sig(C.CertGetCertificateContextProperty, W.BOOL, P, W.DWORD, c_void_p, POINTER(W.DWORD))
    sig(C.CertAddEncodedCertificateToStore, W.BOOL, c_void_p, W.DWORD, c_char_p, W.DWORD, W.DWORD, c_void_p); sig(C.CertCreateCertificateContext, P, W.DWORD, c_char_p, W.DWORD); sig(C.CertFreeCertificateContext, W.BOOL, P); sig(C.CertDuplicateCertificateContext, P, P)
    sig(C.CertGetCertificateChain, W.BOOL, c_void_p, P, POINTER(W.FILETIME), c_void_p, POINTER(Para), W.DWORD, c_void_p, POINTER(POINTER(Chain))); sig(C.CertFreeCertificateChain, None, POINTER(Chain)); sig(C.CertCreateCertificateChainEngine, W.BOOL, POINTER(Engine), POINTER(c_void_p)); sig(C.CertFreeCertificateChainEngine, None, c_void_p)
    sig(C.CryptAcquireCertificatePrivateKey, W.BOOL, P, W.DWORD, c_void_p, POINTER(c_void_p), POINTER(W.DWORD), POINTER(W.BOOL))
    sig(N.NCryptSignHash, ctypes.c_uint32, c_void_p, c_void_p, c_char_p, W.DWORD, c_void_p, W.DWORD, POINTER(W.DWORD), W.DWORD); sig(N.NCryptFreeObject, ctypes.c_uint32, c_void_p)
    sig(A.CryptCreateHash, W.BOOL, c_void_p, W.DWORD, c_void_p, W.DWORD, POINTER(c_void_p)); sig(A.CryptSetHashParam, W.BOOL, c_void_p, W.DWORD, c_char_p, W.DWORD); sig(A.CryptSignHashW, W.BOOL, c_void_p, W.DWORD, c_wchar_p, W.DWORD, c_void_p, POINTER(W.DWORD)); sig(A.CryptDestroyHash, W.BOOL, c_void_p); sig(A.CryptReleaseContext, W.BOOL, c_void_p, W.DWORD)

    def raw(p): return ctypes.string_at(p.contents.der, p.contents.n)
    def fail(code):
        code &= 0xffffffff; t = SAY.get(code); raise CardError(t or f"Windows could not sign with this certificate (code {code:#010x}).")


def each():
    """(context, der) of every personal certificate. The context is only good inside the loop."""
    s = C.CertOpenStore(10, 0, None, 0x10000 | 0x8000 | 0x4000, ctypes.cast(ctypes.create_unicode_buffer("MY"), c_void_p))
    if not s: return
    p = None
    try:
        while p := C.CertEnumCertificatesInStore(s, p): yield p, raw(p)
    finally: C.CertCloseStore(s, 0)


def mine():
    """The certificates that can sign: [{"der", "card"}]"""
    out = []
    if not WIN: return out
    for p, der in each():
        n = W.DWORD()
        if not C.CertGetCertificateContextProperty(p, 2, None, byref(n)):
            if not C.CertGetCertificateContextProperty(p, 5, None, byref(W.DWORD())): continue  # no private key
            out.append({"der": der, "card": False}); continue
        b = ctypes.create_string_buffer(n.value); C.CertGetCertificateContextProperty(p, 2, b, byref(n)); q = ctypes.cast(b, POINTER(Prov)).contents; name = (q.name or "").lower(); out.append({"der": der, "card": any(k in name for k in ("smart card", "smartcard", "token", "yubi", "gemalto", "thales", "activ", "piv", "cac"))})
    return out


def sign_hash(der, digest, alg, ec, hwnd=0):
    """The signature of a digest: PKCS #1 for RSA, r and s side by side for elliptic curves."""
    for p, d in each():
        if d != der: continue
        h, spec, free, w = c_void_p(), W.DWORD(), W.BOOL(), c_void_p(hwnd or None); flags = 0x20000 | (0x80 if hwnd else 0)
        if not C.CryptAcquireCertificatePrivateKey(p, flags, byref(w) if hwnd else None, byref(h), byref(spec), byref(free)): fail(ctypes.get_last_error())
        try:
            n = W.DWORD(); b = ctypes.create_string_buffer(2048)
            if spec.value == 0xFFFFFFFF:
                pad = Pad(alg.upper()); r = N.NCryptSignHash(h, None if ec else byref(pad), digest, len(digest), b, len(b), byref(n), 0 if ec else 2)
                if r: fail(r)
                return b.raw[:n.value]
            x = c_void_p(); n.value = len(b)  # an older card driver
            if not A.CryptCreateHash(h, {"sha256": 0x800c, "sha384": 0x800d, "sha512": 0x800e}[alg], None, 0, byref(x)): fail(ctypes.get_last_error())
            try:
                if not A.CryptSetHashParam(x, 2, digest, 0) or not A.CryptSignHashW(x, spec, None, 0, b, byref(n)): fail(ctypes.get_last_error())
            finally: A.CryptDestroyHash(x)
            return b.raw[:n.value][::-1]
        finally:
            if free.value: N.NCryptFreeObject(h) if spec.value == 0xFFFFFFFF else A.CryptReleaseContext(h, 0)
    raise CardError("This certificate is no longer here. Put your card or token in, then try again.")


def chain(der, others=(), when=None, usages=(), revoked=True, ms=8000, only=()):
    """Follow a certificate up to its authority, as Windows does. -> ([(der, errors)], errors of the whole chain). It may ask the authority over the internet whether the certificate was cancelled.
    only: trust these authorities instead of the ones Windows trusts."""
    s = C.CertOpenStore(c_void_p(2), 0, None, 0, None); p = C.CertCreateCertificateContext(1, der, len(der)); got = POINTER(Chain)(); eng, top = c_void_p(), None
    try:
        if only:
            top = C.CertOpenStore(c_void_p(2), 0, None, 0, None); [C.CertAddEncodedCertificateToStore(top, 1, o, len(o), 2, None) for o in only]; cfg = Engine(); cfg.size = ctypes.sizeof(Engine); cfg.only = top; cfg.ms = ms; cfg.oflags = 1
            if not C.CertCreateCertificateChainEngine(byref(cfg), byref(eng)): raise OSError(ctypes.get_last_error(), "CertCreateCertificateChainEngine")
        for o in others: C.CertAddEncodedCertificateToStore(s, 1, o, len(o), 2, None)
        para = Para(); para.size = ctypes.sizeof(Para); para.ms = ms
        if usages: ids = (c_char_p*len(usages))(*[u.encode() for u in usages]); para.use.any = 1; para.use.use = Use(len(usages), ids)
        ft = None
        if when: v = int((when-datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)).total_seconds())*10**7; ft = W.FILETIME(v & 0xffffffff, v >> 32)
        if not p or not C.CertGetCertificateChain(eng, p, byref(ft) if ft else None, s, byref(para), 0x48000000 if revoked else 0, None, byref(got)): raise OSError(ctypes.get_last_error(), "CertGetCertificateChain")
        c = got.contents; q = c.ch[0].contents; return [(raw(q.el[i].contents.cert), q.el[i].contents.st.err) for i in range(q.n)], c.st.err
    finally:
        if got: C.CertFreeCertificateChain(got)
        if p: C.CertFreeCertificateContext(p)
        if eng: C.CertFreeCertificateChainEngine(eng)
        if top: C.CertCloseStore(top, 0)
        C.CertCloseStore(s, 0)
