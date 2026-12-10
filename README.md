<p align="center"><img src=".github/assets/banner.svg" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/PLATFORM-ANDROID_APK-0d0d12?style=for-the-badge&logo=android&logoColor=ff1e38&labelColor=060608">
  <img src="https://img.shields.io/badge/UI-SLABOT_WEBVIEW-0d0d12?style=for-the-badge&logo=html5&logoColor=ff1e38&labelColor=060608">
  <img src="https://img.shields.io/badge/BACKEND-PYTHON_SYNC-0d0d12?style=for-the-badge&logo=python&logoColor=ff1e38&labelColor=060608">
  <img src="https://img.shields.io/badge/CI%2FCD-GITHUB_ACTIONS-ff1e38?style=for-the-badge&logo=githubactions&logoColor=ffffff&labelColor=060608">
</p>

<p align="center"><img src=".github/assets/divider.svg" width="100%"></p>

> **BotScope APK** — Standalone Android client and Slabot WebView control dashboard engineered for real-time Telegram bot management, live chat monitoring, media control, and automated backend synchronization.

## 📥 Installation & Build Guide

### 📱 1. Phone Setup (Install APK / Termux)

1. **Install APK:** Download the compiled `.apk` from the **Releases** or **Actions** tab and install it on your Android device.
2. **Run Backend / Sync in Termux:**
<pre><code>pkg update && pkg upgrade -y
pkg install python git -y
git clone https://github.com/cyberboz69/botscope-apk.git
cd botscope-apk
pip install starlette uvicorn httpx websockets</code></pre>

---

### 💻 2. PC Setup (Build APK via Gradle)

1. Install **JDK 17+**, **Android SDK**, and **Git**, then clone the repository:
<pre><code>git clone https://github.com/cyberboz69/botscope-apk.git
cd botscope-apk</code></pre>

2. Build the debug APK using Gradle:
- **Linux / macOS:**
<pre><code>chmod +x gradlew && ./gradlew assembleDebug</code></pre>
- **Windows (PowerShell):**
<pre><code>.\gradlew.bat assembleDebug</code></pre>

3. Find the compiled APK at `app/build/outputs/apk/debug/app-debug.apk`.

<p align="center"><img src=".github/assets/divider.svg" width="100%"></p>

## 🖤 Live Project Architecture

| Component | Path | Responsibility |
| :--- | :--- | :--- |
| **Module** | `.venv/` | `.venv` feature module & assets |
| **Android App** | `app/` | Native Android WebView container, manifests & APK resources |
| **Backend Server** | `app.py` | Main web server & dashboard backend |
| **Project File** | `app.py.before_bridge_20261206_023800` | Core build or configuration asset |
| **Project File** | `app.py.before_join_api_20261206_022928` | Core build or configuration asset |
| **Project File** | `app.py.before_message_api_20261206_023922` | Core build or configuration asset |
| **Python Module** | `app_before_read_fix.py` | Backend logic, bridge handler or automation script |
| **Build Config** | `build.gradle` | Project & module Gradle build configuration |
| **Python Module** | `ext_perms_logs.py` | Backend logic, bridge handler or automation script |
| **WebView UI** | `ext_ui.js` | Slabot interface layout & interactive frontend |
| **JVM Config** | `gradle.properties` | Gradle daemon, memory & AndroidX properties |
| **WebView UI** | `index.html` | Slabot interface layout & interactive frontend |
| **Project File** | `index.html.backup-20261206-035730` | Core build or configuration asset |
| **WebView UI** | `index_before_read_fix.html` | Slabot interface layout & interactive frontend |
| **WebView UI** | `index_old_botscope.html` | Slabot interface layout & interactive frontend |
| **Python Module** | `install_bridge.py` | Backend logic, bridge handler or automation script |
| **Python Module** | `install_message_api.py` | Backend logic, bridge handler or automation script |
| **Module** | `integrations/` | `integrations` feature module & assets |
| **Module** | `media/` | `media` feature module & assets |
| **Python Module** | `patch_bridge.py` | Backend logic, bridge handler or automation script |
| **Python Module** | `patch_join_api.py` | Backend logic, bridge handler or automation script |
| **Gradle Settings** | `settings.gradle` | Repository sources & multi-module settings |
| **WebView UI** | `slabot.js` | Slabot interface layout & interactive frontend |
| **Project File** | `slabot_logo.jpg` | Core build or configuration asset |
| **Sync Engine** | `sync_botscope.py` | Synchronizes UI assets & state with bot environment |

<p align="center"><img src=".github/assets/divider.svg" width="100%"></p>

<p align="center"><sub>ENGINEERED IN MIST BLACK &amp; CRIMSON  •  BOTSCOPE PRO</sub></p>
