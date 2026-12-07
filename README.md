# 宝可梦竞技场金银（日版）简体中文汉化

> **这是一个未完成就公开的项目。** 作者已经停止开发，大部分文本、字库和程序修改已经完成并可以游玩，但还有未翻译的文本、
> 图片里的日文和没有测试到的部分。欢迎任何人接手继续完成。当前做了什么、没做什么、所有技术细节，见
> [`chs/PROJECT_STATUS.md`](chs/PROJECT_STATUS.md)。

这个分支只包含简体中文汉化本身，不需要反编译项目，也不重新编译游戏：构建脚本读取日版原 ROM，改写其中的文本、字库和几张数据表，
把事先汇编好的钩子代码（`chs/*.bin`）放进 ROM 里不使用的代码区，最后修正 ROM 头的校验和。

## 构建（Windows / macOS / Linux 通用）
1. 把日版原 ROM（大端字节序的 .z64）放到 `baseroms/jp/baserom.z64`。
2. `pip install -r chs/requirements.txt`（Pillow、numpy、ipl3checksum）。
3. `python chs/build.py --debug`，在 `build_chs/` 里生成：
   - `pokestadiumgs-jp-chs.z64`、`pokestadiumgs-jp-chs-debug.z64`（普通版、调试版 ROM）
   - `pokestadiumgs-jp-chs.bps`、`pokestadiumgs-jp-chs-debug.bps`（发布用补丁；ROM 有 64 MB，IPS 只能改前 16 MB，所以用 BPS）
   - `README.md`（给玩家的中文说明，含原 ROM 和补丁结果的校验值）

只有修改了 `chs/*.s` 才需要 MIPS 汇编工具（`chs/asm.sh`，mips-linux-gnu-as/ld）。文件结构和翻译流程见 `chs/README.md`，
字体及其授权（SIL OFL 1.1）见 `chs/fonts/`。

仓库里不包含任何 ROM。TSV 的 `orig` 列保留了游戏的日文原文，供翻译对照。

---

# Pokémon Stadium Gold & Silver (JP) — Chinese translation build

> **This project is published unfinished.** Development has stopped. Most of the text, the fonts and the code changes are done
> and the game is playable, but some text, the Japanese inside images and parts of the game are untranslated or untested.
> Anyone is welcome to continue it. What is done, what is not, and the technical details: [`chs/PROJECT_STATUS.md`](chs/PROJECT_STATUS.md)
> (Chinese).

This branch holds only the Chinese (Simplified) translation. It does not rebuild the game from the decompilation: the build
reads the original Japanese ROM, rewrites its text, fonts and a few tables, inserts pre-assembled hook code (`chs/*.bin`) into
unused code space, and fixes the header checksum.

## Build (Windows / macOS / Linux)
1. Put the original Japanese ROM (big-endian .z64) at `baseroms/jp/baserom.z64`.
2. `pip install -r chs/requirements.txt` (Pillow, numpy, ipl3checksum).
3. `python chs/build.py --debug` → in `build_chs/`: the normal and debug ROMs, BPS patches for both (the ROM is 64 MB, IPS
   cannot address past 16 MB) and a Chinese `README.md` for players with the checksums.

Only a change to `chs/*.s` needs the MIPS binutils (`chs/asm.sh`, mips-linux-gnu-as/ld). Details, file layout and the
translation workflow: `chs/README.md`. Fonts and their licenses (SIL OFL 1.1): `chs/fonts/`.

No ROM is included. The `orig` column of the TSVs holds the game's Japanese text for reference.
