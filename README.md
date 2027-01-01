# 悦己TV

> 一个**轻量、零后端依赖、开箱即用**的个人 4K 影视门户 + B站聚合桌面应用：  
> 本地海报墙媒体库 · 4K 在线公开片源 · 46 个正版片源导航入口 · B站多分区「破茧」信息流与关注动态 · 预约到点提醒 · macOS 风格原生窗口（Windows） · [Android 客户端](android/)。

界面预览见 [`docs/screenshots/`](docs/screenshots/)；Android 安装包见 [Releases v0.1.0](https://github.com/buddy-G0323/yueji-tv/releases/tag/v0.1.0)（仓库内备份 [`android/dist/yueji-tv-android-v0.1.0.apk`](android/dist/yueji-tv-android-v0.1.0.apk)，说明见 [android/README.md](android/README.md)）。

---

## 功能特性

| 模块 | 说明 |
|---|---|
| **全屏海报欢迎页** | 四栏全屏竖版海报（刷视频 / 本地片库 / 在线片源 / 片源导航）一字排开，悬停展宽、点击进入；手机竖屏自动堆叠，电视大屏支持方向键 + 回车 |
| **刷视频** | B站公开信息流：热门 / 排行榜 / 入站必刷；**破茧混合**把 10 个分区（科技、知识、音乐、影视、纪录片、游戏、动画、生活、时尚、舞蹈）排行榜交错打散，降低信息茧房；点击卡片在页内用 **B站官方嵌入播放器**播放 |
| **B站扫码登录** | 右上角「登录 B 站」→ 官方二维码 → 手机扫码确认；登录后解锁 **为你推荐**（账号个性化流）、**关注同步**、关注博主**最新视频海报墙**（悬停 0.3 秒自动 **静音预览** 最火片段） |
| **本地片库** | 扫描 `media/` 目录（或 `dirs.txt` 追加），`ffprobe` 识别分辨率 / 编码 / 时长 / 码率，`ffmpeg` 自动抽帧生成封面，自动区分 4K / 1080P，可浏览器直接播或一键调用 VLC |
| **在线片源** | 10 部合法公开片源：5 部 **4K（3840×2160）**——Big Buck Bunny 4K、Sintel 4K（Wikimedia CC BY 官方 2160P 转码）、3 部 Pexels 免费授权 4K 实拍——+ 5 部 1080P Blender 开源电影；服务端代理 Range 流、自动重试 429 |
| **片源导航** | 46 个合法入口，分 6 组（央媒公共文化 / 主流长视频 / 学习知识 / 海外合法免费 / CC 素材 / 避坑自检·举报），每站配「代表内容」海报与说明 |
| **关注 · 预约** | 自动同步 B站关注；抖音 / 红果等无公开接口的平台可手动加入清单；**预约到点提醒**：填好开播 / 更新时间，后台每 15 秒巡检，到点触发 Windows 系统通知 + 页面顶部提醒条 |
| **更多平台（抖音 / 红果）** | 「更多平台」卡片点击后在**应用内独立 WebView2 窗口**打开抖音网页版 / 红果短剧官网；与主窗口共享同一个持久化用户数据目录（`webview_data/`），登录一次后 cookie / localStorage 长期保留，下次打开无需重新登录 |
| **桌面形态** | `app.py` 用 pywebview（系统 WebView2）+ Win32 API 封装为**无边框原生窗口**（1440×900，最小 1020×640）；左上角三色圆点自绘 关闭 / 最小化 / 最大化；顶部 24px 拖动条 + 顶栏空白区均可拖动；单实例前置；自动拉起后台服务 |
| **手机端（Android）** | `android/` 轻量 WebView 客户端（约 70 KB，Android 8.0+）：同一 Wi-Fi 下自动搜索电脑端或手动填地址，全屏视频、返回键后退、WebView Cookie 持久化；需电脑端运行悦己TV 服务 |

### 与常见方案的关系

GitHub 上已有非常成熟的同类项目，本项目**不是**它们的替代品，定位是「**单机、免配置、免外网元数据、国内网络直连**的轻量一体化门户」：

- 媒体库 / 播放：**Jellyfin**（61k★）、**Kodi**（22k★）、**MyPlayerGO**（373★）
- 自托管导航面板：**Glance**（39k★）、**Homepage**（34k★）、**Dashy**（27k★）
- B站第三方客户端：**BBLL**（17.5k★）、**ATV-Bilibili-demo**（3.2k★）、**BiliSail**（1.4k★）、**DanmuTV**

差异点：单个 `server.py` 仅用 Python 标准库（零第三方依赖）即可运行；不依赖 TMDB 等在国内不能直连的在线元数据；把「本地库 + 在线公开片源 + 正版导航 + B站聚合 + 提醒 + 原生壳」做成一套完整链路。

---

## 快速开始

**环境**：Windows 10/11（桌面窗口壳依赖 WebView2，Win11 自带）；Python 3.10+。

```bash
# 1) 安装依赖（只有原生窗口和可选功能需要）
pip install -r requirements.txt

# 2) 放片源（可选）：把视频放进 media/ 下任意目录
#    media/4KDemo、media/电影、media/剧集 已被默认扫描

# 3) 启动
python server.py      # 仅服务：浏览器访问 http://127.0.0.1:8099
python app.py         # 完整体验：原生无边框窗口应用
```

Windows 也可直接双击 `run-server.bat` / `run-app.bat`。

**外部工具（可选）**：

| 工具 | 用途 | 放置方式 |
|---|---|---|
| `ffmpeg` / `ffprobe` | 本地片库识别分辨率与自动抽帧封面 | 放进 `bin/` 或加入 PATH，或设环境变量 `FFMPEG_PATH` / `FFPROBE_PATH` |
| VLC | 卡片「用 VLC 打开」 | 安装后自动探测，或设 `VLC_PATH` |

> 没有 ffmpeg 时本地片库仍可播放，只是没有自动识别参数和自动封面。

**可选 Python 包**：

```bash
pip install qrcode pillow   # B站扫码登录要生成二维码（缺了只是不显示二维码图）
pip install winotify        # Windows 预约到点系统通知（缺了只有页面顶部提醒条）
pip install pylnk3          # 仅 tools/make_shortcut.py 创建桌面快捷方式时使用
```

---

## 配置

| 方式 | 说明 |
|---|---|
| 环境变量 `YUJI_PORT` | 服务端口，默认 `8099` |
| 环境变量 `YUJI_MEDIA` | 媒体根目录，默认 `./media` |
| `dirs.txt` | 每行一个媒体目录，追加到默认目录之后 |
| `dirs.example.txt` | 示例 |

局域网访问：手机、平板、电视连同一 Wi-Fi，打开 `http://<本机IP>:8099`（欢迎页底部会实时显示当前地址）。

---

## Android 客户端（手机端）

`android/` 提供一个轻量 WebView 客户端（约 70 KB，Android 8.0+，纯 Java + 系统 WebView，无第三方依赖）：

- 安装包：[Releases v0.1.0](https://github.com/buddy-G0323/yueji-tv/releases/tag/v0.1.0) 资产 `yueji-tv-android-v0.1.0.apk`（仓库内备份 [`android/dist/yueji-tv-android-v0.1.0.apk`](android/dist/yueji-tv-android-v0.1.0.apk)）
- 用法：电脑端启动悦己TV → 手机连同一 Wi-Fi → 打开 App → 点「自动搜索电脑端」（或手动输入欢迎页底部显示的 `http://192.168.x.x:8099`）→ 打开；地址会记住
- 左侧边缘「≡」把手：修改地址 / 自动搜索 / 重新加载 / 清除网页数据（退出所有登录）
- WebView 开启 Cookie + DOM Storage 并持久化：B站扫码、抖音、红果登录一次长期保持；HTML5 视频全屏自动横屏；返回键 = 网页后退
- 说明：手机端是随身访问端，片库扫描、B站高清代理、提醒等依赖电脑端服务运行；重新构建见 [android/README.md](android/README.md)（`python android/build_apk.py --jdk <JDK17> --sdk <AndroidSDK>`）

---

## 目录结构

```
yuji-tv/
├── server.py              # 服务端：HTTP 服务、媒体扫描、在线片源代理、B站接口、提醒（仅标准库）
├── app.py                 # 桌面应用入口：pywebview 无边框窗口 + 窗口控制
├── welcome.html           # 全屏海报欢迎/导航页
├── index.html             # 主界面：刷视频 / 本地片库 / 在线片源 / 片源导航
├── covers/                # 在线片源封面 + 导航入口海报（46 张，covers/apps/）
├── icons/                 # 桌面图标（yuji_icon.ico 等）与生成脚本
├── tools/                 # 资源抓取/海报生成/快捷方式脚本
├── docs/screenshots/      # 界面截图
├── android/               # Android 客户端（WebView 壳源码、APK、构建脚本）
├── bin/                   # （自建）放 ffmpeg.exe / ffprobe.exe
│
├── secrets/bili_cookie.json   # 运行时生成：B站登录态（已在 .gitignore 中排除，不要提交）
├── covers/bili/               # 运行时生成：B站封面缓存（勿提交）
├── meta.json / watchlist.json # 运行时生成：探测缓存 / 关注预约清单
└── media/                     # （自建）你的本地视频
```

---

## 实现要点

- **零依赖服务端**：`http.server.ThreadingHTTPServer` 实现静态页、API、Range 视频流与在线代理；`/online_stream/<id>` 透传 Range 并统一 UA、429 自动重试。
- **本地媒体探测**：`ffprobe` 读流信息，结果按「路径 + 大小 + 修改时间」缓存到 `meta.json`；封面由 `ffmpeg -ss 3 -frames:v 1` 抽帧生成。
- **B站接口**：使用公开的 `x/web-interface/popular`、`ranking/v2`、`index/top/feed/rcmd`、`x/relation/followings`、`polymer/web-dynamic/v1/feed/space` 与官方 `player.bilibili.com` 嵌入播放器；扫码登录走 `passport.bilibili.com` 官方二维码流程；关注博主预览由 `player/playurl(qn=16, platform=html5)` 解析出低码率预览流并 302 跳转。
- **桌面窗口**：pywebview `frameless=True`，启动后用 Win32 `SetWindowLongW` 兜底去标题栏、`ShowWindow` 前置并设置任务栏图标；页面通过 `pywebview.api` 调用最小化 / 最大化 / 关闭。
- **原生窗口拖动（2027-01-01 重写）**：页面 `pointerdown` 只调用 `drag_begin()`、松开调 `drag_end()`；Python 线程以 `GetCursorPos` 物理光标坐标 + `SetWindowPos` 每 8ms 驱动窗口（1:1 位移，不经过 DOM `clientX` 反馈回路、DPI 换算与 WebView2 IPC 队列）。最大化时拖动先 `SW_RESTORE`；`GetAsyncKeyState(VK_LBUTTON)` 兜底松开。
- **应用内平台窗口（抖音 / 红果）**：`JsApi.open_platform(key)` 在独立线程里 `webview.create_window(title, url)` 开新窗口，与主窗口共享同一个 `storage_path`（`webview_data/`）→ Cookie / localStorage 持久化；网页访问（非桌面壳）时自动回退为新标签打开。
- **4K 播放参数（2027-01-01 A/B）**：WebView2 默认 `--no-sandbox --disable-features=AudioServiceSandbox,AudioServiceOutOfProcess`（保留 GPU 合成）。在 Intel 32.0.101.7095 驱动下，`--disable-gpu-compositing` 会使 4K 稳态丢帧升至 ~42%，去掉后 0% 丢帧、无 `MEDIA_ERR_DECODE`。

---

## 已知限制

- B站并未公开承诺这些接口，后续可能调整或触发风控；登录态只保存在本机 `secrets/`，不会上传。
- 抖音、红果短剧没有面向个人的公开内容接口，**无法同步关注与预约**，只能作为导航入口 + 手动「预约到点提醒」。
- 会员 / DRM 内容（腾讯、爱奇艺、优酷等）不接入、不破解。
- 在线 4K 片源体积较大（BBB 4K / Sintel 4K 约 1.1–1.3 GB），靠边下边播，网速一般时开头需要缓冲。
- 无边框窗口不支持拖拽边缘缩放，请用绿色圆点切换最大化 / 原尺寸。
- 仅在 Windows 11 + Python 3.13 下完整验证；其他系统未做测试。
- Android 客户端是 WebView 壳：需要电脑端运行悦己TV 服务且手机与电脑同一 Wi-Fi（自动搜索仅覆盖当前 /24 网段）；桌面端 `app.py` 的完整交互（无边框窗口拖动、应用内平台窗口、预约系统通知）仅 Windows 提供。
- 抖音 / 红果在应用内独立窗口打开并共享持久化用户数据目录，登录态由 WebView2 保存；但站点是否接受内置 WebView 登录由平台风控策略决定，必要时请在应用内窗口用手机号 / 扫码登录。

---

## 合规与免责声明

- 本项目**不托管、不抓取、不分发**任何未授权影视内容；仅支持：用户自有本地文件、CC / 公共领域授权内容、平台官方允许的嵌入播放器与公开接口。
- 与哔哩哔哩（上海宽娱数码科技有限公司）无任何关联；「哔哩哔哩」「bilibili」等名称与标识归其权利人所有。
- 在线片源版权：Blender Foundation 开源电影为 CC BY 授权（Big Buck Bunny / Sintel / Tears of Steel / Elephants Dream / Cosmos Laundromat）；Pexels 视频按 Pexels License 使用，**仓库不包含视频文件**，仅以其剧照作封面。
- 请勿将本软件用于任何侵权用途；使用第三方接口带来的账号、风控等风险由使用者自行承担。

## 许可

代码采用 [MIT License](LICENSE)。内嵌的第三方图片 / 视频素材版权归各自权利人所有，详见上文。
