# OmniMirror-Pro
All-in-one local screen mirroring suite: cast 1 or 2 Android phones (fullscreen + audio) to Android Smart TV, mirror &amp; control your Windows PC from your phone via touch cursor &amp; virtual keyboard, and run low-latency gaming Phone-to-PC mirroring.
# OmniMirror Pro & TurboMirror PC

An all-in-one, local-network screen mirroring and remote control suite connecting **Android Phones**, **Android Smart TVs**, and **Windows PCs** over Wi-Fi, USB, or Windows Mobile Hotspot—with zero cloud servers or third-party accounts required.

---

## Features

### 1. Phone → Android Smart TV (1 or 2 Phones)
- **Single & Dual Split-Screen:** Cast 1 phone in fullscreen or connect **2 phones simultaneously** for automatic 50/50 split-screen viewing on your Android Smart TV.
- **Dynamic Landscape Fullscreen:** Automatically resizes the stream to true widescreen (up to **1080p / 1440p**) when rotating your phone for movies or games.
- **Internal Audio Streaming:** Streams media and game audio directly from Android 10+ devices to the TV.
- **TV Remote Controls:** Press **OK / Enter** on your TV remote to cycle between **Fit**, **Cinema Fill (Edge-to-Edge)**, and **Stretch**, or press **Up / Down** to mute/unmute audio.
- **1-Tap Presets:** Instantly switch between **Cinema 1080p**, **Gaming 60FPS**, and **Eco Wi-Fi** profiles, plus custom resolution, FPS, and JPEG quality controls.

### 2. Windows PC → Phone (Live Screen + Remote Control)
- **Touch Mouse & Trackpad:** Switch between **Trackpad Mode** (laptop-style relative cursor with adjustable speed) and **Direct Touch Mode**.
- **Multi-Touch Gestures:** Single tap (left click), double tap (double click), two-finger tap (right click), two-finger drag (scroll), and toggleable **Drag Lock**.
- **Virtual Keyboard & Shortcuts:** Type directly into Windows using your phone's soft keyboard (with Win32 Unicode support for accents and symbols) plus quick-access keys (`Win`, `Enter`, `Backspace`, `Esc`, `Tab`, `Alt+Tab`, `Ctrl+C`, `Ctrl+V`, `Ctrl+Z`, `Alt+F4`).
- **Auto-Find Scanner & Force Wi-Fi Routing:** Scans your Wi-Fi or PC Hotspot subnet to locate your PC automatically and binds traffic to Wi-Fi so mobile data does not interrupt Hotspot connections.
- **Live HUD & Haptics:** Optional real-time FPS/resolution overlay, collapsible toolbar, and haptic click feedback.

### 3. Phone → Windows PC (TurboMirror Pro Gaming Hub)
- **Zero-Copy `scrcpy` v5.0.1 Launcher:** GUI for hardware-accelerated GPU decoding (`d3d11va`), `H.264 / H.265 / AV1` selection, up to `120 FPS`, UHID keyboard/mouse/gamepad simulation, screen-off mode, and virtual 1080p displays.
- **Built-in Wi-Fi Direct Room:** Start/stop Windows Mobile Hotspot directly from the app for router-free low-latency streaming.
- **Anti-Lag Wi-Fi Shield:** Disables Windows background Wi-Fi scanning (`netsh wlan set autoconfig`) during sessions and restores it automatically on exit.
- **Single PC IP Detector & Firewall Helper:** Filters out virtual/VPN adapters to display your active PC IP and opens required TCP ports.

---

## Repository Structure

```text
OmniMirror-Pro/
├── turbomirror_pc.py          # Windows GUI (Phone -> PC scrcpy hub + PC -> Phone server)
├── build_omnimirror_colab.py  # Self-contained Google Colab script to compile OmniMirror_Pro_v2.apk
├── requirements.txt           # Python dependencies for Windows
├── .gitignore
└── README.md
```

---

## Quick Start

### Option A: Download Ready-to-Run Builds (Recommended)
1. Go to the **[Releases](https://github.com/RayenAbid425/OmniMirror-Pro/releases)** page.
2. Download **`OmniMirror_Pro_v2.apk`** and install it on your Android phone(s) and Android Smart TV.
3. Download **`TurboMirrorPro.exe`** on your Windows 10/11 PC.

### Option B: Run or Build From Source

#### Windows PC App
1. Clone the repository and install dependencies:
   ```cmd
   git clone [https://github.com/RayenAbid425/OmniMirror-Pro.git](https://github.com/RayenAbid425/OmniMirror-Pro.git)
   cd OmniMirror-Pro
   pip install -r requirements.txt
   ```
2. Place `scrcpy.exe`, `adb.exe`, `scrcpy-server`, and their `.dll` files in the project folder (or a `scrcpy_bin` subfolder) if you want Phone → PC mirroring.
3. Launch the app:
   ```cmd
   python turbomirror_pc.py
   ```
4. *(Optional)* Compile into a standalone `.exe` with PyInstaller:
   ```cmd
   pip install pyinstaller
   pyinstaller --onefile --noconsole --collect-all customtkinter --name="TurboMirrorPro" turbomirror_pc.py
   ```

#### Android APK (Google Colab — No Android Studio Needed)
1. Open [Google Colab](https://colab.research.google.com/) and create a new notebook.
2. Copy the contents of `build_omnimirror_colab.py` into a cell and run it.
3. Colab installs Android SDK Build-Tools 34, compiles the native Java app, signs it, and automatically downloads **`OmniMirror_Pro_v2.apk`**.

---

## Usage Guide

### Cast & Control PC From Phone
1. On Windows, open **TurboMirror Pro** and click **Débloquer Pare-feu (6000/6001)** (accept the Administrator prompt once).
2. Click **ACTIVER MIROIR PC -> TÉLÉPHONE**.
3. Make sure your phone is on the **same Wi-Fi** (or connected to the PC's Hotspot, where the PC IP is `192.168.137.1`).
4. Open **OmniMirror Pro** on your phone → section **3. View & Control PC from Phone** → tap **AUTO-FIND PC** (or type the PC IP without a port) → tap **CONNECT & CONTROL PC**.

### Cast 1 or 2 Phones to Smart TV
1. Open **OmniMirror Pro** on your Android Smart TV and select **OPEN SMART TV RECEIVER**.
2. On your phone(s), choose a preset (e.g., **Cinema 1080p**), tap **Auto-Find TV** (or enter the IP shown on the TV), and tap **START CASTING TO TV**.
3. Rotate your phone sideways to switch to full-width widescreen automatically.

---

## Network & Firewall Ports

| Direction | Protocol | Port(s) | Purpose |
| :--- | :--- | :--- | :--- |
| Phone → Smart TV | TCP | `5555` | Video frames, internal audio, and display mode config |
| PC → Phone | TCP | `6000` | Live Windows desktop video stream |
| Phone → PC | TCP | `6001` | Touch cursor, scroll, drag, and virtual keyboard commands |

If Windows Firewall blocks incoming PC → Phone connections, run Command Prompt as Administrator and allow the ports manually:
```cmd
netsh advfirewall firewall add rule name="OmniMirror_Video" dir=in action=allow protocol=TCP localport=6000 profile=any
netsh advfirewall firewall add rule name="OmniMirror_Control" dir=in action=allow protocol=TCP localport=6001 profile=any
```

---

## Requirements
- **Windows:** Windows 10 / 11, Python 3.10+, `customtkinter`, `mss`, `pillow`, `pyautogui`, and `scrcpy` v5.0.1+ (for Phone → PC mode).
- **Android Phone / Smart TV:** Android 8.0+ (API 26+); Android 10+ (API 29+) required for internal audio casting.
