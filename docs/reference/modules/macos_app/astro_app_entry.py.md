# AstroLab reference for `macos_app/astro_app_entry.py`

[Function index](../../README.md) · [Source file](../../../../macos_app/astro_app_entry.py)

## `find_free_localhost_port`

```python
def find_free_localhost_port() -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L46-L49)

## `write_minimal_fits_f32`

```python
def write_minimal_fits_f32(path: Path, data: np.ndarray) -> Path
```

[Source](../../../../macos_app/astro_app_entry.py#L52-L77) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L68)

## `read_minimal_fits_f32`

```python
def read_minimal_fits_f32(path: Path) -> np.ndarray
```

[Source](../../../../macos_app/astro_app_entry.py#L80-L113)

## `auto_stf_stretch`

```python
def auto_stf_stretch(data: np.ndarray, target_bg: float = 0.22) -> np.ndarray
```

[Source](../../../../macos_app/astro_app_entry.py#L116-L125)

## `export_16bit_tiff`

```python
def export_16bit_tiff(path: Path, data_f32: np.ndarray) -> Path
```

[Source](../../../../macos_app/astro_app_entry.py#L128-L134)

## `run_clean_env_standalone_smoke_test`

```python
def run_clean_env_standalone_smoke_test() -> dict[str, Any]
```

[Source](../../../../macos_app/astro_app_entry.py#L137-L191) · [Call site in test_v10.py](../../../../backend/tests/test_v10.py#L72)

## `run_server_only`

```python
def run_server_only(port: int) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L194-L199)

## `launch_desktop_app`

```python
def launch_desktop_app(open_files: list[str], port: int | None = None) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L202-L254)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

[Source](../../../../macos_app/astro_app_entry.py#L257-L277) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
