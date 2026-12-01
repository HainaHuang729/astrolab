# AstroLab reference for `backend/main.py`

[Function index](../../README.md) · [Source file](../../../../backend/main.py)

## `_favicon_bytes`

```python
def _favicon_bytes() -> bytes
```

Implementation excerpt

~~~python
im = Image.new("RGBA", (32, 32), (14, 17, 24, 255))
dr = ImageDraw.Draw(im, "RGBA")
dr.ellipse((2, 2, 29, 29), fill=(22, 27, 38, 255), outline=(232, 180, 76, 255), width=2)
dr.ellipse((8, 8, 23, 23), outline=(86, 188, 224, 220), width=1)
…
~~~

[Source](../../../../backend/main.py#L57-L65)

## `favicon`

```python
def favicon() -> Response
```

Implementation excerpt

~~~python
return Response(content=_favicon_bytes(), media_type="image/x-icon")
~~~

[Source](../../../../backend/main.py#L69-L70)

## `health`

```python
def health() -> dict[str, str]
```

Implementation excerpt

~~~python
return {"status": "ok", "version": "11.5.0"}
~~~

[Source](../../../../backend/main.py#L74-L75)
