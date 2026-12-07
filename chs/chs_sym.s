# Full-width symbol rows (EUC rows 0xA9..0xAB, private: full-width digits and Chinese punctuation, see SYM_CHARS in build.py) for the Stadium JP font mapper.
# Entered from chs_map_common (chs_patch.s) for codes below the hanzi rows with t0 = code & 0x7f7f, v0 = original mapper result,
# a1 = font record. Entries 72*94 + (hi-0x29)*94 + (lo-0x21)
# of the same dense u16 map that holds the hanzi. Jumps back to chs_map_epilogue.
        .set noreorder
        .set noat
        .text
        .globl chs_sym_ext
chs_sym_ext:
        sltiu   $at, $t0, 0x2921           # rows 0x29..0x2B only (EUC 0xA9..0xAB, unused by the game): always ours
        bnez    $at, 9f
        sltiu   $at, $t0, 0x2b7f
        beqz    $at, 9f
        nop
        lh      $t5, 0($a1)
        lh      $t6, 2($a1)
        lw      $t7, 8($a1)
        multu   $t5, $t6
        mflo    $t5
        srl     $t9, $t0, 8
        addiu   $t9, $t9, -0x29
        li      $t1, 94
        multu   $t9, $t1
        mflo    $t9
        andi    $t2, $t0, 0xff
        addiu   $t2, $t2, -0x21
        addu    $t8, $t9, $t2
        addiu   $t8, $t8, 6768           # key: 72*94 + symbol index
        j       0x80081928               # chs_resolve (chs_cache.s): glyph cache
        nop
9:      j       EPI
        nop
