# AstroLab reference for `backend/engine/ai_onnx.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/ai_onnx.py)

## `_resolve_model_dir`

```python
def _resolve_model_dir() -> Path
```

Implementation excerpt

~~~python
user_dir = os.environ.get("ASTROLAB_USER_DATA_DIR")
if user_dir:
    return Path(user_dir).expanduser().resolve() / "models"
repo_models = Path(__file__).resolve().parents[2] / "models"
…
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L21-L28)

## `register_external_ai_manifest`

```python
def register_external_ai_manifest(spec: dict[str, Any], base_dir: Path | None = None) -> dict[str, Any]
```

> Register an external *.astrolab_ai.json model manifest into AI_MODEL_PROFILES.

[Source](../../../../../backend/engine/ai_onnx.py#L103-L130)

## `discover_external_ai_manifests`

```python
def discover_external_ai_manifests(search_dir: Path | str | None = None) -> list[dict[str, Any]]
```

> Scan models directory (or explicit directory) for *.astrolab_ai.json manifests and hot-plug them.

[Source](../../../../../backend/engine/ai_onnx.py#L133-L147) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L245)

## `_pb_varint`

```python
def _pb_varint(val: int) -> bytes
```

Implementation excerpt

~~~python
out = bytearray()
v = int(val)
while v >= 0x80:
    out.append((v & 0x7F) | 0x80)
…
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L150-L157)

## `_pb_bytes`

```python
def _pb_bytes(field_no: int, payload: bytes) -> bytes
```

Implementation excerpt

~~~python
return _pb_varint((field_no << 3) | 2) + _pb_varint(len(payload)) + payload
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L160-L161)

## `_pb_int64`

```python
def _pb_int64(field_no: int, val: int) -> bytes
```

Implementation excerpt

~~~python
return _pb_varint((field_no << 3) | 0) + _pb_varint(val)
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L164-L165)

## `_pb_str`

```python
def _pb_str(field_no: int, text: str) -> bytes
```

Implementation excerpt

~~~python
return _pb_bytes(field_no, text.encode("utf-8"))
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L168-L169)

## `build_minimal_onnx_test_model`

```python
def build_minimal_onnx_test_model(channels: int = 3) -> bytes
```

> Build a valid ONNX IR v7 / opset 13 Identity graph purely in Python.

[Source](../../../../../backend/engine/ai_onnx.py#L172-L204) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L205) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L75) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L141)

## `build_minimal_onnx_test_model._dim_param`

```python
def _dim_param(name: str) -> bytes
```

Implementation excerpt

~~~python
return _pb_str(2, name)
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L174-L175)

## `build_minimal_onnx_test_model._dim_val`

```python
def _dim_val(v: int) -> bytes
```

Implementation excerpt

~~~python
return _pb_int64(1, v)
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L177-L178)

## `_tile_weight_1d`

```python
def _tile_weight_1d(length: int, overlap: int, is_start: bool, is_end: bool) -> np.ndarray
```

Implementation excerpt

~~~python
w = np.ones(length, dtype=np.float64)
ov = min(int(overlap), length // 2)
if ov <= 0:
    return w
…
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L207-L218)

## `_clean_stage2_micro_star_residuals`

```python
def _clean_stage2_micro_star_residuals(stage1: np.ndarray, original: np.ndarray) -> np.ndarray
```

> Second-stage residual micro-star & halo suppressor for two-stage starless workflows.

[Source](../../../../../backend/engine/ai_onnx.py#L221-L232)

## `tiled_blend_apply`

```python
def tiled_blend_apply( data: np.ndarray, tile_fn: Callable[[np.ndarray], np.ndarray], tile_size: int = 256, overlap: int = 32, ) -> tuple[np.ndarray, int]
```

> Run arbitrary tile_fn over overlapping tiles and feather-blend back into float32 [0, 1].

[Source](../../../../../backend/engine/ai_onnx.py#L235-L301) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L71)

## `get_onnx_runtime_info`

```python
def get_onnx_runtime_info() -> dict[str, Any]
```

> Inspect onnxruntime availability, Apple CoreML EP status, and locally staged .onnx models.

[Source](../../../../../backend/engine/ai_onnx.py#L304-L332) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L66) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L152)

## `delete_onnx_model`

```python
def delete_onnx_model(model_name: str) -> dict[str, Any]
```

> Delete a previously uploaded .onnx model inside MODEL_DIR.

[Source](../../../../../backend/engine/ai_onnx.py#L335-L344) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L155)

## `_open_session`

```python
def _open_session(model_source: bytes | str | Path, prefer_coreml: bool = True)
```

Implementation excerpt

~~~python
if ort is None:
    raise RuntimeError("当前环境未安装 onnxruntime")
src = str(model_source) if isinstance(model_source, Path) else model_source
provs = ["CPUExecutionProvider"]
…
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L347-L359)

## `save_onnx_model`

```python
def save_onnx_model(filename: str, raw_bytes: bytes) -> dict[str, Any]
```

> Validate and store a user-supplied .onnx model under models/.

[Source](../../../../../backend/engine/ai_onnx.py#L362-L378) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L150)

## `run_onnx_tiled`

```python
def run_onnx_tiled( data: np.ndarray, model_source: bytes | str | Path, tile_size: int = 256, overlap: int = 32, prefer_coreml: bool = True, blend_amount: float = 1.0, pre_stretch: bool = False, target_bg: float = 0.22, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Run tiled float32 inference using an ONNX model with optional CoreML acceleration & invertible MTF pre-stretch.

[Source](../../../../../backend/engine/ai_onnx.py#L381-L479) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L210) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L76) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L142)

## `run_onnx_tiled._infer_tile`

```python
def _infer_tile(tile: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
was_mono = tile.ndim == 2
t_in = tile
if expected_c == 3 and was_mono:
    t_in = np.repeat(t_in[..., np.newaxis], 3, axis=2)
…
~~~

[Source](../../../../../backend/engine/ai_onnx.py#L428-L461)

## `run_ai_task`

```python
def run_ai_task( data: np.ndarray, task: str = "starless", model_name: str = "builtin", tile_size: int = 256, overlap: int = 32, blend_amount: float = 1.0, prefer_coreml: bool = True, pre_stretch: bool = False, profile: str | None = None, target_bg: float = 0.22, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Run local ONNX tiled inference or builtin tiled AI-parity engine with optional invertible MTF pre-stretch.

[Source](../../../../../backend/engine/ai_onnx.py#L482-L582) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L226) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L80) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L146)

## `download_onnx_model`

```python
def download_onnx_model( model_id: str | None = None, url: str | None = None, filename: str | None = None, timeout: float = 60.0, fetcher: Callable[[str], bytes] | None = None, ) -> dict[str, Any]
```

> Download, validate via onnxruntime, and save an open-source ONNX model into models/.

[Source](../../../../../backend/engine/ai_onnx.py#L634-L669) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L166)
