# AstroLab reference for `backend/engine/catalogs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/catalogs.py)

## `catalog_summary`

```python
def catalog_summary() -> dict[str, Any]
```

[Source](../../../../../backend/engine/catalogs.py#L457-L466) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L44)

## `get_dso_catalog`

```python
def get_dso_catalog(catalogs: list[str] | None = None) -> list[dict[str, Any]]
```

[Source](../../../../../backend/engine/catalogs.py#L469-L489) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L51)

## `lookup_dso_by_name`

```python
def lookup_dso_by_name(query: str) -> tuple[str, str, float, float, float, str] | None
```

[Source](../../../../../backend/engine/catalogs.py#L492-L502)

## `_angular_sep_deg`

```python
def _angular_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float
```

[Source](../../../../../backend/engine/catalogs.py#L505-L508)

## `query_online_gaia_cone`

```python
def query_online_gaia_cone( ra_deg: float, dec_deg: float, radius_deg: float = 0.8, limit: int = 80, ) -> dict[str, Any]
```

> Query ESA Gaia DR3 TAP service with local JSON cache and graceful offline fallback.

[Source](../../../../../backend/engine/catalogs.py#L511-L588)
