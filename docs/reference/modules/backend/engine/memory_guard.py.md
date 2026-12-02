# AstroLab reference for `backend/engine/memory_guard.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/memory_guard.py)

## `_default_physical_swap_root`

```python
def _default_physical_swap_root() -> Path
```

Implementation excerpt

~~~python
env_dir = os.environ.get("ASTROLAB_SWAP_DIR")
if env_dir:
    p = Path(env_dir).expanduser().resolve()
    p.mkdir(parents=True, exist_ok=True)
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L46-L55)

## `get_process_rss_mb`

```python
def get_process_rss_mb() -> float
```

> Return instantaneous current process Resident Set Size (RSS) in MiB.

[Source](../../../../../backend/engine/memory_guard.py#L58-L95)

## `_enable_darwin_nocache`

```python
def _enable_darwin_nocache(fd: int) -> None
```

> Bypass macOS unified buffer cache (`F_NOCACHE = 48`) so raw mmap swap writes use 0 MB RSS.

[Source](../../../../../backend/engine/memory_guard.py#L98-L106)

## `_drop_file_page_cache`

```python
def _drop_file_page_cache(fd: int, length: int) -> None
```

Implementation excerpt

~~~python
_enable_darwin_nocache(fd)
if hasattr(os, "posix_fadvise") and hasattr(os, "POSIX_FADV_DONTNEED"):
    try:
        os.posix_fadvise(fd, 0, length, os.POSIX_FADV_DONTNEED)
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L109-L115)

## `release_os_heap_arenas`

```python
def release_os_heap_arenas() -> None
```

> Return freed Python/NumPy heap arenas back to the macOS / Linux kernel immediately.

[Source](../../../../../backend/engine/memory_guard.py#L118-L135)

## `MmapSnapshot.write_from_array`

```python
def write_from_array( cls, step_name: str, arr: np.ndarray, swap_dir: Path, storage_mode: str = "raw", ) -> "MmapSnapshot"
```

Implementation excerpt

~~~python
f32 = np.ascontiguousarray(arr, dtype=np.float32)
raw_view = f32.view(np.uint8).ravel()
logical_bytes = int(raw_view.size)
chunk_bytes = 64 * 1024 * 1024
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L148-L189)

## `MmapSnapshot.read_array`

```python
def read_array(self) -> np.ndarray
```

Implementation excerpt

~~~python
out = np.empty(self.shape, dtype=np.float32)
raw_out = out.view(np.uint8).ravel()
if self.storage_mode == "raw":
    with open(self.path, "rb") as fp:
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L191-L212)

## `MmapSnapshot.read_roi`

```python
def read_roi(self, y0: int, y1: int, x0: int, x1: int) -> np.ndarray
```

Implementation excerpt

~~~python
if self.storage_mode == "raw":
    mm = np.memmap(self.path, dtype=np.float32, mode="r", shape=self.shape)
    try:
        tile = np.array(mm[y0:y1, x0:x1], dtype=np.float32, copy=True)
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L214-L225)

## `MmapSnapshot.unlink`

```python
def unlink(self) -> None
```

Implementation excerpt

~~~python
try:
    self.path.unlink(missing_ok=True)
except Exception:
    pass
~~~

[Source](../../../../../backend/engine/memory_guard.py#L227-L231)

## `ManagedLargeDocument.page_out_active`

```python
def page_out_active(self, mode: str = "raw") -> None
```

Implementation excerpt

~~~python
if self._resident_data is not None:
    self._paged_active = MmapSnapshot.write_from_array(
        "__active__", self._resident_data, self.swap_dir, storage_mode=mode
    )
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L246-L252)

## `ManagedLargeDocument.ensure_resident`

```python
def ensure_resident(self) -> np.ndarray
```

Implementation excerpt

~~~python
self.last_access_ts = time.monotonic()
if self._resident_data is None:
    if self._paged_active is None:
        raise RuntimeError(f"Document {self.doc_id} has been closed")
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L254-L262)

## `ManagedLargeDocument.close`

```python
def close(self) -> int
```

Implementation excerpt

~~~python
reclaimed_logical = 0
self._resident_data = None
if self._paged_active is not None:
    reclaimed_logical += self._paged_active.logical_bytes
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L264-L284)

## `MmapDocumentArena.__init__`

```python
def __init__( self, swap_root: str | Path | None = None, max_resident_docs: int = 1, hot_raw_mmap_steps: int = 2, max_history_steps: int = 20, rss_redline_mb: float = 2560.0, ) -> None
```

Implementation excerpt

~~~python
self.swap_root = Path(swap_root) if swap_root else (_default_physical_swap_root() / f"run_{uuid.uuid4().hex[:8]}")
self.swap_root.mkdir(parents=True, exist_ok=True)
self.max_resident_docs = max(1, int(max_resident_docs))
self.hot_raw_mmap_steps = max(1, int(hot_raw_mmap_steps))
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L288-L302)

## `MmapDocumentArena._choose_storage_mode`

```python
def _choose_storage_mode(self, doc: ManagedLargeDocument, needed_bytes: int) -> str
```

Implementation excerpt

~~~python
raw_count = sum(1 for s in doc.history if s.storage_mode == "raw")
if raw_count >= self.hot_raw_mmap_steps:
    return "zchunk"
try:
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L304-L314)

## `MmapDocumentArena._enforce_lru_residency`

```python
def _enforce_lru_residency(self, keep_doc_id: str) -> None
```

Implementation excerpt

~~~python
resident = [d for d in self.docs.values() if d.doc_id != keep_doc_id and d._resident_data is not None]
resident.sort(key=lambda d: d.last_access_ts)
while len(resident) >= self.max_resident_docs:
    victim = resident.pop(0)
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L316-L322)

## `MmapDocumentArena.open_document`

```python
def open_document(self, name: str, data: np.ndarray) -> ManagedLargeDocument
```

Implementation excerpt

~~~python
doc_id = uuid.uuid4().hex[:10]
self._enforce_lru_residency(keep_doc_id=doc_id)
doc_dir = self.swap_root / doc_id
doc_dir.mkdir(parents=True, exist_ok=True)
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L324-L338)

## `MmapDocumentArena.apply_in_place_step`

```python
def apply_in_place_step(self, doc_id: str, step_name: str, gain: float = 1.02, bias: float = 0.002) -> None
```

Implementation excerpt

~~~python
self._enforce_lru_residency(keep_doc_id=doc_id)
doc = self.docs[doc_id]
buf = doc.ensure_resident()
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L340-L364)

## `MmapDocumentArena.undo`

```python
def undo(self, doc_id: str) -> bool
```

Implementation excerpt

~~~python
self._enforce_lru_residency(keep_doc_id=doc_id)
doc = self.docs[doc_id]
if not doc.history:
    return False
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L366-L379)

## `MmapDocumentArena.close_document`

```python
def close_document(self, doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = self.docs.pop(doc_id, None)
if doc is None:
    return {"closed": False}
logical_freed = doc.close()
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L381-L387)

## `MmapDocumentArena.close_all`

```python
def close_all(self) -> None
```

Implementation excerpt

~~~python
for did in list(self.docs.keys()):
    doc = self.docs.pop(did)
    doc.close()
if self.swap_root.exists():
…
~~~

[Source](../../../../../backend/engine/memory_guard.py#L389-L400)

## `run_memory_redline_stress_test`

```python
def run_memory_redline_stress_test( megapixels: int = 42, num_docs: int = 3, steps_per_doc: int = 10, ) -> dict[str, Any]
```

> Verify v10.0 Memory Redline: 3 x 42MP/60MP RGB float32 docs x 10 steps <= 2.5 GB RSS & >= 80% reclaim.

[Source](../../../../../backend/engine/memory_guard.py#L403-L489) · [Call site in test_v10.py](../../../../../backend/tests/test_v10.py#L61)
