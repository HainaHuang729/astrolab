# AstroLab reference for `backend/engine/plugin_sandbox.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/plugin_sandbox.py)

## `default_plugin_dir`

```python
def default_plugin_dir() -> Path
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L95-L99)

## `validate_plugin_source_ast`

```python
def validate_plugin_source_ast(source_code: str, filename: str = "<plugin>") -> ast.Module
```

> Parse and strictly validate plugin Python AST before compilation.

[Source](../../../../../backend/engine/plugin_sandbox.py#L102-L138) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L56)

## `_LoopTimeoutInjector._inject`

```python
def _inject(self, body: list[ast.stmt]) -> list[ast.stmt]
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L144-L152)

## `_LoopTimeoutInjector.visit_While`

```python
def visit_While(self, node: ast.While) -> ast.AST
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L154-L157)

## `_LoopTimeoutInjector.visit_For`

```python
def visit_For(self, node: ast.For) -> ast.AST
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L159-L162)

## `_restricted_import`

```python
def _restricted_import( name: str, globals_dict: dict[str, Any] | None = None, locals_dict: dict[str, Any] | None = None, fromlist: tuple[str, ...] = (), level: int = 0, ) -> Any
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L175-L191)

## `_build_safe_builtins`

```python
def _build_safe_builtins() -> dict[str, Any]
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L194-L229)

## `load_plugin_from_source`

```python
def load_plugin_from_source( source_code: str, filename: str = "<plugin.py>", timeout_sec: float = 15.0, ) -> Any
```

> Validate, compile, and register a single-file Python plugin into `backend.registry`.

[Source](../../../../../backend/engine/plugin_sandbox.py#L245-L353) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L116)

## `load_plugin_from_source._astrolab_check_deadline`

```python
def _astrolab_check_deadline() -> None
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L259-L262)

## `load_plugin_from_source._sandboxed_runner`

```python
def _sandboxed_runner(data: np.ndarray, clean_params: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

[Source](../../../../../backend/engine/plugin_sandbox.py#L306-L331)

## `discover_and_register_plugins`

```python
def discover_and_register_plugins( plugin_dir: Path | str | None = None, force_reload: bool = False, ) -> dict[str, Any]
```

> Scan `~/.astrolab/plugins/` (`<= 1s`) and hot-register valid `.py` plugins while blocking malicious ones.

[Source](../../../../../backend/engine/plugin_sandbox.py#L356-L413) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L91)
