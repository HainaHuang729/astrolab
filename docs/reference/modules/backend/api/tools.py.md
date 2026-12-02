# AstroLab reference for `backend/api/tools.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/tools.py)

## `run_benchmark_endpoint`

```python
def run_benchmark_endpoint() -> dict[str, Any]
```

> Execute the 10-check ground-truth scientific calibration benchmark.

[Source](../../../../../backend/api/tools.py#L90-L92)

## `blink_inspect_files`

```python
async def blink_inspect_files(files: list[UploadFile] = File(...)) -> dict[str, Any]
```

> Decode uploaded frames into Auto-STF PNG previews + SubframeSelector metrics for Blink.

[Source](../../../../../backend/api/tools.py#L96-L122)

## `get_astrometry_catalog`

```python
def get_astrometry_catalog(catalog: str | None = Query(default=None)) -> dict[str, Any]
```

Implementation excerpt

~~~python
cats = [c for c in catalog.split(",") if c.strip()] if catalog else None
return {
    "summary": catalog_summary(),
    "objects": get_dso_catalog(cats),
…
~~~

[Source](../../../../../backend/api/tools.py#L126-L131)

## `solve_doc_astrometry`

```python
def solve_doc_astrometry(req: AstrometrySolveRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L135-L159)

## `get_doc_annotations`

```python
def get_doc_annotations( doc_id: str, grid: bool = Query(default=True), dso: bool = Query(default=True), stars: bool = Query(default=True), catalogs: str | None = Query(default=None), compass: bool = Query(default=True), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L163-L185)

## `query_gaia_for_doc`

```python
def query_gaia_for_doc(doc_id: str, radius_deg: float = Query(default=0.8)) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L189-L198)

## `stitch_mosaic_upload`

```python
async def stitch_mosaic_upload( panels: list[UploadFile] = File(...), feather_px: int = Form(default=48), match_gradients: bool = Form(default=True), blend_mode: str = Form(default="feather"), output_name: str = Form(default="Mosaic_Stitched.fits"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
decoded: list[tuple[str, Any]] = []
for f in panels:
    raw = await f.read()
    if not raw:
…
~~~

[Source](../../../../../backend/api/tools.py#L202-L231)

## `run_mosaic_demo`

```python
def run_mosaic_demo( feather_px: int = Query(default=48), match_gradients: bool = Query(default=True), blend_mode: str = Query(default="feather"), ) -> dict[str, Any]
```

> Generate 2 overlapping synthetic panels and stitch them into a seamless wide-field mosaic.

[Source](../../../../../backend/api/tools.py#L235-L256)

## `run_batch_container`

```python
def run_batch_container(req: BatchApplyRequest) -> dict[str, Any]
```

> Apply a processing recipe sequence to multiple open documents in one batch container.

[Source](../../../../../backend/api/tools.py#L265-L296)

## `compose_hdr_docs`

```python
def compose_hdr_docs(req: HDRComposeRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
if len(req.doc_ids) < 2:
    raise HTTPException(status_code=400, detail="HDRComposition 至少需要 2 个已打开的图像文档")
frames = []
hdr0: dict[str, Any] = {}
…
~~~

[Source](../../../../../backend/api/tools.py#L307-L337)

## `run_hdr_demo`

```python
def run_hdr_demo() -> dict[str, Any]
```

Implementation excerpt

~~~python
long_exp, short_exp, _ = generate_synthetic_hdr_pair()
d_long = workspace.create_document("M42_Long_Clipped.fits", long_exp, stf_enabled=True, stf_linked=True)
d_short = workspace.create_document("M42_Short_Core.fits", short_exp, stf_enabled=True, stf_linked=True)
out, info = hdr_composition([long_exp, short_exp], exposures=[300.0, 75.0])
…
~~~

[Source](../../../../../backend/api/tools.py#L341-L357)

## `align_comet_docs`

```python
def align_comet_docs(req: CometAlignRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
if len(req.doc_ids) < 3:
    raise HTTPException(status_code=400, detail="CometAlignment 至少需要 3 帧")
frames = []
for did in req.doc_ids:
…
~~~

[Source](../../../../../backend/api/tools.py#L369-L395)

## `run_comet_demo`

```python
def run_comet_demo() -> dict[str, Any]
```

Implementation excerpt

~~~python
frames, true_pos, _ = generate_synthetic_comet_sequence()
res = comet_alignment(
    frames,
    start_xy=true_pos[0],
…
~~~

[Source](../../../../../backend/api/tools.py#L399-L415)

## `run_dynamic_align`

```python
def run_dynamic_align(req: DynamicAlignRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    tgt = workspace.get_doc(req.target_doc_id)
    ref = workspace.get_doc(req.reference_doc_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L427-L445)

## `measure_sky_distance`

```python
def measure_sky_distance(req: MeasureRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L457-L487)

## `get_system_cache_stats`

```python
def get_system_cache_stats() -> dict[str, Any]
```

Implementation excerpt

~~~python
return workspace.cache_stats()
~~~

[Source](../../../../../backend/api/tools.py#L491-L492)

## `run_aberration_inspector_api`

```python
def run_aberration_inspector_api(doc_id: str, tile_size: int = Query(default=128, ge=32, le=256)) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L496-L510)

## `get_tilt_heatmap_api`

```python
def get_tilt_heatmap_api(doc_id: str) -> Response
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L514-L520)

## `get_smart_advisor_api`

```python
def get_smart_advisor_api(doc_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L524-L529)

## `get_ai_status_api`

```python
def get_ai_status_api() -> dict[str, Any]
```

Implementation excerpt

~~~python
return get_onnx_runtime_info()
~~~

[Source](../../../../../backend/api/tools.py#L533-L534)

## `upload_onnx_model_api`

```python
async def upload_onnx_model_api(file: UploadFile = File(...)) -> dict[str, Any]
```

Implementation excerpt

~~~python
raw = await file.read()
try:
    meta = save_onnx_model(file.filename or "model.onnx", raw)
except Exception as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L538-L544)

## `delete_onnx_model_api`

```python
def delete_onnx_model_api(model_name: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    res = delete_onnx_model(model_name)
except FileNotFoundError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L562-L569)

## `run_ai_api`

```python
def run_ai_api(req: AIRunRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L573-L614)

## `run_star_align_api`

```python
def run_star_align_api(req: StarAlignRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    tgt = workspace.get_doc(req.target_doc_id)
    ref = workspace.get_doc(req.reference_doc_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L624-L641)

## `run_nsg_api`

```python
def run_nsg_api(req: NSGRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    tgt = workspace.get_doc(req.target_doc_id)
    ref = workspace.get_doc(req.reference_doc_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L651-L669)

## `inspect_blink_local`

```python
def inspect_blink_local(req: LocalBlinkRequest) -> dict[str, Any]
```

> Inspect all frames inside a local macOS directory for Blink without browser uploads.

[Source](../../../../../backend/api/tools.py#L677-L702)

## `get_catalog_db_stats_api`

```python
def get_catalog_db_stats_api() -> dict[str, Any]
```

Implementation excerpt

~~~python
return get_catalog_db_stats()
~~~

[Source](../../../../../backend/api/tools.py#L706-L707)

## `query_catalog_db_cone_api`

```python
def query_catalog_db_cone_api( ra_deg: float = Query(...), dec_deg: float = Query(...), radius_deg: float = Query(default=2.0, ge=0.05, le=45.0), max_mag: float = Query(default=16.0), limit: int = Query(default=200, ge=1, le=2000), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
stars = query_stars_cone(ra_deg, dec_deg, radius_deg=radius_deg, max_mag=max_mag, limit=limit)
return {"count": len(stars), "stars": stars}
~~~

[Source](../../../../../backend/api/tools.py#L711-L719)

## `import_catalog_csv_text_api`

```python
def import_catalog_csv_text_api(req: ImportCsvTextRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    res = import_custom_csv(req.csv_text, catalog_name=req.catalog_name, kind=req.kind)
except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L729-L735)

## `import_catalog_csv_file_api`

```python
async def import_catalog_csv_file_api( file: UploadFile = File(...), catalog_name: str = Form(default="custom"), kind: str = Form(default="stars"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
raw = await file.read()
try:
    text = raw.decode("utf-8-sig")
except UnicodeDecodeError:
…
~~~

[Source](../../../../../backend/api/tools.py#L739-L754)

## `clear_custom_catalog_api`

```python
def clear_custom_catalog_api(catalog_name: str = Query(default="custom")) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    res = clear_custom_catalog(catalog_name=catalog_name)
except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L758-L764)

## `get_system_accel_api`

```python
def get_system_accel_api() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {**get_accel_info(), "cache": workspace.cache_stats()}
~~~

[Source](../../../../../backend/api/tools.py#L768-L769)

## `pick_system_path_api`

```python
def pick_system_path_api(req: PickPathRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    return pick_local_path_macos(mode=req.mode, prompt=req.prompt)
except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc
~~~

[Source](../../../../../backend/api/tools.py#L778-L782)

## `build_macos_app_api`

```python
def build_macos_app_api(req: BuildAppRequest | None = None) -> dict[str, Any]
```

Implementation excerpt

~~~python
cfg = req or BuildAppRequest()
return build_macos_app(output_dir=cfg.output_dir, app_name=cfg.app_name)
~~~

[Source](../../../../../backend/api/tools.py#L791-L793)

## `export_blink_timelapse_api`

```python
def export_blink_timelapse_api(req: BlinkTimelapseRequest) -> Response
```

Implementation excerpt

~~~python
frames_arr = []
if req.paths:
    for p_str in req.paths:
        p = Path(p_str).expanduser().resolve()
…
~~~

[Source](../../../../../backend/api/tools.py#L806-L839)

## `run_spfc_api`

```python
def run_spfc_api(req: SPFCRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L851-L874)

## `list_mgc_surveys_api`

```python
def list_mgc_surveys_api() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {"surveys": SURVEY_PRESETS}
~~~

[Source](../../../../../backend/api/tools.py#L878-L879)

## `run_mgc_api`

```python
def run_mgc_api(req: MGCRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L894-L953)

## `run_continuum_blend_api`

```python
def run_continuum_blend_api(req: ContinuumBlendRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    rgb_doc = workspace.get_doc(req.rgb_doc_id)
    ha_doc = workspace.get_doc(req.ha_doc_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L968-L1008)

## `run_image_blend_api`

```python
def run_image_blend_api(req: ImageBlendRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    base_doc = workspace.get_doc(req.base_doc_id)
    top_doc = workspace.get_doc(req.blend_doc_id)
except KeyError as exc:
…
~~~

[Source](../../../../../backend/api/tools.py#L1022-L1055)

## `star_psf_probe_api`

```python
def star_psf_probe_api(req: StarProbeRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    doc = workspace.get_doc(req.doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L1066-L1071)

## `get_ai_model_hub_api`

```python
def get_ai_model_hub_api() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {"hub": OPEN_SOURCE_MODEL_HUB, "status": get_onnx_runtime_info()}
~~~

[Source](../../../../../backend/api/tools.py#L1075-L1076)

## `download_onnx_model_api`

```python
def download_onnx_model_api(req: DownloadModelRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    res = download_onnx_model(model_id=req.model_id, url=req.url, filename=req.filename)
except Exception as exc:
    raise HTTPException(status_code=400, detail=f"开源模型下载/加载失败: {exc}") from exc
…
~~~

[Source](../../../../../backend/api/tools.py#L1086-L1091)
