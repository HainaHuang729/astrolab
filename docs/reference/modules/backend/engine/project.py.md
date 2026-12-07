# AstroLab reference for `backend/engine/project.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/project.py)

## `_encode_npy`

```python
def _encode_npy(arr: np.ndarray) -> bytes
```

[Source](../../../../../backend/engine/project.py#L16-L19)

## `_decode_npy`

```python
def _decode_npy(raw: bytes) -> np.ndarray
```

[Source](../../../../../backend/engine/project.py#L22-L24)

## `save_project_bytes`

```python
def save_project_bytes(doc: Document) -> bytes
```

> Serialize a Document's initial frame, header, STF, parametric/raster masks, history, and snapshots into `.astrolab` ZIP.

[Source](../../../../../backend/engine/project.py#L27-L92) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L213)

## `load_project_bytes`

```python
def load_project_bytes(raw: bytes, workspace_registry: Any) -> Document
```

> Restore a `.astrolab` archive into the WorkspaceState by replaying registered operations, masks, and snapshots.

[Source](../../../../../backend/engine/project.py#L95-L193) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L184)
