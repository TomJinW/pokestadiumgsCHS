"""Render Chinese glyphs in the Stadium C-font style: IA8 16x16, white fill + dark outline, 4-bit intensity + 4-bit alpha.
I = fill coverage / outline coverage, A = outline-dilated coverage (so I*A = fill coverage, like the original)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import os
SS = 8  # supersampling factor
LEVELS = int(os.environ.get("CHS_LEVELS", "5"))   # grey levels per plane (16 = unquantised)

def glyph_ia(ch, font_path, cell=(16, 16), body_px=13.0, outline_px=1.0, dx=0.0, dy=0.0, weight_font=None, em=False):
    cw, chh = cell
    big = Image.new("L", (cw * SS, chh * SS), 0)
    f = ImageFont.truetype(font_path, int(round(body_px * SS)))
    d = ImageDraw.Draw(big)
    # Every glyph sits on the font's own baseline, placed like "国" (centred in the cell); hanzi too (centring each hanzi's ink
    # box put flat ones like 一 far too high, 2026-12-06).  Ink (+ outline) that would leave the cell is moved back inside
    # (the full-width comma's tail hung below the cell and was cut off).  Hanzi are centred horizontally by their ink.
    ref = d.textbbox((0, 0), "国", font=f, anchor="ls")
    x = (cw * SS - f.getlength("国")) / 2 + dx * SS
    y = chh * SS / 2 - (ref[1] + ref[3]) / 2 + dy * SS
    ink = d.textbbox((x, y), ch, font=f, anchor="ls")
    pad = outline_px * SS
    if ink[3] + pad > chh * SS: y -= ink[3] + pad - chh * SS
    elif ink[1] - pad < 0: y += pad - ink[1]
    if not em:
        x += (cw * SS - (ink[2] - ink[0])) / 2 - ink[0]
    d.text((x, y), ch, font=f, fill=255, anchor="ls")
    return _finish(big, cw, chh, outline_px)


def _finish(big, cw, chh, outline_px):
    fill = big
    # outline = dilation of the fill by outline_px (disk), done on the supersampled mask
    r = int(round(outline_px * SS))
    size = 2 * r + 1
    dil = fill.filter(ImageFilter.MaxFilter(size if size % 2 else size + 1)) if r > 0 else fill
    def down(im): return np.asarray(im.resize((cw, chh), Image.BOX), dtype=np.float32) / 255.0
    F, D = down(fill), down(dil)
    D = np.maximum(D, F)
    A = np.clip(np.round(D * 15), 0, 15).astype(np.uint8)
    I = np.where(D > 0, np.clip(F / np.maximum(D, 1e-6), 0, 1), 0)
    Iq = np.clip(np.round(I * 15), 0, 15).astype(np.uint8)
    if LEVELS < 16:      # fewer grey levels: much better Yay0 ratio, the N64 texture filter hides the steps
        st = 15.0 / (LEVELS - 1)
        Iq = np.clip(np.round(np.round(Iq / st) * st), 0, 15).astype(np.uint8); A = np.clip(np.round(np.round(A / st) * st), 0, 15).astype(np.uint8)
    return Iq, A

def scale_ia(I, A, s):
    """bilinear scale of the two planes separately (what the N64 texture filter does)"""
    h, w = I.shape
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    Ii = Image.fromarray((I.astype(np.float32) / 15 * 255).astype(np.uint8)).resize((nw, nh), Image.BILINEAR)
    Ai = Image.fromarray((A.astype(np.float32) / 15 * 255).astype(np.uint8)).resize((nw, nh), Image.BILINEAR)
    return np.asarray(Ii, dtype=np.float32) / 255, np.asarray(Ai, dtype=np.float32) / 255

def draw_text(canvas, glyphs, x, y, scale, color=(255, 255, 255), shadow=True, advance=16):
    """canvas: float RGB array HxWx3 (0..255). glyphs: list of (I,A) uint8 arrays."""
    H, W, _ = canvas.shape
    def blit(ox, oy, col, use_I):
        for k, (I, A) in enumerate(glyphs):
            Ii, Ai = scale_ia(I, A, scale)
            gx = int(round(ox + k * advance * scale)); gy = int(round(oy))
            h, w = Ai.shape
            x0, y0 = max(gx, 0), max(gy, 0); x1, y1 = min(gx + w, W), min(gy + h, H)
            if x1 <= x0 or y1 <= y0: continue
            a = Ai[y0 - gy:y1 - gy, x0 - gx:x1 - gx][..., None]
            tint = (Ii[y0 - gy:y1 - gy, x0 - gx:x1 - gx][..., None] if use_I else 1.0) * np.array(col, dtype=np.float32)
            canvas[y0:y1, x0:x1] = tint * a + canvas[y0:y1, x0:x1] * (1 - a)
    if shadow: blit(x + 2, y + 2, (0, 0, 0), False)
    blit(x, y, color, True)


_BDF = {}
def glyph_ia_bdf(ch, bdf_path, cell=(16, 12), x0=1, outline=1, bottom_pad=0, style="cross"):   # outline=0: crisp ink only (font A)
    """Pixel-exact glyph from a BDF bitmap font (e.g. Fusion Pixel 12px): the 1-bit ink is placed bottom-flush (BDF yoff -2 -> last cell row,
    like the Japanese glyphs of font B), then a square 1 px outline is added (I=0 outline / I=15 ink, A=15 for both)."""
    from bdf_font import load_bdf, bitmap_of
    if bdf_path not in _BDF: _BDF[bdf_path] = load_bdf(bdf_path)
    g = _BDF[bdf_path].get(ord(ch)) if isinstance(ch, str) else None
    cw, chh = cell
    ink = np.zeros((chh, cw), dtype=bool)
    if g is not None:
        bm = bitmap_of(g); bottom = (chh - 1 - bottom_pad) - (g["yo"] + _BDF[bdf_path]["descent"]); top = bottom - g["h"] + 1
        for y, row in enumerate(bm):
            for x, v in enumerate(row):
                yy, xx = top + y, x0 + g["xo"] + x
                if v and 0 <= yy < chh and 0 <= xx < cw: ink[yy, xx] = True
    if style == "bold":                    # 2 px wide strokes: ink | ink shifted right by 1 (no outline)
        sh = np.zeros_like(ink); sh[:, 1:] = ink[:, :-1]; ink = ink | sh
    dil = ink.copy()
    if outline and style == "shadow":      # drop shadow only (right/bottom): left/top edges of the ink stay next to transparent texels
        p = np.pad(ink, 1); n = ink.copy()
        for dy, dx in ((0, 1), (1, 0), (1, 1)): n |= p[1 - dy:1 - dy + chh, 1 - dx:1 - dx + cw]
        dil = n; outline = 0
    for _ in range(outline):
        p = np.pad(dil, 1); n = np.zeros_like(dil)
        for dy, dx in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):          # 4-neighbour outline: lighter than the square one, neighbours stay apart
            n |= p[1 + dy:1 + dy + chh, 1 + dx:1 + dx + cw]
        dil = n
    A = np.where(dil, 15, 0).astype(np.uint8); I = np.where(ink, 15, 0).astype(np.uint8)
    return I, A
