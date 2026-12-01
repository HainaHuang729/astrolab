# AstroLab reference for `backend/api/v10_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v10_routes.py)

## `get_gpu_backend_status`

```python
def get_gpu_backend_status() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "compute": asdict(detect_compute_backend()),
    "rss_mb": round(get_process_rss_mb(), 2),
    "version": "10.0.0",
…
~~~

[Source](../../../../../backend/api/v10_routes.py#L53-L58)

## `apply_gpu_dehaze`

```python
def apply_gpu_dehaze(req: GPUDehazeRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = workspace.get_doc(req.doc_id)
out, meta = gpu_linear_dehaze(doc.data, strength=req.strength, t_min=req.t_min, subsample=req.subsample)
workspace.apply_with_mask(doc, "LinearDehaze (GPU/Metal)", req.model_dump(), out, op="gpu_dehaze_fast")
return {"document": doc.summary(), "gpu_meta": meta}
~~~

[Source](../../../../../backend/api/v10_routes.py#L62-L66)

## `apply_gpu_bxt`

```python
def apply_gpu_bxt(req: GPUBXTRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = workspace.get_doc(req.doc_id)
out, meta = gpu_bxt_lite_deconv(
    doc.data,
    psf_sigma=req.psf_sigma,
…
~~~

[Source](../../../../../backend/api/v10_routes.py#L70-L80)

## `apply_gpu_tgv`

```python
def apply_gpu_tgv(req: GPUTGVRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = workspace.get_doc(req.doc_id)
out, meta = gpu_multiscale_tgv_denoise(doc.data, strength=req.strength, iterations=req.iterations)
workspace.apply_with_mask(doc, "MultiscaleTGV (GPU/Metal)", req.model_dump(), out, op="multiscale_tgv")
return {"document": doc.summary(), "gpu_meta": meta}
~~~

[Source](../../../../../backend/api/v10_routes.py#L84-L88)

## `apply_gpu_wavelet`

```python
def apply_gpu_wavelet(req: GPUWaveletRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = workspace.get_doc(req.doc_id)
out, meta = gpu_atrous_wavelet(doc.data, gains=tuple(req.gains), denoise_sigma=req.denoise_sigma)
workspace.apply_with_mask(doc, "AtrousWavelet (GPU/Metal)", req.model_dump(), out, op="planetary_wavelet")
return {"document": doc.summary(), "gpu_meta": meta}
~~~

[Source](../../../../../backend/api/v10_routes.py#L92-L96)

## `trigger_memory_relief`

```python
def trigger_memory_relief() -> dict[str, Any]
```

Implementation excerpt

~~~python
before = get_process_rss_mb()
release_os_heap_arenas()
after = get_process_rss_mb()
return {"before_rss_mb": round(before, 2), "after_rss_mb": round(after, 2)}
~~~

[Source](../../../../../backend/api/v10_routes.py#L100-L104)

## `run_gpu_self_test`

```python
def run_gpu_self_test(full_42mp: bool = False) -> dict[str, Any]
```

Implementation excerpt

~~~python
return verify_gpu_cpu_parity_and_speedup(full_scale_42mp=full_42mp)
~~~

[Source](../../../../../backend/api/v10_routes.py#L108-L109)
