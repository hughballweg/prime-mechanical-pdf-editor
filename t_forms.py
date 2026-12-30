"""Filled in form fields stay when pages are inserted, combined, copied or moved: python t_forms.py"""
import os; ROOT = os.path.dirname(os.path.abspath(__file__))
exec(open(ROOT+'/t_ui.py').read())
from pmpdf import forms
def make(f, tag, n=2, broken=False, nested=False):
    d = fitz.open()
    for i in range(n):
        p = d.new_page(); p.insert_text((50, 60), f'{tag} page {i+1}', fontsize=16)
        for j, (name, kind, val) in enumerate((('Project', 7, tag+'Tower'), ('Size', 3, 'B'), ('Ok', 2, True))):
            q = fitz.Widget(); q.field_name = name+(str(i+1) if i else ''); q.field_type = kind; q.rect = fitz.Rect(200, 100+40*j, 400, 120+40*j); q.text_fontsize = 11
            if kind == 3: q.choice_values = ['A', 'B']
            q.field_value = val; p.add_widget(q)
    if nested:   # as in government forms: the field sits two steps down
        x = next(d[0].widgets()).xref; t, m = d.get_new_xref(), d.get_new_xref(); d.update_object(t, f'<</T(form1)/Kids[{m} 0 R]>>'); d.update_object(m, f'<</T(Page1)/Parent {t} 0 R/Kids[{x} 0 R]>>'); d.xref_set_key(x, 'Parent', f'{m} 0 R'); c = d.pdf_catalog(); d.xref_set_key(c, 'AcroForm/Fields', d.xref_get_key(c, 'AcroForm/Fields')[1].replace(f'{x} 0 R', f'{t} 0 R'))
    if broken: d.xref_set_key(d.pdf_catalog(), 'AcroForm', 'null')
    d.save(f)
T = '/tmp/w/'; make(T+'fa.pdf', 'Alpha'); make(T+'fb.pdf', 'Beta'); make(T+'fc.pdf', 'Gamma', broken=True); make(T+'fd.pdf', 'Delta', nested=True); d = fitz.open(); d.new_page(); d.new_page(); d.save(T+'fp.pdf')
def sound(p):
    """Saved and read again: every field on the pages is in the form's list, once, and every name is its own."""
    d = fitz.open(stream=p.data(garbage=4), filetype='pdf'); live = {q.xref for g in d for q in g.widgets()}; at = forms.spot(d); got = []
    def walk(x): k = d.xref_get_key(x, 'Kids'); [walk(y) for y in forms.refs(k[1])] if k[0] == 'array' else got.append(x)
    if not at: return not live
    [walk(x) for x in forms.refs(d.xref_get_key(at[0], at[1]+'Fields')[1])]; tops = [d.xref_get_key(x, 'T')[1] for x in forms.refs(d.xref_get_key(at[0], at[1]+'Fields')[1])]
    return set(got) == live and len(got) == len(live) and len(set(tops)) == len(tops)
def ink(p, n):
    m = p.doc[n].get_displaylist().get_pixmap(alpha=0, clip=fitz.Rect(202, 102, 398, 118)); s = m.samples; return sum(1 for i in range(0, len(s), 3) if sum(s[i:i+3]) < 250)
def shows(p, n, tag): v = [f['value'] for f in p.fields(n)]; return v[:1] == [tag+'Tower'] and len(v) == 3 and v[1] == 'B' and v[2] == 'Yes' and ink(p, n) > 40 and tag+'Tower' in p.doc[n].get_text()
for host in ('fp', 'fa'):
    for f, tag in (('fb', 'Beta'), ('fc', 'Gamma'), ('fd', 'Delta')):
        w.open_path(T+host+'.pdf'); wait(100); answer({'at': 1, 'ns': [0, 1], 'p': 'all'}); n = len(w.pdf); w.to_pdfs([T+f+'.pdf'], w.insert_all); wait(80); p = w.pdf; at = [i for i in range(len(p)) if tag in p.doc[i].get_text()]
        ok(f'insert {f} into {host}', len(p) == n+2 and len(at) == 2 and all(shows(p, i, tag) for i in at) and sound(p) and (host == 'fp' or sum(shows(p, i, 'Alpha') for i in range(len(p))) == 2), (len(p), at, [p.fields(i)[:1] for i in at], sound(p))); shot('form'); w.pdf.dirty = False; w.close_doc(w.bar.currentIndex()); wait(40)
w.open_path(T+'fa.pdf'); wait(100); p = w.pdf; x = p.fields(0)[0]['xref']; p.set_field(0, x, 'Not saved yet'); w.open_path(T+'fp.pdf'); wait(100); w.to_pdfs([T+'fa.pdf'], w.insert_all); wait(60); ok('changes that are not saved come along', any(f['value'] == 'Not saved yet' for i in range(len(w.pdf)) for f in w.pdf.fields(i)) and sound(w.pdf))
answer({'s': 0, 'at': 0, 'ns': [0]}); w.c_insopen(); wait(60); ok('from open files', sum(f['value'] == 'Not saved yet' for i in range(len(w.pdf)) for f in w.pdf.fields(i)) == 2 and sound(w.pdf))
p = Pdf(path=T+'fa.pdf'); p.duplicate([0]); ok('duplicated page keeps its fields', shows(p, 0, 'Alpha') and shows(p, 1, 'Alpha') and sound(p)); p.set_field(1, p.fields(1)[0]['xref'], 'Changed'); ok('each copy has its own value', p.fields(0)[0]['value'] == 'AlphaTower' and p.fields(1)[0]['value'] == 'Changed')
p = Pdf(path=T+'fa.pdf'); p.move_pages([1], 0); ok('moved pages keep the form', shows(p, 0, 'Alpha') and shows(p, 1, 'Alpha') and sound(p) and p.doc.is_form_pdf); p.delete_pages([0]); ok('deleting a page keeps the rest', len(p) == 1 and shows(p, 0, 'Alpha') and sound(p))
p = Pdf(path=T+'fd.pdf'); p.duplicate([0]); ok('nested names stay apart', shows(p, 1, 'Delta') and sound(p) and p.fields(0)[0]['name'] != p.fields(1)[0]['name'], (p.fields(0)[0]['name'], p.fields(1)[0]['name']))
p = Pdf(path=T+'fa.pdf'); p.replace_pages([0], fitz.open(T+'fb.pdf'), [0]); ok('replaced page', shows(p, 0, 'Beta') and shows(p, 1, 'Alpha') and sound(p))
p = Pdf(data=Pdf(path=T+'fa.pdf').extract([1])); ok('extracted page', shows(p, 0, 'Alpha') and sound(p) and p.doc.is_form_pdf)
p = Pdf(path=T+'fc.pdf'); p.set_field(0, p.fields(0)[0]['xref'], 'GammaTower'); ok('a file that lost its list gets it back', sound(p) and p.doc.is_form_pdf)
out = fitz.open(); [forms.join(out, fitz.open(T+f+'.pdf')) for f in ('fa', 'fb', 'fc', 'fd', 'fa')]; p = Pdf(data=out.tobytes(garbage=3)); ok('combined files', all(shows(p, 2*i, t) for i, t in enumerate(('Alpha', 'Beta', 'Gamma', 'Delta', 'Alpha'))) and sound(p), [p.fields(i)[:1] for i in range(0, 10, 2)])
print('errors', len(errs))
