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

[Source](../../../../../backend/api/tools.py#L126-L131)

## `solve_doc_astrometry`

```python
def solve_doc_astrometry(req: AstrometrySolveRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L135-L159)

## `get_doc_annotations`

```python
def get_doc_annotations( doc_id: str, grid: bool = Query(default=True), dso: bool = Query(default=True), stars: bool = Query(default=True), catalogs: str | None = Query(default=None), compass: bool = Query(default=True), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L163-L185)

## `query_gaia_for_doc`

```python
def query_gaia_for_doc(doc_id: str, radius_deg: float = Query(default=0.8)) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L189-L198)

## `stitch_mosaic_upload`

```python
async def stitch_mosaic_upload( panels: list[UploadFile] = File(...), feather_px: int = Form(default=48), match_gradients: bool = Form(default=True), blend_mode: str = Form(default="feather"), output_name: str = Form(default="Mosaic_Stitched.fits"), ) -> dict[str, Any]
```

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

[Source](../../../../../backend/api/tools.py#L307-L337)

## `run_hdr_demo`

```python
def run_hdr_demo() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L341-L357)

## `align_comet_docs`

```python
def align_comet_docs(req: CometAlignRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L369-L395)

## `run_comet_demo`

```python
def run_comet_demo() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L399-L415)

## `run_dynamic_align`

```python
def run_dynamic_align(req: DynamicAlignRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L427-L445)

## `measure_sky_distance`

```python
def measure_sky_distance(req: MeasureRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L457-L487)

## `get_system_cache_stats`

```python
def get_system_cache_stats() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L491-L492)

## `run_aberration_inspector_api`

```python
def run_aberration_inspector_api(doc_id: str, tile_size: int = Query(default=128, ge=32, le=256)) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L496-L510)

## `get_tilt_heatmap_api`

```python
def get_tilt_heatmap_api(doc_id: str) -> Response
```

[Source](../../../../../backend/api/tools.py#L514-L520)

## `get_smart_advisor_api`

```python
def get_smart_advisor_api(doc_id: str) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L524-L529)

## `get_ai_status_api`

```python
def get_ai_status_api() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L533-L534)

## `upload_onnx_model_api`

```python
async def upload_onnx_model_api(file: UploadFile = File(...)) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L538-L544)

## `delete_onnx_model_api`

```python
def delete_onnx_model_api(model_name: str) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L565-L572)

## `run_ai_api`

```python
def run_ai_api(req: AIRunRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L576-L620)

## `run_star_align_api`

```python
def run_star_align_api(req: StarAlignRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L630-L647)

## `run_nsg_api`

```python
def run_nsg_api(req: NSGRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L657-L675)

## `inspect_blink_local`

```python
def inspect_blink_local(req: LocalBlinkRequest) -> dict[str, Any]
```

> Inspect all frames inside a local macOS directory for Blink without browser uploads.

[Source](../../../../../backend/api/tools.py#L683-L708)

## `get_catalog_db_stats_api`

```python
def get_catalog_db_stats_api() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L712-L713)

## `query_catalog_db_cone_api`

```python
def query_catalog_db_cone_api( ra_deg: float = Query(...), dec_deg: float = Query(...), radius_deg: float = Query(default=2.0, ge=0.05, le=45.0), max_mag: float = Query(default=16.0), limit: int = Query(default=200, ge=1, le=2000), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L717-L725)

## `import_catalog_csv_text_api`

```python
def import_catalog_csv_text_api(req: ImportCsvTextRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L735-L741)

## `import_catalog_csv_file_api`

```python
async def import_catalog_csv_file_api( file: UploadFile = File(...), catalog_name: str = Form(default="custom"), kind: str = Form(default="stars"), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L745-L760)

## `clear_custom_catalog_api`

```python
def clear_custom_catalog_api(catalog_name: str = Query(default="custom")) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L764-L770)

## `get_system_accel_api`

```python
def get_system_accel_api() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L774-L775)

## `pick_system_path_api`

```python
def pick_system_path_api(req: PickPathRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L784-L788)

## `build_macos_app_api`

```python
def build_macos_app_api(req: BuildAppRequest | None = None) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L797-L799)

## `export_blink_timelapse_api`

```python
def export_blink_timelapse_api(req: BlinkTimelapseRequest) -> Response
```

[Source](../../../../../backend/api/tools.py#L812-L845)

## `run_spfc_api`

```python
def run_spfc_api(req: SPFCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L857-L880)

## `list_mgc_surveys_api`

```python
def list_mgc_surveys_api() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L884-L885)

## `run_mgc_api`

```python
def run_mgc_api(req: MGCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L900-L959)

## `run_continuum_blend_api`

```python
def run_continuum_blend_api(req: ContinuumBlendRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L974-L1014)

## `run_image_blend_api`

```python
def run_image_blend_api(req: ImageBlendRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L1028-L1061)

## `star_psf_probe_api`

```python
def star_psf_probe_api(req: StarProbeRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L1072-L1077)

## `get_ai_model_hub_api`

```python
def get_ai_model_hub_api() -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L1081-L1082)

## `download_onnx_model_api`

```python
def download_onnx_model_api(req: DownloadModelRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/tools.py#L1092-L1097)
