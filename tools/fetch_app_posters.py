# -*- coding: utf-8 -*-
"""Patch NAV sample texts into index.html and fetch representative posters (og:image / apple-touch-icon) for each nav entry."""
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "index.html"
APPDIR = ROOT / "covers" / "apps"
APPDIR.mkdir(parents=True, exist_ok=True)

SAMPLES = {
    '央视频': '央视春晚 · 新闻联播 · 4K 纪录片',
    '央视网': '新闻联播 · 焦点访谈 · 纪录片',
    '1905 电影网': '经典老电影 · 佳片有约',
    '咪咕视频': 'TVB 港剧 · 体育赛事',
    '学习强国': '正版影视 · 纪录片 · 公开课',
    '国家公共文化云': '文化馆公开课 · 群众文艺',
    '哔哩哔哩': '纪录片 · 番剧 · 知识区',
    '腾讯视频': '热播剧 · 电影 · 短剧',
    '爱奇艺': '迷雾剧场 · 电影 · 动漫',
    '优酷': '港剧 · 电影 · 综艺',
    '芒果TV': '乘风破浪 · 大侦探 · 综艺',
    '搜狐视频': '美剧 · 老剧免费看',
    '风行视频': '免费电影 · 剧集',
    'PP视频': '免费老片 · 剧集',
    '乐视视频': '经典剧集 · 电影',
    'AcFun': '动漫 · 弹幕 · 影视',
    '西瓜视频': '经典影视 · 短剧',
    '抖音': '短剧 · 影视切片 · 直播',
    '快手': '短剧 · 直播 · 生活',
    '国家中小学智慧教育平台': '中小学课程 · 科普',
    '中国大学MOOC': '高校公开课 · 考研',
    '学堂在线': '高校公开课',
    'Wikimedia Commons': '公有领域老电影 · CC 影视',
    'Blender 开源电影': 'Big Buck Bunny · Sintel',
    'NASA': '太空探索 · 航天影像',
    'NFB 加拿大国家电影局': '加拿大短片 · 纪录片',
    'Plex 免费影视': '免费电影 · 直播频道',
    'Pluto TV': '免费频道 · 直播',
    'The Roku Channel': '免费影视 · 原创',
    'Kanopy': '艺术电影 · 独立电影',
    'Hoopla': '影视 · 有声书 · 漫画',
    'Internet Archive': '公共领域电影档案',
    'Tubi': '广告免费大片库',
    'YouTube': 'Free with ads 电影',
    'Pexels 视频': '免费 4K 实拍素材',
    'Pixabay 视频': 'CC0 视频素材',
    'Mixkit': '免费片头 · 模板',
    'Coverr': '免费背景视频',
    '工信部 ICP 备案查询': '查备案 · 验真伪',
    '腾讯网址安全检测': '查链接 · 防诈骗',
    'VirusTotal': '多引擎病毒扫描',
    '12377 违法不良信息举报': '违法不良信息举报',
    '国家版权局': '侵权盗版举报 · 剑网行动',
    '12321 举报中心': '不良应用举报',
    '国家反诈中心': '可疑 App 查验',
    'AdGuard Home': '家庭网络过滤 · 自建黑名单',
}

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
      "Accept-Language": "zh-CN,zh;q=0.9", "Accept-Encoding": "identity"}


def patch_samples():
    html = HTML.read_text(encoding="utf-8")
    n = 0
    for name, sample in SAMPLES.items():
        old = "{name:'%s'," % name
        new = "{name:'%s', sample:'%s'," % (name, sample)
        if old in html and ("sample:'%s'" % sample) not in html:
            html = html.replace(old, new, 1)
            n += 1
    HTML.write_text(html, encoding="utf-8")
    print("patched samples:", n)


def parse_nav():
    html = HTML.read_text(encoding="utf-8")
    return re.findall(r"\{name:'([^']+)',\s*sample:'[^']*',\s*short:'[^']+',\s*url:'([^']+)'", html)


PATTERNS = [
    r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["\'][^>]+content=["\']([^"\']+)["\']',
    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["\']',
    r'<link[^>]+rel=["\'][^"\']*apple-touch-icon[^"\']*["\'][^>]+href=["\']([^"\']+)["\']',
    r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\'][^"\']*apple-touch-icon',
]


def extract_img(html, base):
    for pat in PATTERNS:
        m = re.search(pat, html, re.I)
        if m:
            u = urllib.parse.urljoin(base, m.group(1).strip())
            if u.startswith("http"):
                return u
    return None


def fetch(name, url, idx):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=9) as r:
            raw = r.read(350000)
        html = raw.decode("utf-8", errors="ignore")
        img = extract_img(html, url)
        if not img:
            return (name, None, "no image meta")
        ir = urllib.request.Request(img, headers={**UA, "Referer": url, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
        with urllib.request.urlopen(ir, timeout=10) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if "image" not in ctype.lower():
                return (name, None, "not image: " + ctype)
            data = resp.read(4_000_000)
        im = Image.open(io.BytesIO(data))
        if im.width < 120:
            return (name, None, "too small %dx%d" % (im.size))
        im = im.convert("RGB")
        if max(im.size) > 1280:
            sc = 1280.0 / max(im.size)
            im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        fn = "app_%02d.jpg" % idx
        im.save(APPDIR / fn, "JPEG", quality=84)
        return (name, fn, "%dx%d" % im.size)
    except Exception as e:
        return (name, None, type(e).__name__ + ":" + str(e)[:40])


def main():
    patch_samples()
    nav = parse_nav()
    print("nav entries:", len(nav))
    results = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch, name, url, i) for i, (name, url) in enumerate(nav)]
        for i, f in enumerate(futs):
            name, fn, info = f.result()
            results[name] = fn
            print(("OK  " if fn else "FAIL"), name, info)
    mp = {k: v for k, v in results.items() if v}
    (APPDIR / "map.json").write_text(json.dumps(mp, ensure_ascii=False, indent=1), encoding="utf-8")
    print("posters ok:", len(mp), "/", len(nav))


if __name__ == "__main__":
    main()
