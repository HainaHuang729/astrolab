# AstroLab reference for `scripts/realworld_stress_test.py`

[Function index](../../README.md) · [Source file](../../../../scripts/realworld_stress_test.py)

## `_download`

```python
def _download(url: str, dst: Path, timeout: int = 30) -> bool
```

Implementation excerpt

~~~python
if dst.exists() and dst.stat().st_size > 10_000:
    return True
dst.parent.mkdir(parents=True, exist_ok=True)
req = urllib.request.Request(url, headers={"User-Agent": "astrolab-realworld-qa/1.0"})
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L41-L55)

## `_pick_pixls_samples`

```python
def _pick_pixls_samples() -> list[tuple[str, str]]
```

> Query PIXLS.US repository index and pick one compact sample per major camera brand.

[Source](../../../../scripts/realworld_stress_test.py#L58-L103)

## `_assert_clean_array`

```python
def _assert_clean_array(arr: np.ndarray, tag: str) -> None
```

Implementation excerpt

~~~python
if not np.isfinite(arr).all():
    raise AssertionError(f"{tag}: contains NaN or Inf")
if arr.dtype != np.float32:
    raise AssertionError(f"{tag}: expected float32, got {arr.dtype}")
~~~

[Source](../../../../scripts/realworld_stress_test.py#L106-L110)

## `test_raw_file`

```python
def test_raw_file(path: Path) -> dict
```

Implementation excerpt

~~~python
raw_bytes = path.read_bytes()
t0 = time.perf_counter()

# 1. Test all 3 RAW decode modes
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L113-L144)

## `test_deepsky_fits`

```python
def test_deepsky_fits(path: Path) -> dict
```

Implementation excerpt

~~~python
t0 = time.perf_counter()
arr, hdr = load_image_bytes(path.name, path.read_bytes())
_assert_clean_array(arr, path.name)
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L147-L185)

## `test_planetary_video`

```python
def test_planetary_video(path: Path, expected_ser_depth: int | None = None) -> dict
```

Implementation excerpt

~~~python
from fastapi.testclient import TestClient

from backend.main import app
from backend.state import workspace
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L188-L242)

## `test_starscape_dual_stack`

```python
def test_starscape_dual_stack(sky_fits_path: Path) -> dict
```

Implementation excerpt

~~~python
import cv2

t0 = time.perf_counter()
sky_src, _ = load_image_bytes(sky_fits_path.name, sky_fits_path.read_bytes())
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L245-L292)

## `main`

```python
def main() -> int
```

Implementation excerpt

~~~python
CACHE_DIR.mkdir(parents=True, exist_ok=True)
results_raw = []
results_fits = []
results_planetary = []
…
~~~

[Source](../../../../scripts/realworld_stress_test.py#L295-L378)
