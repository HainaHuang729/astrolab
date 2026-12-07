# AstroLab reference for `backend/api/v115_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v115_routes.py)

## `list_plugins_endpoint`

```python
def list_plugins_endpoint() -> dict[str, Any]
```

[Source](../../../../../backend/api/v115_routes.py#L47-L48)

## `reload_plugins_endpoint`

```python
def reload_plugins_endpoint() -> dict[str, Any]
```

[Source](../../../../../backend/api/v115_routes.py#L52-L53)

## `install_plugin_endpoint`

```python
def install_plugin_endpoint(req: InstallPluginRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v115_routes.py#L57-L69)

## `run_photometry_on_docs_endpoint`

```python
def run_photometry_on_docs_endpoint(req: PhotometryDocsRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/v115_routes.py#L73-L95)

## `run_demo_exoplanet_transit_endpoint`

```python
def run_demo_exoplanet_transit_endpoint(n_frames: int = 40) -> dict[str, Any]
```

> Synthesize a realistic 40-frame exoplanet transit sequence with seeing & thin clouds and measure it.

[Source](../../../../../backend/api/v115_routes.py#L99-L159)
