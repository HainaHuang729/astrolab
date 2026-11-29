"""macOS native Finder file/folder pickers and standalone .app desktop bundle builder for AstroLab v7.0."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]


def pick_local_path_macos(
    mode: str = "file",
    prompt: str = "选择天文图像文件",
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, Any]:
    """Open native macOS Finder file or folder selection dialog via osascript."""
    m = (mode or "file").strip().lower()
    if m not in ("file", "folder"):
        raise ValueError(f"不支持的选择模式: {mode}")

    if runner is None and platform.system() != "Darwin":
        return {"supported": False, "cancelled": False, "path": None, "mode": m}

    safe_prompt = prompt.replace('"', '\\"')
    if m == "folder":
        script = f'POSIX path of (choose folder with prompt "{safe_prompt}")'
    else:
        script = (
            f'POSIX path of (choose file with prompt "{safe_prompt}" '
            'of type {"public.item", "fits", "fit", "xisf", "tiff", "png"})'
        )

    exec_fn = runner or subprocess.run
    try:
        res = exec_fn(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except Exception as exc:
        return {"supported": True, "cancelled": True, "path": None, "mode": m, "error": str(exc)}

    if res.returncode != 0:
        return {"supported": True, "cancelled": True, "path": None, "mode": m}

    picked = (res.stdout or "").strip()
    if m == "folder" and len(picked) > 1:
        picked = picked.rstrip("/")
    return {"supported": True, "cancelled": not bool(picked), "path": picked or None, "mode": m}


def _render_app_icon_png(dest: Path, size: int = 512) -> None:
    """Render an observatory dark-gold aperture vector icon PNG."""
    img = Image.new("RGBA", (size, size), (14, 17, 24, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    cx = cy = size // 2
    r_outer = int(size * 0.42)
    r_inner = int(size * 0.25)
    r_core = int(size * 0.08)

    # Outer brass ring
    draw.ellipse(
        (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer),
        fill=(22, 27, 38, 255),
        outline=(232, 180, 76, 255),
        width=max(6, size // 36),
    )
    # Inner cyan optics ring
    draw.ellipse(
        (cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner),
        outline=(86, 188, 224, 220),
        width=max(4, size // 64),
    )
    # Crosshair & central star
    arm = int(size * 0.34)
    draw.line([(cx - arm, cy), (cx + arm, cy)], fill=(86, 188, 224, 150), width=max(2, size // 128))
    draw.line([(cx, cy - arm), (cx, cy + arm)], fill=(86, 188, 224, 150), width=max(2, size // 128))
    draw.ellipse(
        (cx - r_core, cy - r_core, cx + r_core, cy + r_core),
        fill=(248, 212, 130, 255),
    )
    img.save(dest, format="PNG")


def build_macos_app(
    output_dir: str | Path | None = None,
    app_name: str = "AstroLab",
    port: int = 8766,
) -> dict[str, Any]:
    """Generate a double-clickable macOS AstroLab.app desktop bundle supporting FITS/XISF drag-and-drop."""
    safe_name = "".join(ch for ch in (app_name or "AstroLab") if ch.isalnum() or ch in ("_", "-", " ")).strip() or "AstroLab"
    out_base = Path(output_dir).expanduser().resolve() if output_dir else (REPO_ROOT / "dist")
    app_dir = out_base / f"{safe_name}.app"
    contents = app_dir / "Contents"
    macos_dir = contents / "MacOS"
    res_dir = contents / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    icon_png = res_dir / f"{safe_name}.png"
    _render_app_icon_png(icon_png, size=512)

    icon_file_entry = f"{safe_name}.png"
    if platform.system() == "Darwin" and shutil.which("iconutil") and shutil.which("sips"):
        iconset_dir = res_dir / f"{safe_name}.iconset"
        try:
            iconset_dir.mkdir(exist_ok=True)
            base_im = Image.open(icon_png)
            for px in (16, 32, 64, 128, 256, 512):
                base_im.resize((px, px), Image.Resampling.LANCZOS).save(iconset_dir / f"icon_{px}x{px}.png")
                if px <= 256:
                    base_im.resize((px * 2, px * 2), Image.Resampling.LANCZOS).save(iconset_dir / f"icon_{px}x{px}@2x.png")
            icns_path = res_dir / f"{safe_name}.icns"
            r = subprocess.run(["iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)], capture_output=True)
            if r.returncode == 0 and icns_path.exists():
                icon_file_entry = f"{safe_name}.icns"
        except Exception:
            pass
        finally:
            shutil.rmtree(iconset_dir, ignore_errors=True)

    plist_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>{escape(safe_name)}</string>
  <key>CFBundleIconFile</key>
  <string>{escape(icon_file_entry)}</string>
  <key>CFBundleIdentifier</key>
  <string>com.astrolab.studio</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>{escape(safe_name)}</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>7.0.0</string>
  <key>CFBundleVersion</key>
  <string>7.0.0</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>CFBundleDocumentTypes</key>
  <array>
    <dict>
      <key>CFBundleTypeName</key>
      <string>Astrophotography FITS / XISF / Project</string>
      <key>CFBundleTypeRole</key>
      <string>Editor</string>
      <key>CFBundleTypeExtensions</key>
      <array>
        <string>fits</string>
        <string>fit</string>
        <string>fts</string>
        <string>xisf</string>
        <string>astrolab</string>
      </array>
    </dict>
  </array>
</dict>
</plist>
"""
    plist_path = contents / "Info.plist"
    plist_path.write_text(plist_xml, encoding="utf-8")

    repo_str = str(REPO_ROOT).replace('"', '\\"')
    launcher_sh = f"""#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="{repo_str}"
PORT="{int(port)}"
URL="http://127.0.0.1:$PORT"

if ! curl -sf "$URL/api/health" >/dev/null 2>&1; then
  mkdir -p "$HOME/.astrolab"
  cd "$ROOT_DIR"
  nohup "$ROOT_DIR/.venv/bin/uvicorn" backend.main:app --host 127.0.0.1 --port "$PORT" >"$HOME/.astrolab/server.log" 2>&1 &
  for _ in $(seq 1 30); do
    if curl -sf "$URL/api/health" >/dev/null 2>&1; then
      break
    fi
    sleep 0.5
  done
fi

for f in "$@"; do
  if [ -f "$f" ]; then
    "$ROOT_DIR/.venv/bin/python" -c 'import json,sys,urllib.request; req=urllib.request.Request(sys.argv[1], data=json.dumps({{"path": sys.argv[2]}}).encode(), headers={{"Content-Type": "application/json"}}); urllib.request.urlopen(req, timeout=10)' "$URL/api/documents/open-local" "$f" || true
  fi
done

open "$URL"
"""
    exec_path = macos_dir / safe_name
    exec_path.write_text(launcher_sh, encoding="utf-8")
    os.chmod(exec_path, 0o755)

    return {
        "app_name": f"{safe_name}.app",
        "app_path": str(app_dir),
        "plist_path": str(plist_path),
        "executable_path": str(exec_path),
        "icon_path": str(res_dir / icon_file_entry),
        "port": int(port),
    }
