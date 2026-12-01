# AstroLab reference for `scripts/release_check.py`

[Function index](../../README.md) · [Source file](../../../../scripts/release_check.py)

## `_run_playwright_or_dom_gate`

```python
def _run_playwright_or_dom_gate() -> dict[str, Any]
```

Implementation excerpt

~~~python
env = os.environ.copy()
env["PATH"] = f"/opt/homebrew/bin:/usr/local/bin:{env.get('PATH', '')}"
node_bin = shutil.which("node", path=env["PATH"])
…
~~~

[Source](../../../../scripts/release_check.py#L31-L117)

## `main`

```python
def main() -> int
```

Implementation excerpt

~~~python
parser = argparse.ArgumentParser(description="AstroLab v10.0 Release Gate")
parser.add_argument("--megapixels", type=int, default=42, choices=(42, 60), help="Memory redline resolution (42 or 60 MP)")
parser.add_argument("--skip-pytest", action="store_true", help="Skip pytest gate (when already run externally)")
args = parser.parse_args()
…
~~~

[Source](../../../../scripts/release_check.py#L120-L215)
