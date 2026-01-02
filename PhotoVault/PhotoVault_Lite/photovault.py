"""Small entrypoint wrapper for PhotoVault.

Purpose
-------
This module provides a small, convenient `python photovault.py` command that
starts the PhotoVault Lite application. The heavy lifting (HTTP routing,
thumbnailing, DB logic) is implemented in `photovault_0__1.py` and this
wrapper simply orchestrates common boot steps.

Behavior
--------
- Calls `init_db()` to ensure the database schema exists.
- Starts the background library scanner in a separate daemon thread.
- Runs the Flask app on the configured HOST/PORT from the implementation.

Why a wrapper?
---------------
Keeping a tiny, human-friendly entrypoint file makes it easy to run the app
(`python photovault.py`) and keeps the larger implementation file untouched.
When embedding this project into a larger codebase you can import `main()`
programmatically.

Security / usage note
---------------------
This entrypoint starts Flask's built-in development server. For any
production/exposed deployment use a real WSGI server (gunicorn/uvicorn)
and proper TLS configuration.
"""

from photovault_0__1 import app, init_db, scan_library, HOST, PORT
import threading
import sys

def main():
    # Initialize DB and start background scanner same as original file
    init_db()

    t = threading.Thread(target=scan_library, daemon=True)
    t.start()

    print("PhotoVault started (entrypoint photovault.py)")
    app.run(host=HOST, port=PORT, threaded=True)

if __name__ == '__main__':
    main()
