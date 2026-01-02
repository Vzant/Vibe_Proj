# Tests — PhotoVault Lite

This folder contains unit and integration tests for the PhotoVault Lite demo.

Files:

- `test_smoke.py` — light smoke test that ensures the app can be imported and the
  index page renders. It uses a minimal fake-PIL shim so tests can run in
  environments where Pillow is not installed.

- `test_api.py` — higher level tests for API routes (login, scanning, thumbnail
  generation). These tests likewise mock PIL behaviour for speed and reliability.

- `test_integration.py` — true integration tests that require Pillow. These
  tests create a small real image and validate end-to-end behaviour (scan,
  thumbnail generate, serve endpoints). CI installs Pillow explicitly so
  integration tests run on GitHub Actions.

Quick run

```bash
# From the PhotoVault_Lite directory
pip install -r requirements.txt
pytest -q
```

Notes

- For CI and reproduction purposes we pin dependency versions in
  `requirements.txt`. If you run tests locally and want a curated environment
  install the pinned reqs into a virtualenv or conda environment.
