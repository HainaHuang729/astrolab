# AstroLab reference for `backend/engine/lucky_imaging.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/lucky_imaging.py)

## `SERHeader.channels`

```python
def channels(self) -> int
```

[Source](../../../../../backend/engine/lucky_imaging.py#L54-L55)

## `SERHeader.bytes_per_sample`

```python
def bytes_per_sample(self) -> int
```

[Source](../../../../../backend/engine/lucky_imaging.py#L58-L59)

## `SERHeader.frame_bytes`

```python
def frame_bytes(self) -> int
```

[Source](../../../../../backend/engine/lucky_imaging.py#L62-L63)

## `parse_ser_header`

```python
def parse_ser_header(raw_178: bytes) -> SERHeader
```

[Source](../../../../../backend/engine/lucky_imaging.py#L66-L91)

## `build_ser_header_bytes`

```python
def build_ser_header_bytes( width: int, height: int, frame_count: int, pixel_depth: int = 16, color_id: int = SER_MONO, observer: str = "AstroLab", instrument: str = "PlanetaryCam", telescope: str = "AppleSilicon-OTA", ) -> bytes
```

[Source](../../../../../backend/engine/lucky_imaging.py#L94-L111) · [Call site in test_delivery_regressions.py](../../../../../backend/tests/test_delivery_regressions.py#L280)

## `write_ser_bytes`

```python
def write_ser_bytes(frames: Sequence[np.ndarray], pixel_depth: int = 16) -> bytes
```

[Source](../../../../../backend/engine/lucky_imaging.py#L114-L129)

## `write_ser_file`

```python
def write_ser_file(path: str | Path, frames: Sequence[np.ndarray], pixel_depth: int = 16) -> Path
```

[Source](../../../../../backend/engine/lucky_imaging.py#L132-L136) · [Call site in test_cli_extensions.py](../../../../../backend/tests/test_cli_extensions.py#L113) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L47)

## `SERSequenceReader.__init__`

```python
def __init__(self, source: str | Path | bytes, debayer_cfa: bool = True) -> None
```

[Source](../../../../../backend/engine/lucky_imaging.py#L142-L167)

## `SERSequenceReader.__len__`

```python
def __len__(self) -> int
```

[Source](../../../../../backend/engine/lucky_imaging.py#L169-L170)

## `SERSequenceReader.get_frame`

```python
def get_frame(self, index: int) -> np.ndarray
```

[Source](../../../../../backend/engine/lucky_imaging.py#L172-L188) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L52)

## `SERSequenceReader.read_all`

```python
def read_all(self, max_frames: int | None = None) -> list[np.ndarray]
```

[Source](../../../../../backend/engine/lucky_imaging.py#L190-L192)

## `load_video_frames`

```python
def load_video_frames(path: str | Path, max_frames: int = 300) -> list[np.ndarray]
```

[Source](../../../../../backend/engine/lucky_imaging.py#L195-L210)

## `_to_lum`

```python
def _to_lum(img: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/lucky_imaging.py#L213-L216)

## `high_freq_mtf_contrast`

```python
def high_freq_mtf_contrast(img: np.ndarray) -> float
```

> Measure mid-to-high spatial frequency MTF energy ratio.

[Source](../../../../../backend/engine/lucky_imaging.py#L219-L224)

## `score_frame_sharpness`

```python
def score_frame_sharpness(img: np.ndarray) -> float
```

> Evaluate atmospheric seeing sharpness via noise-suppressed Tenengrad + Laplacian energy.

[Source](../../../../../backend/engine/lucky_imaging.py#L227-L234)

## `rank_and_select_lucky_frames`

```python
def rank_and_select_lucky_frames( frames: Sequence[np.ndarray], keep_fraction: float = 0.30, ) -> tuple[list[int], list[float]]
```

[Source](../../../../../backend/engine/lucky_imaging.py#L237-L244)

## `estimate_subpixel_shift`

```python
def estimate_subpixel_shift(ref_lum: np.ndarray, mov_lum: np.ndarray, max_shift: float = 24.0) -> tuple[float, float]
```

> Return `(dx, dy)` translation mapping `mov_lum` onto `ref_lum` with `< 0.1 px` precision.

[Source](../../../../../backend/engine/lucky_imaging.py#L247-L256)

## `registax_wavelet_sharpen`

```python
def registax_wavelet_sharpen( img: np.ndarray, gains: tuple[float, float, float, float] = (1.85, 1.45, 1.18, 1.02), denoise_sigma: float = 0.65, rgb_align: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> RegiStax-style 4-layer dyadic Gaussian wavelet sharpener + optional RGB dispersion alignment.

[Source](../../../../../backend/engine/lucky_imaging.py#L259-L317) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L61)

## `run_lucky_imaging_pipeline`

```python
def run_lucky_imaging_pipeline( frames: Sequence[np.ndarray], keep_fraction: float = 0.30, ap_size: int = 40, ap_overlap: float = 0.50, wavelet_gains: tuple[float, float, float, float] = (2.05, 1.55, 1.22, 1.04), denoise_sigma: float = 0.65, rgb_align: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Full AutoStakkert! + RegiStax Planetary Lucky Imaging pipeline.

[Source](../../../../../backend/engine/lucky_imaging.py#L320-L453)
