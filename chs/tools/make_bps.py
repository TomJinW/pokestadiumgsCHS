#!/usr/bin/env python3
"""BPS patches (beat format, https://www.romhacking.net/documents/746/).

IPS cannot address past 16 MB, and the Stadium ROM is 64 MB with changes up to its end, so the release patches are BPS:
they also carry the CRC32 of the original ROM, of the patched ROM and of the patch, so a wrong base ROM is refused by
Floating IPS (Flips) and Rom Patcher JS.

  python make_bps.py ORIGINAL PATCHED OUT.bps
"""
import sys, zlib


def _num(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def make(src, dst, metadata=b""):
    """BPS patch turning src into dst: SourceRead for unchanged runs, TargetRead (literal) for changed ones."""
    import numpy as np
    out = bytearray(b"BPS1") + _num(len(src)) + _num(len(dst)) + _num(len(metadata)) + metadata
    n = len(dst); m = min(len(src), n)
    diff = np.ones(n, dtype=bool)
    diff[:m] = np.frombuffer(src, np.uint8, m) != np.frombuffer(dst, np.uint8, m)
    idx = np.flatnonzero(diff)
    MERGE = 8                                       # a short unchanged gap is cheaper inside a literal run
    runs = []                                       # [start, end) of changed bytes, gaps < MERGE merged
    if len(idx):
        cut = np.flatnonzero(np.diff(idx) > MERGE)
        starts = np.concatenate(([idx[0]], idx[cut + 1])); ends = np.concatenate((idx[cut] + 1, [idx[-1] + 1]))
        runs = list(zip(starts.tolist(), ends.tolist()))
    i = 0
    for a, b in runs:
        if a > i: out += _num(((a - i - 1) << 2) | 0)              # SourceRead (unchanged)
        out += _num(((b - a - 1) << 2) | 1) + dst[a:b]             # TargetRead (changed bytes)
        i = b
    if i < n: out += _num(((n - i - 1) << 2) | 0)
    out += zlib.crc32(src).to_bytes(4, "little") + zlib.crc32(dst).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    return bytes(out)


def _read(p, i):
    n = 0; shift = 1
    while True:
        x = p[i]; i += 1
        n += (x & 0x7F) * shift
        if x & 0x80: return n, i
        shift <<= 7
        n += shift


def apply(src, patch):
    """Apply a BPS patch (all four actions); checks the three CRCs."""
    assert patch[:4] == b"BPS1", "not a BPS patch"
    assert zlib.crc32(patch[:-4]) == int.from_bytes(patch[-4:], "little"), "patch CRC mismatch"
    assert zlib.crc32(src) == int.from_bytes(patch[-12:-8], "little"), "source CRC mismatch (wrong base ROM)"
    i = 4
    ssize, i = _read(patch, i); tsize, i = _read(patch, i); msize, i = _read(patch, i); i += msize
    assert ssize == len(src)
    dst = bytearray(tsize); o = 0; srel = trel = 0
    end = len(patch) - 12
    while i < end:
        d, i = _read(patch, i); act, ln = d & 3, (d >> 2) + 1
        if act == 0: dst[o:o + ln] = src[o:o + ln]
        elif act == 1: dst[o:o + ln] = patch[i:i + ln]; i += ln
        else:
            off, i = _read(patch, i); off = (-1 if off & 1 else 1) * (off >> 1)
            if act == 2:
                srel += off; dst[o:o + ln] = src[srel:srel + ln]; srel += ln
            else:
                trel += off
                for k in range(ln): dst[o + k] = dst[trel + k]
                trel += ln
        o += ln
    assert zlib.crc32(dst) == int.from_bytes(patch[-8:-4], "little"), "target CRC mismatch"
    return bytes(dst)


if __name__ == "__main__":
    a, b = open(sys.argv[1], "rb").read(), open(sys.argv[2], "rb").read()
    p = make(a, b)
    assert apply(a, p) == b
    open(sys.argv[3], "wb").write(p)
    print("%s: %d bytes" % (sys.argv[3], len(p)))
