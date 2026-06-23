# 🎬 Copyright-Free Video Generator (AI Video Blender)

A Windows desktop application (Python + free AI) that combines **two videos into one** professional, social-ready video. It stacks your video over a second (generated / link) video, applies a cinematic look with free AI/OpenCV, removes the original audio, and can add your own background music — then exports a single MP4 you can post to YouTube, Facebook, Reels, Shorts, etc.

> ⚠️ **Legal note:** AI editing and audio removal do **not** make a copyrighted video "copyright-free". This tool creates a transformed/derivative video. Use it only with content you **own**, that is **public-domain / Creative Commons**, or that you have a **license/permission** to use. You confirm your rights inside the app before generating. Platforms can still detect derivative works.

---

## ✨ Features

- 🎞️ **Two videos → one** — stacked layout: **top ~60% your video**, **bottom ~40% generated/link video**.
- 🖼️ **Fills the screen 100%** — both panels cover their area, no black bars.
- 🎨 **Professional cinematic effect** — teal/orange color grade, contrast, saturation, vignette, sharpening, with adjustable **strength** (Low → Very high).
- 🎵 **Background music** — add `mp3 / wav / m4a / aac / ogg / flac`; it auto-loops to fit and trims to the video length.
- 🔇 **Removes original audio** automatically (the source soundtrack is dropped).
- 🌐 **File or link input** — load local files or download from a link (via `yt-dlp`).
- 🧱 **Quality presets** — Fast `854×480`, HD `1280×720`, Full HD `1920×1080`.
- 💻 **Standalone EXE** — ships as a single professional `AIVideoBlender.exe` with custom icon and version info. No Python needed on the target PC.
- ⚡ **Free & offline-friendly** — uses OpenCV + a free neural style model; no paid APIs.

---

## 🧠 How it works

```
   ┌─────────────────────────────┐
   │  TOP ~60%  →  your video     │   (fills the panel)
   ├─────────────────────────────┤
   │  BOTTOM ~40% → generated/    │   (with cinematic effect)
   │                link video    │
   └─────────────────────────────┘
            + optional background music
            = one MP4 (final_blended_video.mp4)
```

1. **Input** — choose your video (top) and a second/generated video (bottom); files or links.
2. **Compose** — OpenCV scales both to fill a 16:9 frame and stacks them with a clean divider.
3. **Effect** — the bottom layer gets a cinematic grade (free, fast) at your chosen strength; a final polish (vignette + sharpen) is applied to the whole frame.
4. **Audio** — the original audio is removed. If you add a music file, FFmpeg muxes it as the new background track.
5. **Export** — a single silent-or-music MP4, ready to upload.

---

## 📦 Requirements

- **Windows 10/11**
- **Python 3.11** (only needed to run from source or build the EXE — end users of the EXE need nothing)
- Dependencies (installed via `requirements.txt`): `opencv-python`, `numpy`, `yt-dlp`, `imageio-ffmpeg`, `pyinstaller`, `pillow`

---

## 🚀 Quick start (run from source)

```powershell
# 1) create/activate a virtual environment (optional but recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) install dependencies
pip install -r requirements.txt

# 3) run the GUI
python app.py
```

In the window:
1. **Top video ~60%** — your input video (file or link).
2. **Bottom video ~40%** — generated / link video (file or link).
3. **Background music (optional)** — pick an audio file.
4. **Style & quality** — choose Effect, Quality, Effect strength, and Top size %.
5. Tick the **rights confirmation**, then click **Generate Video**.

Output: `final_blended_video.mp4`.

---

## 🛠️ Build the professional EXE

```powershell
.\build_exe.bat
```

This bundles the AI model, FFmpeg, and `yt-dlp`, embeds the **app icon** and **version metadata**, and produces:

```
dist\AIVideoBlender.exe
```

Double-click it or share it — it runs on any Windows PC without Python.

---

## 💻 Command-line usage

```powershell
# Stacked (default): your video on top, generated video on bottom, with music
python main.py --input "my_video.mp4" --generated "bottom.mp4" --music "song.mp3" --i-own-rights

# Use links instead of files, Full HD, stronger effect
python main.py --input-url "YOUR_LINK" --generated-url "OTHER_LINK" --out-width 1920 --strength 2.2 --i-own-rights
```

**Key flags**

| Flag | Description |
|------|-------------|
| `--input`, `--input-url` | Your video (top ~60%) — file or link |
| `--generated`, `--generated-url` | Generated/link video (bottom ~40%) — file or link |
| `--music` | Optional background music (`mp3/wav/m4a/...`) |
| `--layout` | `stack` (default), `columns`, `split`, `pip` |
| `--effect` | `cinematic` (default) or `none` |
| `--strength` | Effect strength (e.g. `1.0`, `1.5`, `2.2`) |
| `--out-width` | `854`, `1280`, or `1920` |
| `--output` | Output MP4 path |
| `--i-own-rights` | Skip the interactive rights prompt |

---

## 🗂️ Project structure

| File | Purpose |
|------|---------|
| `app.py` | Desktop GUI (entry point for the EXE) |
| `video_engine.py` | Core engine: download, effects, compose, music muxing, export |
| `main.py` | Command-line interface (same engine) |
| `build_exe.bat` | One-click EXE builder (PyInstaller) |
| `version_info.txt` | Windows version metadata for the EXE |
| `app.ico` | Application icon |
| `requirements.txt` | Python dependencies |

> The free AI model (`starry_night.t7`, ~25 MB) is **downloaded automatically** on first run and bundled into the EXE at build time. It is not stored in this repo.

---

## ⚖️ Disclaimer

This software is provided for educational and lawful creative use only. It transforms videos and removes/replaces audio, but it **cannot** grant you rights to content you do not own. You are solely responsible for ensuring you have permission to use and publish any video or audio you process. The authors accept no liability for misuse.

## 📄 License

Released under the **MIT License** — see [LICENSE](LICENSE).
