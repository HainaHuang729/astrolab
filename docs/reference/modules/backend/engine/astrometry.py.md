# AstroLab reference for `backend/engine/astrometry.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/astrometry.py)

## `format_ra`

```python
def format_ra(ra_deg: float) -> str
```

Implementation excerpt

~~~python
ra_h = (ra_deg % 360.0) / 15.0
h = int(ra_h)
m = int((ra_h - h) * 60.0)
return f"{h:02d}h{m:02d}m"
~~~

[Source](../../../../../backend/engine/astrometry.py#L36-L40)

## `format_dec`

```python
def format_dec(dec_deg: float) -> str
```

Implementation excerpt

~~~python
sign = "+" if dec_deg >= 0 else "-"
v = abs(dec_deg)
d = int(v)
m = int((v - d) * 60.0)
…
~~~

[Source](../../../../../backend/engine/astrometry.py#L43-L48)

## `lookup_dso`

```python
def lookup_dso(query: str) -> tuple[str, str, float, float, float, str] | None
```

Implementation excerpt

~~~python
return lookup_dso_by_name(query)
~~~

[Source](../../../../../backend/engine/astrometry.py#L51-L52)

## `build_tan_wcs_header`

```python
def build_tan_wcs_header( width: int, height: int, ra_deg: float, dec_deg: float, pixel_scale_arcsec: float = 2.4, rotation_deg: float = 0.0, ) -> dict[str, Any]
```

> Build standard FITS TAN-projection WCS header keywords.

[Source](../../../../../backend/engine/astrometry.py#L55-L91) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L68) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L34)

## `parse_wcs`

```python
def parse_wcs(header: dict[str, Any], width: int, height: int) -> WCS | None
```

> Parse an astropy WCS object from a document header dictionary, or return None.

[Source](../../../../../backend/engine/astrometry.py#L94-L132) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L256) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L69) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L35)

## `detect_external_solvers`

```python
def detect_external_solvers() -> dict[str, str | None]
```

> Detect optional external plate solvers installed locally on macOS.

[Source](../../../../../backend/engine/astrometry.py#L135-L143) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L83)

## `solve_with_astap`

```python
def solve_with_astap( data: np.ndarray, ra_hint_deg: float | None = None, dec_hint_deg: float | None = None, radius_deg: float = 15.0, ) -> dict[str, Any] | None
```

> Invoke local ASTAP binary if installed to produce a blind/hinted TAN WCS header.

[Source](../../../../../backend/engine/astrometry.py#L146-L172)

## `match_catalog_stars_with_mag`

```python
def match_catalog_stars_with_mag( data: np.ndarray, header: dict[str, Any], ) -> list[dict[str, Any]]
```

> Project SQLite/REF_STARS catalog via WCS and extract local aperture fluxes, mag, and B-V.

[Source](../../../../../backend/engine/astrometry.py#L175-L268)

## `match_catalog_stars_for_spcc`

```python
def match_catalog_stars_for_spcc( data: np.ndarray, header: dict[str, Any], ) -> list[dict[str, float]]
```

> Project SQLite/REF_STARS catalog via WCS and extract local aperture RGB fluxes + B-V color index.

[Source](../../../../../backend/engine/astrometry.py#L271-L287) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L77)

## `invalidate_quad_cache`

```python
def invalidate_quad_cache() -> None
```

> Clear cached sky quad-hash k-d tree after custom catalog updates.

[Source](../../../../../backend/engine/astrometry.py#L293-L296)

## `_get_dedup_sky_coords`

```python
def _get_dedup_sky_coords() -> np.ndarray
```

> Return deduplicated catalog (ra, dec) sorted brightest-first, skipping pairs < 0.02 deg.

[Source](../../../../../backend/engine/astrometry.py#L299-L319)

## `_quad_descriptor`

```python
def _quad_descriptor(pts4: np.ndarray) -> tuple[np.ndarray, int, int, int, int] | None
```

> Compute canonical 4D geometric hash invariant for a 4-point quad.

[Source](../../../../../backend/engine/astrometry.py#L322-L357)

## `_quad_descriptor._proj`

```python
def _proj(pa: np.ndarray, pb: np.ndarray, pc: np.ndarray, pd: np.ndarray) -> tuple[float, float, float, float]
```

Implementation excerpt

~~~python
u = (pb - pa) / diag
v = np.array([-u[1], u[0]], dtype=np.float64)
xc = float(np.dot(pc - pa, u)) / diag
yc = float(np.dot(pc - pa, v)) / diag
…
~~~

[Source](../../../../../backend/engine/astrometry.py#L338-L345)

## `_get_sky_quad_index`

```python
def _get_sky_quad_index() -> tuple[cKDTree | None, list[dict[str, Any]], np.ndarray]
```

Implementation excerpt

~~~python
global _QUAD_CACHE
if _QUAD_CACHE is not None:
    return _QUAD_CACHE
…
~~~

[Source](../../../../../backend/engine/astrometry.py#L360-L415)

## `_fit_similarity_2d`

```python
def _fit_similarity_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray | None
```

> Closed-form 2D similarity (rotation + uniform scale + translation) from src (N,2) to dst (N,2).

[Source](../../../../../backend/engine/astrometry.py#L418-L433)

## `blind_solve_quad_hash`

```python
def blind_solve_quad_hash( stars: list[dict[str, float]], width: int, height: int, ) -> tuple[dict[str, Any], dict[str, Any]] | None
```

> Blindly solve sky RA/Dec/scale/rotation from star positions using 4-star geometric quad hashing.

[Source](../../../../../backend/engine/astrometry.py#L436-L586) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L88)

## `fit_sip_distortion`

```python
def fit_sip_distortion( header: dict[str, Any], width: int, height: int, matched_px: np.ndarray, matched_sky: np.ndarray, ) -> tuple[dict[str, Any], float]
```

> Fit 2nd-order TAN-SIP distortion polynomial coefficients from matched star pairs.

[Source](../../../../../backend/engine/astrometry.py#L589-L648) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L96)

## `wcs_reproject_image`

```python
def wcs_reproject_image( src_data: np.ndarray, src_header: dict[str, Any], dst_header: dict[str, Any], dst_shape: tuple[int, int], ) -> np.ndarray
```

> Reproject src_data from src_header WCS grid onto dst_header WCS grid (cross-FOV registration).

[Source](../../../../../backend/engine/astrometry.py#L651-L678) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L250) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L103)

## `solve_astrometry`

```python
def solve_astrometry( data: np.ndarray, header: dict[str, Any], object_hint: str | None = None, ra_deg: float | None = None, dec_deg: float | None = None, focal_mm: float | None = None, pixel_um: float | None = None, pixel_scale_arcsec: float | None = None, rotation_deg: float = 0.0, use_external: bool = False, blind: bool = False, fit_sip: bool = False, ) -> tuple[dict[str, Any], dict[str, Any]]
```

> Solve TAN/TAN-SIP WCS via ASTAP, quad-hash blind solver, or optical center hint.

[Source](../../../../../backend/engine/astrometry.py#L681-L842) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L28)

## `compute_annotations`

```python
def compute_annotations( header: dict[str, Any], width: int, height: int, show_grid: bool = True, show_dso: bool = True, show_stars: bool = True, catalogs: list[str] | None = None, show_compass: bool = True, ) -> dict[str, Any]
```

> Project RA/Dec grid, multi-catalog DSO ellipses, photometric stars, and N-E compass to pixel coords.

[Source](../../../../../backend/engine/astrometry.py#L845-L1063) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L40) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L56)

## `render_annotated_png`

```python
def render_annotated_png( data: np.ndarray, header: dict[str, Any], stf_enabled: bool = True, stf_params: dict[str, list[float]] | None = None, catalogs: list[str] | None = None, show_grid: bool = True, show_stars: bool = True, show_compass: bool = True, nameplate: bool = False, title: str | None = None, subtitle: str | None = None, ) -> bytes
```

> Burn-in vector WCS grid, multi-catalog ellipses, decluttered labels, N-E compass, and optional observatory nameplate.

[Source](../../../../../backend/engine/astrometry.py#L1066-L1186) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L61) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L192)
