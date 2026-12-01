# AstroLab reference for `backend/registry.py`

[Function index](../../README.md) · [Source file](../../../../backend/registry.py)

## `ParamSpec.coerce`

```python
def coerce(self, value: Any) -> Any
```

[Source](../../../../backend/registry.py#L87-L98)

## `ParamSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

[Source](../../../../backend/registry.py#L100-L110)

## `ProcessSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

[Source](../../../../backend/registry.py#L128-L140)

## `_wrap_simple`

```python
def _wrap_simple(func: Callable[..., np.ndarray]) -> Callable[[np.ndarray, dict[str, Any]], tuple[np.ndarray, dict[str, Any]]]
```

[Source](../../../../backend/registry.py#L143-L147)

## `_wrap_simple._runner`

```python
def _runner(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L144-L145)

## `_run_abe`

```python
def _run_abe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L150-L152)

## `_run_bxt_lite`

```python
def _run_bxt_lite(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L155-L156)

## `_run_linear_dehaze`

```python
def _run_linear_dehaze(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L159-L160)

## `_run_fft_notch`

```python
def _run_fft_notch(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L163-L164)

## `_run_auto_crop`

```python
def _run_auto_crop(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L167-L168)

## `_run_dbe`

```python
def _run_dbe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L171-L184)

## `_run_gc`

```python
def _run_gc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L187-L189)

## `_run_spcc`

```python
def _run_spcc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L192-L195)

## `_run_spfc`

```python
def _run_spfc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L198-L206)

## `_run_scnr`

```python
def _run_scnr(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L209-L212)

## `_run_nbn`

```python
def _run_nbn(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L215-L218)

## `_run_mlt`

```python
def _run_mlt(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L221-L222)

## `_run_dyn_deconv`

```python
def _run_dyn_deconv(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L225-L226)

## `_run_channel_match`

```python
def _run_channel_match(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L229-L232)

## `_run_clone_stamp`

```python
def _run_clone_stamp(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L235-L237)

## `_run_pixelmath`

```python
def _run_pixelmath(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L240-L250)

## `_run_stf_bake`

```python
def _run_stf_bake(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L253-L257)

## `_auto_sync_user_plugins`

```python
def _auto_sync_user_plugins() -> None
```

[Source](../../../../backend/registry.py#L1283-L1288)

## `get_process`

```python
def get_process(op_id: str) -> ProcessSpec
```

[Source](../../../../backend/registry.py#L1291-L1297)

## `list_catalog`

```python
def list_catalog() -> list[dict[str, Any]]
```

> Return deduplicated list of registered ProcessSpecs (including hot-reloaded ~/.astrolab/plugins).

[Source](../../../../backend/registry.py#L1300-L1303) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L97) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L74) · [Call site in test_v45.py](../../../../backend/tests/test_v45.py#L139)

## `run_registered_process`

```python
def run_registered_process( op_id: str, data: np.ndarray, raw_params: dict[str, Any] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Validate/coerce parameters against ProcessSpec and execute.

[Source](../../../../backend/registry.py#L1306-L1328) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L102) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L93) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L103)
