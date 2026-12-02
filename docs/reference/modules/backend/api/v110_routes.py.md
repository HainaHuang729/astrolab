# AstroLab reference for `backend/api/v110_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v110_routes.py)

## `get_xpsd_profiles`

```python
def get_xpsd_profiles() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "sensors": {k: v["name"] for k, v in SENSOR_QE_PROFILES.items()},
    "filters": sorted(FILTER_CURVES.keys()),
    "mounted_packs": xpsd_manager.list_mounted(),
…
~~~

[Source](../../../../../backend/api/v110_routes.py#L34-L39)

## `build_and_mount_xpsd_endpoint`

```python
def build_and_mount_xpsd_endpoint(req: BuildXPSDRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
built = build_offline_xpsd_pack(req.dest_path, n_allsky_background=req.n_allsky_background)
mounted = xpsd_manager.mount_pack(req.pack_id, req.dest_path)
return {"built": built, "mounted": mounted}
~~~

[Source](../../../../../backend/api/v110_routes.py#L43-L46)

## `mount_xpsd_endpoint`

```python
def mount_xpsd_endpoint(req: MountXPSDRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
return xpsd_manager.mount_pack(req.pack_id, req.path)
~~~

[Source](../../../../../backend/api/v110_routes.py#L50-L51)

## `query_xpsd_cone_endpoint`

```python
def query_xpsd_cone_endpoint( ra: float, dec: float, fov_deg: float = 2.0, mag_limit: float = 16.0, sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut", ) -> dict[str, Any]
```

Implementation excerpt

~~~python
return xpsd_manager.query_cone(
    ra_deg=ra,
    dec_deg=dec,
    fov_deg=fov_deg,
…
~~~

[Source](../../../../../backend/api/v110_routes.py#L55-L70)

## `run_stream_benchmark_endpoint`

```python
def run_stream_benchmark_endpoint( n_frames: int = 300, height: int = 512, width: int = 9504, method: str = "winsorized_sigma", ) -> dict[str, Any]
```

Implementation excerpt

~~~python
return benchmark_300frame_60mp_streaming(n_frames=n_frames, height=height, width=width, method=method)
~~~

[Source](../../../../../backend/api/v110_routes.py#L74-L80)

## `inspect_dirty_file_endpoint`

```python
async def inspect_dirty_file_endpoint(file: UploadFile = File(...)) -> dict[str, Any]
```

Implementation excerpt

~~~python
raw = await file.read()
try:
    res = decode_dirty_sample(file.filename or "sample.fits", raw)
    arr = res["data"]
…
~~~

[Source](../../../../../backend/api/v110_routes.py#L84-L98)
