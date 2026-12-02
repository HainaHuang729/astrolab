#!/usr/bin/env python3
"""Render the native GitHub Wiki index with links back to the versioned reference."""
import argparse
import re
from pathlib import Path
from urllib.parse import urljoin


def render(index: str, repository: str) -> str:
    base = f"https://github.com/{repository}/blob/main/docs/reference/"
    return re.sub(r"(\]\()((?:modules/|\.\./)[^)\n]+)(\))",
                  lambda m: m[1] + urljoin(base, m[2]) + m[3], index)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repository")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    index = Path(__file__).resolve().parents[1] / "docs/reference/README.md"
    args.output.write_text(render(index.read_text(), args.repository))
