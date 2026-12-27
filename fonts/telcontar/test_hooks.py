"""Run with the build.py dependencies and HarfBuzz's hb-shape on PATH."""

import json
import subprocess
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont

path = Path(__file__).with_name("TengwarTelcontar-Book-4.ttf")
font = TTFont(path)
glyphs = font.getGlyphSet()


def positions(text):
    result = subprocess.check_output(["hb-shape", path, text, "--output-format=json"])
    return json.loads(result)


def shape(text):
    return [item["g"] for item in positions(text)]


def inside(glyph, x, y):
    pen = PointInsidePen(glyphs, (x, y))
    glyphs[glyph].draw(pen)
    return pen.getResult()


def overlaps(base, hook):
    # Sample the shared ink in the hook's left overhang, in font units.
    outline = font["glyf"][hook]
    width = glyphs[base].width
    return any(
        inside(hook, x, y) and inside(base, width + x, y)
        for x in range(outline.xMin + 4, 0, 10)
        for y in range(outline.yMax - 10, outline.yMin, -15)
    )


assert shape("\ue000\ue058") == ["tinco.conr", "sarince"]
assert shape("\ue080\ue040\ue058") == ["TINCO", "atehta.norm", "sarince.bow"]
assert shape("\ue080\u200d\ue058")[-1] == "sarince.bow"
assert shape("\ue080 \ue058")[-1] == "sarince"

# Each lowercase connection should have a decorated counterpart.
for code in range(0xE000, 0xE035):
    lower = chr(code)
    if shape(lower + "\ue058") == shape(lower) + ["sarince"]:
        continue
    upper = chr(code + 0x80)
    base, hook = shape(upper + "\ue058")
    assert [base] == shape(upper)
    assert hook != "sarince" and overlaps(base, hook), (base, hook)

    for selector in ("\ufe00", "\ufe01", "\ufe02"):
        for letter in (lower, upper):
            base, hook = shape(letter + "\ue058" + selector)
            assert overlaps(base, hook), (base, hook, selector)

# A crossing must be visible on both high and low joins.
assert shape("\ue005\ue058\ufe00") == ["umbar.conr", "sarince.cross"]
assert shape("\ue002\ue058\ufe00") == ["calma.conr", "sarince.cross_high"]
assert shape("\ue080\ue040\ue058\ufe00")[-1] == "sarince.cross.bow"
assert shape("\ue022\ue058\ufe01") == ["lambe.conr", "sarince.high"]
assert shape("\ue022\ue058\ufe02") == ["lambe.conrbot", "sarince.swash"]
assert shape("\ue066\ufe00\ue069\ufe00") == ["tenginterrog.inv", "tengtilde.wide"]

for letter in "\ue000\ue004\ue080\ue084":
    hook = positions(letter + "\ue04b\ufe00")[-1]
    stacked = positions(letter + "\ue051\ue04b\ufe00")[-1]
    assert hook["g"] == stacked["g"] == "rightHook.norm"
    bar = positions(letter + "\ue04b\ufe00\ue051")[-1]
    assert bar["g"].startswith("underbar.") and bar["dy"] < hook["dy"]
    assert hook["dx"] < 0 and stacked["dy"] < hook["dy"]
    assert shape(letter + "\ue04b")[-1] == "downotehta.norm"

# Joined capitals must keep the vowel centred at the original position.
for letter in "\ue082\ue083\ue086\ue087\ue092\ue093\ue096\ue097\ue0b4":
    base, mark = positions(letter + "\ue040")
    first, accent, last = positions(letter + "\ue040\ue000")
    assert first["g"] == base["g"] + ".conr" and last["g"] == "tinco.conl"
    assert overlaps(first["g"], last["g"])
    assert first["ax"] + accent["dx"] == base["ax"] + mark["dx"]
    assert accent["dy"] == mark["dy"]
