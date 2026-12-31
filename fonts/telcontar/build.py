#!/usr/bin/env python3
"""Build the version of Tengwar Telcontar that tecendil.com uses.

Reads TengwarTelcontar-Book.ttf, the unmodified font, and writes
TengwarTelcontar-Book-5.ttf and TengwarTelcontar-Book-5.woff2.

Usage: uv run --with fonttools==4.69.1 --with brotli python build.py [output directory]

The unmodified font does not attach marks to the numerals, except the ring
below: a renderer draws a dotted circle after a digit that has another mark.
This script adds:
- GPOS: anchors for the marks above and below each numeral
- GSUB: the substitution of a mark by its attachable form after a numeral
- a ring above (U+030A) for the numerals

The script also adds decorated connections, s-hooks (issue #113),
a right hook below, and punctuation variants.

The output does not depend on the date of the build. When the font changes,
change its number (Book-5, Book-6...): browsers cache the fonts.
"""

import copy
import sys
from pathlib import Path

from fontTools.otlLib.builder import buildCoverage, buildLigatureSubstSubtable, buildLookup
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "TengwarTelcontar-Book.ttf"
NAME = "TengwarTelcontar-Book-5"
VERSION = "Version 0.10; modified 2026-12-30 for Tecendil: numeral marks, joins, hooks and punctuation"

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

MARKS_BELOW = (
    "downatehta downytehta downitehta downetehta downotehta downutehta underbar"
).split()

# Height of the anchors, above the bows or above the ascending stems
BOW_Y = 1011
STEM_Y = 1830

# Indices in the lookup lists of the unmodified font
MARK_FORMS_LOOKUP = 4
MARKS_ABOVE_LOOKUP = 1
MARKS_BELOW_LOOKUP = 7
RING_LOOKUP = 8
STACK_BELOW_LOOKUP = 15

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
# marks_above is not suitable to select the marks: it also includes hooks and
# carriers, that do not apply to a numeral.
attachable = {mark + ".norm" for mark in MARKS_ABOVE + MARKS_BELOW}
assert attachable <= set(marks_above.MarkCoverage.glyphs)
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
        g for g in rule.InputCoverage[0].glyphs if forms[g] in attachable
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

# The numerals have an anchor below, but its lookup processes only the ring.
# Copy the anchors to the lookup of the other marks below.
gpos = font["GPOS"].table.LookupList.Lookup
ring = real(gpos[RING_LOOKUP].SubTable[0])
marks_below = real(gpos[MARKS_BELOW_LOOKUP].SubTable[0])
assert set(ring.BaseCoverage.glyphs) == set(NUMERALS)
records = dict(zip(marks_below.BaseCoverage.glyphs, marks_below.BaseArray.BaseRecord))
assert not set(records) & set(NUMERALS)
records.update(zip(ring.BaseCoverage.glyphs, copy.deepcopy(ring.BaseArray.BaseRecord)))
order = sorted(records, key=font.getGlyphID)
marks_below.BaseCoverage.glyphs = order
marks_below.BaseArray.BaseRecord = [records[g] for g in order]
marks_below.BaseArray.BaseCount = len(order)

# Stack the ring and the other marks below, in the order of the text
stacking = gpos[STACK_BELOW_LOOKUP]
assert [
    i for i, l in enumerate(gpos)
    if l.LookupFlag & 16 and l.MarkFilteringSet == stacking.MarkFilteringSet
] == [STACK_BELOW_LOOKUP]
mark_set = font["GDEF"].table.MarkGlyphSetsDef.Coverage[stacking.MarkFilteringSet]
assert "tengnumdot" not in mark_set.glyphs
mark_set.glyphs = sorted(mark_set.glyphs + ["tengnumdot"], key=font.getGlyphID)
stack = real(stacking.SubTable[0])
records = dict(zip(stack.Mark2Coverage.glyphs, stack.Mark2Array.Mark2Record))
assert "tengnumdot" not in records
anchor = otTables.Anchor()
anchor.Format = 1
anchor.XCoordinate, anchor.YCoordinate = 0, font["glyf"]["tengnumdot"].yMin
records["tengnumdot"] = otTables.Mark2Record()
records["tengnumdot"].Mark2Anchor = [anchor]
order = sorted(records, key=font.getGlyphID)
stack.Mark2Coverage.glyphs = order
stack.Mark2Array.Mark2Record = [records[g] for g in order]
stack.Mark2Array.Mark2Count = len(order)

# Consume selectors in ccmp before the contextual substitutions. Using
# cmap format 14 here split the hook from its base in WebKit, so the
# contextual joins and mark positioning never saw the preceding letter.
sequences = {}


def variant(code, glyph, selector=0xFE00):
    name = f"uni{selector:04X}"
    if name not in font["glyf"]:
        install(name, TTGlyphPen(None).glyph(), "zwj", 0)
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[selector] = name
    sequences[(font.getBestCmap()[code], name)] = glyph


def install(name, glyph, source, advance=None):
    glyph.recalcBounds(font["glyf"])
    font["glyf"][name] = glyph
    font.setGlyphOrder(font["glyf"].glyphOrder)
    if advance is None:
        advance = font["hmtx"][source][0]
    font["hmtx"][name] = (advance, glyph.xMin)
    classes = font["GDEF"].table.GlyphClassDef.classDefs
    classes[name] = classes[source]


def transform(name, source, point, advance=None):
    glyph = copy.deepcopy(font["glyf"][source])
    assert not glyph.isComposite()
    for i, (x, y) in enumerate(glyph.coordinates):
        glyph.coordinates[i] = point(x, y)
    install(name, glyph, source, advance)


def inherit_anchors(source, name):
    # New glyph IDs are appended, so coverage and record order stay aligned.
    for coverage in font["GDEF"].table.MarkGlyphSetsDef.Coverage:
        if source in coverage.glyphs:
            coverage.glyphs.append(name)
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for subtable in lookup.SubTable:
            s = real(subtable)
            for kind in ("Base", "Mark", "Mark1", "Mark2"):
                coverage = getattr(s, kind + "Coverage", None)
                if not coverage or source not in coverage.glyphs:
                    continue
                array = getattr(s, kind + "Array")
                if kind == "Mark1":
                    kind = "Mark"
                records = getattr(array, kind + "Record")
                records.append(copy.deepcopy(records[coverage.glyphs.index(source)]))
                coverage.glyphs.append(name)
                setattr(array, kind + "Count", len(records))


# The ring above a numeral, for the tens digit of a base-10 number: the ring
# below, at the height of the dot above. After a letter, U+030A stays the Latin
# ring.
low_ring = font["glyf"]["tengnumdot"]
dot = font["glyf"]["itehta.norm"]
rise = (low_ring.yMax - low_ring.yMin) - (dot.yMax - dot.yMin)
lift = dot.yMin - low_ring.yMin
transform("tengnumdot.above", "tengnumdot", lambda x, y: (x, y + lift))
inherit_anchors("itehta.norm", "tengnumdot.above")
for lookup in font["GPOS"].table.LookupList.Lookup:
    for subtable in lookup.SubTable:
        s = real(subtable)
        if s.LookupType == 6 and "tengnumdot.above" in s.Mark2Coverage.glyphs:
            index = s.Mark2Coverage.glyphs.index("tengnumdot.above")
            for anchor in s.Mark2Array.Mark2Record[index].Mark2Anchor:
                anchor.YCoordinate += rise  # A mark on top of the ring
ring_form = otTables.SingleSubst()
ring_form.mapping = {font.getBestCmap()[0x030A]: "tengnumdot.above"}
gsub.append(buildLookup([ring_form]))
rule = copy.deepcopy(originals[0])
rule.BacktrackCoverage[0].glyphs = sorted(
    {*NUMERALS, *attachable, "tengnumdot"}, key=font.getGlyphID
)
rule.InputCoverage[0].glyphs = list(ring_form.mapping)
rule.SubstLookupRecord[0].LookupListIndex = len(gsub) - 1
gsub[MARK_FORMS_LOOKUP].SubTable.append(rule)
gsub[MARK_FORMS_LOOKUP].SubTableCount += 1

# Mirror the left hook around its optical centre. Use the curl's anchors
# so a preceding doubling bar pushes the hook down in Croatian and Slovenian.
transform("rightHook.norm", "sarincetehta.norm", lambda x, y: (-80 - x, y))
inherit_anchors("downotehta.norm", "rightHook.norm")
right_hook = copy.deepcopy(font["glyf"]["downotehta"])
assert right_hook.components[0].glyphName == "downotehta.norm"
right_hook.components[0].glyphName = "rightHook.norm"
install("rightHook", right_hook, "downotehta")
variant(0xE04B, "rightHook")
for rule in originals:
    if "downotehta" in rule.InputCoverage[0].glyphs:
        rule.InputCoverage[0].glyphs.append("rightHook")
        lookup = gsub[rule.SubstLookupRecord[0].LookupListIndex]
        real(lookup.SubTable[0]).mapping["rightHook"] = "rightHook.norm"
    if "downotehta.norm" in rule.BacktrackCoverage[0].glyphs:
        rule.BacktrackCoverage[0].glyphs.append("rightHook.norm")

# Rotate around the centre of the writing line and lengthen the single dash.
width = font["hmtx"]["tenginterrog"][0]
transform("tenginterrog.inv", "tenginterrog", lambda x, y: (width - x, 894 - y))
transform("tengtilde.wide", "tengtilde", lambda x, y: (round(1.5 * x), y), 2462)
variant(0xE066, "tenginterrog.inv")
variant(0xE069, "tengtilde.wide")

# A lifted hook joins the top of lambe. A swash has a longer, deeper bowl.
variant(0xE058, "sarince.cross")
variant(0xE058, "sarince.high", 0xFE01)
transform("sarince.swash", "sarince", lambda x, y: (round(1.35 * x), round(1.2 * y) if y < 0 else y), 1435)
variant(0xE058, "sarince.swash", 0xFE02)


real(gsub[3].SubTable[0]).ligatures.update(buildLigatureSubstSubtable(sequences).ligatures)


def extend(coverage, *names):
    coverage.glyphs = sorted(set(coverage.glyphs).union(names), key=font.getGlyphID)


def substitute(mapping):
    sub = otTables.SingleSubst()
    sub.mapping = mapping
    gsub.append(buildLookup([sub]))
    return len(gsub) - 1


# The original two passes select a left join on the following letter,
# then a right join on its predecessor. Decorated stems end 128 units higher.
# Taper the bridge down to the normal joining height, keeping all anchors.
left = real(gsub[16].SubTable[0])
right = real(gsub[23].SubTable[0])
connected = {}
for base in left.BacktrackCoverage[0].glyphs:
    if "." in base:
        continue
    cap = base.upper()
    name = cap + ".conr"
    width = font["hmtx"][cap][0]
    reach = 320 if cap in ("QUESSE", "UNGWE", "NWALME", "VILYA") else 200
    pen = TTGlyphPen(None)
    font["glyf"][cap].draw(pen, font["glyf"])
    pen.moveTo((width - reach, 1014))
    pen.qCurveTo((width - 55, 1014), (width - 35, 886), (width + 108, 886))
    pen.lineTo((width + 108, 756))
    pen.qCurveTo((width - 35, 756), (width - 55, 884), (width - reach, 884))
    pen.closePath()
    install(name, pen.glyph(), cap, width + 100)
    inherit_anchors(cap, name)
    connected[cap] = name
extend(left.BacktrackCoverage[0], *connected)
extend(right.InputCoverage[0], *connected)
real(gsub[24].SubTable[0]).mapping.update(connected)

# Use the same base forms as ordinary hooks. A lifted hook must leave
# lambe.conr intact instead of switching it to the low lambe.conrbot.
extend(real(gsub[23].SubTable[1]).LookAheadCoverage[0],
       "sarince.cross", "sarince.swash", "sarince.high")
for subtable in gsub[32].SubTable:
    extend(real(subtable).LookAheadCoverage[-1], "sarince.cross", "sarince.swash")

# For an explicit lifted hook, retain the upper join when one exists.
# Otherwise use the same baseline connection as an ordinary s-hook.
low = copy.deepcopy(real(gsub[32].SubTable[0]))
low.InputCoverage[0].glyphs = [
    g for g in low.InputCoverage[0].glyphs if ".conr" not in g and ".conb" not in g
]
low.LookAheadCoverage[0].glyphs = ["sarince.high"]
gsub[32].SubTable.append(low)
gsub[32].SubTableCount += 1

hooks = gsub[36]
template = hooks.SubTable[0]
assert template.InputCoverage[0].glyphs == ["sarince"]
assert hooks.LookupFlag == 8  # IgnoreMarks


def hook_rule(bases, mapping):
    index = substitute(mapping)
    for joiner in (False, True):
        rule = copy.deepcopy(template)
        rule.BacktrackCoverage[0].glyphs = sorted(bases.split(), key=font.getGlyphID)
        rule.InputCoverage[0].glyphs = sorted(mapping, key=font.getGlyphID)
        if joiner:
            zwj = buildCoverage(["zwj"], font.getReverseGlyphMap())
            rule.BacktrackCoverage.insert(0, zwj)
            rule.BacktrackGlyphCount += 1
        rule.SubstLookupRecord[0].LookupListIndex = index
        hooks.SubTable.append(rule)


hook_rule(" ".join(template.BacktrackCoverage[0].glyphs),
          {"sarince.cross": "sarince.cross_high", "sarince.swash": "sarince.high"})


low_forms = real(gsub[33].SubTable[0]).mapping
hook_rule(" ".join(sorted({low_forms[g] for g in low.InputCoverage[0].glyphs})),
          {"sarince.high": "sarince"})


def add_hook(group, bases, reach, high=False):
    # Only lengthen the straight entry stroke. The crossed hook also
    # has a returning tail to the left of the origin, below the baseline.
    mapping = {}
    for source in ("sarince", "sarince.cross", "sarince.swash"):
        shape = source
        if high:
            shape = "sarince.cross_high" if source == "sarince.cross" else "sarince.high"
        name = shape + "." + group
        if name not in mapping.values():
            transform(name, shape, lambda x, y: (
                x - (reach if x <= 65 and y >= -10 else 0),
                y + (128 if high else 0),
            ))
        mapping[source] = name
    if "LAMBE" not in bases.split():
        mapping["sarince.high"] = mapping["sarince"]
    hook_rule(bases, mapping)


add_hook("bow", "TINCO ANDO THUULE ANTO NUUMEN OORE EXTTHUULE EXTANTO", 570)
add_hook("bar", "PARMA UMBAR FORMEN AMPA MALTA VALA EXTFORMEN EXTAMPA SHORTCARR", 360)
add_hook("stem", "HARMA HWESTA ANCA UNQUE NOLDO NWALME ANNA VILYA", 255)
add_hook("short", "LAMBE HYARMEN YANTA", 170)
hook_rule("HYARMEN YANTA", {"sarince.high": "sarince.short"})
add_hook("highStem", "CALMA ANGA CONNCARR", 200, high=True)
add_hook("capHigh", "QUESSE UNGWE ALDA UURE", 380, high=True)
transform("sarince.capR", "sarince.roomen", lambda x, y: (x - 160, y - 40), 851)
# Bend the entry down to meet the rising terminal of roomen and arda.
for bases, suffix, reach, drop in (
    ("roomen arda roomen.conl arda.conl", "r", 430, 580),
    ("ROOMEN ARDA", "capR", 580, 610),
):
    crossed = copy.deepcopy(font["glyf"]["sarince.cross"])
    assert crossed.endPtsOfContours == [29, 114]
    for i in (30, 31, 32, *range(102, 115)):
        x, y = crossed.coordinates[i]
        t = min(1, (460 - x) / 460)
        crossed.coordinates[i] = (round(x - reach * t), round(y - drop * t * t))
    name = "sarince.cross." + suffix
    install(name, crossed, "sarince.cross")
    plain = "sarince.capR" if suffix == "capR" else "sarince.roomen"
    hook_rule(bases, {"sarince": plain, "sarince.cross": name,
                      "sarince.high": plain, "sarince.swash": plain})
transform("sarince.liftedL", "sarince.high", lambda x, y: (x - (330 if x <= 50 else 0), y + 60))
hook_rule("LAMBE", {"sarince.high": "sarince.liftedL"})
hooks.SubTableCount = len(hooks.SubTable)
font["GSUB"].table.LookupList.LookupCount = len(gsub)

for record in font["name"].names:
    if record.nameID == 5:
        record.string = VERSION

output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
font.save(output / f"{NAME}.ttf")
font.flavor = "woff2"
font.save(output / f"{NAME}.woff2")
