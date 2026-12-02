# AstroLab reference for `backend/engine/palette_live.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/palette_live.py)

## `mix_dynamic_narrowband`

```python
def mix_dynamic_narrowband( sii: np.ndarray, ha: np.ndarray, oiii: np.ndarray, mode: str = "foraxx", sii_weight: float = 1.0, ha_weight: float = 1.0, oiii_weight: float = 1.0, foraxx_power: float = 1.0, scnr_green: float = 0.35, highlight_compress: float = 0.25, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Continuous real-time Dynamic Foraxx / SHO / HOO / HSO narrowband palette synthesis.

[Source](../../../../../backend/engine/palette_live.py#L42-L106) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L88)

## `mix_dynamic_narrowband_doc`

```python
def mix_dynamic_narrowband_doc( data: np.ndarray, mode: str = "foraxx", sii_weight: float = 1.15, ha_weight: float = 1.0, oiii_weight: float = 1.25, foraxx_power: float = 1.0, scnr_green: float = 0.35, highlight_compress: float = 0.25, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Registry adapter operating directly on a 3-channel `(SII, Ha, OIII)` or `(Ha, OIII, OIII)` document.

[Source](../../../../../backend/engine/palette_live.py#L109-L133)

## `GaiaRegionalPackManager.__init__`

```python
def __init__(self, pack_dir: str | Path) -> None
```

Implementation excerpt

~~~python
self.pack_dir = Path(pack_dir)
self.pack_dir.mkdir(parents=True, exist_ok=True)
~~~

[Source](../../../../../backend/engine/palette_live.py#L139-L141)

## `GaiaRegionalPackManager._pack_file`

```python
def _pack_file(self, pack_id: str) -> Path
```

Implementation excerpt

~~~python
return self.pack_dir / f"{pack_id}.gaia_dr3.npz"
~~~

[Source](../../../../../backend/engine/palette_live.py#L143-L144)

## `GaiaRegionalPackManager.list_packs`

```python
def list_packs(self) -> list[dict[str, Any]]
```

Implementation excerpt

~~~python
items: list[dict[str, Any]] = []
for pid, meta in REGIONAL_PACK_CATALOG.items():
    fp = self._pack_file(pid)
    installed = fp.is_file()
…
~~~

[Source](../../../../../backend/engine/palette_live.py#L146-L165)

## `GaiaRegionalPackManager.generate_offline_seed_pack`

```python
def generate_offline_seed_pack(self, pack_id: str, star_count: int = 1200) -> dict[str, Any]
```

Implementation excerpt

~~~python
if pack_id not in REGIONAL_PACK_CATALOG:
    raise ValueError(f"未知的 Gaia 区域星表包: {pack_id}")
meta = REGIONAL_PACK_CATALOG[pack_id]
rng = np.random.default_rng(abs(hash(pack_id)) % (2**31 - 1))
…
~~~

[Source](../../../../../backend/engine/palette_live.py#L167-L188)

## `GaiaRegionalPackManager.query_cone`

```python
def query_cone(self, ra_deg: float, dec_deg: float, radius_deg: float = 5.0, max_mag: float = 15.0) -> list[dict[str, float]]
```

Implementation excerpt

~~~python
ra0 = np.radians(float(ra_deg))
dec0 = np.radians(float(dec_deg))
cos_lim = float(np.cos(np.radians(radius_deg)))
results: list[dict[str, float]] = []
…
~~~

[Source](../../../../../backend/engine/palette_live.py#L190-L223)
