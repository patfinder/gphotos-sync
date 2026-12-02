#!/usr/bin/env bash
# Build gphotos_backup_v2 as a single Linux binary: dist/gphotos-backup-v2
# Uses its own virtualenv (.venv-build) so your Python setup isn't touched.
# The binary drives your installed Google Chrome, so no browser is bundled.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
[ -d .venv-build ] || "$PY" -m venv .venv-build
.venv-build/bin/pip install -q --upgrade pip
.venv-build/bin/pip install -q "playwright>=1.45" "pyinstaller>=6.0"
.venv-build/bin/pyinstaller --noconfirm --clean --onefile \
    --name gphotos-backup-v2 \
    --python-option "X utf8" --collect-all playwright \
    --exclude-module google --exclude-module google_auth_oauthlib \
    --exclude-module requests --exclude-module tkinter \
    gphotos_backup_v2.py
echo "Built: $(pwd)/dist/gphotos-backup-v2"
