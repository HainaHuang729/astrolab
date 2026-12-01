# AstroLab reference for `backend/engine/photometry.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/photometry.py)

## `_to_lum_f64`

```python
def _to_lum_f64(frame: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/photometry.py#L26-L33)

## `track_centroid_subpixel`

```python
def track_centroid_subpixel( plane: np.ndarray, x_hint: float, y_hint: float, search_radius: int = 7, ) -> tuple[float, float, float]
```

> Refine `(x, y)` subpixel star centroid and estimate local Gaussian FWHM within `search_radius`.

[Source](../../../../../backend/engine/photometry.py#L36-L62)

## `measure_aperture_flux`

```python
def measure_aperture_flux( plane: np.ndarray, cx: float, cy: float, ap_radius: float = 6.5, sky_in: float = 10.0, sky_out: float = 15.0, gain_e_per_adu: float = 50000.0, ) -> dict[str, float]
```

> Sub-pixel circular aperture photometry with 5x5 boundary antialiasing & sigma-clipped sky annulus.

[Source](../../../../../backend/engine/photometry.py#L65-L125)

## `run_differential_photometry_sequence`

```python
def run_differential_photometry_sequence( frames: Sequence[np.ndarray], target_xy: tuple[float, float], comp_xys: Sequence[tuple[float, float]], comp_mags: Sequence[float] | None = None, check_xy: tuple[float, float] | None = None, times_jd: Sequence[float] | None = None, ap_radius: float | None = None, fwhm_scale: float = 2.85, sky_in_factor: float = 1.80, sky_out_factor: float = 2.65, target_name: str = "TARGET-VAR", filter_band: str = "V", obscode: str = "ALAB", ) -> dict[str, Any]
```

> Execute cross-frame tracked ensemble differential photometry across a sequence of exposures.

[Source](../../../../../backend/engine/photometry.py#L128-L238) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L166)

## `export_light_curve_csv`

```python
def export_light_curve_csv(points: Sequence[dict[str, Any]]) -> str
```

> Export differential photometry table to standard CSV.

[Source](../../../../../backend/engine/photometry.py#L241-L250)

## `export_light_curve_aavso`

```python
def export_light_curve_aavso( points: Sequence[dict[str, Any]], target_name: str = "TARGET-VAR", filter_band: str = "V", obscode: str = "ALAB", comp_label: str = "ENSEMBLE", check_label: str = "CHECK1", ) -> str
```

> Export light curve in official AAVSO Extended Format specification.

[Source](../../../../../backend/engine/photometry.py#L253-L279)

## `render_light_curve_png`

```python
def render_light_curve_png( result: dict[str, Any], width: int = 840, height: int = 440, ) -> bytes
```

> Render dark-room publication light-curve chart (inverted astronomical magnitude axis + error bars).

[Source](../../../../../backend/engine/photometry.py#L282-L338) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L191)
