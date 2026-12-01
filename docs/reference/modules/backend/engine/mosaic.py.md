# AstroLab reference for `backend/engine/mosaic.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/mosaic.py)

## `_match_affine_to_anchor`

```python
def _match_affine_to_anchor( src_img: np.ndarray, anchor_stars: list[dict[str, float]], src_stars: list[dict[str, float]], ) -> tuple[np.ndarray, int]
```

> Estimate 2x3 similarity transform mapping src_img -> anchor coordinate frame.

[Source](../../../../../backend/engine/mosaic.py#L16-L52)

## `_match_overlap_photometry`

```python
def _match_overlap_photometry( panel: np.ndarray, panel_mask: np.ndarray, ref_canvas: np.ndarray, ref_mask: np.ndarray, ) -> np.ndarray
```

> Match panel linear offset & scale to accumulated mosaic inside overlap region.

[Source](../../../../../backend/engine/mosaic.py#L55-L87)

## `_poisson_blend_mosaic`

```python
def _poisson_blend_mosaic( warped_panels: list[np.ndarray], panel_covs: list[np.ndarray], panel_weights: list[np.ndarray], base_mosaic: np.ndarray, ) -> np.ndarray
```

> Solve Neumann 2D Poisson equation via DCT over blended panel gradients for seamless mosaic stitching.

[Source](../../../../../backend/engine/mosaic.py#L90-L154)

## `stitch_mosaic`

```python
def stitch_mosaic( panels: list[tuple[str, np.ndarray]], feather_px: int = 48, match_gradients: bool = True, blend_mode: str = "feather", ) -> tuple[np.ndarray, dict[str, Any]]
```

> Register overlapping panels and blend seamlessly via distance feathering or Poisson gradient fusion.

[Source](../../../../../backend/engine/mosaic.py#L157-L275) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L51) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L157)

## `generate_synthetic_mosaic_panels`

```python
def generate_synthetic_mosaic_panels(seed: int = 24) -> list[tuple[str, np.ndarray]]
```

> Generate two overlapping 440x360 panels from a 680x440 nebula field for mosaic demo/testing.

[Source](../../../../../backend/engine/mosaic.py#L278-L288) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L49) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L156)
