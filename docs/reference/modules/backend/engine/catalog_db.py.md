# AstroLab reference for `backend/engine/catalog_db.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/catalog_db.py)

## `_resolve_default_catalog_db`

```python
def _resolve_default_catalog_db() -> Path
```

[Source](../../../../../backend/engine/catalog_db.py#L14-L21)

## `_ang_sep_deg`

```python
def _ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float
```

[Source](../../../../../backend/engine/catalog_db.py#L26-L29)

## `_connect`

```python
def _connect(db_path: Path | None = None) -> sqlite3.Connection
```

[Source](../../../../../backend/engine/catalog_db.py#L32-L37)

## `ensure_catalog_db`

```python
def ensure_catalog_db(db_path: Path | None = None) -> Path
```

> Ensure SQLite catalog schema exists, spatial indexes are built, and built-in data is seeded.

[Source](../../../../../backend/engine/catalog_db.py#L40-L104)

## `get_catalog_db_stats`

```python
def get_catalog_db_stats(db_path: Path | None = None) -> dict[str, Any]
```

> Return SQLite catalog counts grouped by star source and DSO catalog.

[Source](../../../../../backend/engine/catalog_db.py#L107-L133) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L64)

## `query_stars_cone`

```python
def query_stars_cone( ra_deg: float, dec_deg: float, radius_deg: float = 2.0, max_mag: float = 16.0, limit: int = 500, db_path: Path | None = None, ) -> list[dict[str, Any]]
```

> Fast spatial B-Tree indexed cone query for stars around (ra_deg, dec_deg).

[Source](../../../../../backend/engine/catalog_db.py#L136-L230) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L81)

## `query_dso_cone`

```python
def query_dso_cone( ra_deg: float, dec_deg: float, radius_deg: float = 5.0, catalogs: list[str] | None = None, db_path: Path | None = None, ) -> list[dict[str, Any]]
```

> Fast spatial B-Tree indexed cone query for DSO entries around (ra_deg, dec_deg).

[Source](../../../../../backend/engine/catalog_db.py#L233-L285) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L83)

## `list_bright_stars`

```python
def list_bright_stars( limit: int = 400, db_path: Path | None = None, ) -> list[tuple[str, float, float, float, float, str]]
```

> Return brightest stars across builtin, Gaia, and custom imports for Quad-Hash indexing.

[Source](../../../../../backend/engine/catalog_db.py#L288-L317)

## `upsert_gaia_stars`

```python
def upsert_gaia_stars(stars: list[dict[str, Any]], db_path: Path | None = None) -> int
```

> Persist online Gaia DR3 cone stars into local SQLite for offline reuse.

[Source](../../../../../backend/engine/catalog_db.py#L320-L357)

## `_pick_col`

```python
def _pick_col(row_lower: dict[str, str], aliases: tuple[str, ...]) -> str | None
```

[Source](../../../../../backend/engine/catalog_db.py#L360-L364)

## `import_custom_csv`

```python
def import_custom_csv( csv_text: str, catalog_name: str = "custom", kind: str = "stars", db_path: Path | None = None, ) -> dict[str, Any]
```

> Import a user CSV star or DSO catalog into local SQLite with coordinate validation.

[Source](../../../../../backend/engine/catalog_db.py#L367-L486) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L74)

## `clear_custom_catalog`

```python
def clear_custom_catalog(catalog_name: str = "custom", db_path: Path | None = None) -> dict[str, Any]
```

> Delete user-imported entries matching catalog_name (never touches built-in catalogs).

[Source](../../../../../backend/engine/catalog_db.py#L489-L509) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L86)
