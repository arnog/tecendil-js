#!/usr/bin/env python3
"""Build the version of Tengwar Artano that tecendil.com uses.

Reads TengwarArtano.woff2, the unmodified font, and writes
TengwarArtano-2.woff2.

Usage: uv run --with fonttools==4.69.1 --with brotli python build.py [output directory]

This script adds a ring above (U+030A), for the tens digit of a base-10 number.
It has the shape of the ring below, and attaches to a tengwa like the dot above,
except on the digits four to seven: the dot is to the left of their stem, where
a ring would seem to belong to the previous digit.

The output does not depend on the date of the build. When the font changes,
change its number (Artano-2, Artano-3...): browsers cache the fonts.
"""

import copy
import sys
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
RING_ABOVE = 0x030A

font = TTFont(HERE / "TengwarArtano.woff2", recalcTimestamp=False)
glyf = font["glyf"]
cmap = font.getBestCmap()
ring, dot = cmap[0xE07D], cmap[0xE044]
assert RING_ABOVE not in cmap

# Center the ring on the dot above, with the same distance to the tengwa
glyph = copy.deepcopy(glyf[ring])
assert not glyph.isComposite()
dx = (glyf[dot].xMin + glyf[dot].xMax - glyph.xMin - glyph.xMax) // 2
dy = glyf[dot].yMin - glyph.yMin
glyph.coordinates.translate((dx, dy))
glyph.recalcBounds(glyf)

name = "ring_above"
glyf[name] = glyph
font.setGlyphOrder(glyf.glyphOrder)
font["hmtx"][name] = (0, glyph.xMin)
classes = font["GDEF"].table.GlyphClassDef.classDefs
classes[name] = classes[dot]
for table in font["cmap"].tables:
    if table.isUnicode():
        table.cmap[RING_ABOVE] = name

# Use the anchors of the dot. The new glyph has the last ID, so that the order
# of the coverage and of the records stays the same.
rise = (glyph.yMax - glyph.yMin) - (glyf[dot].yMax - glyf[dot].yMin)
for lookup in font["GPOS"].table.LookupList.Lookup:
    for subtable in lookup.SubTable:
        s = getattr(subtable, "ExtSubTable", subtable)
        for kind in ("Mark", "Mark1", "Mark2"):
            coverage = getattr(s, kind + "Coverage", None)
            if not coverage or dot not in coverage.glyphs:
                continue
            array = getattr(s, kind + "Array")
            field = "Mark2" if kind == "Mark2" else "Mark"
            records = getattr(array, field + "Record")
            record = copy.deepcopy(records[coverage.glyphs.index(dot)])
            if kind == "Mark2":  # A mark on top of the ring
                for anchor in record.Mark2Anchor:
                    if anchor:
                        anchor.YCoordinate += rise
            records.append(record)
            coverage.glyphs.append(name)
            setattr(array, field + "Count", len(records))

# Give the ring its own class of anchors, to move it on some digits
[marks] = font["GPOS"].table.LookupList.Lookup[0].SubTable
record = marks.MarkArray.MarkRecord[marks.MarkCoverage.glyphs.index(name)]
dot_class = record.Class
record.Class = marks.ClassCount
marks.ClassCount += 1
for base in marks.BaseArray.BaseRecord:
    base.BaseAnchor.append(copy.deepcopy(base.BaseAnchor[dot_class]))

glyphs = font.getGlyphSet()


def right_edge(digit, y):
    """The right edge of the ink of the digit at the height y"""
    for x in range(2500, -1500, -2):
        pen = PointInsidePen(glyphs, (x, y))
        glyphs[digit].draw(pen)
        if pen.getResult():
            return x
    raise ValueError(digit)


center = (glyph.xMin + glyph.xMax) // 2 - record.MarkAnchor.XCoordinate
bottom = glyph.yMin - record.MarkAnchor.YCoordinate
for code in range(0xE074, 0xE078):
    digit = cmap[code]
    if code in (0xE075, 0xE076):  # Above the bows, after the stem
        x = (right_edge(digit, glyph.yMax) + glyphs[digit].width) // 2
        y = glyph.yMin
    else:  # Above the end of the stem
        x = right_edge(digit, 2560)
        y = 2660
    index = marks.BaseCoverage.glyphs.index(digit)
    anchor = marks.BaseArray.BaseRecord[index].BaseAnchor[record.Class]
    anchor.XCoordinate, anchor.YCoordinate = x - center, y - bottom

output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
font.flavor = "woff2"
font.save(output / "TengwarArtano-2.woff2")
