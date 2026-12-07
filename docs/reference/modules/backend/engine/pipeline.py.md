# AstroLab reference for `backend/engine/pipeline.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/pipeline.py)

## `apply_single_step`

```python
def apply_single_step( data: np.ndarray, op: str, params: dict[str, Any] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Execute one canonical processing operation via the centralized Process Registry.

[Source](../../../../../backend/engine/pipeline.py#L60-L66)

## `execute_recipe`

```python
def execute_recipe( data: np.ndarray, steps: list[dict[str, Any]], *, header: dict[str, Any] | None = None, ) -> tuple[np.ndarray, list[dict[str, Any]]]
```

> Run a list of recipe steps sequentially and return (result, execution_log).

[Source](../../../../../backend/engine/pipeline.py#L69-L100) · [Call site in process_registry_demo.py](../../../../../examples/process_registry_demo.py#L44) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L175)
