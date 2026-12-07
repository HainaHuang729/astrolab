# AstroLab reference for `backend/engine/ai_onnx.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/ai_onnx.py)

## `_resolve_model_dir`

```python
def _resolve_model_dir() -> Path
```

[Source](../../../../../backend/engine/ai_onnx.py#L22-L29)

## `register_external_ai_manifest`

```python
def register_external_ai_manifest(spec: dict[str, Any], base_dir: Path | None = None) -> dict[str, Any]
```

> Register an external *.astrolab_ai.json model manifest into AI_MODEL_PROFILES.

[Source](../../../../../backend/engine/ai_onnx.py#L141-L173)

## `discover_external_ai_manifests`

```python
def discover_external_ai_manifests(search_dir: Path | str | None = None) -> list[dict[str, Any]]
```

> Scan models directory (or explicit directory) for *.astrolab_ai.json manifests and hot-plug them.

[Source](../../../../../backend/engine/ai_onnx.py#L176-L190) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L245)

## `_pb_varint`

```python
def _pb_varint(val: int) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L193-L200)

## `_pb_bytes`

```python
def _pb_bytes(field_no: int, payload: bytes) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L203-L204)

## `_pb_int64`

```python
def _pb_int64(field_no: int, val: int) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L207-L208)

## `_pb_str`

```python
def _pb_str(field_no: int, text: str) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L211-L212)

## `build_minimal_onnx_test_model`

```python
def build_minimal_onnx_test_model(channels: int = 3) -> bytes
```

> Build a valid ONNX IR v7 / opset 13 Identity graph purely in Python.

[Source](../../../../../backend/engine/ai_onnx.py#L215-L247) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L205) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L75) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L141)

## `build_minimal_onnx_test_model._dim_param`

```python
def _dim_param(name: str) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L217-L218)

## `build_minimal_onnx_test_model._dim_val`

```python
def _dim_val(v: int) -> bytes
```

[Source](../../../../../backend/engine/ai_onnx.py#L220-L221)

## `_clipped_stats`

```python
def _clipped_stats(arr: np.ndarray, *, n_iter: int = 3, sigma_clip: float = 3.0) -> tuple[float, float]
```

[Source](../../../../../backend/engine/ai_onnx.py#L250-L268)

## `_estimate_dark_sky_stats`

```python
def _estimate_dark_sky_stats( channel_2d: np.ndarray, *, n_iter: int = 3, sigma_clip: float = 3.0, grid_size: int = 8, ) -> tuple[float, float]
```

> Estimate dark-sky background and MAD sigma using lowest-quartile blocks.

[Source](../../../../../backend/engine/ai_onnx.py#L271-L302)

## `detect_input_domain`

```python
def detect_input_domain(work: np.ndarray) -> dict[str, Any]
```

> Diagnose whether input data looks pre-stretched, 8-bit quantized, or low-SNR.

[Source](../../../../../backend/engine/ai_onnx.py#L305-L364) · [Call site in test_openastroai_plugin.py](../../../../../backend/tests/test_openastroai_plugin.py#L56)

## `_normalize_linear_for_ai`

```python
def _normalize_linear_for_ai( work: np.ndarray, *, target_pedestal: float = 0.05, target_p995: float = 1.0, max_sky_sigma: float = 0.015, ) -> tuple[np.ndarray, list[tuple[float, float, float, float]]]
```

> Normalize ``(H, W)`` or ``(H, W, C)`` float32 linear data into OpenAstroAI domain.

[Source](../../../../../backend/engine/ai_onnx.py#L367-L388)

## `_denormalize_linear_from_ai`

```python
def _denormalize_linear_from_ai( restored: np.ndarray, params: Sequence[tuple[float, ...]], *, target_pedestal: float = 0.05, ) -> np.ndarray
```

> Invert :func:`_normalize_linear_for_ai` back into native normalized [0, 1] scale.

[Source](../../../../../backend/engine/ai_onnx.py#L391-L405)

## `_tile_weight_1d`

```python
def _tile_weight_1d( length: int, overlap: int, is_start: bool, is_end: bool, guard_margin: int = 0, ) -> np.ndarray
```

[Source](../../../../../backend/engine/ai_onnx.py#L408-L438)

## `_clean_stage2_micro_star_residuals`

```python
def _clean_stage2_micro_star_residuals(stage1: np.ndarray, original: np.ndarray) -> np.ndarray
```

> Second-stage residual micro-star & halo suppressor for two-stage starless workflows.

[Source](../../../../../backend/engine/ai_onnx.py#L441-L452)

## `tiled_blend_apply`

```python
def tiled_blend_apply( data: np.ndarray, tile_fn: Callable[[np.ndarray], np.ndarray], tile_size: int = 256, overlap: int = 32, guard_margin: int = 0, clip_output: bool = True, ) -> tuple[np.ndarray, int]
```

> Run arbitrary tile_fn over overlapping tiles and feather-blend back into float32.

[Source](../../../../../backend/engine/ai_onnx.py#L455-L531) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L71)

## `get_onnx_runtime_info`

```python
def get_onnx_runtime_info() -> dict[str, Any]
```

> Inspect onnxruntime availability, Apple CoreML EP status, and locally staged .onnx models.

[Source](../../../../../backend/engine/ai_onnx.py#L534-L562) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L66) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L152)

## `delete_onnx_model`

```python
def delete_onnx_model(model_name: str) -> dict[str, Any]
```

> Delete a previously uploaded .onnx model inside MODEL_DIR.

[Source](../../../../../backend/engine/ai_onnx.py#L565-L574) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L155)

## `_open_session`

```python
def _open_session(model_source: bytes | str | Path, prefer_coreml: bool = True)
```

[Source](../../../../../backend/engine/ai_onnx.py#L577-L589)

## `save_onnx_model`

```python
def save_onnx_model(filename: str, raw_bytes: bytes) -> dict[str, Any]
```

> Validate and store a user-supplied .onnx model under models/.

[Source](../../../../../backend/engine/ai_onnx.py#L592-L608) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L150)

## `_build_cond_batch`

```python
def _build_cond_batch(cond_meta: Any, cond_vec: Sequence[float] | None, batch_size: int) -> np.ndarray
```

[Source](../../../../../backend/engine/ai_onnx.py#L611-L625)

## `run_onnx_tiled`

```python
def run_onnx_tiled( data: np.ndarray, model_source: bytes | str | Path, tile_size: int = 256, overlap: int = 32, prefer_coreml: bool = True, blend_amount: float = 1.0, pre_stretch: bool = False, target_bg: float = 0.22, guard_margin: int = 0, auto_linear_norm: bool = False, cond_vec: Sequence[float] | None = None, cond_input_name: str | None = None, per_channel_mono: bool = True, task: str | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Run tiled float32 inference using an ONNX model with optional CoreML acceleration & invertible normalization.

[Source](../../../../../backend/engine/ai_onnx.py#L628-L844) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L210) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L76) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L142)

## `run_onnx_tiled._infer_tile`

```python
def _infer_tile(tile: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/ai_onnx.py#L717-L774)

## `run_ai_task`

```python
def run_ai_task( data: np.ndarray, task: str = "starless", model_name: str = "builtin", tile_size: int | None = None, overlap: int | None = None, blend_amount: float = 1.0, prefer_coreml: bool = True, pre_stretch: bool = False, profile: str | None = None, target_bg: float = 0.22, cond_vec: Sequence[float] | None = None, guard_margin: int | None = None, auto_linear_norm: bool | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Run local ONNX tiled inference or builtin physical fallback engine.

[Source](../../../../../backend/engine/ai_onnx.py#L847-L998) · [Call site in test_openastroai_plugin.py](../../../../../backend/tests/test_openastroai_plugin.py#L77) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L226) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L80)

## `download_onnx_model`

```python
def download_onnx_model( model_id: str | None = None, url: str | None = None, filename: str | None = None, timeout: float = 60.0, fetcher: Callable[[str], bytes] | None = None, ) -> dict[str, Any]
```

> Download, validate via onnxruntime (and optional SHA-256), and save an open-source ONNX model into models/.

[Source](../../../../../backend/engine/ai_onnx.py#L1080-L1122) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L166)
