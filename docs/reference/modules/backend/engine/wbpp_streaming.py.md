# AstroLab reference for `backend/engine/wbpp_streaming.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/wbpp_streaming.py)

## `compute_optimal_strip_rows`

```python
def compute_optimal_strip_rows( n_frames: int, height: int, width: int, channels: int = 1, target_strip_mb: float = 192.0, ) -> int
```

> Choose horizontal strip height so `n_frames * strip_rows * width * channels * 4` stays within budget.

[Source](../../../../../backend/engine/wbpp_streaming.py#L30-L42)

## `stage_frames_to_mmap`

```python
def stage_frames_to_mmap( frames: Sequence[np.ndarray], cache_dir: Path | str | None = None, ) -> tuple[list[np.memmap], Path]
```

> Flush a sequence of float32 frames onto temporary disk-backed `np.memmap` files.

[Source](../../../../../backend/engine/wbpp_streaming.py#L45-L62) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L44)

## `integrate_frames_streaming`

```python
def integrate_frames_streaming( sources: Sequence[np.ndarray | Path | str] | Callable[[int, int], list[np.ndarray]], frame_shape: tuple[int, ...] | None = None, n_frames: int | None = None, method: str = "winsorized_sigma", sigma_low: float = 3.0, sigma_high: float = 3.0, max_iters: int = 5, weights: list[float] | None = None, strip_rows: int | None = None, target_strip_mb: float = 192.0, out_mmap_path: Path | str | None = None, progress_range: tuple[float, float] | None = (0.05, 0.95), ) -> tuple[np.ndarray, dict[str, Any]]
```

> Execute row-strip streaming integration across arbitrary frame counts with bounded Peak RSS.

[Source](../../../../../backend/engine/wbpp_streaming.py#L65-L170) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L47)

## `integrate_frames_streaming.open_frame`

```python
def open_frame(source: np.ndarray | str | Path) -> np.ndarray
```

Implementation excerpt

~~~python
return np.load(source, mmap_mode="r", allow_pickle=False) if isinstance(source, (str, Path)) else source
~~~

[Source](../../../../../backend/engine/wbpp_streaming.py#L95-L96)

## `integrate_frames_streaming.fetch_strip`

```python
def fetch_strip(y0: int, y1: int) -> list[np.ndarray]
```

Implementation excerpt

~~~python
strips = []
for source in src_list:
    frame = open_frame(source)
    # Copy disk-backed strips so pages from all input frames never stay mapped.
…
~~~

[Source](../../../../../backend/engine/wbpp_streaming.py#L104-L111)

## `benchmark_300frame_60mp_streaming`

```python
def benchmark_300frame_60mp_streaming( n_frames: int = 300, height: int = 6336, width: int = 9504, method: str = "winsorized_sigma", target_strip_mb: float = 160.0, ) -> dict[str, Any]
```

> Verify 300-frame x 60MP (`6336x9504`) disk-mmap row-strip streaming Peak RSS <= 1.5 GB & < 1e-6 accuracy.
>
>     Uses cyclic offset views into a compact disk-backed 60MP `np.memmap` pool so we exercise real
>     OS `mmap` page-ins across all `6336 x 9504` pixels x `300` frames (`1.80e10` pixel samples!)
>     without writing 720 GB of temporary SSD files during CI/unit tests.

[Source](../../../../../backend/engine/wbpp_streaming.py#L173-L236) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L64)

## `benchmark_300frame_60mp_streaming._strip_provider`

```python
def _strip_provider(y0: int, y1: int) -> list[np.ndarray]
```

Implementation excerpt

~~~python
base_strips = [np.asarray(bm[y0:y1], dtype=np.float32) for bm in backing_mmaps]
return [base_strips[i % n_backing] * scales[i] for i in range(n_frames)]
~~~

[Source](../../../../../backend/engine/wbpp_streaming.py#L212-L214)
