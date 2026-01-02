import os
import sqlite3
import threading
import datetime
import secrets
import base64
import io
import time
import logging
from flask import Flask, send_file, request, jsonify, render_template_string, redirect, session
from PIL import Image, ExifTags

# ==========================================
# CONFIGURATION
# ==========================================
VERSION = "v0.2.1"
USERNAME = "admin"
PASSWORD = "password123" 
NGROK_TOKEN = "" # Add token for public access

PHOTO_ROOT = "./my_photos" 
DATA_DIR = "./.photovault_data"
DB_PATH = os.path.join(DATA_DIR, "library_v2.db")
THUMB_DIR = os.path.join(DATA_DIR, "thumbnails")
FACES_DIR = os.path.join(DATA_DIR, "faces")
ENABLE_AI = True 

# Embedded Logo (AI/Brain/Lock Design) - Base64 Encoded PNG
LOGO_B64 = """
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
"""

# Try import AI
try:
    if not ENABLE_AI: raise ImportError
    import face_recognition
    import numpy as np
    AI_ON = True
except:
    AI_ON = False

try:
    from pyngrok import ngrok, conf
    if NGROK_TOKEN: conf.get_default().auth_token = NGROK_TOKEN
    TUNNEL_ON = True
except:
    TUNNEL_ON = False

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

for d in [PHOTO_ROOT, DATA_DIR, THUMB_DIR, FACES_DIR]:
    if not os.path.exists(d): os.makedirs(d)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS media (id INTEGER PRIMARY KEY, path TEXT UNIQUE, filename TEXT, timestamp INTEGER, date_str TEXT, type TEXT, trash INTEGER DEFAULT 0, phash TEXT);
        CREATE TABLE IF NOT EXISTS faces (id INTEGER PRIMARY KEY, media_id INTEGER, encoding BLOB, person_name TEXT DEFAULT 'Unknown', face_img_path TEXT);
    ''')
    conn.close()
    
    # GENERATE HOST ICON
    try:
        icon_path = "photovault_ai_icon.png"
        if not os.path.exists(icon_path):
            with open(icon_path, "wb") as f: f.write(base64.b64decode(LOGO_B64))
    except: pass

# --- Core Logic ---
def get_date_taken(path):
    try:
        image = Image.open(path)
        exif = image._getexif()
        if exif:
            for tag, value in exif.items():
                if ExifTags.TAGS.get(tag) == 'DateTimeOriginal':
                    return datetime.datetime.strptime(value, '%Y:%m:%d %H:%M:%S').timestamp()
    except: pass
    return os.path.getmtime(path)

def scanner_loop():
    while True:
        conn = get_db()
        for root, _, files in os.walk(PHOTO_ROOT):
            if DATA_DIR in root: continue
            for file in files:
                if file.lower().endswith(('.jpg', '.mp4')):
                    path = os.path.join(root, file)
                    rel = os.path.relpath(path, PHOTO_ROOT)
                    if not conn.execute("SELECT 1 FROM media WHERE path = ?", (rel,)).fetchone():
                        ts = get_date_taken(path)
                        d = datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                        conn.execute("INSERT INTO media (path, filename, timestamp, date_str, type) VALUES (?,?,?,?,?)",
                                     (rel, file, ts, d, 'video' if 'mp4' in file else 'image'))
                        conn.commit()
        conn.close()
        time.sleep(60)

def ai_loop():
    if not AI_ON: return
    while True:
        conn = get_db()
        item = conn.execute("SELECT * FROM media WHERE type='image' AND phash IS NULL LIMIT 1").fetchone()
        if not item:
            conn.close()
            time.sleep(5)
            continue
        
        try:
            full = os.path.join(PHOTO_ROOT, item['path'])
            img = face_recognition.load_image_file(full)
            locs = face_recognition.face_locations(img)
            encs = face_recognition.face_encodings(img, locs)
            
            # Simple Face Logic
            pil_img = Image.open(full)
            for i, (top, right, bottom, left) in enumerate(locs):
                face_name = f"{item['id']}_{i}.jpg"
                pil_img.crop((left, top, right, bottom)).save(os.path.join(FACES_DIR, face_name))
                blob = encs[i].dumps()
                conn.execute("INSERT INTO faces (media_id, encoding, face_img_path) VALUES (?,?,?)", 
                             (item['id'], blob, face_name))
            
            conn.execute("UPDATE media SET phash='processed' WHERE id=?", (item['id'],))
            conn.commit()
        except: pass
        conn.close()
        time.sleep(1)

# --- UI & Routes ---
HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>PhotoVault AI v0.2.1</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" type="image/png" href="/favicon.ico">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap" rel="stylesheet">
    <style>
        :root { --bg: #111; --surf: #222; --acc: #3b82f6; --text: #eee; }
        body { margin:0; font-family: 'Inter', sans-serif; background: var(--bg); color: var(--text); display: flex; height: 100vh; }
        
        nav { width: 260px; background: var(--surf); padding: 20px; display: flex; flex-direction: column; }
        .brand { display: flex; align-items: center; gap: 12px; margin-bottom: 40px; }
        .brand img { width: 48px; height: 48px; border-radius: 12px; box-shadow: 0 0 15px rgba(59,130,246,0.3); }
        .brand h2 { font-size: 20px; margin: 0; color: white; }
        .brand span { font-size: 12px; color: var(--acc); display: block; }
        
        button { background: transparent; border: none; color: #888; text-align: left; padding: 14px; font-size: 15px; cursor: pointer; border-radius: 8px; font-weight: 600; }
        button:hover, button.active { background: rgba(59,130,246,0.1); color: var(--acc); }
        
        main { flex: 1; overflow-y: auto; padding: 30px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 4px; }
        .item { aspect-ratio: 1; background: #333; position: relative; cursor: pointer; border-radius: 4px; overflow: hidden;}
        .item img { width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity 0.3s;}
        .item img.loaded { opacity: 1; }
        
        /* Mobile */
        @media(max-width: 600px) {
            body { flex-direction: column; }
            nav { width: 100%; height: auto; flex-direction: row; align-items: center; padding: 10px; overflow-x: auto; }
            .brand h2, .brand span { display: none; }
            button { padding: 10px; white-space: nowrap; }
        }
    </style>
</head>
<body>
{% if not user %}
<div style="flex:1; display:flex; align-items:center; justify-content:center; flex-direction:column">
    <img src="/favicon.ico" style="width:100px; margin-bottom:30px; border-radius:20px; box-shadow: 0 0 30px rgba(59,130,246,0.4);">
    <form method="post" action="/login" style="background:var(--surf); padding:40px; border-radius:12px; text-align:center">
        <h2 style="margin-top:0">Welcome Back</h2>
        <input name="u" placeholder="Username" style="width:100%; padding:12px; margin:10px 0; background:#333; border:none; color:white; border-radius:6px;">
        <input type="password" name="p" placeholder="Password" style="width:100%; padding:12px; margin:10px 0; background:#333; border:none; color:white; border-radius:6px;">
        <button style="width:100%; background:var(--acc); color:white; margin-top:10px">Sign In</button>
    </form>
</div>
{% else %}
<nav>
    <div class="brand">
        <img src="/favicon.ico">
        <div>
            <h2>PhotoVault</h2>
            <span>PRO {{ version }}</span>
        </div>
    </div>
    <button onclick="load('photos')" class="active">Photos</button>
    <button onclick="load('people')">People (AI)</button>
    <button onclick="window.location='/logout'">Logout</button>
</nav>
<main id="content"></main>

<script>
    async function load(view) {
        document.getElementById('content').innerHTML = '<div style="text-align:center; color:#555">Loading secure data...</div>';
        const res = await fetch('/api/'+view);
        const data = await res.json();
        
        const c = document.getElementById('content');
        c.innerHTML = '';
        
        if(view === 'people') {
            c.innerHTML = '<div class="grid">' + data.map(p => `
                <div style="text-align:center">
                    <img src="/face_thumb/${p.face_img_path}" style="width:100px; height:100px; border-radius:50%; object-fit:cover; border:2px solid #555">
                    <div style="margin-top:5px; font-size:13px">${p.person_name}</div>
                </div>
            `).join('') + '</div>';
            return;
        }

        const groups = {};
        data.forEach(i => { if(!groups[i.date_str]) groups[i.date_str]=[]; groups[i.date_str].push(i); });
        
        Object.keys(groups).sort().reverse().forEach(d => {
            c.innerHTML += `<div style="margin:20px 0 10px; color:#888; font-size:13px">${d}</div><div class="grid">` + 
            groups[d].map(i => {
                return `<div class="item" onclick="window.open('/view/${i.id}')"><img data-src="/thumb/${i.id}"></div>`
            }).join('') + `</div>`;
        });
        
        document.querySelectorAll('img[data-src]').forEach(img => {
            const obs = new IntersectionObserver(e => { if(e[0].isIntersecting) { img.src=img.dataset.src; img.onload=()=>img.classList.add('loaded'); obs.disconnect(); }});
            obs.observe(img);
        });
    }
    load('photos');
</script>
{% endif %}
</body>
</html>
"""

@app.route('/favicon.ico')
def favicon():
    return send_file(io.BytesIO(base64.b64decode(LOGO_B64)), mimetype='image/png')

@app.route('/', methods=['GET', 'POST'])
def index():
    return render_template_string(HTML, user=session.get('user'), version=VERSION)

@app.route('/login', methods=['POST'])
def login():
    if request.form['u'] == USERNAME and request.form['p'] == PASSWORD:
        session['user'] = USERNAME
    return redirect('/')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/api/photos')
def api_photos():
    if not session.get('user'): return jsonify([])
    return jsonify([dict(r) for r in get_db().execute("SELECT * FROM media WHERE trash=0 ORDER BY timestamp DESC").fetchall()])

@app.route('/api/people')
def api_people():
    if not session.get('user'): return jsonify([])
    return jsonify([dict(r) for r in get_db().execute("SELECT person_name, face_img_path FROM faces GROUP BY person_name").fetchall()])

@app.route('/thumb/<int:mid>')
def serve_thumb(mid):
    if not session.get('user'): return "403", 403
    p = os.path.join(THUMB_DIR, f"{mid}.jpg")
    if not os.path.exists(p):
        path = get_db().execute("SELECT path FROM media WHERE id=?",(mid,)).fetchone()['path']
        try:
            im = Image.open(os.path.join(PHOTO_ROOT, path))
            im.thumbnail((300,300)); im.convert('RGB').save(p)
        except: return "Err", 500
    return send_file(p)

@app.route('/face_thumb/<path:fn>')
def face_thumb(fn):
    if not session.get('user'): return "403", 403
    return send_file(os.path.join(FACES_DIR, fn))

@app.route('/view/<int:mid>')
def serve_full(mid):
    if not session.get('user'): return "403", 403
    return send_file(os.path.join(PHOTO_ROOT, get_db().execute("SELECT path FROM media WHERE id=?",(mid,)).fetchone()['path']))

if __name__ == '__main__':
    init_db()
    threading.Thread(target=scanner_loop, daemon=True).start()
    threading.Thread(target=ai_loop, daemon=True).start()
    
    if TUNNEL_ON:
        try: print(f"🌍 Public URL: {ngrok.connect(5000).public_url}")
        except: pass
        
    print(f"PhotoVault {VERSION} running...")
    app.run(host='0.0.0.0', port=5000)