# AstroLab reference for `backend/engine/pyramid.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/pyramid.py)

## `_pack_rgba16f_bytes`

```python
def _pack_rgba16f_bytes(arr: np.ndarray, mask: np.ndarray | None = None) -> bytes
```

> Pack mono (H, W) or RGB (H, W, 3) float32 [0,1] + optional mask into little-endian RGBA16F bytes.

[Source](../../../../../backend/engine/pyramid.py#L16-L33)

## `PyramidCache.__init__`

```python
def __init__(self, max_entries: int = 24) -> None
```

Implementation excerpt

~~~python
self._lock = threading.Lock()
self._levels: OrderedDict[tuple[str, int, str], list[np.ndarray]] = OrderedDict()
self._base_tex: OrderedDict[tuple[str, int, str, int, int], tuple[bytes, int, int]] = OrderedDict()
self._max_entries = max_entries
~~~

[Source](../../../../../backend/engine/pyramid.py#L39-L43)

## `PyramidCache.invalidate_doc`

```python
def invalidate_doc(self, doc_id: str) -> None
```

Implementation excerpt

~~~python
with self._lock:
    for k in [k for k in self._levels if k[0] == doc_id]:
        self._levels.pop(k, None)
    for k in [k for k in self._base_tex if k[0] == doc_id]:
…
~~~

[Source](../../../../../backend/engine/pyramid.py#L45-L50)

## `PyramidCache._get_or_build_levels`

```python
def _get_or_build_levels( self, doc_id: str, revision: int, version: str, full_data: np.ndarray, ) -> list[np.ndarray]
```

Implementation excerpt

~~~python
key = (doc_id, int(revision), str(version))
with self._lock:
    cached = self._levels.get(key)
    if cached is not None:
…
~~~

[Source](../../../../../backend/engine/pyramid.py#L52-L80)

## `PyramidCache.get_pyramid_metadata`

```python
def get_pyramid_metadata( self, doc_id: str, revision: int, version: str, full_data: np.ndarray, ) -> dict[str, Any]
```

Implementation excerpt

~~~python
h, w = int(full_data.shape[0]), int(full_data.shape[1])
levels_meta: list[dict[str, Any]] = []
cw, ch = w, h
lvl = 0
…
~~~

[Source](../../../../../backend/engine/pyramid.py#L82-L120)

## `PyramidCache.get_base_rgba16f`

```python
def get_base_rgba16f( self, doc_id: str, revision: int, version: str, full_data: np.ndarray, mask: np.ndarray | None = None, mask_revision: int = 0, max_dim: int = 2048, ) -> tuple[bytes, int, int]
```

Implementation excerpt

~~~python
key = (doc_id, int(revision), str(version), int(max_dim), int(mask_revision))
with self._lock:
    hit = self._base_tex.get(key)
    if hit is not None:
…
~~~

[Source](../../../../../backend/engine/pyramid.py#L122-L162)

## `PyramidCache.get_tile_rgba16f`

```python
def get_tile_rgba16f( self, doc_id: str, revision: int, version: str, full_data: np.ndarray, level: int, tx: int, ty: int, mask: np.ndarray | None = None, ) -> tuple[bytes, int, int, int, int]
```

> Return (rgba16f_bytes, tile_w, tile_h, level_w, level_h) for (level, tx, ty).

[Source](../../../../../backend/engine/pyramid.py#L164-L210)
