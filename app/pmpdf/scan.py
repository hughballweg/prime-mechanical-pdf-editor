"""Finding ruled lines and dark bands in a scanned page."""
import re


def bands(pm, least):
    """-> thin lines [(vertical?, start, end, first, last)], dark areas [(x0, y0, x1, y1, colour)] in pixels"""
    from PIL import Image
    im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples); g = im.convert("L").point(lambda v: 0 if v < 150 else 255); thin = max(3, least//5); lines, dark = [], []; rx = re.compile(rb"\x00{%d,}" % least)
    for turn in (False, True):
        t = g.transpose(Image.TRANSPOSE) if turn else g; w, h = t.size; raw = t.tobytes(); live, done = [], []
        for y in range(h):
            runs = [m.span() for m in rx.finditer(raw, y*w, (y+1)*w)]; runs = [(a-y*w, b-y*w) for a, b in runs]; keep = []
            for q in live:
                m = [u for u in runs if u[0] < q[1]+4 and u[1] > q[0]-4]
                if m: [runs.remove(u) for u in m]; q[0], q[1], q[3] = min(q[0], m[0][0]), max(q[1], m[-1][1]), y; keep.append(q)
                elif y-q[3] < 3: keep.append(q)
                else: done.append(q)
            live = keep+[[a, b, y, y] for a, b in runs]
        for a, b, y0, y1 in done+live:
            if y1-y0 < thin: lines.append((turn, a, b, y0, y1))
            elif not turn and y1-y0 > thin*2 and b-a > least: c = im.crop((a, y0+2, b, max(y0+3, y1-2))).resize((40, 8)).getcolors(400); dark.append((a, y0, b, y1+1, max(c)[1]))
    return lines, dark


def clear_rules(pm, dpi):
    """Wipe table lines and turn white-on-dark bands over, so the reader sees only words."""
    import fitz
    try: lines, dark = bands(pm, max(40, int(dpi*.5)))
    except Exception: return
    for x0, y0, x1, y1, c in dark:
        if sum(c) < 330 and y1-y0 < dpi*1.2: pm.invert_irect(fitz.IRect(x0, y0, x1, y1))
    for turn, a, b, y0, y1 in lines: pm.set_rect(fitz.IRect(y0-1, a, y1+2, b) if turn else fitz.IRect(a, y0-1, b, y1+2), (255, 255, 255))
