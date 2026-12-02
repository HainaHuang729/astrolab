# AstroLab reference for `backend/engine/demo.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/demo.py)

## `create_m51_demo`

```python
def create_m51_demo() -> Document
```

Implementation excerpt

~~~python
source = Path(__file__).with_name("assets") / "m51-heic0506a.jpg"
with Image.open(source) as image:
    rgb = image.convert("RGB")
    rgb.thumbnail((1040, 1040), Image.Resampling.LANCZOS)
…
~~~

[Source](../../../../../backend/engine/demo.py#L13-L54)
