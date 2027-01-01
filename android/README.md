# 悦己TV · Android 客户端

轻量的 Android WebView 壳（约 70 KB，无第三方依赖），用来在手机 / 平板上访问**同一 Wi-Fi 下电脑端运行的悦己TV 服务**。

> 手机端是「随身访问端」：视频文件扫描（ffprobe/ffmpeg）、B站登录态高清代理、DLNA、系统提醒等核心逻辑都在电脑端 `server.py` 中运行，手机端只是把它显示出来。电脑端需要保持开机并运行悦己TV。

## 安装

- 系统要求：Android 8.0+（minSdk 26），arm / arm64 / x86 通用（纯 Java + 系统 WebView，无 native 库）
- APK：[Releases v0.1.0](https://github.com/buddy-G0323/yueji-tv/releases/tag/v0.1.0) 资产 `yueji-tv-android-v0.1.0.apk`（同仓库备份 [`dist/yueji-tv-android-v0.1.0.apk`](dist/yueji-tv-android-v0.1.0.apk)，70435 字节，v2/v3 签名）
- 传到手机后点击安装（首次安装需允许「安装未知来源应用」）

## 使用

1. 电脑端启动悦己TV（`python app.py` 或双击桌面快捷方式）；欢迎页底部会显示局域网地址，如 `http://192.168.1.100:8099`
2. 手机与电脑连接**同一个 Wi-Fi**
3. 打开 App：
   - 首次会显示连接页：点「自动搜索电脑端」（扫描当前 /24 网段的 `8099/health`），或直接输入电脑地址（如 `192.168.1.100`，会自动补全 `http://` 和 `:8099`），点「打开悦己TV」
   - 之后每次打开直接进入，地址保存在本机
4. 使用说明
   - **左侧边缘「≡」把手**：打开设置 → 修改地址 / 自动搜索 / 重新加载 / 清除网页数据（会退出所有登录）
   - **返回键**：先在网页内后退；到首页后再按一次退出 App
   - **全屏视频**：页面内全屏按钮 / 视频全屏由原生层接管，自动隐藏状态栏并横屏显示（页面内视频元素全屏）
   - **登录态保持**：WebView 开启 Cookie、DOM Storage 并持久化到应用私有目录——B站扫码、抖音、红果等网页登录一次即长期保持；清除网页数据才会退出
   - **首页地址提示**：欢迎页底部「手机 / 平板 / 电视：同一 Wi-Fi 打开 http://…:8099」即当前电脑地址

## 常见问题

| 现象 | 处理 |
|---|---|
| 自动搜索找不到 | 确认手机与电脑同一 Wi-Fi（非访客网络，路由器未开 AP 隔离）；电脑防火墙需允许 Python 的专用网络入站；直接手动输入地址即可 |
| 打开后白屏 / 无法连接 | 点「≡」→ 重新搜索或修改地址；确认电脑端 `http://127.0.0.1:8099/health` 可访问 |
| 抖音 / 红果要重新登录 | 正常不会——WebView 的 Cookie 已持久化；如果之前手动点过「清除网页数据」则需要重新登录一次；个别站点若限制 WebView 外链登录，可在站点内用手机号 / 扫码登录，之后保持 |
| 同一 Wi-Fi 下页面加载慢 | 检查电脑端是否被系统休眠；4K 在线片源依赖电脑带宽与代理 |
| 手机与电脑不在同一网络 | 手机端无法直连，需回家在同一 Wi-Fi 下使用（不支持公网穿透） |

## 重新构建（无需 Gradle / Android Studio）

依赖：JDK 17 + Android SDK（`platforms/android-34/android.jar`、`build-tools/34.0.0`）

```bash
python android/build_apk.py --jdk <JDK17目录> --sdk <Android SDK目录>
# 或设置 JAVA_HOME / ANDROID_HOME 后直接：python android/build_apk.py
```

脚本依次执行：`aapt2 compile` → `aapt2 link` → `javac` → `d8` → 打包 `classes.dex` → `zipalign` → `apksigner sign` → `apksigner verify`，产物在 `dist/yueji-tv-android-v0.1.0.apk`。

**签名**：`keystore/yueji-tv.keystore`（alias `yueji`，storepass / keypass 均为 `yueji2027`）。这是自签名分发的公开测试密钥，请保留它——后续版本用同一 keystore 签名才能覆盖安装。

## 目录结构

```
android/
├── AndroidManifest.xml          # 包名 com.yueji.tv，minSdk 26 / target 34，明文 HTTP
├── src/com/yueji/tv/MainActivity.java   # 全部逻辑：WebView 壳 + 连接页 + 自动搜索 + 全屏视频
├── res/values/strings.xml       # 应用名「悦己TV」
├── res/mipmap-*/ic_launcher.png # 图标（由 icons/yuji_icon.ico 生成）
├── keystore/yueji-tv.keystore   # 自签名密钥（公开测试用）
├── build_apk.py                 # 命令行构建脚本
└── dist/yueji-tv-android-v0.1.0.apk
```
