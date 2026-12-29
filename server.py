# -*- coding: utf-8 -*-
"""悦己影库 - 轻量 4K 媒体门户（零第三方依赖）"""
import datetime
import json
import mimetypes
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = 8099
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".ts", ".avi", ".webm", ".m2ts", ".flv", ".rmvb", ".wmv"}

# 默认媒体目录（可在 dirs.txt 中每行追加一个目录）
DEFAULT_DIRS = [
    r"D:\Media\4KDemo",
    r"D:\Users\buddy-1\Media\4K片库",
    r"D:\Users\buddy-1\Media\电影",
    r"D:\Users\buddy-1\Media\剧集",
]

# 演示片友好标题映射
TITLE_MAP = {
    "mountain_4k": ("群山航拍", "4K 自然风光 · Pexels 免费授权"),
    "robot_4k": ("机械漫游", "4K 科幻影像 · Pexels 免费授权"),
    "city_4k": ("城市航拍", "4K 城市纪实 · Pexels 免费授权"),
    "群山航拍 4K": ("群山航拍", "4K 自然风光 · Pexels 免费授权"),
    "机械漫游 4K": ("机械漫游", "4K 科幻影像 · Pexels 免费授权"),
    "城市航拍 4K": ("城市航拍", "4K 城市纪实 · Pexels 免费授权"),
}

def find_tool(name):
    candidates = [
        Path(os.environ.get("YUJI_BIN") or (ROOT / "bin")) / (name + ".exe"),
        Path(r"D:\Users\buddy-1\Apps\Jellyfin") / (name + ".exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return shutil.which(name)

FFPROBE = find_tool("ffprobe")
FFMPEG = find_tool("ffmpeg")
VLC = os.environ.get("YUJI_VLC") or r"C:\Program Files\VideoLAN\VLC\vlc.exe"

# 合法公开在线片源（Blender 基金会开源电影，CC BY 授权，经 Wikimedia Commons 官方转码分发）
# 经服务端代理转发：统一 UA、Range 透传、429/503 自动重试，浏览器只需访问本机门户。
ONLINE_SOURCES = [
    {
        "id": "bbb", "title": "Big Buck Bunny", "year": "2008", "quality": "1080P",
        "desc": "Blender 基金会开源动画短片 · 阳光大兔的森林反击",
        "license": "CC BY 3.0 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 1920, "height": 1080, "codec": "VP9", "duration": 635,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/c/c0/Big_Buck_Bunny_4K.webm/Big_Buck_Bunny_4K.webm.1080p.vp9.webm",
    },
    {
        "id": "sintel", "title": "Sintel", "year": "2010", "quality": "1080P",
        "desc": "少女与幼龙的史诗旅程 · Blender 开源电影代表作",
        "license": "CC BY 3.0 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 1920, "height": 818, "codec": "VP9", "duration": 888,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/f/f1/Sintel_movie_4K.webm/Sintel_movie_4K.webm.1080p.vp9.webm",
    },
    {
        "id": "tears", "title": "Tears of Steel", "year": "2012", "quality": "1080P",
        "desc": "真人实拍 × 视觉特效 · 阿姆斯特丹科幻短片",
        "license": "CC BY 3.0 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 1920, "height": 800, "codec": "VP9", "duration": 734,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/c/cb/Tears_of_Steel_1080p.webm/Tears_of_Steel_1080p.webm.1080p.vp9.webm",
    },
    {
        "id": "ed", "title": "Elephants Dream", "year": "2006", "quality": "1080P",
        "desc": "世界首部完全开源制作的动画电影 · 奇异机械世界",
        "license": "CC BY 2.5 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 1920, "height": 1080, "codec": "VP9", "duration": 658,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/a/a2/Elephants_Dream_%282006%29.webm/Elephants_Dream_%282006%29.webm.1080p.vp9.webm",
    },
    {
        "id": "cosmos", "title": "Cosmos Laundromat", "year": "2015", "quality": "1080P",
        "desc": "荒岛绵羊与神秘推销员 · 循环人生的荒诞寓言",
        "license": "CC BY · Blender Foundation", "source": "Wikimedia Commons",
        "width": 1920, "height": 804, "codec": "VP9", "duration": 731,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/3/36/Cosmos_Laundromat_-_First_Cycle_-_Official_Blender_Foundation_release.webm/Cosmos_Laundromat_-_First_Cycle_-_Official_Blender_Foundation_release.webm.1080p.vp9.webm",
    },
    # ---- 2K+ 高清片源（4K UHD）----
    {
        "id": "bbb4k", "title": "Big Buck Bunny 4K", "year": "2008", "quality": "4K UHD",
        "desc": "Blender 基金会经典动画 · 4K 2160P 超清官方转码（VP9）",
        "license": "CC BY 3.0 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 3840, "height": 2160, "codec": "VP9", "duration": 635,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/c/c0/Big_Buck_Bunny_4K.webm/Big_Buck_Bunny_4K.webm.2160p.vp9.webm",
    },
    {
        "id": "sintel4k", "title": "Sintel 4K", "year": "2010", "quality": "4K UHD",
        "desc": "少女与幼龙 · 4K 2160P 超清官方转码（VP9）",
        "license": "CC BY 3.0 · Blender Foundation", "source": "Wikimedia Commons",
        "width": 3840, "height": 1636, "codec": "VP9", "duration": 888,
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/f/f1/Sintel_movie_4K.webm/Sintel_movie_4K.webm.2160p.vp9.webm",
    },
    {
        "id": "mountain4k", "title": "群山航拍 4K", "year": "2026", "quality": "4K UHD",
        "desc": "Pexels 免费授权实拍 · 4K 航拍自然风光",
        "license": "Pexels License · 免费商用", "source": "Pexels",
        "width": 3840, "height": 2160, "codec": "H.264", "duration": 27,
        "url": "https://videos.pexels.com/video-files/8284272/8284272-uhd_3840_2160_25fps.mp4",
    },
    {
        "id": "robot4k", "title": "机械漫游 4K", "year": "2026", "quality": "4K UHD",
        "desc": "Pexels 免费授权实拍 · 4K 科幻质感",
        "license": "Pexels License · 免费商用", "source": "Pexels",
        "width": 3840, "height": 2160, "codec": "H.264", "duration": 31,
        "url": "https://videos.pexels.com/video-files/8084617/8084617-uhd_3840_2160_25fps.mp4",
    },
    {
        "id": "city4k", "title": "城市航拍 4K", "year": "2026", "quality": "4K UHD",
        "desc": "Pexels 免费授权实拍 · 4K 城市夜景",
        "license": "Pexels License · 免费商用", "source": "Pexels",
        "width": 3840, "height": 2160, "codec": "H.264", "duration": 11,
        "url": "https://videos.pexels.com/video-files/12719798/12719798-uhd_3840_2160_24fps.mp4",
    },
]
ONLINE_MAP = {s["id"]: s for s in ONLINE_SOURCES}
COVERS_DIR = ROOT / "covers"
UPSTREAM_UA = "CinemaHub/1.0 (personal media portal; local playback)"

# ---- B站公开信息流（热门 / 排行榜 / 入站必刷）：官方公开接口，免登录，仅展示封面与标题 ----
import http.cookiejar  # noqa: E402

BILI_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BILI_FEEDS = {
    "popular": "https://api.bilibili.com/x/web-interface/popular?ps=30&pn=1",
    "ranking": "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all",
    "precious": "https://api.bilibili.com/x/web-interface/popular/precious?page_size=30&page=1",
}
BILI_FEED_NAMES = {"popular": "B站热门", "ranking": "B站排行榜", "precious": "入站必刷"}
BILI_CACHE = {}
BILI_PIC = {}
BILI_OPENER = {"op": None, "local": threading.local(), "lock": threading.Lock()}
BILI_LOCK = threading.Lock()
BILI_REFRESH = {}          # 每个数据源的后台刷新锁，避免并发重复拉取
BILI_MISS = {}             # 封面 404 短时负缓存，防止反复补抓导致请求雪崩
COVER_SEMA = threading.Semaphore(16)   # 限制封面并发下载，防止线程雪崩拖垮界面
STREAM_SEMA = threading.Semaphore(8)   # 限制远程视频代理并发
APP_MAP = {"data": None}
BILI_DIR = COVERS_DIR / "bili"
BILI_QUALITY = {120: "4K 超清", 116: "1080P60 高码率", 112: "1080P+ 高码率",
                108: "1080P 高帧率", 80: "1080P 高清", 74: "720P60", 64: "720P",
                32: "480P", 16: "360P"}
BILI_CID = {}
BILI_STREAM = {}           # token -> (expire_ts, cdn_url, bvid)
BILI_STREAM_LOCK = threading.Lock()


def _bili_opener():
    """每线程独立 CookieJar + 带锁单次预热，避免并发初始化抖动。"""
    op = getattr(BILI_OPENER["local"], "op", None)
    if op is not None:
        return op
    with BILI_OPENER["lock"]:
        base = BILI_OPENER["op"]
        if base is None:
            cj = http.cookiejar.CookieJar()
            base = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
            for warm in ("https://www.bilibili.com/", "https://api.bilibili.com/x/frontend/finger/spi"):
                try:
                    rq = urllib.request.Request(warm, headers={"User-Agent": BILI_UA, "Referer": "https://www.bilibili.com/"})
                    base.open(rq, timeout=6).read()
                except Exception:
                    pass
            BILI_OPENER["op"] = base
        # 复用预热得到的 Cookie，但每个线程独立 Jar，避免多线程写冲突
        cj = http.cookiejar.CookieJar()
        try:
            for c in base.handlers[0].cookiejar:
                cj.set_cookie(c)
        except Exception:
            pass
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        BILI_OPENER["local"].op = op
        return op


def _bili_get(url, ref="https://www.bilibili.com/", timeout=8):
    import gzip
    op = _bili_opener()
    rq = urllib.request.Request(url, headers={
        "User-Agent": BILI_UA, "Referer": ref,
        "Accept": "application/json, text/plain, */*", "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with op.open(rq, timeout=timeout) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw


def _stale_refresh(key, ttl, fn, force=False, cache_dict=None):
    """陈旧优先（stale-while-revalidate）：有缓存立即返回，后台单飞刷新，避免点击阻塞。"""
    cache = BILI_CACHE if cache_dict is None else cache_dict
    now = time.time()
    with BILI_LOCK:
        hit = cache.get(key)
    if hit and not force and now - hit[0] < ttl:
        return hit[1]
    rk = "refresh:%s:%s" % (id(cache), key)
    with BILI_LOCK:
        busy = BILI_REFRESH.get(rk)
        if busy is None:
            busy = threading.Lock()
            BILI_REFRESH[rk] = busy
    if not busy.acquire(blocking=False):
        return hit[1] if hit else None

    def work():
        try:
            res = fn()
            if res is not None:
                with BILI_LOCK:
                    cache[key] = (time.time(), res)
        except Exception:
            pass
        finally:
            with BILI_LOCK:
                if BILI_REFRESH.get(rk) is busy:
                    BILI_REFRESH.pop(rk, None)
            busy.release()

    if hit:
        threading.Thread(target=work, daemon=True).start()
        return hit[1]
    work()
    with BILI_LOCK:
        fresh = cache.get(key)
    return fresh[1] if fresh else None


def fetch_bili_feed(src, force=False):
    if src == "personal":
        if not (_bili_auth().get("cookie") or ""):
            return {"src": src, "name": "为你推荐", "items": [], "needLogin": True, "error": "需登录 B站 后使用"}

        def _load():
            items = _fetch_bili_personal()
            if items is None:
                return None
            return {"src": src, "name": "为你推荐 · " + (_bili_auth().get("uname") or "B站"),
                    "items": items, "updated": time.strftime("%Y-%m-%d %H:%M:%S")}

        res = _stale_refresh("personal", 300, _load, force)
        if res:
            return res
        return {"src": src, "name": "为你推荐", "items": [], "error": "推荐接口失败（登录可能已过期，请重新登录）"}
    if src == "mix":
        def _load():
            items = _fetch_bili_mix()
            return {"src": "mix", "name": "破茧混合 · %d 大分区" % len(BILI_MIX_RIDS), "items": items,
                    "updated": time.strftime("%Y-%m-%d %H:%M:%S")}

        res = _stale_refresh("mix", 240, _load, force)
        if res:
            return res
        return {"src": "mix", "name": "破茧混合", "items": [], "error": "分区聚合暂不可用，请稍后刷新"}
    url = BILI_FEEDS.get(src)
    if not url:
        return {"src": src, "name": "", "items": [], "error": "未知频道"}

    def _load():
        data = json.loads(_bili_get(url).decode("utf-8", "replace"))
        raw_items = (data.get("data") or {}).get("list") or []
        items = []
        for it in raw_items:
            bvid = it.get("bvid") or ""
            if not bvid:
                continue
            pic = it.get("pic") or ""
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("http://"):
                pic = "https://" + pic[len("http://"):]
            BILI_PIC[bvid] = pic
            st = it.get("stat") or {}
            items.append({
                "bvid": bvid,
                "title": it.get("title") or "",
                "owner": (it.get("owner") or {}).get("name") or "",
                "duration": int(it.get("duration") or 0),
                "views": int(st.get("view") or 0),
                "likes": int(st.get("like") or 0),
                "desc": (it.get("desc") or "")[:160],
                "pubdate": int(it.get("pubdate") or 0),
                "cover": "/bili_cover/" + bvid,
                "url": "https://www.bilibili.com/video/" + bvid + "/",
            })
        return {"src": src, "name": BILI_FEED_NAMES.get(src, src), "items": items,
                "updated": time.strftime("%Y-%m-%d %H:%M:%S")}

    res = _stale_refresh(src, 600, _load, force)
    if res:
        return res
    return {"src": src, "name": BILI_FEED_NAMES.get(src, src), "items": [], "error": "频道接口暂不可用"}


def bili_cover_path(bvid):
    """封面本地磁盘缓存。绝不为了单张封面反查全频道（那是启动卡死的主因之一）。"""
    BILI_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_]", "", bvid)
    if not safe:
        return None
    p = BILI_DIR / (safe + ".jpg")
    if p.is_file() and p.stat().st_size > 1000:
        return p
    now = time.time()
    if BILI_MISS.get(safe, 0) > now:
        return None
    url = BILI_PIC.get(bvid)
    if not url:
        return None
    if not COVER_SEMA.acquire(timeout=2.5):
        return None
    try:
        rq = urllib.request.Request(url, headers={"User-Agent": BILI_UA, "Referer": "https://www.bilibili.com/"})
        data = urllib.request.urlopen(rq, timeout=8).read()
        if len(data) > 1000:
            tmp = BILI_DIR / (safe + ".tmp")
            tmp.write_bytes(data)
            try:
                tmp.replace(p)
            except Exception:
                p.write_bytes(data)
            return p
    except Exception:
        pass
    finally:
        COVER_SEMA.release()
    BILI_MISS[safe] = now + 60
    if len(BILI_MISS) > 2000:
        BILI_MISS.clear()
    return None


# ---- B站扫码登录 / 多分区破茧混合 / 关注与预约 ----
BILI_MIX_RIDS = [("科技", 188), ("知识", 36), ("音乐", 3), ("影视", 181), ("纪录片", 177),
                 ("游戏", 4), ("动画", 1), ("生活", 160), ("时尚", 155), ("舞蹈", 129)]
BILI_QR = {}
BILI_AUTH_FILE = ROOT / "secrets" / "bili_cookie.json"
BILI_AUTH = {"loaded": False, "cookie": "", "uname": "", "mid": 0, "face": ""}
WATCH_FILE = ROOT / "watchlist.json"


def _norm_bili_item(it):
    bvid = it.get("bvid") or ""
    if not bvid:
        return None
    pic = it.get("pic") or ""
    if pic.startswith("//"):
        pic = "https:" + pic
    elif pic.startswith("http://"):
        pic = "https://" + pic[len("http://"):]
    BILI_PIC[bvid] = pic
    st = it.get("stat") or {}
    owner = it.get("owner") or {}
    return {
        "bvid": bvid,
        "title": it.get("title") or "",
        "owner": owner.get("name") or "",
        "duration": int(it.get("duration") or 0),
        "views": int(st.get("view") or 0),
        "likes": int(st.get("like") or 0),
        "desc": (it.get("desc") or "")[:160],
        "pubdate": int(it.get("pubdate") or 0),
        "cover": "/bili_cover/" + bvid,
        "url": "https://www.bilibili.com/video/" + bvid + "/",
    }


def _bili_auth():
    if not BILI_AUTH["loaded"]:
        try:
            if BILI_AUTH_FILE.is_file():
                d = json.loads(BILI_AUTH_FILE.read_text(encoding="utf-8"))
                BILI_AUTH.update({
                    "cookie": d.get("cookie") or "", "uname": d.get("uname") or "",
                    "mid": d.get("mid") or 0, "face": d.get("face") or "",
                })
        except Exception:
            pass
        BILI_AUTH["loaded"] = True
    return BILI_AUTH


def _bili_authed_get(url, ref="https://www.bilibili.com/", timeout=8):
    import gzip
    cookie = _bili_auth().get("cookie") or ""
    rq = urllib.request.Request(url, headers={
        "User-Agent": BILI_UA, "Referer": ref,
        "Accept": "application/json, text/plain, */*", "Accept-Language": "zh-CN,zh;q=0.9",
        "Cookie": cookie,
    })
    with urllib.request.urlopen(rq, timeout=timeout) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw


def bili_login_qr():
    try:
        data = json.loads(_bili_get("https://passport.bilibili.com/x/passport-login/web/qrcode/generate?source=main-fe-header").decode("utf-8", "replace"))
    except Exception as e:
        return {"ok": False, "error": str(e)[:100]}
    d = data.get("data") or {}
    key = d.get("qrcode_key") or ""
    url = d.get("url") or ""
    if not key:
        return {"ok": False, "error": data.get("message") or "二维码生成失败"}
    BILI_QR[key] = {"url": url, "ts": time.time()}
    return {"ok": True, "key": key, "url": url}


def bili_qr_png(key):
    entry = BILI_QR.get(key)
    if not entry:
        return None
    try:
        import qrcode
        from io import BytesIO
        qr = qrcode.QRCode(border=2, box_size=8)
        qr.add_data(entry.get("url") or "")
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def bili_login_poll(key):
    if not key:
        return {"status": "expired", "message": "缺少参数"}
    try:
        raw = _bili_get("https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key=%s&source=main-fe-header" % urllib.parse.quote(key))
        j = json.loads(raw.decode("utf-8", "replace"))
        d = j.get("data") or {}
        code = d.get("code")
    except Exception as e:
        return {"status": "error", "message": str(e)[:80]}
    if code == 0:
        op = _bili_opener()
        parts = []
        for h in op.handlers:
            cj = getattr(h, "cookiejar", None)
            if cj is not None:
                for c in cj:
                    parts.append("%s=%s" % (c.name, c.value))
        cookie = "; ".join(parts)
        uname, mid, face = "", 0, ""
        try:
            nav = json.loads(_bili_authed_get("https://api.bilibili.com/x/web-interface/nav").decode("utf-8", "replace"))
            if nav.get("code") == 0:
                nd = nav.get("data") or {}
                uname = nd.get("uname") or ""
                mid = nd.get("mid") or 0
                face = nd.get("face") or ""
        except Exception:
            pass
        BILI_AUTH.update({"loaded": True, "cookie": cookie, "uname": uname, "mid": mid, "face": face})
        try:
            BILI_AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
            BILI_AUTH_FILE.write_text(json.dumps(
                {"cookie": cookie, "uname": uname, "mid": mid, "face": face}, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        with BILI_LOCK:
            BILI_CACHE.pop("personal", None)
        return {"status": "ok", "message": "登录成功", "uname": uname, "mid": mid, "face": face}
    if code == 86090:
        return {"status": "scanned", "message": "已扫码，请在手机上点击确认"}
    if code == 86101:
        return {"status": "pending", "message": "等待扫码"}
    if code == 86038:
        return {"status": "expired", "message": "二维码已过期，请刷新"}
    return {"status": "pending", "message": d.get("message") or "等待中"}


def bili_logout():
    BILI_AUTH.update({"loaded": True, "cookie": "", "uname": "", "mid": 0, "face": ""})
    try:
        if BILI_AUTH_FILE.is_file():
            BILI_AUTH_FILE.unlink()
    except Exception:
        pass
    BILI_OPENER["op"] = None
    FOLLOW_VIDEO_CACHE["data"] = None
    FOLLOW_VIDEO_CACHE["ts"] = 0
    PREVIEW_CACHE.clear()
    with BILI_LOCK:
        BILI_CACHE.pop("personal", None)
    return {"ok": True}


def _fetch_bili_mix():
    """并发拉取 10 个分区排行榜（原串行最坏阻塞 150s，是点击卡顿的主因）。"""
    import random
    from concurrent.futures import ThreadPoolExecutor

    def bucket(pair):
        name, rid = pair
        try:
            raw = _bili_get("https://api.bilibili.com/x/web-interface/ranking/v2?rid=%d&type=all" % rid, timeout=6)
            j = json.loads(raw.decode("utf-8", "replace"))
            lst = (j.get("data") or {}).get("list") or []
            random.shuffle(lst)
            got = []
            for it in lst[:8]:
                n = _norm_bili_item(it)
                if n:
                    n["topic"] = name
                    got.append(n)
            return got
        except Exception:
            return []

    buckets = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for got in ex.map(bucket, BILI_MIX_RIDS):
            if got:
                buckets.append(got)
    items = []
    seen = set()
    random.shuffle(buckets)
    while any(buckets):
        for b in buckets:
            if b:
                n = b.pop()
                if n["bvid"] in seen:
                    continue
                seen.add(n["bvid"])
                items.append(n)
    return items


def _fetch_bili_personal():
    if not (_bili_auth().get("cookie") or "").strip():
        return None
    try:
        raw = _bili_authed_get("https://api.bilibili.com/x/web-interface/index/top/feed/rcmd?fresh_type=4&ps=30&version=1")
        j = json.loads(raw.decode("utf-8", "replace"))
        if j.get("code") != 0:
            return None
        lst = (j.get("data") or {}).get("item") or []
        items = []
        for it in lst:
            n = _norm_bili_item(it)
            if n:
                n["topic"] = "为你推荐"
                items.append(n)
        return items
    except Exception:
        return None


def bili_following():
    a = _bili_auth()
    if not a.get("cookie") or not a.get("mid"):
        return {"ok": False, "error": "未登录", "items": []}

    def _load():
        try:
            raw = _bili_authed_get("https://api.bilibili.com/x/relation/followings?vmid=%s&ps=36&pn=1&order=desc" % a["mid"])
            j = json.loads(raw.decode("utf-8", "replace"))
            if j.get("code") != 0:
                return {"ok": False, "error": j.get("message") or "获取关注失败", "items": []}
            lst = (j.get("data") or {}).get("list") or []
            items = []
            for u in lst:
                items.append({
                    "mid": u.get("mid"), "uname": u.get("uname") or "", "face": u.get("face") or "",
                    "sign": (u.get("sign") or "")[:40],
                    "url": "https://space.bilibili.com/%s" % u.get("mid"),
                })
            return {"ok": True, "items": items}
        except Exception as e:
            return {"ok": False, "error": str(e)[:100], "items": []}

    return _stale_refresh("following", 300, _load) or {"ok": False, "error": "获取关注失败", "items": []}


def _watch_load():
    try:
        if WATCH_FILE.is_file():
            d = json.loads(WATCH_FILE.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return d
    except Exception:
        pass
    return []


def _watch_save(items):
    try:
        WATCH_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def watch_add(body):
    items = _watch_load()
    name = (body.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "请填写名称"}
    url = (body.get("url") or "").strip()
    if url and not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    it = {
        "id": "w%d" % int(time.time() * 1000),
        "name": name[:60],
        "url": url[:400],
        "platform": (body.get("platform") or "其他")[:12],
        "note": (body.get("note") or "")[:80],
        "due": (body.get("due") or "").strip()[:20],
        "added": time.strftime("%Y-%m-%d"),
    }
    items.insert(0, it)
    items = items[:200]
    _watch_save(items)
    return {"ok": True, "item": it, "items": items}


def watch_remove(wid):
    items = [x for x in _watch_load() if x.get("id") != wid]
    _watch_save(items)
    return {"ok": True, "items": items}


# ---- 预约到期提醒（桌面通知 + 页面横幅）----
def _desktop_notify(it):
    try:
        from winotify import Notification
        note = ("（%s）" % it.get("note")) if it.get("note") else ""
        Notification(
            app_id="悦己影库",
            title="预约到点提醒 · %s" % (it.get("platform") or ""),
            msg="%s%s 已到预约时间" % (it.get("name") or "", note),
            duration="long",
        ).show()
    except Exception:
        pass


def _reminder_loop():
    while True:
        try:
            items = _watch_load()
            changed = False
            now = datetime.datetime.now()
            for it in items:
                due = (it.get("due") or "").strip()
                if not due or it.get("fired"):
                    continue
                try:
                    dt = datetime.datetime.strptime(due[:16].replace("T", " "), "%Y-%m-%d %H:%M")
                except Exception:
                    continue
                if dt <= now:
                    it["fired"] = True
                    changed = True
                    _desktop_notify(it)
            if changed:
                _watch_save(items)
        except Exception:
            pass
        time.sleep(15)


def reminders_pending():
    out = []
    for it in _watch_load():
        due = (it.get("due") or "").strip()
        if not due or not it.get("fired") or it.get("acked"):
            continue
        out.append({k: it.get(k) for k in ("id", "name", "platform", "url", "due", "note")})
    return {"items": out}


def reminder_ack(wid):
    items = _watch_load()
    for it in items:
        if it.get("id") == wid:
            it["acked"] = True
    _watch_save(items)
    return {"ok": True}


# ---- 关注博主最新视频 + hover 预览 ----
FOLLOW_VIDEO_CACHE = {"ts": 0, "data": None}
FOLLOW_VIDEO_TTL = 600
PREVIEW_CACHE = {}


def _parse_dur_text(txt):
    try:
        s = 0
        for part in str(txt or "").split(":"):
            s = s * 60 + int(part)
        return s
    except Exception:
        return 0


def _fetch_follow_videos(force=False):
    a = _bili_auth()
    if not a.get("cookie") or not a.get("mid"):
        return {"ok": False, "error": "未登录", "items": []}

    def _load():
        try:
            raw = _bili_authed_get("https://api.bilibili.com/x/relation/followings?vmid=%s&ps=30&pn=1&order=desc" % a["mid"])
            j = json.loads(raw.decode("utf-8", "replace"))
            ups = (j.get("data") or {}).get("list") or []
        except Exception:
            return None
        ups = ups[:18]
        from concurrent.futures import ThreadPoolExecutor

        def one(u):
            mid = u.get("mid")
            try:
                raw = _bili_authed_get(
                    "https://api.bilibili.com/x/polymer/web-dynamic/v1/feed/space?host_mid=%s" % mid,
                    "https://space.bilibili.com/%s/dynamic" % mid)
                jj = json.loads(raw.decode("utf-8", "replace"))
                if jj.get("code") != 0:
                    return None
                for it in (jj.get("data") or {}).get("items") or []:
                    if it.get("type") != "DYNAMIC_TYPE_AV":
                        continue
                    mod = it.get("modules") or {}
                    arch = ((mod.get("module_dynamic") or {}).get("major") or {}).get("archive") or {}
                    bvid = arch.get("bvid") or ""
                    if not bvid:
                        continue
                    cover = arch.get("cover") or ""
                    if cover.startswith("//"):
                        cover = "https:" + cover
                    elif cover.startswith("http://"):
                        cover = "https://" + cover[7:]
                    BILI_PIC[bvid] = cover
                    stat = arch.get("stat") or {}
                    ma = mod.get("module_author") or {}
                    return {
                        "bvid": bvid,
                        "title": arch.get("title") or "",
                        "owner": ma.get("name") or u.get("uname") or "",
                        "upMid": mid,
                        "cover": "/bili_cover/" + bvid,
                        "duration": _parse_dur_text(arch.get("duration_text")),
                        "playText": stat.get("play") or "",
                        "pub": ma.get("pub_time") or "",
                        "topic": "最新视频",
                    }
                return None
            except Exception:
                return None

        items = []
        with ThreadPoolExecutor(max_workers=8) as ex:
            for r in ex.map(one, ups):
                if r:
                    items.append(r)
        return {"ok": True, "items": items, "updated": time.strftime("%Y-%m-%d %H:%M:%S")}

    res = _stale_refresh("follow_videos", FOLLOW_VIDEO_TTL, _load, force=force)
    return res or {"ok": False, "error": "获取关注动态失败", "items": []}


def bili_preview_url(bvid):
    now = time.time()
    hit = PREVIEW_CACHE.get(bvid)
    if hit and now - hit[0] < 1200 and hit[1]:
        return hit[1]
    try:
        vj = json.loads(_bili_get("https://api.bilibili.com/x/web-interface/view?bvid=%s" % bvid).decode("utf-8", "replace"))
        cid = (vj.get("data") or {}).get("cid")
        if not cid:
            return ""
        pj = json.loads(_bili_get(
            "https://api.bilibili.com/x/player/playurl?bvid=%s&cid=%s&qn=16&fnval=0&platform=html5&high_quality=1" % (bvid, cid)
        ).decode("utf-8", "replace"))
        durl = (pj.get("data") or {}).get("durl") or []
        url = (durl[0].get("url") if durl else "") or ""
        if url:
            PREVIEW_CACHE[bvid] = (now, url)
        return url
    except Exception:
        return ""


def bili_play_sources(bvid):
    """使用本机已登录 Cookie 请求最高可用画质（DASH 1080P+/4K），返回本地代理地址。

    仅读取公开视频的官方 playurl 接口；会员画质依赖用户自己的登录态，不绕过权限校验。
    """
    import secrets
    if not re.match(r"^BV[0-9A-Za-z]{6,}$", bvid or ""):
        return {"ok": False, "error": "无效的 BV 号"}
    try:
        with BILI_LOCK:
            hit = BILI_CID.get(bvid)
        cid = hit
        if not cid:
            vj = json.loads(_bili_authed_get("https://api.bilibili.com/x/web-interface/view?bvid=%s" % bvid, timeout=10).decode("utf-8", "replace"))
            if vj.get("code") != 0:
                return {"ok": False, "error": vj.get("message") or "无法获取视频信息"}
            cid = (vj.get("data") or {}).get("cid")
            if not cid:
                return {"ok": False, "error": "无法获取视频 CID"}
            with BILI_LOCK:
                BILI_CID[bvid] = cid
        # qn=127 请求最高档；fnval=16 = DASH(MP4/fMP4)，fourk=1 允许大会员 4K
        qs = "bvid=%s&cid=%s&qn=127&fnval=16&fourk=1&platform=pc" % (bvid, cid)
        pj = json.loads(_bili_authed_get("https://api.bilibili.com/x/player/playurl?" + qs, timeout=10).decode("utf-8", "replace"))
        if pj.get("code") != 0:
            return {"ok": False, "error": pj.get("message") or "playurl 接口失败"}
        data = pj.get("data") or {}
        dash = data.get("dash") or {}
        vlist = dash.get("video") or []
        alist = dash.get("audio") or []
        video_url, audio_url, qn = "", "", int(data.get("quality") or 0)

        if vlist:
            # 在最高画质档中优先 H.264(avc1)，兼顾画质与 WebView2 解码兼容性
            best_id = max(int(x.get("id") or 0) for x in vlist)
            top = [x for x in vlist if int(x.get("id") or 0) == best_id]
            pick = next((x for x in top if "avc1" in (x.get("codecs") or "")), top[0])
            video_url = pick.get("baseUrl") or pick.get("backup_url", [""])[0] or ""
            qn = best_id
            if alist:
                best_ab = max(int(x.get("bandwidth") or 0) for x in alist)
                apick = next((x for x in alist if int(x.get("bandwidth") or 0) == best_ab and "mp4a" in (x.get("codecs") or "")),
                             max(alist, key=lambda x: int(x.get("bandwidth") or 0)))
                audio_url = apick.get("baseUrl") or (apick.get("backup_url") or [""])[0] or ""
        if not video_url:
            durl = data.get("durl") or []
            video_url = (durl[0].get("url") if durl else "") or ""
            qn = qn or int(data.get("quality") or 0)
        if not video_url:
            return {"ok": False, "error": "未返回可用播放地址"}

        def _token(url):
            t = secrets.token_hex(12)
            with BILI_STREAM_LOCK:
                now = time.time()
                for k in [k for k, v in BILI_STREAM.items() if v[0] < now]:
                    BILI_STREAM.pop(k, None)
                BILI_STREAM[t] = (now + 7200, url, bvid)
            return "/bili_stream/" + t

        a = _bili_auth()
        return {
            "ok": True, "bvid": bvid, "qn": qn,
            "quality": BILI_QUALITY.get(qn, str(qn) + "P"),
            "video": _token(video_url),
            "audio": _token(audio_url) if audio_url else "",
            "loggedIn": bool(a.get("cookie")),
            "mode": "dash" if alist and audio_url else "durl",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)[:120]}


def bili_stream_url(token):
    with BILI_STREAM_LOCK:
        e = BILI_STREAM.get(token)
    if not e or e[0] < time.time():
        return None
    return e[1], e[2]


def media_dirs():
    dirs = list(DEFAULT_DIRS)
    extra = ROOT / "dirs.txt"
    if extra.exists():
        for line in extra.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and os.path.isdir(line) and line not in dirs:
                dirs.append(line)
    return [d for d in dirs if os.path.isdir(d)]


META_FILE = ROOT / "meta.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def load_meta_cache():
    try:
        return json.loads(META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_meta_cache(cache):
    try:
        META_FILE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass

def probe(path, cache=None):
    cache = cache if cache is not None else load_meta_cache()
    stat = os.stat(path)
    key = path + "|%d|%d" % (stat.st_size, int(stat.st_mtime))
    if key in cache and cache[key].get("width"):
        return cache[key]
    info = {"width": 0, "height": 0, "codec": "", "duration": 0.0, "bitrate": 0, "fps": ""}
    if FFPROBE:
        for _ in range(3):
            try:
                res = subprocess.run(
                    [FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path],
                    timeout=30, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    creationflags=NO_WINDOW,
                )
                data = json.loads(res.stdout.decode("utf-8", errors="replace"))
                for st in data.get("streams", []):
                    if st.get("codec_type") == "video":
                        info["width"] = int(st.get("width") or 0)
                        info["height"] = int(st.get("height") or 0)
                        info["codec"] = str(st.get("codec_name") or "").upper()
                        info["fps"] = str(st.get("avg_frame_rate") or "")
                        break
                fmt = data.get("format", {})
                info["duration"] = float(fmt.get("duration") or 0)
                info["bitrate"] = int(fmt.get("bit_rate") or 0)
                if info["width"] > 0:
                    break
            except Exception:
                time.sleep(0.3)
    if info["width"] > 0:
        cache[key] = info
        save_meta_cache(cache)
    return info


def ensure_cover(path, stem, group_name):
    """按优先级查找封面；缺失则用 ffmpeg 真实抽帧生成。返回 (cover_key, cover_disk_path)"""
    cover_dir = Path(path).parent / "covers"
    candidates = [
        cover_dir / (stem + ".jpg"),
        Path(path).parent / (stem + ".jpg"),
        Path(path).parent / (stem + "-poster.jpg"),
        Path(path).parent / "poster.jpg",
        cover_dir / (stem + ".png"),
    ]
    for c in candidates:
        if c.is_file():
            return None, str(c)
    if FFMPEG:
        cover_dir.mkdir(exist_ok=True)
        target = cover_dir / (stem + ".jpg")
        try:
            subprocess.check_call(
                [FFMPEG, "-y", "-ss", "4", "-i", path, "-frames:v", "1",
                 "-vf", "scale=1280:720", "-q:v", "3", str(target)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40,
                creationflags=NO_WINDOW,
            )
            if target.is_file():
                return None, str(target)
        except Exception:
            pass
    return None, None


def scan_library():
    items = []
    seen = set()
    dirs = media_dirs()
    meta_cache = load_meta_cache()
    for gi, d in enumerate(dirs):
        group = Path(d).name
        for root, subdirs, files in os.walk(d):
            subdirs[:] = [s for s in subdirs if s.lower() not in ("covers", "posters", ".thumbnails")]
            for fn in sorted(files):
                p = Path(root) / fn
                if p.suffix.lower() not in VIDEO_EXTS:
                    continue
                key = str(p.resolve()).lower()
                if key in seen:
                    continue
                seen.add(key)
                stem = p.stem
                title, subtitle = TITLE_MAP.get(stem, (stem, ""))
                meta = probe(str(p), meta_cache)
                _, cover_path = ensure_cover(str(p), stem, group)
                # 用索引 ID 引用，避免把本地绝对路径直接暴露给前端
                item_id = "%d_%s" % (gi, urllib.parse.quote(fn, safe=""))
                cover_id = None
                if cover_path:
                    cover_id = "%d_%s" % (gi, urllib.parse.quote(Path(cover_path).name, safe=""))
                    COVER_MAP[cover_id] = cover_path
                FILE_MAP[item_id] = str(p)
                is_4k = meta["width"] >= 3840 or meta["height"] >= 2160
                is_hd = meta["height"] >= 720
                items.append({
                    "id": item_id,
                    "title": title,
                    "subtitle": subtitle,
                    "group": group,
                    "groupIndex": gi,
                    "filename": fn,
                    "size": p.stat().st_size,
                    "ext": p.suffix.lower().lstrip(".").upper(),
                    "width": meta["width"],
                    "height": meta["height"],
                    "codec": meta["codec"],
                    "duration": round(meta["duration"], 1),
                    "bitrate": meta["bitrate"],
                    "fps": meta["fps"],
                    "quality": "4K" if is_4k else ("HD" if is_hd else "SD"),
                    "cover": ("/cover/" + cover_id) if cover_id else None,
                    "stream": "/media/" + item_id,
                })
    items.sort(key=lambda x: (x["quality"] != "4K", x["group"], x["title"]))
    return {"items": items, "dirs": dirs, "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "lan": local_ip(), "vlcAvailable": os.path.isfile(VLC)}

FILE_MAP = {}
COVER_MAP = {}
CACHE = {"data": None, "ts": 0}
LOCK = threading.Lock()


def local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_library(force=False):
    with LOCK:
        now = time.time()
        if force or CACHE["data"] is None or now - CACHE["ts"] > 60:
            FILE_MAP.clear()
            COVER_MAP.clear()
            CACHE["data"] = scan_library()
            CACHE["ts"] = now
        return CACHE["data"]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, content_type=None, range_header=None, cache_control=None):
        p = Path(path)
        if not p.is_file():
            self.send_error(404)
            return
        size = p.stat().st_size
        ctype = content_type or mimetypes.guess_type(str(p))[0] or "application/octet-stream"
        start, end = 0, size - 1
        status = 200
        if range_header:
            m = re.match(r"bytes=(\d*)-(\d*)", range_header)
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.end_headers()
                    return
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Access-Control-Allow-Origin", "*")
        if cache_control:
            self.send_header("Cache-Control", cache_control)
        self.end_headers()
        try:
            with open(p, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(262144, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def proxy_stream(self, url, range_header, extra_headers=None):
        """服务端代理远程视频流：透传 Range、统一 UA、429/503 退避重试。"""
        if not STREAM_SEMA.acquire(timeout=2):
            self.send_error(503, "同时播放数量过多，请稍后重试")
            return
        try:
            self._proxy_stream_inner(url, range_header, extra_headers=extra_headers)
        finally:
            STREAM_SEMA.release()

    def _proxy_stream_inner(self, url, range_header, extra_headers=None):
        headers = {"User-Agent": UPSTREAM_UA, "Accept": "*/*"}
        if extra_headers:
            headers.update(extra_headers)
        if range_header:
            headers["Range"] = range_header
        resp = None
        last_err = None
        for attempt in range(3):
            try:
                resp = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=45)
                break
            except urllib.error.HTTPError as e:
                last_err = e
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                self.send_error(e.code, "远程片源返回错误")
                return
            except Exception as e:
                last_err = e
                time.sleep(1.0)
        if resp is None:
            self.send_error(502, "远程片源暂不可用，请稍后重试")
            return
        try:
            status = getattr(resp, "status", 200)
            self.send_response(status)
            ctype = resp.headers.get("Content-Type") or "video/mp4"
            if ctype.startswith("application/octet-stream"):
                ctype = "video/mp4"
            self.send_header("Content-Type", ctype)
            for h in ("Content-Length", "Content-Range", "Accept-Ranges"):
                v = resp.headers.get(h)
                if v:
                    self.send_header(h, v)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        route = urllib.parse.unquote(parsed.path)
        try:
            ln = int(self.headers.get("Content-Length") or 0)
        except Exception:
            ln = 0
        raw = self.rfile.read(ln) if ln else b""
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            body = {}
        if route == "/api/bili/login/qr":
            r = bili_login_qr()
            r["ok"] = r.get("ok", False)
            self.send_json(r)
            return
        if route == "/api/bili/login/poll":
            self.send_json(bili_login_poll((body.get("key") or "").strip()))
            return
        if route == "/api/bili/logout":
            self.send_json(bili_logout())
            return
        if route == "/api/watchlist/add":
            self.send_json(watch_add(body))
            return
        if route == "/api/watchlist/remove":
            self.send_json(watch_remove((body.get("id") or "").strip()))
            return
        if route == "/api/reminders/ack":
            self.send_json(reminder_ack((body.get("id") or "").strip()))
            return
        self.send_error(404)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        route = urllib.parse.unquote(parsed.path)
        q = urllib.parse.parse_qs(parsed.query)

        if route in ("/", "/welcome.html"):
            p = ROOT / "welcome.html"
            if not p.is_file():
                p = ROOT / "index.html"
            self.send_file(p, "text/html; charset=utf-8", cache_control="no-store, max-age=0")
            return
        if route == "/index.html":
            self.send_file(ROOT / "index.html", "text/html; charset=utf-8", cache_control="no-store, max-age=0")
            return
        if route == "/health":
            self.send_json({"ok": True, "app": "CinemaHub", "time": time.strftime("%Y-%m-%d %H:%M:%S")})
            return
        if route == "/app_icon.png":
            p = ROOT / "icons" / "option_C.png"
            if not p.is_file():
                self.send_error(404)
                return
            self.send_file(p, "image/png", cache_control="public, max-age=86400")
            return
        if route == "/api/bili/play":
            bvid = (q.get("bvid") or [""])[0]
            self.send_json(bili_play_sources(bvid))
            return
        if route.startswith("/bili_stream/"):
            tok = route[len("/bili_stream/"):].strip("/")
            found = bili_stream_url(tok)
            if not found:
                self.send_error(404, "播放链接已过期，请重新打开视频")
                return
            url, bvid = found
            self.proxy_stream(url, self.headers.get("Range"), extra_headers={
                "User-Agent": BILI_UA,
                "Referer": "https://www.bilibili.com/video/%s/" % bvid,
                "Origin": "https://www.bilibili.com",
                "Cookie": _bili_auth().get("cookie") or "",
            })
            return
        if route == "/api/bili/status":
            a = _bili_auth()
            self.send_json({
                "loggedIn": bool(a.get("cookie")),
                "uname": a.get("uname") or "",
                "mid": a.get("mid") or 0,
                "face": a.get("face") or "",
            })
            return
        if route == "/api/bili/qr":
            key = (q.get("key") or [""])[0]
            png = bili_qr_png(key)
            if not png:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(png)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(png)
            return
        if route == "/api/bili/following":
            self.send_json(bili_following())
            return
        if route == "/api/bili/following_videos":
            self.send_json(_fetch_follow_videos())
            return
        if route == "/api/bili/preview":
            bvid = (q.get("bvid") or [""])[0]
            if not re.match(r"^BV[0-9A-Za-z]{6,}$", bvid or ""):
                self.send_error(400)
                return
            purl = bili_preview_url(bvid)
            if not purl:
                self.send_error(404)
                return
            self.send_response(302)
            self.send_header("Location", purl)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if route == "/api/watchlist":
            self.send_json({"items": _watch_load()})
            return
        if route == "/api/reminders":
            self.send_json(reminders_pending())
            return
        if route.startswith("/apps_cover/"):
            nm = route[len("/apps_cover/"):]
            if APP_MAP["data"] is None:
                try:
                    APP_MAP["data"] = json.loads((COVERS_DIR / "apps" / "map.json").read_text(encoding="utf-8"))
                except Exception:
                    APP_MAP["data"] = {}
            fn = APP_MAP["data"].get(nm)
            p = (COVERS_DIR / "apps" / fn) if fn else None
            if p and p.is_file():
                self.send_file(p, "image/jpeg", cache_control="public, max-age=86400")
                return
            self.send_error(404)
            return
        if route == "/api/feed":
            sid = (q.get("src") or ["popular"])[0]
            self.send_json(fetch_bili_feed(sid, force=("refresh" in q)))
            return
        if route.startswith("/bili_cover/"):
            bvid = route[len("/bili_cover/"):].strip("/")
            p = bili_cover_path(bvid)
            if not p:
                self.send_error(404)
                return
            self.send_file(p, "image/jpeg", cache_control="public, max-age=86400")
            return
        if route == "/api/online":
            items = []
            for s in ONLINE_SOURCES:
                it = {k: v for k, v in s.items() if k != "url"}
                it["cover"] = "/online_cover/" + s["id"]
                it["stream"] = "/online_stream/" + s["id"]
                items.append(it)
            self.send_json({"items": items})
            return
        if route.startswith("/online_cover/"):
            sid = route[len("/online_cover/"):].strip("/")
            p = COVERS_DIR / ("online_" + sid + ".jpg")
            if not p.is_file():
                self.send_error(404)
                return
            self.send_file(p, "image/jpeg")
            return
        if route.startswith("/online_stream/"):
            sid = route[len("/online_stream/"):].strip("/")
            src = ONLINE_MAP.get(sid)
            if not src:
                self.send_error(404)
                return
            self.proxy_stream(src["url"], self.headers.get("Range"))
            return
        if route == "/api/library":
            self.send_json(get_library(force=("refresh" in q)))
            return
        if route == "/api/open":
            item_id = (q.get("id") or [""])[0]
            path = FILE_MAP.get(item_id)
            if not path:
                self.send_json({"ok": False, "error": "未找到影片"}, 404)
                return
            if self.client_address[0] not in ("127.0.0.1", "::1"):
                self.send_json({"ok": False, "error": "仅本机可直接调起 VLC；远端设备请直接在线播放"}, 403)
                return
            if not os.path.isfile(VLC):
                self.send_json({"ok": False, "error": "未找到 VLC"}, 500)
                return
            try:
                subprocess.Popen([VLC, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.send_json({"ok": True})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return
        if route == "/api/dirs":
            extra = ROOT / "dirs.txt"
            lines = [l.strip() for l in extra.read_text(encoding="utf-8").splitlines() if l.strip()] if extra.exists() else []
            self.send_json({"default": DEFAULT_DIRS, "extra": lines})
            return
        if route.startswith("/media/"):
            item_id = route[len("/media/"):]
            path = FILE_MAP.get(item_id)
            if not path:
                get_library()
                path = FILE_MAP.get(item_id)
            if not path:
                self.send_error(404)
                return
            self.send_file(path, range_header=self.headers.get("Range"))
            return
        if route.startswith("/cover/"):
            cover_id = route[len("/cover/"):]
            path = COVER_MAP.get(cover_id)
            if not path:
                get_library()
                path = COVER_MAP.get(cover_id)
            if not path:
                self.send_error(404)
                return
            self.send_file(path, "image/jpeg")
            return
        self.send_error(404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128  # 默认 5，在海报并发加载时会造成连接排队/拒绝


def main():
    threading.Thread(target=lambda: get_library(force=True), daemon=True).start()
    threading.Thread(target=_reminder_loop, daemon=True).start()
    srv = Server(("0.0.0.0", PORT), Handler)
    print("CinemaHub listening on http://127.0.0.1:%d" % PORT, flush=True)
    print("LAN: http://%s:%d" % (local_ip(), PORT), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
