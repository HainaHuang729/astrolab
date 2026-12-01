# AstroLab reference for `backend/api/documents.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/documents.py)

## `_get_doc_or_404`

```python
def _get_doc_or_404(doc_id: str)
```

Implementation excerpt

~~~python
try:
    return workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
~~~

[Source](../../../../../backend/api/documents.py#L47-L51)

## `list_documents`

```python
def list_documents() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {"documents": [d.summary() for d in workspace.documents.values()]}
~~~

[Source](../../../../../backend/api/documents.py#L55-L56)

## `upload_document`

```python
async def upload_document( file: UploadFile = File(...), raw_mode: str = Form(default="astro_linear"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
raw = await file.read()
filename = file.filename or "untitled.fits"
ext = os.path.splitext(filename)[1].lower()
try:
…
~~~

[Source](../../../../../backend/api/documents.py#L60-L79)

## `switch_document_raw_mode`

```python
def switch_document_raw_mode(doc_id: str, req: RawModeSwitchRequest) -> dict[str, Any]
```

> Re-decode an already opened camera RAW document in astro_linear, photo_wb, or cfa mode.

[Source](../../../../../backend/api/documents.py#L87-L121)

## `create_demo_document`

```python
def create_demo_document(sample: Literal["nebula", "m51"] = "nebula") -> dict[str, Any]
```

Implementation excerpt

~~~python
if sample == "m51":
    from backend.engine.demo import create_m51_demo

    return {"sample": sample, "document": create_m51_demo().summary()}
…
~~~

[Source](../../../../../backend/api/documents.py#L125-L138)

## `get_document`

```python
def get_document(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
hist = compute_histogram(doc.data)
return {"document": doc.summary(), "header": doc.header, "stats": hist["stats"]}
~~~

[Source](../../../../../backend/api/documents.py#L142-L145)

## `get_document_quality`

```python
def get_document_quality(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
from backend.engine.denoise_sharpen import measure_psf_moffat, noise_evaluation

doc = _get_doc_or_404(doc_id)
quality = measure_subframe_quality(doc.data)
…
~~~

[Source](../../../../../backend/api/documents.py#L149-L167)

## `save_document_project`

```python
def save_document_project(doc_id: str) -> Response
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
raw = save_project_bytes(doc)
base = doc.name.rsplit(".", 1)[0]
headers = attachment_headers(f"{base}.astrolab")
…
~~~

[Source](../../../../../backend/api/documents.py#L171-L176)

## `load_document_project`

```python
async def load_document_project(file: UploadFile = File(...)) -> dict[str, Any]
```

Implementation excerpt

~~~python
raw = await file.read()
try:
    doc = load_project_bytes(raw, workspace)
except Exception as exc:
…
~~~

[Source](../../../../../backend/api/documents.py#L180-L186)

## `get_document_recipe`

```python
def get_document_recipe(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
return doc.export_recipe()
~~~

[Source](../../../../../backend/api/documents.py#L190-L192)

## `delete_document`

```python
def delete_document(doc_id: str) -> dict[str, str]
```

Implementation excerpt

~~~python
_get_doc_or_404(doc_id)
workspace.delete_doc(doc_id)
return {"deleted": doc_id}
~~~

[Source](../../../../../backend/api/documents.py#L196-L199)

## `duplicate_document`

```python
def duplicate_document(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
src = _get_doc_or_404(doc_id)
clone = workspace.create_document(
    name=f"{src.name}_copy",
    data=src.data.copy(),
…
~~~

[Source](../../../../../backend/api/documents.py#L203-L212)

## `undo_document`

```python
def undo_document(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
ok = doc.undo()
if doc.stf_enabled:
    doc.refresh_auto_stf()
…
~~~

[Source](../../../../../backend/api/documents.py#L216-L221)

## `redo_document`

```python
def redo_document(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
ok = doc.redo()
if doc.stf_enabled:
    doc.refresh_auto_stf()
…
~~~

[Source](../../../../../backend/api/documents.py#L225-L230)

## `jump_history`

```python
def jump_history(doc_id: str, index: int) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if not doc.jump_history(index):
    raise HTTPException(status_code=400, detail="无效的历史索引")
if doc.stf_enabled:
…
~~~

[Source](../../../../../backend/api/documents.py#L234-L240)

## `toggle_history_step`

```python
def toggle_history_step(doc_id: str, index: int) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if not doc.toggle_step(index):
    raise HTTPException(status_code=400, detail="该历史节点不支持非破坏式切换")
if doc.stf_enabled:
…
~~~

[Source](../../../../../backend/api/documents.py#L244-L250)

## `edit_history_step`

```python
def edit_history_step(doc_id: str, index: int, body: dict[str, Any]) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
params = body.get("params")
if not isinstance(params, dict):
    raise HTTPException(status_code=400, detail="参数格式错误")
…
~~~

[Source](../../../../../backend/api/documents.py#L254-L266)

## `delete_history_step`

```python
def delete_history_step(doc_id: str, index: int) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if not doc.delete_step(index):
    raise HTTPException(status_code=400, detail="无法删除原始图像节点")
if doc.stf_enabled:
…
~~~

[Source](../../../../../backend/api/documents.py#L270-L276)

## `get_pyramid_info`

```python
def get_pyramid_info( doc_id: str, version: str = Query(default="current"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
try:
    arr = doc.get_version_data(version)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/documents.py#L283-L306)

## `get_webgl_base_texture`

```python
def get_webgl_base_texture( doc_id: str, version: str = Query(default="current"), max_dim: int = Query(default=2048, ge=256, le=4096), include_mask: int = Query(default=1), ) -> Response
```

> Return little-endian IEEE-754 RGBA16F binary overview buffer for instant WebGL2 shader rendering.

[Source](../../../../../backend/api/documents.py#L310-L345)

## `get_webgl_pyramid_tile`

```python
def get_webgl_pyramid_tile( doc_id: str, level: int, tx: int, ty: int, version: str = Query(default="current"), include_mask: int = Query(default=1), ) -> Response
```

> Return little-endian RGBA16F tile (up to 512x512) at pyramid `level` (0 = full 1:1 native pixels).

[Source](../../../../../backend/api/documents.py#L349-L386)

## `list_document_snapshots`

```python
def list_document_snapshots(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
return {"snapshots": [s.summary() for s in doc.snapshots]}
~~~

[Source](../../../../../backend/api/documents.py#L406-L408)

## `create_document_snapshot`

```python
def create_document_snapshot(doc_id: str, req: SnapshotCreateRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
snap = doc.create_snapshot(name=req.name, viewport_adjust=req.viewport_adjust)
return {"snapshot": snap.summary(), "document": doc.summary()}
~~~

[Source](../../../../../backend/api/documents.py#L412-L415)

## `restore_document_snapshot`

```python
def restore_document_snapshot(doc_id: str, snap_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
try:
    snap = doc.restore_snapshot(snap_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/documents.py#L419-L425)

## `fork_snapshot_as_document`

```python
def fork_snapshot_as_document(doc_id: str, snap_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
try:
    snap = doc.get_snapshot(snap_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/documents.py#L429-L444)

## `delete_document_snapshot`

```python
def delete_document_snapshot(doc_id: str, snap_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if not doc.delete_snapshot(snap_id):
    raise HTTPException(status_code=404, detail=f"快照不存在: {snap_id}")
return {"deleted": snap_id, "document": doc.summary()}
~~~

[Source](../../../../../backend/api/documents.py#L448-L452)

## `batch_export_snapshots`

```python
def batch_export_snapshots(doc_id: str, req: SnapshotBatchExportRequest) -> Response
```

> Export selected (or all) virtual snapshot branches into a single ZIP bundle.

[Source](../../../../../backend/api/documents.py#L456-L491)

## `get_preview`

```python
def get_preview( doc_id: str, stf: int | None = Query(default=None), version: str = Query(default="current"), show_mask: int | None = Query(default=None), max_dim: int = Query(default=1600, ge=64, le=4096), ) -> Response
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
try:
    arr = doc.get_version_data(version)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/documents.py#L498-L532)

## `get_histogram`

```python
def get_histogram( doc_id: str, bins: int = Query(default=256, ge=32, le=512), x_min: float = Query(default=0.0, ge=0.0, lt=1.0), x_max: float = Query(default=1.0, gt=0.0, le=1.0), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
return compute_histogram(doc.data, bins=bins, x_min=x_min, x_max=x_max)
~~~

[Source](../../../../../backend/api/documents.py#L536-L543)

## `probe_pixel`

```python
def probe_pixel(doc_id: str, x: int = Query(...), y: int = Query(...)) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if x < 0 or x >= doc.width or y < 0 or y >= doc.height:
    return {"in_bounds": False, "x": x, "y": y}
px = doc.data[y, x]
…
~~~

[Source](../../../../../backend/api/documents.py#L547-L570)

## `update_stf`

```python
def update_stf(doc_id: str, body: STFUpdateRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
if body.enabled is not None:
    doc.stf_enabled = body.enabled
if body.linked is not None:
…
~~~

[Source](../../../../../backend/api/documents.py#L574-L589)

## `bake_stf`

```python
def bake_stf(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
stretched = apply_stf_params(doc.data, doc.stf_params)
workspace.apply_with_mask(
    doc,
…
~~~

[Source](../../../../../backend/api/documents.py#L593-L605)

## `export_document`

```python
def export_document( doc_id: str, fmt: str = Query(default="fits"), apply_stf: bool = Query(default=False), icc_profile: str = Query(default="srgb"), ) -> Response
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
try:
    raw, media_type, ext = export_image_bytes(
        doc.data,
…
~~~

[Source](../../../../../backend/api/documents.py#L609-L630)

## `get_document_header`

```python
def get_document_header(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
return {"doc_id": doc.id, "header": dict(doc.header)}
~~~

[Source](../../../../../backend/api/documents.py#L639-L641)

## `update_document_header`

```python
def update_document_header(doc_id: str, req: HeaderEditRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _get_doc_or_404(doc_id)
for k in req.delete_keys:
    doc.header.pop(str(k).strip().upper(), None)
for k, v in req.set_keys.items():
…
~~~

[Source](../../../../../backend/api/documents.py#L645-L653)

## `open_local_document`

```python
def open_local_document(req: LocalPathRequest) -> dict[str, Any]
```

> Open an image file directly from macOS local disk without browser upload copy.

[Source](../../../../../backend/api/documents.py#L662-L678)

## `scan_local_directory`

```python
def scan_local_directory(req: ScanDirRequest) -> dict[str, Any]
```

> List supported astrophotography files inside a local macOS directory.

[Source](../../../../../backend/api/documents.py#L686-L696)

## `export_annotated_document`

```python
def export_annotated_document( doc_id: str, catalogs: str | None = Query(default=None), grid: bool = Query(default=True), stars: bool = Query(default=True), compass: bool = Query(default=True), nameplate: bool = Query(default=False), title: str | None = Query(default=None), subtitle: str | None = Query(default=None), ) -> Response
```

Implementation excerpt

~~~python
from backend.engine.astrometry import render_annotated_png

doc = _get_doc_or_404(doc_id)
cat_list = [c.strip() for c in catalogs.split(",") if c.strip()] if catalogs is not None else None
…
~~~

[Source](../../../../../backend/api/documents.py#L700-L729)
