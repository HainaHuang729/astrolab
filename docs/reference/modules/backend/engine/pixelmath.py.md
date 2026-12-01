# AstroLab reference for `backend/engine/pixelmath.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/pixelmath.py)

## `_fn_iif`

```python
def _fn_iif(cond: Any, a: Any, b: Any) -> np.ndarray | float
```

Implementation excerpt

~~~python
return np.where(np.asarray(cond, dtype=bool), a, b)
~~~

[Source](../../../../../backend/engine/pixelmath.py#L38-L39)

## `_fn_clamp`

```python
def _fn_clamp(x: Any, lo: float = 0.0, hi: float = 1.0) -> np.ndarray | float
```

Implementation excerpt

~~~python
return np.clip(x, float(lo), float(hi))
~~~

[Source](../../../../../backend/engine/pixelmath.py#L42-L43)

## `_preprocess_expr`

```python
def _preprocess_expr(expr: str) -> str
```

> Translate '$T' tokens to '_T' so Python AST parser accepts them cleanly.

[Source](../../../../../backend/engine/pixelmath.py#L65-L67)

## `_eval_ast`

```python
def _eval_ast(node: ast.AST, env: dict[str, np.ndarray], channel_idx: int | None) -> Any
```

Implementation excerpt

~~~python
if isinstance(node, ast.Expression):
    return _eval_ast(node.body, env, channel_idx)

if isinstance(node, ast.Constant):
…
~~~

[Source](../../../../../backend/engine/pixelmath.py#L70-L144)

## `evaluate_pixelmath`

```python
def evaluate_pixelmath( target_data: np.ndarray, named_images: dict[str, np.ndarray], use_single: bool = True, expr_rgb: str = "$T", expr_r: str = "$T[0]", expr_g: str = "$T[1]", expr_b: str = "$T[2]", *, used_images: set[str] | None = None, ) -> np.ndarray
```

> Safely evaluate PixelMath expressions against $T and open named documents.

[Source](../../../../../backend/engine/pixelmath.py#L147-L196) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L139)

## `evaluate_pixelmath._run_expr`

```python
def _run_expr(raw_expr: str, ch_idx: int | None, ref_shape: tuple[int, ...]) -> np.ndarray
```

Implementation excerpt

~~~python
code = _preprocess_expr(raw_expr)
if not code:
    raise ValueError("表达式不能为空")
try:
…
~~~

[Source](../../../../../backend/engine/pixelmath.py#L164-L184)
