# -*- coding: utf-8 -*-
"""Generate typographic 'brand content' posters for nav entries lacking a good og:image, and build covers/apps/map.json."""
import hashlib
import json
import math
import re
import urllib.parse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
APPDIR = ROOT / "covers" / "apps"
APPDIR.mkdir(parents=True, exist_ok=True)
HTML = (ROOT / "index.html").read_text(encoding="utf-8")

W, H = 1280, 720

PALETTES = [
    ((12, 18, 40), (10, 132, 255), (94, 92, 230)),
    ((24, 10, 30), (255, 55, 95), (255, 138, 0)),
    ((6, 28, 30), (48, 209, 88), (0, 199, 190)),
    ((20, 14, 6), (255, 159, 10), (255, 69, 58)),
    ((10, 16, 28), (100, 210, 255), (191, 90, 242)),
    ((16, 12, 36), (130, 100, 255), (255, 95, 162)),
]


def font(path_names, size):
    for p in path_names:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


BOLD = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeuib.ttf"]
REG = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf"]


def parse_nav():
    pat = re.compile(r"\{name:'([^']+)',\s*sample:'([^']*)',\s*short:'([^']+)',\s*url:'([^']+)'")
    return pat.findall(HTML)


def gen(name, sample, short, idx):
    seed = int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16)
    c0, c1, c2 = PALETTES[seed % len(PALETTES)]
    # diagonal gradient
    img = Image.new("RGB", (W, H), c0)
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = (x / W * 0.55 + y / H * 0.45)
            t2 = max(0.0, min(1.0, (t - 0.25) / 0.75))
            r = int(c0[0] * (1 - t2) + c1[0] * t2 * 0.9 + c2[0] * 0.1 * t2)
            g = int(c0[1] * (1 - t2) + c1[1] * t2 * 0.9 + c2[1] * 0.1 * t2)
            b = int(c0[2] * (1 - t2) + c1[2] * t2 * 0.9 + c2[2] * 0.1 * t2)
            px[x, y] = (r, g, b)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # soft glowing orbs (tech)
    orb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse([W - 520, -260, W + 260, 520], fill=c2 + (90,))
    od.ellipse([-220, H - 380, 460, H + 260], fill=c1 + (70,))
    orb = orb.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img.convert("RGBA"), orb)

    # faint grid
    for gx in range(0, W, 64):
        d.line([(gx, 0), (gx, H)], fill=(255, 255, 255, 12), width=1)
    for gy in range(0, H, 64):
        d.line([(0, gy), (W, gy)], fill=(255, 255, 255, 12), width=1)

    # giant translucent short name as visual anchor
    f_big = font(BOLD, 380)
    big = short
    bbox = d.textbbox((0, 0), big, font=f_big)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((W - tw - 40, H - th - 130), big, font=f_big, fill=(255, 255, 255, 26))

    # bottom gradient scrim
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(H // 2, H):
        a = int(200 * ((y - H // 2) / (H / 2)) ** 1.4)
        sd.line([(0, y), (W, y)], fill=(4, 6, 12, a))
    img = Image.alpha_composite(img, scrim)
    img = Image.alpha_composite(img, ov)

    # draw all foreground text/pill on a transparent layer so alpha blends correctly
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f_tag = font(BOLD, 30)
    f_title = font(BOLD, 74)
    f_sub = font(REG, 42)
    f_foot = font(REG, 24)

    tag_w = d.textbbox((0, 0), short, font=f_tag)[2] + 44
    d.rounded_rectangle([64, 56, 64 + tag_w, 110], radius=27, fill=(255, 255, 255, 42), outline=(255, 255, 255, 110), width=2)
    d.text((86, 64), short, font=f_tag, fill=(255, 255, 255, 250))

    # title
    name_y = H - 250
    d.text((64, name_y), name, font=f_title, fill=(255, 255, 255, 255))
    # sample line wrapped
    words = sample or ""
    max_w = W - 128
    line = ""
    lines = []
    for ch in words:
        if d.textlength(line + ch, font=f_sub) > max_w:
            lines.append(line)
            line = ch
        else:
            line += ch
    if line:
        lines.append(line)
    yy = name_y + 104
    for ln in lines[:2]:
        d.text((64, yy), ln, font=f_sub, fill=(255, 255, 255, 225))
        yy += 56

    d.text((64, H - 52), "悦己TV · 片源导航 · yuji.tv", font=f_foot, fill=(255, 255, 255, 150))
    img = Image.alpha_composite(img, layer)
    return img.convert("RGB")


def good_file(fn):
    try:
        p = APPDIR / fn
        if p.is_file():
            im = Image.open(p)
            return im.width >= 640
    except Exception:
        pass
    return False


def main():
    nav = parse_nav()
    old = {}
    try:
        old = json.loads((APPDIR / "map.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    KEEP = {'Wikimedia Commons', 'Blender 开源电影', 'NASA', 'Mixkit', 'Coverr', 'AdGuard Home'}
    mp = {}
    gen_n = 0
    for i, (name, sample, short, url) in enumerate(nav):
        fn = old.get(name)
        if name in KEEP and fn and (APPDIR / fn).is_file():
            mp[name] = fn
            continue
        fn2 = "app_%02d.jpg" % i
        img = gen(name, sample, short, i)
        img.save(APPDIR / fn2, "JPEG", quality=86)
        mp[name] = fn2
        gen_n += 1
    (APPDIR / "map.json").write_text(json.dumps(mp, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total:", len(mp), "generated:", gen_n, "kept og:", len(mp) - gen_n)


if __name__ == "__main__":
    main()
