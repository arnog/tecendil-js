"""Run with the build.py dependencies and HarfBuzz's hb-shape on PATH."""

import json
import subprocess
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont

path = Path(__file__).with_name("TengwarTelcontar-Book-3.ttf")
font = TTFont(path)
glyphs = font.getGlyphSet()


def shape(text):
    result = subprocess.check_output(["hb-shape", path, text, "--output-format=json"])
    return [item["g"] for item in json.loads(result)]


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
        for x in range(-10, outline.xMin, -15)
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
