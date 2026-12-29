# -*- coding: utf-8 -*-
"""悦己影库 — 原生桌面应用入口（无边框 macOS 风格窗口；pywebview + WebView2）。"""
import ctypes
import os
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get("YUJI_PORT") or os.environ.get("PORT") or "8099")
URL = "http://127.0.0.1:%d/welcome.html" % PORT
ICON = APP_DIR / "icons" / "yuji_icon.ico"
ERRLOG = APP_DIR / "app_error.log"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=1) as r:
            return r.status == 200
    except Exception:
        return False


def ensure_server():
    if _health():
        return True
    subprocess.Popen(
        [sys.executable, str(APP_DIR / "server.py")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW,
    )
    for _ in range(60):
        time.sleep(0.25)
        if _health():
            return True
    return False


def _log_error():
    try:
        with open(ERRLOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n") + traceback.format_exc() + "\n")
    except Exception:
        pass


def _show_existing():
    try:
        u = ctypes.windll.user32
        h = u.FindWindowW(None, "悦己影库")
        if h:
            u.ShowWindow(h, 9)  # SW_RESTORE
            u.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


def warm_window():
    """窗口出现后：强制显示 + 前置 + 设置标题栏/任务栏图标。"""
    try:
        u = ctypes.windll.user32
        hwnd = 0
        for _ in range(40):
            hwnd = u.FindWindowW(None, "悦己影库")
            if hwnd:
                break
            time.sleep(0.2)
        if not hwnd:
            return
        # strip native caption bar (pywebview frameless may fall back to a captioned window)
        GWL_STYLE = -16
        WS_CAPTION = 0x00C00000
        st = u.GetWindowLongW(hwnd, GWL_STYLE) & 0xFFFFFFFF
        if st & WS_CAPTION:
            st = (st & ~WS_CAPTION) | 0x00040000  # keep resizable frame
            u.SetWindowLongW(hwnd, GWL_STYLE, ctypes.c_long(st).value)
            u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0020 | 0x0002 | 0x0001 | 0x0004)
        u.ShowWindow(hwnd, 5)
        u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0003)
        u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0003)
        u.SetForegroundWindow(hwnd)
        small = u.LoadImageW(None, str(ICON), 1, 16, 16, 0x10)
        big = u.LoadImageW(None, str(ICON), 1, 48, 48, 0x10)
        if small:
            u.SendMessageW(hwnd, 0x0080, 0, small)
        if big:
            u.SendMessageW(hwnd, 0x0080, 1, big)
    except Exception:
        _log_error()


class JsApi:
    """暴露给页面 JS 的窗口控制（左上角三色圆点）。"""

    def __init__(self):
        self.win = None
        self.maxed = False

    def minimize(self):
        try:
            if self.win:
                self.win.minimize()
        except Exception:
            _log_error()

    def toggle_max(self):
        try:
            if not self.win:
                return
            if self.maxed:
                self.win.restore()
            else:
                self.win.maximize()
            self.maxed = not self.maxed
        except Exception:
            _log_error()

    def close(self):
        try:
            if self.win:
                self.win.destroy()
        except Exception:
            _log_error()

    def drag(self):
        """让无边框窗口可按住顶部栏拖动。"""
        try:
            u = ctypes.windll.user32
            h = u.FindWindowW(None, "悦己影库")
            if h:
                u.ReleaseCapture()
                u.SendMessageW(h, 0x00A1, 2, 0)  # WM_NCLBUTTONDOWN / HTCAPTION
        except Exception:
            _log_error()


def main():
    ensure_server()
    if _show_existing():
        return  # 单实例：已存在窗口则前置
    import webview
    api = JsApi()
    win = webview.create_window(
        "悦己影库",
        URL,
        width=1440,
        height=900,
        min_size=(1020, 640),
        background_color="#f5f5f7",
        frameless=True,
        easy_drag=False,
        js_api=api,
    )
    api.win = win
    threading.Thread(target=warm_window, daemon=True).start()
    webview.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _log_error()
        raise
