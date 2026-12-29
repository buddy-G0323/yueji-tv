# -*- coding: utf-8 -*-
"""悦己影库 — 原生桌面应用入口（无边框 macOS 风格窗口；pywebview + WebView2）。

关键约束（2026-12-29 修复）：
- js_api 对象绝不可持有 pywebview Window / WinForms 对象引用。pywebview 启动时会
  递归内省 js_api 的全部公开属性，Window → Form → AccessibilityObject.Bounds 会触发
  无限递归，直接阻塞 GUI 线程并导致窗口白屏/无响应。
- 所有窗口控制均通过 Win32 非阻塞消息完成，避免在 WebView2 JS 回调中重入 GUI 线程。
"""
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
PORT = int(os.environ.get("YUJI_PORT") or "8099")
URL = "http://127.0.0.1:%d/welcome.html" % PORT
ICON = APP_DIR / "icons" / "yuji_icon.ico"
ERRLOG = APP_DIR / "app_error.log"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MUTEX_NAME = "Local\\YujiTV_SingleInstance_v2"

u = ctypes.windll.user32
u.FindWindowW.restype = ctypes.c_void_p
u.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
u.SendMessageTimeoutW.restype = ctypes.c_void_p
u.SendMessageTimeoutW.argtypes = [
    ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
]


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

WINDOW = {"win": None}  # 模块级引用，不进入 js_api 属性内省范围


def _log_error():
    try:
        with open(ERRLOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n") + traceback.format_exc() + "\n")
    except Exception:
        pass


def _acquire_single_instance():
    """命名互斥量保证单实例；返回 True 表示本进程是首个实例。"""
    try:
        k = ctypes.windll.kernel32
        k.CreateMutexW.restype = ctypes.c_void_p
        k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        h = k.CreateMutexW(None, False, MUTEX_NAME)
        if not h:
            return True
        return k.GetLastError() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def _find_app_window():
    """按标题前缀查找本应用顶层窗口（不依赖精确标题）。"""
    try:
        CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        found = []

        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd):
                n = u.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value.startswith("悦己影库"):
                        found.append(hwnd)
                        return False
            return True

        u.EnumWindows(CB(cb), 0)
        return found[0] if found else 0
    except Exception:
        return 0


def _show_existing():
    h = _find_app_window()
    if not h:
        return False
    try:
        u.ShowWindow(h, 9)  # SW_RESTORE
        u.SetForegroundWindow(h)
        return True
    except Exception:
        return False


def _health(timeout=2):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=timeout) as r:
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
    for _ in range(40):
        time.sleep(0.25)
        if _health():
            return True
    return False


def warm_window():
    """窗口出现后：平滑置顶一次（不反复抢焦点）+ 去原生标题栏 + 任务栏图标。"""
    try:
        hwnd = 0
        for _ in range(40):
            hwnd = _find_app_window()
            if hwnd:
                break
            time.sleep(0.2)
        if not hwnd:
            return
        GWL_STYLE = -16
        WS_CAPTION = 0x00C00000
        st = u.GetWindowLongW(hwnd, GWL_STYLE) & 0xFFFFFFFF
        if st & WS_CAPTION:
            st = (st & ~WS_CAPTION) | 0x00040000  # 保留可调整边框
            u.SetWindowLongW(hwnd, GWL_STYLE, ctypes.c_long(st).value)
            u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0020 | 0x0002 | 0x0001 | 0x0004)
        u.ShowWindow(hwnd, 5)
        u.SetForegroundWindow(hwnd)
        small = u.LoadImageW(None, str(ICON), 1, 16, 16, 0x10)
        big = u.LoadImageW(None, str(ICON), 1, 48, 48, 0x10)
        if small:
            u.SendMessageTimeoutW(hwnd, 0x0080, 0, small, 2, 300, None)  # WM_SETICON / ICON_SMALL
        if big:
            u.SendMessageTimeoutW(hwnd, 0x0080, 1, big, 2, 300, None)    # WM_SETICON / ICON_BIG
    except Exception:
        _log_error()


class JsApi:
    """暴露给页面 JS 的窗口控制（左上角三色圆点）。

    仅包含布尔状态与无参方法；禁止持有 Window / WinForms 对象，
    否则 pywebview 的 js_api 内省会递归遍历 .NET 无障碍树导致 GUI 卡死。
    """

    def __init__(self):
        self.maxed = False

    def _hwnd(self):
        return _find_app_window()

    def win_rect(self):
        """返回 [left, top, width, height]，供前端实现确定性窗口拖动。"""
        try:
            h = self._hwnd()
            if not h:
                return [0, 0, 0, 0]
            r = RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            return [int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top)]
        except Exception:
            _log_error()
            return [0, 0, 0, 0]

    def move_to(self, x, y):
        """按屏幕坐标移动无边框窗口（SWP_NOSIZE|SWP_NOZORDER|SWP_NOACTIVATE）。"""
        try:
            h = self._hwnd()
            if h:
                u.SetWindowPos(h, 0, int(x), int(y), 0, 0, 0x0001 | 0x0004 | 0x0010)
        except Exception:
            _log_error()

    def is_maxed(self):
        try:
            h = self._hwnd()
            return bool(u.IsZoomed(h)) if h else False
        except Exception:
            return False

    def minimize(self):
        try:
            h = self._hwnd()
            if h:
                u.ShowWindow(h, 6)  # SW_MINIMIZE
        except Exception:
            _log_error()

    def toggle_max(self):
        try:
            h = self._hwnd()
            if not h:
                return
            if self.maxed or u.IsZoomed(h):
                u.ShowWindow(h, 9)  # SW_RESTORE
                self.maxed = False
            else:
                u.ShowWindow(h, 3)  # SW_MAXIMIZE
                self.maxed = True
        except Exception:
            _log_error()

    def close(self):
        try:
            h = self._hwnd()
            if h:
                # 非阻塞投递 WM_CLOSE，避免在 WebView2 JS 回调中重入销毁窗口
                u.PostMessageW(h, 0x0010, 0, 0)
            else:
                win = WINDOW.get("win")
                if win:
                    threading.Timer(0.05, win.destroy).start()
        except Exception:
            _log_error()

    def drag(self):
        """非阻塞启动系统原生窗口拖动（避免 SendMessage WM_NCLBUTTONDOWN 的模态消息循环死锁）。"""
        try:
            h = self._hwnd()
            if h:
                u.PostMessageW(h, 0x0112, 0xF010 | 2, 0)  # WM_SYSCOMMAND / SC_MOVE | HTCAPTION
        except Exception:
            _log_error()


def main():
    if not _acquire_single_instance():
        _show_existing()
        return
    if not ensure_server():
        ctypes.windll.user32.MessageBoxW(
            None, "本地服务启动失败，请检查 8099 端口或重启应用。", "悦己影库", 0x10
        )
        return
    if _show_existing():
        return  # 窗口已存在则前置，避免重复创建
    import webview
    from webview.platforms import edgechromium

    # Windows 11 26H2 + WebView2 159 下，未签名宿主进程启动的 WebView2 沙箱会失败，
    # 导致浏览器子进程立即退出、页面导航 ConnectionAborted、窗口白屏并触发 AppHang。
    # 注入 --no-sandbox --disable-gpu 绕开沙箱/核显合成异常（仅本地回环应用，风险可控）。
    _BaseProps = edgechromium.CoreWebView2CreationProperties

    class _SafeProps(_BaseProps):
        @property
        def AdditionalBrowserArguments(self):
            return self._args

        @AdditionalBrowserArguments.setter
        def AdditionalBrowserArguments(self, value):
            self._args = (str(value) if value else "") + " --no-sandbox --disable-gpu"
            _BaseProps.AdditionalBrowserArguments.__set__(self, self._args)

    edgechromium.CoreWebView2CreationProperties = _SafeProps

    debug_port = os.environ.get("YUJI_DEBUG_PORT")
    if debug_port:
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(debug_port)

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
    WINDOW["win"] = win
    # pywebview 默认 private_mode=True，会把 WebView2 UserDataFolder 设为随即被 GC 删除的
    # 临时目录，导致每次启动都要重建配置、白屏甚至卡死。改为固定持久化目录。
    storage = APP_DIR / "webview_data"
    storage.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=warm_window, daemon=True).start()
    webview.start(private_mode=False, storage_path=str(storage))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _log_error()
        raise
