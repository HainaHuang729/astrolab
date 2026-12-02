# AstroLab reference for `backend/engine/plugin_sandbox.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/plugin_sandbox.py)

## `default_plugin_dir`

```python
def default_plugin_dir() -> Path
```

Implementation excerpt

~~~python
override = os.environ.get("ASTROLAB_PLUGIN_DIR")
if override:
    return Path(override).expanduser().resolve()
return (Path.home() / ".astrolab" / "plugins").resolve()
~~~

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

Implementation excerpt

~~~python
guard = ast.Expr(
    value=ast.Call(
        func=ast.Name(id="_astrolab_check_deadline", ctx=ast.Load()),
        args=[],
…
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L144-L152)

## `_LoopTimeoutInjector.visit_While`

```python
def visit_While(self, node: ast.While) -> ast.AST
```

Implementation excerpt

~~~python
self.generic_visit(node)
node.body = self._inject(node.body)
return node
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L154-L157)

## `_LoopTimeoutInjector.visit_For`

```python
def visit_For(self, node: ast.For) -> ast.AST
```

Implementation excerpt

~~~python
self.generic_visit(node)
node.body = self._inject(node.body)
return node
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L159-L162)

## `_restricted_import`

```python
def _restricted_import( name: str, globals_dict: dict[str, Any] | None = None, locals_dict: dict[str, Any] | None = None, fromlist: tuple[str, ...] = (), level: int = 0, ) -> Any
```

Implementation excerpt

~~~python
if level != 0 or name not in ALLOWED_IMPORT_MODULES:
    raise PluginSecurityError(f"运行时沙盒拒绝导入模块: {name}")
if name in ("__future__", "typing"):
    return __import__(name, globals_dict, locals_dict, fromlist, level)
…
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L175-L191)

## `_build_safe_builtins`

```python
def _build_safe_builtins() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "__import__": _restricted_import,
    "abs": abs,
    "all": all,
…
~~~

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

Implementation excerpt

~~~python
dl = deadline_box[0]
if dl > 0.0 and time.perf_counter() > dl:
    raise TimeoutError("Plugin loop execution exceeded sandbox timeout")
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L259-L262)

## `load_plugin_from_source._sandboxed_runner`

```python
def _sandboxed_runner(data: np.ndarray, clean_params: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
arr_in = np.clip(np.asarray(data, dtype=np.float32), 0.0, 1.0).copy()
arr_in.setflags(write=False)

deadline_box[0] = time.perf_counter() + eff_timeout
…
~~~

[Source](../../../../../backend/engine/plugin_sandbox.py#L306-L331)

## `discover_and_register_plugins`

```python
def discover_and_register_plugins( plugin_dir: Path | str | None = None, force_reload: bool = False, ) -> dict[str, Any]
```

> Scan `~/.astrolab/plugins/` (`<= 1s`) and hot-register valid `.py` plugins while blocking malicious ones.

[Source](../../../../../backend/engine/plugin_sandbox.py#L356-L413) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L91)
