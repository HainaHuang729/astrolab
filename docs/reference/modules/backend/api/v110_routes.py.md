# AstroLab reference for `backend/api/v110_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v110_routes.py)

## `get_xpsd_profiles`

```python
def get_xpsd_profiles() -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L34-L39)

## `build_and_mount_xpsd_endpoint`

```python
def build_and_mount_xpsd_endpoint(req: BuildXPSDRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L43-L46)

## `mount_xpsd_endpoint`

```python
def mount_xpsd_endpoint(req: MountXPSDRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L50-L51)

## `query_xpsd_cone_endpoint`

```python
def query_xpsd_cone_endpoint( ra: float, dec: float, fov_deg: float = 2.0, mag_limit: float = 16.0, sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut", ) -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L55-L70)

## `run_stream_benchmark_endpoint`

```python
def run_stream_benchmark_endpoint( n_frames: int = 300, height: int = 512, width: int = 9504, method: str = "winsorized_sigma", ) -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L74-L80)

## `inspect_dirty_file_endpoint`

```python
async def inspect_dirty_file_endpoint(file: UploadFile = File(...)) -> dict[str, Any]
```

[Source](../../../../../backend/api/v110_routes.py#L84-L98)
