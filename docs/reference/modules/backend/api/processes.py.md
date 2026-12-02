# AstroLab reference for `backend/api/processes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/processes.py)

## `_doc`

```python
def _doc(doc_id: str) -> Document
```

Implementation excerpt

~~~python
try:
    return workspace.get_doc(doc_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
~~~

[Source](../../../../../backend/api/processes.py#L61-L65)

## `_commit`

```python
def _commit( doc: Document, label: str, params: dict[str, Any], out: Any, respect_mask: bool = True, op: str = "", meta: dict[str, Any] | None = None, ) -> dict[str, Any]
```

Implementation excerpt

~~~python
workspace.apply_with_mask(doc, label, params, out, respect_mask=respect_mask, op=op, meta=meta)
if doc.stf_enabled:
    doc.refresh_auto_stf()
return {"document": doc.summary()}
~~~

[Source](../../../../../backend/api/processes.py#L68-L80)

## `_strip_doc_id`

```python
def _strip_doc_id(d: dict[str, Any]) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {k: v for k, v in d.items() if k != "doc_id"}
~~~

[Source](../../../../../backend/api/processes.py#L83-L84)

## `run_abe`

```python
def run_abe(req: ABERequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out, model = abe(doc.data, req.degree, req.box_radius, req.tolerance, req.correction)
created = []
if req.create_bg_model:
…
~~~

[Source](../../../../../backend/api/processes.py#L340-L349)

## `run_dbe_auto_samples`

```python
def run_dbe_auto_samples(req: DBEAutoRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
samples = auto_background_samples(
    doc.data, req.grid_x, req.grid_y, req.box_radius, req.tolerance
)
…
~~~

[Source](../../../../../backend/api/processes.py#L353-L358)

## `run_dbe`

```python
def run_dbe(req: DBERequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out, model = dbe(
        doc.data,
…
~~~

[Source](../../../../../backend/api/processes.py#L362-L388)

## `run_gradient_correction`

```python
def run_gradient_correction(req: GCRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out, model = gradient_correction(
    doc.data, req.scale, req.smoothness, req.structure_protection, req.correction
)
…
~~~

[Source](../../../../../backend/api/processes.py#L392-L409)

## `run_bg_neutral`

```python
def run_bg_neutral(req: BGNeutralRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = background_neutralization(doc.data, req.upper_limit, req.roi)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/processes.py#L413-L419)

## `run_color_calib`

```python
def run_color_calib(req: ColorCalibRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = color_calibration(doc.data, req.white_percentile, req.upper_limit)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/processes.py#L423-L429)

## `run_spcc`

```python
def run_spcc(req: SPCCRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out, info = spcc_calibrate(
        doc.data, req.white_ref, req.sensor_profile, req.bg_roi, req.bg_upper_limit, header=doc.header
…
~~~

[Source](../../../../../backend/api/processes.py#L433-L449)

## `run_nbn`

```python
def run_nbn(req: NBNRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = narrowband_normalization(
        doc.data,
…
~~~

[Source](../../../../../backend/api/processes.py#L453-L474)

## `run_scnr`

```python
def run_scnr(req: SCNRRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = scnr(doc.data, req.channel, req.amount, req.method)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/processes.py#L478-L484)

## `run_channel_extract`

```python
def run_channel_extract(req: ChannelExtractRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
planes = extract_channels(doc.data, req.mode)
base = doc.name.rsplit(".", 1)[0]
created = []
…
~~~

[Source](../../../../../backend/api/processes.py#L488-L498)

## `run_channel_combine`

```python
def run_channel_combine(req: ChannelCombineRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
r_doc = _doc(req.r_doc_id)
g_doc = _doc(req.g_doc_id)
b_doc = _doc(req.b_doc_id)
l_doc = _doc(req.l_doc_id) if req.l_doc_id else None
…
~~~

[Source](../../../../../backend/api/processes.py#L502-L521)

## `run_histogram`

```python
def run_histogram(req: HistogramRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = histogram_transform(doc.data, req.shadows, req.midtones, req.highlights, req.channel)
return _commit(doc, f"直方图变换 ({req.channel})", _strip_doc_id(req.model_dump()), out, op="histogram")
~~~

[Source](../../../../../backend/api/processes.py#L525-L528)

## `run_curves`

```python
def run_curves(req: CurvesRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = curves_transform(doc.data, req.points, req.channel)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/processes.py#L532-L538)

## `run_arcsinh`

```python
def run_arcsinh(req: ArcsinhRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = arcsinh_stretch(doc.data, req.stretch_factor, req.black_point, req.human_luminance)
return _commit(doc, f"Arcsinh 拉伸 (x{req.stretch_factor:.0f})", _strip_doc_id(req.model_dump()), out, op="arcsinh")
~~~

[Source](../../../../../backend/api/processes.py#L542-L545)

## `run_ghs`

```python
def run_ghs(req: GHSRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = ghs_stretch(doc.data, req.D, req.b, req.SP, req.LP, req.HP)
return _commit(doc, f"GHS 双曲拉伸 (D={req.D:.1f}, b={req.b:.1f})", _strip_doc_id(req.model_dump()), out, op="ghs")
~~~

[Source](../../../../../backend/api/processes.py#L549-L552)

## `run_mas`

```python
def run_mas(req: MASRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = mas_stretch(
    doc.data, req.target_bg, req.aggressiveness, req.highlight_protect, req.color_preserve
)
…
~~~

[Source](../../../../../backend/api/processes.py#L556-L569)

## `run_hdrmt`

```python
def run_hdrmt(req: HDRMTRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = hdrmt(doc.data, req.n_layers, req.iterations, req.lightness_only, req.amount)
return _commit(doc, f"HDR 多尺度 (L={req.n_layers})", _strip_doc_id(req.model_dump()), out, op="hdrmt")
~~~

[Source](../../../../../backend/api/processes.py#L573-L576)

## `run_lhe`

```python
def run_lhe(req: LHERequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = local_histogram_equalization(doc.data, req.kernel_radius, req.contrast_limit, req.amount)
return _commit(doc, f"局部对比度增强 ({req.amount:.2f})", _strip_doc_id(req.model_dump()), out, op="lhe")
~~~

[Source](../../../../../backend/api/processes.py#L580-L583)

## `_safe_identifier`

```python
def _safe_identifier(name: str) -> str
```

Implementation excerpt

~~~python
stem = name.rsplit(".", 1)[0]
ident = re.sub(r"[^A-Za-z0-9_]", "_", stem)
if not ident or ident[0].isdigit():
    ident = "img_" + ident
…
~~~

[Source](../../../../../backend/api/processes.py#L586-L591)

## `run_pixelmath`

```python
def run_pixelmath(req: PixelMathRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
named: dict[str, Any] = {}
for other in workspace.documents.values():
    named[_safe_identifier(other.name)] = other.data
…
~~~

[Source](../../../../../backend/api/processes.py#L595-L636)

## `run_local_mask_attach`

```python
def run_local_mask_attach(req: LocalMaskSpecRequest) -> dict[str, Any]
```

> Attach a lightweight parametric or semantic Sky-Ground mask directly to target document.

[Source](../../../../../backend/api/processes.py#L640-L667)

## `run_mask_create`

```python
def run_mask_create(req: MaskCreateRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
mode = req.mode.lower()
mask_info: dict[str, Any] = {"mode": mode}
if mode == "luminance":
…
~~~

[Source](../../../../../backend/api/processes.py#L671-L749)

## `run_mask_attach`

```python
def run_mask_attach(req: MaskAttachRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
if req.mask_doc_id:
    m_doc = _doc(req.mask_doc_id)
    if m_doc.width != doc.width or m_doc.height != doc.height:
…
~~~

[Source](../../../../../backend/api/processes.py#L753-L765)

## `run_mask_detach`

```python
def run_mask_detach(req: dict[str, str]) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.get("doc_id", ""))
doc.mask_doc_id = None
doc.mask_spec = None
doc.mask_show_overlay = False
…
~~~

[Source](../../../../../backend/api/processes.py#L769-L775)

## `run_mlt`

```python
def run_mlt(req: MLTRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = mlt_denoise(doc.data, req.layers)
return _commit(doc, "MLT 小波降噪", {"layers": req.layers} if req.layers else {}, out, op="mlt")
~~~

[Source](../../../../../backend/api/processes.py#L779-L782)

## `run_deconvolution`

```python
def run_deconvolution(req: DeconvRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = rl_deconvolution(
    doc.data, req.psf_sigma, req.iterations, req.deringing, req.luminance_only
)
…
~~~

[Source](../../../../../backend/api/processes.py#L786-L797)

## `run_star_reduction`

```python
def run_star_reduction(req: StarReduceRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
out = star_reduction(doc.data, req.strength, req.radius, req.threshold_sigma)
return _commit(doc, f"缩星 ({req.strength:.2f})", _strip_doc_id(req.model_dump()), out, op="star_reduction")
~~~

[Source](../../../../../backend/api/processes.py#L801-L804)

## `run_star_separate`

```python
def run_star_separate(req: StarSeparateRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
starless, stars = separate_stars(doc.data, req.sensitivity, req.halo_radius)
base = doc.name.rsplit(".", 1)[0]
d_starless = workspace.create_document(
…
~~~

[Source](../../../../../backend/api/processes.py#L808-L821)

## `run_star_recombine`

```python
def run_star_recombine(req: StarRecombineRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
d_sl = _doc(req.starless_doc_id)
d_st = _doc(req.stars_doc_id)
try:
    out = recombine_stars(d_sl.data, d_st.data, req.star_strength)
…
~~~

[Source](../../../../../backend/api/processes.py#L825-L835)

## `run_auto_pipeline`

```python
def run_auto_pipeline(req: AutoPipelineRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
preset = AUTO_PRESETS.get(req.preset)
if preset is None:
    raise HTTPException(status_code=400, detail=f"未知的一键预设: {req.preset}")
…
~~~

[Source](../../../../../backend/api/processes.py#L839-L852)

## `run_recipe_steps`

```python
def run_recipe_steps(req: RecipeRunRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
if not req.steps:
    raise HTTPException(status_code=400, detail="配方步骤为空")
try:
…
~~~

[Source](../../../../../backend/api/processes.py#L856-L872)

## `get_process_catalog`

```python
def get_process_catalog() -> dict[str, Any]
```

> Return all registered processes and parameter schemas.

[Source](../../../../../backend/api/processes.py#L890-L892)

## `run_generic_process`

```python
def run_generic_process(req: GenericProcessRequest) -> dict[str, Any]
```

> Execute any standardized process from PROCESS_REGISTRY and commit to history.

[Source](../../../../../backend/api/processes.py#L896-L909)

## `preview_generic_process`

```python
def preview_generic_process(req: LivePreviewRequest) -> Response
```

> Non-destructive real-time preview (full downsampled or 1:1 native pixel ROI).

[Source](../../../../../backend/api/processes.py#L913-L976)

## `get_dynamic_psf`

```python
def get_dynamic_psf(req: dict[str, str]) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.get("doc_id", ""))
return {"psf": measure_psf(doc.data)}
~~~

[Source](../../../../../backend/api/processes.py#L980-L982)

## `run_clone_stamp`

```python
def run_clone_stamp(req: CloneStampRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
doc = _doc(req.doc_id)
try:
    out = apply_clone_stamp(doc.data, req.strokes)
except ValueError as exc:
…
~~~

[Source](../../../../../backend/api/processes.py#L986-L992)
