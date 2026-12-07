# Fonts used by chs/build.py (all SIL Open Font License 1.1, licenses next to them)

| file | font | used for |
|---|---|---|
| SourceHanSansCN-Bold.otf | Source Han Sans CN Bold (Adobe) | fonts C and F (with CHS_PROD_FONTS=1), `--font-file` default |
| SourceHanSansCN-Heavy.otf | Source Han Sans CN Heavy | fonts C and F (default build) |
| ChillReunion_Sans.otf | ChillReunion Sans v2.7 (ChillType) | font D, and font E (E draws D's glyphs) |
| ChillReunion_Round.otf | ChillReunion Round v2.7 | font E's own glyphs, only with CHS_E_OWN=1 |
| fusion-pixel-10px-monospaced-zh_hans.bdf | Fusion Pixel 10px (TakWolf) | fonts A and B |

## License files (checked against the fonts' repositories, 2026-12-07)
All fonts are under the SIL Open Font License 1.1. The ROM contains bitmaps rendered from them (palette-packed glyphs); the OFL
allows bundling them with software as long as the copyright notices and the license travel with it (these files).

| file | source | notes |
|---|---|---|
| `LICENSE-SourceHanSans.txt` | https://github.com/adobe-fonts/source-han-sans `LICENSE.txt` | identical to the copy in the font package; Copyright 2014-2025 Adobe, Reserved Font Name "Source" |
| `LICENSE-ChillReunion.txt` | https://github.com/Warren2060/ChillReunion `license` (OFL-1.1) | |
| `LICENSE-ChillReunion-v2.7-package.txt` | the ChillReunion_v2.7 download | same OFL 1.1; only the copyright line and the line wrapping differ |
| `LICENSE-FusionPixel.txt` | https://github.com/TakWolf/fusion-pixel-font `LICENSE-OFL` | identical to the copy in the font package (the font) |
| `LICENSE-FusionPixel-tools-MIT.txt` | same repository, `LICENSE-MIT` | the font's build tools only, not the font |
| `LICENSE-FusionPixel-upstream-ArkPixel.txt` | https://github.com/TakWolf/ark-pixel-font `LICENSE-OFL` | upstream of Fusion Pixel: 10 px base glyphs |
| `LICENSE-FusionPixel-upstream-BoutiqueBitmap9x9.txt` | https://github.com/scott0107000/BoutiqueBitmap9x9 `OFL.txt` | upstream: 10 px hanzi supplement |
| `LICENSE-FusionPixel-upstream-Galmuri.md` | https://github.com/quiple/galmuri `ofl.md` | upstream: 10 px Korean glyphs (in the BDF, unused by the game) |

Fusion Pixel's other upstream fonts (Misaki, MisekiBitmap, BoutiqueBitmap7x7, Cubic 11) only feed its 8 px and 12 px
variants, not the 10 px file used here (fusion-pixel-font README, "许可证").
