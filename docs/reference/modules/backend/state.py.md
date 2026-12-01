# AstroLab reference for `backend/state.py`

[Function index](../../README.md) · [Source file](../../../../backend/state.py)

## `to_luminance`

```python
def to_luminance(data: np.ndarray) -> np.ndarray
```

> Convert a mono (H, W) or RGB (H, W, 3) float32 image to Rec.709 luminance (H, W).

[Source](../../../../backend/state.py#L28-L34)

## `_blend_exact_mask`

```python
def _blend_exact_mask(base: np.ndarray, processed: np.ndarray, mask_2d: np.ndarray) -> np.ndarray
```

> Blend processed into base using mask_2d in [0,1] with exact bit-accurate preservation where mask == 0.

[Source](../../../../backend/state.py#L37-L49)

## `HistoryEntry.__init__`

```python
def __init__( self, label: str, params: dict[str, Any], data: np.ndarray, op: str = "", enabled: bool = True, mask_snapshot: np.ndarray | None = None, mask_inverted: bool = False, mask_spec: dict[str, Any] | None = None, ) -> None
```

[Source](../../../../backend/state.py#L55-L77)

## `HistoryEntry.nbytes`

```python
def nbytes(self) -> int
```

[Source](../../../../backend/state.py#L80-L88)

## `HistoryEntry.is_mmapped`

```python
def is_mmapped(self) -> bool
```

[Source](../../../../backend/state.py#L91-L92)

## `HistoryEntry.data`

```python
def data(self) -> np.ndarray
```

[Source](../../../../backend/state.py#L95-L100) · [Call site in test_fits_regressions.py](../../../../backend/tests/test_fits_regressions.py#L189) · [Call site in test_v4.py](../../../../backend/tests/test_v4.py#L199)

## `HistoryEntry.data`

```python
def data(self, value: np.ndarray) -> None
```

[Source](../../../../backend/state.py#L103-L109) · [Call site in test_fits_regressions.py](../../../../backend/tests/test_fits_regressions.py#L189) · [Call site in test_v4.py](../../../../backend/tests/test_v4.py#L199)

## `HistoryEntry.offload_to_disk`

```python
def offload_to_disk(self, cache_dir: Path | None = None) -> bool
```

[Source](../../../../backend/state.py#L111-L123)

## `HistoryEntry.cleanup`

```python
def cleanup(self) -> None
```

[Source](../../../../backend/state.py#L125-L131)

## `SnapshotBranch.width`

```python
def width(self) -> int
```

[Source](../../../../backend/state.py#L149-L150) · [Call site in test_v110.py](../../../../backend/tests/test_v110.py#L62)

## `SnapshotBranch.height`

```python
def height(self) -> int
```

[Source](../../../../backend/state.py#L153-L154)

## `SnapshotBranch.channels`

```python
def channels(self) -> int
```

[Source](../../../../backend/state.py#L157-L158)

## `SnapshotBranch.summary`

```python
def summary(self) -> dict[str, Any]
```

[Source](../../../../backend/state.py#L160-L173) · [Call site in test_v5.py](../../../../backend/tests/test_v5.py#L45)

## `SnapshotBranch.cleanup`

```python
def cleanup(self) -> None
```

[Source](../../../../backend/state.py#L175-L176)

## `Document._bump_revision`

```python
def _bump_revision(self) -> None
```

[Source](../../../../backend/state.py#L205-L208)

## `Document.bump_mask_revision`

```python
def bump_mask_revision(self) -> None
```

[Source](../../../../backend/state.py#L210-L212)

## `Document._sync_mmap_cache`

```python
def _sync_mmap_cache(self) -> None
```

[Source](../../../../backend/state.py#L214-L225)

## `Document.__post_init__`

```python
def __post_init__(self) -> None
```

[Source](../../../../backend/state.py#L227-L235)

## `Document.height`

```python
def height(self) -> int
```

[Source](../../../../backend/state.py#L238-L239)

## `Document.width`

```python
def width(self) -> int
```

[Source](../../../../backend/state.py#L242-L243) · [Call site in test_v110.py](../../../../backend/tests/test_v110.py#L62)

## `Document.channels`

```python
def channels(self) -> int
```

[Source](../../../../backend/state.py#L246-L247)

## `Document.has_active_mask`

```python
def has_active_mask(self) -> bool
```

[Source](../../../../backend/state.py#L250-L251)

## `Document.refresh_auto_stf`

```python
def refresh_auto_stf(self) -> dict[str, list[float]]
```

> Recompute Auto-STF parameters from the current image data.

[Source](../../../../backend/state.py#L253-L256)

## `Document.resolve_parametric_mask`

```python
def resolve_parametric_mask(self) -> np.ndarray | None
```

> Rasterize or retrieve cached 2D float32 mask for self.mask_spec.

[Source](../../../../backend/state.py#L258-L272)

## `Document.push_history`

```python
def push_history( self, label: str, params: dict[str, Any], new_data: np.ndarray, op: str = "", mask_snapshot: np.ndarray | None = None, mask_inverted: bool = False, mask_spec: dict[str, Any] | None = None, ) -> None
```

> Commit new image state and maintain bounded undo/redo history.

[Source](../../../../backend/state.py#L274-L309) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L114)

## `Document.export_recipe`

```python
def export_recipe(self) -> dict[str, Any]
```

> Export current active enabled history chain as a replayable CLI/UI recipe JSON.

[Source](../../../../backend/state.py#L311-L325)

## `Document.replay_pipeline`

```python
def replay_pipeline(self) -> None
```

> Re-execute all enabled steps from history[0] so earlier edits/toggles propagate downstream.

[Source](../../../../backend/state.py#L327-L355) · [Call site in test_v90.py](../../../../backend/tests/test_v90.py#L330)

## `Document.toggle_step`

```python
def toggle_step(self, index: int) -> bool
```

> Mute/unmute a step >= 1 and recompute all downstream snapshots.

[Source](../../../../backend/state.py#L357-L365)

## `Document.edit_step`

```python
def edit_step(self, index: int, new_params: dict[str, Any]) -> bool
```

> Update parameters of an earlier step and recompute all downstream snapshots.

[Source](../../../../backend/state.py#L367-L376)

## `Document.delete_step`

```python
def delete_step(self, index: int) -> bool
```

> Delete a step >= 1 and recompute downstream snapshots.

[Source](../../../../backend/state.py#L378-L386)

## `Document.create_snapshot`

```python
def create_snapshot( self, name: str | None = None, viewport_adjust: dict[str, float] | None = None, ) -> SnapshotBranch
```

> Save a non-destructive virtual copy / snapshot branch of the current state.

[Source](../../../../backend/state.py#L388-L421)

## `Document.get_snapshot`

```python
def get_snapshot(self, snap_id: str) -> SnapshotBranch
```

[Source](../../../../backend/state.py#L423-L427)

## `Document.restore_snapshot`

```python
def restore_snapshot(self, snap_id: str) -> SnapshotBranch
```

> Switch current document state to the target snapshot branch.

[Source](../../../../backend/state.py#L429-L441)

## `Document.delete_snapshot`

```python
def delete_snapshot(self, snap_id: str) -> bool
```

[Source](../../../../backend/state.py#L443-L449)

## `Document.get_version_data`

```python
def get_version_data(self, version: str = "current") -> np.ndarray
```

> Return image array for 'current', 'previous', 'initial', or 'snap:<id>'.

[Source](../../../../backend/state.py#L451-L461)

## `Document.undo`

```python
def undo(self) -> bool
```

[Source](../../../../backend/state.py#L463-L470) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L123)

## `Document.redo`

```python
def redo(self) -> bool
```

[Source](../../../../backend/state.py#L472-L479)

## `Document.jump_history`

```python
def jump_history(self, index: int) -> bool
```

[Source](../../../../backend/state.py#L481-L487)

## `Document.cleanup_all`

```python
def cleanup_all(self) -> None
```

[Source](../../../../backend/state.py#L489-L500)

## `Document.summary`

```python
def summary(self) -> dict[str, Any]
```

[Source](../../../../backend/state.py#L502-L563) · [Call site in test_v5.py](../../../../backend/tests/test_v5.py#L45)

## `WorkspaceState.__init__`

```python
def __init__(self) -> None
```

[Source](../../../../backend/state.py#L569-L571)

## `WorkspaceState.cache_stats`

```python
def cache_stats(self) -> dict[str, Any]
```

[Source](../../../../backend/state.py#L573-L601) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L120)

## `WorkspaceState.create_document`

```python
def create_document( self, name: str, data: np.ndarray, header: dict[str, Any] | None = None, stf_enabled: bool = True, stf_linked: bool = True, source_path: str | None = None, raw_bytes_for_redecode: bytes | None = None, ) -> Document
```

[Source](../../../../backend/state.py#L603-L633) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L113) · [Call site in test_v90.py](../../../../backend/tests/test_v90.py#L97)

## `WorkspaceState.get_doc`

```python
def get_doc(self, doc_id: str) -> Document
```

[Source](../../../../backend/state.py#L635-L639) · [Call site in test_v45.py](../../../../backend/tests/test_v45.py#L167) · [Call site in test_v90.py](../../../../backend/tests/test_v90.py#L311)

## `WorkspaceState.delete_doc`

```python
def delete_doc(self, doc_id: str) -> None
```

[Source](../../../../backend/state.py#L641-L652) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L126) · [Call site in test_v90.py](../../../../backend/tests/test_v90.py#L130)

## `WorkspaceState.resolve_mask`

```python
def resolve_mask(self, doc: Document) -> np.ndarray | None
```

> Return active 2D float32 mask array matching doc's dimensions, or None.

[Source](../../../../backend/state.py#L654-L676)

## `WorkspaceState.apply_with_mask`

```python
def apply_with_mask( self, doc: Document, label: str, params: dict[str, Any], new_data: np.ndarray, respect_mask: bool = True, op: str = "", ) -> Document
```

> Blend new_data with doc.data if a mask is active (exact 0-delta outside mask), then push to history.

[Source](../../../../backend/state.py#L678-L717)
