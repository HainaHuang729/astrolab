# AstroLab reference for `backend/api/v115_routes.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/v115_routes.py)

## `list_plugins_endpoint`

```python
def list_plugins_endpoint() -> dict[str, Any]
```

Implementation excerpt

~~~python
return discover_and_register_plugins(force_reload=False)
~~~

[Source](../../../../../backend/api/v115_routes.py#L50-L51)

## `reload_plugins_endpoint`

```python
def reload_plugins_endpoint() -> dict[str, Any]
```

Implementation excerpt

~~~python
return discover_and_register_plugins(force_reload=True)
~~~

[Source](../../../../../backend/api/v115_routes.py#L55-L56)

## `install_plugin_endpoint`

```python
def install_plugin_endpoint(req: InstallPluginRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    validate_plugin_source_ast(req.source_code, filename=req.filename)
except PluginSecurityError as exc:
    raise HTTPException(status_code=400, detail={"blocked": True, "reason": str(exc)}) from exc
…
~~~

[Source](../../../../../backend/api/v115_routes.py#L60-L72)

## `run_photometry_on_docs_endpoint`

```python
def run_photometry_on_docs_endpoint(req: PhotometryDocsRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    docs = [workspace.get_doc(did) for did in req.doc_ids]
    times_jd, band = observation_metadata([doc.header for doc in docs], req.times_jd, req.filter_band)
    order = sorted(range(len(docs)), key=times_jd.__getitem__)
…
~~~

[Source](../../../../../backend/api/v115_routes.py#L76-L98)

## `run_demo_exoplanet_transit_endpoint`

```python
def run_demo_exoplanet_transit_endpoint(n_frames: int = 40) -> dict[str, Any]
```

> Synthesize a realistic 40-frame exoplanet transit sequence with seeing & thin clouds and measure it.

[Source](../../../../../backend/api/v115_routes.py#L102-L162)
