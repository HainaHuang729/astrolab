# AstroLab reference for `backend/engine/wbpp_inputs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/wbpp_inputs.py)

## `save_wbpp_frame`

```python
def save_wbpp_frame(path: Path, data: np.ndarray) -> Path
```

Implementation excerpt

~~~python
with path.open("wb") as stream:
    _enable_darwin_nocache(stream.fileno())
    np.save(stream, data, allow_pickle=False)
return path
~~~

[Source](../../../../../backend/engine/wbpp_inputs.py#L19-L23)

## `read_wbpp_frame`

```python
def read_wbpp_frame(source: FrameSource) -> np.ndarray
```

Implementation excerpt

~~~python
return np.load(source, mmap_mode="r", allow_pickle=False) if isinstance(source, Path) else source
~~~

[Source](../../../../../backend/engine/wbpp_inputs.py#L26-L27)

## `WBPPStaging.__init__`

```python
def __init__(self) -> None
```

Implementation excerpt

~~~python
super().__init__(prefix="astrolab_wbpp_")
self.root = Path(self.name)
self.fits_scale = 1.0
self._fits_paths: list[Path] = []
…
~~~

[Source](../../../../../backend/engine/wbpp_inputs.py#L33-L38)

## `WBPPStaging.stage`

```python
def stage(self, paths: Iterable[tuple[str, Path]], *, raw_cfa: bool = False) -> list[StagedEntry]
```

Implementation excerpt

~~~python
entries = []
for filename, path in paths:
    check_cancel()
    data, header, scale = load_calibration_frame(path, filename, raw_cfa=raw_cfa)
…
~~~

[Source](../../../../../backend/engine/wbpp_inputs.py#L40-L53)

## `WBPPStaging.prepare`

```python
def prepare(self) -> None
```

> Anchor normalized FITS values at zero ADU using a single divisor for the sequence.

[Source](../../../../../backend/engine/wbpp_inputs.py#L55-L64)

## `WBPPStaging.master_header`

```python
def master_header(self) -> dict[str, float]
```

Implementation excerpt

~~~python
return {"WBPPFSCL": self.fits_scale} if self.fits_scale != 1.0 else {}
~~~

[Source](../../../../../backend/engine/wbpp_inputs.py#L66-L67)
