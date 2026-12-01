# AstroLab reference for `backend/api/processes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/processes.py)

## `_doc`

```python
def _doc(doc_id: str) -> Document
```

[Source](../../../../../backend/api/processes.py#L61-L65)

## `_commit`

```python
def _commit( doc: Document, label: str, params: dict[str, Any], out: Any, respect_mask: bool = True, op: str = "", ) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L68-L79)

## `_strip_doc_id`

```python
def _strip_doc_id(d: dict[str, Any]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L82-L83)

## `run_abe`

```python
def run_abe(req: ABERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L339-L348)

## `run_dbe_auto_samples`

```python
def run_dbe_auto_samples(req: DBEAutoRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L352-L357)

## `run_dbe`

```python
def run_dbe(req: DBERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L361-L387)

## `run_gradient_correction`

```python
def run_gradient_correction(req: GCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L391-L408)

## `run_bg_neutral`

```python
def run_bg_neutral(req: BGNeutralRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L412-L418)

## `run_color_calib`

```python
def run_color_calib(req: ColorCalibRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L422-L428)

## `run_spcc`

```python
def run_spcc(req: SPCCRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L432-L448)

## `run_nbn`

```python
def run_nbn(req: NBNRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L452-L473)

## `run_scnr`

```python
def run_scnr(req: SCNRRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L477-L483)

## `run_channel_extract`

```python
def run_channel_extract(req: ChannelExtractRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L487-L497)

## `run_channel_combine`

```python
def run_channel_combine(req: ChannelCombineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L501-L520)

## `run_histogram`

```python
def run_histogram(req: HistogramRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L524-L527)

## `run_curves`

```python
def run_curves(req: CurvesRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L531-L537)

## `run_arcsinh`

```python
def run_arcsinh(req: ArcsinhRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L541-L544)

## `run_ghs`

```python
def run_ghs(req: GHSRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L548-L551)

## `run_mas`

```python
def run_mas(req: MASRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L555-L568)

## `run_hdrmt`

```python
def run_hdrmt(req: HDRMTRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L572-L575)

## `run_lhe`

```python
def run_lhe(req: LHERequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L579-L582)

## `_safe_identifier`

```python
def _safe_identifier(name: str) -> str
```

[Source](../../../../../backend/api/processes.py#L585-L590)

## `run_pixelmath`

```python
def run_pixelmath(req: PixelMathRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L594-L632)

## `run_local_mask_attach`

```python
def run_local_mask_attach(req: LocalMaskSpecRequest) -> dict[str, Any]
```

> Attach a lightweight parametric or semantic Sky-Ground mask directly to target document.

[Source](../../../../../backend/api/processes.py#L636-L663)

## `run_mask_create`

```python
def run_mask_create(req: MaskCreateRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L667-L745)

## `run_mask_attach`

```python
def run_mask_attach(req: MaskAttachRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L749-L761)

## `run_mask_detach`

```python
def run_mask_detach(req: dict[str, str]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L765-L771)

## `run_mlt`

```python
def run_mlt(req: MLTRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L775-L778)

## `run_deconvolution`

```python
def run_deconvolution(req: DeconvRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L782-L793)

## `run_star_reduction`

```python
def run_star_reduction(req: StarReduceRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L797-L800)

## `run_star_separate`

```python
def run_star_separate(req: StarSeparateRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L804-L817)

## `run_star_recombine`

```python
def run_star_recombine(req: StarRecombineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L821-L831)

## `run_auto_pipeline`

```python
def run_auto_pipeline(req: AutoPipelineRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L835-L848)

## `run_recipe_steps`

```python
def run_recipe_steps(req: RecipeRunRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L852-L868)

## `get_process_catalog`

```python
def get_process_catalog() -> dict[str, Any]
```

> Return all registered processes and parameter schemas.

[Source](../../../../../backend/api/processes.py#L886-L888)

## `run_generic_process`

```python
def run_generic_process(req: GenericProcessRequest) -> dict[str, Any]
```

> Execute any standardized process from PROCESS_REGISTRY and commit to history.

[Source](../../../../../backend/api/processes.py#L892-L905)

## `preview_generic_process`

```python
def preview_generic_process(req: LivePreviewRequest) -> Response
```

> Non-destructive real-time preview (full downsampled or 1:1 native pixel ROI).

[Source](../../../../../backend/api/processes.py#L909-L972)

## `get_dynamic_psf`

```python
def get_dynamic_psf(req: dict[str, str]) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L976-L978)

## `run_clone_stamp`

```python
def run_clone_stamp(req: CloneStampRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/processes.py#L982-L988)
