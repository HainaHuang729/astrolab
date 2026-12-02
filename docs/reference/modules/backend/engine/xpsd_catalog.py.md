# AstroLab reference for `backend/engine/xpsd_catalog.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/xpsd_catalog.py)

## `compute_sensor_bandpass`

```python
def compute_sensor_bandpass(sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut") -> tuple[np.ndarray, np.ndarray, np.ndarray]
```

> Return `(R_resp, G_resp, B_resp)` over `WAVELENGTH_NM` including sensor QE and filter transmission.

[Source](../../../../../backend/engine/xpsd_catalog.py#L74-L82)

## `synthesize_gaia_xpsd_sed`

```python
def synthesize_gaia_xpsd_sed(teff: float, vmag: float, logg: float = 4.2) -> np.ndarray
```

> Synthesize Gaia XP-equivalent photon flux density `F_photon(lambda)` across 380..720 nm.

[Source](../../../../../backend/engine/xpsd_catalog.py#L85-L100)

## `integrate_synthetic_rgb_flux`

```python
def integrate_synthetic_rgb_flux( sed_35: np.ndarray, sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut", ) -> tuple[float, float, float]
```

> Integrate 35-bin XPSD spectrum through sensor QE x filter curves into `(F_R, F_G, F_B)`.

[Source](../../../../../backend/engine/xpsd_catalog.py#L103-L115)

## `OfflineXPSDPackManager.__init__`

```python
def __init__(self) -> None
```

Implementation excerpt

~~~python
self._mounted: dict[str, Path] = {}
~~~

[Source](../../../../../backend/engine/xpsd_catalog.py#L121-L122)

## `OfflineXPSDPackManager.list_mounted`

```python
def list_mounted(self) -> list[dict[str, Any]]
```

Implementation excerpt

~~~python
out = []
for pack_id, path in sorted(self._mounted.items()):
    size_kb = round(path.stat().st_size / 1024.0, 1) if path.exists() else 0.0
    out.append({"pack_id": pack_id, "path": str(path), "size_kb": size_kb})
…
~~~

[Source](../../../../../backend/engine/xpsd_catalog.py#L124-L129)

## `OfflineXPSDPackManager.mount_pack`

```python
def mount_pack(self, pack_id: str, db_path: Path | str) -> dict[str, Any]
```

Implementation excerpt

~~~python
p = Path(db_path).expanduser().resolve()
if not p.exists():
    raise FileNotFoundError(f"离线 XPSD 星表包不存在: {p}")
with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as conn:
…
~~~

[Source](../../../../../backend/engine/xpsd_catalog.py#L131-L138)

## `OfflineXPSDPackManager.unmount_pack`

```python
def unmount_pack(self, pack_id: str) -> None
```

Implementation excerpt

~~~python
self._mounted.pop(pack_id, None)
~~~

[Source](../../../../../backend/engine/xpsd_catalog.py#L140-L141)

## `OfflineXPSDPackManager.query_cone`

```python
def query_cone( self, ra_deg: float, dec_deg: float, fov_deg: float = 2.0, mag_limit: float = 16.5, pack_id: str | None = None, sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut", ) -> dict[str, Any]
```

> Query `fov_deg x fov_deg` sky region in `<= 15ms` using `(dec_bin, ra_bin)` integer B-Tree buckets.

[Source](../../../../../backend/engine/xpsd_catalog.py#L143-L228)

## `build_offline_xpsd_pack`

```python
def build_offline_xpsd_pack( dest_path: Path | str, stars: list[dict[str, Any]] | None = None, n_allsky_background: int = 12000, focus_ra: float = 83.82, focus_dec: float = -5.39, n_focus_stars: int = 180, seed: int = 1102, ) -> dict[str, Any]
```

> Create a spatial-bucketed WITHOUT ROWID SQLite + FP16 XPSD spectral index pack.

[Source](../../../../../backend/engine/xpsd_catalog.py#L231-L316) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L79)

## `calibrate_spcc_spfc_with_xpsd`

```python
def calibrate_spcc_spfc_with_xpsd( image: np.ndarray, measured_stars: list[dict[str, float]], catalog_stars: list[dict[str, Any]], white_ref_teff: float = 5778.0, sensor_id: str = "sony_imx455", filter_id: str = "uv_ir_cut", ) -> tuple[np.ndarray, dict[str, Any]]
```

> Offline XPSD-driven SPCC + SPFC regression returning calibrated RGB image & per-channel R^2.

[Source](../../../../../backend/engine/xpsd_catalog.py#L319-L394) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L115)

## `calibrate_spcc_spfc_with_xpsd._fit_slope_r2`

```python
def _fit_slope_r2(obs: list[float], ref: list[float]) -> tuple[float, float]
```

Implementation excerpt

~~~python
x = np.asarray(ref, dtype=np.float64)
y = np.asarray(obs, dtype=np.float64)
# Through-origin weighted linear regression y = slope * x (background already aperture-subtracted)
slope = float(np.sum(x * y) / max(float(np.sum(x * x)), 1e-18))
…
~~~

[Source](../../../../../backend/engine/xpsd_catalog.py#L355-L364)
