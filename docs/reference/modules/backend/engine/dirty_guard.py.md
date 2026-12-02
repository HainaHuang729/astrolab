# AstroLab reference for `backend/engine/dirty_guard.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/dirty_guard.py)

## `DirtyDataDiagnosticError.to_dict`

```python
def to_dict(self) -> dict[str, str]
```

Implementation excerpt

~~~python
return {
    "code": self.code,
    "brand": self.brand,
    "message": self.message,
…
~~~

[Source](../../../../../backend/engine/dirty_guard.py#L42-L48)

## `DirtyDataDiagnosticError.__str__`

```python
def __str__(self) -> str
```

Implementation excerpt

~~~python
return f"[{self.code}] ({self.brand}) {self.message} — 建议: {self.hint}"
~~~

[Source](../../../../../backend/engine/dirty_guard.py#L50-L51)

## `demosaic_xtrans_6x6`

```python
def demosaic_xtrans_6x6(cfa: np.ndarray, pattern_6x6: np.ndarray | None = None) -> np.ndarray
```

> Demosaic a 2D float32 Fujifilm 6x6 X-Trans CFA mosaic into clean float32 RGB `[0, 1]`.

[Source](../../../../../backend/engine/dirty_guard.py#L68-L98)

## `sanitize_float32_array`

```python
def sanitize_float32_array(arr: np.ndarray) -> tuple[np.ndarray, list[str]]
```

> Convert arbitrary ND image array into finite `(H, W)` or `(H, W, 3)` float32 in `[0, 1]` with warnings.

[Source](../../../../../backend/engine/dirty_guard.py#L101-L163)

## `analyze_field_anomalies`

```python
def analyze_field_anomalies(data: np.ndarray) -> dict[str, Any]
```

> Diagnose thin clouds, severe saturation, zero-pedestal clipping, and wide-angle corner vignetting.

[Source](../../../../../backend/engine/dirty_guard.py#L166-L208)

## `_parse_dirty_fits_bytes`

```python
def _parse_dirty_fits_bytes(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any], list[str]]
```

> Fault-tolerant FITS reader handling non-ASCII cards, missing END pad, BZERO=32768 & truncated payloads.

[Source](../../../../../backend/engine/dirty_guard.py#L211-L324)

## `_extract_embedded_jpeg`

```python
def _extract_embedded_jpeg(raw_bytes: bytes) -> np.ndarray | None
```

> Scan container bytes (e.g. Canon .CR3 ISOBMFF / .NEF / .RAF) for the largest embedded JPEG preview.

[Source](../../../../../backend/engine/dirty_guard.py#L327-L351)

## `_parse_fujifilm_raf_xtrans`

```python
def _parse_fujifilm_raf_xtrans(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any], list[str]] | None
```

> Parse Fujifilm `.RAF` (`FUJIFILMCCD-RAW `) container with uncompressed 16-bit 6x6 X-Trans CFA payload.

[Source](../../../../../backend/engine/dirty_guard.py#L354-L371)

## `decode_dirty_sample`

```python
def decode_dirty_sample( filename: str, raw_bytes: bytes, ) -> dict[str, Any]
```

> Safely decode any real or malformed FITS / CR3 / NEF / ARW / RAF sample without uncaught exceptions.

[Source](../../../../../backend/engine/dirty_guard.py#L374-L500) · [Call site in test_dirty_realdata.py](../../../../../backend/tests/test_dirty_realdata.py#L64)
