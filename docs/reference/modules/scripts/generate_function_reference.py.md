# AstroLab reference for `scripts/generate_function_reference.py`

[Function index](../../README.md) · [Source file](../../../../scripts/generate_function_reference.py)

## `parser`

```python
def parser(grammar: str, getter: str = "language") -> Parser
```

[Source](../../../../scripts/generate_function_reference.py#L58-L62)

## `flatten`

```python
def flatten(value: str) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L65-L66)

## `code_span`

```python
def code_span(value: str) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L69-L73)

## `scope`

```python
def scope(node, names: set[str], source: bytes) -> str
```

> Read enclosing named scopes, preserving namespace and class qualification.

[Source](../../../../scripts/generate_function_reference.py#L76-L92)

## `declarator_name`

```python
def declarator_name(node)
```

> Unwrap a C/C++ function declarator to its name or operator.

[Source](../../../../scripts/generate_function_reference.py#L95-L105)

## `as_text`

```python
def as_text(node, source: bytes) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L108-L109)

## `leading_comment`

```python
def leading_comment(node, source: bytes) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L112-L124)

## `declaration_owner`

```python
def declaration_owner(node)
```

> Return the declaration for a function declarator, excluding function pointers.

[Source](../../../../scripts/generate_function_reference.py#L127-L139)

## `cpp_symbol`

```python
def cpp_symbol(node)
```

[Source](../../../../scripts/generate_function_reference.py#L142-L149)

## `js_symbol`

```python
def js_symbol(node)
```

[Source](../../../../scripts/generate_function_reference.py#L152-L178)

## `heading_text`

```python
def heading_text(node, owner, source: bytes) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L181-L187)

## `enumerate_functions`

```python
def enumerate_functions(data: bytes, suffix: str, offset: int = 0) -> list[Function]
```

[Source](../../../../scripts/generate_function_reference.py#L190-L247)

## `sources`

```python
def sources(root: Path, tracked: list[Path])
```

[Source](../../../../scripts/generate_function_reference.py#L250-L270)

## `usage_index`

```python
def usage_index(root: Path, tracked: list[Path]) -> dict[str, list[tuple[Path, int]]]
```

> Collect candidate call sites in shipped examples and regression fixtures.

[Source](../../../../scripts/generate_function_reference.py#L273-L291)

## `relative_source`

```python
def relative_source(output: Path, path: Path, start: int, end: int | None = None) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L294-L297)

## `render_module`

```python
def render_module(output: Path, source: Path, language: str, fns, usage, project: str) -> str
```

[Source](../../../../scripts/generate_function_reference.py#L300-L322)

## `build`

```python
def build(root: Path, project: str)
```

[Source](../../../../scripts/generate_function_reference.py#L325-L359)

## `main`

```python
def main() -> int
```

[Source](../../../../scripts/generate_function_reference.py#L362-L382) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
