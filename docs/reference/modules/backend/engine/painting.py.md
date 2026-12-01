# AstroLab reference for `backend/engine/painting.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/painting.py)

## `apply_clone_stamp`

```python
def apply_clone_stamp( data: np.ndarray, strokes: list[dict[str, Any]], ) -> np.ndarray
```

> Apply soft circular 32-bit CloneStamp strokes from (src_x, src_y) to (dst_x, dst_y).

[Source](../../../../../backend/engine/painting.py#L10-L65) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L77)
