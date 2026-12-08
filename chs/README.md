# Stadium GS (JP) 汉化构建

TSV 是唯一数据源:改 `text/*.tsv` 的 `zh` 列 → 跑 `build.py` → 得到 `../build_chs/pokestadiumgs-jp-chs.z64`。

## 构建（Windows / macOS / Linux 通用）
每次构建会在 `build_chs/` 里同时生成 ROM 和发布用的补丁：`pokestadiumgs-jp-chs.bps`、`pokestadiumgs-jp-chs-debug.bps`（BPS 格式，IPS 只能改前 16 MB 而 ROM 有 64 MB；由 `tools/make_bps.py` 生成并当场校验），以及带本次校验值的中文说明 `build_chs/README.md`（`tools/patch_readme.py`）。

只需要 Python 3 和 `pip install -r pokestadiumgsCHS/chs/requirements.txt`（Pillow、numpy、ipl3checksum），然后运行 `python pokestadiumgsCHS/chs/build.py --debug`（在哪个目录运行都可以）。
需要的输入：`baseroms/jp/baserom.z64`（日版原 ROM）、`chs/text/*.tsv`、`chs/*.bin`（已汇编好的钩子）、字体 `chs/fonts/`（思源黑体 CN、ChillReunion、Fusion Pixel BDF，授权文件在同一目录），以及 `chs/data/name_pinyin.tsv`。
只有改了 `chs/*.s` 才需要 mips-linux-gnu binutils 和 `chs/asm.sh`；`tools/library_index.py --gen`（重新生成拼音）用的是 macOS 的转换功能，只在改了名字时才需要。macOS/Linux 上也可以 `make chs`（先汇编再构建）。
不同系统的 FreeType 版本可能让字形有细微差别，所以 ROM 不保证逐字节相同，但内容一样。

```bash
# 需要带 Pillow+numpy 的 Python(这里用 ai_misc/venv),校验和库取自 ../.venv 或 pip
cd pmstgs
ai_misc/venv/bin/python pokestadiumgsCHS/chs/build.py              # 构建
ai_misc/venv/bin/python pokestadiumgsCHS/chs/build.py --identity   # 阶段2验收:不翻译时必须与原ROM逐字节一致
ai_misc/venv/bin/python pokestadiumgsCHS/chs/verify.py             # 构建后在 ares 里跑到几个画面并截图
```

## 文件
- `text/*.tsv`(按文本类别分文件,见 tools/categories.py):文本包(ROM `0x1DD8000`,331 块,20,037 条)。id 形如 `B015-0045`(块-序号)。
- `text/code_strings.tsv`:文本包之外的 781 条(代码段/数据区,原位写,不能超过 `capacity_bytes`)。
- `chs_patch.s` / `chs_patch.bin`:放在死代码 `rmonmem`(ROM `0x81C00`,vram `0x80081000`)里的字形映射钩子。
  重新汇编:`mips-linux-gnu-as -march=vr4300 -mabi=32 -EB -o chs_patch.o chs_patch.s && mips-linux-gnu-ld -EB -Ttext=0x80081000 -e chs_map_draw -o chs_patch.elf chs_patch.o && mips-linux-gnu-objcopy -O binary --only-section=.text --change-section-lma .text-0x80081000 chs_patch.elf chs_patch.bin`
- `tools/library_index.py`:资料室按名字查找的拼音分组(见下文 Library name search)。
- `tools/`:Yay0 编解码、PERS-SZP 打包、文本包解析/重建、字形渲染(字体在 `fonts/`,均为 OFL,授权见 `fonts/LICENSE-*.txt`)。

## TSV 列
`id, rom_offset, container, capacity_bytes, orig_bytes, font, confidence, orig, zh, note, status, raw_hex_if_not_lossless`
- `zh` 为空 = 不翻译(保持原文)。填了就会被编码:假名/ASCII/标点用 EUC-JP,汉字用 GB2312(EUC-CN)。`<...>` 标记、`%d`、换行(`\n`)原样保留。
- `font`:A–F(可写多个,逗号分隔);`?`/空 = 未知 → 该条用到的汉字加入**所有**字库(宁多勿缺)。
  字库:A 16x10、B 16x12、C 16x16、D 24x20、E 24x24、F 16x16 等宽。归属以 RDP 跟踪实测为准。
- 不要改 `orig`/`id`/`rom_offset`:构建时会拿 `orig` 和 ROM 当前内容核对,不一致直接报错。

## 构建做了什么
1. 编码译文,重建文本包(必须不比原来大;内部块头/偏移表重算,16 字节对齐)。
2. 按字库收集汉字 → 在原字库文件后追加:映射表(GB2312 区 72x94 项的 u16 字形序号,紧跟原 257 个字形槽)+ 新字形,
   重新 Yay0 压缩并打成 PERS-SZP。字库包变大时**整体搬到 `--font-base`**(默认 ROM `0x15337E0` 的 FF 空洞)并改写载入代码里的立即数。
3. 写入钩子,把两处 `jal 0x80046F9C`(绘字/取宽度)改指向钩子;钩子对 GB2312 汉字查每个字库自己的映射表,其余走原函数。
4. 重算 ROM 头 CRC。

## 已知限制
- 文本包可增长:超过原大小时整体向前挪(最多用掉它前面约 484KB 的 FF 空隙),并改写 ROM `0x436478` 的"数据区起始地址表"第 3 项;
  已用 +180KB 的测试验证(游戏从新位置读,画面正常)。字库包也可搬家。
- 名字 token(ぉ/ぇ):读卡带时 `chs_names.s` 在 GB→EUC 转换(0x80061310/0x800613A8)里把 token 换成中文名;写回卡带时 EUC→GB 转换 0x80061508 的入口跳到 `chs_name_rev`(chs_cache.s +0x480),把中文种类名写回 `$78 $8h $8l $80 $80 @`(鬼斯 #092、鸭嘴火龙 #126、树才怪 #185 的低位字节用 `$9l`,和 GB 汉化 2026-12-07 的改动一致:`$8l` 在日版里会读成不雅的词)、预设名写回 `$77`+日文键(原函数查不到汉字,会写成空名字)。`ai_misc/test/name_rev_check.py ROM` 用小解释器核对全部种类名/预设名。竞技场自己的种类名(B000)必须和金银汉化名一致(多边兽２型)。
- GB 画面(GB 大楼菜单、提示)的文字由 GB 叠加层(ROM 0x14B5130)里单独的渲染器画,用字库 A:它自己调用查字函数 0x80046F9C(片段 +0x20F0/+0x2118),再从字库文件直接读字形和 s5 指向的字宽表。build.py 把这两处改为调用 `chs_map_gb`(chs_cache.s +0x800):字形走缓存(按字形大小选字库 A/B/C),槽位的字宽写进 GBW(0x80133800)并让 s5 指向它,私有栈在 0x80134600。这个渲染器没有文本上下文(ctx=0),所以缓存代码写 ctx+0x4C 前要判空。
- 字库搬家的目标空洞(ROM `0x15337E0`,1MB 的 FF)靠 PI DMA 追踪确认:两组各约 2.2 万帧的随机操作共 72,844 次卡带读取、6.2 MiB,
  16 个 FF 空洞一个都没被读到。这是经验验证,不是证明(没走过的模式、对战、部分小游戏可能读到)。

## Status notes (latest)
- Width check: `build.py` warns when a translated line has more display columns than the original (kana/hanzi = 2, ASCII = 1); `--strict-width` makes it an error.
- Fonts A–F: the glyph data packed in the built ROM was decoded back and rendered (`ai_misc/test/font_sheet_built.png`); all six are legible at their cell sizes. In-game observed so far: A (minigame bubble), C/D/E (entry screens, names 阿金 / 小锯鳄 in registration screens). B and F have not been seen in-game: the text engine draws static text once, and the forced-font script `ai_misc/test/force_font.py` is flaky (the game's navigation is not repeatable in interpreter mode).
- Seven preset tokens are not placed (くらやみ, べつのみ, ポケトレ, ジプシー, だいすき, バーチャ, なみピカ): their Chinese text is 12-16 bytes, but Stadium's name field is 5 kana = 11 bytes incl. NUL, so they would overflow. They fall back to the original kana.
- Font classification: every translated row's `font` column lists the fonts it needs (2026-12-06): the fonts it was seen in plus its block rule (`data/block_fonts.tsv`, or C+D / C+D+E / D by length). The build uses the union of the column and the block rule, so a rule added later still applies; rows still `?` (untranslated) get the block rule when translated.
- Forced-font check (`ai_misc/test/force_font3.py <slot> <tag>`): overwrites the id→slot function at RAM 0x80046FE8 with `li v0,slot; jr ra`, so every text uses one font. With slot 5 (F) 任天堂杯 rendered legibly on the Stadium menu (`ai_misc/test/f3_Fz.png`). Slot 1 (B) was not observed on a screen containing translated text (navigation lands on different screens between runs), so B remains unconfirmed in-game.
- Symbols: full-width digits and Chinese punctuation (`SYM_CHARS` in build.py) are rendered from the font into every font and use private EUC rows 0xA9..0xAB, handled by `chs_sym.s` (vram 0x80081500, ROM 0x82100, called from `chs_patch.s`); ASCII digits in translations are converted to full-width. Reason: the game's own digit / "!" glyphs are narrow and proportional, so mixing them with hanzi looked uneven. Rebuild the hooks with `./asm.sh`. ASCII letters are still the game's proportional glyphs.
- Typeface: A and B are Fusion Pixel 10px (B with a 1 px outline); D is ChillReunion Sans v2.7 (SIL OFL, ai_misc/fonts_dl/chill); C and F are Source Han Sans for now (final choice at the end).
- Font E has no glyphs of its own (default since 2026-12-06): its INFO points at font D's map/glyphs/palette, +0x1C/+0x1E tell chs_cache.s to unpack D's 24x20 glyph 2 rows down into E's 24x24 slot, its original glyphs are D's (same 257 indices) padded the same way, and its width table is D's. D carries the union of D's and E's characters. Saves ~0.58 MB ROM; RAM is unchanged. `CHS_E_OWN=1` builds E's own glyphs (ChillReunion Round).
- `tools/fill_species.py` fills `zh` for rows whose whole text is a species name (data/pokemon_names.tsv) or a term in data/common_terms.tsv (241+ rows so far).
- Translations: `data/tr_*.py` (dict id -> zh) are applied to the TSVs with `tools/apply_tr.py` (`data/tr_b050.py`: minigame instructions + labels, 35 rows). Shadow copies (`<COL1,PUSH,0,0,0,N>` wrapper, also with a different `<TEX,n>` icon run) are derived automatically at build time, so they are not stored in the TSVs.

## Workflow (current)
1. Translations live in the TSVs' `zh` column. Bulk work is written as `data/tr_*.py` (dict id -> zh) and loaded with `tools/apply_tr.py`; validate first with `tools/check_tr.py` (markup identical, encodable, width). `tools/dump_rows.py` lists untranslated rows; `data/GLOSSARY.md` + `../../ai_misc/translation_brief.md` are the translator brief.
2. `build.py` -> `build_chs/pokestadiumgs-jp-chs.z64` (+ `fontsets.json`, the hanzi of each font). Checks: markup, capacity, width (warn), glyph coverage per font, name tokens, header CRC; `--identity` proves the pipeline is lossless.
3. Font sets: TSV `font` column ∪ `data/block_fonts.tsv` block rule (else C+D for strings <= 12 chars, E too if <= 8, D for long text). Font E draws with font D's glyphs, so D gets E's characters too. Species/preset name hanzi go to C, D, E. Glyphs use 5 grey levels per plane (`CHS_LEVELS`, 16 = off): about 40% smaller after Yay0, no visible loss in game. RAM is not the limit (a blank 6 MB font test still boots); ROM is (font package must fit the 1,042 KB gap).
4. `tour_check.py`: deterministic (JIT) random-walk tours of the built ROM; reports hanzi drawn in a font that lacks them and records text -> font; `classify.py --from-obs` writes the observations into the TSV font column; rebuild; repeat.
5. Verification scripts: `verify.py`, `verify_names.py`, `ai_misc/test/explore.py` (scripted deterministic screenshots + font usage), `ai_misc/test/force_font3.py` (force every text into one font slot).
- Font assignment evidence so far (tour_check / explore): menu lists and Pokemon names C; titles E; trainer dialogue D; minigame bubble A; quiz text E; species-name mini lists A and F. `data/block_fonts.tsv` encodes the block defaults (quiz, professor and data blocks D/E or C/D/E). Package size 990 KB of the 1,042 KB gap; check `build.py` output when adding hanzi.
- Open: font B never observed; real-save name-token test; real hardware; B/F glyph tuning.
- Fonts are loaded per screen: at the title/menu only C and D have records in the text context (A, B, E, F are filled in only on screens that use them). Forcing a font that is not loaded (`ai_misc/test/force_jit.py`) draws noise, so that test says nothing about B. Font B was never loaded in any tour; it only carries the name hanzi until a screen that uses it is found.
- Tags with full-width digits in the originals (`<LINE,７>`) are encoded through EUC-JP.
- Typefaces (user decision): font A = Fusion Pixel 10px (zh_hans BDF, crisp, no outline, bottom-flush; the Japanese A glyphs have no outline); font B = Fusion Pixel 12px (zh_hans BDF, crisp base + 1 px square outline, bottom-flush like the Japanese B glyphs, ink x offset 1); fonts C-F still Source Han Sans CN Bold (final choice later). BDF files in `ai_misc/fonts_dl/fusion/` (SIL OFL, `tools/Fusion-OFL.txt`); renderer `glyph_ia_bdf` in `tools/glyphs.py`, config `BDF_FONTS` in `build.py`. No extra softening: the N64 texture filter at the game's 0.9-1.45x scales already smooths it.
- Font B: Fusion Pixel 10px with a 4-neighbour 1 px outline (`CHS_BSTYLE=cross`, default), ink at x 2, bottom pad 1. The 2 px bold / no-outline variant (`CHS_BSTYLE=bold`) was tried and rejected: in battle the strokes merged into blobs. Other styles: shadow / none. Reason: the HUD draws names scaled down; 1 px strokes + 1 px outline blurred together and the outer columns of the 16x12 cell are half-swallowed by the texture filter. Font A: Fusion 10px, no outline, ink at x 1, hanzi advance 11 (`HAN_ADV`, width table entry 255 = katakana VU).
- Dex descriptions (B004/B005): text from the GB translation (gold -> B004, silver -> B005; verified: all 251 B004 rows match the Japanese gold entries and all 251 B005 rows the silver ones, compared with the `main` branch of pokegoldjpn which keeps the original Japanese), re-flowed into the Stadium's 3 lines by `tools/reflow_dex.py` (balanced, breaks after punctuation preferred, max 18 chars per line) -> `data/tr_dexflow.py`. Font rules: move names (B006) always go to B,C,D,E; dex blocks (B001, B004, B005, B040) to D,E (`data/block_fonts.tsv`). Package size is close to the 1,067,040-byte gap: check `build.py` output when adding hanzi.
- Font split (verified): the game reads each font file by its own offset (PI trace: a 24-byte PERS-SZP header read, then 4 KB chunks), not the whole package, so a font file can live in any free ROM area: its entry offset becomes `address - package start`. Default `FONT_SPLIT_DEFAULT = "A=0x3FEDFD0"` (font A, ~32 KB, in the 72 KB free tail); override with `CHS_SPLIT="A=0x...,F=0x..."`. Verified in game: the minigame bubble (font A) renders from the tail. Other free areas: 0x1D61D10..0x1DD8000 (472 KB, in front of the text package; only if the text package does not grow into it) and 0x2573DE0..0x258D000 (100 KB).
- TSV layout: `text/*.tsv` is grouped by what the text is in the game (`tools/categories.py`: 01_pokemon_names, 02_pokedex, 03_moves, 04_items, 05_battle, 06_stadium_menus, 07_system_gb, 08_lab_pc, 09_trainers, 10_map, 11_minigames, 12_credits, 13_lectures, 14_quiz, 15_library, 16_room, 17_debug, 18_trainer_dialogue, 19_code_strings), rows sorted by id. Fields with line breaks hold real newlines (quoted TSV fields); backslash is written as `\\`, tab as `\t`. The `font` column records the fonts each row needs (observed fonts ∪ block rule). `tools/regroup_tsv.py` rewrites the files into this layout.

## Glyph cache (runs the same with or without the Expansion Pak)
The full Chinese fonts would unpack to ~3.4 MB of RAM (the Japanese ones to ~0.5 MB); in the tightest scenes (scene 8 with C+D+E
or A+B loaded) a 4 MB console has only 85-92 KB free (measured on the original ROM, `ai_misc/test/mem_tour.py ... 4mb`). The game
heap is the same size with the Expansion Pak (the free-RAM meter reads the same on 4 MB and 8 MB), so RAM limits apply to every
console. So no glyph is resident: every glyph that is drawn is copied from ROM into a cache slot (user decision: one mode for
4 MB and 8 MB, no `osMemSize` check):
- Each font file in the package is only the original width table + 1 blank glyph + N cache slots + a 16-byte marker
  (`CACHE_N`: A/B/F 128, C/E 256, D 192). Even so every file is no larger than the Japanese one (E: 148 KB with 256 slots vs
  148 KB of original glyphs). The package (4.8 KB) fits the original slot (font A's file lives at the ROM tail, `FONT_SPLIT_DEFAULT`).
- N must exceed the distinct glyphs of one font drawn per frame, or the cache overwrites a slot before the RDP has drawn it
  (the text then shows other characters and keeps changing). Some screens draw far more than they show: a lecture page in the
  academy draws the whole lecture every frame (trainer-class lectures: 70-145 distinct E glyphs, measured), the library lists
  ~90-150 C glyphs; the game's own kana/ASCII glyphs use slots too.
- Hooks: `chs_map_common` (chs_patch.s) passes hanzi as key = dense map index (0..7049; chs_sym.s the symbol rows), and for the
  draw call (return address 0x800487B4) also the original mapper's result as key 7050+i. `chs_resolve` (chs_cache.s, ROM
  0x82520 / vram 0x80081928, dead rmon code) returns slot+1 (0 = blank glyph) with v1 = 0x4348; the width call maps that to the
  width entry 255 (hanzi) and keeps the original index for everything else. The draw function uses the index only to address
  the glyph (checked), so it does not care that indices are cache slots.
- `chs_resolve` keeps per font a tag/stamp table and a 512-entry hash (key & 0x1FF -> slot+1) in the dead rmon .bss
  (0x80130400, 0x820 per font: base, eviction count, tags[256], stamps[256], hash[512]; DMA buffer 0x80133500). On a miss it
  reads, into the least recently used slot, either the u16 map entry and the palette-packed glyph (hanzi/symbols) or the raw
  IA8 original glyph, from ROM (`func_8000660C`, synchronous cart-ROM PI DMA; note `func_800064FC` is the flash reader), writes
  the data cache back and clears the renderer's "texture already loaded" address (ctx+0x4C).
- Cache validity: the state is kept only while the font file has the same address AND its marker word ("CHS!", after the N
  slots) is set; a file freed and loaded again at the same address has the marker 0, so its cache is emptied (without the
  marker such a reload left blank text, e.g. "请选择GB卡带" on the GB select screen).
- ROM: per font a map (15.8 KB), the hanzi/symbol glyphs palette-packed (IA8 values -> 1/2/4 bits per pixel: every font uses
  <= 9 distinct IA8 values, so this is lossless; A 1 bit, B 2 bits, C-F 4 bits) and the 257 original glyphs raw; ~2.0 MB in
  all, in free ROM areas (the old font relocation gap 0x15337E0.., 0x1D61D10.., 0x2573DE0.., the zero padding after the text
  package, ...); a font's glyphs may be split in two pieces (INFO, 0x30 bytes per font at chs_cache.s +0x600: map, piece 1,
  piece 2, glyphs in piece 1, bytes per glyph, N, -, bits per pixel, original glyphs, palette). Little free ROM is left
  (~0.2 MB): check the "left:" line of build.py when adding hanzi.
- Look: identical to the old full fonts (all 7,883 glyphs decode byte-identical; cached slots checked in RAM in both modes).
- Limit: the cache counts evictions of slots used < ~67 ms ago per font at 0x80130404 + 0x820*slot; `ai_misc/test/mem_tour.py
  ROM SEED STEPS [4mb]` prints them (and the minimum free RAM per scene) after a random walk; `ai_misc/test/cache_stale.py`
  looks for slots tagged but blank.
- Tested in ares with and without the Expansion Pak: menus, registration, battles, lab, Pokedex, GB Tower, academy (lectures,
  quiz, battle test, library lists and controls). Free RAM on 4 MB: scene 8 C+D+E ~134 KB (27 KB before glyphs left RAM), the
  academy's lecture ~243 KB, quiz ~97 KB (the meter is meaningless while *(0x80088AD0) == 0, i.e. in scene transitions).
  Earlier designs that kept the original glyphs resident ran out of RAM in the academy: the quiz and the library controls froze
  and the battle-test screen lost a trainer portrait.

## Library name search (资料室 / 按名字查找): pinyin rows
The library's name-sorted lists are precomputed in a data archive at ROM 0x490130 (14 tables; u16 id = text row + 1, 0xFFFF
ends a row): table 0 Pokemon (also the egg-group name search), 1 moves, 6 Gold/Silver/Crystal items, 12 Red/Green/Blue/Yellow
items. `tools/library_index.py` (called by build.py) rewrites them in pinyin order; the number of rows and every table size
stay the same. The rows are ranges of pinyin initials given by the row labels in the TSV (B059-0018..0025 Pokemon,
0093..0100 moves, 0199..0207 items, e.g. "A～C"); the last item row (Japanese わ = the TMs) holds TMs and HMs and is labelled
招式 (user). `--labels` picks balanced ranges (largest row as small as possible) -> `data/tr_library_index.py` (apply with
`tools/apply_tr.py --force`); `--gen` makes `data/name_pinyin.tsv` with the macOS Mandarin->Latin transform plus first-character
fixes for polyphones (地 dì, 长 cháng, 薄 bò); run it again after renaming Pokemon, moves or items (build.py stops on a name
without pinyin). Rows now: Pokemon 25-37 entries, moves 26-36, items up to 30 (+ 招式 57/55).

## Debug build (`build.py --debug`)
Writes the normal ROM and, next to it, `pokestadiumgs-jp-chs-debug.z64` (the normal ROM is byte-for-byte the same as without `--debug`).
All debug code is `chs_debug.s` (ROM 0x82200 / vram 0x80081600, dead rmonmem, three entry points at fixed offsets):
- `+0x00` per frame, called from the main loop at 0x80007F24 (ROM 0x8B24, replacing `lui t4,0x8009; lw t4,-0x74f0(t4)`), does what
  the Japanese GameShark codes on The Cutting Room Floor ("Pokémon Stadium 2 (International)/Debug Fragments") do:
  debug display (`81088B12 0003`, `81088B16 0002`, CPU/RCP/memory meters); title-screen debug (`8112A232 0003`: C-Down changes the
  background, C-Left starts the attract battle); trainer battle select (`8112A230`) and Gym Leader Castle select, hold Z (`8112A234`).
- `+0x40` **title debug list: hold L + D-Up on "PUSH START"**. The title fragment TITL (ROM 0x10E7C0, seg 820) has a 20-item list
  (Debugger, Main Battle, Lab, POKeMON Class, Stadium Battle, GYM LEADER CASTLE, Mystery Gift, Area, Mini-Game, GB Emulator, GB Demo,
  POKeMON Presents, Cup Clear Demo, Staff Roll, Move-Teaching Machine, Mobile Stadium, Ending, Rival Demo, Move-Teaching Demo,
  Gym Clear) that it only handles while its BSS word TITL+0x1E24 is non-zero; retail code never sets it. TITL is relocated at load
  (0x801467D0 in the Japanese ROM, so the GS code `801485F7 0001` is right there; in the CHS build it moves, so a fixed address
  cannot work). TITL+0x165C is patched to `jal` the stub, which sets the word (address taken from `ra`) while L+Up is held. On A
  TITL returns `2 | item<<8 | sub<<16` and `func_80065C80` runs the item (scene changes / demos).
- `+0x80` **scene 0x0C = "Debugger"**: in retail its handler `func_800673D0` is an empty `jr ra` (hence TCRF's "hangs on a black
  screen"). The debug ROM makes it `j chs_dbg_scene`: run the tool menu DBSL (ROM 0x3570F0, seg 8F0, text block 66, returns item+1,
  0 on B), run the chosen tool fragment, repeat; B in the menu returns to the title. No retail code loads any of these fragments:

  | # | tool | fragment (tag, seg, ROM) | in ares |
  |---|------|--------------------------|---------|
  | 1 | Model Viewer | MDLV 8F1 0x357C00 | runs |
  | 2 | Screen Viewer | SCRV 8F2 0x35CAB0 | runs, B exits |
  | 3 | POKeMON Editor | PMED 8F8 0x367CD0 | runs (reads the GB cart) |
  | 4 | GB-SRAM Editor | SRED 8F9 0x36D110 | runs |
  | 5 | Ogawanoyu | 8FA 0x363110 ("Ogawa No Yu" model test) | runs, B exits |
  | 6 | AI Editor | AIED 8F7 0x365400 | runs |
  | 7 | Back Up Editor | BKED 8F3 0x35D510 (flags) | runs, B exits |
  | 8 | Creating Icon | ICMK 8F4 0x35E8A0 | runs, B exits |
  | 9 | Music Room | BGMP 8F5 0x3614A0 | runs |
  | 10 | Trainer Viewer | TRNV 8F6 0x3621A0 | runs, B exits |
  | 11 | Creating Registrate PKMN | RPME 8FB 0xD19D0 | runs |
  | 12 | Creating VS. | RCED 8FC 0x42DFE0 (text block 75) | runs (GB "carrier" cartridge tool) |
  | 13 | Message Debug | RCED 8FD 0x430F40 (text block 74) | runs |
  | 14 | Room of Legend | not in this ROM: the item does nothing | — |
  | 15 | Clock Editor | CLED 88C 0x1E39E0 | runs, B exits |
  | 16 | Item Editor | IFUL 88D 0x1E58E0 (+ libraries 880, 88A preloaded) | runs, B exits |

  Each tool runs inside its own heap mark (`func_80002B34`/`func_80002BE8`). "runs" = the tool's screen and text come up; some
  tools leave by a menu item (EXIT/QUIT) rather than B. Test script: `ai_misc/test/dbg_tools_test.py`.
Debug text is in English (no hanzi, no font space): text blocks B066/B074/B075 and the tools' own strings in
`19_code_strings` (`data/tr_debug_code.py`; the kana keyboards C00010-12, C00231-233, C00281-284 are left as they are).
Some tool screens (e.g. AI Editor parameters, the GB-SRAM dump) draw further Japanese from data tables that are not in the TSVs.
- Glyph cache ROM reads (2026-12-06): `dma` in chs_cache.s uses its own OSIoMesg (0x80133740) and message queue (0x80133780) with osEPiStartDma, not the game's PI_READ (0x8000660C). PI_READ shares one queue between all callers; with glyph reads in the text thread and the game's loads in its main thread (Pokedex list scrolling with a full Crystal save) a caller took the other's completion, returned early, and the PI manager faulted on the freed request: every ROM load stopped and the list froze.
- Pokedex name order (2026-12-06): the アイウエオじゅん table at ROM 0xA1C60 (rank -> species, read by func_80074C90; byte 0x69 is a hole) is rewritten by `tools/library_index.py dex_order` with the pinyin order of the Chinese species names; the labels say 拼音顺序.
- Glyph placement (tools/glyphs.py, 2026-12-06): every vector-font glyph sits on the font's baseline placed like 国 (hanzi centred horizontally by ink); ink + outline that would leave the cell is moved back inside. Before, hanzi were centred by their ink box (一 sat far too high) and the full-width comma hung below the 20-row cell of font D (also drawn by E).
- Glyph cache lock (2026-12-06): chs_resolve / chs_resolve_slot take a lock (a 1-message OS queue at 0x801337B0, created on first use with interrupts off) and release it at .Lret, so the text thread and the GB-screen renderer never use the cache state, BUF and the dma request at the same time. `dma` and the lock code live after INFO (+0x800 area).
