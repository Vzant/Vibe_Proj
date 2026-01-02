import importlib
import os
from io import BytesIO

import pytest


# Integration tests that actually use Pillow and the real thumbnail generator.
# These require Pillow to be installed in the environment.

def test_generate_and_serve_thumbnail(tmp_path, monkeypatch):
    try:
        from PIL import Image
    except Exception:
        pytest.skip('Pillow not installed; skip real thumbnail integration test')

    # import the app after confirming Pillow is present to avoid import-time errors
    photovault = importlib.import_module('photovault_0__1')

    # configure isolated paths
    tmp_data = tmp_path / 'data'
    tmp_photos = tmp_path / 'my_photos'
    tmp_data.mkdir()
    tmp_photos.mkdir()

    monkeypatch.setattr(photovault, 'DATA_DIR', str(tmp_data))
    monkeypatch.setattr(photovault, 'PHOTO_ROOT', str(tmp_photos))
    monkeypatch.setattr(photovault, 'DB_PATH', os.path.join(str(tmp_data), 'library.db'))
    monkeypatch.setattr(photovault, 'THUMB_DIR', os.path.join(str(tmp_data), 'thumbnails'))

    os.makedirs(photovault.THUMB_DIR, exist_ok=True)
    photovault.init_db()

    # create a real image using Pillow
    img_path = tmp_photos / 'real_test.jpg'
    img = Image.new('RGB', (800, 600), color=(123, 45, 67))
    img.save(img_path)

    # scan and find the image in DB
    photovault.scan_library()
    conn = photovault.get_db()
    row = conn.execute('SELECT * FROM media WHERE filename = ?', ('real_test.jpg',)).fetchone()
    conn.close()
    assert row is not None

    media_id = row['id']

    # thumbnail should be created by generate_thumbnail
    thumb_path = photovault.generate_thumbnail(row['path'], media_id)
    assert thumb_path is not None
    assert os.path.exists(thumb_path)

    # test serving endpoints through Flask test client
    client = photovault.app.test_client()

    # need to login first
    resp = client.post('/login', data={'username': photovault.USERNAME, 'password': photovault.PASSWORD}, follow_redirects=True)
    assert resp.status_code == 200

    resp = client.get(f'/thumbnail/{media_id}')
    assert resp.status_code == 200
    assert 'image' in resp.content_type

    resp = client.get(f'/view/{media_id}')
    assert resp.status_code == 200
    # could be image/jpeg
    assert 'image' in resp.content_type or 'video' in resp.content_type
