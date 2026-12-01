# AstroLab reference for `scripts/generate_function_reference.py`

[Function index](../../README.md) · [Source file](../../../../scripts/generate_function_reference.py)

## `parser`

```python
def parser(grammar: str, getter: str = "language") -> Parser
```

Implementation excerpt

~~~python
from importlib import import_module

module = import_module("tree_sitter_" + grammar)
return Parser(Language(getattr(module, getter)()))
~~~

[Source](../../../../scripts/generate_function_reference.py#L54-L58)

## `flatten`

```python
def flatten(value: str) -> str
```

Implementation excerpt

~~~python
return " ".join(value.split())
~~~

[Source](../../../../scripts/generate_function_reference.py#L61-L62)

## `code_span`

```python
def code_span(value: str) -> str
```

Implementation excerpt

~~~python
longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
delimiter = "`" * (longest + 1)
padding = " " if longest else ""
return f"{delimiter}{padding}{value}{padding}{delimiter}"
~~~

[Source](../../../../scripts/generate_function_reference.py#L65-L69)

## `scope`

```python
def scope(node, names: set[str], source: bytes) -> str
```

> Read enclosing named scopes, preserving namespace and class qualification.

[Source](../../../../scripts/generate_function_reference.py#L72-L88)

## `declarator_name`

```python
def declarator_name(node)
```

> Unwrap a C/C++ function declarator to its name or operator.

[Source](../../../../scripts/generate_function_reference.py#L91-L101)

## `as_text`

```python
def as_text(node, source: bytes) -> str
```

Implementation excerpt

~~~python
return source[node.start_byte:node.end_byte].decode()
~~~

[Source](../../../../scripts/generate_function_reference.py#L104-L105)

## `leading_comment`

```python
def leading_comment(node, source: bytes) -> str
```

Implementation excerpt

~~~python
preceding = []
previous = node.prev_named_sibling
while previous is not None and previous.type == "comment":
    if previous.end_point.row < node.start_point.row - len(preceding) - 1:
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L108-L120)

## `declaration_owner`

```python
def declaration_owner(node)
```

> Return the declaration for a function declarator, excluding function pointers.

[Source](../../../../scripts/generate_function_reference.py#L123-L135)

## `cpp_symbol`

```python
def cpp_symbol(node)
```

Implementation excerpt

~~~python
if node.type == "function_definition":
    return declarator_name(node.child_by_field_name("declarator")), node
if node.type == "function_declarator":
    decl = declaration_owner(node)
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L138-L145)

## `js_symbol`

```python
def js_symbol(node)
```

Implementation excerpt

~~~python
if node.type in {"function_declaration", "generator_function_declaration", "method_definition",
                 "method_signature", "function_signature", "abstract_method_signature"}:
    return node.child_by_field_name("name"), node
if node.type not in {"arrow_function", "function_expression", "generator_function"}:
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L148-L174)

## `heading_text`

```python
def heading_text(node, owner, source: bytes) -> str
```

Implementation excerpt

~~~python
body = node.child_by_field_name("body") or next(
    (child for child in node.named_children
     if child.type in {"compound_statement", "statement_block"}), None
)
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L177-L183)

## `implementation_excerpt`

```python
def implementation_excerpt(node, source: bytes) -> str
```

> Copy a short body excerpt for definitions without a source description.

[Source](../../../../scripts/generate_function_reference.py#L186-L204)

## `enumerate_functions`

```python
def enumerate_functions(data: bytes, suffix: str, offset: int = 0) -> list[Function]
```

Implementation excerpt

~~~python
grammar, getter, _ = GRAMMARS[suffix]
parsed = CUDA_ATTRIBUTES.sub(lambda match: b" " * len(match[0]), data) if suffix in {".cu", ".cuh"} else data
tree = parser(grammar, getter).parse(parsed)
queue = [tree.root_node]
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L207-L266)

## `sources`

```python
def sources(root: Path, tracked: list[Path])
```

Implementation excerpt

~~~python
for path in tracked:
    if any(part in BLOCKLIST for part in path.parts):
        continue
    if any(
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L269-L288)

## `usage_index`

```python
def usage_index(root: Path, tracked: list[Path], indexed)
```

> Link calls whose absolute Python import resolves to an indexed definition.

[Source](../../../../scripts/generate_function_reference.py#L291-L352)

## `relative_source`

```python
def relative_source(output: Path, path: Path, start: int, end: int | None = None) -> str
```

Implementation excerpt

~~~python
location = quote(os.path.relpath(path, output.parent), safe="/")
lines = f"#L{start}-L{end}" if end and end > start else f"#L{start}"
return location + lines
~~~

[Source](../../../../scripts/generate_function_reference.py#L355-L358)

## `render_module`

```python
def render_module(output: Path, source: Path, language: str, fns, usage, project: str) -> str
```

Implementation excerpt

~~~python
items = [
    f"# {project} reference for {code_span(source.as_posix())}",
    "",
    f"[Function index]({'../' * (len(output.parts) - 3)}README.md) · "
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L361-L385)

## `build`

```python
def build(root: Path, project: str)
```

Implementation excerpt

~~~python
tracked = [Path(raw) for raw in subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0") if raw]
indexed = [(p, lang, found) for p, lang, found in sources(root, tracked) if found]
usage = usage_index(root, tracked, indexed)
pages = {}
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L388-L422)

## `main`

```python
def main() -> int
```

Implementation excerpt

~~~python
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--check", action="store_true", help="Verify the committed wiki without rewriting it.")
cli.add_argument("--project", required=True)
args = cli.parse_args()
…
~~~

[Source](../../../../scripts/generate_function_reference.py#L425-L445)
