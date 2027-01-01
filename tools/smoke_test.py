# -*- coding: utf-8 -*-
"""悦己TV桌面端冒烟测试（经 WebView2 CDP + Win32 响应性采样）。

用法：启动 app.py 时设置 YUJI_DEBUG_PORT=9222，然后运行本脚本。
"""
import ctypes
import json
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
BASE = "http://127.0.0.1:8099"
APP = r"D:\Users\buddy-1\Apps\CinemaHub\app.py"
PYW = r"C:\Users\buddy-1\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe"

u = ctypes.windll.user32
u.SendMessageTimeoutW.restype = ctypes.c_void_p
u.SendMessageTimeoutW.argtypes = [
    ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
]
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find_window(prefix="悦己TV", contains=False):
    found = []

    def cb(h, _):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                hit = (prefix in b.value) if contains else b.value.startswith(prefix)
                if hit:
                    found.append((h, b.value))
                    return False
        return True

    u.EnumWindows(CB(cb), 0)
    return found


def responsive(h, ms=1200):
    return bool(u.SendMessageTimeoutW(h, 0, 0, 0, 2, ms, None))


def main():
    try:
        u.SetProcessDPIAware()  # 测试进程也用物理像素坐标系（与 app.py 一致）
    except Exception:
        pass
    errors = []
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))
        print(("PASS " if ok else "FAIL ") + name + ("  " + detail if detail else ""), flush=True)
        if not ok:
            errors.append(name)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP)
        page = browser.contexts[0].pages[0]
        console_errors = []
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        # S1 欢迎页
        t0 = time.time()
        if not page.url.endswith("/welcome.html"):
            page.goto(BASE + "/welcome.html", wait_until="domcontentloaded")
        page.wait_for_selector(".poster", timeout=10000)
        check("S1 欢迎页渲染", page.locator(".poster").count() == 4,
              "4 张海报, %.2fs" % (time.time() - t0))
        imgs = page.evaluate("()=>[...document.querySelectorAll('.pbg')].map(i=>({src:i.src,ok:i.complete&&i.naturalWidth>0}))")
        check("S1b 海报图片加载", sum(1 for i in imgs if i["ok"]) >= 2,
              "%d/%d 已加载" % (sum(1 for i in imgs if i["ok"]), len(imgs)))

        # S2 JS API 暴露面（仅标量方法与状态，无 Window/WinForms 对象）
        api = page.evaluate("()=>Object.keys(window.pywebview?.api||{})")
        check("S2 JS API 纯净", set(api) == {"close", "drag", "drag_begin", "drag_end", "minimize",
                                              "toggle_max", "win_rect", "move_to", "is_maxed", "open_platform"},
              ",".join(api))

        # S3 进入主界面
        t0 = time.time()
        page.locator('.poster[data-key="feed"]').click()
        page.wait_for_selector("#viewtabs .tab", timeout=10000)
        check("S3 欢迎页→主界面", page.locator("#viewtabs .tab").count() == 4,
              "%.2fs" % (time.time() - t0))

        # S3b 拖动事件链路：页面 pointerdown/up 必须实时通知 drag_begin / drag_end
        #（真实光标跟踪在部分受限会话里无法注入系统输入，核心位移由 S3b2 单元验证）
        page.evaluate("""()=>{
          window.__dragCalls={begin:0,end:0};
          const api=window.pywebview&&window.pywebview.api;
          if(api&&api.drag_begin&&!api.__wrapped){
            const b=api.drag_begin.bind(api), e=api.drag_end.bind(api);
            api.drag_begin=()=>{window.__dragCalls.begin++; return b();};
            api.drag_end=()=>{window.__dragCalls.end++; return e();};
            api.__wrapped=true;
          }
        }""")
        strip = page.locator("#dragStrip").bounding_box()
        sx, sy = strip["x"] + strip["width"] * 0.5, strip["y"] + strip["height"] * 0.5
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move(sx + 30, sy + 12)
        page.wait_for_timeout(80)
        page.mouse.up()
        page.wait_for_timeout(180)
        calls = page.evaluate("()=>window.__dragCalls")
        check("S3b 拖动事件链路", calls["begin"] >= 1 and calls["end"] >= 1, str(calls))

        # S3b2 拖动核心位移（Python 线程按物理光标 1:1 移动窗口、松键/结束即停）
        sys.path.insert(0, r"D:\Users\buddy-1\Apps\CinemaHub")
        import app as app_mod

        class _FakeU:
            def __init__(self):
                self.gc = 0
                self.ka = 0
                self.moves = []

            def GetCursorPos(self, ref):
                pts = [(1000, 1000), (1040, 1020), (1080, 1040)]
                ref._obj.x, ref._obj.y = pts[min(self.gc, len(pts) - 1)]
                self.gc += 1
                return 1

            def GetAsyncKeyState(self, vk):
                self.ka += 1
                return 0x8000 if self.ka <= 2 else 0

            def IsZoomed(self, h):
                return False

            def GetWindowRect(self, h, ref):
                ref._obj.left, ref._obj.top = 300, 200
                return 1

            def SetWindowPos(self, h, after, x, y, cx, cy, flags):
                self.moves.append((x, y))
                return 1

        fu = _FakeU()
        real_u = app_mod.u
        app_mod.u = fu
        app_mod._DRAG_STATE["active"] = True
        app_mod._DRAG_STATE["seq"] = 77
        try:
            app_mod._drag_track(1, 77)
        finally:
            app_mod.u = real_u
            app_mod._DRAG_STATE["active"] = False
        check("S3b2 拖动核心位移", fu.moves == [(340, 220), (380, 240)], str(fu.moves))

        # S3c 本地 4K 播放质量 + 全屏按钮 / 快捷键
        t0 = time.time()
        page.locator('#viewtabs .tab[data-view="local"]').click()
        page.wait_for_timeout(300)
        page.locator("#grid .card").first.click()
        try:
            page.wait_for_function("()=>{const v=document.getElementById('player');return v.readyState>=3&&v.currentTime>0.2}", timeout=10000)
        except Exception:
            pass
        play_start = time.time() - t0
        page.wait_for_timeout(700)   # 预热：解码器/缓冲进入稳态后再统计

        def _quality():
            return page.evaluate("""()=>{const v=document.getElementById('player');
              const q=v.getVideoPlaybackQuality? v.getVideoPlaybackQuality() : {totalVideoFrames:0,droppedVideoFrames:0};
              return {drop:q.droppedVideoFrames,total:q.totalVideoFrames,ready:v.readyState,fsBtn:!!document.getElementById('pFull')};}""")

        q0 = _quality()
        page.wait_for_timeout(1500)
        q1 = _quality()
        q = {"drop": q1["drop"] - q0["drop"], "total": q1["total"] - q0["total"],
             "ready": q1["ready"], "fsBtn": q1["fsBtn"]}
        page.locator("#pFull").click()
        page.wait_for_timeout(400)
        fs = page.evaluate("()=>!!(document.fullscreenElement||document.body.classList.contains('cinema'))")
        page.keyboard.press("f")
        page.wait_for_timeout(300)
        fs_off = not page.evaluate("()=>!!(document.fullscreenElement||document.body.classList.contains('cinema'))")
        page.locator("#pClose").click()
        page.wait_for_timeout(200)
        drop_rate = (q["drop"] / q["total"]) if q["total"] else 1
        check("S3c 播放流畅与全屏", q["ready"] >= 3 and q["total"] > 0 and drop_rate < 0.2 and q["fsBtn"] and fs and fs_off,
              "首帧=%.2fs, 丢帧=%d/%d (%.0f%%), 全屏切换=%s/%s" % (play_start, q["drop"], q["total"], drop_rate * 100, fs, fs_off))

        # S3d B站已登录最高画质直连（DASH 音视频代理）
        page.locator('#viewtabs .tab[data-view="feed"]').click()
        page.wait_for_timeout(300)
        page.locator("#feedShelf .vcard").first.click()
        try:
            page.wait_for_function("()=>{const v=document.getElementById('player');return v.src.includes('/bili_stream/')&&v.readyState>=3}", timeout=12000)
        except Exception:
            pass
        bq = page.evaluate("""()=>{const v=document.getElementById('player'),a=document.getElementById('biliAudio');
          return {spec:document.getElementById('pSpec').textContent,src:v.src,w:v.videoWidth,h:v.videoHeight,asrc:a.getAttribute('src')||''};}""")
        page.locator("#pClose").click()
        page.wait_for_timeout(200)
        ok_hd = "/bili_stream/" in bq["src"] and max(bq["w"], bq["h"]) >= 1080 and "已登录最高画质直连" in bq["spec"]
        check("S3d B站最高画质直连", ok_hd, "%s · %dx%d · 音频=%s" % (bq["spec"][:36], bq["w"], bq["h"], bool(bq["asrc"])))

        # S3e 抖音 / 红果应用内独立窗口（共享持久化用户数据目录，登录一次长期保持）
        opened = []
        for key, mark in [("hongguo", "红果"), ("douyin", "抖音")]:
            r = page.evaluate("k=>window.pywebview.api.open_platform(k)", key)
            ws = []
            for _ in range(60):
                time.sleep(0.25)
                ws = find_window(mark, contains=True)
                if ws:
                    break
            ok_w = bool(ws)
            if ok_w:
                time.sleep(0.8)
                u.PostMessageW(ws[0][0], 0x0010, 0, 0)  # WM_CLOSE
                for _ in range(25):
                    time.sleep(0.2)
                    if not find_window(mark, contains=True):
                        break
                ok_w = not find_window(mark, contains=True)
            opened.append(ok_w)
        check("S3e 应用内平台窗口(抖音/红果)", all(opened), "红果=%s 抖音=%s" % (opened[0], opened[1]))

        # S4 各视图切换
        for view, label, content in [("feed", "刷视频", "#feedShelf"), ("local", "本地片库", "#grid"),
                                     ("online", "在线片源", "#onlineGrid"), ("apps", "片源导航", "#appsGrid")]:
            t0 = time.time()
            page.locator('#viewtabs .tab[data-view="%s"]' % view).click()
            page.wait_for_timeout(450)
            vis = page.evaluate("()=>['feedView','localView','onlineView','appsView'].filter(id=>getComputedStyle(document.getElementById(id)).display!=='none').length")
            cnt = page.locator(content).evaluate("e=>e.children.length")
            check("S4 视图[%s]" % label, vis == 1 and cnt > 0,
                  "%.2fs, %s 子元素=%d" % (time.time() - t0, content, cnt))

        # S5 高频切换压力 + Win32 响应性
        wins = find_window()
        h = wins[0][0] if wins else 0
        bad = 0
        t0 = time.time()
        for i in range(24):
            v = ["feed", "local", "online", "apps"][i % 4]
            page.locator('#viewtabs .tab[data-view="%s"]' % v).click()
            if h and not responsive(h, 800):
                bad += 1
        check("S5 高频点击无卡死", bad == 0, "24 次切换 / %.2fs / 无响应=%d" % (time.time() - t0, bad))

        # S6 后端并发压测期间 UI 响应性
        def hit(path):
            t = time.time()
            try:
                r = urllib.request.urlopen(BASE + path, timeout=15)
                r.read()
                return time.time() - t, r.status
            except Exception:
                return time.time() - t, -1

        paths = ["/health", "/api/library", "/api/online", "/api/feed?src=mix",
                 "/api/bili/status", "/api/watchlist", "/api/reminders"] * 4
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=16) as ex:
            res = list(ex.map(hit, paths))
        ui_ok = responsive(h, 1200) if h else False
        ok_count = sum(1 for _, s in res if s == 200)
        check("S6 并发请求下 UI 响应", ui_ok and ok_count == len(res),
              "%d/%d 成功, max=%.2fs, UI响应=%s" % (ok_count, len(res), max(x[0] for x in res), ui_ok))

        # S7 三色圆点：最小化 / 还原 / 最大化 / 还原
        page.evaluate("()=>window.pywebview.api.minimize()")
        page.wait_for_timeout(400)
        min_ok = bool(u.IsIconic(h)) if h else False
        page.evaluate("()=>window.pywebview.api.toggle_max()")
        page.wait_for_timeout(400)
        max_ok = (not u.IsIconic(h)) and bool(u.IsZoomed(h)) if h else False
        page.evaluate("()=>window.pywebview.api.toggle_max()")
        page.wait_for_timeout(400)
        restore_ok = responsive(h) and not u.IsZoomed(h) and not u.IsIconic(h) if h else False
        check("S7 最小化/最大化/还原", min_ok and max_ok and restore_ok,
              "min=%s max=%s restore=%s" % (min_ok, max_ok, restore_ok))

        # S8 页面错误统计
        check("S8 无前端异常", len(console_errors) == 0,
              "; ".join(console_errors[:3])[:200])

        # S9 通过左上角红点关闭
        try:
            page.locator('#winClose').click()
            page.wait_for_timeout(1500)
        except Exception as e:
            if "TargetClosed" not in type(e).__name__ and "closed" not in str(e).lower():
                raise
        closed = len(find_window()) == 0
        check("S9 三色圆点关闭", closed)

        browser.close()

    # S10 单实例 + 重启（等 S9 进程彻底退出释放互斥量；p2 必须自行退出）
    env = dict(__import__("os").environ)
    env["YUJI_DEBUG_PORT"] = "9222"
    t_end = time.time() + 10
    while time.time() < t_end and find_window():
        time.sleep(0.3)
    time.sleep(1.5)
    p1 = None
    for _ in range(4):
        p1 = subprocess.Popen([PYW, APP], env=env)
        time.sleep(1.5)
        if p1.poll() is None:
            break
    t0 = time.time()
    while time.time() - t0 < 25 and not find_window():
        time.sleep(0.5)
    time.sleep(0.8)
    p2 = subprocess.Popen([PYW, APP], env=env)
    t1 = time.time()
    while time.time() - t1 < 15 and p2.poll() is None:
        time.sleep(0.25)
    wins = find_window()
    check("S10 单实例与重启", len(wins) == 1 and p2.poll() is not None and responsive(wins[0][0]),
          "窗口数=%d, 进程2退出=%s" % (len(wins), p2.poll() is not None))

    print("\nSUMMARY: %d/%d PASS" % (len(results) - len(errors), len(results)), flush=True)
    if errors:
        print("FAILED:", ", ".join(errors), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
