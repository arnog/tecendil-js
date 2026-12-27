#!/usr/bin/env python3
"""Build the version of Tengwar Telcontar that tecendil.com uses.

Reads TengwarTelcontar-Book.ttf, the unmodified font, and writes
TengwarTelcontar-Book-2.ttf and TengwarTelcontar-Book-2.woff2.

Usage: uv run --with fonttools==4.69.1 --with brotli python build.py [output directory]

The unmodified font has no attachment point for the marks above the numerals,
so a renderer draws a dotted circle after each digit of a decimal number.
This script adds:
- GPOS: an anchor above each numeral
- GSUB: the substitution of a mark above by its attachable form after a numeral

The output does not depend on the date of the build. When the font changes,
change its number (Book-2, Book-3...): browsers cache the fonts.
"""

import copy
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "TengwarTelcontar-Book.ttf"
NAME = "TengwarTelcontar-Book-2"
VERSION = "Version 0.09; modified 2026-12-27 for Tecendil: marks above numerals"

NUMERALS = [
    "tengnum" + n
    for n in (
        "zero one two three four five six seven eight nine ten eleven ring"
    ).split()
]

MARKS_ABOVE = (
    "atehta ytehta itehta etehta eetehta otehta ootehta utehta uutehta "
    "overbar wtehta engytehta revetehta yantatehta invatehta"
).split()

# Height of the anchors, above the bows or above the ascending stems
BOW_Y = 1011
STEM_Y = 1830

# Indices in the lookup lists of the unmodified font
MARK_FORMS_LOOKUP = 4
MARKS_ABOVE_LOOKUP = 1

font = TTFont(SOURCE, recalcTimestamp=False)
glyphs = font.getGlyphSet()


def real(subtable):
    return getattr(subtable, "ExtSubTable", subtable)


def ink_spans(glyph, y):
    """The horizontal ranges where the glyph has ink at the height y"""
    spans = []
    start = None
    for x in range(-300, glyphs[glyph].width + 300, 2):
        pen = PointInsidePen(glyphs, (x, y))
        glyphs[glyph].draw(pen)
        inside = bool(pen.getResult())
        if inside and start is None:
            start = x
        elif not inside and start is not None:
            spans.append((start, x))
            start = None
    return spans


def anchor_position(glyph):
    pen = BoundsPen(glyphs)
    glyphs[glyph].draw(pen)
    left, _, right, _ = pen.bounds
    digit = glyph.removeprefix("tengnum")
    if digit in ("four", "seven"):  # A stem: above the stem
        start, end = ink_spans(glyph, 1500)[0]
        return (start + end) // 2, STEM_Y
    if digit in ("five", "six", "eight", "nine"):  # Above the bows, after the stem
        _, end = ink_spans(glyph, 1200)[0]
        return round((end + right) / 2), BOW_Y
    if digit in ("ten", "eleven"):
        return round((left + right) / 2), STEM_Y
    return round((left + right) / 2), BOW_Y


gsub = font["GSUB"].table.LookupList.Lookup
marks_above = real(font["GPOS"].table.LookupList.Lookup[MARKS_ABOVE_LOOKUP].SubTable[0])
assert marks_above.ClassCount == 1
assert "itehta.norm" in marks_above.MarkCoverage.glyphs

# After a numeral, use the attachable form of a mark. The coverage of
# marks_above is not suitable to select the marks: it includes marks below, that
# would be drawn above the numeral.
above = {mark + ".norm" for mark in MARKS_ABOVE}
assert above <= set(marks_above.MarkCoverage.glyphs)
subtables = gsub[MARK_FORMS_LOOKUP].SubTable
originals = [real(s) for s in subtables]
assert len(originals) == 4
contexts = [("tinco", NUMERALS), ("atehta.norm", ["tengnumdot"])] * 2
for original, (expected, before) in zip(originals, contexts):
    rule = copy.deepcopy(original)
    assert len(rule.BacktrackCoverage) == 1
    assert expected in rule.BacktrackCoverage[0].glyphs
    rule.BacktrackCoverage[0].glyphs = sorted(before, key=font.getGlyphID)
    substitution = gsub[rule.SubstLookupRecord[0].LookupListIndex].SubTable[0]
    forms = real(substitution).mapping
    rule.InputCoverage[0].glyphs = [
        g for g in rule.InputCoverage[0].glyphs if forms[g] in above
    ]
    subtables.append(rule)
gsub[MARK_FORMS_LOOKUP].SubTableCount = len(subtables)

# Add the anchors
records = dict(
    zip(marks_above.BaseCoverage.glyphs, marks_above.BaseArray.BaseRecord)
)
assert not set(records) & set(NUMERALS)
for glyph in NUMERALS:
    anchor = otTables.Anchor()
    anchor.Format = 1
    anchor.XCoordinate, anchor.YCoordinate = anchor_position(glyph)
    records[glyph] = otTables.BaseRecord()
    records[glyph].BaseAnchor = [anchor]
order = sorted(records, key=font.getGlyphID)
marks_above.BaseCoverage.glyphs = order
marks_above.BaseArray.BaseRecord = [records[g] for g in order]
marks_above.BaseArray.BaseCount = len(order)

for record in font["name"].names:
    if record.nameID == 5:
        record.string = VERSION

output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
font.save(output / f"{NAME}.ttf")
font.flavor = "woff2"
font.save(output / f"{NAME}.woff2")
