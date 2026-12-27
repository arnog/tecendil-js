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
- `TengwarTelcontar-Book-3.ttf` and `TengwarTelcontar-Book-3.woff2` are the
  modified font. Tecendil uses the WOFF2 file.
- `build.py` makes the modified font from the unmodified font.

Change of 2026-12-27: the marks above the numerals are attached to them. In the
unmodified font, a dotted circle follows each digit of a decimal number.

Also on 2026-12-27, added contextual s-hooks for decorated letters
([#113](https://github.com/arnog/tecendil-js/issues/113)). For example,
U+E080 U+E058 (“Ts”) now joins at the baseline. U+E082 U+E058 joins at
the top of the stem. As with lowercase letters, intervening vowel marks
do not break the join.

To build the modified font, with [uv](https://docs.astral.sh/uv/):

```bash
cd fonts/telcontar
uv run --with fonttools==4.69.1 --with brotli python build.py
```

With HarfBuzz (`hb-shape`) on PATH, run `test_hooks.py` in the same Python
environment to check the joins in the generated TTF.
