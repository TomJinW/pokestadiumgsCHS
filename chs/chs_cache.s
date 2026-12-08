# On-demand glyphs, with or without the Expansion Pak.  Dead libultra rmon code (ROM 0x82520 = vram 0x80081920).
# Each font file in RAM is only the original width table + 1 blank glyph + N cache slots (built by build.py); every glyph that is
# drawn (hanzi, the full-width symbol rows, and the game's own kana/ASCII/symbol glyphs) is copied from ROM into a slot.
# chs_resolve (+0x08) is entered from chs_patch.s / chs_sym.s with t8 = key, t7 = glyph base, t5 = bytes per glyph, a1 = record,
# sp = the chs_map_common frame.  Keys: 0..7049 = the dense hanzi/symbol map index (build.py MAP_ENTRIES), 7050+i = original
# glyph i (0..256).  Lookup: a 512-entry hash (key & 0x1FF -> slot+1, checked against the tag) and a full scan behind it.
# Miss: the least recently used slot (stamp unit 2^18 CPU counts; the RDP may still draw last frame's glyphs, so N must exceed the
# glyphs of one font drawn per frame).  Hanzi/symbols: u16 map entry + palette-packed glyph from ROM; original glyphs: raw IA8
# from ROM.  Returns v0 = slot+1 (0 = no glyph: the blank glyph 0) and v1 = 0x4348 (chs_map_width uses it), directly to the
# caller of chs_map_common.
# Per-font ROM info (INFO, 0x30 bytes per font slot, written by build.py): +0 map ROM, +4 glyphs ROM (part 1), +8 part 2,
# +0xC glyphs in part 1, +0xE bytes per packed glyph, +0x10 cache slots N, +0x14 bits per pixel (1/2/4), +0x18 original glyphs ROM
# (257 x w*h raw IA8), +0x1C pad bytes above a smaller packed glyph, +0x1E its pixels (0 = slot size), +0x20 palette[16].  State lives in the dead rmon .bss (rmonmisc, 0x801303E0..0x80134600).
        .set noreorder
        .set noat
        .text
        .equ    CTX_PTR,   0x80128650     # current text context (font records at ctx + 12*slot)
        .equ    PI_READ,   0x8000660C     # (req): req+0x1C ROM, +0x20 RAM, +0x24 size; cartridge ROM (osCartRomInit), blocks until done
        .equ    WBACK,     0x80078F90     # osWritebackDCache(addr, size)
        .equ    GETCOUNT,  0x8007B2A0     # osGetCount
        .equ    STATE,     0x80130400     # 6 x 0x820: +0 glyph base, +4 evictions of recently used slots, +0x20 tags[256] (key+1),
                                          # +0x220 stamps[256], +0x420 hash[512] (slot+1)
        .equ    STRIDE,    0x820
        .equ    BUF,       0x80133500     # DMA buffer (16-aligned, 0x240 bytes = GLYPH_BUF in build.py)
        .equ    REQ,       0x80133740     # dma: OSIoMesg (0x18 bytes)
        .equ    ORIGKEY,   7050
        .equ    MQ,        0x80133780     # dma: OSMesgQueue (0x18 bytes) and its 1-message buffer (+ a receive slot)
        .equ    MQBUF,     0x801337A0
        .equ    CARTINIT,  0x80080B50     # osCartRomInit
        .equ    MQCREATE,  0x8007D9E0     # osCreateMesgQueue
        .equ    INVALD,    0x8007DA10     # osInvalDCache
        .equ    EPISTART,  0x8007D7E0     # osEPiStartDma
        .equ    RECVMESG,  0x800755B0     # osRecvMesg
        .equ    SENDMESG,  0x800753A0     # osSendMesg
        .equ    LOCKQ,     0x801337B0     # cache lock: OSMesgQueue (0x18 bytes), its 1-message buffer, and "LOCK" once created
        .equ    LOCKBUF,   0x801337C8
        .equ    LOCKMAGIC, 0x801337CC

        .globl chs_cache_unused
chs_cache_unused:                          # +0x00 (unused; offsets kept)
        jr      $ra
        nop
        .globl chs_resolve
chs_resolve:                               # +0x08
        addiu   $sp, $sp, -0x40
        sw      $s0, 0x10($sp)
        sw      $s1, 0x14($sp)
        sw      $s2, 0x18($sp)
        sw      $s3, 0x1c($sp)
        sw      $s4, 0x20($sp)
        sw      $s5, 0x24($sp)
        sw      $s6, 0x28($sp)
        sw      $s7, 0x2c($sp)
        move    $s0, $a1                  # record
        move    $s1, $t7                  # glyph base
        move    $s2, $t5                  # bytes per glyph
        move    $s3, $t8                  # key
        jal     chs_lock                  # one thread at a time in the cache (text thread, GB-screen renderer)
        nop
        lui     $t0, %hi(CTX_PTR)         # font slot: the context record whose glyph base is ours (the width hook passes a copy)
        lw      $t0, %lo(CTX_PTR)($t0)
        beqz    $t0, .Lnone
        move    $t2, $zero
1:      lw      $t1, 8($t0)
        beq     $t1, $s1, 2f
        addiu   $t2, $t2, 1
        sltiu   $at, $t2, 6
        bnez    $at, 1b
        addiu   $t0, $t0, 12
        b       .Lnone
        nop
2:
.Lslot: addiu   $t2, $t2, -1
        sll     $t3, $t2, 5
        sll     $t4, $t2, 4
        addu    $t3, $t3, $t4             # 0x30 * slot
        lui     $s4, %hi(INFO)
        addiu   $s4, $s4, %lo(INFO)
        addu    $s4, $s4, $t3             # info
        li      $t1, STRIDE
        multu   $t2, $t1
        mflo    $t3
        lui     $s5, %hi(STATE)
        addiu   $s5, $s5, %lo(STATE)
        addu    $s5, $s5, $t3             # state
        lhu     $s6, 0x10($s4)            # N
        beqz    $s6, .Lnone
        addiu   $t1, $s6, 1               # marker word after the blank glyph and the N slots (build.py appends 16 zero bytes)
        multu   $t1, $s2
        mflo    $t1
        addu    $t1, $t1, $s1
        lw      $t2, 0($t1)
        lui     $t3, 0x4348
        ori     $t3, $t3, 0x5321          # "CHS!"
        lw      $t0, 0($s5)
        bne     $t0, $s1, 1f              # other file address
        nop
        beq     $t2, $t3, 2f              # same address and marked: the cache is valid
        nop                               # (a file freed and loaded again at the same address has the marker 0)
1:      sw      $t3, 0($t1)
        sw      $s1, 0($s5)               # new file: empty the cache (stale hash entries fail the tag check)
        addiu   $t0, $s5, 0x20
        addiu   $t1, $s5, 0x220
3:      sh      $zero, 0($t0)
        addiu   $t0, $t0, 2
        bne     $t0, $t1, 3b
        nop
2:      jal     GETCOUNT
        nop
        srl     $s7, $v0, 18
        andi    $s7, $s7, 0xffff          # now
        addiu   $t9, $s3, 1               # tag = key + 1
        sw      $t9, 0x34($sp)
        andi    $t0, $s3, 0x1FF           # hash
        sll     $t0, $t0, 1
        addu    $t0, $t0, $s5
        sw      $t0, 0x3c($sp)            # hash entry address (- 0x420)
        lhu     $t0, 0x420($t0)
        beqz    $t0, 4f
        sltu    $at, $s6, $t0             # slot+1 > N: stale
        bnez    $at, 4f
        sll     $t1, $t0, 1
        addu    $t1, $t1, $s5
        lhu     $t2, 0x1e($t1)            # tags[slot] (slot+1 - 1)
        beq     $t2, $t9, .Lhit           # t0 = slot + 1
        nop
4:      move    $t0, $zero                # full scan
3:      sll     $t1, $t0, 1
        addu    $t1, $t1, $s5
        lhu     $t2, 0x20($t1)
        beq     $t2, $t9, .Lhit
        addiu   $t0, $t0, 1               # (.Lhit: t0 = slot + 1)
        bne     $t0, $s6, 3b
        nop
        # miss: victim = empty slot, else the oldest
        move    $t0, $zero
        li      $t4, -1                   # best age
        move    $t5, $zero                # best slot
4:      sll     $t1, $t0, 1
        addu    $t1, $t1, $s5
        lhu     $t2, 0x20($t1)
        beqz    $t2, 5f
        lhu     $t3, 0x220($t1)
        subu    $t3, $s7, $t3
        andi    $t3, $t3, 0xffff          # age
        slt     $at, $t4, $t3
        beqz    $at, 6f
        nop
        move    $t4, $t3
        move    $t5, $t0
6:      addiu   $t0, $t0, 1
        bne     $t0, $s6, 4b
        nop
        sltiu   $at, $t4, 12              # victim used < ~67 ms ago: it may still be on screen -> count it (state +4)
        beqz    $at, 7f
        nop
        lw      $t0, 4($s5)
        addiu   $t0, $t0, 1
        b       7f
        sw      $t0, 4($s5)
5:      move    $t5, $t0
7:      sw      $t5, 0x30($sp)            # victim slot
        addiu   $t0, $t5, 1
        multu   $t0, $s2
        mflo    $t0
        addu    $t0, $s1, $t0             # dst = base + (slot + 1) * size
        sw      $t0, 0x38($sp)
        sltiu   $at, $s3, ORIGKEY
        bnez    $at, 8f
        nop
        # original glyph: raw IA8 from ROM
        addiu   $t0, $s3, -ORIGKEY
        multu   $t0, $s2
        mflo    $t0
        lw      $a0, 0x18($s4)
        addu    $a0, $a0, $t0
        jal     dma
        move    $a1, $s2
        lw      $t0, 0x38($sp)            # copy BUF -> dst (sizes are multiples of 4)
        lui     $t1, %hi(BUF)
        addiu   $t1, $t1, %lo(BUF)
        addu    $t2, $t0, $s2
9:      lw      $t3, 0($t1)
        addiu   $t1, $t1, 4
        sw      $t3, 0($t0)
        addiu   $t0, $t0, 4
        bne     $t0, $t2, 9b
        nop
        b       .Lfilled
        nop
8:      # hanzi / symbol: map entry ROM + 2k, then the packed glyph
        lw      $a0, 0($s4)
        sll     $t0, $s3, 1
        addu    $a0, $a0, $t0
        jal     dma
        li      $a1, 2
        lui     $t0, %hi(BUF)
        lhu     $t0, %lo(BUF)($t0)
        beqz    $t0, .Lnone               # not in this font
        addiu   $t0, $t0, -1              # glyph number
        lhu     $t1, 0xC($s4)             # glyphs in part 1
        lw      $a0, 4($s4)
        sltu    $at, $t0, $t1
        bnez    $at, 1f
        nop
        subu    $t0, $t0, $t1
        lw      $a0, 8($s4)
1:      lhu     $a1, 0xE($s4)             # bytes per packed glyph
        multu   $t0, $a1
        mflo    $t0
        jal     dma
        addu    $a0, $a0, $t0
        lw      $s3, 0x38($sp)            # dst
        lbu     $t9, 0x14($s4)            # bits per pixel
        li      $t8, 1
        sllv    $t8, $t8, $t9
        addiu   $t8, $t8, -1              # mask
        li      $t7, 8
        subu    $t7, $t7, $t9             # 8 - bpp
        lui     $t6, %hi(BUF)
        addiu   $t6, $t6, %lo(BUF)
        move    $t5, $zero                # bit position
        lhu     $t0, 0x1E($s4)            # pixels per packed glyph (0 = the whole slot)
        beqz    $t0, 11f
        addu    $t4, $s3, $s2             # end
        move    $t1, $s3                  # smaller glyph (font E drawing font D's): clear the slot, then unpack at +pad
12:     sw      $zero, 0($t1)
        addiu   $t1, $t1, 4
        bne     $t1, $t4, 12b
        nop
        lhu     $t1, 0x1C($s4)            # pad bytes above the glyph
        addu    $s3, $s3, $t1
        addu    $t4, $s3, $t0
11:
10:     srl     $t0, $t5, 3
        addu    $t0, $t0, $t6
        lbu     $t0, 0($t0)
        andi    $t1, $t5, 7
        subu    $t1, $t7, $t1             # shift = 8 - bpp - (bitpos & 7)
        srlv    $t0, $t0, $t1
        and     $t0, $t0, $t8
        addu    $t0, $t0, $s4
        lbu     $t0, 0x20($t0)            # palette
        sb      $t0, 0($s3)
        addiu   $s3, $s3, 1
        bne     $s3, $t4, 10b
        addu    $t5, $t5, $t9
.Lfilled:
        lw      $a0, 0x38($sp)
        jal     WBACK
        move    $a1, $s2
        lui     $t0, %hi(CTX_PTR)
        lw      $t0, %lo(CTX_PTR)($t0)
        beqz    $t0, 1f                   # no text context (the GB-screen renderer): a store to 0x4C would crash
        nop
        sw      $zero, 0x4C($t0)          # the renderer's "texture already loaded" address: force a reload
1:
        jal     GETCOUNT
        nop
        srl     $t1, $v0, 18
        andi    $t1, $t1, 0xffff
        lw      $t0, 0x30($sp)            # slot
        sll     $t2, $t0, 1
        addu    $t2, $t2, $s5
        lw      $t3, 0x34($sp)
        sh      $t3, 0x20($t2)            # tag
        sh      $t1, 0x220($t2)           # stamp
        addiu   $t0, $t0, 1               # slot + 1
        lw      $t1, 0x3c($sp)
        sh      $t0, 0x420($t1)           # hash
        b       .Lret
        move    $v0, $t0
.Lhit:  lw      $t1, 0x3c($sp)
        sh      $t0, 0x420($t1)           # hash = slot + 1
        sll     $t1, $t0, 1
        addu    $t1, $t1, $s5
        sh      $s7, 0x21e($t1)           # stamps[slot]
        b       .Lret
        move    $v0, $t0
.Lnone: move    $v0, $zero
.Lret:  sw      $v0, 0x30($sp)
        jal     chs_unlock
        nop
        lw      $v0, 0x30($sp)
        lw      $s0, 0x10($sp)
        lw      $s1, 0x14($sp)
        lw      $s2, 0x18($sp)
        lw      $s3, 0x1c($sp)
        lw      $s4, 0x20($sp)
        lw      $s5, 0x24($sp)
        lw      $s6, 0x28($sp)
        lw      $s7, 0x2c($sp)
        addiu   $sp, $sp, 0x40            # back to the chs_map_common frame
        lw      $ra, 0x1c($sp)
        lui     $v1, 0x4348               # "result is a cache index"
        jr      $ra
        addiu   $sp, $sp, 0x20

        .org    0x480
# Name tokens back to the GB cart (GB Chinese hacks, pokegoldjpn).  chs_names.s turns $78/$77 name tokens into Chinese EUC
# names when the Stadium reads the cart; the EUC -> GB converter 0x80061508 (used when Pokemon / names are written back, e.g. the
# Lab PC) only knows kana, so a Chinese name came out empty.  Its entry jumps here: a Chinese species name (SPECIES_TAB) becomes
# the nickname token $78 $8h $8l $80 $80 '@' (GetPokemonNameForNickname), a preset name value (PRESET_TAB) becomes $77 + its
# JP key; anything else goes through the original converter.  a0 = GB destination, a1 = EUC source.
        .equ    SPECIES_TAB, 0x80083500   # 11 bytes per species (index = species), NUL-terminated EUC
        .equ    PRESET_TAB,  0x80081200   # 16-byte entries: 5-byte GB key ('@'-terminated), 11-byte EUC value; 0 ends
        .globl  chs_name_rev
chs_name_rev:                              # +0x480
        lbu     $t0, 0($a1)
        beqz    $t0, 9f                   # empty source: original
        lui     $t4, %hi(SPECIES_TAB + 11)
        addiu   $t4, $t4, %lo(SPECIES_TAB + 11)
        li      $t2, 1                    # species 1..251
1:      move    $t6, $t4
        move    $t7, $a1
2:      lbu     $t0, 0($t6)
        lbu     $t1, 0($t7)
        bne     $t0, $t1, 3f
        addiu   $t6, $t6, 1
        bnez    $t0, 2b
        addiu   $t7, $t7, 1
        li      $t0, 0x78                 # species token
        sb      $t0, 0($a0)
        srl     $t0, $t2, 4
        ori     $t0, $t0, 0x80
        sb      $t0, 1($a0)
        andi    $t0, $t2, 0x0f
        ori     $t0, $t0, 0x80
        li      $t1, 92                   # $9l instead of $8l for #092, #126, #185 (as the GB hacks' GetPokemonName:
        beq     $t2, $t1, 10f             # their $8l tokens read as unwanted words in the Japanese games)
        li      $t1, 126
        beq     $t2, $t1, 10f
        li      $t1, 185
        bne     $t2, $t1, 11f
        nop
10:     ori     $t0, $t0, 0x10
11:     sb      $t0, 2($a0)
        li      $t0, 0x80
        sb      $t0, 3($a0)
        sb      $t0, 4($a0)
        li      $t0, 0x50
        sb      $t0, 5($a0)
        jr      $ra
        move    $v0, $a0
3:      addiu   $t2, $t2, 1
        sltiu   $at, $t2, 252
        bnez    $at, 1b
        addiu   $t4, $t4, 11
        lui     $t4, %hi(PRESET_TAB)
        addiu   $t4, $t4, %lo(PRESET_TAB)
4:      lbu     $t0, 0($t4)
        beqz    $t0, 9f                   # end of the preset table
        addiu   $t6, $t4, 5
        move    $t7, $a1
5:      lbu     $t0, 0($t6)
        lbu     $t1, 0($t7)
        bne     $t0, $t1, 6f
        addiu   $t6, $t6, 1
        bnez    $t0, 5b
        addiu   $t7, $t7, 1
        li      $t0, 0x77                 # preset token + the JP key up to and including '@'
        sb      $t0, 0($a0)
        move    $t6, $t4
        addiu   $t7, $a0, 1
        li      $t1, 0x50
7:      lbu     $t0, 0($t6)
        sb      $t0, 0($t7)
        addiu   $t6, $t6, 1
        bne     $t0, $t1, 7b
        addiu   $t7, $t7, 1
        jr      $ra
        move    $v0, $a0
6:      b       4b
        addiu   $t4, $t4, 16
9:      addiu   $sp, $sp, -0x10           # the converter's two displaced instructions, then back into it
        j       0x80061510
        sw      $s2, 0xC($sp)

        .org    0x600
        .globl  INFO
INFO:   .space  6 * 0x30                  # filled by build.py

        .org    0x800
# (The GB screen first hung white with this hook: chs_resolve stored to ctx+0x4C with no text context, ctx = 0.)
# GB-screen text (GB Tower menu and messages): the fragment at ROM 0x14B5130 has its own renderer that calls the mapper
# 0x80046F9C directly (fragment +0x20F0 one-byte codes, +0x2118 two-byte codes; build.py points both at chs_map_gb) and then
# reads glyph = base + index * 16 * rows and width = s5[index] from the font file itself.  No glyph is resident any more, so
# every character goes through the cache: font by glyph size (160 = A, 192 = B, 256 = C), v0 = slot + 1, and s5 is pointed at
# GBW, where the slot's width is written (original glyph: its own width; hanzi / symbols: entry 255).
        .equ    GBW,       0x80133800     # 0x100 bytes in the dead rmonmisc .bss (after REQ)
        .equ    GBSTK,     0x80134600     # top of a private stack (0x80133900..0x80134600, end of the dead rmonmisc .bss)
        .globl  chs_map_gb
chs_map_gb:                                # +0x800.  a0 = code; caller: s3 = glyph rows, 0x68(caller sp) = glyph base
        lw      $t7, 0x68($sp)            # glyph base
        lui     $at, %hi(GBSTK)           # private stack: the cache + PI_READ need ~0x150 bytes, and how much stack the
        addiu   $at, $at, %lo(GBSTK)      # renderer's thread has is unknown
        sw      $sp, -4($at)              # caller sp (= our sp + 0x34)
        addiu   $sp, $at, -0x38
        sw      $ra, 0x2c($sp)
        sw      $a0, 0x20($sp)
        sw      $t7, 0x28($sp)
        jal     0x80046F9C                # original mapper
        nop
        sw      $v0, 0x24($sp)
        lw      $a0, 0x20($sp)
        lw      $t7, 0x28($sp)
        sll     $t5, $s3, 4               # bytes per glyph
        li      $at, 160
        beq     $t5, $at, 1f
        li      $t9, 1                    # font slot + 1: A
        li      $at, 192
        beq     $t5, $at, 1f
        li      $t9, 2                    # B
        li      $at, 256
        bne     $t5, $at, .Lgb0
        li      $t9, 3                    # C
1:      andi    $t0, $a0, 0x7f7f
        sltiu   $at, $t0, 0x2921
        bnez    $at, 4f
        sltiu   $at, $t0, 0x2b7f
        bnez    $at, 3f                   # symbol rows 0x29..0x2B
        sltiu   $at, $t0, 0x3021
        bnez    $at, 4f
        sltiu   $at, $t0, 0x777f
        beqz    $at, 4f
        srl     $t1, $t0, 8               # hanzi: key = (hi - 0x30) * 94 + lo - 0x21
        addiu   $t1, $t1, -0x30
        b       5f
        move    $t3, $zero
3:      srl     $t1, $t0, 8               # symbol: key = 72*94 + (hi - 0x29) * 94 + lo - 0x21
        addiu   $t1, $t1, -0x29
        li      $t3, 6768
5:      li      $t2, 94
        multu   $t1, $t2
        mflo    $t1
        andi    $t2, $t0, 0xff
        addiu   $t2, $t2, -0x21
        addu    $t8, $t1, $t2
        b       6f
        addu    $t8, $t8, $t3
4:      lw      $v0, 0x24($sp)            # original glyph
        sltiu   $at, $v0, 257
        beqz    $at, .Lgb0
        nop
        addiu   $t8, $v0, ORIGKEY
6:      sw      $t8, 0x18($sp)
        addiu   $sp, $sp, -0x20           # the chs_map_common-style frame chs_resolve returns through
        lui     $ra, %hi(7f)
        addiu   $ra, $ra, %lo(7f)
        b       chs_resolve_slot
        sw      $ra, 0x1c($sp)
7:      beqz    $v0, .Lgbret              # back here with sp = our frame; v0 = slot + 1
        lw      $t7, 0x28($sp)
        lw      $t8, 0x18($sp)
        addiu   $t1, $t7, -0x100          # the font file's width table
        sltiu   $at, $t8, ORIGKEY
        bnez    $at, 8f
        lbu     $t2, 0xff($t1)            # hanzi / symbol: entry 255
        lw      $t3, 0x24($sp)
        addu    $t3, $t1, $t3
        lbu     $t2, 0($t3)               # original glyph: its own width
8:      lui     $t1, %hi(GBW)
        addiu   $t1, $t1, %lo(GBW)
        addu    $t3, $t1, $v0
        sb      $t2, 0($t3)
        move    $s5, $t1                  # the caller's width table register
.Lgbret:
        lw      $ra, 0x2c($sp)
        jr      $ra
        lw      $sp, 0x34($sp)
.Lgb0:  b       .Lgbret
        move    $v0, $zero

chs_resolve_slot:                          # chs_resolve with the font slot + 1 in t9 (the GB renderer has no text context)
        addiu   $sp, $sp, -0x40
        sw      $s0, 0x10($sp)
        sw      $s1, 0x14($sp)
        sw      $s2, 0x18($sp)
        sw      $s3, 0x1c($sp)
        sw      $s4, 0x20($sp)
        sw      $s5, 0x24($sp)
        sw      $s6, 0x28($sp)
        sw      $s7, 0x2c($sp)
        move    $s0, $a1
        move    $s1, $t7
        move    $s2, $t5
        move    $s3, $t8
        sw      $t9, 0x30($sp)
        jal     chs_lock
        nop
        b       .Lslot
        lw      $t2, 0x30($sp)

dma:                                      # a0 = ROM address, a1 = size -> BUF.  Own message queue and request: the game's PI_READ
        addiu   $sp, $sp, -0x28           # (0x8000660C) shares one queue between its callers; with our glyph reads in the
        sw      $ra, 0x24($sp)            # text thread and the game's loads in its main thread (Pokedex list scrolling) a
        sw      $a0, 0x18($sp)            # caller could take the other's completion, return early, and the PI manager then
        jal     CARTINIT                  # faulted on the freed request (all ROM loading stopped)
        sw      $a1, 0x1c($sp)
        sw      $v0, 0x20($sp)            # PI handle
        lui     $a0, %hi(MQ)
        addiu   $a0, $a0, %lo(MQ)
        lui     $a1, %hi(MQBUF)
        addiu   $a1, $a1, %lo(MQBUF)
        jal     MQCREATE
        li      $a2, 1
        lui     $t0, %hi(REQ)             # OSIoMesg: +2 priority, +4 return queue, +8 RAM, +0xC ROM, +0x10 size
        addiu   $t0, $t0, %lo(REQ)
        sb      $zero, 2($t0)
        lui     $t1, %hi(MQ)
        addiu   $t1, $t1, %lo(MQ)
        sw      $t1, 4($t0)
        lui     $t1, %hi(BUF)
        addiu   $t1, $t1, %lo(BUF)
        sw      $t1, 8($t0)
        lw      $t2, 0x18($sp)
        sw      $t2, 0xC($t0)
        lw      $t2, 0x1c($sp)
        sw      $t2, 0x10($t0)
        move    $a0, $t1
        jal     INVALD
        move    $a1, $t2
        lw      $a0, 0x20($sp)
        lui     $a1, %hi(REQ)
        addiu   $a1, $a1, %lo(REQ)
        jal     EPISTART
        move    $a2, $zero                # OS_READ
        lui     $a0, %hi(MQ)
        addiu   $a0, $a0, %lo(MQ)
        lui     $a1, %hi(MQBUF + 4)
        addiu   $a1, $a1, %lo(MQBUF + 4)
        jal     RECVMESG
        li      $a2, 1                    # block
        lw      $ra, 0x24($sp)
        jr      $ra
        addiu   $sp, $sp, 0x28

chs_lock:                                  # take the cache lock: a 1-message queue holding one token (created on first use,
        addiu   $sp, $sp, -0x20           # with interrupts off so two threads cannot both create it)
        sw      $ra, 0x1c($sp)
        mfc0    $t3, $12
        li      $t0, -2
        and     $t1, $t3, $t0
        mtc0    $t1, $12
        nop
        nop
        sw      $t3, 0x18($sp)
        lui     $t0, %hi(LOCKMAGIC)
        lw      $t1, %lo(LOCKMAGIC)($t0)
        lui     $t2, 0x4C4F
        ori     $t2, $t2, 0x434B          # "LOCK"
        beq     $t1, $t2, 1f
        nop
        sw      $t2, %lo(LOCKMAGIC)($t0)
        lui     $a0, %hi(LOCKQ)
        addiu   $a0, $a0, %lo(LOCKQ)
        lui     $a1, %hi(LOCKBUF)
        addiu   $a1, $a1, %lo(LOCKBUF)
        jal     MQCREATE
        li      $a2, 1
        lui     $a0, %hi(LOCKQ)
        addiu   $a0, $a0, %lo(LOCKQ)
        move    $a1, $zero
        jal     SENDMESG                  # the token
        move    $a2, $zero
1:      lw      $t3, 0x18($sp)
        mtc0    $t3, $12
        nop
        nop
        lui     $a0, %hi(LOCKQ)
        addiu   $a0, $a0, %lo(LOCKQ)
        move    $a1, $zero
        jal     RECVMESG                  # wait for the token
        li      $a2, 1
        lw      $ra, 0x1c($sp)
        jr      $ra
        addiu   $sp, $sp, 0x20

chs_unlock:                                # give the token back
        addiu   $sp, $sp, -0x20
        sw      $ra, 0x1c($sp)
        lui     $a0, %hi(LOCKQ)
        addiu   $a0, $a0, %lo(LOCKQ)
        move    $a1, $zero
        jal     SENDMESG
        move    $a2, $zero
        lw      $ra, 0x1c($sp)
        jr      $ra
        addiu   $sp, $sp, 0x20
