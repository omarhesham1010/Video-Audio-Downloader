# Universal Media Downloader

A professional Python desktop application for downloading media (video & audio) from **any website** supported by [yt-dlp](https://github.com/yt-dlp/yt-dlp).

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- 🌐 Download from **any website** supported by yt-dlp (YouTube, Twitter/X, TikTok, Vimeo, SoundCloud, and hundreds more)
- 🎥 **MP4 video** downloads with resolution selection (Best / 1080p / 720p / 480p / 360p)
- 🎵 **MP3 audio** extraction with quality selection (Best / 320 / 192 / 128 kbps)
- 📋 **Playlist support** with auto-folder creation and per-video + overall progress
- 🏷️ **Metadata embedding** (title, artist, date, description) into MP3 files
- 🖼️ **Thumbnail embedding** as album art + optional separate download
- 📊 **Real-time progress** — percentage, speed, ETA, current filename
- 🧵 **Multithreaded** — UI never freezes during downloads
- 🌙 **Dark theme** — Modern, professional design
- 📋 **Scrollable log panel** with timestamped, colour-coded messages
- 🛡️ **Comprehensive error handling** — friendly messages for network errors, DRM, geo-blocks, etc.

---

## Requirements

| Dependency | Install |
|---|---|
| **Python 3.11+** | [python.org](https://www.python.org/downloads/) |
| **yt-dlp** | `pip install yt-dlp` |
| **FFmpeg** | See below |

### Installing FFmpeg

FFmpeg is required for audio extraction and video merging.

**Windows:**
1. Download from <https://ffmpeg.org/download.html> (or use `winget install ffmpeg`).
2. Extract and add the `bin` folder to your system `PATH`.
3. Verify: `ffmpeg -version`

**macOS:**
```bash
brew install ffmpeg
```

**Linux (Debian/Ubuntu):**
```bash
sudo apt install ffmpeg
```

---

## Quick Start

```bash
# 1. Install Python dependency
pip install yt-dlp

# 2. Run the application
python app.py
```

---

## Usage

1. **Paste** a media URL into the URL field.
2. Click **🔍 Analyze** to detect the platform, title, and playlist info.
3. Choose **MP3** or **MP4** and select quality / options.
4. Click **📁 Browse** to choose a download folder (defaults to your Downloads).
5. Click **⬇ Start Download** and watch the progress bar.

---

## Building a Windows Executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed app.py
```

The standalone `.exe` will be in the `dist/` folder.

---

## License

MIT
