# AstroLab reference for `backend/engine/lucky_imaging.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/lucky_imaging.py)

## `SERHeader.channels`

```python
def channels(self) -> int
```

Implementation excerpt

~~~python
return 3 if self.color_id in (SER_RGB, SER_BGR) else 1
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L54-L55)

## `SERHeader.bytes_per_sample`

```python
def bytes_per_sample(self) -> int
```

Implementation excerpt

~~~python
return 2 if self.pixel_depth > 8 else 1
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L58-L59)

## `SERHeader.frame_bytes`

```python
def frame_bytes(self) -> int
```

Implementation excerpt

~~~python
return self.image_width * self.image_height * self.channels * self.bytes_per_sample
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L62-L63)

## `parse_ser_header`

```python
def parse_ser_header(raw_178: bytes) -> SERHeader
```

Implementation excerpt

~~~python
if len(raw_178) < SER_HEADER_BYTES:
    raise ValueError(f"SER 文件头不足 178 字节 (实际 {len(raw_178)}B)")
file_id = raw_178[:14].decode("ascii", errors="ignore").strip("\x00 ")
if not file_id.startswith("LUCAM"):
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L66-L91)

## `build_ser_header_bytes`

```python
def build_ser_header_bytes( width: int, height: int, frame_count: int, pixel_depth: int = 16, color_id: int = SER_MONO, observer: str = "AstroLab", instrument: str = "PlanetaryCam", telescope: str = "AppleSilicon-OTA", ) -> bytes
```

Implementation excerpt

~~~python
hdr = bytearray(SER_HEADER_BYTES)
hdr[:14] = SER_MAGIC.ljust(14, b"\x00")
struct.pack_into("<7i", hdr, 14, 0, int(color_id), 1, int(width), int(height), int(pixel_depth), int(frame_count))
hdr[42:82] = observer.encode("ascii", errors="ignore")[:40].ljust(40, b"\x00")
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L94-L111)

## `write_ser_bytes`

```python
def write_ser_bytes(frames: Sequence[np.ndarray], pixel_depth: int = 16) -> bytes
```

Implementation excerpt

~~~python
if not frames:
    raise ValueError("写入 SER 至少需要 1 帧图像")
first = np.asarray(frames[0], dtype=np.float32)
h, w = first.shape[:2]
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L114-L129)

## `write_ser_file`

```python
def write_ser_file(path: str | Path, frames: Sequence[np.ndarray], pixel_depth: int = 16) -> Path
```

Implementation excerpt

~~~python
dst = Path(path)
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_bytes(write_ser_bytes(frames, pixel_depth=pixel_depth))
return dst
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L132-L136) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L47)

## `SERSequenceReader.__init__`

```python
def __init__(self, source: str | Path | bytes, debayer_cfa: bool = True) -> None
```

Implementation excerpt

~~~python
self.debayer_cfa = debayer_cfa
if isinstance(source, (str, Path)):
    p = Path(source)
    with open(p, "rb") as fp:
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L142-L167)

## `SERSequenceReader.__len__`

```python
def __len__(self) -> int
```

Implementation excerpt

~~~python
return self.header.frame_count
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L169-L170)

## `SERSequenceReader.get_frame`

```python
def get_frame(self, index: int) -> np.ndarray
```

Implementation excerpt

~~~python
raw = self._mmap[index]
scale = 65535.0 if self.header.pixel_depth > 8 else 255.0
cid = self.header.color_id
if self.debayer_cfa and cid in (SER_BAYER_RGGB, SER_BAYER_BGGR, SER_BAYER_GRBG, SER_BAYER_GBRG):
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L172-L188)

## `SERSequenceReader.read_all`

```python
def read_all(self, max_frames: int | None = None) -> list[np.ndarray]
```

Implementation excerpt

~~~python
n = len(self) if max_frames is None else min(len(self), int(max_frames))
return [self.get_frame(i) for i in range(n)]
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L190-L192)

## `load_video_frames`

```python
def load_video_frames(path: str | Path, max_frames: int = 300) -> list[np.ndarray]
```

Implementation excerpt

~~~python
cap = cv2.VideoCapture(str(path))
if not cap.isOpened():
    raise ValueError(f"无法打开行星视频流: {path}")
frames: list[np.ndarray] = []
…
~~~

[Source](../../../../../backend/engine/lucky_imaging.py#L195-L210)

## `_to_lum`

```python
def _to_lum(img: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if img.ndim == 2:
    return img.astype(np.float32, copy=False)
return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
~~~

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

Implementation excerpt

~~~python
scores = [score_frame_sharpness(f) for f in frames]
n_keep = max(1, min(len(frames), int(round(len(frames) * float(np.clip(keep_fraction, 0.05, 1.0))))))
ranked = sorted(range(len(frames)), key=lambda i: scores[i], reverse=True)
return ranked[:n_keep], scores
~~~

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
