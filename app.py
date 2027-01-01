# -*- coding: utf-8 -*-
"""悦己TV — 原生桌面应用入口（无边框 macOS 风格窗口；pywebview + WebView2）。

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


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


u.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                           ctypes.c_int, ctypes.c_int, ctypes.c_uint]
u.GetAsyncKeyState.restype = ctypes.c_short

WINDOW = {"win": None}  # 模块级引用，不进入 js_api 属性内省范围
_MOVE_LOCK = threading.Lock()
_MOVE_STATE = {"seq": 0}

# 应用内平台窗口：与主窗口共享同一个 WebView2 持久化用户数据目录（webview_data），
# 登录一次后 cookie / localStorage 长期保留，无需每次重新登录。
PLATFORM_WINDOWS = {
    "douyin": ("抖音", "https://www.douyin.com/"),
    "hongguo": ("红果短剧", "https://www.hongguoduanju.com/"),
}

# 原生窗口拖动状态：由 Python 线程直接跟踪物理光标，不经过 JS 坐标与 IPC。
_DRAG_LOCK = threading.Lock()
_DRAG_STATE = {"active": False, "seq": 0}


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
                    if buf.value.startswith("悦己TV"):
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


def _ui_scale(h):
    """Win32 物理像素 / WebView2 CSS 逻辑像素 比例（192 DPI → 2.0）。"""
    try:
        return max(1.0, float(u.GetDpiForWindow(h)) / 96.0)
    except Exception:
        return 1.0


def _drag_track(h, seq):
    """窗口跟随物理光标移动，直到左键松开或收到 drag_end。

    光标与窗口位置同属物理像素坐标系，1:1 位移，不涉及 DPI 换算；
    窗口移动不会改变光标屏幕坐标，因此不存在 JS clientX 那种反馈回路；
    每帧直接 SetWindowPos，不经过 WebView2 消息队列，无 IPC 排队延迟。
    """
    try:
        pt = POINT()
        if not u.GetCursorPos(ctypes.byref(pt)):
            return
        cx0, cy0 = pt.x, pt.y
        if u.IsZoomed(h):          # 最大化时先还原（原生拖动行为：拖走即还原）
            u.ShowWindow(h, 9)     # SW_RESTORE
            time.sleep(0.04)
        r = RECT()
        if not u.GetWindowRect(h, ctypes.byref(r)):
            return
        x0, y0 = r.left, r.top
        last = (x0, y0)
        while True:
            with _DRAG_LOCK:
                if not _DRAG_STATE["active"] or _DRAG_STATE["seq"] != seq:
                    return
            if not (u.GetAsyncKeyState(0x01) & 0x8000):
                break              # 左键已松开（兜底：即使 pointerup 丢失也会停止）
            if not u.GetCursorPos(ctypes.byref(pt)):
                break
            nx, ny = x0 + (pt.x - cx0), y0 + (pt.y - cy0)
            if (nx, ny) != last:
                u.SetWindowPos(h, 0, nx, ny, 0, 0, 0x0001 | 0x0004 | 0x0010)
                last = (nx, ny)
            time.sleep(0.006)      # ≈166Hz 采样，高于屏幕刷新率
    except Exception:
        _log_error()
    finally:
        with _DRAG_LOCK:
            if _DRAG_STATE["seq"] == seq:
                _DRAG_STATE["active"] = False


def _open_web_window(title, url):
    """在应用内新开独立 WebView2 窗口（同一 storage_path → cookie 持久共享）。"""
    try:
        import webview
        webview.create_window(
            title, url, width=1320, height=880, min_size=(420, 520),
            background_color="#ffffff", text_select=True,
        )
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
        """返回 CSS 逻辑像素 [left, top, width, height]，供前端实现确定性窗口拖动。"""
        try:
            h = self._hwnd()
            if not h:
                return [0, 0, 0, 0]
            r = RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            s = _ui_scale(h)
            return [round(r.left / s), round(r.top / s),
                    round((r.right - r.left) / s), round((r.bottom - r.top) / s)]
        except Exception:
            _log_error()
            return [0, 0, 0, 0]

    def move_to(self, x, y, seq=0):
        """接收 CSS 逻辑像素坐标，换算为 Win32 物理像素；按序号丢弃乱序到达的旧坐标。"""
        try:
            with _MOVE_LOCK:
                if int(seq) < _MOVE_STATE["seq"]:
                    return
                _MOVE_STATE["seq"] = int(seq)
                h = self._hwnd()
                if h:
                    s = _ui_scale(h)
                    u.SetWindowPos(h, 0, round(int(x) * s), round(int(y) * s), 0, 0,
                                   0x0001 | 0x0004 | 0x0010)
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

    def drag_begin(self):
        """开始跟手拖动：Python 线程直接以物理光标坐标驱动窗口。"""
        try:
            h = self._hwnd()
            if not h:
                return False
            with _DRAG_LOCK:
                if _DRAG_STATE["active"]:
                    return True
                _DRAG_STATE["active"] = True
                _DRAG_STATE["seq"] += 1
                seq = _DRAG_STATE["seq"]
            threading.Thread(target=_drag_track, args=(h, seq), daemon=True).start()
            return True
        except Exception:
            _log_error()
            return False

    def drag_end(self):
        """结束拖动（左键松开时由前端调用；Python 侧另有按键状态兜底）。"""
        try:
            with _DRAG_LOCK:
                _DRAG_STATE["active"] = False
                _DRAG_STATE["seq"] += 1
        except Exception:
            _log_error()

    def open_platform(self, platform):
        """应用内独立窗口打开抖音 / 红果；共享持久化用户数据目录，登录态长期保持。"""
        try:
            key = str(platform or "").strip().lower()
            item = PLATFORM_WINDOWS.get(key)
            if not item:
                return False
            title, url = item
            threading.Thread(target=_open_web_window, args=(title, url), daemon=True).start()
            return True
        except Exception:
            _log_error()
            return False


def main():
    if not _acquire_single_instance():
        _show_existing()
        return
    if not ensure_server():
        ctypes.windll.user32.MessageBoxW(
            None, "本地服务启动失败，请检查 8099 端口或重启应用。", "悦己TV", 0x10
        )
        return
    if _show_existing():
        return  # 窗口已存在则前置，避免重复创建
    import webview
    from webview.platforms import edgechromium

    # Windows 11 26H2 + WebView2 159 下，未签名宿主进程启动的 WebView2 沙箱会失败，
    # 导致浏览器子进程立即退出、页面导航 ConnectionAborted、窗口白屏并触发 AppHang。
    # 默认参数组合（经 A/B 实测）：
    # - --no-sandbox：修复未签名宿主下 WebView2 沙箱初始化失败/白屏/AppHang
    # - --disable-features=AudioServiceSandbox,AudioServiceOutOfProcess：修复冷启动
    #   PipelineStatus::AUDIO_RENDERER_ERROR（MEDIA_ERR_DECODE）
    # - 2027-01-01 复测：Intel 32.0.101.7095 驱动下保留 GPU 合成；--disable-gpu-compositing
    #   会使 4K 稳态丢帧升到 42%，去掉后连续两次 A/B 均为 0% 丢帧、无解码错误
    extra_args = os.environ.get(
        "YUJI_WEBVIEW_ARGS",
        "--no-sandbox --disable-features=AudioServiceSandbox,AudioServiceOutOfProcess",
    )
    _BaseProps = edgechromium.CoreWebView2CreationProperties

    class _SafeProps(_BaseProps):
        @property
        def AdditionalBrowserArguments(self):
            return self._args

        @AdditionalBrowserArguments.setter
        def AdditionalBrowserArguments(self, value):
            self._args = (str(value) if value else "") + " " + extra_args
            _BaseProps.AdditionalBrowserArguments.__set__(self, self._args)

    edgechromium.CoreWebView2CreationProperties = _SafeProps

    debug_port = os.environ.get("YUJI_DEBUG_PORT")
    if debug_port:
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(debug_port)

    api = JsApi()
    win = webview.create_window(
        "悦己TV",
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
