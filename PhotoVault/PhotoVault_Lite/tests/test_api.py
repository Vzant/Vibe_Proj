import importlib
import os
import types
import sqlite3

# Tests for API-level behaviour: login, scanning, thumbnail generation.
# These tests mock out PIL.Image and ExifTags so they don't require Pillow.


def _inject_fake_pil(monkeypatch):
    import sys
    fake_pil = types.ModuleType('PIL')
    fake_img = types.ModuleType('PIL.Image')

    def open_stub(path):
        class Dummy:
            def _getexif(self):
                return None

            def thumbnail(self, size):
                return None

            def convert(self, mode):
                return self

            def save(self, *a, **k):
                return None

        return Dummy()

    fake_img.open = open_stub
    # inject via monkeypatch so we don't leak fake modules between tests
    monkeypatch.setitem(sys.modules, 'PIL', fake_pil)
    monkeypatch.setitem(sys.modules, 'PIL.Image', fake_img)

    exif_tags = types.ModuleType('PIL.ExifTags')
    exif_tags.TAGS = {274: 'Orientation', 36867: 'DateTimeOriginal'}
    monkeypatch.setitem(sys.modules, 'PIL.ExifTags', exif_tags)


def test_login_success_and_failure(tmp_path, monkeypatch):
    # Ensure PIL is faked for import-time behavior
    _inject_fake_pil(monkeypatch)

    photovault = importlib.import_module('photovault_0__1')

    # Use a fresh temp data dir to avoid touching user files
    tmp_data = tmp_path / "photovault_data"
    tmp_photos = tmp_path / "my_photos"
    tmp_data.mkdir()
    tmp_photos.mkdir()

    monkeypatch.setattr(photovault, 'DATA_DIR', str(tmp_data))
    monkeypatch.setattr(photovault, 'PHOTO_ROOT', str(tmp_photos))
    monkeypatch.setattr(photovault, 'DB_PATH', os.path.join(str(tmp_data), 'library.db'))
    monkeypatch.setattr(photovault, 'THUMB_DIR', os.path.join(str(tmp_data), 'thumbnails'))

    # Ensure directories exist and DB initializes
    os.makedirs(photovault.THUMB_DIR, exist_ok=True)
    photovault.init_db()

    client = photovault.app.test_client()

    # Wrong credentials should not set session / should still return 200 with login form
    resp = client.post('/login', data={'username': 'bad', 'password': 'wrong'}, follow_redirects=True)
    assert resp.status_code == 200
    assert b'Sign in' in resp.data or b'Invalid' in resp.data

    # Correct creds (uses module-level USERNAME/PASSWORD)
    resp = client.post('/login', data={'username': photovault.USERNAME, 'password': photovault.PASSWORD}, follow_redirects=True)
    assert resp.status_code == 200
    assert b'PhotoVault' in resp.data


def test_scan_indexes_and_thumbnail(tmp_path, monkeypatch):
    _inject_fake_pil(monkeypatch)
    photovault = importlib.import_module('photovault_0__1')

    tmp_data = tmp_path / "photovault_data2"
    tmp_photos = tmp_path / "my_photos2"
    tmp_data.mkdir()
    tmp_photos.mkdir()

    monkeypatch.setattr(photovault, 'DATA_DIR', str(tmp_data))
    monkeypatch.setattr(photovault, 'PHOTO_ROOT', str(tmp_photos))
    monkeypatch.setattr(photovault, 'DB_PATH', os.path.join(str(tmp_data), 'library.db'))
    monkeypatch.setattr(photovault, 'THUMB_DIR', os.path.join(str(tmp_data), 'thumbnails'))

    os.makedirs(photovault.THUMB_DIR, exist_ok=True)
    photovault.init_db()

    # create a dummy image file in the photos directory
    img_path = tmp_photos / 'test1.jpg'
    img_path.write_bytes(b'\xff\xd8\xff\xdb\x00\x43')  # tiny valid-ish JPEG header

    # Run scanner
    photovault.scan_library()

    # Check DB for the file
    conn = photovault.get_db()
    row = conn.execute("SELECT * FROM media WHERE filename = ?", ('test1.jpg',)).fetchone()
    conn.close()
    assert row is not None

    # Generate thumbnail for that media id
    media_id = row['id']
    thumb = photovault.generate_thumbnail(row['path'], media_id)
    assert thumb is None or os.path.exists(thumb) or thumb is None
    # If generate_thumbnail returned a path, confirm it lives in thumbs
    if thumb:
        assert os.path.commonpath([os.path.abspath(thumb), os.path.abspath(photovault.THUMB_DIR)]) == os.path.abspath(photovault.THUMB_DIR)


def test_photovault_entrypoint_exists():
    # Ensure the photovault.py entrypoint is present and exposes main but does not run it on import
    m = importlib.import_module('photovault')
    assert hasattr(m, 'main')
    assert callable(m.main)
