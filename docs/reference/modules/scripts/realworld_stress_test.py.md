# AstroLab reference for `scripts/realworld_stress_test.py`

[Function index](../../README.md) · [Source file](../../../../scripts/realworld_stress_test.py)

## `_download`

```python
def _download(url: str, dst: Path, timeout: int = 30) -> bool
```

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

[Source](../../../../scripts/realworld_stress_test.py#L106-L110)

## `test_raw_file`

```python
def test_raw_file(path: Path) -> dict
```

[Source](../../../../scripts/realworld_stress_test.py#L113-L144)

## `test_deepsky_fits`

```python
def test_deepsky_fits(path: Path) -> dict
```

[Source](../../../../scripts/realworld_stress_test.py#L147-L185)

## `test_planetary_video`

```python
def test_planetary_video(path: Path, expected_ser_depth: int | None = None) -> dict
```

[Source](../../../../scripts/realworld_stress_test.py#L188-L242)

## `test_starscape_dual_stack`

```python
def test_starscape_dual_stack(sky_fits_path: Path) -> dict
```

[Source](../../../../scripts/realworld_stress_test.py#L245-L292)

## `main`

```python
def main() -> int
```

[Source](../../../../scripts/realworld_stress_test.py#L295-L378) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
