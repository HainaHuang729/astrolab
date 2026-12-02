# AstroLab reference for `scripts/build_macos_app.py`

[Function index](../../README.md) · [Source file](../../../../scripts/build_macos_app.py)

## `main`

```python
def main() -> int
```

Implementation excerpt

~~~python
parser = argparse.ArgumentParser(description="Build AstroLab.app macOS bundle")
parser.add_argument("-o", "--output-dir", default=str(ROOT / "dist"), help="Output directory for .app bundle")
parser.add_argument("--name", default="AstroLab", help="Application name")
parser.add_argument("--port", type=int, default=8766, help="Local studio backend port")
…
~~~

[Source](../../../../scripts/build_macos_app.py#L17-L25)
