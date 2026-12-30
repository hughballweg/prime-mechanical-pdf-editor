"""Draws the two icons: the program's (a blue tile with the P) and the one PDF files show (a page). python tools/icons_make.py"""
import os
from PIL import Image, ImageDraw, ImageFont
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"); FONT = os.path.join(APP, "fonts", "Barlow-Bold.ttf")
BLUE, DEEP, RED = (40, 56, 144), (28, 40, 108), (240, 31, 36); SIZES = (256, 128, 64, 48, 32, 24, 16); K = 8


def letter(d, x, y, w, h, bar, fill, hole):
    """The P of the logo, as plain shapes."""
    b = h*.62; r = b/2; d.rectangle((x, y, x+bar, y+h), fill=fill); d.rectangle((x, y, x+w-r, y+b), fill=fill); d.ellipse((x+w-b, y, x+w, y+b), fill=fill); t = b*.31; i = b-2*t; d.rectangle((x+bar, y+t, x+w-r, y+b-t), fill=hole); d.ellipse((x+w-t-i, y+t, x+w-t, y+b-t), fill=hole)


def program(s):
    """A solid tile, so it never looks like a page. Small sizes drop the lines."""
    S = s*K; im = Image.new("RGBA", (S, S)); m = Image.new("L", (S, S)); p = S*(.04 if s > 32 else 0); ImageDraw.Draw(m).rounded_rectangle((p, p, S-1-p, S-1-p), S*.21, fill=255); im.paste(Image.new("RGBA", (S, S), BLUE+(255,)), (0, 0), m); d = ImageDraw.Draw(im)
    if s >= 32:
        letter(d, S*.315, S*.17, S*.40, S*.46, S*.125, "white", BLUE)
        for y in (.70, .79): d.rounded_rectangle((S*.24, S*y, S*.76, S*(y+.048)), S*.024, fill=RED if y > .75 else "white")
    else: letter(d, S*.27, S*.15, S*.50, S*.70, S*.17, "white", BLUE)
    return im.resize((s, s), Image.LANCZOS)


def page(s):
    """A sheet of paper with a turned corner, lines of text and a small red label."""
    S = s*K; im = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(im); x0, y0, x1, y1 = S*.15, S*.03, S*.85, S*.97; f = S*.23; w = max(K, round(S*.028)); edge = (120, 134, 170); P = [(x0, y0), (x1-f, y0), (x1, y0+f), (x1, y1), (x0, y1)]
    d.polygon(P, fill="white"); d.line(P+[P[0], P[1]], fill=edge, width=w, joint="curve"); d.polygon([(x1-f, y0), (x1-f, y0+f), (x1, y0+f)], fill=(214, 221, 238)); d.line([(x1-f, y0), (x1-f, y0+f), (x1, y0+f)], fill=edge, width=w, joint="curve")
    if s >= 48:
        for i, e in enumerate((.50, .74, .74, .66)): y = S*(.23+i*.088); d.rounded_rectangle((S*.26, y, S*e, y+S*.034), S*.017, fill=(176, 187, 214))
        d.rounded_rectangle((S*.06, S*.60, S*.94, S*.86), S*.045, fill=RED); g = ImageFont.truetype(FONT, int(S*.235)); d.text((S*.5, S*.73), "PDF", font=g, fill="white", anchor="mm")
    else:
        n = 2 if s >= 24 else 1
        for i in range(n): y = S*(.36+i*.14); d.rectangle((S*.29, y, S*.71, y+max(K, S*.05)), fill=(176, 187, 214))
        d.rectangle((S*.15, S*.66, S*.85, S*.86), fill=RED)
    return im.resize((s, s), Image.LANCZOS)


def save(name, draw): L = [draw(s) for s in SIZES]; L[0].save(os.path.join(APP, name), sizes=[(s, s) for s in SIZES], append_images=L[1:])


if __name__ == "__main__":
    save("prime.ico", program); save("pdf.ico", page); program(512).save(os.path.join(APP, "prime.png"))
