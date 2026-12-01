#!/usr/bin/env bash
# Zero-Dependency Native Apple Silicon (.app + .dmg) Builder for AstroLab v11.5
# Compiles a genuine arm64 Cocoa + WKWebView Mach-O executable and verifies strict macOS codesign.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist"
APP_NAME="AstroLab.app"
APP_BUNDLE="${DIST_DIR}/${APP_NAME}"
DMG_PATH="${DIST_DIR}/AstroLab-11.5.0-AppleSilicon.dmg"
PY_BIN="${ASTROLAB_BUNDLE_PYTHON:-${REPO_ROOT}/.venv/bin/python}"
SIGN_ID="${CODESIGN_IDENTITY:--}"

echo "[1/6] Preparing ${APP_BUNDLE} bundle & Retina .icns icon..."
rm -rf "${APP_BUNDLE}" "${DMG_PATH}" "${DIST_DIR}/AstroLab-11.5.0-AppleSilicon.zip" "${DIST_DIR}/AstroLab-11.5.0-AppleSilicon.app.zip" "${DIST_DIR}/AstroLab-10.0.0-AppleSilicon.dmg" "${DIST_DIR}/AstroLab-10.0.0-AppleSilicon.zip"
mkdir -p "${APP_BUNDLE}/Contents/MacOS"
mkdir -p "${APP_BUNDLE}/Contents/Resources/app"

cp "${REPO_ROOT}/macos_app/Info.plist" "${APP_BUNDLE}/Contents/Info.plist"
printf "APPL????" > "${APP_BUNDLE}/Contents/PkgInfo"

"${PY_BIN}" - << PY_ICON
from pathlib import Path
from PIL import Image
from backend.engine.macos_native import _render_app_icon_png

res_dir = Path("${APP_BUNDLE}/Contents/Resources")
png_1024 = res_dir / "AstroLab.png"
_render_app_icon_png(png_1024, size=1024)
Image.open(png_1024).save(res_dir / "AstroLab.icns", format="ICNS")
png_1024.unlink(missing_ok=True)
PY_ICON

echo "[2/6] Compiling native Apple Silicon (arm64) Cocoa + WKWebView Mach-O launcher..."
SDK_FLAGS=()
for CAND_SDK in \
  "/Library/Developer/CommandLineTools/SDKs/MacOSX15.4.sdk" \
  "/Library/Developer/CommandLineTools/SDKs/MacOSX15.sdk" \
  "/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk" \
  "/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk"; do
  if [ -d "${CAND_SDK}" ]; then
    SDK_FLAGS=(-isysroot "${CAND_SDK}")
    break
  fi
done

/usr/bin/clang -arch arm64 -O2 -fobjc-arc "${SDK_FLAGS[@]}" \
  -mmacosx-version-min=13.0 \
  -framework Cocoa -framework WebKit \
  "${REPO_ROOT}/macos_app/AstroLabLauncher.m" \
  -o "${APP_BUNDLE}/Contents/MacOS/AstroLab"
chmod 755 "${APP_BUNDLE}/Contents/MacOS/AstroLab"

echo "[3/6] Copying AstroLab backend, frontend & QuickLook resources..."
"${PY_BIN}" - << PY_COPY
import shutil
from pathlib import Path

repo = Path("${REPO_ROOT}")
dst_app = Path("${APP_BUNDLE}/Contents/Resources/app")
ignore_fn = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store")

for sub in ("backend", "frontend", "macos_app", "scripts", "ROADMAP.md", "README.md"):
    src = repo / sub
    if not src.exists():
        continue
    dst = dst_app / sub
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore_fn)
    else:
        shutil.copy2(src, dst)
PY_COPY

echo "[4/6] Embedding Python 3.12 site-packages & runtime into Contents/Resources/python_runtime..."
echo "${PY_BIN}" > "${APP_BUNDLE}/Contents/Resources/venv_python_path.txt"
"${PY_BIN}" - << PY_EMBED
import os
import shutil
import site
import sys
from pathlib import Path

rt_dir = Path("${APP_BUNDLE}/Contents/Resources/python_runtime")
py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
base_prefix = Path(sys.base_prefix)
# Keep package submodules (such as astropy.tests.runner & numpy.testing) intact!
ignore_sp = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store")

# Copy base/system site-packages FIRST and .venv site-packages LAST so newer .venv wheels always take precedence!
sp_dst = rt_dir / "lib" / py_ver / "site-packages"
sp_dst.mkdir(parents=True, exist_ok=True)
for sp in reversed(site.getsitepackages()):
    sp_p = Path(sp)
    if sp_p.is_dir():
        shutil.copytree(sp_p, sp_dst, symlinks=False, dirs_exist_ok=True, ignore=ignore_sp)

# Embed base CPython binary + dylibs + stdlib
if os.access(base_prefix / "lib" / py_ver, os.R_OK):
    (rt_dir / "bin").mkdir(parents=True, exist_ok=True)
    real_py = base_prefix / "bin" / py_ver
    if not real_py.exists():
        real_py = Path(sys.executable).resolve()
    shutil.copy2(real_py, rt_dir / "bin" / "python3")
    os.chmod(rt_dir / "bin" / "python3", 0o755)

    for dylib in (base_prefix / "lib").glob("*.dylib"):
        target = dylib.resolve() if dylib.is_symlink() else dylib
        if target.exists():
            shutil.copy2(target, rt_dir / "lib" / dylib.name)

    shutil.copytree(
        base_prefix / "lib" / py_ver,
        rt_dir / "lib" / py_ver,
        symlinks=False,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "*.pyo", ".DS_Store",
            "site-packages", "idlelib", "tkinter", "turtledemo", "config-*"
        ),
    )
PY_EMBED

echo "[5/6] Signing Mach-O binaries & bundle (strict Apple Silicon codesign + server boot verification)..."
find "${APP_BUNDLE}/Contents/Resources" -type d -name "__pycache__" -prune -exec rm -rf {} +
xattr -cr "${APP_BUNDLE}" 2>/dev/null || true

"${PY_BIN}" - << PY_SIGN
import os
import subprocess
from pathlib import Path

bundle = Path("${APP_BUNDLE}")
sign_id = "${SIGN_ID}"

for root, _dirs, files in os.walk(bundle / "Contents" / "Resources"):
    for fn in files:
        p = Path(root) / fn
        if p.is_symlink():
            continue
        if fn.endswith((".so", ".dylib")) or fn == "python3":
            subprocess.run(["/usr/bin/codesign", "--force", "--sign", sign_id, str(p)], check=True, capture_output=True)
PY_SIGN

/usr/bin/codesign --force --sign "${SIGN_ID}" "${APP_BUNDLE}/Contents/MacOS/AstroLab"
/usr/bin/codesign --force --sign "${SIGN_ID}" "${APP_BUNDLE}"

CLEAN_HOME="$(mktemp -d /tmp/astrolab_home.XXXXXX)"
# 1. Verify native Mach-O launcher cold boot & 16-bit TIFF workflow
env -i HOME="${CLEAN_HOME}" TMPDIR="/tmp" NUMBA_CACHE_DIR="/tmp/astrolab_numba_cache" ASTROLAB_SWAP_DIR="/tmp/astrolab_swap" PATH="/usr/bin:/bin" "${APP_BUNDLE}/Contents/MacOS/AstroLab" --clean-smoke-test

# 2. Verify full FastAPI + Uvicorn + Astropy + RawPy + WebGL2 server stack inside embedded python_runtime!
(
  cd /tmp && env -i \
    HOME="${CLEAN_HOME}" \
    TMPDIR="/tmp" \
    NUMBA_CACHE_DIR="/tmp/astrolab_numba_cache" \
    ASTROLAB_USER_DATA_DIR="${CLEAN_HOME}/AppSupport" \
    ASTROLAB_SWAP_DIR="/tmp/astrolab_swap" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONNOUSERSITE=1 \
    PYTHONHOME="${APP_BUNDLE}/Contents/Resources/python_runtime" \
    PYTHONPATH="${APP_BUNDLE}/Contents/Resources/app:${APP_BUNDLE}/Contents/Resources/python_runtime/lib/python3.12/site-packages" \
    "${APP_BUNDLE}/Contents/Resources/python_runtime/bin/python3" -c '
import uvicorn
from fastapi.testclient import TestClient
from backend.main import app
from macos_app.astro_app_entry import verify_camera_raw_decoder
verify_camera_raw_decoder()
c = TestClient(app)
r_health = c.get("/api/health")
assert r_health.status_code == 200 and r_health.json()["version"] == "11.5.0"
r_index = c.get("/")
assert r_index.status_code == 200
r_demo = c.post("/api/documents/demo")
assert r_demo.status_code == 200
print("EMBEDDED_SERVER_FULL_E2E_OK:", r_health.json())
'
)
rm -rf "${CLEAN_HOME}"

# 3. Verify bundle seal remains 100% intact EVEN AFTER running both tests!
/usr/bin/codesign --verify --strict -vvv "${APP_BUNDLE}"

echo "[6/6] Building compressed ${DMG_PATH} installer image..."
STAGE_DMG="$(mktemp -d /tmp/astrolab_dmg.XXXXXX)"
ditto "${APP_BUNDLE}" "${STAGE_DMG}/${APP_NAME}"
ln -s /Applications "${STAGE_DMG}/Applications"
if hdiutil create -volname "AstroLab 11.5" -srcfolder "${STAGE_DMG}" -ov -format UDZO "${DMG_PATH}" >/dev/null 2>&1; then
  xattr -cr "${DMG_PATH}" 2>/dev/null || true
  echo "Built signed standalone ${APP_BUNDLE} and ${DMG_PATH}"
else
  (cd "${STAGE_DMG}" && ditto -c -k --sequesterRsrc --keepParent "${APP_NAME}" "${DIST_DIR}/AstroLab-11.5.0-AppleSilicon.zip")
  echo "Built signed standalone ${APP_BUNDLE} and ${DIST_DIR}/AstroLab-11.5.0-AppleSilicon.zip"
fi
rm -rf "${STAGE_DMG}"
