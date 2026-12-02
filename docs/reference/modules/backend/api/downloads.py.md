# AstroLab reference for `backend/api/downloads.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/downloads.py)

## `attachment_headers`

```python
def attachment_headers(filename: str) -> dict[str, str]
```

Implementation excerpt

~~~python
filename = re.sub(r"[\\/\x00-\x1f\x7f]", "_", filename)
fallback = re.sub(r'[^\x20-\x7e]|"', "_", filename)
disposition = f'attachment; filename="{fallback}"'
if fallback != filename:
…
~~~

[Source](../../../../../backend/api/downloads.py#L7-L13)
