# AstroLab reference for `backend/engine/image_wcs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/image_wcs.py)

## `image_wcs`

```python
def image_wcs(header: dict[str, Any]) -> dict[str, Any]
```

[Source](../../../../../backend/engine/image_wcs.py#L20-L24)

## `replace_image_wcs`

```python
def replace_image_wcs(header: dict[str, Any], wcs: dict[str, Any]) -> dict[str, Any]
```

[Source](../../../../../backend/engine/image_wcs.py#L27-L29)

## `fits_wcs_card_value`

```python
def fits_wcs_card_value(key: str, value: Any) -> Any
```

> Restore FITS numeric card types after text-based solving or header editing.

[Source](../../../../../backend/engine/image_wcs.py#L32-L39)

## `transform_image_wcs`

```python
def transform_image_wcs( wcs: dict[str, Any], before: tuple[int, ...], after: tuple[int, ...], meta: dict[str, Any] | None = None, masked: bool = False, ) -> dict[str, Any]
```

> Apply the output-to-input pixel transform, or discard an unrepresentable mapping.

[Source](../../../../../backend/engine/image_wcs.py#L42-L107) · [Call site in test_delivery_regressions.py](../../../../../backend/tests/test_delivery_regressions.py#L153)
