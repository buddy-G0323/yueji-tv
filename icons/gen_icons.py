# -*- coding: utf-8 -*-
"""Generate 4 iOS-style app icon options for YUJI TV (悦己影库)."""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path(__file__).resolve().parent
S = 1024
CX = S // 2


def squircle_mask(size=S, n=5.2):
    r = size / 2.0
    yy, xx = np.mgrid[0:size, 0:size]
    x = (xx - size / 2.0) / r
    y = (yy - size / 2.0) / r
    return (np.abs(x) ** n + np.abs(y) ** n) <= 1.0


def lerp_stops(stops, t):
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        mask = (t >= p0) & (t <= p1)
        if not mask.any():
            continue
        tt = ((t[mask] - p0) / max(p1 - p0, 1e-6))[:, None]
        out[mask] = np.array(c0)[None, :] * (1 - tt) + np.array(c1)[None, :] * tt
    return out


def radial_bg(inner, outer, cy=0.44):
    yy, xx = np.mgrid[0:S, 0:S]
    d = np.sqrt(((xx - CX) / S) ** 2 + ((yy - cy * S) / S) ** 2) / 0.74
    d = np.clip(d, 0, 1)[..., None]
    a = np.array(inner, dtype=np.float32)
    b = np.array(outer, dtype=np.float32)
    return a * (1 - d) + b * d


def linear_bg(stops, angle_deg=135):
    yy, xx = np.mgrid[0:S, 0:S]
    ang = math.radians(angle_deg)
    t = (xx / S) * math.cos(ang) + (yy / S) * math.sin(ang)
    t = (t - t.min()) / (t.max() - t.min())
    return lerp_stops(stops, t)


def to_img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')


def round_tri(draw, cx, cy, w, h, fill, rc=26):
    pts = [(cx - w * 0.5, cy - h * 0.5), (cx - w * 0.5, cy + h * 0.5), (cx + w * 0.52, cy)]
    draw.polygon(pts, fill=fill)
    for px, py in pts:
        draw.ellipse([px - rc, py - rc, px + rc, py + rc], fill=fill)


def apply_mask(img):
    m = squircle_mask()
    alpha = Image.fromarray((m * 255).astype('uint8'), 'L')
    img.putalpha(alpha)
    return img


def add_embed_highlight(img, rgba=(255, 255, 255, 36), inset=10, width=6):
    """Inner thin highlight border near squircle edge."""
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([inset, inset, S - inset, S - inset], outline=rgba, width=width)
    img.alpha_composite(ov)
    return img


def icon_glass(img, top_alpha=34):
    """Soft glass sheen across the top 40%."""
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([-S * 0.35, -S * 0.72, S * 1.35, S * 0.42], fill=(255, 255, 255, top_alpha))
    ov = ov.filter(ImageFilter.GaussianBlur(46))
    img.alpha_composite(ov)
    return img


def make_A():
    """Amber Noir — black radial + thin gold ring + gold play."""
    img = to_img(radial_bg((40, 40, 49), (4, 4, 6)))
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = 372
    d.ellipse([CX - r, CX - r, CX + r, CX + r], outline=(233, 178, 86, 255), width=22)
    round_tri(d, CX + 14, CX, 330, 380, (247, 193, 98, 255), rc=30)
    # faint inner glow triangle
    d2 = ImageDraw.Draw(ov)
    img.alpha_composite(ov)
    return apply_mask(img)


def make_B():
    """tvOS Minimal — pure black + white ring & play."""
    img = to_img(radial_bg((18, 18, 22), (0, 0, 0), cy=0.5))
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = 340
    d.ellipse([CX - r, CX - r, CX + r, CX + r], outline=(255, 255, 255, 255), width=46)
    round_tri(d, CX + 20, CX, 280, 320, (255, 255, 255, 255), rc=24)
    img.alpha_composite(ov)
    return apply_mask(img)


def make_C():
    """Sunset Prism — purple/red/orange gradient + white play."""
    img = to_img(linear_bg([(0.0, (118, 62, 208)), (0.5, (226, 62, 92)), (1.0, (255, 152, 62))], 135))
    img = icon_glass(img, 40)
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    round_tri(d, CX + 14, CX, 360, 410, (255, 255, 255, 250), rc=30)
    img.alpha_composite(ov)
    return apply_mask(img)


def make_D():
    """Ocean Glass — blue/teal gradient + glassy white play."""
    img = to_img(linear_bg([(0.0, (8, 78, 232)), (0.55, (0, 172, 255)), (1.0, (48, 224, 170))], 135))
    img = icon_glass(img, 44)
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # subtle outer ring
    r = 372
    d.ellipse([CX - r, CX - r, CX + r, CX + r], outline=(255, 255, 255, 70), width=16)
    round_tri(d, CX + 14, CX, 340, 390, (255, 255, 255, 250), rc=30)
    img.alpha_composite(ov)
    return apply_mask(img)


def font(size):
    for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def main():
    makers = [("A", "黑金琥珀 · Amber Noir", make_A),
              ("B", "tvOS 极简 · Pure Black", make_B),
              ("C", "暮色霓虹 · Sunset Prism", make_C),
              ("D", "深海玻璃 · Ocean Glass", make_D)]
    imgs = {}
    for key, name, fn in makers:
        im = fn()
        im.save(OUT / f"option_{key}.png")
        imgs[key] = im
        print("saved", f"option_{key}.png")

    # preview board
    W, H = 1760, 560
    board = Image.new('RGBA', (W, H), (13, 13, 16, 255))
    d = ImageDraw.Draw(board)
    tile = 330
    gap = 38
    x = (W - (tile * 4 + gap * 3)) // 2
    y = 56
    for key, name, _ in makers:
        ic = imgs[key].resize((tile, tile), Image.LANCZOS)
        board.alpha_composite(ic, (x, y))
        f = font(27)
        label = f"{key}  {name}"
        tw = d.textlength(label, font=f)
        d.text((x + (tile - tw) / 2, y + tile + 28), label, fill=(235, 235, 240, 255), font=f)
        x += tile + gap
    board.convert('RGB').save(OUT / "preview.png")
    print("saved preview.png")


if __name__ == "__main__":
    main()
