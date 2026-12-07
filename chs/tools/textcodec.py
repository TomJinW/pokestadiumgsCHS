"""Decode the game's mixed text encoding back to Unicode: EUC-JP kana/symbols, GB2312 hanzi (rows B0-F7), private symbol rows A9-AB (SYM_CHARS)."""
SYM_CHARS = "０１２３４５６７８９，。、！？：；（）～…—·“”‘’《》【】「」『』％＋－＝×÷＆＊／＃"


def decode_game(raw):
    out = []; i = 0
    while i < len(raw):
        b = raw[i]
        if b < 0x80: out.append(chr(b)); i += 1; continue
        if i + 1 >= len(raw): break
        pair = raw[i:i + 2]; i += 2
        if 0xA9 <= b <= 0xAB:
            k = (b - 0xA9) * 94 + pair[1] - 0xA1
            out.append(SYM_CHARS[k] if 0 <= k < len(SYM_CHARS) else "?")
        elif 0xB0 <= b <= 0xF7:
            try: out.append(pair.decode("gb2312"))
            except Exception: out.append("?")
        else:
            try: out.append(pair.decode("euc-jp"))
            except Exception: out.append("?")
    return "".join(out)
