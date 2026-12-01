# AstroLab reference for `backend/engine/io_handler.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/io_handler.py)

## `_normalize_array_to_float32`

```python
def _normalize_array_to_float32(arr: np.ndarray) -> np.ndarray
```

> Normalize integer or floating array to float32 in [0.0, 1.0].

[Source](../../../../../backend/engine/io_handler.py#L56-L84)

## `_normalize_shape`

```python
def _normalize_shape(arr: np.ndarray) -> np.ndarray
```

> Convert FITS/planar shapes to (H, W) or (H, W, 3).

[Source](../../../../../backend/engine/io_handler.py#L87-L100)

## `_first_fits_image`

```python
def _first_fits_image(hdul: fits.HDUList) -> Any
```

Implementation excerpt

~~~python
for hdu in hdul:
    if hdu.is_image and hdu.data is not None and hdu.data.ndim >= 2:
        return hdu
raise ValueError("FITS 文件中未找到二维或三维图像数据")
~~~

[Source](../../../../../backend/engine/io_handler.py#L103-L107)

## `_write_fits_image`

```python
def _write_fits_image(data: np.ndarray, header: fits.Header) -> bytes: # The data array already has physical pixel values. The new HDU writes its own # storage scaling, axes and size, independent of the original representation.
```

Implementation excerpt

~~~python
for key in tuple(header.keys()):
    if key in {"BSCALE", "BZERO", "BLANK", "CHECKSUM", "DATASUM", "PCOUNT", "GCOUNT"}:
        header.remove(key, remove_all=True, ignore_missing=True)
buf = io.BytesIO()
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L110-L118)

## `convert_fits_bytes`

```python
def convert_fits_bytes(raw_bytes: bytes) -> bytes
```

> Preserve multi-HDU FITS intact and retain physical units for single images.

[Source](../../../../../backend/engine/io_handler.py#L121-L130)

## `_load_fits`

```python
def _load_fits(source: io.BytesIO | Path, *, normalize: bool = True) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
with fits.open(source, memmap=False) as hdul:
    target_hdu = _first_fits_image(hdul)
    data = _normalize_shape(np.asarray(target_hdu.data))
    if normalize:
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L133-L144)

## `_load_xisf`

```python
def _load_xisf(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
if len(raw_bytes) < 16 or raw_bytes[:8] != XISF_MAGIC:
    raise ValueError("无效的 XISF 文件头")
xml_len = struct.unpack_from("<I", raw_bytes, 8)[0]
xml_bytes = raw_bytes[16 : 16 + xml_len]
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L147-L210)

## `_ratio_to_float`

```python
def _ratio_to_float(val: Any) -> float | None
```

> Convert EXIF rational tuple, IFDRational, or scalar into float.

[Source](../../../../../backend/engine/io_handler.py#L213-L226)

## `_tiff_numeric_values`

```python
def _tiff_numeric_values(tag: tifffile.TiffTag) -> list[float | None]
```

Implementation excerpt

~~~python
values = tag.value
if not isinstance(values, (list, tuple)):
    return [_ratio_to_float(values)]
if tag.dtype in (tifffile.DATATYPE.RATIONAL, tifffile.DATATYPE.SRATIONAL) and len(values) == 2 * tag.count:
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L229-L236)

## `_apply_exif_fields`

```python
def _apply_exif_fields(meta: dict[str, Any], tags: dict[str, Any]) -> None
```

> Populate standardized FITS-style header fields from TIFF/EXIF tags.

[Source](../../../../../backend/engine/io_handler.py#L239-L283)

## `_extract_raw_metadata`

```python
def _extract_raw_metadata(raw_bytes: bytes, raw_obj: Any, ext: str) -> dict[str, Any]
```

> Extract sensor parameters (Bayer pattern, bit depth, WB) and EXIF tags from camera RAW.

[Source](../../../../../backend/engine/io_handler.py#L286-L392) · [Call site in test_raw_formats.py](../../../../../backend/tests/test_raw_formats.py#L81)

## `enrich_header_optics`

```python
def enrich_header_optics(meta: dict[str, Any], width: int, height: int) -> None
```

> Resolve sensor pixel pitch (XPIXSZ um) and estimated WCS pixel scale from EXIF model / 35mm focal.

[Source](../../../../../backend/engine/io_handler.py#L429-L461)

## `build_exif_card`

```python
def build_exif_card(header: dict[str, Any], width: int = 0, height: int = 0) -> dict[str, Any] | None
```

> Build structured camera/telescope EXIF metadata card for UI sidebar and WCS solver autofill.

[Source](../../../../../backend/engine/io_handler.py#L464-L512)

## `apply_camera_wb_and_matrix`

```python
def apply_camera_wb_and_matrix( rgb: np.ndarray, cam_wb: tuple[float, float, float] | list[float] | None = None, color_matrix: np.ndarray | None = None, ) -> np.ndarray
```

> Apply linear As-Shot White Balance multipliers and optional 3x3 camera->sRGB color matrix without green cast.

[Source](../../../../../backend/engine/io_handler.py#L515-L545)

## `_parse_camwb_str`

```python
def _parse_camwb_str(wb_str: str | None) -> list[float] | None
```

Implementation excerpt

~~~python
if not wb_str:
    return None
try:
    parts = [float(x) for x in str(wb_str).split(",")[:3]]
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L548-L557)

## `_try_decode_dng_tiff_fallback`

```python
def _try_decode_dng_tiff_fallback( raw_bytes: bytes, ext: str, mode: str, ) -> tuple[np.ndarray, dict[str, Any]] | None
```

> Fallback decoder for uncompressed 16-bit DNG / TIFF-RAW containers.

[Source](../../../../../backend/engine/io_handler.py#L560-L642)

## `load_image_bytes`

```python
def load_image_bytes( filename: str, raw_bytes: bytes, raw_cfa: bool = False, raw_mode: str | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Decode FITS, XISF, TIFF, PNG/JPG, or RAW bytes into (float32 array, header dict).

[Source](../../../../../backend/engine/io_handler.py#L645-L748) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L56) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L196) · [Call site in test_raw_formats.py](../../../../../backend/tests/test_raw_formats.py#L104)

## `load_calibration_frame`

```python
def load_calibration_frame(path: Path, filename: str, *, raw_cfa: bool = False) -> tuple[np.ndarray, dict[str, Any], float | None]
```

> Read a WBPP input and indicate the minimum common FITS scale, if applicable.

[Source](../../../../../backend/engine/io_handler.py#L751-L766)

## `_build_xisf_bytes`

```python
def _build_xisf_bytes(data: np.ndarray, header: dict[str, Any]) -> bytes
```

> Serialize float32 image to uncompressed XISF 1.0 monolithic binary.

[Source](../../../../../backend/engine/io_handler.py#L769-L805)

## `_xml_esc`

```python
def _xml_esc(s: str) -> str
```

Implementation excerpt

~~~python
return (
    s.replace("&", "&amp;")
    .replace('"', "&quot;")
    .replace("<", "&lt;")
…
~~~

[Source](../../../../../backend/engine/io_handler.py#L808-L814)

## `get_icc_profile_bytes`

```python
def get_icc_profile_bytes(profile_name: str = "srgb") -> bytes | None
```

> Resolve macOS ColorSync or PIL ICC profile bytes ('srgb', 'display_p3', 'adobergb', 'none').

[Source](../../../../../backend/engine/io_handler.py#L817-L835)

## `export_image_bytes`

```python
def export_image_bytes( data: np.ndarray, header: dict[str, Any], fmt: str, stf_enabled: bool = False, stf_params: dict[str, list[float]] | None = None, icc_profile: str = "srgb", ) -> tuple[bytes, str, str]
```

> Export image to requested format with optional ICC color profile, returning (bytes, media_type, ext).

[Source](../../../../../backend/engine/io_handler.py#L838-L910) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L55) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L206) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L188)

## `generate_synthetic_nebula`

```python
def generate_synthetic_nebula(width: int = 960, height: int = 640, seed: int = 42) -> tuple[np.ndarray, dict[str, Any]]
```

> Generate a realistic linear 32-bit deep-sky emission nebula frame with gradient, stars, and noise.

[Source](../../../../../backend/engine/io_handler.py#L913-L996) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L47) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L99) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L38)

## `generate_synthetic_stack_dataset`

```python
def generate_synthetic_stack_dataset( width: int = 512, height: int = 384, n_lights: int = 5, seed: int = 7, ) -> dict[str, Any]
```

> Generate synthetic Light/Dark/Flat/Bias frames with shifts, rotation, and a satellite trail.

[Source](../../../../../backend/engine/io_handler.py#L999-L1087) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L177) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L38)
