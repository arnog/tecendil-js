# Prototype

A prototype of a new Tengwar font in the style of the Caslon types. Tecendil
does not use it. It is on hold until a type designer has reviewed it. The name
is temporary: "Caslon" is part of a trademark, so the name of the font cannot
contain it.

- `specimen.pdf`: the repertoire, large letters, and texts next to Tengwar
  Telcontar.
- `preview.html`: type a text and see it in the prototype and in Telcontar. It
  contains a copy of both fonts, and is not updated by `build.py`.
- `TengwarPrototype.ttf`: the font.
- `build.py`: the source of the font. Every outline is drawn in this script:
  nothing comes from another font.

## Repertoire

The tengwar, the tehtar, the punctuation and the numerals of Tengwar Telcontar,
at the same code points (U+E000 to U+E07D). The font attaches and stacks the
tehtar, puts two equal curls or acutes side by side, and has kerning.

It does not have the decorated capitals of Telcontar (U+E080 and up), its
variation sequences, its contextual joins, a bold or an italic.

## Design

- The stems have the slanted flags and the bracketed serifs of a Caslon. The
  flat feet are intended.
- The curls end in a small drop. Round balls were too prominent.
- A pen model gives most strokes their width: 81 units for the thick strokes and
  32 for the thin ones, with a pen angle of 14 degrees, in an em of 1000. The
  font file has 4 units for each of these.

## Questions for the type designer

- Is the contrast right for small sizes, or are the thin strokes too thin?
- The curves come from a script. Which of them need to be redrawn by hand?
- Are the proportions of lambe, silme and esse right next to the letters with a
  stem?
- The bars of parma and quesse, and the bar of lambe, have different shapes.
  Should they be the same?
- The kerning only keeps the distance between two letters in a range. Which
  pairs need to be adjusted by eye?
- The s-hook (U+E058) has one form. Should it change with the letter before it?
- The parentheses (U+E067) follow Telcontar, but have no serifs. Do they fit?

## Build

With [uv](https://docs.astral.sh/uv/):

```bash
uv run --with fonttools==4.69.1 --with skia-pathops python build.py
```
