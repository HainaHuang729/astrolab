# AstroLab reference for `macos_app/astro_app_entry.py`

[Function index](../../README.md) · [Source file](../../../../macos_app/astro_app_entry.py)

## `find_free_localhost_port`

```python
def find_free_localhost_port() -> int
```

Implementation excerpt

~~~python
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
    s.bind(("127.0.0.1", 0))
    return int(s.getsockname()[1])
~~~

[Source](../../../../macos_app/astro_app_entry.py#L47-L50)

## `write_minimal_fits_f32`

```python
def write_minimal_fits_f32(path: Path, data: np.ndarray) -> Path
```

Implementation excerpt

~~~python
f32 = np.ascontiguousarray(data, dtype=">f4")
cards: list[str] = [
    f"{'SIMPLE':<8}= {'T':>20} / Standard FITS",
    f"{'BITPIX':<8}= {-32:>20} / IEEE-754 32-bit floating point",
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L53-L78) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L68)

## `read_minimal_fits_f32`

```python
def read_minimal_fits_f32(path: Path) -> np.ndarray
```

Implementation excerpt

~~~python
raw = path.read_bytes()
pos = 0
meta: dict[str, int] = {}
while pos + 2880 <= len(raw):
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L81-L114)

## `auto_stf_stretch`

```python
def auto_stf_stretch(data: np.ndarray, target_bg: float = 0.22) -> np.ndarray
```

Implementation excerpt

~~~python
f = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
med = float(np.median(f[::2, ::2]))
mad = max(float(np.median(np.abs(f[::2, ::2] - med))) * 1.4826, 1e-4)
c0 = float(np.clip(med - 2.8 * mad, 0.0, max(med - 1e-4, 0.0)))
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L117-L126)

## `export_16bit_tiff`

```python
def export_16bit_tiff(path: Path, data_f32: np.ndarray) -> Path
```

Implementation excerpt

~~~python
clipped = np.clip(data_f32.astype(np.float32, copy=False), 0.0, 1.0)
u16 = np.round(clipped * 65535.0).astype(np.uint16)
u16_out = u16[..., ::-1] if (u16.ndim == 3 and u16.shape[2] == 3) else u16
if not cv2.imwrite(str(path), u16_out):
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L129-L135)

## `verify_camera_raw_decoder`

```python
def verify_camera_raw_decoder() -> None
```

> Exercise the installed LibRaw decoder with a small lossless Bayer DNG.

[Source](../../../../macos_app/astro_app_entry.py#L138-L162)

## `run_clean_env_standalone_smoke_test`

```python
def run_clean_env_standalone_smoke_test() -> dict[str, Any]
```

Implementation excerpt

~~~python
t0 = time.perf_counter()
from backend.engine.gpu_metal import detect_compute_backend, gpu_linear_dehaze
from backend.engine.v95_benchmarks import calibrate_raw_cfa_frame
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L165-L220) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L72)

## `run_server_only`

```python
def run_server_only(port: int) -> int
```

Implementation excerpt

~~~python
import uvicorn  # type: ignore
from backend.main import app as astrolab_app

uvicorn.run(astrolab_app, host="127.0.0.1", port=int(port), log_level="warning")
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L223-L228)

## `launch_desktop_app`

```python
def launch_desktop_app(open_files: list[str], port: int | None = None) -> int
```

Implementation excerpt

~~~python
import uvicorn  # type: ignore
from backend.main import app as astrolab_app

eff_port = int(port) if port else find_free_localhost_port()
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L231-L283)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

Implementation excerpt

~~~python
raw_argv = list(sys.argv[1:] if argv is None else argv)
# Strip Finder LaunchServices -psn_0_... or macOS system debug flags
clean_argv = [a for a in raw_argv if not a.startswith("-psn_")]
…
~~~

[Source](../../../../macos_app/astro_app_entry.py#L286-L306)
