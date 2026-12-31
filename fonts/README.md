# Fonts

The fonts that were modified for [Tecendil](https://www.tecendil.com), with
their sources. They are not covered by the MIT license of this repository: each
directory has its own license.

## Tengwar Telcontar

Copyright (c) 2005-2022 by Johan Winge, 2009-2022 J. 'Mach' Wust. Distributed
under the terms of the GNU General Public License, see
[telcontar/COPYING](telcontar/COPYING). The original project is at
[freetengwar.sourceforge.net](http://freetengwar.sourceforge.net/).

- `TengwarTelcontar-Book.ttf` is the unmodified font.
- `TengwarTelcontar-Book-5.ttf` and `TengwarTelcontar-Book-5.woff2` are the
  modified font. Tecendil uses the WOFF2 file.
- `build.py` makes the modified font from the unmodified font.

Change of 2026-12-27: the marks above the numerals are attached to them. In the
unmodified font, a dotted circle follows each digit of a decimal number.

Also on 2026-12-27, added contextual s-hooks for decorated letters
([#113](https://github.com/arnog/tecendil-js/issues/113)). For example,
U+E080 U+E058 (“Ts”) now joins at the baseline. U+E082 U+E058 joins at
the top of the stem. As with lowercase letters, intervening vowel marks
do not break the join.

Change of 2026-12-30: the marks below the numerals are attached to them also,
such as the dot that indicates a base-12 number.
U+030A after a numeral is a ring above, for the tens digit of a base-10 number.

The modified font connects nine decorated letters to the same following lowercase
letters as their ordinary forms. Open [the specimen](telcontar/specimen.html)
locally to compare the generated WOFF2 with the original TTF.

Tecendil uses these font-specific variation sequences. The font consumes
them in the OpenType `ccmp` feature before contextual shaping. A reader
that ignores the selector sees the previous fallback character.

| Sequence | Form |
| --- | --- |
| U+E058 U+FE00 | Looped s-hook, using Telcontar’s crossed forms for both loop directions |
| U+E058 U+FE01 | Lifted s-hook, joining the top of lambe |
| U+E058 U+FE02 | Low swash s-hook |
| U+E04B U+FE00 | Right hook below, mirrored from the left hook |
| U+E066 U+FE00 | Inverted question mark |
| U+E069 U+FE00 | Wide single dash |

The join follows the available stem. For example, a lifted hook after
tinco uses the baseline, and a swash after calma uses the high join.

To build the modified font, with [uv](https://docs.astral.sh/uv/):

```bash
cd fonts/telcontar
uv run --with fonttools==4.69.1 --with brotli python build.py
```

With HarfBuzz (`hb-shape`) on PATH, run `test_hooks.py` in the same Python
environment to check the joins in the generated TTF.

## Tengwar Artano

By Shankar Sivarajan, based on glyphs from Tengwar Annatar Italic, by Johan
Winge. The original project is at
[github.com/shankarsivarajan/TengwarArtano](https://github.com/shankarsivarajan/TengwarArtano).

- `TengwarArtano.woff2` is the unmodified font.
- `TengwarArtano-2.woff2` is the modified font. Tecendil uses this file.
- `build.py` makes the modified font from the unmodified font.

Change of 2026-12-30: added a ring above (U+030A), for the tens digit of a
base-10 number.
