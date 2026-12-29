"""Windows' Arial draws the space and the no-break space with one shape. Make such a font, so that the tests can see what that does."""
import sys
from fontTools.ttLib import TTFont
f = TTFont(sys.argv[1])
for t in f["cmap"].tables:
    if t.isUnicode():
        for a, b in ((0xa0, 0x20), (0xad, 0x2d), (0x2126, 0x3a9), (0x3bc, 0xb5), (0x2206, 0x394)): t.cmap[a] = t.cmap[b]
f.save(sys.argv[2])
