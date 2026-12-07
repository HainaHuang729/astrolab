# AstroLab reference for `macos_app/astro_app_entry.py`

[Function index](../../README.md) · [Source file](../../../../macos_app/astro_app_entry.py)

## `find_free_localhost_port`

```python
def find_free_localhost_port() -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L47-L50)

## `write_minimal_fits_f32`

```python
def write_minimal_fits_f32(path: Path, data: np.ndarray) -> Path
```

[Source](../../../../macos_app/astro_app_entry.py#L53-L78) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L70)

## `read_minimal_fits_f32`

```python
def read_minimal_fits_f32(path: Path) -> np.ndarray
```

[Source](../../../../macos_app/astro_app_entry.py#L81-L114)

## `auto_stf_stretch`

```python
def auto_stf_stretch(data: np.ndarray, target_bg: float = 0.22) -> np.ndarray
```

[Source](../../../../macos_app/astro_app_entry.py#L117-L126)

## `export_16bit_tiff`

```python
def export_16bit_tiff(path: Path, data_f32: np.ndarray) -> Path
```

[Source](../../../../macos_app/astro_app_entry.py#L129-L135)

## `verify_camera_raw_decoder`

```python
def verify_camera_raw_decoder() -> None
```

> Exercise the installed LibRaw decoder with a small lossless Bayer DNG.

[Source](../../../../macos_app/astro_app_entry.py#L138-L162) · [Call site in test_raw_formats.py](../../../../backend/tests/test_raw_formats.py#L94)

## `run_clean_env_standalone_smoke_test`

```python
def run_clean_env_standalone_smoke_test() -> dict[str, Any]
```

[Source](../../../../macos_app/astro_app_entry.py#L165-L220) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L74)

## `run_server_only`

```python
def run_server_only(port: int) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L223-L228)

## `launch_desktop_app`

```python
def launch_desktop_app(open_files: list[str], port: int | None = None) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L231-L283)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L286-L306) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
