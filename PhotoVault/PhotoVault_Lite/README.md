# 🚀 PhotoVault Lite

**PhotoVault Lite** is a lightweight, local-first photo manager that mirrors the core usability of Google Photos while remaining optimized for older or resource-constrained machines. It runs entirely on your hardware — no cloud required — and is designed for easy, private photo management across Windows, macOS and Linux.

---

## ✨ Key Highlights

- **Offline-first & Local** — Runs completely without internet; your photos stay private and on-device.
- **Smart Gallery** — Chronological timeline views (day / month groupings) for fast browsing.
- **Face / Object Grouping (Lite)** — Lightweight grouping mechanism that can be extended to full AI later.
- **Albums & Trash** — Full album management and a soft-delete trash bin for safe edits.
- **Optimized for Slow Machines** — Lazy-loading, efficient thumbnail caching, and minimal memory overhead.
- **Remote Access** — Optional built-in secure web server for access from phones & laptops on the same Wi‑Fi network.

---

## 🧭 Quick Setup

Get the small set of runtime dependencies and start the app locally.

```bash
# Install required Python packages
pip install flask pillow werkzeug

# Optional (for advanced face recognition — **not required**):
# pip install face_recognition opencv-python
```

### 📁 Files included

- `requirements.txt` — lists the lightweight runtime deps (flask, pillow, werkzeug). Use `pip install -r requirements.txt` to install.
- `run.sh` / `run.bat` — small cross-platform helper scripts to install requirements (if present) and start the app.

Notes:
- The project intentionally keeps face-recognition dependencies optional so it runs quickly on older machines.
- If you enable advanced features, verify your platform supports the optional libraries.

> ✅ This repo now pins dependency versions in `requirements.txt` for reproducible installs. Use `pip install -r requirements.txt` to install the exact versions we recommend.

---

## ▶️ Quick Start

1. Clone the repository and change into the PhotoVault_Lite directory.
2. Ensure the required Python packages are installed (see Setup above).
3. Run the app with your Python launcher (example):

```bash
# If the project has a standalone entrypoint `photovault_0__1.py` prefer that:
python photovault_0__1.py

# Otherwise fall back to the module entry (if present):
python -m photo_vault_lite.app
```

Or use the cross-platform launcher scripts included in the project root:

Unix/macOS (make executable with `chmod +x run.sh` if needed):

```bash
./run.sh
```

Windows:

```powershell
run.bat
```

Open your browser and navigate to the local server URL printed in the console (typically http://127.0.0.1:5000).

---

## 📂 Typical Use Cases

- Keep an offline, private archive of family photos
- Quickly browse large collections on older hardware
- Serve photos to local devices over Wi‑Fi without exposing them to the Internet

---

## 2. The Tool

The core tool is a lightweight Python script (commonly named `photovault_0__1.py`) which performs indexing, generates thumbnails, and runs a small Flask web server for the gallery UI.

It will create a `my_photos` folder next to the script when first run and automatically index new files dropped into that folder.

## 3. How it Works

1. Run the script:

```bash
python photovault_0__1.py
```

This will create a `my_photos` folder in the same directory.

2. Add your photos

Copy your folders of photos and videos into `my_photos`. The script will detect them automatically in the background — you'll see "Indexed: filename.jpg" in the console.

3. Access the interface

- Local: Open your browser to http://localhost:5000
- Remote: Find your computer's local IP (e.g. 192.168.1.50) and browse to http://192.168.1.50:5000 from any device on the same Wi‑Fi

4. Login

Default credentials (change these in `photovault_0__1.py` for better security):

- Username: `admin`
- Password: `password123`

## 4. "Old Machine" Optimizations

- **Lazy Loading** — The web interface only loads images when you scroll to them.
- **Thumbnail Caching** — A `thumbnails/` folder contains smaller previews so the gallery loads instantly even on large files.
- **SQLite** — Uses a single-file SQLite database (no database server required), which is fast and widely supported.

---

## ✅ Tests & CI

This repository includes a tiny smoke-test and an example GitHub Actions CI workflow that runs the tests on push or PR to `main`.

To run tests locally:

```bash
pip install -r requirements.txt
pytest -q
```

## 🛠️ Extensibility & Notes

- Face/Object grouping is provided as a lightweight mechanism; easily pluggable with full ML models later.
- Thumbnail caching and lazy-loading make it friendly for limited-memory systems.

---

## 📸 Screenshots / Demo
Add screenshots or a short animated GIF here showing the timeline view and grouping features.

---

## 📘 License & Contributing
This project is open source — feel free to submit PRs, file issues, or propose improvements.