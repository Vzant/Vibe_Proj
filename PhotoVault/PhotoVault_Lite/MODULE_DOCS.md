# PhotoVault Lite — Module Documentation

This document describes the internal structure, responsibilities, and interactions
for the PhotoVault Lite demo application. It is intended to help you quickly
understand where functionality lives, what the code depends on, and how the
pieces are composed.

## High-level architecture

- `photovault_0__1.py` — single-file, self-contained implementation with the
  complete application stack: configuration constants, a small SQLite-backed
  library index, thumbnail generation, a background scanner, and a compact
  inlined front-end UI implemented as HTML+JS inside the file.

- `photovault.py` — tiny wrapper/entrypoint that initializes the DB, starts a
  background scan thread and runs the Flask app. Prefer running this file for
  a consistent `python photovault.py` experience.

- `requirements.txt` — pinned runtime dependencies (Flask, Pillow, Werkzeug,
  watchdog). CI also relies on this file.

## Key directories / files

- `my_photos/` — default photo library root (user-managed). The app scans this
  folder for media and adds entries to the internal SQLite database.

- `.photovault_data/` — internal data directory storing thumbnails and the
  `library.db` SQLite file. The app intentionally keeps this separate from
  `my_photos` to avoid recursion during scans.

- `thumbnails/` — inside `.photovault_data/` (stores small jpeg previews).

- `tests/` — unit / integration tests covering basic app behaviors.

- `.github/workflows/ci.yml` — CI workflow that installs pinned deps, ensures
  Pillow is available, and runs the pytest suite.

## Dependencies & why they are needed

- Flask — provides the web server and routing for the UI/API layers.
- Pillow — used to open images, read EXIF metadata and generate thumbnails.
- sqlite3 — built-in and used as a zero-config database for indexing media.
- watchdog — optional dependency to observe `my_photos` and trigger scans
  (useful on low-power machines to avoid polling).

## Data flow

1. On startup, `init_db()` creates the DB schema in `.photovault_data/library.db`.
2. `scan_library()` walks `my_photos` and inserts unindexed files into `media`.
3. When the UI requests a thumbnail (`/thumbnail/<id>`), `generate_thumbnail()`
   creates a small JPEG in thumbnails/ and returns it.
4. Full media is served directly from the file system by `/view/<id>`.

## Security & production notes

- The demo stores credentials at the top of the module for convenience. For
  anything exposed to public networks you must provide stronger authentication,
  use environment variables or secrets, and run behind TLS.

- Flask's built-in server is fine for local testing but not production — use
  gunicorn/uvicorn for production deployments.

## Running locally

```bash
# Install pinned dependencies
pip install -r requirements.txt
# Run the app (preferred entrypoint)
python photovault.py
```

## Testing & CI

- Tests live in the `tests/` folder and include smoke, API-level, and
  integration tests. Integration tests exercise thumbnail generation using
  Pillow; CI installs Pillow explicitly to make those tests reliable.

## Extending the project

- Split `photovault_0__1.py` into smaller modules (db, scanner, thumbnails, web)
  for easier maintenance.
- Add an authentication system with hashed passwords in a config file or env
  variables.
- Add streaming thumbnail generation for large video files using ffmpeg or
  an optional preprocessor.

If you'd like, I can produce a graphical architectural diagram or split the
core functionality into separate modules to make it easier to maintain.
