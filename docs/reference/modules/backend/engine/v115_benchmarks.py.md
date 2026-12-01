# AstroLab reference for `backend/engine/v115_benchmarks.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/v115_benchmarks.py)

## `_entry`

```python
def _entry( cid: str, name: str, passed: bool, measured: str, threshold: str, detail: str, t0: float, ) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "id": cid,
    "name": name,
    "passed": bool(passed),
…
~~~

[Source](../../../../../backend/engine/v115_benchmarks.py#L33-L51)

## `run_v105_to_v115_benchmarks`

```python
def run_v105_to_v115_benchmarks() -> list[dict[str, Any]]
```

> Run checks #45..#52 covering v10.5, v11.0, and v11.5 quantitative ground-truth invariants.

[Source](../../../../../backend/engine/v115_benchmarks.py#L54-L288)
