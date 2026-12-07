"""Which TSV file a row lives in: grouped by what the text is in the game (not by font).
Block numbers are the text-package blocks (Bnnn); code strings (Cnnnnn) have their own file."""
GROUPS = [
    ("01_pokemon_names", [0, 68, 70, 71]),                       # species names, nicknames
    ("02_pokedex", [1, 2, 3, 4, 5, 40]),                          # category, height, weight, descriptions, dex UI
    ("03_moves", [6, 7]),                                         # move names, descriptions
    ("04_items", [8, 9, 10, 11]),                                 # item names / descriptions (GS order, Gen 1 order)
    ("05_battle", [12, 13, 14, 16, 17, 38, 39, 69]),              # types, stats, status, battle menu and messages
    ("06_stadium_menus", [15, 18, 19, 21, 22, 23, 27, 28, 29, 37, 44, 45, 46, 47, 48, 51, 67]),   # hub, cups, registration, rules
    ("07_system_gb", [20, 24, 25, 26, 62, 63, 65]),               # GB carts, options, saving, battle data
    ("08_lab_pc", [30, 31, 32, 33, 34, 35, 36, 52, 64, 73]),      # Oak's lab, PC boxes, items, mail, trade
    ("09_trainers", [41, 42, 49, 72]),                            # trainer classes, trainer and gym names
    ("10_map", [43]),                                             # GB map: areas, habitat labels
    ("11_minigames", [50]),
    ("12_credits", [53]),
    ("13_lectures", [54, 55, 56]),                                # Giovanni's lectures
    ("14_quiz", [57, 58]),
    ("15_library", [59]),
    ("16_room", [60, 61]),                                        # player's room, mystery gift
    ("17_debug", [66, 74, 75]),
]
BLOCK_GROUP = {b: name for name, blocks in GROUPS for b in blocks}


def group_of(rid):
    if rid.startswith("C"): return "19_code_strings"
    b = int(rid[1:4])
    if b in BLOCK_GROUP: return BLOCK_GROUP[b]
    return "18_trainer_dialogue" if b >= 76 else "99_other"
