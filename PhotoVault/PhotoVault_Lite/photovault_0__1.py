import os
import sys
import sqlite3
import threading
import time
import datetime
import mimetypes
import hashlib
import json
import secrets
"""PhotoVault Lite - single-file web photo manager.

This module implements the core application logic for PhotoVault Lite — a
small, local-first photo manager with a lightweight Flask UI. The file is
organized into the following logical sections:

- Configuration: constants (paths, credentials, host/port) that are easy for
    users to change when testing the app locally.
- Backend engine: database helpers, scanner, and thumbnail generator. This
    includes SQLite database setup and scanning the photo root for media.
- Web interface: the Flask app, inline HTML/JS for the client UI, and API
    routes (photos, albums, thumbnails, view endpoints and simple auth).

Why this single-file design?
- Keeps the demo easy to inspect and run on older machines without complex
    packaging. The single-file layout makes it convenient to read and prototype
    quickly. For production use, consider modularizing parts into packages.

Dependencies
- Flask — web server and HTTP routing
- Pillow (PIL) — image processing for thumbnails and EXIF extraction
- sqlite3 (builtin) — lightweight DB used for the library index
- werkzeug — password helpers (already included by Flask)

Interactions with other modules
- The module writes application data into `DATA_DIR` (.photovault_data by
    default) and reads photos from `PHOTO_ROOT` (my_photos). The `thumbnails`
    directory inside `DATA_DIR` stores generated preview images.

Security notes
- Username/password are stored as module-level constants and not hardened
    for production. Do not expose this server on the public internet without
    proper authentication, TLS/HTTPS and hardened secrets.
"""

from concurrent.futures import ThreadPoolExecutor
from flask import Flask, send_file, request, jsonify, Response, render_template_string, redirect, url_for, session
from PIL import Image, ExifTags
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# ==========================================
# CONFIGURATION
# ==========================================
# Change these credentials for your remote access security
USERNAME = "admin"
PASSWORD = "password123" 

# Where your photos are located (Change this path if needed, or use current dir)
PHOTO_ROOT = "./my_photos" 
DATA_DIR = "./.photovault_data"
DB_PATH = os.path.join(DATA_DIR, "library.db")
THUMB_DIR = os.path.join(DATA_DIR, "thumbnails")
HOST = "0.0.0.0"  # Allows remote access
PORT = 5000

# Optimization: Number of threads for thumbnail generation
WORKER_THREADS = 2 

# ==========================================
# BACKEND ENGINE
# ==========================================

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# Ensure directories exist
if not os.path.exists(PHOTO_ROOT):
    os.makedirs(PHOTO_ROOT)
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)
if not os.path.exists(THUMB_DIR):
    os.makedirs(THUMB_DIR)

# Database Setup
def get_db():
    """Return a sqlite3 connection configured for the app's DB file.

    Notes:
    - This creates a new connection on each call and sets a row factory so
      rows are returned as mapping-like objects. For the tiny demo app this
      is good enough. For high concurrency consider connection pooling.
    """
    # Connect to the file-based SQLite DB (DB_PATH configured above)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create the database schema if it doesn't exist.

    The lite schema stores a 'media' table and a very small album mapping.
    We keep the schema intentionally tiny to make the app easy to reason
    about and to be resilient on older machines.
    """
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE,
            filename TEXT,
            timestamp INTEGER,
            date_str TEXT,
            type TEXT,
            hash TEXT,
            trash INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS albums (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT
        );
        CREATE TABLE IF NOT EXISTS album_media (
            album_id INTEGER,
            media_id INTEGER,
            FOREIGN KEY(album_id) REFERENCES albums(id),
            FOREIGN KEY(media_id) REFERENCES media(id)
        );
    ''')
    conn.close()

# Helper: Get image date from EXIF or file stats
def get_date_taken(path):
    """Try to extract a photo's taken date from EXIF, fallback to mtime.

    The function attempts to read DateTimeOriginal from EXIF tags. If that
    information is not available (or parsing fails) it falls back to the
    file's modification time.
    """
    try:
        image = Image.open(path)
        exif = image._getexif()
        if exif:
            for tag, value in exif.items():
                if tag in ExifTags.TAGS and ExifTags.TAGS[tag] == 'DateTimeOriginal':
                    return datetime.datetime.strptime(value, '%Y:%m:%d %H:%M:%S').timestamp()
    except:
        pass
    return os.path.getmtime(path)

# Background Scanner
def scan_library():
    """Scan PHOTO_ROOT for supported media and populate the DB.

    Behavior:
    - Walks the PHOTO_ROOT directory tree
    - Skips the internal DATA_DIR so we don't index thumbnails or DB files
    - Detects common image and video extensions and inserts them into `media`
      when we haven't seen them before
    - Uses get_date_taken() to extract date metadata
    """
    print("Starting library scan...")
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Index new files
    for root, dirs, files in os.walk(PHOTO_ROOT):
        # Skip internal data dir
        if os.path.abspath(root).startswith(os.path.abspath(DATA_DIR)):
            continue
            
        for file in files:
            if file.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.mp4', '.mov')):
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, PHOTO_ROOT)
                
                # Check if exists
                cursor.execute("SELECT id FROM media WHERE path = ?", (rel_path,))
                if not cursor.fetchone():
                    ts = get_date_taken(full_path)
                    date_str = datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                    mime = 'video' if file.lower().endswith(('.mp4', '.mov')) else 'image'
                    
                    cursor.execute(
                        "INSERT INTO media (path, filename, timestamp, date_str, type) VALUES (?, ?, ?, ?, ?)",
                        (rel_path, file, ts, date_str, mime)
                    )
                    print(f"Indexed: {file}")
    
    conn.commit()
    conn.close()
    print("Scan complete.")

# Thumbnail Generator (Optimized for old hardware)
def generate_thumbnail(media_path, media_id):
    """Create (or reuse) a small JPEG thumbnail for a media file.

    For photos this opens the file with Pillow, resizes it and writes a
    compressed JPEG to the thumbnails folder. For a demo-level app we keep
    settings conservative (300x300, quality=70) so thumbnails are small and
    quick to generate on old machines.
    """
    thumb_path = os.path.join(THUMB_DIR, f"{media_id}.jpg")
    if os.path.exists(thumb_path):
        return thumb_path
    
    full_path = os.path.join(PHOTO_ROOT, media_path)
    try:
        with Image.open(full_path) as img:
            img.thumbnail((300, 300))
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img.save(thumb_path, "JPEG", quality=70)
        return thumb_path
    except Exception as e:
        print(f"Error thumbnailing {media_path}: {e}")
        return None

# Auth Decorator
def login_required(f):
    """Simple decorator that redirects anonymous users to the login page.

    This is intentionally minimal — session-based local auth only. For
    production you would use a stronger, tested authentication mechanism.
    """
    def wrapper(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

# ==========================================
# WEB INTERFACE (HTML/JS/CSS)
# ==========================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PhotoVault</title>
    <style>
        :root {
            --bg: #fff; --text: #202124; --accent: #1a73e8; --trash: #d93025;
            --nav-width: 250px;
        }
        body { margin: 0; font-family: 'Google Sans', Roboto, Arial, sans-serif; background: var(--bg); color: var(--text); display: flex; height: 100vh; overflow: hidden; }
        
        /* Sidebar */
        nav { width: var(--nav-width); border-right: 1px solid #dadce0; padding: 20px; display: flex; flex-direction: column; flex-shrink: 0; }
        nav h2 { font-size: 22px; color: var(--accent); display: flex; align-items: center; gap: 10px; margin-top: 0; }
        nav a { text-decoration: none; color: #5f6368; padding: 12px 16px; border-radius: 24px; display: block; margin-bottom: 4px; font-weight: 500; transition: 0.2s; cursor: pointer; }
        nav a:hover, nav a.active { background: #e8f0fe; color: var(--accent); }
        nav .spacer { flex: 1; }
        
        /* Main Area */
        main { flex: 1; overflow-y: auto; padding: 20px; position: relative; }
        
        /* Grid */
        .timeline-header { font-size: 14px; font-weight: 500; color: #5f6368; margin: 20px 0 10px 0; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px; }
        .item { position: relative; aspect-ratio: 1; background: #f1f3f4; border-radius: 8px; overflow: hidden; cursor: pointer; transition: transform 0.1s; }
        .item:active { transform: scale(0.98); }
        .item img { width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity 0.3s; }
        .item img.loaded { opacity: 1; }
        .video-badge { position: absolute; top: 8px; right: 8px; background: rgba(0,0,0,0.6); color: #fff; padding: 2px 6px; border-radius: 4px; font-size: 10px; }
        
        /* Selection Overlay */
        .item.selected { border: 4px solid var(--accent); }
        .check { position: absolute; top: 8px; left: 8px; width: 20px; height: 20px; background: rgba(255,255,255,0.8); border-radius: 50%; display: none; }
        .item:hover .check, .item.selected .check { display: flex; align-items: center; justify-content: center; }
        .item.selected .check { background: var(--accent); color: white; }
        
        /* Toolbar */
        .toolbar { position: absolute; top: 20px; right: 20px; background: white; padding: 10px 20px; border-radius: 30px; box-shadow: 0 1px 3px rgba(0,0,0,0.2); display: none; gap: 15px; align-items: center; z-index: 100; }
        .toolbar.visible { display: flex; }
        .btn { border: none; background: none; cursor: pointer; font-weight: 500; color: #5f6368; }
        .btn:hover { color: var(--text); }
        
        /* Viewer Modal */
        .viewer { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: #000; z-index: 1000; display: none; flex-direction: column; }
        .viewer.active { display: flex; }
        .viewer-content { flex: 1; display: flex; align-items: center; justify-content: center; }
        .viewer img, .viewer video { max-width: 100%; max-height: 100vh; }
        .viewer-close { position: absolute; top: 20px; left: 20px; color: white; font-size: 24px; cursor: pointer; background: rgba(0,0,0,0.5); width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }

        /* Login */
        .login-box { width: 100%; height: 100vh; display: flex; align-items: center; justify-content: center; background: #f0f2f5; }
        .login-form { background: white; padding: 40px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); width: 300px; }
        .login-form input { width: 100%; padding: 10px; margin: 10px 0; border: 1px solid #dadce0; border-radius: 4px; box-sizing: border-box; }
        .login-form button { width: 100%; padding: 10px; background: var(--accent); color: white; border: none; border-radius: 4px; cursor: pointer; }

        /* Responsive */
        @media (max-width: 600px) {
            body { flex-direction: column; }
            nav { width: 100%; height: 60px; flex-direction: row; border-right: none; border-bottom: 1px solid #dadce0; padding: 10px; overflow-x: auto; box-sizing: border-box; }
            nav h2 { display: none; }
            nav .spacer { display: none; }
            main { padding: 10px; }
            .grid { grid-template-columns: repeat(3, 1fr); gap: 2px; }
            .item { border-radius: 0; }
        }
    </style>
</head>
<body>

{% if not user %}
<div class="login-box">
    <form class="login-form" action="/login" method="post">
        <h2 style="margin-top:0; color:#1a73e8">Sign in</h2>
        <input type="text" name="username" placeholder="Username" required>
        <input type="password" name="password" placeholder="Password" required>
        <button type="submit">Next</button>
    </form>
</div>
{% else %}

<nav>
    <h2>PhotoVault</h2>
    <a onclick="loadView('photos')" class="active" id="nav-photos">Photos</a>
    <a onclick="loadView('albums')" id="nav-albums">Albums</a>
    <a onclick="loadView('memories')" id="nav-memories">Memories</a>
    <div class="spacer"></div>
    <a onclick="loadView('trash')" id="nav-trash" style="color: var(--trash)">Trash</a>
    <a href="/logout">Logout</a>
</nav>

<main>
    <div id="toolbar" class="toolbar">
        <span id="selected-count">0 selected</span>
        <button class="btn" onclick="addToAlbum()">Add to Album</button>
        <button class="btn" onclick="moveToTrash()">Trash</button>
        <button class="btn" onclick="clearSelection()">Cancel</button>
    </div>
    <div id="content">
        <!-- Dynamic Content -->
    </div>
</main>

<div id="viewer" class="viewer">
    <div class="viewer-close" onclick="closeViewer()">✕</div>
    <div class="viewer-content" id="viewer-container"></div>
</div>

<script>
    let currentView = 'photos';
    let selectedItems = new Set();
    let allMedia = [];

    // --- Core Logic ---

    async function loadView(view) {
        currentView = view;
        document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
        document.getElementById('nav-' + view).classList.add('active');
        const content = document.getElementById('content');
        content.innerHTML = '<div style="text-align:center; padding:50px; color:#999">Loading...</div>';

        try {
            const res = await fetch(`/api/${view}`);
            const data = await res.json();
            allMedia = data;
            renderGrid(data);
        } catch(e) {
            content.innerHTML = '<div style="text-align:center; padding:50px">Error loading data.</div>';
        }
    }

    function renderGrid(data) {
        const content = document.getElementById('content');
        content.innerHTML = '';
        
        if (data.length === 0) {
            content.innerHTML = '<div style="text-align:center; padding:50px; color:#999">No items found.</div>';
            return;
        }

        // Group by Date
        const grouped = {};
        data.forEach(item => {
            if (!grouped[item.date]) grouped[item.date] = [];
            grouped[item.date].push(item);
        });

        // Render Groups
        Object.keys(grouped).sort().reverse().forEach(date => {
            const dateHeader = document.createElement('div');
            dateHeader.className = 'timeline-header';
            dateHeader.textContent = new Date(date).toLocaleDateString(undefined, {weekday: 'short', year: 'numeric', month: 'long', day: 'numeric'});
            content.appendChild(dateHeader);

            const grid = document.createElement('div');
            grid.className = 'grid';
            
            grouped[date].forEach(item => {
                const el = document.createElement('div');
                el.className = 'item';
                el.onclick = (e) => handleClick(e, item);
                
                const img = document.createElement('img');
                img.dataset.src = `/thumbnail/${item.id}`;
                img.loading = 'lazy'; // Native lazy loading
                
                // Observer for fade-in effect
                const observer = new IntersectionObserver(entries => {
                    entries.forEach(entry => {
                        if (entry.isIntersecting) {
                            img.src = img.dataset.src;
                            img.onload = () => img.classList.add('loaded');
                            observer.unobserve(el);
                        }
                    });
                });
                observer.observe(el);

                if (item.type === 'video') {
                    const badge = document.createElement('div');
                    badge.className = 'video-badge';
                    badge.textContent = 'VIDEO';
                    el.appendChild(badge);
                }

                const check = document.createElement('div');
                check.className = 'check';
                check.innerHTML = '✓';
                el.appendChild(check);

                el.appendChild(img);
                grid.appendChild(el);
            });
            content.appendChild(grid);
        });
    }

    // --- Interaction ---

    function handleClick(e, item) {
        if (selectedItems.size > 0 || e.ctrlKey || e.metaKey) {
            // Selection Mode
            toggleSelection(item.id, e.currentTarget);
        } else {
            // View Mode
            openViewer(item);
        }
    }

    function toggleSelection(id, el) {
        if (selectedItems.has(id)) {
            selectedItems.delete(id);
            el.classList.remove('selected');
        } else {
            selectedItems.add(id);
            el.classList.add('selected');
        }
        updateToolbar();
    }

    function updateToolbar() {
        const toolbar = document.getElementById('toolbar');
        const count = document.getElementById('selected-count');
        if (selectedItems.size > 0) {
            toolbar.classList.add('visible');
            count.textContent = selectedItems.size + " selected";
        } else {
            toolbar.classList.remove('visible');
        }
    }

    function clearSelection() {
        selectedItems.clear();
        document.querySelectorAll('.item.selected').forEach(el => el.classList.remove('selected'));
        updateToolbar();
    }

    // --- Actions ---

    async function moveToTrash() {
        if (!confirm("Move selected items to trash?")) return;
        const ids = Array.from(selectedItems);
        await fetch('/api/trash/add', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ids})
        });
        clearSelection();
        loadView(currentView);
    }

    async function addToAlbum() {
        const name = prompt("Enter album name (new or existing):");
        if (!name) return;
        const ids = Array.from(selectedItems);
        await fetch('/api/album/add', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ids, name})
        });
        alert("Added to album!");
        clearSelection();
    }

    // --- Viewer ---

    function openViewer(item) {
        const viewer = document.getElementById('viewer');
        const container = document.getElementById('viewer-container');
        viewer.classList.add('active');
        container.innerHTML = '';

        if (item.type === 'video') {
            const vid = document.createElement('video');
            vid.src = `/view/${item.id}`;
            vid.controls = true;
            vid.autoplay = true;
            container.appendChild(vid);
        } else {
            const img = document.createElement('img');
            img.src = `/view/${item.id}`;
            container.appendChild(img);
        }
    }

    function closeViewer() {
        document.getElementById('viewer').classList.remove('active');
        document.getElementById('viewer-container').innerHTML = '';
    }

    // Initial Load
    loadView('photos');

</script>
{% endif %}
</body>
</html>
"""

# ==========================================
# ROUTES
# ==========================================

@app.route('/', methods=['GET', 'POST'])
def index():
    return render_template_string(HTML_TEMPLATE, user=session.get('user'))

@app.route('/login', methods=['POST'])
def login():
    if request.form['username'] == USERNAME and request.form['password'] == PASSWORD:
        session['user'] = USERNAME
        return redirect('/')
    return render_template_string(HTML_TEMPLATE, user=None, error="Invalid credentials")

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/')

@app.route('/api/photos')
@login_required
def get_photos():
    conn = get_db()
    # Fetch non-trashed items, sorted by newest
    items = conn.execute("SELECT * FROM media WHERE trash = 0 ORDER BY timestamp DESC").fetchall()
    conn.close()
    return jsonify([dict(ix) for ix in items])

@app.route('/api/albums')
@login_required
def get_albums():
    # Return a flat list of items in albums for simplicity in this Lite version
    # In a full app, you'd return list of albums, then click to view contents
    # Here we simulate "Favorites" or logic. 
    # Let's just return all items that ARE in an album.
    conn = get_db()
    items = conn.execute("SELECT m.* FROM media m JOIN album_media am ON m.id = am.media_id WHERE m.trash = 0 ORDER BY m.timestamp DESC").fetchall()
    conn.close()
    return jsonify([dict(ix) for ix in items])

@app.route('/api/trash')
@login_required
def get_trash():
    conn = get_db()
    items = conn.execute("SELECT * FROM media WHERE trash = 1 ORDER BY timestamp DESC").fetchall()
    conn.close()
    return jsonify([dict(ix) for ix in items])

@app.route('/api/memories')
@login_required
def get_memories():
    # Simple "On this day" logic or random throwbacks
    conn = get_db()
    # Get random 20 items from more than 1 year ago
    cutoff = datetime.datetime.now().timestamp() - 31536000
    items = conn.execute("SELECT * FROM media WHERE trash = 0 AND timestamp < ? ORDER BY RANDOM() LIMIT 20", (cutoff,)).fetchall()
    conn.close()
    return jsonify([dict(ix) for ix in items])

@app.route('/thumbnail/<int:media_id>')
@login_required
def serve_thumbnail(media_id):
    conn = get_db()
    item = conn.execute("SELECT path FROM media WHERE id = ?", (media_id,)).fetchone()
    conn.close()
    if not item: return "Not found", 404
    
    thumb_path = generate_thumbnail(item['path'], media_id)
    if thumb_path:
        return send_file(thumb_path)
    return "Error", 500

@app.route('/view/<int:media_id>')
@login_required
def serve_full(media_id):
    conn = get_db()
    item = conn.execute("SELECT path FROM media WHERE id = ?", (media_id,)).fetchone()
    conn.close()
    if not item: return "Not found", 404
    return send_file(os.path.join(PHOTO_ROOT, item['path']))

@app.route('/api/trash/add', methods=['POST'])
@login_required
def trash_items():
    ids = request.json.get('ids', [])
    conn = get_db()
    for mid in ids:
        conn.execute("UPDATE media SET trash = 1 WHERE id = ?", (mid,))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/album/add', methods=['POST'])
@login_required
def add_to_album():
    data = request.json
    name = data.get('name')
    ids = data.get('ids', [])
    
    conn = get_db()
    cur = conn.cursor()
    # Check if album exists
    cur.execute("SELECT id FROM albums WHERE name = ?", (name,))
    row = cur.fetchone()
    if row:
        album_id = row[0]
    else:
        cur.execute("INSERT INTO albums (name) VALUES (?)", (name,))
        album_id = cur.lastrowid
        
    for mid in ids:
        try:
            cur.execute("INSERT INTO album_media (album_id, media_id) VALUES (?, ?)", (album_id, mid))
        except:
            pass # Already in album
            
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

# ==========================================
# MAIN ENTRY
# ==========================================

if __name__ == '__main__':
    init_db()
    
    # Start background scanner
    t = threading.Thread(target=scan_library)
    t.daemon = True
    t.start()
    
    print(f"PhotoVault started.")
    print(f"Place photos in: {os.path.abspath(PHOTO_ROOT)}")
    print(f"Access locally: http://127.0.0.1:{PORT}")
    print(f"Access remotely: http://<YOUR_COMPUTER_IP>:{PORT}")
    print(f"Login with: {USERNAME} / {PASSWORD}")
    
    app.run(host=HOST, port=PORT, threaded=True)