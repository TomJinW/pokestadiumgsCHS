"""Simple Yay0 encoder (greedy, hash chains) for size estimation / building. Not optimal, so sizes are an upper bound."""
import struct
def encode(data, max_chain=48):
    n = len(data); mask_bits = []; links = bytearray(); chunks = bytearray()
    head = {}; prev = [-1] * n
    def insert(i):
        if i + 3 <= n:
            k = data[i:i+3]; prev[i] = head.get(k, -1); head[k] = i
    i = 0
    flags = []
    while i < n:
        best_len = 0; best_dist = 0
        if i + 3 <= n:
            j = head.get(data[i:i+3], -1); chain = 0
            while j >= 0 and i - j <= 4096 and chain < max_chain:
                l = 0; lim = min(273, n - i)
                while l < lim and data[j + l] == data[i + l]: l += 1
                if l > best_len: best_len, best_dist = l, i - j
                if l == lim: break
                j = prev[j]; chain += 1
        if best_len >= 3:
            d = best_dist - 1
            if best_len <= 17: links += struct.pack('>H', ((best_len - 2) << 12) | d)
            else: links += struct.pack('>H', d); chunks.append(best_len - 18)
            flags.append(0)
            for k in range(best_len): insert(i + k)
            i += best_len
        else:
            flags.append(1); chunks.append(data[i]); insert(i); i += 1
    masks = bytearray()
    for k in range(0, len(flags), 32):
        w = 0
        for b in range(32):
            w <<= 1
            if k + b < len(flags): w |= flags[k + b]
        masks += struct.pack('>I', w)
    link_off = 16 + len(masks)
    chunk_off = link_off + len(links)
    return b'Yay0' + struct.pack('>III', n, link_off, chunk_off) + bytes(masks) + bytes(links) + bytes(chunks)
if __name__ == '__main__':
    import sys; sys.path.insert(0, '.')
