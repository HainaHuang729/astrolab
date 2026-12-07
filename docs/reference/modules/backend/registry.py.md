# AstroLab reference for `backend/registry.py`

[Function index](../../README.md) · [Source file](../../../../backend/registry.py)

## `ParamSpec.coerce`

```python
def coerce(self, value: Any) -> Any
```

[Source](../../../../backend/registry.py#L90-L101)

## `ParamSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

[Source](../../../../backend/registry.py#L103-L113)

## `ProcessSpec.to_dict`

```python
def to_dict(self) -> dict[str, Any]
```

[Source](../../../../backend/registry.py#L131-L143)

## `_wrap_simple`

```python
def _wrap_simple(func: Callable[..., np.ndarray]) -> Callable[[np.ndarray, dict[str, Any]], tuple[np.ndarray, dict[str, Any]]]
```

[Source](../../../../backend/registry.py#L146-L150)

## `_wrap_simple._runner`

```python
def _runner(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L147-L148)

## `_run_abe`

```python
def _run_abe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L153-L155)

## `_run_bxt_lite`

```python
def _run_bxt_lite(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L158-L159)

## `_run_linear_dehaze`

```python
def _run_linear_dehaze(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L162-L163)

## `_run_fft_notch`

```python
def _run_fft_notch(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L166-L167)

## `_run_auto_crop`

```python
def _run_auto_crop(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L170-L173)

## `_run_geometry`

```python
def _run_geometry(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L176-L182)

## `_run_dbe`

```python
def _run_dbe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L185-L198)

## `_run_gc`

```python
def _run_gc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L201-L203)

## `_run_spcc`

```python
def _run_spcc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L206-L209)

## `_run_spfc`

```python
def _run_spfc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L212-L220)

## `_run_scnr`

```python
def _run_scnr(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L223-L226)

## `_run_nbn`

```python
def _run_nbn(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L229-L232)

## `_run_mlt`

```python
def _run_mlt(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L235-L236)

## `_run_dyn_deconv`

```python
def _run_dyn_deconv(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L239-L240)

## `_run_channel_match`

```python
def _run_channel_match(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L243-L246)

## `_run_clone_stamp`

```python
def _run_clone_stamp(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L249-L251)

## `_run_pixelmath`

```python
def _run_pixelmath(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L254-L264)

## `_run_stf_bake`

```python
def _run_stf_bake(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../backend/registry.py#L267-L271)

## `_auto_sync_user_plugins`

```python
def _auto_sync_user_plugins() -> None
```

[Source](../../../../backend/registry.py#L1358-L1363)

## `get_process`

```python
def get_process(op_id: str) -> ProcessSpec
```

[Source](../../../../backend/registry.py#L1366-L1372)

## `list_catalog`

```python
def list_catalog() -> list[dict[str, Any]]
```

> Return deduplicated list of registered ProcessSpecs (including hot-reloaded ~/.astrolab/plugins).

[Source](../../../../backend/registry.py#L1375-L1378) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L97) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L74) · [Call site in test_v45.py](../../../../backend/tests/test_v45.py#L139)

## `run_registered_process`

```python
def run_registered_process( op_id: str, data: np.ndarray, raw_params: dict[str, Any] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Validate/coerce parameters against ProcessSpec and execute.

[Source](../../../../backend/registry.py#L1381-L1403) · [Call site in test_v115.py](../../../../backend/tests/test_v115.py#L102) · [Call site in test_v3.py](../../../../backend/tests/test_v3.py#L93) · [Call site in test_v55.py](../../../../backend/tests/test_v55.py#L103)
