import os
import subprocess
from pathlib import Path


SDK_DIR = "/content/android-sdk"
PROJECT_DIR = Path("/content/OmniMirrorProV2")
BUILD_DIR = PROJECT_DIR / "build"
CMDLINE_URL = "https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip"

env = os.environ.copy()
env["JAVA_HOME"] = "/usr/lib/jvm/java-17-openjdk-amd64"
env["ANDROID_HOME"] = SDK_DIR
env["PATH"] = f"{env['JAVA_HOME']}/bin:{SDK_DIR}/cmdline-tools/latest/bin:{SDK_DIR}/build-tools/34.0.0:{env['PATH']}"

def run(cmd, cwd=None):
    print(f">>> {cmd}")
    subprocess.run(cmd, shell=True, check=True, env=env, cwd=cwd)

if not os.path.exists(f"{SDK_DIR}/platforms/android-34/android.jar"):
    run("apt-get update -qq && apt-get install -y -qq openjdk-17-jdk zip unzip wget")
    run(f"mkdir -p {SDK_DIR}/cmdline-tools")
    run(f"wget -q -O /tmp/cmdline.zip {CMDLINE_URL}")
    run(f"unzip -qo /tmp/cmdline.zip -d {SDK_DIR}/cmdline-tools")
    run(f"rm -rf {SDK_DIR}/cmdline-tools/latest && mv {SDK_DIR}/cmdline-tools/cmdline-tools {SDK_DIR}/cmdline-tools/latest")
    run(f"yes | {SDK_DIR}/cmdline-tools/latest/bin/sdkmanager --sdk_root={SDK_DIR} --licenses >/dev/null 2>&1 || true")
    run(f'{SDK_DIR}/cmdline-tools/latest/bin/sdkmanager --sdk_root={SDK_DIR} "platforms;android-34" "build-tools;34.0.0"')


run(f"rm -rf {PROJECT_DIR}")
PKG_PATH = PROJECT_DIR / "src/com/omnimirror/app"
for folder in [PKG_PATH, PROJECT_DIR / "res/values", PROJECT_DIR / "res/drawable", BUILD_DIR / "gen", BUILD_DIR / "classes", BUILD_DIR / "dex"]:
    folder.mkdir(parents=True, exist_ok=True)

def write_file(path, content):
    Path(path).write_text(content.lstrip("\n"), encoding="utf-8")

write_file(PROJECT_DIR / "AndroidManifest.xml", r"""
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.omnimirror.app">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.ACCESS_WIFI_STATE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.VIBRATE" />

    <uses-feature android:name="android.software.touchscreen" android:required="false" />
    <uses-feature android:name="android.software.leanback" android:required="false" />

    <application
        android:label="@string/app_name"
        android:icon="@drawable/ic_launcher"
        android:banner="@drawable/ic_launcher"
        android:theme="@android:style/Theme.Material.NoActionBar"
        android:usesCleartextTraffic="true">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />
            </intent-filter>
        </activity>

        <activity
            android:name=".TvReceiverActivity"
            android:exported="false"
            android:screenOrientation="landscape"
            android:configChanges="orientation|screenSize|keyboardHidden" />

        <activity
            android:name=".PcControlActivity"
            android:exported="false"
            android:screenOrientation="landscape"
            android:windowSoftInputMode="adjustResize"
            android:configChanges="orientation|screenSize|keyboardHidden" />

        <service
            android:name=".ScreenCastService"
            android:exported="false"
            android:foregroundServiceType="mediaProjection" />
    </application>
</manifest>
""")


write_file(PROJECT_DIR / "res/values/strings.xml", r"""
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">OmniMirror Pro</string>
</resources>
""")

write_file(PROJECT_DIR / "res/drawable/ic_launcher.xml", r"""
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path android:fillColor="#0D1B2A" android:pathData="M0,0h24v24h-24z" />
    <path android:fillColor="#00E5FF" android:pathData="M21,3H3C1.9,3 1,3.9 1,5v12c0,1.1 0.9,2 2,2h5v2h8v-2h5c1.1,0 2,-0.9 2,-2V5C23,3.9 22.1,3 21,3zM21,17H3V5h18V17z" />
    <path android:fillColor="#7C4DFF" android:pathData="M10,8v6l5,-3z" />
</vector>
""")

write_file(PKG_PATH / "NetworkHelper.java", r"""
package com.omnimirror.app;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;

import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class NetworkHelper {

    public static class HostPort {
        public final String host;
        public final int port;
        public HostPort(String host, int port) {
            this.host = host;
            this.port = port;
        }
    }

    public interface ScanCallback {
        void onFound(String ip);
        void onNotFound();
    }

    public static HostPort parseHostAndPort(String rawHost, String rawPort, int defaultPort) {
        String clean = (rawHost == null ? "" : rawHost.trim())
                .replace("http://", "")
                .replace("https://", "")
                .replace(" ", "");
        int port = defaultPort;

        if (rawPort != null && !rawPort.trim().isEmpty()) {
            try {
                int p = Integer.parseInt(rawPort.trim());
                if (p >= 1024 && p <= 65534) port = p;
            } catch (Exception ignored) {}
        }

        if (clean.contains(":")) {
            String[] parts = clean.split(":");
            clean = parts[0].trim();
            if (parts.length > 1) {
                try {
                    int p = Integer.parseInt(parts[1].trim());
                    if (p >= 1024 && p <= 65534) {
                        // If user accidentally typed control port 6001 for PC video, auto-correct to 6000
                        port = (defaultPort == 6000 && p == 6001) ? 6000 : p;
                    }
                } catch (Exception ignored) {}
            }
        }
        return new HostPort(clean, port);
    }

    public static String getLocalWifiIp() {
        String fallback = null;
        try {
            Enumeration<NetworkInterface> interfaces = NetworkInterface.getNetworkInterfaces();
            while (interfaces != null && interfaces.hasMoreElements()) {
                NetworkInterface nif = interfaces.nextElement();
                if (!nif.isUp() || nif.isLoopback()) continue;
                String name = nif.getName().toLowerCase();
                boolean isWifiOrLan = name.startsWith("wlan") || name.startsWith("ap")
                        || name.startsWith("swlan") || name.startsWith("eth") || name.startsWith("rndis");
                boolean isCellular = name.startsWith("rmnet") || name.startsWith("ccmni") || name.startsWith("pdp");

                Enumeration<InetAddress> addrs = nif.getInetAddresses();
                while (addrs.hasMoreElements()) {
                    InetAddress addr = addrs.nextElement();
                    if (!addr.isLoopbackAddress() && addr instanceof Inet4Address) {
                        String ip = addr.getHostAddress();
                        if (isWifiOrLan) return ip;
                        if (!isCellular && fallback == null) fallback = ip;
                    }
                }
            }
        } catch (Exception ignored) {}
        return fallback != null ? fallback : "Check Wi-Fi";
    }

    public static Socket createSocket(Context ctx, String host, int port, int timeoutMs, boolean forceWifi) throws IOException {
        Socket socket = new Socket();
        if (forceWifi && ctx != null && !"127.0.0.1".equals(host) && !"localhost".equals(host)) {
            try {
                ConnectivityManager cm = (ConnectivityManager) ctx.getSystemService(Context.CONNECTIVITY_SERVICE);
                if (cm != null) {
                    Network[] nets = cm.getAllNetworks();
                    for (Network net : nets) {
                        NetworkCapabilities caps = cm.getNetworkCapabilities(net);
                        if (caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                            net.bindSocket(socket);
                            break;
                        }
                    }
                }
            } catch (Exception ignored) {}
        }
        socket.setTcpNoDelay(true);
        socket.connect(new InetSocketAddress(host, port), timeoutMs);
        return socket;
    }

    public static void scanSubnetForPort(Context ctx, int port, boolean forceWifi, ScanCallback cb) {
        new Thread(() -> {
            String myIp = getLocalWifiIp();
            if (myIp == null || !myIp.contains(".")) {
                cb.onNotFound();
                return;
            }
            int lastDot = myIp.lastIndexOf('.');
            String prefix = myIp.substring(0, lastDot + 1);

            List<String> targets = new ArrayList<>();
            // Check .1 first (Windows Hotspot & routers)
            targets.add(prefix + "1");
            for (int i = 2; i <= 254; i++) {
                String candidate = prefix + i;
                if (!candidate.equals(myIp)) targets.add(candidate);
            }

            AtomicBoolean found = new AtomicBoolean(false);
            ExecutorService pool = Executors.newFixedThreadPool(36);
            for (String ip : targets) {
                pool.submit(() -> {
                    if (found.get()) return;
                    Socket s = null;
                    try {
                        s = createSocket(ctx, ip, port, 280, forceWifi);
                        if (found.compareAndSet(false, true)) {
                            cb.onFound(ip);
                        }
                    } catch (Exception ignored) {
                    } finally {
                        try { if (s != null) s.close(); } catch (Exception ignored) {}
                    }
                });
            }
            pool.shutdown();
            try { pool.awaitTermination(5, TimeUnit.SECONDS); } catch (InterruptedException ignored) {}
            if (!found.get()) cb.onNotFound();
        }).start();
    }
}
""")


write_file(PKG_PATH / "MainActivity.java", r"""
package com.omnimirror.app;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Spinner;
import android.widget.ArrayAdapter;
import android.widget.TextView;
import android.widget.Toast;

public class MainActivity extends Activity {
    private static final int REQ_CAST = 1001;
    private static final int REQ_PERMS = 1002;

    private SharedPreferences prefs;
    private TextView ipBadge;

    private CheckBox chkTvPlayAudio, chkTvDefaultFill;

    private EditText tvIpInput;
    private CheckBox chkCastAudio, chkCastAutoLandscape, chkCastFillTv, chkCastLowLatency, chkCastKeepAwake;
    private Spinner spCastRes, spCastFps;
    private SeekBar sbCastQuality;
    private TextView lblCastQuality;
    private Button castBtn, btnFindTv;


    private EditText pcIpInput, pcPortInput;
    private CheckBox chkPcForceWifi, chkPcShowHud, chkPcHaptics, chkPcDirectMode, chkPcKeepAwake;
    private SeekBar sbPcSensitivity;
    private TextView lblPcSensitivity;
    private Button btnFindPc;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("omnimirror_v2_prefs", MODE_PRIVATE);

        requestNeededPermissions();

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#0B0F17"));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(36, 40, 36, 60);
        scroll.addView(root);

        LinearLayout headerRow = new LinearLayout(this);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        titleCol.setLayoutParams(new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        TextView title = new TextView(this);
        title.setText("OMNIMIRROR PRO BY RAYEN_Abid");
        title.setTextSize(26);
        title.setTypeface(null, Typeface.BOLD);
        title.setTextColor(Color.parseColor("#00E5FF"));
        titleCol.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("v2.0 • Cinema TV Cast + PC Touch Control");
        subtitle.setTextSize(13);
        subtitle.setTextColor(Color.parseColor("#94A3B8"));
        titleCol.addView(subtitle);
        headerRow.addView(titleCol);

        Button refreshIpBtn = createMiniButton("Refresh IP", "#1E293B");
        refreshIpBtn.setOnClickListener(v -> updateIpBadge());
        headerRow.addView(refreshIpBtn);
        root.addView(headerRow);

        ipBadge = new TextView(this);
        ipBadge.setTextSize(14);
        ipBadge.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        ipBadge.setTextColor(Color.parseColor("#38BDF8"));
        ipBadge.setPadding(24, 16, 24, 16);
        GradientDrawable ipBg = new GradientDrawable();
        ipBg.setColor(Color.parseColor("#111B2E"));
        ipBg.setCornerRadius(14);
        ipBg.setStroke(2, Color.parseColor("#1E3A5F"));
        ipBadge.setBackground(ipBg);
        LinearLayout.LayoutParams ipLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        ipLp.setMargins(0, 18, 0, 22);
        ipBadge.setLayoutParams(ipLp);
        root.addView(ipBadge);
        updateIpBadge();

        LinearLayout presetCard = createCard("#1E293B");
        presetCard.addView(createHeader("Quick Profiles (1-Tap Optimization)", "#F8FAFC"));

        LinearLayout presetRow = new LinearLayout(this);
        presetRow.setOrientation(LinearLayout.HORIZONTAL);
        Button pCinema = createPresetChip("Cinema 1080p", "#0284C7");
        pCinema.setOnClickListener(v -> applyPreset("cinema"));
        Button pGaming = createPresetChip("Gaming 60FPS", "#059669");
        pGaming.setOnClickListener(v -> applyPreset("gaming"));
        Button pEco = createPresetChip("Eco Wi-Fi", "#D97706");
        pEco.setOnClickListener(v -> applyPreset("eco"));
        presetRow.addView(pCinema);
        presetRow.addView(pGaming);
        presetRow.addView(pEco);
        presetCard.addView(presetRow);
        root.addView(presetCard);


        LinearLayout tvCard = createCard("#0284C7");
        tvCard.addView(createHeader("1. Smart TV Receiver (1 or 2 Phones)", "#38BDF8"));
        tvCard.addView(createSubtext("Run on Android Smart TV. Fullscreen movies (1 phone) or split-screen (2 phones). Press OK on TV remote to cycle Fit / Fill / Stretch."));

        chkTvPlayAudio = createCheckbox("Play Phone Audio on TV (Movies & Games)", prefs.getBoolean("tv_play_audio", true));
        chkTvDefaultFill = createCheckbox("Default Fullscreen Cinema Fill (Edge-to-Edge)", prefs.getBoolean("tv_default_fill", false));
        tvCard.addView(chkTvPlayAudio);
        tvCard.addView(chkTvDefaultFill);

        Button tvBtn = createButton("OPEN SMART TV RECEIVER", "#0284C7");
        tvBtn.setOnClickListener(v -> {
            savePrefs();
            Intent i = new Intent(this, TvReceiverActivity.class);
            i.putExtra("playAudio", chkTvPlayAudio.isChecked());
            i.putExtra("defaultFill", chkTvDefaultFill.isChecked());
            startActivity(i);
        });
        tvCard.addView(tvBtn);
        root.addView(tvCard);

        LinearLayout castCard = createCard("#10B981");
        castCard.addView(createHeader("2. Cast Phone Screen to Smart TV", "#34D399"));
        castCard.addView(createSubtext("Auto-rotates to full widescreen when watching movies in landscape."));

        LinearLayout tvIpRow = new LinearLayout(this);
        tvIpRow.setOrientation(LinearLayout.HORIZONTAL);
        tvIpInput = createInput("Smart TV IP (e.g. 192.168.0.20)", prefs.getString("tv_ip", ""));
        tvIpInput.setLayoutParams(new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        tvIpRow.addView(tvIpInput);

        btnFindTv = createMiniButton("Auto-Find TV", "#0F766E");
        LinearLayout.LayoutParams findTvLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT);
        findTvLp.setMargins(12, 0, 0, 16);
        btnFindTv.setLayoutParams(findTvLp);
        btnFindTv.setOnClickListener(v -> autoFindDevice(5555, tvIpInput, btnFindTv, "Smart TV"));
        tvIpRow.addView(btnFindTv);
        castCard.addView(tvIpRow);

 
        LinearLayout resFpsRow = new LinearLayout(this);
        resFpsRow.setOrientation(LinearLayout.HORIZONTAL);
        spCastRes = createSpinner(new String[]{"720p (Fast)", "1080p (Full HD)", "1440p (Ultra)"}, prefs.getInt("cast_res_idx", 1));
        spCastFps = createSpinner(new String[]{"24 FPS", "30 FPS", "45 FPS", "60 FPS"}, prefs.getInt("cast_fps_idx", 1));
        resFpsRow.addView(wrapSpinner("Resolution", spCastRes));
        resFpsRow.addView(wrapSpinner("Max FPS", spCastFps));
        castCard.addView(resFpsRow);

        int savedQuality = prefs.getInt("cast_quality", 75);
        lblCastQuality = createSmallLabel("Stream Quality (JPEG): " + savedQuality + "%");
        castCard.addView(lblCastQuality);
        sbCastQuality = new SeekBar(this);
        sbCastQuality.setMax(55); // 40..95
        sbCastQuality.setProgress(Math.max(0, Math.min(55, savedQuality - 40)));
        sbCastQuality.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar seekBar, int p, boolean fromUser) {
                lblCastQuality.setText("Stream Quality (JPEG): " + (p + 40) + "%");
            }
            @Override public void onStartTrackingTouch(SeekBar s) {}
            @Override public void onStopTrackingTouch(SeekBar s) {}
        });
        castCard.addView(sbCastQuality);

        chkCastAudio = createCheckbox("Stream Internal Phone Audio (Android 10+ Movies/Games)", prefs.getBoolean("cast_audio", true));
        chkCastAutoLandscape = createCheckbox("Auto Fullscreen Landscape (Fix Movie Rotation)", prefs.getBoolean("cast_auto_land", true));
        chkCastFillTv = createCheckbox("Fill / Crop Fullscreen on TV (Zero Black Bars)", prefs.getBoolean("cast_fill_tv", false));
        chkCastLowLatency = createCheckbox("Low-Latency Gaming Mode", prefs.getBoolean("cast_low_lat", false));
        chkCastKeepAwake = createCheckbox("Keep Phone Screen Awake While Casting", prefs.getBoolean("cast_awake", true));

        castCard.addView(chkCastAudio);
        castCard.addView(chkCastAutoLandscape);
        castCard.addView(chkCastFillTv);
        castCard.addView(chkCastLowLatency);
        castCard.addView(chkCastKeepAwake);

        castBtn = createButton(ScreenCastService.isRunning ? "STOP CASTING TO TV" : "START CASTING TO TV",
                ScreenCastService.isRunning ? "#DC2626" : "#059669");
        castBtn.setOnClickListener(v -> onCastButtonClicked());
        castCard.addView(castBtn);
        root.addView(castCard);


        LinearLayout pcCard = createCard("#8B5CF6");
        pcCard.addView(createHeader("3. View & Control PC from Phone", "#C4B5FD"));
        pcCard.addView(createSubtext("Connect to TurboMirror Pro on Windows. Tap 'Auto-Find PC' if unsure of your PC IP."));

        LinearLayout pcIpRow = new LinearLayout(this);
        pcIpRow.setOrientation(LinearLayout.HORIZONTAL);
        pcIpInput = createInput("PC IP (e.g. 192.168.137.1)", prefs.getString("pc_ip", ""));
        pcIpInput.setLayoutParams(new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        pcIpRow.addView(pcIpInput);

        pcPortInput = createInput("6000", prefs.getString("pc_port", "6000"));
        pcPortInput.setInputType(InputType.TYPE_CLASS_NUMBER);
        LinearLayout.LayoutParams portLp = new LinearLayout.LayoutParams(170, LinearLayout.LayoutParams.WRAP_CONTENT);
        portLp.setMargins(10, 0, 0, 16);
        pcPortInput.setLayoutParams(portLp);
        pcIpRow.addView(pcPortInput);
        pcCard.addView(pcIpRow);

        btnFindPc = createButton("AUTO-FIND PC ON WI-FI / HOTSPOT", "#4338CA");
        LinearLayout.LayoutParams scanLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        scanLp.setMargins(0, 0, 0, 18);
        btnFindPc.setLayoutParams(scanLp);
        btnFindPc.setOnClickListener(v -> {
            int p = NetworkHelper.parseHostAndPort("", pcPortInput.getText().toString(), 6000).port;
            autoFindDevice(p, pcIpInput, btnFindPc, "PC");
        });
        pcCard.addView(btnFindPc);

        int savedSens = prefs.getInt("pc_sens", 18); // 8..35 => 0.8x..3.5x
        lblPcSensitivity = createSmallLabel(String.format("Trackpad Cursor Speed: %.1fx", savedSens / 10.0f));
        pcCard.addView(lblPcSensitivity);
        sbPcSensitivity = new SeekBar(this);
        sbPcSensitivity.setMax(27);
        sbPcSensitivity.setProgress(Math.max(0, Math.min(27, savedSens - 8)));
        sbPcSensitivity.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar seekBar, int p, boolean fromUser) {
                lblPcSensitivity.setText(String.format("Trackpad Cursor Speed: %.1fx", (p + 8) / 10.0f));
            }
            @Override public void onStartTrackingTouch(SeekBar s) {}
            @Override public void onStopTrackingTouch(SeekBar s) {}
        });
        pcCard.addView(sbPcSensitivity);

        chkPcForceWifi = createCheckbox("Force Wi-Fi Routing (Fix Samsung/4G Hotspot Bug)", prefs.getBoolean("pc_force_wifi", true));
        chkPcShowHud = createCheckbox("Show Live FPS & Connection HUD", prefs.getBoolean("pc_show_hud", true));
        chkPcHaptics = createCheckbox("Haptic Vibration on Clicks", prefs.getBoolean("pc_haptics", true));
        chkPcDirectMode = createCheckbox("Start in Direct Touch Mode (Instead of Trackpad)", prefs.getBoolean("pc_direct_mode", false));
        chkPcKeepAwake = createCheckbox("Keep Phone Screen Awake", prefs.getBoolean("pc_keep_awake", true));

        pcCard.addView(chkPcForceWifi);
        pcCard.addView(chkPcShowHud);
        pcCard.addView(chkPcHaptics);
        pcCard.addView(chkPcDirectMode);
        pcCard.addView(chkPcKeepAwake);

        Button pcBtn = createButton("CONNECT & CONTROL PC", "#7C3AED");
        pcBtn.setOnClickListener(v -> onConnectPcClicked());
        pcCard.addView(pcBtn);
        root.addView(pcCard);

        setContentView(scroll);
        tvBtn.requestFocus();
    }

    private void requestNeededPermissions() {
        java.util.ArrayList<String> perms = new java.util.ArrayList<>();
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            perms.add("android.permission.POST_NOTIFICATIONS");
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            perms.add(Manifest.permission.RECORD_AUDIO);
        }
        if (!perms.isEmpty()) {
            requestPermissions(perms.toArray(new String[0]), REQ_PERMS);
        }
    }

    private void updateIpBadge() {
        String ip = NetworkHelper.getLocalWifiIp();
        String hint = ip.startsWith("192.168.137.") ? "  (PC Hotspot: try 192.168.137.1)" : "";
        ipBadge.setText("This Device Wi-Fi IP: " + ip + hint);
    }

    private void applyPreset(String preset) {
        if ("cinema".equals(preset)) {
            spCastRes.setSelection(1); // 1080p
            spCastFps.setSelection(1); // 30 FPS
            sbCastQuality.setProgress(82 - 40);
            chkCastAudio.setChecked(true);
            chkCastAutoLandscape.setChecked(true);
            chkCastFillTv.setChecked(true);
            chkCastLowLatency.setChecked(false);
            Toast.makeText(this, "Loaded: Cinema 1080p Fullscreen + Audio", Toast.LENGTH_SHORT).show();
        } else if ("gaming".equals(preset)) {
            spCastRes.setSelection(0); // 720p
            spCastFps.setSelection(3); // 60 FPS
            sbCastQuality.setProgress(60 - 40);
            chkCastAudio.setChecked(true);
            chkCastAutoLandscape.setChecked(true);
            chkCastFillTv.setChecked(false);
            chkCastLowLatency.setChecked(true);
            Toast.makeText(this, "Loaded: Gaming 60FPS Low-Latency", Toast.LENGTH_SHORT).show();
        } else if ("eco".equals(preset)) {
            spCastRes.setSelection(0); // 720p
            spCastFps.setSelection(0); // 24 FPS
            sbCastQuality.setProgress(45 - 40);
            chkCastAudio.setChecked(false);
            chkCastAutoLandscape.setChecked(true);
            chkCastFillTv.setChecked(false);
            chkCastLowLatency.setChecked(false);
            Toast.makeText(this, "Loaded: Eco Wi-Fi (Slow Network)", Toast.LENGTH_SHORT).show();
        }
        savePrefs();
    }

    private void autoFindDevice(int port, EditText targetInput, Button triggerBtn, String label) {
        final String oldText = triggerBtn.getText().toString();
        triggerBtn.setEnabled(false);
        triggerBtn.setText("Scanning...");
        Toast.makeText(this, "Scanning Wi-Fi for " + label + " (Port " + port + ")...", Toast.LENGTH_SHORT).show();

        NetworkHelper.scanSubnetForPort(this, port, chkPcForceWifi.isChecked(), new NetworkHelper.ScanCallback() {
            @Override
            public void onFound(String ip) {
                runOnUiThread(() -> {
                    targetInput.setText(ip);
                    triggerBtn.setEnabled(true);
                    triggerBtn.setText(oldText);
                    savePrefs();
                    Toast.makeText(MainActivity.this, "Found " + label + " at " + ip + "!", Toast.LENGTH_LONG).show();
                });
            }

            @Override
            public void onNotFound() {
                runOnUiThread(() -> {
                    triggerBtn.setEnabled(true);
                    triggerBtn.setText(oldText);
                    Toast.makeText(MainActivity.this,
                            "No " + label + " found on port " + port + ". Check server & Windows Firewall.",
                            Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private void onCastButtonClicked() {
        if (ScreenCastService.isRunning) {
            Intent stopIntent = new Intent(this, ScreenCastService.class);
            stopIntent.setAction(ScreenCastService.ACTION_STOP);
            startService(stopIntent);
            updateCastButtonUi(false);
            Toast.makeText(this, "Casting stopped", Toast.LENGTH_SHORT).show();
            return;
        }
        NetworkHelper.HostPort hp = NetworkHelper.parseHostAndPort(tvIpInput.getText().toString(), "", 5555);
        if (hp.host.isEmpty()) {
            Toast.makeText(this, "Enter Smart TV IP or tap Auto-Find TV", Toast.LENGTH_SHORT).show();
            return;
        }
        tvIpInput.setText(hp.host);
        if (chkCastAudio.isChecked() && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_PERMS);
            Toast.makeText(this, "Allow audio permission to stream movie sound, then tap Start again.", Toast.LENGTH_LONG).show();
            return;
        }
        savePrefs();
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        startActivityForResult(mpm.createScreenCaptureIntent(), REQ_CAST);
    }

    private void onConnectPcClicked() {
        NetworkHelper.HostPort hp = NetworkHelper.parseHostAndPort(
                pcIpInput.getText().toString(),
                pcPortInput.getText().toString(),
                6000
        );
        if (hp.host.isEmpty()) {
            Toast.makeText(this, "Enter PC IP or tap Auto-Find PC", Toast.LENGTH_SHORT).show();
            return;
        }
        pcIpInput.setText(hp.host);
        pcPortInput.setText(String.valueOf(hp.port));
        savePrefs();

        Intent intent = new Intent(this, PcControlActivity.class);
        intent.putExtra("pcIp", hp.host);
        intent.putExtra("videoPort", hp.port);
        intent.putExtra("forceWifi", chkPcForceWifi.isChecked());
        intent.putExtra("showHud", chkPcShowHud.isChecked());
        intent.putExtra("haptics", chkPcHaptics.isChecked());
        intent.putExtra("directMode", chkPcDirectMode.isChecked());
        intent.putExtra("keepAwake", chkPcKeepAwake.isChecked());
        intent.putExtra("sensitivity", (sbPcSensitivity.getProgress() + 8) / 10.0f);
        startActivity(intent);
    }

    private void savePrefs() {
        prefs.edit()
                .putBoolean("tv_play_audio", chkTvPlayAudio.isChecked())
                .putBoolean("tv_default_fill", chkTvDefaultFill.isChecked())
                .putString("tv_ip", tvIpInput.getText().toString().trim())
                .putInt("cast_res_idx", spCastRes.getSelectedItemPosition())
                .putInt("cast_fps_idx", spCastFps.getSelectedItemPosition())
                .putInt("cast_quality", sbCastQuality.getProgress() + 40)
                .putBoolean("cast_audio", chkCastAudio.isChecked())
                .putBoolean("cast_auto_land", chkCastAutoLandscape.isChecked())
                .putBoolean("cast_fill_tv", chkCastFillTv.isChecked())
                .putBoolean("cast_low_lat", chkCastLowLatency.isChecked())
                .putBoolean("cast_awake", chkCastKeepAwake.isChecked())
                .putString("pc_ip", pcIpInput.getText().toString().trim())
                .putString("pc_port", pcPortInput.getText().toString().trim())
                .putInt("pc_sens", sbPcSensitivity.getProgress() + 8)
                .putBoolean("pc_force_wifi", chkPcForceWifi.isChecked())
                .putBoolean("pc_show_hud", chkPcShowHud.isChecked())
                .putBoolean("pc_haptics", chkPcHaptics.isChecked())
                .putBoolean("pc_direct_mode", chkPcDirectMode.isChecked())
                .putBoolean("pc_keep_awake", chkPcKeepAwake.isChecked())
                .apply();
    }

    private void updateCastButtonUi(boolean running) {
        if (castBtn == null) return;
        castBtn.setText(running ? "STOP CASTING TO TV" : "START CASTING TO TV");
        applyButtonStyle(castBtn, running ? "#DC2626" : "#059669");
    }

    @Override
    protected void onResume() {
        super.onResume();
        updateIpBadge();
        updateCastButtonUi(ScreenCastService.isRunning);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_CAST && resultCode == RESULT_OK && data != null) {
            int[] resVals = {1280, 1920, 2560};
            int[] fpsVals = {24, 30, 45, 60};
            int maxRes = resVals[Math.min(resVals.length - 1, spCastRes.getSelectedItemPosition())];
            int fps = fpsVals[Math.min(fpsVals.length - 1, spCastFps.getSelectedItemPosition())];
            int quality = sbCastQuality.getProgress() + 40;

            NetworkHelper.HostPort hp = NetworkHelper.parseHostAndPort(tvIpInput.getText().toString(), "", 5555);
            Intent svc = new Intent(this, ScreenCastService.class);
            svc.setAction(ScreenCastService.ACTION_START);
            svc.putExtra("resultCode", resultCode);
            svc.putExtra("data", data);
            svc.putExtra("tvIp", hp.host);
            svc.putExtra("tvPort", hp.port);
            svc.putExtra("maxRes", maxRes);
            svc.putExtra("fps", fps);
            svc.putExtra("quality", quality);
            svc.putExtra("streamAudio", chkCastAudio.isChecked());
            svc.putExtra("autoLandscape", chkCastAutoLandscape.isChecked());
            svc.putExtra("fillTv", chkCastFillTv.isChecked());
            svc.putExtra("lowLatency", chkCastLowLatency.isChecked());
            svc.putExtra("forceWifi", chkPcForceWifi.isChecked());
            startForegroundService(svc);

            updateCastButtonUi(true);
            Toast.makeText(this, "Casting to " + hp.host + "! Rotate phone for fullscreen movie.", Toast.LENGTH_LONG).show();
        }
    }


    private LinearLayout createCard(String borderHex) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(30, 26, 30, 26);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#131B28"));
        bg.setCornerRadius(24);
        bg.setStroke(2, Color.parseColor(borderHex));
        card.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 26);
        card.setLayoutParams(lp);
        return card;
    }

    private TextView createHeader(String text, String hexColor) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(18);
        tv.setTypeface(null, Typeface.BOLD);
        tv.setTextColor(Color.parseColor(hexColor));
        tv.setPadding(0, 0, 0, 8);
        return tv;
    }

    private TextView createSubtext(String text) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(13);
        tv.setTextColor(Color.parseColor("#94A3B8"));
        tv.setPadding(0, 0, 0, 16);
        return tv;
    }

    private TextView createSmallLabel(String text) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(13);
        tv.setTextColor(Color.parseColor("#CBD5E1"));
        tv.setPadding(0, 8, 0, 4);
        return tv;
    }

    private CheckBox createCheckbox(String label, boolean checked) {
        CheckBox cb = new CheckBox(this);
        cb.setText(label);
        cb.setChecked(checked);
        cb.setTextColor(Color.parseColor("#E2E8F0"));
        cb.setTextSize(14);
        cb.setPadding(8, 10, 8, 10);
        return cb;
    }

    private Spinner createSpinner(String[] items, int selectedIdx) {
        Spinner sp = new Spinner(this);
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, items);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        sp.setAdapter(adapter);
        sp.setSelection(Math.max(0, Math.min(items.length - 1, selectedIdx)));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#1E293B"));
        bg.setCornerRadius(12);
        sp.setBackground(bg);
        sp.setPadding(16, 12, 16, 12);
        return sp;
    }

    private LinearLayout wrapSpinner(String label, Spinner sp) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(0, 0, 12, 8);
        box.setLayoutParams(lp);
        box.addView(createSmallLabel(label));
        box.addView(sp);
        return box;
    }

    private EditText createInput(String hint, String initial) {
        EditText et = new EditText(this);
        et.setHint(hint);
        et.setText(initial);
        et.setHintTextColor(Color.parseColor("#64748B"));
        et.setTextColor(Color.WHITE);
        et.setSingleLine(true);
        et.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        et.setPadding(24, 22, 24, 22);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#1E293B"));
        bg.setCornerRadius(14);
        bg.setStroke(2, Color.parseColor("#334155"));
        et.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 16);
        et.setLayoutParams(lp);
        return et;
    }

    private Button createPresetChip(String label, String hexColor) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setTextSize(13);
        b.setTypeface(null, Typeface.BOLD);
        applyButtonStyle(b, hexColor);
        b.setPadding(10, 18, 10, 18);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(6, 4, 6, 4);
        b.setLayoutParams(lp);
        return b;
    }

    private Button createMiniButton(String label, String hexColor) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setTextSize(13);
        applyButtonStyle(b, hexColor);
        b.setPadding(22, 14, 22, 14);
        return b;
    }

    private Button createButton(String label, String hexColor) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setTypeface(null, Typeface.BOLD);
        b.setFocusable(true);
        b.setGravity(Gravity.CENTER);
        applyButtonStyle(b, hexColor);
        b.setPadding(24, 26, 24, 26);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 12, 0, 4);
        b.setLayoutParams(lp);
        return b;
    }

    private void applyButtonStyle(Button b, String hexColor) {
        GradientDrawable normal = new GradientDrawable();
        normal.setColor(Color.parseColor(hexColor));
        normal.setCornerRadius(16);

        GradientDrawable focused = new GradientDrawable();
        focused.setColor(Color.parseColor(hexColor));
        focused.setCornerRadius(16);
        focused.setStroke(6, Color.WHITE);

        StateListDrawable states = new StateListDrawable();
        states.addState(new int[]{android.R.attr.state_focused}, focused);
        states.addState(new int[]{}, normal);
        b.setBackground(states);
    }
}
""")
write_file(PKG_PATH / "ScreenCastService.java", r"""
package com.omnimirror.app;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioPlaybackCaptureConfiguration;
import android.media.AudioRecord;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.util.DisplayMetrics;
import android.view.Display;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.ByteBuffer;

public class ScreenCastService extends Service {
    public static final String ACTION_START = "START_CAST";
    public static final String ACTION_STOP = "STOP_CAST";
    public static volatile boolean isRunning = false;

    private static final byte PKT_VIDEO = 1;
    private static final byte PKT_AUDIO = 2;
    private static final byte PKT_CONFIG = 3;

    private MediaProjection mediaProjection;
    private VirtualDisplay virtualDisplay;
    private ImageReader imageReader;
    private HandlerThread handlerThread;
    private DisplayManager displayManager;
    private DisplayManager.DisplayListener displayListener;

    private final Object captureLock = new Object();
    private final Object writeLock = new Object();

    private volatile Socket socket;
    private volatile DataOutputStream dos;
    private volatile int curCapW = 0, curCapH = 0;
    private volatile boolean needResizeCheck = false;

    // User-configured options
    private int maxRes = 1920;
    private int targetFps = 30;
    private int jpegQuality = 75;
    private boolean streamAudio = true;
    private boolean autoLandscape = true;
    private boolean fillTv = false;
    private boolean lowLatency = false;
    private boolean forceWifi = true;
    private int densityDpi = 320;

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        needResizeCheck = true;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null || ACTION_STOP.equals(intent.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }

        createNotificationChannel();
        Notification notification = new Notification.Builder(this, "cast_channel")
                .setContentTitle("OmniMirror Pro Casting")
                .setContentText("Streaming HD screen & audio to Smart TV")
                .setSmallIcon(android.R.drawable.ic_menu_share)
                .build();

        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(101, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } else {
            startForeground(101, notification);
        }

        int resultCode = intent.getIntExtra("resultCode", 0);
        Intent data = intent.getParcelableExtra("data");
        final String tvIp = intent.getStringExtra("tvIp");
        final int tvPort = intent.getIntExtra("tvPort", 5555);
        maxRes = intent.getIntExtra("maxRes", 1920);
        targetFps = Math.max(10, Math.min(60, intent.getIntExtra("fps", 30)));
        jpegQuality = Math.max(35, Math.min(95, intent.getIntExtra("quality", 75)));
        streamAudio = intent.getBooleanExtra("streamAudio", true);
        autoLandscape = intent.getBooleanExtra("autoLandscape", true);
        fillTv = intent.getBooleanExtra("fillTv", false);
        lowLatency = intent.getBooleanExtra("lowLatency", false);
        forceWifi = intent.getBooleanExtra("forceWifi", true);

        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        mediaProjection = mpm.getMediaProjection(resultCode, data);
        if (mediaProjection == null) {
            stopSelf();
            return START_NOT_STICKY;
        }

        handlerThread = new HandlerThread("CaptureCallback");
        handlerThread.start();
        Handler cbHandler = new Handler(handlerThread.getLooper());
        mediaProjection.registerCallback(new MediaProjection.Callback() {
            @Override
            public void onStop() {
                stopSelf();
            }
        }, cbHandler);

        displayManager = (DisplayManager) getSystemService(Context.DISPLAY_SERVICE);
        if (displayManager != null) {
            displayListener = new DisplayManager.DisplayListener() {
                @Override public void onDisplayAdded(int displayId) {}
                @Override public void onDisplayRemoved(int displayId) {}
                @Override public void onDisplayChanged(int displayId) {
                    if (displayId == Display.DEFAULT_DISPLAY) {
                        needResizeCheck = true;
                    }
                }
            };
            displayManager.registerDisplayListener(displayListener, cbHandler);
        }

        densityDpi = getResources().getDisplayMetrics().densityDpi;
        int[] capSize = computeCaptureDimensions();
        curCapW = capSize[0];
        curCapH = capSize[1];

        imageReader = ImageReader.newInstance(curCapW, curCapH, PixelFormat.RGBA_8888, 2);
        virtualDisplay = mediaProjection.createVirtualDisplay(
                "OmniMirrorProDisplay", curCapW, curCapH, densityDpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                imageReader.getSurface(), null, cbHandler
        );

        isRunning = true;
        new Thread(() -> streamLoop(tvIp, tvPort)).start();
        if (streamAudio && Build.VERSION.SDK_INT >= 29
                && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            new Thread(this::audioCaptureLoop).start();
        }

        return START_NOT_STICKY;
    }

    private int[] computeCaptureDimensions() {
        DisplayMetrics dm = new DisplayMetrics();
        Display display = (displayManager != null) ? displayManager.getDisplay(Display.DEFAULT_DISPLAY) : null;
        int srcW, srcH;
        if (display != null) {
            display.getRealMetrics(dm);
            srcW = dm.widthPixels;
            srcH = dm.heightPixels;
        } else {
            DisplayMetrics resDm = getResources().getDisplayMetrics();
            srcW = resDm.widthPixels;
            srcH = resDm.heightPixels;
        }
        int orientation = getResources().getConfiguration().orientation;
        if (orientation == Configuration.ORIENTATION_LANDSCAPE && srcW < srcH) {
            int tmp = srcW; srcW = srcH; srcH = tmp;
        } else if (orientation == Configuration.ORIENTATION_PORTRAIT && srcW > srcH) {
            int tmp = srcW; srcW = srcH; srcH = tmp;
        }

        float scale = Math.min(1.0f, (float) maxRes / Math.max(srcW, srcH));
        int w = Math.max(2, ((int) (srcW * scale)) & ~1);
        int h = Math.max(2, ((int) (srcH * scale)) & ~1);
        return new int[]{w, h};
    }

    private void checkAndResizeVirtualDisplay() {
        if (!autoLandscape || virtualDisplay == null) return;
        int[] target = computeCaptureDimensions();
        if (target[0] == curCapW && target[1] == curCapH) return;

        synchronized (captureLock) {
            try {
                ImageReader oldReader = imageReader;
                ImageReader newReader = ImageReader.newInstance(target[0], target[1], PixelFormat.RGBA_8888, 2);
                virtualDisplay.resize(target[0], target[1], densityDpi);
                virtualDisplay.setSurface(newReader.getSurface());
                imageReader = newReader;
                curCapW = target[0];
                curCapH = target[1];
                if (oldReader != null) {
                    try { oldReader.close(); } catch (Exception ignored) {}
                }
            } catch (Exception ignored) {}
        }
    }

    private void streamLoop(String tvIp, int tvPort) {
        ByteArrayOutputStream baos = new ByteArrayOutputStream(131072);
        long frameDelayMs = Math.max(12, 1000L / targetFps);
        int pollCounter = 0;

        while (isRunning) {
            try {
                Socket s = NetworkHelper.createSocket(this, tvIp, tvPort, 4000, forceWifi);
                DataOutputStream out = new DataOutputStream(s.getOutputStream());
                synchronized (writeLock) {
                    socket = s;
                    dos = out;
                    // Send initial TV fill mode preference
                    dos.writeByte(PKT_CONFIG);
                    dos.writeByte(fillTv ? 1 : 0);
                    dos.flush();
                }

                while (isRunning) {
                    long t0 = System.currentTimeMillis();
                    if (needResizeCheck || (++pollCounter % 12 == 0)) {
                        needResizeCheck = false;
                        checkAndResizeVirtualDisplay();
                    }

                    byte[] jpeg = null;
                    synchronized (captureLock) {
                        Image image = null;
                        try {
                            if (imageReader != null) {
                                image = imageReader.acquireLatestImage();
                            }
                            if (image != null) {
                                int w = curCapW;
                                int h = curCapH;
                                Image.Plane[] planes = image.getPlanes();
                                ByteBuffer buffer = planes[0].getBuffer();
                                int pixelStride = planes[0].getPixelStride();
                                int rowStride = planes[0].getRowStride();
                                int rowPadding = rowStride - pixelStride * w;

                                Bitmap raw = Bitmap.createBitmap(
                                        w + rowPadding / pixelStride, h, Bitmap.Config.ARGB_8888);
                                raw.copyPixelsFromBuffer(buffer);
                                Bitmap frame = (rowPadding == 0) ? raw : Bitmap.createBitmap(raw, 0, 0, w, h);

                                baos.reset();
                                frame.compress(Bitmap.CompressFormat.JPEG, jpegQuality, baos);
                                if (frame != raw) frame.recycle();
                                raw.recycle();
                                jpeg = baos.toByteArray();
                            }
                        } finally {
                            if (image != null) image.close();
                        }
                    }

                    if (jpeg != null) {
                        synchronized (writeLock) {
                            if (dos == null) break;
                            dos.writeByte(PKT_VIDEO);
                            dos.writeInt(jpeg.length);
                            dos.write(jpeg);
                            dos.flush();
                        }
                    }

                    long elapsed = System.currentTimeMillis() - t0;
                    long waitMs = lowLatency ? Math.max(4, frameDelayMs - elapsed) : (frameDelayMs - elapsed);
                    if (waitMs > 0) Thread.sleep(waitMs);
                }
            } catch (Exception e) {
                closeSocket();
                try { Thread.sleep(1200); } catch (InterruptedException ignored) {}
            }
        }
        closeSocket();
    }

    private void audioCaptureLoop() {
        if (Build.VERSION.SDK_INT < 29 || mediaProjection == null) return;
        AudioRecord recorder = null;
        try {
            int sampleRate = 44100;
            int minBuf = AudioRecord.getMinBufferSize(
                    sampleRate, AudioFormat.CHANNEL_IN_STEREO, AudioFormat.ENCODING_PCM_16BIT);
            int bufSize = Math.max(minBuf * 2, 8192);

            AudioPlaybackCaptureConfiguration config = new AudioPlaybackCaptureConfiguration.Builder(mediaProjection)
                    .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
                    .addMatchingUsage(AudioAttributes.USAGE_GAME)
                    .addMatchingUsage(AudioAttributes.USAGE_UNKNOWN)
                    .build();

            AudioFormat format = new AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(sampleRate)
                    .setChannelMask(AudioFormat.CHANNEL_IN_STEREO)
                    .build();

            recorder = new AudioRecord.Builder()
                    .setAudioFormat(format)
                    .setBufferSizeInBytes(bufSize)
                    .setAudioPlaybackCaptureConfig(config)
                    .build();

            recorder.startRecording();
            byte[] pcm = new byte[4096];

            while (isRunning) {
                int read = recorder.read(pcm, 0, pcm.length);
                if (read > 0) {
                    synchronized (writeLock) {
                        if (dos != null) {
                            try {
                                dos.writeByte(PKT_AUDIO);
                                dos.writeInt(read);
                                dos.write(pcm, 0, read);
                                dos.flush();
                            } catch (Exception e) {
                                closeSocket();
                            }
                        }
                    }
                } else {
                    Thread.sleep(10);
                }
            }
        } catch (Exception ignored) {
        } finally {
            try { if (recorder != null) { recorder.stop(); recorder.release(); } } catch (Exception ignored) {}
        }
    }

    private void closeSocket() {
        synchronized (writeLock) {
            try { if (socket != null) socket.close(); } catch (Exception ignored) {}
            socket = null;
            dos = null;
        }
    }

    private void createNotificationChannel() {
        NotificationChannel ch = new NotificationChannel(
                "cast_channel", "Screen Casting", NotificationManager.IMPORTANCE_LOW);
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null) nm.createNotificationChannel(ch);
    }

    @Override
    public void onDestroy() {
        isRunning = false;
        closeSocket();
        try {
            if (displayManager != null && displayListener != null) {
                displayManager.unregisterDisplayListener(displayListener);
            }
        } catch (Exception ignored) {}
        synchronized (captureLock) {
            try { if (virtualDisplay != null) virtualDisplay.release(); } catch (Exception ignored) {}
            try { if (imageReader != null) imageReader.close(); } catch (Exception ignored) {}
        }
        try { if (mediaProjection != null) mediaProjection.stop(); } catch (Exception ignored) {}
        try { if (handlerThread != null) handlerThread.quitSafely(); } catch (Exception ignored) {}
        super.onDestroy();
    }
}
""")


write_file(PKG_PATH / "TvReceiverActivity.java", r"""
package com.omnimirror.app;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.DataInputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.atomic.AtomicBoolean;

public class TvReceiverActivity extends Activity {
    private static final int PORT = 5555;
    private static final byte PKT_VIDEO = 1;
    private static final byte PKT_AUDIO = 2;
    private static final byte PKT_CONFIG = 3;

    private final ImageView[] slots = new ImageView[2];
    private final boolean[] active = new boolean[2];
    private final Socket[] clientSockets = new Socket[2];
    private final AudioTrack[] audioTracks = new AudioTrack[2];
    private final AtomicBoolean[] uiBusy = {new AtomicBoolean(false), new AtomicBoolean(false)};

    private View divider;
    private TextView waitOverlay;
    private TextView cornerBadge;
    private volatile boolean running = true;
    private volatile boolean audioEnabled = true;
    private int scaleMode = 0; // 0=FIT_CENTER, 1=CENTER_CROP (Cinema Fill), 2=FIT_XY (Stretch)
    private ServerSocket serverSocket;
    private final Handler uiHandler = new Handler(Looper.getMainLooper());
    private final Runnable hideBadgeTask = () -> {
        if (cornerBadge != null) cornerBadge.setVisibility(View.GONE);
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        hideSystemUI();

        audioEnabled = getIntent().getBooleanExtra("playAudio", true);
        scaleMode = getIntent().getBooleanExtra("defaultFill", false) ? 1 : 0;

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        root.setOnClickListener(v -> cycleScaleMode());

        LinearLayout splitLayout = new LinearLayout(this);
        splitLayout.setOrientation(LinearLayout.HORIZONTAL);
        splitLayout.setLayoutParams(new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        slots[0] = createSlotView();
        divider = new View(this);
        divider.setBackgroundColor(Color.parseColor("#1E293B"));
        divider.setLayoutParams(new LinearLayout.LayoutParams(4, LinearLayout.LayoutParams.MATCH_PARENT));
        divider.setVisibility(View.GONE);
        slots[1] = createSlotView();

        splitLayout.addView(slots[0]);
        splitLayout.addView(divider);
        splitLayout.addView(slots[1]);
        root.addView(splitLayout);

        String tvIp = NetworkHelper.getLocalWifiIp();
        waitOverlay = new TextView(this);
        waitOverlay.setText("OmniMirror Pro • Smart TV Receiver\n\nConnect 1 or 2 phones to:\n"
                + tvIp + "  (Port " + PORT + ")\n\n"
                + "Remote OK = Fit / Cinema Fill / Stretch  •  Up/Down = Mute Audio");
        waitOverlay.setTextColor(Color.WHITE);
        waitOverlay.setTextSize(24);
        waitOverlay.setGravity(Gravity.CENTER);
        root.addView(waitOverlay);

        cornerBadge = new TextView(this);
        cornerBadge.setTextColor(Color.parseColor("#E2E8F0"));
        cornerBadge.setBackgroundColor(Color.parseColor("#AA000000"));
        cornerBadge.setPadding(24, 12, 24, 12);
        cornerBadge.setTextSize(14);
        cornerBadge.setVisibility(View.GONE);
        FrameLayout.LayoutParams badgeLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.START);
        badgeLp.setMargins(20, 20, 0, 0);
        cornerBadge.setLayoutParams(badgeLp);
        root.addView(cornerBadge);

        setContentView(root);
        applyScaleMode();
        new Thread(this::acceptLoop).start();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemUI();
    }

    private void hideSystemUI() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
        );
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) {
            cycleScaleMode();
            return true;
        } else if (keyCode == KeyEvent.KEYCODE_DPAD_UP || keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {
            audioEnabled = !audioEnabled;
            showTempBadge("Audio: " + (audioEnabled ? "ON" : "MUTED"));
            return true;
        } else if (keyCode == KeyEvent.KEYCODE_MENU || keyCode == KeyEvent.KEYCODE_INFO) {
            showTempBadge("TV IP: " + NetworkHelper.getLocalWifiIp() + " | Mode: " + scaleModeName());
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    private void cycleScaleMode() {
        scaleMode = (scaleMode + 1) % 3;
        applyScaleMode();
        showTempBadge("Display Mode: " + scaleModeName());
    }

    private String scaleModeName() {
        if (scaleMode == 1) return "CINEMA FILL (Edge-to-Edge)";
        if (scaleMode == 2) return "STRETCH FULLSCREEN";
        return "FIT FULLSCREEN";
    }

    private void applyScaleMode() {
        ImageView.ScaleType st = (scaleMode == 1) ? ImageView.ScaleType.CENTER_CROP
                : (scaleMode == 2 ? ImageView.ScaleType.FIT_XY : ImageView.ScaleType.FIT_CENTER);
        runOnUiThread(() -> {
            slots[0].setScaleType(st);
            slots[1].setScaleType(st);
        });
    }

    private void showTempBadge(String msg) {
        runOnUiThread(() -> {
            cornerBadge.setText(msg);
            cornerBadge.setVisibility(View.VISIBLE);
            uiHandler.removeCallbacks(hideBadgeTask);
            uiHandler.postDelayed(hideBadgeTask, 4000);
        });
    }

    private ImageView createSlotView() {
        ImageView iv = new ImageView(this);
        iv.setScaleType(ImageView.ScaleType.FIT_CENTER);
        iv.setBackgroundColor(Color.BLACK);
        iv.setLayoutParams(new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1.0f));
        iv.setVisibility(View.GONE);
        return iv;
    }

    private void acceptLoop() {
        try {
            serverSocket = new ServerSocket(PORT);
            serverSocket.setReuseAddress(true);
            while (running) {
                Socket client = serverSocket.accept();
                int slotIdx = allocateSlot(client);
                if (slotIdx == -1) {
                    try { client.close(); } catch (Exception ignored) {}
                } else {
                    new Thread(() -> readStream(slotIdx, client)).start();
                }
            }
        } catch (Exception ignored) {}
    }

    private synchronized int allocateSlot(Socket client) {
        for (int i = 0; i < 2; i++) {
            if (!active[i]) {
                active[i] = true;
                clientSockets[i] = client;
                updateLayout();
                return i;
            }
        }
        return -1;
    }

    private synchronized void releaseSlot(int idx) {
        active[idx] = false;
        try { if (clientSockets[idx] != null) clientSockets[idx].close(); } catch (Exception ignored) {}
        clientSockets[idx] = null;
        try {
            if (audioTracks[idx] != null) {
                audioTracks[idx].stop();
                audioTracks[idx].release();
                audioTracks[idx] = null;
            }
        } catch (Exception ignored) {}
        updateLayout();
    }

    private AudioTrack getOrCreateAudioTrack(int idx) {
        if (audioTracks[idx] != null) return audioTracks[idx];
        int sampleRate = 44100;
        int minBuf = AudioTrack.getMinBufferSize(
                sampleRate, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        AudioTrack track = new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_MOVIE)
                        .build())
                .setAudioFormat(new AudioFormat.Builder()
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(sampleRate)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                        .build())
                .setBufferSizeInBytes(Math.max(minBuf * 2, 8192))
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build();
        track.play();
        audioTracks[idx] = track;
        return track;
    }

    private void updateLayout() {
        runOnUiThread(() -> {
            int count = (active[0] ? 1 : 0) + (active[1] ? 1 : 0);
            slots[0].setVisibility(active[0] ? View.VISIBLE : View.GONE);
            slots[1].setVisibility(active[1] ? View.VISIBLE : View.GONE);
            divider.setVisibility(count == 2 ? View.VISIBLE : View.GONE);
            waitOverlay.setVisibility(count == 0 ? View.VISIBLE : View.GONE);
            if (count == 1) {
                showTempBadge("1 Phone Connected • Mode: " + scaleModeName());
            } else if (count == 2) {
                showTempBadge("2 Phones Split-Screen • TV IP: " + NetworkHelper.getLocalWifiIp());
            } else {
                cornerBadge.setVisibility(View.GONE);
            }
        });
    }

    private void readStream(int idx, Socket client) {
        try {
            client.setSoTimeout(8000);
            DataInputStream dis = new DataInputStream(client.getInputStream());
            while (running && active[idx]) {
                byte pktType = dis.readByte();
                if (pktType == PKT_CONFIG) {
                    byte fill = dis.readByte();
                    if (fill == 1) {
                        scaleMode = 1;
                        applyScaleMode();
                    }
                } else if (pktType == PKT_VIDEO) {
                    int len = dis.readInt();
                    if (len <= 0 || len > 12_000_000) break;
                    byte[] buf = new byte[len];
                    dis.readFully(buf);
                    if (!uiBusy[idx].compareAndSet(false, true)) continue;
                    Bitmap bmp = BitmapFactory.decodeByteArray(buf, 0, len);
                    if (bmp != null) {
                        runOnUiThread(() -> {
                            slots[idx].setImageBitmap(bmp);
                            uiBusy[idx].set(false);
                        });
                    } else {
                        uiBusy[idx].set(false);
                    }
                } else if (pktType == PKT_AUDIO) {
                    int len = dis.readInt();
                    if (len <= 0 || len > 500_000) break;
                    byte[] pcm = new byte[len];
                    dis.readFully(pcm);
                    if (audioEnabled) {
                        AudioTrack track = getOrCreateAudioTrack(idx);
                        track.write(pcm, 0, len);
                    }
                } else {
                    break;
                }
            }
        } catch (Exception ignored) {
        } finally {
            releaseSlot(idx);
        }
    }

    @Override
    protected void onDestroy() {
        running = false;
        uiHandler.removeCallbacksAndMessages(null);
        try { if (serverSocket != null) serverSocket.close(); } catch (Exception ignored) {}
        for (int i = 0; i < 2; i++) releaseSlot(i);
        super.onDestroy();
    }
}
""")


write_file(PKG_PATH / "PcControlActivity.java", r"""
package com.omnimirror.app;

import android.app.Activity;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.util.Base64;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.DataInputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.net.ConnectException;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicBoolean;

public class PcControlActivity extends Activity {
    private static final String SENTINEL = "\u200B";

    private String pcIp;
    private int videoPort = 6000;
    private int ctrlPort = 6001;
    private boolean forceWifi = true;
    private boolean showHud = true;
    private boolean hapticsEnabled = true;
    private boolean trackpadMode = true;
    private float sensitivity = 1.8f;
    private boolean dragHeld = false;
    private boolean guardText = false;

    private ImageView screenView;
    private LinearLayout statusOverlay;
    private TextView statusTitle, statusDetail, hudBadge;
    private HorizontalScrollView toolbarScroll;
    private Button floatingMenuBtn;
    private EditText keyInput;
    private Vibrator vibrator;

    private volatile boolean running = true;
    private volatile boolean ctrlConnected = false;
    private volatile int pcScreenW = 0, pcScreenH = 0;
    private final AtomicBoolean frameBusy = new AtomicBoolean(false);
    private Socket videoSocket;
    private Socket ctrlSocket;
    private final LinkedBlockingQueue<String> cmdQueue = new LinkedBlockingQueue<>();


    private float downX, downY, lastX, lastY;
    private long downTime = 0, lastTapTime = 0;
    private boolean moved = false;
    private boolean twoFingerMode = false;
    private float twoFingerLastY = 0;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        pcIp = getIntent().getStringExtra("pcIp");
        videoPort = getIntent().getIntExtra("videoPort", 6000);
        ctrlPort = videoPort + 1;
        forceWifi = getIntent().getBooleanExtra("forceWifi", true);
        showHud = getIntent().getBooleanExtra("showHud", true);
        hapticsEnabled = getIntent().getBooleanExtra("haptics", true);
        trackpadMode = !getIntent().getBooleanExtra("directMode", false);
        sensitivity = getIntent().getFloatExtra("sensitivity", 1.8f);
        if (getIntent().getBooleanExtra("keepAwake", true)) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
        vibrator = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.BLACK);

   
        FrameLayout screenContainer = new FrameLayout(this);
        screenContainer.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1.0f));

        screenView = new ImageView(this);
        screenView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        screenView.setBackgroundColor(Color.BLACK);
        screenView.setOnTouchListener((v, ev) -> handleTouch(ev));
        screenContainer.addView(screenView);

        hudBadge = new TextView(this);
        hudBadge.setTextColor(Color.parseColor("#38BDF8"));
        hudBadge.setBackgroundColor(Color.parseColor("#99000000"));
        hudBadge.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        hudBadge.setTextSize(12);
        hudBadge.setPadding(18, 8, 18, 8);
        hudBadge.setVisibility(View.GONE);
        FrameLayout.LayoutParams hudLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.START);
        hudLp.setMargins(16, 16, 0, 0);
        hudBadge.setLayoutParams(hudLp);
        screenContainer.addView(hudBadge);


        floatingMenuBtn = new Button(this);
        floatingMenuBtn.setText("Tools");
        floatingMenuBtn.setTextColor(Color.WHITE);
        floatingMenuBtn.setAllCaps(false);
        floatingMenuBtn.setTextSize(12);
        GradientDrawable fabBg = new GradientDrawable();
        fabBg.setColor(Color.parseColor("#CC7C3AED"));
        fabBg.setCornerRadius(30);
        floatingMenuBtn.setBackground(fabBg);
        floatingMenuBtn.setPadding(24, 10, 24, 10);
        floatingMenuBtn.setVisibility(View.GONE);
        floatingMenuBtn.setOnClickListener(v -> {
            toolbarScroll.setVisibility(View.VISIBLE);
            floatingMenuBtn.setVisibility(View.GONE);
        });
        FrameLayout.LayoutParams fabLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.END);
        fabLp.setMargins(0, 0, 18, 18);
        floatingMenuBtn.setLayoutParams(fabLp);
        screenContainer.addView(floatingMenuBtn);


        statusOverlay = new LinearLayout(this);
        statusOverlay.setOrientation(LinearLayout.VERTICAL);
        statusOverlay.setGravity(Gravity.CENTER);
        statusOverlay.setPadding(48, 32, 48, 32);
        statusOverlay.setBackgroundColor(Color.parseColor("#DD0B0F17"));

        statusTitle = new TextView(this);
        statusTitle.setText("Connecting to PC (" + pcIp + ":" + videoPort + ")...");
        statusTitle.setTextColor(Color.WHITE);
        statusTitle.setTextSize(20);
        statusTitle.setTypeface(null, Typeface.BOLD);
        statusTitle.setGravity(Gravity.CENTER);
        statusOverlay.addView(statusTitle);

        statusDetail = new TextView(this);
        statusDetail.setText("Phone Wi-Fi IP: " + NetworkHelper.getLocalWifiIp()
                + (forceWifi ? "  •  Wi-Fi Binding: ON" : ""));
        statusDetail.setTextColor(Color.parseColor("#94A3B8"));
        statusDetail.setTextSize(14);
        statusDetail.setGravity(Gravity.CENTER);
        statusDetail.setPadding(0, 16, 0, 24);
        statusOverlay.addView(statusDetail);

        Button backBtn = new Button(this);
        backBtn.setText("Back to Settings");
        backBtn.setTextColor(Color.WHITE);
        backBtn.setAllCaps(false);
        GradientDrawable backBg = new GradientDrawable();
        backBg.setColor(Color.parseColor("#334155"));
        backBg.setCornerRadius(14);
        backBtn.setBackground(backBg);
        backBtn.setPadding(36, 18, 36, 18);
        backBtn.setOnClickListener(v -> finish());
        statusOverlay.addView(backBtn);
        screenContainer.addView(statusOverlay);


        keyInput = new EditText(this);
        keyInput.setLayoutParams(new FrameLayout.LayoutParams(1, 1));
        keyInput.setBackgroundColor(Color.TRANSPARENT);
        keyInput.setTextColor(Color.TRANSPARENT);
        keyInput.setCursorVisible(false);
        keyInput.setInputType(InputType.TYPE_CLASS_TEXT
                | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        keyInput.setImeOptions(EditorInfo.IME_ACTION_DONE | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        resetSentinel();
        keyInput.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {}
            @Override
            public void afterTextChanged(Editable s) {
                if (guardText) return;
                String str = s.toString();
                if (str.isEmpty()) {
                    sendCmd("KEY backspace");
                    resetSentinel();
                    return;
                }
                String clean = str.replace(SENTINEL, "");
                if (!clean.isEmpty()) {
                    if (clean.contains("\n")) {
                        String beforeNl = clean.replace("\n", "");
                        if (!beforeNl.isEmpty()) sendText(beforeNl);
                        sendCmd("KEY enter");
                    } else {
                        sendText(clean);
                    }
                    resetSentinel();
                }
            }
        });
        keyInput.setOnEditorActionListener((v, actionId, event) -> {
            sendCmd("KEY enter");
            return true;
        });
        keyInput.setOnKeyListener((v, keyCode, event) -> {
            if (event.getAction() == KeyEvent.ACTION_DOWN && keyCode == KeyEvent.KEYCODE_DEL) {
                sendCmd("KEY backspace");
                resetSentinel();
                return true;
            }
            return false;
        });
        screenContainer.addView(keyInput);
        root.addView(screenContainer);

        toolbarScroll = new HorizontalScrollView(this);
        toolbarScroll.setBackgroundColor(Color.parseColor("#111827"));
        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setPadding(10, 10, 10, 10);

        addBarButton(bar, "Hide", "#7C3AED", v -> {
            toolbarScroll.setVisibility(View.GONE);
            floatingMenuBtn.setVisibility(View.VISIBLE);
        });

        Button modeBtn = addBarButton(bar, trackpadMode ? "Mode: Trackpad" : "Mode: Direct", "#0284C7", null);
        modeBtn.setOnClickListener(v -> {
            trackpadMode = !trackpadMode;
            modeBtn.setText(trackpadMode ? "Mode: Trackpad" : "Mode: Direct");
            hapticTick();
        });

        addBarButton(bar, "Keyboard", "#059669", v -> toggleKeyboard());
        addBarButton(bar, "L-Click", "#334155", v -> { hapticTick(); sendCmd("CLICK left"); });
        addBarButton(bar, "R-Click", "#334155", v -> { hapticTick(); sendCmd("CLICK right"); });
        addBarButton(bar, "Dbl-Click", "#334155", v -> { hapticTick(); sendCmd("CLICK double"); });

        Button dragBtn = addBarButton(bar, "Drag: OFF", "#334155", null);
        dragBtn.setOnClickListener(v -> {
            dragHeld = !dragHeld;
            dragBtn.setText(dragHeld ? "Drag: ON" : "Drag: OFF");
            hapticTick();
            sendCmd(dragHeld ? "DOWN left" : "UP left");
        });

        addBarButton(bar, "Scr ↑", "#334155", v -> sendCmd("SCROLL 300"));
        addBarButton(bar, "Scr ↓", "#334155", v -> sendCmd("SCROLL -300"));
        addBarButton(bar, "Enter", "#475569", v -> sendCmd("KEY enter"));
        addBarButton(bar, "Bksp", "#475569", v -> sendCmd("KEY backspace"));
        addBarButton(bar, "Esc", "#475569", v -> sendCmd("KEY escape"));
        addBarButton(bar, "Tab", "#475569", v -> sendCmd("KEY tab"));
        addBarButton(bar, "Win", "#475569", v -> sendCmd("KEY win"));
        addBarButton(bar, "Alt+Tab", "#475569", v -> sendCmd("KEY alt+tab"));
        addBarButton(bar, "Ctrl+C", "#475569", v -> sendCmd("KEY ctrl+c"));
        addBarButton(bar, "Ctrl+V", "#475569", v -> sendCmd("KEY ctrl+v"));
        addBarButton(bar, "Ctrl+Z", "#475569", v -> sendCmd("KEY ctrl+z"));
        addBarButton(bar, "Alt+F4", "#B91C1C", v -> sendCmd("KEY alt+f4"));

        toolbarScroll.addView(bar);
        root.addView(toolbarScroll);
        setContentView(root);

        new Thread(this::videoLoop).start();
        new Thread(this::controlLoop).start();
    }

    private void hapticTick() {
        if (!hapticsEnabled || vibrator == null) return;
        try {
            vibrator.vibrate(VibrationEffect.createOneShot(18, VibrationEffect.DEFAULT_AMPLITUDE));
        } catch (Exception ignored) {}
    }

    private void resetSentinel() {
        guardText = true;
        keyInput.setText(SENTINEL);
        keyInput.setSelection(SENTINEL.length());
        guardText = false;
    }

    private void toggleKeyboard() {
        keyInput.requestFocus();
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm != null) imm.toggleSoftInput(InputMethodManager.SHOW_FORCED, 0);
    }

    private Button addBarButton(LinearLayout bar, String text, String color, View.OnClickListener click) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setTextSize(13);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor(color));
        bg.setCornerRadius(12);
        b.setBackground(bg);
        b.setPadding(22, 14, 22, 14);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(6, 0, 6, 0);
        b.setLayoutParams(lp);
        if (click != null) b.setOnClickListener(click);
        bar.addView(b);
        return b;
    }

    private boolean handleTouch(MotionEvent ev) {
        int action = ev.getActionMasked();
        int count = ev.getPointerCount();

        if (count == 2) {
            if (action == MotionEvent.ACTION_POINTER_DOWN) {
                twoFingerMode = true;
                moved = false;
                twoFingerLastY = (ev.getY(0) + ev.getY(1)) / 2f;
                downTime = System.currentTimeMillis();
            } else if (action == MotionEvent.ACTION_MOVE && twoFingerMode) {
                float curY = (ev.getY(0) + ev.getY(1)) / 2f;
                float dy = curY - twoFingerLastY;
                if (Math.abs(dy) > 10) {
                    moved = true;
                    sendCmd("SCROLL " + (int) (dy * 4));
                    twoFingerLastY = curY;
                }
            }
            return true;
        }

        if (action == MotionEvent.ACTION_POINTER_UP && twoFingerMode && !moved
                && (System.currentTimeMillis() - downTime) < 280) {
            hapticTick();
            sendCmd("CLICK right");
            moved = true;
            return true;
        }

        switch (action) {
            case MotionEvent.ACTION_DOWN:
                twoFingerMode = false;
                moved = false;
                downX = lastX = ev.getX();
                downY = lastY = ev.getY();
                downTime = System.currentTimeMillis();
                if (!trackpadMode) sendDirectMove(downX, downY);
                break;

            case MotionEvent.ACTION_MOVE:
                if (twoFingerMode) break;
                float x = ev.getX();
                float y = ev.getY();
                if (Math.hypot(x - downX, y - downY) > 14) moved = true;
                if (trackpadMode) {
                    int dx = Math.round((x - lastX) * sensitivity);
                    int dy = Math.round((y - lastY) * sensitivity);
                    if (dx != 0 || dy != 0) sendCmd("MOVE_REL " + dx + " " + dy);
                } else {
                    sendDirectMove(x, y);
                }
                lastX = x;
                lastY = y;
                break;

            case MotionEvent.ACTION_UP:
                if (!twoFingerMode && !moved && (System.currentTimeMillis() - downTime) < 260) {
                    hapticTick();
                    long now = System.currentTimeMillis();
                    if (now - lastTapTime < 300) {
                        sendCmd("CLICK double");
                        lastTapTime = 0;
                    } else {
                        sendCmd("CLICK left");
                        lastTapTime = now;
                    }
                }
                twoFingerMode = false;
                break;
        }
        return true;
    }

    private void sendDirectMove(float x, float y) {
        Drawable d = screenView.getDrawable();
        if (d == null) return;
        RectF r = new RectF(0, 0, d.getIntrinsicWidth(), d.getIntrinsicHeight());
        screenView.getImageMatrix().mapRect(r);
        r.offset(screenView.getPaddingLeft(), screenView.getPaddingTop());
        if (r.width() <= 0 || r.height() <= 0) return;
        float nx = Math.max(0f, Math.min(1f, (x - r.left) / r.width()));
        float ny = Math.max(0f, Math.min(1f, (y - r.top) / r.height()));
        sendCmd("MOVE_ABS " + nx + " " + ny);
    }

    private void sendText(String text) {
        String b64 = Base64.encodeToString(text.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
        sendCmd("TEXT " + b64);
    }

    private void sendCmd(String cmd) {
        cmdQueue.offer(cmd);
    }

    private String diagnoseError(Exception e) {
        String myIp = NetworkHelper.getLocalWifiIp();
        if (e instanceof SocketTimeoutException) {
            return "Timed out reaching " + pcIp + ":" + videoPort + "\n"
                    + "• Check Windows Firewall (allow TCP " + videoPort + " & " + ctrlPort + ")\n"
                    + "• Phone IP is " + myIp + " (must match PC network)";
        } else if (e instanceof ConnectException) {
            return "Connection refused by " + pcIp + ":" + videoPort + "\n"
                    + "• Click 'ACTIVER MIROIR PC -> TÉLÉPHONE' on your PC app";
        }
        return "Error: " + e.getMessage() + "\nPhone IP: " + myIp;
    }

    private void videoLoop() {
        while (running) {
            try {
                videoSocket = NetworkHelper.createSocket(this, pcIp, videoPort, 3500, forceWifi);
                DataInputStream dis = new DataInputStream(videoSocket.getInputStream());
                pcScreenW = dis.readInt();
                pcScreenH = dis.readInt();

                runOnUiThread(() -> {
                    statusOverlay.setVisibility(View.GONE);
                    if (showHud) hudBadge.setVisibility(View.VISIBLE);
                });

                int frames = 0;
                long fpsTimer = System.currentTimeMillis();

                while (running) {
                    int len = dis.readInt();
                    if (len <= 0 || len > 12_000_000) break;
                    byte[] buf = new byte[len];
                    dis.readFully(buf);

                    frames++;
                    long now = System.currentTimeMillis();
                    if (showHud && now - fpsTimer >= 1000) {
                        final int fpsVal = frames;
                        frames = 0;
                        fpsTimer = now;
                        runOnUiThread(() -> hudBadge.setText(
                                fpsVal + " FPS • " + pcScreenW + "x" + pcScreenH
                                        + " • Ctrl: " + (ctrlConnected ? "OK" : "Wait")));
                    }

                    if (!frameBusy.compareAndSet(false, true)) continue;
                    Bitmap bmp = BitmapFactory.decodeByteArray(buf, 0, len);
                    if (bmp != null) {
                        runOnUiThread(() -> {
                            screenView.setImageBitmap(bmp);
                            frameBusy.set(false);
                        });
                    } else {
                        frameBusy.set(false);
                    }
                }
            } catch (Exception e) {
                final String diag = diagnoseError(e);
                runOnUiThread(() -> {
                    statusOverlay.setVisibility(View.VISIBLE);
                    hudBadge.setVisibility(View.GONE);
                    statusTitle.setText("Reconnecting to PC (" + pcIp + ":" + videoPort + ")...");
                    statusDetail.setText(diag);
                });
                try { if (videoSocket != null) videoSocket.close(); } catch (Exception ignored) {}
                try { Thread.sleep(1500); } catch (InterruptedException ignored) {}
            }
        }
    }

    private void controlLoop() {
        while (running) {
            try {
                ctrlSocket = NetworkHelper.createSocket(this, pcIp, ctrlPort, 3500, forceWifi);
                ctrlConnected = true;
                PrintWriter out = new PrintWriter(
                        new OutputStreamWriter(ctrlSocket.getOutputStream(), StandardCharsets.UTF_8), true);
                while (running) {
                    String cmd = cmdQueue.take();
                    if ("NOOP".equals(cmd)) continue;
                    out.println(cmd);
                    if (out.checkError()) break;
                }
            } catch (Exception e) {
                ctrlConnected = false;
                try { if (ctrlSocket != null) ctrlSocket.close(); } catch (Exception ignored) {}
                try { Thread.sleep(1500); } catch (InterruptedException ignored) {}
            }
        }
    }

    @Override
    protected void onDestroy() {
        running = false;
        cmdQueue.offer("NOOP");
        try { if (videoSocket != null) videoSocket.close(); } catch (Exception ignored) {}
        try { if (ctrlSocket != null) ctrlSocket.close(); } catch (Exception ignored) {}
        super.onDestroy();
    }
}
""")


ANDROID_JAR = f"{SDK_DIR}/platforms/android-34/android.jar"
KEYSTORE = "/content/debug.keystore"

if not os.path.exists(KEYSTORE):
    run(f'keytool -genkeypair -v -keystore {KEYSTORE} -storepass android -alias debugkey '
        f'-keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=OmniMirrorPro,O=Dev,C=US"')

run(f"aapt2 compile --dir {PROJECT_DIR}/res -o {BUILD_DIR}/resources.zip")
run(f"aapt2 link -o {BUILD_DIR}/base.apk -I {ANDROID_JAR} "
    f"--manifest {PROJECT_DIR}/AndroidManifest.xml --java {BUILD_DIR}/gen "
    f"--min-sdk-version 26 --target-sdk-version 34 --version-code 2 --version-name 2.0 "
    f"{BUILD_DIR}/resources.zip")

java_files = " ".join(str(p) for p in list(PROJECT_DIR.rglob("*.java")))
run(f"javac -source 11 -target 11 -classpath {ANDROID_JAR} -d {BUILD_DIR}/classes {java_files}")
run(f"jar cf {BUILD_DIR}/classes.jar -C {BUILD_DIR}/classes .")
run(f"d8 --min-api 26 --lib {ANDROID_JAR} --output {BUILD_DIR}/dex {BUILD_DIR}/classes.jar")
run(f"zip -u {BUILD_DIR}/base.apk classes.dex", cwd=str(BUILD_DIR / "dex"))
run(f"zipalign -f -p 4 {BUILD_DIR}/base.apk {BUILD_DIR}/aligned.apk")
run(f"apksigner sign --ks {KEYSTORE} --ks-pass pass:android --key-pass pass:android "
    f"--ks-key-alias debugkey --out /content/OmniMirror_Pro_v2.apk {BUILD_DIR}/aligned.apk")

print("\nSUCCESS! Built /content/OmniMirror_Pro_v2.apk")

try:
    from google.colab import files
    files.download("/content/OmniMirror_Pro_v2.apk")
except ImportError:
    print("Not running in Colab; APK saved at /content/OmniMirror_Pro_v2.apk")