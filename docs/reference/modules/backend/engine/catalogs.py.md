# AstroLab reference for `backend/engine/catalogs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/catalogs.py)

## `catalog_summary`

```python
def catalog_summary() -> dict[str, Any]
```

Implementation excerpt

~~~python
counts = {
    "messier": len(MESSIER_CATALOG),
    "caldwell_ngc": len(CALDWELL_NGC_CATALOG),
    "sharpless": len(SHARPLESS_CATALOG),
…
~~~

[Source](../../../../../backend/engine/catalogs.py#L457-L466) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L44)

## `get_dso_catalog`

```python
def get_dso_catalog(catalogs: list[str] | None = None) -> list[dict[str, Any]]
```

Implementation excerpt

~~~python
wanted = {c.strip().lower() for c in catalogs if c.strip()} if catalogs else None
out: list[dict[str, Any]] = []
for oid, cat, cn, ra, dec, maj, min_am, pa, mag, otype in ALL_DSO:
    if wanted and cat not in wanted and "all" not in wanted:
…
~~~

[Source](../../../../../backend/engine/catalogs.py#L469-L489) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L51)

## `lookup_dso_by_name`

```python
def lookup_dso_by_name(query: str) -> tuple[str, str, float, float, float, str] | None
```

Implementation excerpt

~~~python
q = query.strip().lower().replace(" ", "")
if not q:
    return None
for oid, _cat, cn, ra, dec, maj, _min, _pa, _mag, otype in ALL_DSO:
…
~~~

[Source](../../../../../backend/engine/catalogs.py#L492-L502)

## `_angular_sep_deg`

```python
def _angular_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float
```

Implementation excerpt

~~~python
r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
cos_ang = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
return math.degrees(math.acos(max(-1.0, min(1.0, cos_ang))))
~~~

[Source](../../../../../backend/engine/catalogs.py#L505-L508)

## `query_online_gaia_cone`

```python
def query_online_gaia_cone( ra_deg: float, dec_deg: float, radius_deg: float = 0.8, limit: int = 80, ) -> dict[str, Any]
```

> Query ESA Gaia DR3 TAP service with local JSON cache and graceful offline fallback.

[Source](../../../../../backend/engine/catalogs.py#L511-L588)
