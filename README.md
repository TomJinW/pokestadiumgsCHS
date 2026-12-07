# Pokémon Stadium Gold & Silver (JP) — Chinese translation build

This branch holds only the Chinese (Simplified) translation. It does not rebuild the game from the decompilation: the build
reads the original Japanese ROM, rewrites its text, fonts and a few tables, inserts pre-assembled hook code (`chs/*.bin`) into
unused code space, and fixes the header checksum.

## Build (Windows / macOS / Linux)
1. Put the original Japanese ROM (big-endian .z64) at `baseroms/jp/baserom.z64`.
2. `pip install -r chs/requirements.txt` (Pillow, numpy, ipl3checksum).
3. `python chs/build.py --debug` → `build_chs/pokestadiumgs-jp-chs.z64` and `build_chs/pokestadiumgs-jp-chs-debug.z64`.

Only a change to `chs/*.s` needs the MIPS binutils (`chs/asm.sh`, mips-linux-gnu-as/ld). Details, file layout and the
translation workflow: `chs/README.md`. Fonts and their licenses (SIL OFL 1.1): `chs/fonts/`.

No ROM is included. The `orig` column of the TSVs holds the game's Japanese text for reference.
