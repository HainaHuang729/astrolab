# AstroLab reference for `backend/engine/memory_guard.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/memory_guard.py)

## `_default_physical_swap_root`

```python
def _default_physical_swap_root() -> Path
```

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

[Source](../../../../../backend/engine/memory_guard.py#L148-L189)

## `MmapSnapshot.read_array`

```python
def read_array(self) -> np.ndarray
```

[Source](../../../../../backend/engine/memory_guard.py#L191-L212)

## `MmapSnapshot.read_roi`

```python
def read_roi(self, y0: int, y1: int, x0: int, x1: int) -> np.ndarray
```

[Source](../../../../../backend/engine/memory_guard.py#L214-L225)

## `MmapSnapshot.unlink`

```python
def unlink(self) -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L227-L231) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L110) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L136)

## `ManagedLargeDocument.page_out_active`

```python
def page_out_active(self, mode: str = "raw") -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L246-L252)

## `ManagedLargeDocument.ensure_resident`

```python
def ensure_resident(self) -> np.ndarray
```

[Source](../../../../../backend/engine/memory_guard.py#L254-L262)

## `ManagedLargeDocument.close`

```python
def close(self) -> int
```

[Source](../../../../../backend/engine/memory_guard.py#L264-L284)

## `MmapDocumentArena.__init__`

```python
def __init__( self, swap_root: str | Path | None = None, max_resident_docs: int = 1, hot_raw_mmap_steps: int = 2, max_history_steps: int = 20, rss_redline_mb: float = 2560.0, ) -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L288-L302)

## `MmapDocumentArena._choose_storage_mode`

```python
def _choose_storage_mode(self, doc: ManagedLargeDocument, needed_bytes: int) -> str
```

[Source](../../../../../backend/engine/memory_guard.py#L304-L314)

## `MmapDocumentArena._enforce_lru_residency`

```python
def _enforce_lru_residency(self, keep_doc_id: str) -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L316-L322)

## `MmapDocumentArena.open_document`

```python
def open_document(self, name: str, data: np.ndarray) -> ManagedLargeDocument
```

[Source](../../../../../backend/engine/memory_guard.py#L324-L338)

## `MmapDocumentArena.apply_in_place_step`

```python
def apply_in_place_step(self, doc_id: str, step_name: str, gain: float = 1.02, bias: float = 0.002) -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L340-L364)

## `MmapDocumentArena.undo`

```python
def undo(self, doc_id: str) -> bool
```

[Source](../../../../../backend/engine/memory_guard.py#L366-L379) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L123)

## `MmapDocumentArena.close_document`

```python
def close_document(self, doc_id: str) -> dict[str, Any]
```

[Source](../../../../../backend/engine/memory_guard.py#L381-L387)

## `MmapDocumentArena.close_all`

```python
def close_all(self) -> None
```

[Source](../../../../../backend/engine/memory_guard.py#L389-L400)

## `run_memory_redline_stress_test`

```python
def run_memory_redline_stress_test( megapixels: int = 42, num_docs: int = 3, steps_per_doc: int = 10, ) -> dict[str, Any]
```

> Verify v10.0 Memory Redline: 3 x 42MP/60MP RGB float32 docs x 10 steps <= 2.5 GB RSS & >= 80% reclaim.

[Source](../../../../../backend/engine/memory_guard.py#L403-L489) · [Call site in test_v10.py](../../../../../backend/tests/test_v10.py#L45)
