# AstroLab reference for `backend/engine/benchmark.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/benchmark.py)

## `_check_entry`

```python
def _check_entry( cid: str, name: str, passed: bool, measured: str, threshold: str, detail: str, t0: float, ) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "id": cid,
    "name": name,
    "passed": bool(passed),
…
~~~

[Source](../../../../../backend/engine/benchmark.py#L33-L50)

## `run_calibration_benchmark`

```python
def run_calibration_benchmark() -> dict[str, Any]
```

> Run 8 quantitative ground-truth inversion & physics-conservation checks.

[Source](../../../../../backend/engine/benchmark.py#L53-L1217) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L133) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L201) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L217)

## `run_calibration_benchmark._half_width_px`

```python
def _half_width_px(im2d: np.ndarray) -> float
```

Implementation excerpt

~~~python
pk = float(np.max(im2d))
bg = float(np.median(im2d))
half = bg + 0.5 * (pk - bg)
return float(np.sqrt(float(np.sum(im2d >= half)) * 4.0 / np.pi))
~~~

[Source](../../../../../backend/engine/benchmark.py#L713-L717)
