"""Shared helpers for the Stadium GS (JP) Chinese build: Yay0, PERS-SZP, glyph rendering, ROM patch utilities."""
import os, struct, sys

_TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _TOOLS)
from yay0_enc import encode as yay0_encode  # noqa: E402
from glyphs import glyph_ia, glyph_ia_bdf  # noqa: E402


def u32(b, o): return struct.unpack(">I", b[o:o + 4])[0]
def p32(v): return struct.pack(">I", v)


def yay0_decode(d, base):
    assert d[base:base + 4] == b"Yay0"
    size, link_off, chunk_off = struct.unpack(">III", d[base + 4:base + 16])
    mask_p, link_p, chunk_p = base + 16, base + link_off, base + chunk_off
    out = bytearray(); bits = mask = 0
    while len(out) < size:
        if mask == 0:
            bits = u32(d, mask_p); mask_p += 4; mask = 0x80000000
        if bits & mask:
            out.append(d[chunk_p]); chunk_p += 1
        else:
            link = struct.unpack(">H", d[link_p:link_p + 2])[0]; link_p += 2
            dist, cnt = link & 0xFFF, link >> 12
            if cnt == 0: cnt = d[chunk_p] + 18; chunk_p += 1
            else: cnt += 2
            s = len(out) - (dist + 1)
            for _ in range(cnt): out.append(out[s]); s += 1
        mask >>= 1
    return bytes(out[:size])


def pers_unpack(blob):
    assert blob[:8] == b"PERS-SZP"
    hdr = u32(blob, 8)
    return yay0_decode(blob, hdr)


def pers_pack(data, align=16):
    body = yay0_encode(data)
    blob = b"PERS-SZP" + p32(0x18) + p32(len(data)) + p32(len(data)) + p32(0) + body
    return blob + b"\x00" * ((-len(blob)) % align)


def lui_addiu_patch(rom, off_lui, off_addiu, value):
    """Rewrite the immediates of a lui/addiu pair (register fields are kept)."""
    hi = ((value + 0x8000) >> 16) & 0xFFFF
    lo = value & 0xFFFF
    l = u32(rom, off_lui); a = u32(rom, off_addiu)
    assert l >> 26 == 0x0F and a >> 26 == 0x09, "unexpected instructions at %X/%X" % (off_lui, off_addiu)
    rom[off_lui:off_lui + 4] = p32((l & 0xFFFF0000) | hi)
    rom[off_addiu:off_addiu + 4] = p32((a & 0xFFFF0000) | lo)


def jal_target(rom, off, target):
    old = u32(rom, off)
    assert old >> 26 == 3, "not a jal at %X" % off
    rom[off:off + 4] = p32(0x0C000000 | ((target >> 2) & 0x03FFFFFF))
