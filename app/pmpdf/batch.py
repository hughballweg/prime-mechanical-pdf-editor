"""The same work done on many files: read scans, stamp, add headers, combine. The files themselves are never changed; the results go in a new place."""
import os, re
import fitz
from . import forms, geom as G
from .engine import Locked, Pdf, write_file

PICS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif"); KINDS = (".pdf",)+PICS


def natural(s): return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def collect(folder, inside=True, skip=()):
    """Every PDF and picture in a folder, M2 before M10."""
    out = []; skip = {os.path.normcase(os.path.abspath(s)) for s in skip if s}
    for d, ds, fs in os.walk(folder):
        ds[:] = sorted((x for x in ds if inside and not x.startswith(".") and os.path.normcase(os.path.abspath(os.path.join(d, x))) not in skip), key=natural); out += [os.path.join(d, f) for f in sorted(fs, key=natural) if f.lower().endswith(KINDS) and not f.startswith((".", "~"))]
    return out


def load(f, real=None):
    """real: the same file with changes that are only on screen."""
    name = os.path.splitext(os.path.basename(f))[0]+".pdf"
    if f.lower().endswith(".pdf"): return Pdf(path=real or f, name=name)
    with fitz.open(f) as d: return Pdf(data=fitz.open("pdf", d.convert_to_pdf()).tobytes(garbage=3, deflate=True), name=name)


def stamp_box(w, h, text, at):
    k = min(3, max(1, min(w, h)/612)); sw, sh = min(max(130, G.text_w(text, 25, "sansB")+34), 300)*k*.9, 46*k*.9; m = 24*k
    if at == "c": return [(w-sw)/2, (h-sh)/2, sw, sh]
    return [m if at[1] == "l" else w-m-sw, m if at[0] == "t" else h-m-sh, sw, sh]


def dress(p, job, first=0, total=None):
    """Stamp and header, as chosen. first: pages that come before this file, when they are combined."""
    s, h = job.get("stamp"), job.get("header")
    if s:
        L = range(len(p)) if s["pages"] == "all" else [0]
        with p.change("Stamp"):
            for n in L: p.add_mark(n, {"type": "stamp", "box": stamp_box(*p.size(n), s["text"], s["at"]), "text": s["text"], "color": s["color"], "sub": s.get("sub", ""), "op": 1, "author": job.get("author", "")})
    if h: p.header({**h, "first": first, "total": total})


def free(path):
    a, e = os.path.splitext(path); i = 2
    while os.path.exists(path): path = f"{a} ({i}){e}"; i += 1
    return path


def run(job, tell, read):
    """job: files, root, out, ocr, stamp, header, combine (a file name), lang. read(page, lang) is the OCR."""
    out, counts, res = job["out"], [], []; work = bool(job.get("ocr") or job.get("stamp") or job.get("header")); whole, toc = fitz.open() if job.get("combine") else None, []
    for f in job["files"]:
        why = ""; n = 0
        try:
            p = load(f, job.get("as", {}).get(f)); n = len(p)
            if p.signed() and work: why = "It is signed, and a change would break the signature."; n = 0
            del p
        except Locked: why = "It needs a password."
        except Exception: why = "It could not be opened."
        counts.append(n); res.append({"file": f, "ok": False, "note": why})
    N = sum(counts); done = 0; tell(0, max(1, N))
    for f, n, r in zip(job["files"], counts, res):
        if r["note"]: continue
        try:
            p = load(f, job.get("as", {}).get(f)); words = 0
            if job.get("ocr"):
                got = {}
                for i in range(n):
                    if len(p.doc[i].get_text().split()) <= 5 and (p.doc[i].get_images() or p.doc[i].get_drawings()):
                        o = read(p.doc[i], job.get("lang", "eng"))
                        if o["words"]: got[i] = o; words += len(o["words"])
                    tell(done+i, N)
                if got: p.add_ocr(got)
                r["note"] = f"Read {words} words on {len(got)} page{'s' if len(got) != 1 else ''}." if got else "It had nothing to read, or was searchable already."
            dress(p, job, done if whole is not None else 0, N if whole is not None else None)
            if whole is not None:
                s = fitz.open(stream=p.doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE), filetype="pdf"); at = len(whole); toc.append([1, os.path.splitext(os.path.basename(f))[0], at+1]); toc += [[x[0]+1, x[1], x[2]+at] for x in s.get_toc() if x[2] > 0]; forms.join(whole, s)
            else:
                rel = os.path.relpath(f, job["root"]) if job.get("root") else os.path.basename(f)
                if rel.startswith(".."): rel = os.path.basename(f)
                t = free(os.path.join(out, os.path.splitext(rel)[0]+".pdf")); os.makedirs(os.path.dirname(t), exist_ok=True); write_file(t, p.data()); r["out"] = t
            r["ok"] = True
        except Exception as e: r["note"] = "It did not work: "+(str(e) or type(e).__name__)[:120]
        done += n; tell(done, N)
    made = None
    if whole is not None and len(whole):
        whole.set_toc(toc); os.makedirs(out, exist_ok=True); made = free(os.path.join(out, job["combine"])); write_file(made, Pdf(data=whole.tobytes(garbage=3, deflate=True), name=job["combine"]).data())
    return {"files": res, "made": made}
