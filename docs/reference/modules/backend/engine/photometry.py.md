# AstroLab reference for `backend/engine/photometry.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/photometry.py)

## `_to_lum_f64`

```python
def _to_lum_f64(frame: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if frame.ndim == 2:
    return np.asarray(frame, dtype=np.float64)
return (
    0.2126 * frame[..., 0].astype(np.float64)
…
~~~

[Source](../../../../../backend/engine/photometry.py#L27-L34)

## `track_centroid_subpixel`

```python
def track_centroid_subpixel( plane: np.ndarray, x_hint: float, y_hint: float, search_radius: int = 7, ) -> tuple[float, float, float]
```

> Refine `(x, y)` subpixel star centroid and estimate local Gaussian FWHM within `search_radius`.

[Source](../../../../../backend/engine/photometry.py#L37-L63)

## `measure_aperture_flux`

```python
def measure_aperture_flux( plane: np.ndarray, cx: float, cy: float, ap_radius: float = 6.5, sky_in: float = 10.0, sky_out: float = 15.0, gain_e_per_adu: float = 50000.0, ) -> dict[str, float]
```

> Sub-pixel circular aperture photometry with 5x5 boundary antialiasing & sigma-clipped sky annulus.

[Source](../../../../../backend/engine/photometry.py#L66-L126)

## `observation_metadata`

```python
def observation_metadata( headers: Sequence[dict[str, Any]], times_jd: Sequence[float] | None = None, filter_band: str | None = None, ) -> tuple[list[float], str]
```

> Resolve UTC exposure midpoints and the filter for a single-band sequence.

[Source](../../../../../backend/engine/photometry.py#L129-L174)

## `run_differential_photometry_sequence`

```python
def run_differential_photometry_sequence( frames: Sequence[np.ndarray], target_xy: tuple[float, float], comp_xys: Sequence[tuple[float, float]], comp_mags: Sequence[float] | None = None, check_xy: tuple[float, float] | None = None, times_jd: Sequence[float] | None = None, ap_radius: float | None = None, fwhm_scale: float = 2.85, sky_in_factor: float = 1.80, sky_out_factor: float = 2.65, target_name: str | None = None, filter_band: str = "V", obscode: str | None = None, chart: str | None = None, comp_label: str | None = None, check_label: str | None = None, ) -> dict[str, Any]
```

> Execute cross-frame tracked ensemble differential photometry across a sequence of exposures.

[Source](../../../../../backend/engine/photometry.py#L177-L318) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L166)

## `export_light_curve_csv`

```python
def export_light_curve_csv(points: Sequence[dict[str, Any]], filter_band: str | None = None) -> str
```

> Export differential photometry table to standard CSV.

[Source](../../../../../backend/engine/photometry.py#L321-L335)

## `export_light_curve_aavso`

```python
def export_light_curve_aavso( points: Sequence[dict[str, Any]], target_name: str | None = None, filter_band: str = "V", obscode: str | None = None, comp_label: str | None = None, check_label: str | None = None, chart: str | None = None, ) -> str
```

> Write standardized AAVSO measurements with observer-supplied identifiers.

[Source](../../../../../backend/engine/photometry.py#L338-L381)

## `render_light_curve_png`

```python
def render_light_curve_png( result: dict[str, Any], width: int = 840, height: int = 440, ) -> bytes
```

> Render dark-room publication light-curve chart (inverted astronomical magnitude axis + error bars).

[Source](../../../../../backend/engine/photometry.py#L384-L440) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L191)
