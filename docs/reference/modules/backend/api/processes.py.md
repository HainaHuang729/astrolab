# AstroLab reference for `backend/api/processes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/processes.py)

## `_doc`

```python
def _doc(doc_id: str) -> Document
```

[Source](../../../../../backend/api/processes.py#L61-L65)

## `_commit`

```python
def _commit( doc: Document, label: str, params: dict[str, Any], out: Any, respect_mask: bool = True, op: str = "", meta: dict[str, Any] | None = None, ) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L68-L80)

## `_strip_doc_id`

```python
def _strip_doc_id(d: dict[str, Any]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L83-L84)

## `run_abe`

```python
def run_abe(req: ABERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L345-L356)

## `run_dbe_auto_samples`

```python
def run_dbe_auto_samples(req: DBEAutoRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L360-L365)

## `run_dbe`

```python
def run_dbe(req: DBERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L369-L395)

## `run_gradient_correction`

```python
def run_gradient_correction(req: GCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L399-L416)

## `run_bg_neutral`

```python
def run_bg_neutral(req: BGNeutralRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L420-L426)

## `run_color_calib`

```python
def run_color_calib(req: ColorCalibRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L430-L436)

## `run_spcc`

```python
def run_spcc(req: SPCCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L440-L456)

## `run_nbn`

```python
def run_nbn(req: NBNRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L460-L481)

## `run_scnr`

```python
def run_scnr(req: SCNRRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L485-L491)

## `run_channel_extract`

```python
def run_channel_extract(req: ChannelExtractRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L495-L505)

## `run_channel_combine`

```python
def run_channel_combine(req: ChannelCombineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L509-L528)

## `run_histogram`

```python
def run_histogram(req: HistogramRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L532-L535)

## `run_curves`

```python
def run_curves(req: CurvesRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L539-L545)

## `run_arcsinh`

```python
def run_arcsinh(req: ArcsinhRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L549-L552)

## `run_ghs`

```python
def run_ghs(req: GHSRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L556-L559)

## `run_mas`

```python
def run_mas(req: MASRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L563-L576)

## `run_hdrmt`

```python
def run_hdrmt(req: HDRMTRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L580-L583)

## `run_lhe`

```python
def run_lhe(req: LHERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L587-L590)

## `_safe_identifier`

```python
def _safe_identifier(name: str) -> str
```

[Source](../../../../../backend/api/processes.py#L593-L598)

## `run_pixelmath`

```python
def run_pixelmath(req: PixelMathRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L602-L643)

## `run_local_mask_attach`

```python
def run_local_mask_attach(req: LocalMaskSpecRequest) -> dict[str, Any]
```

> Attach a lightweight parametric or semantic Sky-Ground mask directly to target document.

[Source](../../../../../backend/api/processes.py#L647-L675)

## `run_mask_create`

```python
def run_mask_create(req: MaskCreateRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L679-L758)

## `run_mask_attach`

```python
def run_mask_attach(req: MaskAttachRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L762-L774)

## `run_mask_detach`

```python
def run_mask_detach(req: dict[str, str]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L778-L784)

## `run_mlt`

```python
def run_mlt(req: MLTRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L788-L791)

## `run_deconvolution`

```python
def run_deconvolution(req: DeconvRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L795-L806)

## `run_star_reduction`

```python
def run_star_reduction(req: StarReduceRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L810-L813)

## `run_star_separate`

```python
def run_star_separate(req: StarSeparateRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L817-L830)

## `run_star_recombine`

```python
def run_star_recombine(req: StarRecombineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L834-L844)

## `run_auto_pipeline`

```python
def run_auto_pipeline(req: AutoPipelineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L848-L861)

## `run_recipe_steps`

```python
def run_recipe_steps(req: RecipeRunRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L865-L881)

## `get_process_catalog`

```python
def get_process_catalog() -> dict[str, Any]
```

> Return all registered processes and parameter schemas.

[Source](../../../../../backend/api/processes.py#L899-L901)

## `run_generic_process`

```python
def run_generic_process(req: GenericProcessRequest) -> dict[str, Any]
```

> Execute any standardized process from PROCESS_REGISTRY and commit to history.

[Source](../../../../../backend/api/processes.py#L905-L918)

## `preview_generic_process`

```python
def preview_generic_process(req: LivePreviewRequest) -> Response
```

> Non-destructive real-time preview (full downsampled or 1:1 native pixel ROI).

[Source](../../../../../backend/api/processes.py#L922-L985)

## `get_dynamic_psf`

```python
def get_dynamic_psf(req: dict[str, str]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L989-L991)

## `run_clone_stamp`

```python
def run_clone_stamp(req: CloneStampRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L995-L1001)
