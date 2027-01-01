"""Slow jobs, run as a separate process so the window stays responsive.
usage: python -m pmpdf.worker job.json   (prints "P done total" while it works)"""
import io, json, os, re, sys
import fitz
from . import geom as G
from .engine import Pdf
from .scan import clear_rules

fitz.TOOLS.mupdf_display_errors(False)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESS = os.path.join(HERE, "tessdata")


def tell(i, n): print(f"P {i} {n}", flush=True)


def _read(page, dpi, turn, lang):
    r = page.rect*fitz.Matrix(turn); pm = page.get_pixmap(matrix=fitz.Matrix(dpi/72, dpi/72)*fitz.Matrix(turn), colorspace=fitz.csRGB, annots=False); clear_rules(pm, dpi); pm.set_dpi(dpi, dpi); q = fitz.open("pdf", pm.pdfocr_tobytes(compress=False, language=lang, tessdata=TESS))[0]; sx, sy = r.width/q.rect.width, r.height/q.rect.height
    return [[w[0]*sx, w[1]*sy, w[2]*sx, w[3]*sy, w[4]] for w in q.get_text("words") if w[4].strip()]


def _sense(W): return sum(bool(re.fullmatch(r"[A-Za-z][A-Za-z']{3,}[.,:;]?|\d{3,}", w[4])) for w in W)


def ocr_page(page, lang="eng", dpi=300):
    """-> {"turn": degrees clockwise that make the page upright, "words": [[x0, y0, x1, y1, word]] on the upright page}"""
    r = page.rect; dpi = max(100, min(dpi, int(9000/max(r.width, r.height)*72))); W = _read(page, dpi, 0, lang); turn = 0
    if len(W) > 8 and _sense(W) < len(W)*.4:
        tries = {t: _read(page, min(dpi, 170), t, lang) for t in (90, 270, 180)}; t = max(tries, key=lambda k: _sense(tries[k]))
        if _sense(tries[t]) > max(4, _sense(W)*1.6): turn, W = t, _read(page, dpi, t, lang)
    return {"turn": turn, "words": W}


def ocr(job):
    d = fitz.open(job["file"]); out = {}; P = job["pages"]
    for i, n in enumerate(P):
        page = d[n]; tell(i, len(P))
        if job.get("skip", True) and len(page.get_text().split()) > 5: continue
        out[n] = ocr_page(page, job.get("lang", "eng"))
    json.dump(out, open(job["out"], "w")); tell(len(P), len(P))


def ready(job):
    """The file with its scanned pages made readable first."""
    p = Pdf(path=job["file"]); todo = [n for n in job["pages"] if not p.doc[n].get_text().strip() and p.doc[n].get_images()]
    if todo: p.add_ocr({n: ocr_page(p.doc[n]) for n in todo})
    return p


def hexcol(c): return "%06X" % (c & 0xffffff)


def page_blocks(page):
    """Text, tables and pictures of a page from top to bottom, with columns read in order."""
    tabs = []
    try: tabs = [t for t in page.find_tables().tables if t.row_count > 1 and t.col_count > 1]
    except Exception: pass
    d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_IMAGES | fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_DEHYPHENATE); out = [("table", fitz.Rect(t.bbox), t) for t in tabs]
    for b in d["blocks"]:
        r = fitz.Rect(b["bbox"]); mid = (r.tl+r.br)/2
        if any(t[1].contains(mid) for t in out if t[0] == "table"): continue
        if b["type"] == 1:
            if r.width > 8 and r.height > 8: out.append(("image", r, b))
        else:
            lines = [l for l in b["lines"] if "".join(s["text"] for s in l["spans"]).strip()]
            if lines: out.append(("text", r, lines))
    W = page.rect.width; left = [o for o in out if o[1].x1 < W*.54]; right = [o for o in out if o[1].x0 > W*.46]; wide = [o for o in out if o not in left and o not in right]
    if len(left) > 1 and len(right) > 1 and not wide: return sorted(left, key=lambda o: o[1].y0)+sorted(right, key=lambda o: o[1].y0)
    return sorted(out, key=lambda o: (round(o[1].y0/4), o[1].x0))


def font_name(s): n = re.sub(r"^[A-Z]{6}\+", "", s); return {"Helvetica": "Arial", "Times": "Times New Roman", "Courier": "Courier New", "TimesNewRomanPSMT": "Times New Roman", "ArialMT": "Arial"}.get(re.split(r"[-,]", n)[0], re.sub(r"(PS)?MT$", "", re.split(r"[-,]", n)[0])) or "Arial"


def to_word(job):
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor
    p = ready(job); doc = Document(); st = doc.styles["Normal"].paragraph_format; st.space_after = Pt(0); st.space_before = Pt(0); P = job["pages"]
    xml = lambda s: re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd]", "", s)
    def runs(par, lines, one):
        for i, l in enumerate(lines):
            if i and not one: par.add_run().add_break()
            for s in l["spans"]:
                r = par.add_run(xml(s["text"])+(" " if one and i < len(lines)-1 and s is l["spans"][-1] and not s["text"].endswith(" ") else "")); r.font.size = Pt(max(1, round(s["size"]*2)/2)); r.font.name = font_name(s["font"]); r.bold = bool(s["flags"] & 16) or None; r.italic = bool(s["flags"] & 2) or None; c = s["color"] & 0xffffff
                if min(c >> 16, c >> 8 & 255, c & 255) > 190: c = 0x333333  # light text that sat on a dark band
                if c: r.font.color.rgb = RGBColor(c >> 16, c >> 8 & 255, c & 255)
    for i, n in enumerate(P):
        tell(i, len(P)); page = p.doc[n]; page.set_rotation(0) if False else None; sec = doc.sections[0] if i == 0 else doc.add_section(WD_SECTION.NEW_PAGE); w, h = page.rect.width, page.rect.height; k = min(1, 1580/max(w, h)); sec.page_width, sec.page_height = Pt(w*k), Pt(h*k); B = page_blocks(page)
        L = max(18, min([b[1].x0 for b in B] or [72])); R = max(18, w-max([b[1].x1 for b in B] or [w-72])); sec.left_margin, sec.right_margin = Pt(min(L, w*.3)), Pt(min(R, w*.2)); sec.top_margin = Pt(max(18, min([b[1].y0 for b in B] or [72])*.9)); sec.bottom_margin = Pt(18); last = None
        if max(w, h) > 1300 or len(page.get_cdrawings()) > 900:  # a drawing: Word keeps it as a picture
            sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Pt(10); pm = page.get_pixmap(dpi=min(200, int(4500/max(w, h)*72))); f = min((w*k-24)/w, (h*k-40)/h); doc.add_picture(io.BytesIO(pm.tobytes("png")), width=Pt(w*f)); continue
        for kind, r, o in B:
            gap = max(0, min(60, r.y0-last)) if last is not None else 0; last = r.y1
            if kind == "text":
                size = o[0]["spans"][0]["size"]; full = max(l["bbox"][2] for l in o)-min(l["bbox"][0] for l in o); one = len(o) > 1 and all(l["bbox"][2]-l["bbox"][0] > full*.72 for l in o[:-1]) and full > size*14; par = doc.add_paragraph(); par.paragraph_format.space_before = Pt(gap*.9); mid = abs((r.x0+r.x1)/2-w/2) < 6 and r.x0 > L+20
                if mid: par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else: par.paragraph_format.left_indent = Pt(max(0, r.x0-L))
                rows = []
                for l in o:
                    if rows and abs(rows[-1]["bbox"][1]-l["bbox"][1]) < size*.4: rows[-1] = {"bbox": rows[-1]["bbox"], "spans": rows[-1]["spans"]+[{**l["spans"][0], "text": "\t"}]+l["spans"]}; par.paragraph_format.tab_stops.add_tab_stop(Pt(max(1, l["bbox"][0]-L)*k))
                    else: rows.append(l)
                runs(par, rows, one)
            elif kind == "image":
                try: pm = fitz.Pixmap(o["image"]); pm = fitz.Pixmap(fitz.csRGB, pm) if pm.colorspace and pm.colorspace.n > 3 else pm; doc.add_picture(io.BytesIO(pm.tobytes("png")), width=Pt(min(r.width, w-L-R)*k)); doc.paragraphs[-1].paragraph_format.left_indent = Pt(max(0, min(r.x0-L, w-L-R-r.width)))
                except Exception: pass
            else:
                data = o.extract(); t = doc.add_table(rows=len(data), cols=o.col_count); t.style = "Table Grid"; cells = {(ri, ci): c for ri, row in enumerate(o.rows) for ci, c in enumerate(row.cells)}
                for ri, row in enumerate(data):
                    for ci, v in enumerate(row[:o.col_count]):
                        c = t.cell(ri, ci); c.text = xml(v or "")
                        for q in c.paragraphs:
                            for rr in q.runs: rr.font.size = Pt(9); rr.font.name = "Arial"; rr.bold = True if ri == 0 else None
                        if cells.get((ri, ci)): b = cells[ri, ci]; c.width = Pt((b[2]-b[0])*k)
                doc.add_paragraph()
    doc.save(job["out"]); tell(len(P), len(P))


def to_excel(job):
    from .sheet import convert
    convert(ready(job).doc, job["pages"], job["out"], tell)


def to_ppt(job):
    from pptx import Presentation
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    p = ready(job); pr = Presentation(); P = job["pages"]; w, h = p.size(P[0]); f = min(1, 4000/max(w, h)); pr.slide_width, pr.slide_height = Pt(w*f), Pt(h*f)
    for i, n in enumerate(P):
        tell(i, len(P)); s = pr.slides.add_slide(pr.slide_layouts[6]); pw, ph = p.size(n); k = min(w*f/pw, h*f/ph); ox, oy = (w*f-pw*k)/2, (h*f-ph*k)/2; U = p.text_units(n); page = p.doc[n]; scan = not page.get_drawings() and len(page.get_images()) == 1 and len(U) == 0
        if U: p._erase(page, [q for u in U for q in u["mu"]])
        page = p.doc[n]; pm = page.get_pixmap(dpi=min(200, int(4000/max(pw, ph)*72))); s.shapes.add_picture(io.BytesIO(pm.tobytes("png")), Pt(ox), Pt(oy), Pt(pw*k), Pt(ph*k))
        for u in U:
            b = u["box"]; a = u["angle"]; bw, bh = b[2]*k, b[3]*k; cx, cy = ox+(b[0]+b[2]/2)*k, oy+(b[1]+b[3]/2)*k; ww, hh = (bh, bw) if a in (90, 270) else (bw, bh); ww *= 1.06
            t = s.shapes.add_textbox(Pt(cx-ww/2+(ww-ww/1.06)/2), Pt(cy-hh/2), Pt(ww), Pt(hh)); t.rotation = a; tf = t.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0; tf.word_wrap = len(u["lines"]) > 1; r = tf.paragraphs[0].add_run(); r.text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", u["text"]); r.font.size = Pt(max(1, round(u["size"]*k*2)/2)); r.font.name = font_name(u["font"]); r.font.bold = bool(u["flags"] & 16); r.font.italic = bool(u["flags"] & 2); r.font.color.rgb = RGBColor.from_string(u["color"][1:].upper())
    pr.save(job["out"]); tell(len(P), len(P))


def to_text(job):
    p = ready(job); P = job["pages"]
    with open(job["out"], "w", encoding="utf-8-sig") as f:
        for i, n in enumerate(P): tell(i, len(P)); f.write(p.doc[n].get_text(sort=True).rstrip()+"\n\n")
    tell(len(P), len(P))


def to_images(job):
    d = fitz.open(job["file"]); P = job["pages"]; stem, ext = os.path.splitext(job["out"])
    for i, n in enumerate(P):
        tell(i, len(P)); r = d[n].rect; pm = d[n].get_pixmap(dpi=max(30, min(job.get("dpi", 200), int(20000/max(r.width, r.height)*72)))); name = job["out"] if len(P) == 1 else f"{stem} {n+1}{ext}"
        if ext.lower() in (".tif", ".tiff"): pm.pil_save(name, format="TIFF", compression="tiff_lzw", dpi=(pm.xres, pm.yres))
        else: pm.save(name, jpg_quality=90) if ext.lower() in (".jpg", ".jpeg") else pm.save(name)
    tell(len(P), len(P))


def many(job):
    from . import batch
    json.dump(batch.run(job, tell, ocr_page), open(job["result"], "w", encoding="utf-8"))


def compare(job):
    from . import compare as c
    c.run(job, tell)


TASKS = {"many": many, "compare": compare, "ocr": ocr, "word": to_word, "excel": to_excel, "ppt": to_ppt, "text": to_text, "images": to_images}
if __name__ == "__main__":
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    try: TASKS[job["task"]](job)
    except Exception as e:
        import traceback; traceback.print_exc(); print("E "+(str(e) or type(e).__name__).replace("\n", " "), flush=True); sys.exit(1)
