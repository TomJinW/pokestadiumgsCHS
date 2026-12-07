# DEBUG BUILD ONLY (build.py --debug).  Three entry points at fixed offsets (build.py patches the call sites):
#   +0x00 chs_debug_frame  per-frame stub, called from the main loop at 0x80007F24 (ROM 0x8B24)
#   +0x40 chs_title_dbg    called from the title fragment TITL (ROM 0x10E7C0, seg 820) at +0x165C: L+Up shows its debug menu
#   +0x80 chs_dbg_scene    scene 0x0C (func_800673D0, an empty stub in the retail game): the tool menu DBSL + the tools
#
# How the debug features hang together in this ROM (reverse-engineered, see README):
#  * Scene 1 is the title (func_8006650C loads TITL).  TITL has a 20-entry debug list ("Debugger", "Main Battle", "Lab", ...)
#    that it only draws/handles when its BSS word at +0x1E24 is non-zero; nothing in the retail code sets it (the Japanese
#    GameShark code 801485F7 0001 pokes it: TITL is loaded at 0x801467D0).  On A/Start TITL returns 2 | item<<8 | sub<<16 and
#    func_80065C80 dispatches the item.  Item 0 "Debugger" sets scene 0x0C, whose handler was emptied -> black screen.
#  * The tools ("Model Viewer" ... "Item Editor", text block 66) are the FRAGMENTs DBSL (menu, seg 8F0) and one fragment per
#    tool, none of which is loaded by retail code.  chs_dbg_scene restores scene 0x0C: run DBSL, run the tool it returns, repeat;
#    B in DBSL returns to the title.
        .set noreorder
        .set noat
        .text

        .equ    OVL_LOAD,  0x80065748     # (seg code, rom start, rom end, arg) -> runs the fragment, returns its v0, frees it
        .equ    OVL_PRE,   0x800047D8     # (seg code, rom start, rom end): load without running (library fragment)
        .equ    MEM_PUSH,  0x80002B34     # (tag): heap mark
        .equ    MEM_POP,   0x80002BE8     # (tag): release back to the mark
        .equ    SET_SCENE, 0x8006585C

        .globl chs_debug_frame
chs_debug_frame:                           # what the Japanese GameShark codes do (TCRF, Pokemon Stadium 2 Debug Fragments)
        lui     $t0, 0x8009
        li      $t1, 3
        sh      $t1, -0x74ee($t0)        # 81088B12 0003 : debug display (CPU / RCP / memory meters)
        sh      $zero, -0x74ea($t0)      # 81088B16 0000: no memory line either (user, 2026-12-06; the GS code sets 0002)
        nop
        lui     $t0, 0x8013
        li      $t1, 3
        sh      $t1, -0x5dd0($t0)        # 8112A230 0003 : trainer battle select (Stadium / Gym Leader Castle, Battle Now seed)
        sh      $t1, -0x5dce($t0)        # 8112A232 0003 : title screen debug (C-Left attract, C-Down background)
        sh      $t1, -0x5dcc($t0)        # 8112A234 0003 : Gym Leader Castle battle select (hold Z)
        lui     $t4, 0x8009
        jr      $ra
        lw      $t4, -0x74f0($t4)        # the replaced load (t4 = word at 0x80088B10)

        .org    0x40
        .globl chs_title_dbg
chs_title_dbg:                             # replaces "andi t7,t6,2" at TITL+0x165C; ra = TITL+0x1664; must return t7 = t6 & 2
        lui     $t7, 0x8013
        lhu     $t7, -0x35cc($t7)        # held buttons (0x8012CA34)
        andi    $t7, $t7, 0x0820
        xori    $t7, $t7, 0x0820
        bnez    $t7, 1f                   # L + D-Up held?
        li      $t7, 1
        sw      $t7, 0x7c0($ra)          # TITL+0x1E24 = 1: debug list on (address taken from ra: TITL is relocated at load)
1:      jr      $ra
        andi    $t7, $t6, 2

        .org    0x80
        .globl chs_dbg_scene
chs_dbg_scene:
        addiu   $sp, $sp, -0x28
        sw      $ra, 0x24($sp)
        sw      $s0, 0x20($sp)
        sw      $s1, 0x1c($sp)
        move    $s0, $zero                # last choice (DBSL puts its cursor there)
.Lmenu:
        lui     $a0, 0x6473
        jal     MEM_PUSH
        ori     $a0, $a0, 0x656c          # 'dsel'
        li      $a0, 0xF0 - 0x10          # seg 8F0
        lui     $a1, 0x0035
        ori     $a1, $a1, 0x70F0
        lui     $a2, 0x0035
        ori     $a2, $a2, 0x7C00
        move    $a3, $s0
        jal     OVL_LOAD
        sw      $zero, 0x10($sp)
        move    $s0, $v0                  # 1..16 = tool, 0 = B
        lui     $a0, 0x6473
        jal     MEM_POP
        ori     $a0, $a0, 0x656c
        beqz    $s0, .Ldone
        addiu   $t0, $s0, -1
        sltiu   $at, $t0, 16
        beqz    $at, .Lmenu
        sll     $t1, $t0, 2
        sll     $t0, $t0, 3
        addu    $t0, $t0, $t1             # *12
        lui     $t1, %hi(.Ltools)
        addiu   $t1, $t1, %lo(.Ltools)
        addu    $s1, $t1, $t0
        lw      $t0, 4($s1)
        beqz    $t0, .Lmenu               # tool not in this ROM (Room of Legend)
        nop
        lui     $a0, 0x6474
        jal     MEM_PUSH
        ori     $a0, $a0, 0x6f6c          # 'dtol'
        lw      $t0, 0($s1)
        andi    $t0, $t0, 0x100
        beqz    $t0, 2f
        nop                               # Item Editor calls into seg 88A, which needs seg 880 (as the lab scene loads them)
        li      $a0, 0x80 - 0x10
        lui     $a1, 0x0016
        ori     $a1, $a1, 0x7040
        lui     $a2, 0x0016
        jal     OVL_PRE
        ori     $a2, $a2, 0xE4D0
        li      $a0, 0x8A - 0x10
        lui     $a1, 0x001D
        ori     $a1, $a1, 0xAE70
        lui     $a2, 0x001D
        jal     OVL_PRE
        ori     $a2, $a2, 0xCD60
2:      lw      $a0, 0($s1)
        andi    $a0, $a0, 0xff
        lw      $a1, 4($s1)
        lw      $a2, 8($s1)
        move    $a3, $zero
        jal     OVL_LOAD
        sw      $zero, 0x10($sp)
        lui     $a0, 0x6474
        jal     MEM_POP
        ori     $a0, $a0, 0x6f6c
        b       .Lmenu
        nop
.Ldone:
        jal     SET_SCENE
        li      $a0, 1                    # back to the title
        lw      $s1, 0x1c($sp)
        lw      $s0, 0x20($sp)
        lw      $ra, 0x24($sp)
        jr      $ra
        addiu   $sp, $sp, 0x28

        .align  2
.Ltools:   # DBSL item -> (flags | seg code, ROM start, ROM end); seg code = (seg & 0xFF) - 0x10, flag 0x100 = preload 880+88A
        .word   0xF1-0x10, 0x357C00, 0x35CAB0    #  1 Model Viewer        MDLV 8F1
        .word   0xF2-0x10, 0x35CAB0, 0x35D510    #  2 Screen Viewer       SCRV 8F2
        .word   0xF8-0x10, 0x367CD0, 0x36D110    #  3 POKeMON Editor      PMED 8F8
        .word   0xF9-0x10, 0x36D110, 0x36EC10    #  4 GB-SRAM Editor      SRED 8F9
        .word   0xFA-0x10, 0x363110, 0x365400    #  5 Ogawanoyu           8FA ("--- Ogawa No Yu GameProc() start ---")
        .word   0xF7-0x10, 0x365400, 0x367CD0    #  6 AI Editor           AIED 8F7
        .word   0xF3-0x10, 0x35D510, 0x35E8A0    #  7 Back Up Editor      BKED 8F3
        .word   0xF4-0x10, 0x35E8A0, 0x3614A0    #  8 Creating Icon       ICMK 8F4
        .word   0xF5-0x10, 0x3614A0, 0x3621A0    #  9 Music Room          BGMP 8F5
        .word   0xF6-0x10, 0x3621A0, 0x363110    # 10 Trainer Viewer      TRNV 8F6
        .word   0xFB-0x10, 0x0D19D0, 0x0D6180    # 11 Creating Registrate RPME 8FB
        .word   0xFC-0x10, 0x42DFE0, 0x430F40    # 12 Making VS           RCED 8FC (text block 75)
        .word   0xFD-0x10, 0x430F40, 0x4335A0    # 13 Message Debug       RCED 8FD (text block 74)
        .word   0, 0, 0                          # 14 Room of Legend      (no fragment in this ROM)
        .word   0x8C-0x10, 0x1E39E0, 0x1E58E0    # 15 Clock Editor        CLED 88C
        .word   0x100|(0x8D-0x10), 0x1E58E0, 0x1E6570  # 16 Item Editor IFUL 88D
