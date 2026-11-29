#!/usr/bin/env python3
"""Build double-clickable AstroLab.app macOS desktop bundle."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.engine.macos_native import build_macos_app  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Build AstroLab.app macOS bundle")
    parser.add_argument("-o", "--output-dir", default=str(ROOT / "dist"), help="Output directory for .app bundle")
    parser.add_argument("--name", default="AstroLab", help="Application name")
    parser.add_argument("--port", type=int, default=8766, help="Local studio backend port")
    args = parser.parse_args()
    info = build_macos_app(output_dir=args.output_dir, app_name=args.name, port=args.port)
    print(f"Built {info['app_path']} (plist={info['plist_path']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
