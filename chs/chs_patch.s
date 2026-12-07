# Chinese glyph lookup hooks for Pokemon Stadium GS (JP). Placed in dead libultra code (rmonmem, vram 0x80081000).
# Replaces the two calls to the code->glyph-index mapper 0x80046F9C:
#   chs_map_draw  (vram 0x80081000)  <- jal at ROM 0x493AC (glyph draw, record ptr saved at 0x90($sp))
#   chs_map_width (vram 0x80081008)  <- jal at ROM 0x47CD0 (glyph width, record ptr saved at 0x18($sp))
# For GB2312 hanzi codes (JIS 0x3021..0x777E) the index comes from a dense u16 map stored in the font file right after
# its 257 original glyph slots: map = glyphs + 257*w*h, entry = ((hi-0x30)*94 + (lo-0x21)).
        .set noreorder
        .set noat
        .text
        .globl chs_map_draw
chs_map_draw:
        j       chs_map_common
        lw      $a1, 0x90($sp)
        .globl chs_map_width
chs_map_width:
        addiu   $sp, $sp, -0x20
        sw      $ra, 0x1c($sp)
        jal     chs_map_common
        lw      $a1, 0x38($sp)
        lw      $ra, 0x1c($sp)
        lui     $at, 0x4348
        bne     $v1, $at, 1f             # not a glyph-cache index: the original width index
        addiu   $sp, $sp, 0x20
        beqz    $v0, 1f
        nop
        li      $v0, 255                 # hanzi: width table entry 255 (katakana VU, practically unused); build.py sets it per font
1:      jr      $ra
        nop
chs_map_common:                          # a0 = code, a1 = font record -> v0 = glyph index
        addiu   $sp, $sp, -0x20
        sw      $ra, 0x1c($sp)
        sw      $a1, 0x18($sp)
        sw      $a0, 0x14($sp)
        jal     0x80046F9C               # original mapper (kana, ascii, symbols)
        nop
        lw      $a0, 0x14($sp)
        lw      $a1, 0x18($sp)
        andi    $t0, $a0, 0x7f7f
        sltiu   $at, $t0, 0x3021
        bnez    $at, 3f                  # below the hanzi rows: symbol rows (see chs_sym.s)
        sltiu   $at, $t0, 0x777f
        beqz    $at, 2f
        nop
        lh      $t5, 0($a1)              # cell width
        lh      $t6, 2($a1)              # cell height
        lw      $t7, 8($a1)              # glyph array
        multu   $t5, $t6
        mflo    $t5                      # bytes per glyph
        srl     $t9, $t0, 8
        addiu   $t9, $t9, -0x30
        li      $t1, 94
        multu   $t9, $t1
        mflo    $t9
        andi    $t2, $t0, 0xff
        addiu   $t2, $t2, -0x21
        j       0x80081928               # chs_resolve (chs_cache.s): glyph cache, key = dense map index
        addu    $t8, $t9, $t2
        .globl chs_map_epilogue
2:
chs_map_epilogue:                        # v0 = original glyph index; the draw call gets it through the glyph cache too
        lw      $ra, 0x1c($sp)
        lui     $at, 0x8004
        ori     $at, $at, 0x87B4         # return address of the glyph draw call (0x800487AC)
        bne     $ra, $at, 1f
        sltiu   $at, $v0, 257
        beqz    $at, 1f
        lw      $a1, 0x18($sp)           # font record
        lh      $t5, 0($a1)
        lh      $t6, 2($a1)
        lw      $t7, 8($a1)
        multu   $t5, $t6
        mflo    $t5
        j       0x80081928
        addiu   $t8, $v0, 7050           # key of original glyph v0
1:      move    $v1, $zero
        jr      $ra
        addiu   $sp, $sp, 0x20
3:      j       0x80081500               # chs_sym_ext (chs_sym.s)
        nop
