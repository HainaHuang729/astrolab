# AstroLab reference for `macos_app/QuickLook/generate_ql_preview.py`

[Function index](../../../README.md) · [Source file](../../../../../macos_app/QuickLook/generate_ql_preview.py)

## `generate_quicklook_png`

```python
def generate_quicklook_png(input_path: str | Path, output_png: str | Path, max_edge: int = 1024) -> Path
```

Implementation excerpt

~~~python
src = Path(input_path)
dst = Path(output_png)
ext = src.suffix.lower()
…
~~~

[Source](../../../../../macos_app/QuickLook/generate_ql_preview.py#L22-L74) · [Call site in test_v10.py](../../../../../backend/tests/test_v10.py#L87)
