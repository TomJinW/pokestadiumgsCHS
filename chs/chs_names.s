# Name tokens (GB Chinese hacks: pokegoldjpn) for Pokemon Stadium GS (JP).
# The GB name -> EUC converter 0x80061310 (and variant 0x800613A8) gets a 5-byte name copied from the save (+ '@'=0x50).
# $78 (o small) + species hi/lo nibble bytes + 2 reserved : Chinese species name from SPECIES_TAB (11 bytes per species)
# $77 (e small) + JP name (<=4 chars) + '@'            : Chinese name from PRESET_TAB (16-byte entries: 5-byte GB key, 11-byte value)
        .set noreorder
        .set noat
        .text
        .equ SPECIES_TAB, 0x80083500
        .equ PRESET_TAB,  0x80081200
        .globl chs_name_stub_a
chs_name_stub_a:                         # entered from 0x80061310 (its first two instructions were replaced by j + nop)
        lui     $t8, 0x8006
        j       chs_name_common
        addiu   $t8, $t8, 0x1318         # resume at 0x80061318
        .globl chs_name_stub_b
chs_name_stub_b:                         # entered from 0x800613A8
        lui     $t8, 0x8006
        j       chs_name_common
        addiu   $t8, $t8, 0x13B0         # resume at 0x800613B0
chs_name_common:
        lbu     $t0, 0($a1)
        li      $t1, 0x78
        beq     $t0, $t1, 1f
        li      $t1, 0x77
        beq     $t0, $t1, 2f
        nop
chs_name_normal:
        lbu     $v0, 0($a1)              # the two displaced instructions of the function entry
        jr      $t8
        li      $a3, 0x50
1:      lbu     $t2, 1($a1)              # species token
        lbu     $t3, 2($a1)
        andi    $t2, $t2, 0x0f
        andi    $t3, $t3, 0x0f
        sll     $t2, $t2, 4
        or      $t2, $t2, $t3
        beqz    $t2, chs_name_normal
        sltiu   $at, $t2, 252
        beqz    $at, chs_name_normal
        sll     $t4, $t2, 3
        sll     $t5, $t2, 1
        addu    $t4, $t4, $t5
        addu    $t4, $t4, $t2            # species * 11
        lui     $t5, 0x8008
        addiu   $t5, $t5, 0x3500         # SPECIES_TAB
        b       chs_name_copy
        addu    $t4, $t4, $t5
2:      lui     $t4, 0x8008              # preset token
        addiu   $t4, $t4, 0x1200         # PRESET_TAB
3:      lbu     $t5, 0($t4)
        beqz    $t5, chs_name_normal     # end of table: not a known preset
        move    $t6, $t4
        addiu   $t7, $a1, 1
4:      lbu     $t2, 0($t6)
        lbu     $t3, 0($t7)
        bne     $t2, $t3, 5f
        li      $t9, 0x50
        beq     $t2, $t9, 6f
        addiu   $t6, $t6, 1
        b       4b
        addiu   $t7, $t7, 1
5:      b       3b
        addiu   $t4, $t4, 16
6:      addiu   $t4, $t4, 5              # value follows the 5-byte key
chs_name_copy:                           # copy the NUL-terminated string at t4 to a0, return the original a0
        move    $v0, $a0
7:      lbu     $t7, 0($t4)
        sb      $t7, 0($a0)
        addiu   $t4, $t4, 1
        bnez    $t7, 7b
        addiu   $a0, $a0, 1
        jr      $ra
        nop
