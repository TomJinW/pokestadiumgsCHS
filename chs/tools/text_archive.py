"""Text archive (ROM 0x1DD8000) parse + rebuild. Archive = header(16B){0,0,total,count} + count*16B entries{off,size,0,0} + blocks.
Block = u32 N, u32 tbl_end(=8+4*(N-1)), (N-1) u32 offsets of strings 1..N-1 (relative to block start), then NUL-terminated strings."""
import struct
ROMP = "../Pocket Monsters Stadium GS (J) [!].z64"
ARCH = 0x1DD8000
def load_rom(): return open(ROMP, "rb").read()
def parse_archive(rom):
    u32 = lambda o: struct.unpack(">I", rom[o:o+4])[0]
    cnt, total = u32(ARCH + 12), u32(ARCH + 8)
    blocks = []
    for k in range(cnt):
        off, size = u32(ARCH + 0x10 + 16 * k), u32(ARCH + 0x14 + 16 * k)
        base = ARCH + off
        n = u32(base)
        starts = [u32(base + 4)] + [u32(base + 8 + 4 * i) for i in range(n - 1)]
        strs = []
        for s in starts:
            a = base + s; z = rom.find(b"\x00", a); strs.append(rom[a:z])
        used_end = base + starts[-1] + len(strs[-1]) + 1
        blocks.append({"k": k, "off": off, "size": size, "strings": strs, "tail": rom[used_end:base + size]})
    return {"total": total, "blocks": blocks, "header_extra": rom[ARCH:ARCH + 8]}
def build_block(strings):
    n = len(strings)
    tbl_end = 8 + 4 * (n - 1)
    pos = tbl_end; starts = []
    for s in strings: starts.append(pos); pos += len(s) + 1
    out = struct.pack(">II", n, tbl_end) + b"".join(struct.pack(">I", x) for x in starts[1:])
    return out + b"".join(s + b"\x00" for s in strings)
def build_archive(arch, tails=True, align=16):
    blocks = arch["blocks"]; cnt = len(blocks)
    pos = 0x10 + 16 * cnt; pos = (pos + align - 1) // align * align
    body = bytearray(); ents = []
    for b in blocks:
        data = build_block(b["strings"]) + (b["tail"] if tails else b"")
        ents.append((pos, len(data)))
        body += data
        pad = (-(pos + len(data))) % align
        body += b"\x00" * pad; pos += len(data) + pad
    total = pos
    head = arch["header_extra"] + struct.pack(">II", total, cnt)
    for off, size in ents: head += struct.pack(">IIII", off, size, 0, 0)
    head += b"\x00" * ((0x10 + 16 * cnt + align - 1) // align * align - len(head))
    return head + bytes(body)
if __name__ == "__main__":
    rom = load_rom(); arch = parse_archive(rom)
    new = build_archive(arch)
    orig = rom[ARCH:ARCH + arch["total"]]
    print("original archive %d bytes, rebuilt %d bytes, identical: %s" % (len(orig), len(new), new == orig))
    if new != orig:
        n = min(len(new), len(orig)); d = [i for i in range(n) if new[i] != orig[i]]
        print("first differing offsets:", [hex(x) for x in d[:10]], "count", len(d))
        i = d[0] if d else n
        print("orig:", orig[i-8:i+16].hex(" "), "\nnew :", new[i-8:i+16].hex(" "))
