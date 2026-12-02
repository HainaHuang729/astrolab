# AstroLab reference for `backend/api/stacking.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/stacking.py)

## `spool_wbpp_uploads`

```python
async def spool_wbpp_uploads( files: list[UploadFile] | None, directory: Path, ) -> list[tuple[str, Path]]
```

Implementation excerpt

~~~python
paths = []
for file in files or []:
    with NamedTemporaryFile(dir=directory, prefix="upload_", delete=False) as destination:
        await run_in_threadpool(shutil.copyfileobj, file.file, destination, 1024 * 1024)
…
~~~

[Source](../../../../../backend/api/stacking.py#L29-L40)

## `_decode_uploads`

```python
async def _decode_uploads( staging: WBPPStaging, files: list[UploadFile] | None, raw_cfa: bool, ) -> list[StagedEntry]
```

Implementation excerpt

~~~python
paths = await spool_wbpp_uploads(files, staging.root)
return await run_in_threadpool(staging.stage, paths, raw_cfa=raw_cfa)
~~~

[Source](../../../../../backend/api/stacking.py#L43-L49)

## `run_stacking`

```python
async def run_stacking( lights: list[UploadFile] = File(...), darks: list[UploadFile] | None = File(default=None), flats: list[UploadFile] | None = File(default=None), flat_darks: list[UploadFile] | None = File(default=None), biases: list[UploadFile] | None = File(default=None), do_cosmetic: bool = Form(default=True), debayer_pattern: str = Form(default="NONE"), do_align: bool = Form(default=True), distortion_correction: bool = Form(default=False), dark_optimization: bool = Form(default=False), pedestal: float = Form(default=0.0), do_local_norm: bool = Form(default=False), drizzle_scale: int = Form(default=1), cfa_drizzle: bool = Form(default=False), auto_group_filters: bool = Form(default=False), use_quality_weights: bool = Form(default=True), max_fwhm: float = Form(default=0.0), max_eccentricity: float = Form(default=0.0), excluded_filenames: str = Form(default=""), integration_method: str = Form(default="winsorized_sigma"), sigma_low: float = Form(default=2.8), sigma_high: float = Form(default=2.8), weight_formula: str | None = Form(default=None), output_name: str = Form(default="Master_Light.fits"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    staging = WBPPStaging()
    with staging:
        pattern = None if debayer_pattern.upper() == "NONE" else debayer_pattern.upper()
…
~~~

[Source](../../../../../backend/api/stacking.py#L53-L189)

## `_directory_paths`

```python
def _directory_paths(directory: str | None) -> list[tuple[str, Path]]
```

Implementation excerpt

~~~python
if not directory:
    return []
path = Path(directory).expanduser().resolve()
if not path.is_dir():
…
~~~

[Source](../../../../../backend/api/stacking.py#L212-L221)

## `run_wbpp_local`

```python
def run_wbpp_local(req: LocalWBPPRequest) -> dict[str, Any]
```

> Run WBPP directly from local macOS disk directories without browser file uploads.

[Source](../../../../../backend/api/stacking.py#L225-L269)

## `run_stacking_demo`

```python
def run_stacking_demo( integration_method: str = "winsorized_sigma", sigma_low: float = 2.8, sigma_high: float = 2.8, dark_optimization: bool = False, do_local_norm: bool = False, drizzle_scale: int = 1, use_quality_weights: bool = True, ) -> dict[str, Any]
```

> Generate a synthetic 5-light + calibration dataset (with satellite trail) and stack it.

[Source](../../../../../backend/api/stacking.py#L273-L328)
