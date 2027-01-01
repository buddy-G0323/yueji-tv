package com.yueji.tv;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebStorage;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * 悦己TV Android 客户端：WebView 壳，连接同一 Wi-Fi 下电脑端运行的悦己TV 服务
 * （http://<电脑IP>:8099）。网页数据、Cookie、登录态均由 WebView 持久化保存。
 */
public class MainActivity extends Activity {

    private static final int MATCH = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP = ViewGroup.LayoutParams.WRAP_CONTENT;
    private static final String PREFS = "yuji";
    private static final String KEY_URL = "server_url";
    private static final int DEFAULT_PORT = 8099;

    private FrameLayout root;
    private WebView web;
    private LinearLayout setupPanel;
    private EditText setupInput;
    private String serverUrl = "";
    private View customView;
    private WebChromeClient.CustomViewCallback customCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        root = new FrameLayout(this);
        setContentView(root);

        web = new WebView(this);
        configureWebView(web);
        root.addView(web, new FrameLayout.LayoutParams(MATCH, MATCH));

        setupPanel = buildSetupPanel();
        root.addView(setupPanel, new FrameLayout.LayoutParams(MATCH, MATCH));

        // 左侧边缘小把手：随时打开设置（换地址 / 重新搜索 / 清数据）
        TextView handle = new TextView(this);
        handle.setText("≡");
        handle.setTextSize(18);
        handle.setTextColor(Color.parseColor("#3a3a3c"));
        handle.setGravity(Gravity.CENTER);
        GradientDrawable hg = new GradientDrawable();
        hg.setColor(Color.parseColor("#D9FFFFFF"));
        hg.setCornerRadii(new float[]{0, 0, dp(14), dp(14), dp(14), dp(14), 0, 0});
        handle.setBackground(hg);
        handle.setPadding(dp(6), dp(14), dp(8), dp(14));
        handle.setElevation(dp(4));
        handle.setOnClickListener(v -> openSettings());
        FrameLayout.LayoutParams hlp = new FrameLayout.LayoutParams(WRAP, WRAP,
                Gravity.START | Gravity.CENTER_VERTICAL);
        root.addView(handle, hlp);

        serverUrl = getSharedPreferences(PREFS, MODE_PRIVATE).getString(KEY_URL, "");
        if (serverUrl != null && !serverUrl.isEmpty()) {
            showWeb(serverUrl);
        } else {
            showSetup();
        }
    }

    private int dp(int v) {
        return Math.round(getResources().getDisplayMetrics().density * v);
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show();
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void configureWebView(WebView w) {
        WebSettings ws = w.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setAllowFileAccess(true);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        ws.setUseWideViewPort(true);
        ws.setLoadWithOverviewMode(true);
        ws.setSupportMultipleWindows(false);
        ws.setJavaScriptCanOpenWindowsAutomatically(true);
        ws.setCacheMode(WebSettings.LOAD_DEFAULT);
        // 去掉 WebView 的 "wv" 标记，减少部分站点对内置 WebView 的拦截
        String ua = ws.getUserAgentString();
        if (ua != null && ua.contains("; wv")) {
            ws.setUserAgentString(ua.replace("; wv", ""));
        }
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(w, true);
        w.setBackgroundColor(Color.parseColor("#f5f5f7"));

        w.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()) {
                    toast("无法连接电脑端，请点左侧 ≡ 检查地址（需同一 Wi-Fi）");
                }
            }
        });

        w.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onShowCustomView(View view, CustomViewCallback callback) {
                if (customView != null) {
                    callback.onCustomViewHidden();
                    return;
                }
                customView = view;
                customCallback = callback;
                web.setVisibility(View.GONE);
                root.addView(customView, new FrameLayout.LayoutParams(MATCH, MATCH));
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }

            @Override
            public void onHideCustomView() {
                hideCustomView();
            }
        });
    }

    private void hideCustomView() {
        if (customView == null) return;
        root.removeView(customView);
        customView = null;
        web.setVisibility(web.getVisibility() == View.GONE && setupPanel.getVisibility() == View.GONE
                ? View.VISIBLE : web.getVisibility());
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (customCallback != null) {
            customCallback.onCustomViewHidden();
            customCallback = null;
        }
    }

    private LinearLayout buildSetupPanel() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackgroundColor(Color.parseColor("#f5f5f7"));
        int pad = dp(28);
        box.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("悦己TV");
        title.setTextSize(34);
        title.setTextColor(Color.parseColor("#1d1d1f"));
        title.setGravity(Gravity.CENTER);
        box.addView(title);

        TextView sub = new TextView(this);
        sub.setText("手机端 · 连接同一 Wi-Fi 下电脑端运行的悦己TV");
        sub.setTextSize(13);
        sub.setTextColor(Color.parseColor("#6e6e73"));
        sub.setGravity(Gravity.CENTER);
        sub.setPadding(0, dp(8), 0, dp(22));
        box.addView(sub);

        setupInput = new EditText(this);
        setupInput.setSingleLine(true);
        setupInput.setHint("http://192.168.1.100:8099");
        setupInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        setupInput.setTextSize(15);
        box.addView(setupInput, new LinearLayout.LayoutParams(MATCH, WRAP));

        Button open = new Button(this);
        open.setText("打开悦己TV");
        open.setOnClickListener(v -> {
            String u = normalize(setupInput.getText().toString());
            if (u.isEmpty()) {
                toast("请输入电脑端地址，或点自动搜索");
                return;
            }
            saveAndOpen(u);
        });
        box.addView(open, new LinearLayout.LayoutParams(MATCH, WRAP));

        Button scan = new Button(this);
        scan.setText("自动搜索电脑端");
        scan.setOnClickListener(v -> scanNetwork(setupInput));
        box.addView(scan, new LinearLayout.LayoutParams(MATCH, WRAP));

        TextView tip = new TextView(this);
        tip.setText("电脑端启动悦己TV 后，欢迎页底部会显示局域网地址\n（如 http://192.168.1.x:8099）\n首次访问请在电脑防火墙提示中点「允许」");
        tip.setTextSize(12);
        tip.setTextColor(Color.parseColor("#86868b"));
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, dp(18), 0, 0);
        box.addView(tip);
        return box;
    }

    private String normalize(String raw) {
        String s = raw == null ? "" : raw.trim();
        if (s.isEmpty()) return "";
        if (!s.startsWith("http://") && !s.startsWith("https://")) s = "http://" + s;
        int scheme = s.indexOf("://");
        String after = s.substring(scheme + 3);
        int slash = after.indexOf('/');
        String hostPort = slash >= 0 ? after.substring(0, slash) : after;
        if (!hostPort.contains(":")) {
            s = s.substring(0, scheme + 3) + hostPort + ":" + DEFAULT_PORT
                    + (slash >= 0 ? after.substring(slash) : "");
        }
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    private void saveAndOpen(String url) {
        serverUrl = url;
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        sp.edit().putString(KEY_URL, url).apply();
        showWeb(url);
    }

    private void showWeb(String url) {
        setupPanel.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(url + "/welcome.html");
    }

    private void showSetup() {
        setupPanel.setVisibility(View.VISIBLE);
        web.setVisibility(View.GONE);
    }

    private void openSettings() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(20);
        box.setPadding(pad, dp(8), pad, 0);

        final EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setText(serverUrl);
        input.setHint("http://192.168.1.100:8099");
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        box.addView(input, new LinearLayout.LayoutParams(MATCH, WRAP));

        Button scan = new Button(this);
        scan.setText("自动搜索电脑端");
        scan.setOnClickListener(v -> scanNetwork(input));
        box.addView(scan, new LinearLayout.LayoutParams(MATCH, WRAP));

        Button reload = new Button(this);
        reload.setText("重新加载当前页面");
        reload.setOnClickListener(v -> {
            if (!serverUrl.isEmpty()) showWeb(serverUrl);
            toast("已重新加载");
        });
        box.addView(reload, new LinearLayout.LayoutParams(MATCH, WRAP));

        Button clear = new Button(this);
        clear.setText("清除网页数据（会退出所有登录）");
        clear.setOnClickListener(v -> {
            web.clearCache(true);
            web.clearHistory();
            WebStorage.getInstance().deleteAllData();
            CookieManager.getInstance().removeAllCookies(null);
            CookieManager.getInstance().flush();
            toast("已清除网页数据");
        });
        box.addView(clear, new LinearLayout.LayoutParams(MATCH, WRAP));

        TextView about = new TextView(this);
        about.setText("悦己TV Android 0.1.0 · WebView 壳\n需电脑端运行悦己TV 服务（同一 Wi-Fi）\n开源：github.com/buddy-G0323/yueji-tv");
        about.setTextSize(11);
        about.setTextColor(Color.parseColor("#86868b"));
        about.setPadding(0, dp(12), 0, 0);
        box.addView(about);

        new AlertDialog.Builder(this)
                .setTitle("连接电脑端")
                .setView(box)
                .setPositiveButton("打开", (d, w) -> {
                    String u = normalize(input.getText().toString());
                    if (u.isEmpty()) {
                        toast("请输入地址，或点自动搜索");
                        return;
                    }
                    saveAndOpen(u);
                })
                .setNegativeButton("取消", null)
                .show();
    }

    /** 并发探测本机所在 /24 网段的 8099/health，找到电脑端。 */
    private void scanNetwork(final EditText input) {
        toast("正在搜索同一 Wi-Fi 下的电脑端…");
        final Handler ui = new Handler(Looper.getMainLooper());
        new Thread(() -> {
            String found = null;
            try {
                List<String> bases = new ArrayList<>();
                Enumeration<NetworkInterface> nis = NetworkInterface.getNetworkInterfaces();
                while (nis != null && nis.hasMoreElements()) {
                    NetworkInterface ni = nis.nextElement();
                    if (!ni.isUp() || ni.isLoopback()) continue;
                    String name = ni.getName() == null ? "" : ni.getName().toLowerCase();
                    if (name.startsWith("rmnet") || name.startsWith("tun") || name.startsWith("p2p")) continue;
                    Enumeration<InetAddress> addrs = ni.getInetAddresses();
                    while (addrs.hasMoreElements()) {
                        InetAddress a = addrs.nextElement();
                        if (a instanceof Inet4Address && !a.isLoopbackAddress()) {
                            String ip = a.getHostAddress();
                            if (ip != null && !ip.startsWith("127.") && !ip.startsWith("169.254.")) bases.add(ip);
                        }
                    }
                }
                for (String ip : bases) {
                    int dot = ip.lastIndexOf('.');
                    if (dot <= 0) continue;
                    String prefix = ip.substring(0, dot + 1);
                    ExecutorService pool = Executors.newFixedThreadPool(32);
                    List<Callable<String>> tasks = new ArrayList<>();
                    for (int i = 1; i <= 254; i++) {
                        final String cand = "http://" + prefix + i + ":" + DEFAULT_PORT;
                        tasks.add(() -> probe(cand) ? cand : null);
                    }
                    List<Future<String>> futures = pool.invokeAll(tasks);
                    for (Future<String> f : futures) {
                        try {
                            String r = f.get();
                            if (r != null) {
                                found = r;
                                break;
                            }
                        } catch (Exception ignored) {
                        }
                    }
                    pool.shutdownNow();
                    if (found != null) break;
                }
            } catch (Exception ignored) {
            }
            final String result = found;
            ui.post(() -> {
                if (result != null) {
                    if (input != null) input.setText(result);
                    toast("已找到电脑端：" + result);
                } else {
                    toast("未找到电脑端：请确认电脑已启动悦己TV，且手机与电脑在同一 Wi-Fi");
                }
            });
        }).start();
    }

    private boolean probe(String base) {
        HttpURLConnection c = null;
        try {
            URL u = new URL(base + "/health");
            c = (HttpURLConnection) u.openConnection();
            c.setConnectTimeout(700);
            c.setReadTimeout(900);
            c.setRequestMethod("GET");
            if (c.getResponseCode() != 200) return false;
            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
                String line;
                while ((line = br.readLine()) != null && sb.length() < 2000) sb.append(line);
            }
            String body = sb.toString();
            return body.contains("CinemaHub") || body.contains("悦己TV") || (body.contains("\"ok\"") && body.contains("\"app\""));
        } catch (Exception e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK) {
            if (customView != null) {
                hideCustomView();
                return true;
            }
            if (web.getVisibility() == View.VISIBLE && web.canGoBack()) {
                web.goBack();
                return true;
            }
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    protected void onPause() {
        if (web != null) web.onPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            root.removeView(web);
            web.destroy();
        }
        super.onDestroy();
    }
}
