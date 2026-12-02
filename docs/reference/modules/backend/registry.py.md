# AstroLab reference for `backend/registry.py`

[Function index](../../README.md) · [Source file](../../../../backend/registry.py)

## `ParamSpec.coerce`

```python
def coerce(self, value: Any) -> Any
```

Implementation excerpt

~~~python
if value is None:
    return self.default
if self.type == "int":
    return int(float(value))
…
~~~

[Source](../../../../backend/registry.py#L87-L98)

## `ParamSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "name": self.name,
    "label": self.label,
    "type": self.type,
…
~~~

[Source](../../../../backend/registry.py#L100-L110)

## `ProcessSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "id": self.id,
    "name": self.name,
    "category": self.category,
…
~~~

[Source](../../../../backend/registry.py#L128-L140)

## `_wrap_simple`

```python
def _wrap_simple(func: Callable[..., np.ndarray]) -> Callable[[np.ndarray, dict[str, Any]], tuple[np.ndarray, dict[str, Any]]]
```

Implementation excerpt

~~~python
def _runner(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return func(data, **p), {}

return _runner
~~~

[Source](../../../../backend/registry.py#L143-L147)

## `_wrap_simple._runner`

```python
def _runner(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return func(data, **p), {}
~~~

[Source](../../../../backend/registry.py#L144-L145)

## `_run_abe`

```python
def _run_abe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
out, _ = abe(data, **p)
return out, {}
~~~

[Source](../../../../backend/registry.py#L150-L152)

## `_run_bxt_lite`

```python
def _run_bxt_lite(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return bxt_lite_deconvolution(data, **p)
~~~

[Source](../../../../backend/registry.py#L155-L156)

## `_run_linear_dehaze`

```python
def _run_linear_dehaze(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return linear_physical_dehaze(data, **p)
~~~

[Source](../../../../backend/registry.py#L159-L160)

## `_run_fft_notch`

```python
def _run_fft_notch(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return fft_notch_filter(data, **p)
~~~

[Source](../../../../backend/registry.py#L163-L164)

## `_run_auto_crop`

```python
def _run_auto_crop(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
out, meta = auto_crop_valid_rect(data, **p)
meta["pixel_transform"] = [[1, 0, meta["x0"]], [0, 1, meta["y0"]], [0, 0, 1]]
return out, meta
~~~

[Source](../../../../backend/registry.py#L167-L170)

## `_run_geometry`

```python
def _run_geometry(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
meta: dict[str, Any] = {}
out = geometry_transform(
    data, crop_x=p["crop_x"], crop_y=p["crop_y"], crop_w=p["crop_w"], crop_h=p["crop_h"],
    rotate_deg=p["rotate_deg"], flip_h=p["flip_h"], flip_v=p["flip_v"], bin_factor=int(p["bin_factor"]), meta=meta,
…
~~~

[Source](../../../../backend/registry.py#L173-L179)

## `_run_dbe`

```python
def _run_dbe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
samples = p.get("samples")
if not isinstance(samples, list) or len(samples) < 3:
    samples = auto_background_samples(data)
out, _ = dbe(
…
~~~

[Source](../../../../backend/registry.py#L182-L195)

## `_run_gc`

```python
def _run_gc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
out, _ = gradient_correction(data, **p)
return out, {}
~~~

[Source](../../../../backend/registry.py#L198-L200)

## `_run_spcc`

```python
def _run_spcc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
if data.ndim == 2:
    return data.copy(), {"skipped": "单色图像跳过 SPCC"}
return spcc_calibrate(data, **p)
~~~

[Source](../../../../backend/registry.py#L203-L206)

## `_run_spfc`

```python
def _run_spfc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return spfc_calibrate(
    data,
    header=p.get("header"),
    white_ref=str(p.get("white_ref", "G2V")),
…
~~~

[Source](../../../../backend/registry.py#L209-L217)

## `_run_scnr`

```python
def _run_scnr(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
if data.ndim == 2:
    return data.copy(), {"skipped": "单色图像跳过 SCNR"}
return scnr(data, **p), {}
~~~

[Source](../../../../backend/registry.py#L220-L223)

## `_run_nbn`

```python
def _run_nbn(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
if data.ndim == 2:
    return data.copy(), {"skipped": "单色图像跳过 NBN"}
return narrowband_normalization(data, **p), {}
~~~

[Source](../../../../backend/registry.py#L226-L229)

## `_run_mlt`

```python
def _run_mlt(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return mlt_denoise(data, layers_config=p.get("layers")), {}
~~~

[Source](../../../../backend/registry.py#L232-L233)

## `_run_dyn_deconv`

```python
def _run_dyn_deconv(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
return dynamic_psf_deconvolution(data, **p)
~~~

[Source](../../../../backend/registry.py#L236-L237)

## `_run_channel_match`

```python
def _run_channel_match(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
if data.ndim == 2:
    return data.copy(), {"skipped": "单色图像跳过通道对齐"}
return channel_match(data, **p)
~~~

[Source](../../../../backend/registry.py#L240-L243)

## `_run_clone_stamp`

```python
def _run_clone_stamp(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
strokes = p.get("strokes") or []
return apply_clone_stamp(data, strokes), {"strokes": len(strokes)}
~~~

[Source](../../../../backend/registry.py#L246-L248)

## `_run_pixelmath`

```python
def _run_pixelmath(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
out = evaluate_pixelmath(
    data,
    {},
    bool(p.get("use_single", True)),
…
~~~

[Source](../../../../backend/registry.py#L251-L261)

## `_run_stf_bake`

```python
def _run_stf_bake(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
stf_params = p.get("stf_params") or {}
if not stf_params:
    return data.copy(), {}
return apply_stf_params(data, stf_params), {}
~~~

[Source](../../../../backend/registry.py#L264-L268)

## `_auto_sync_user_plugins`

```python
def _auto_sync_user_plugins() -> None
```

Implementation excerpt

~~~python
try:
    from backend.engine.plugin_sandbox import discover_and_register_plugins
    discover_and_register_plugins(force_reload=False)
except Exception:
…
~~~

[Source](../../../../backend/registry.py#L1281-L1286)

## `get_process`

```python
def get_process(op_id: str) -> ProcessSpec
```

Implementation excerpt

~~~python
key = op_id.lower().strip()
if key not in PROCESS_REGISTRY:
    _auto_sync_user_plugins()
if key not in PROCESS_REGISTRY:
…
~~~

[Source](../../../../backend/registry.py#L1289-L1295)

## `list_catalog`

```python
def list_catalog() -> list[dict[str, Any]]
```

> Return deduplicated list of registered ProcessSpecs (including hot-reloaded ~/.astrolab/plugins).

[Source](../../../../backend/registry.py#L1298-L1301) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L97) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L74) · [Call site in test_v45.py](../../../../backend/tests/test_v45.py#L139)

## `run_registered_process`

```python
def run_registered_process( op_id: str, data: np.ndarray, raw_params: dict[str, Any] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Validate/coerce parameters against ProcessSpec and execute.

[Source](../../../../backend/registry.py#L1304-L1326) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L102) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L93) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L103)
