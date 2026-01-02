import os
import importlib

# Smoke test: import photovault_0__1 and check app responds to index route.
#
# The implementation imports Pillow (PIL) at module import time; to keep the
# test lightweight and avoid building Pillow, we inject a small fake PIL
# module before importing the app code so the import succeeds.


def test_app_index_returns_200(tmp_path, monkeypatch):
    import sys, types

    # Create minimal fake PIL modules used by the app to avoid requiring real Pillow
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
    # Use monkeypatch to ensure modules are restored after test
    monkeypatch.setitem(sys.modules, 'PIL', fake_pil)
    monkeypatch.setitem(sys.modules, 'PIL.Image', fake_img)

    exif_tags = types.ModuleType('PIL.ExifTags')
    exif_tags.TAGS = {274: 'Orientation', 36867: 'DateTimeOriginal'}
    monkeypatch.setitem(sys.modules, 'PIL.ExifTags', exif_tags)

    # Import the app module now that PIL is faked
    photovault_mod = importlib.import_module('photovault_0__1')

    # Call init_db to ensure DB creation does not throw
    photovault_mod.init_db()

    client = photovault_mod.app.test_client()
    resp = client.get('/')
    assert resp.status_code == 200
    assert b'PhotoVault' in resp.data
