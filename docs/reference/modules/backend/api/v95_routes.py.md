# AstroLab reference for `backend/api/v95_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v95_routes.py)

## `stack_lucky_imaging_upload`

```python
async def stack_lucky_imaging_upload( files: list[UploadFile] = File(...), keep_fraction: float = Form(default=0.35), ap_size: int = Form(default=48), denoise_sigma: float = Form(default=0.75), rgb_align: bool = Form(default=True), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
from backend.engine.io_handler import load_image_bytes

frames: list[np.ndarray] = []
source_pixel_depth = None
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L65-L118)

## `run_lucky_imaging_demo`

```python
def run_lucky_imaging_demo(keep_fraction: float = 0.30, ap_size: int = 40) -> dict[str, Any]
```

Implementation excerpt

~~~python
rng = np.random.default_rng(95)
h, w = 160, 160
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
r_disk = np.hypot((xx - 80.0) / 56.0, (yy - 80.0) / 52.0)
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L122-L148)

## `stack_starscape_upload`

```python
async def stack_starscape_upload( files: list[UploadFile] = File(...), feather_px: float = Form(default=12.0), horizon_bias: float = Form(default=0.0), sigma_clip: float = Form(default=2.6), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
from backend.engine.io_handler import load_image_bytes

frames = []
for uf in files:
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L152-L182)

## `stack_starscape_from_docs`

```python
def stack_starscape_from_docs(req: StarscapeDocsRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
if len(req.doc_ids) < 2:
    raise HTTPException(status_code=400, detail="请至少选择 2 个已打开的星野图像文档")
frames = [workspace.get_doc(did).data for did in req.doc_ids]
fused, info = run_sky_ground_dual_stack(
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L186-L203)

## `run_starscape_dual_stack_demo`

```python
def run_starscape_dual_stack_demo() -> dict[str, Any]
```

Implementation excerpt

~~~python
rng = np.random.default_rng(2026)
h, w = 200, 280
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
horizon_true = 128.0 + 8.0 * np.sin(xx[0] * 0.035)
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L207-L236)

## `run_dynamic_palette_mix`

```python
def run_dynamic_palette_mix(req: DynamicPaletteRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
if req.doc_id:
    doc = workspace.get_doc(req.doc_id)
    if doc.channels < 3:
        raise HTTPException(status_code=400, detail="单文档动态调色板需要 RGB 三通道窄带图像")
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L240-L274)

## `list_offline_gaia_packs`

```python
def list_offline_gaia_packs() -> dict[str, Any]
```

Implementation excerpt

~~~python
mgr = GaiaRegionalPackManager(GAIA_PACK_DIR)
return {"packs": mgr.list_packs()}
~~~

[Source](../../../../../backend/api/v95_routes.py#L278-L280)

## `install_offline_gaia_pack`

```python
def install_offline_gaia_pack(req: GaiaPackInstallRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
mgr = GaiaRegionalPackManager(GAIA_PACK_DIR)
try:
    res = mgr.generate_offline_seed_pack(req.pack_id, star_count=req.star_count)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/v95_routes.py#L284-L290)

## `run_v95_benchmarks_endpoint`

```python
def run_v95_benchmarks_endpoint() -> dict[str, Any]
```

Implementation excerpt

~~~python
checks = run_v95_benchmark_checks()
passed = sum(1 for c in checks if c["passed"])
return {"total": len(checks), "passed": passed, "checks": checks}
~~~

[Source](../../../../../backend/api/v95_routes.py#L294-L297)
