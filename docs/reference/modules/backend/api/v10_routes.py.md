# AstroLab reference for `backend/api/v10_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v10_routes.py)

## `get_gpu_backend_status`

```python
def get_gpu_backend_status() -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L53-L58)

## `apply_gpu_dehaze`

```python
def apply_gpu_dehaze(req: GPUDehazeRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L62-L66)

## `apply_gpu_bxt`

```python
def apply_gpu_bxt(req: GPUBXTRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L70-L80)

## `apply_gpu_tgv`

```python
def apply_gpu_tgv(req: GPUTGVRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L84-L88)

## `apply_gpu_wavelet`

```python
def apply_gpu_wavelet(req: GPUWaveletRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L92-L96)

## `trigger_memory_relief`

```python
def trigger_memory_relief() -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L100-L104)

## `run_gpu_self_test`

```python
def run_gpu_self_test(full_42mp: bool = False) -> dict[str, Any]
```

[Source](../../../../../backend/api/v10_routes.py#L108-L109)
