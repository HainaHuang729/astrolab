# AstroLab reference for `backend/api/v95_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v95_routes.py)

## `stack_lucky_imaging_upload`

```python
async def stack_lucky_imaging_upload( files: list[UploadFile] = File(...), keep_fraction: float = Form(default=0.35), ap_size: int = Form(default=48), denoise_sigma: float = Form(default=0.75), rgb_align: bool = Form(default=True), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L84-L137)

## `run_lucky_imaging_demo`

```python
def run_lucky_imaging_demo(keep_fraction: float = 0.30, ap_size: int = 40) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L141-L167)

## `stack_starscape_upload`

```python
async def stack_starscape_upload( files: list[UploadFile] = File(...), feather_px: float = Form(default=12.0), horizon_bias: float = Form(default=0.0), sigma_clip: float = Form(default=2.6), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L171-L201)

## `stack_starscape_from_docs`

```python
def stack_starscape_from_docs(req: StarscapeDocsRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L205-L222)

## `run_starscape_dual_stack_demo`

```python
def run_starscape_dual_stack_demo() -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L226-L255)

## `run_nightscape_composite`

```python
def run_nightscape_composite(req: NightscapeCompositeRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L259-L291)

## `run_dynamic_palette_mix`

```python
def run_dynamic_palette_mix(req: DynamicPaletteRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L295-L329)

## `list_offline_gaia_packs`

```python
def list_offline_gaia_packs() -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L333-L335)

## `install_offline_gaia_pack`

```python
def install_offline_gaia_pack(req: GaiaPackInstallRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L339-L345)

## `run_v95_benchmarks_endpoint`

```python
def run_v95_benchmarks_endpoint() -> dict[str, Any]
```

[Source](../../../../../backend/api/v95_routes.py#L349-L352)
