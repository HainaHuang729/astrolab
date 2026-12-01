# AstroLab reference for `backend/api/stacking.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/stacking.py)

## `_decode_uploads`

```python
async def _decode_uploads( files: list[UploadFile] | None, raw_cfa: bool = False, ) -> list[tuple[str, Any, dict[str, Any]]]
```

[Source](../../../../../backend/api/stacking.py#L25-L39)

## `run_stacking`

```python
async def run_stacking( lights: list[UploadFile] = File(...), darks: list[UploadFile] | None = File(default=None), flats: list[UploadFile] | None = File(default=None), flat_darks: list[UploadFile] | None = File(default=None), biases: list[UploadFile] | None = File(default=None), do_cosmetic: bool = Form(default=True), debayer_pattern: str = Form(default="NONE"), do_align: bool = Form(default=True), distortion_correction: bool = Form(default=False), dark_optimization: bool = Form(default=False), pedestal: float = Form(default=0.0), do_local_norm: bool = Form(default=False), drizzle_scale: int = Form(default=1), cfa_drizzle: bool = Form(default=False), auto_group_filters: bool = Form(default=False), use_quality_weights: bool = Form(default=True), max_fwhm: float = Form(default=0.0), max_eccentricity: float = Form(default=0.0), excluded_filenames: str = Form(default=""), integration_method: str = Form(default="winsorized_sigma"), sigma_low: float = Form(default=2.8), sigma_high: float = Form(default=2.8), weight_formula: str | None = Form(default=None), output_name: str = Form(default="Master_Light.fits"), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/stacking.py#L43-L169)

## `_load_dir_entries`

```python
def _load_dir_entries( directory: str | None, raw_cfa: bool = False, ) -> list[tuple[str, Any, dict[str, Any]]]
```

[Source](../../../../../backend/api/stacking.py#L192-L206)

## `run_wbpp_local`

```python
def run_wbpp_local(req: LocalWBPPRequest) -> dict[str, Any]
```

> Run WBPP directly from local macOS disk directories without browser file uploads.

[Source](../../../../../backend/api/stacking.py#L210-L247)

## `run_stacking_demo`

```python
def run_stacking_demo( integration_method: str = "winsorized_sigma", sigma_low: float = 2.8, sigma_high: float = 2.8, dark_optimization: bool = False, do_local_norm: bool = False, drizzle_scale: int = 1, use_quality_weights: bool = True, ) -> dict[str, Any]
```

> Generate a synthetic 5-light + calibration dataset (with satellite trail) and stack it.

[Source](../../../../../backend/api/stacking.py#L251-L306)
