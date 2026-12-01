#!/usr/bin/env python3
"""Build a versioned, source-linked wiki without importing the product or its dependencies."""

from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
import textwrap
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from urllib.parse import quote

from tree_sitter import Language, Parser

GRAMMARS = {
    ".py": ("python", "language", "python"),
    ".c": ("c", "language", "c"),
    ".h": ("cpp", "language", "cpp"),
    ".cpp": ("cpp", "language", "cpp"),
    ".hpp": ("cpp", "language", "cpp"),
    ".cu": ("cpp", "language", "cpp"),
    ".cuh": ("cpp", "language", "cpp"),
    ".m": ("objc", "language", "objectivec"),
    ".js": ("javascript", "language", "javascript"),
    ".mjs": ("javascript", "language", "javascript"),
    ".ts": ("typescript", "language_typescript", "typescript"),
    ".tsx": ("typescript", "language_tsx", "tsx"),
    ".sh": ("bash", "language", "bash"),
    ".sbatch": ("bash", "language", "bash"),
    ".command": ("bash", "language", "bash"),
}
BLOCKLIST = {"node_modules", "third_party", "vendor", "_data", "fixtures", "generated", "dist"}
WRAPPERS = {"memo", "forwardRef", "React.memo", "React.forwardRef"}
SCRIPT = re.compile(rb"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
CUDA_ATTRIBUTES = re.compile(rb"\b(?:__global__|__device__|__host__|__forceinline__|__restrict__|__shared__|__constant__|__restrict)\b|__launch_bounds__\s*\([^)]*\)")


@dataclass(frozen=True)
class Function:
    name: str
    signature: str
    start: int
    end: int
    doc: str = ""
    excerpt: str = ""


@cache
def parser(grammar: str, getter: str = "language") -> Parser:
    from importlib import import_module

    module = import_module("tree_sitter_" + grammar)
    return Parser(Language(getattr(module, getter)()))


def flatten(value: str) -> str:
    return " ".join(value.split())


def code_span(value: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    delimiter = "`" * (longest + 1)
    padding = " " if longest else ""
    return f"{delimiter}{padding}{value}{padding}{delimiter}"


def scope(node, names: set[str], source: bytes) -> str:
    """Read enclosing named scopes, preserving namespace and class qualification."""
    parts = []
    parent = node.parent
    while parent is not None:
        if parent.type in names:
            name = parent.child_by_field_name("name")
            if name is None and parent.type == "function_definition":
                name = declarator_name(parent.child_by_field_name("declarator"))
            if name is None and parent.type in {"arrow_function", "function_expression", "method_definition"}:
                name, _ = js_symbol(parent)
            if name is None and parent.type in {"class_implementation", "class_interface"}:
                name = next((item for item in parent.named_children if item.type == "identifier"), None)
            if name is not None:
                parts.append(as_text(name, source))
        parent = parent.parent
    return ".".join(reversed(parts))


def declarator_name(node):
    """Unwrap a C/C++ function declarator to its name or operator."""
    while node is not None:
        if node.type in {"identifier", "field_identifier", "qualified_identifier", "operator_name",
                         "destructor_name", "template_function", "type_identifier", "operator_cast"}:
            return node
        child = node.child_by_field_name("declarator")
        if child is None and node.type in {"parenthesized_declarator", "attributed_declarator"}:
            child = next(iter(node.named_children), None)
        node = child
    return None


def as_text(node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode()


def leading_comment(node, source: bytes) -> str:
    preceding = []
    previous = node.prev_named_sibling
    while previous is not None and previous.type == "comment":
        if previous.end_point.row < node.start_point.row - len(preceding) - 1:
            break
        preceding.append(as_text(previous, source))
        previous = previous.prev_named_sibling
    if not preceding:
        return ""
    lines = "\n".join(reversed(preceding)).splitlines()
    lines = [re.sub(r"^\s*(?://[/!]?|/\*[*!]?)?\s*\*?\s?", "", line).strip() for line in lines]
    return "\n".join(line.removesuffix("*/").rstrip() for line in lines).strip()


def declaration_owner(node):
    """Return the declaration for a function declarator, excluding function pointers."""
    parent = node.parent
    while parent is not None and parent.type in {
        "pointer_declarator", "reference_declarator", "attributed_declarator", "init_declarator",
    }:
        parent = parent.parent
    if parent is None or parent.type not in {"declaration", "field_declaration"}:
        return None
    inner = node.child_by_field_name("declarator")
    if inner is None or inner.type in {"parenthesized_declarator", "abstract_function_declarator"}:
        return None
    return parent


def cpp_symbol(node):
    if node.type == "function_definition":
        return declarator_name(node.child_by_field_name("declarator")), node
    if node.type == "function_declarator":
        decl = declaration_owner(node)
        if decl is not None:
            return declarator_name(node), decl
    return None, node


def js_symbol(node):
    if node.type in {"function_declaration", "generator_function_declaration", "method_definition",
                     "method_signature", "function_signature", "abstract_method_signature"}:
        return node.child_by_field_name("name"), node
    if node.type not in {"arrow_function", "function_expression", "generator_function"}:
        return None, node
    parent = node.parent
    while parent is not None and parent.type in {"arguments", "call_expression", "parenthesized_expression",
                                                  "as_expression", "satisfies_expression"}:
        # Allow named wrappers such as const Component = memo(() => ...), without indexing
        # every callback in the wrapper or an unrelated expression statement.
        if parent.type == "arguments" and len(parent.named_children) != 1:
            return None, node
        if parent.type == "call_expression":
            callee = parent.child_by_field_name("function")
            if callee is None or callee.text.decode() not in WRAPPERS:
                return None, node
        parent = parent.parent
    if parent is None:
        return node.child_by_field_name("name"), node
    if parent.type in {"variable_declarator", "public_field_definition", "field_definition"}:
        name = parent.child_by_field_name("name") or parent.child_by_field_name("property")
        return name, parent
    if parent.type in {"pair", "assignment_expression"}:
        name = parent.child_by_field_name("key") or parent.child_by_field_name("left")
        return name, parent
    return node.child_by_field_name("name"), node


def heading_text(node, owner, source: bytes) -> str:
    body = node.child_by_field_name("body") or next(
        (child for child in node.named_children
         if child.type in {"compound_statement", "statement_block"}), None
    )
    end = body.start_byte if body is not None else node.end_byte
    return flatten(source[owner.start_byte:end].decode()).rstrip(":{; ").removesuffix("=>").rstrip()


def implementation_excerpt(node, source: bytes) -> str:
    """Copy a short body excerpt for definitions without a source description."""
    body = node.child_by_field_name("body")
    if body is None:
        return ""
    text = as_text(body, source)
    start_of_line = source.rfind(b"\n", 0, body.start_byte) + 1
    indent = source[start_of_line:body.start_byte]
    if not indent.strip():
        text = indent.decode() + text
    if body.type in {"statement_block", "compound_statement"}:
        text = text.removeprefix("{").removesuffix("}")
    lines = textwrap.dedent(text.strip("\n")).strip().splitlines()
    if not lines:
        return ""
    excerpt = "\n".join(lines[:4])
    if len(lines) > 4 or len(excerpt) > 400:
        return excerpt[:400].rstrip() + "\n…"
    return "\n".join(line.rstrip() for line in excerpt.splitlines())


def enumerate_functions(data: bytes, suffix: str, offset: int = 0) -> list[Function]:
    grammar, getter, _ = GRAMMARS[suffix]
    parsed = CUDA_ATTRIBUTES.sub(lambda match: b" " * len(match[0]), data) if suffix in {".cu", ".cuh"} else data
    tree = parser(grammar, getter).parse(parsed)
    queue = [tree.root_node]
    functions = []
    while queue:
        node = queue.pop()
        queue.extend(reversed(node.named_children))
        owner = node
        name = None
        doc = ""
        namespaces = set()
        if grammar == "python" and node.type == "function_definition":
            name = node.child_by_field_name("name")
            namespaces = {"class_definition", "function_definition"}
            body = node.child_by_field_name("body")
            first = next((child for child in body.named_children if child.type != "comment"), None) if body else None
            if first is not None and first.type == "expression_statement" and first.named_child(0).type in {"string", "concatenated_string"}:
                try:
                    doc = ast.literal_eval(as_text(first, data))
                except (SyntaxError, ValueError):
                    pass
        elif grammar in {"c", "cpp", "objc"}:
            name, owner = cpp_symbol(node)
            namespaces = {"namespace_definition", "class_specifier", "struct_specifier"}
            if grammar == "objc" and node.type in {"method_definition", "method_declaration"}:
                name = node.child_by_field_name("selector") or next(
                    (child for child in node.named_children if child.type == "identifier"), None
                )
        elif grammar in {"javascript", "typescript"}:
            name, owner = js_symbol(node)
            namespaces = {"class_declaration", "class", "interface_declaration", "function_declaration",
                          "arrow_function", "function_expression", "method_definition"}
        elif grammar == "bash" and node.type == "function_definition":
            name = node.child_by_field_name("name")
        if name is None or name.type in {"array_pattern", "object_pattern"}:
            continue
        local_name = as_text(name, data)
        if grammar == "objc" and node.type.startswith("method_"):
            namespaces = {"class_implementation", "class_interface"}
            selector = [
                as_text(child, data) if child.type == "identifier" else ":"
                for child in node.named_children if child.type in {"identifier", "method_parameter"}
            ]
            local_name = "".join(selector)
        qualified = ".".join(part for part in (scope(owner, namespaces, data), local_name) if part)
        comment_owner = owner
        parents = {"decorated_definition", "export_statement", "implementation_definition",
                   "lexical_declaration", "template_declaration"}
        while comment_owner.parent is not None and comment_owner.parent.type in parents:
            comment_owner = comment_owner.parent
        signature = heading_text(node, owner, data)
        if grammar == "cpp" and comment_owner.type == "template_declaration":
            signature = flatten(data[comment_owner.start_byte:owner.start_byte].decode()) + " " + signature
        description = str(doc or leading_comment(comment_owner, data)).strip()
        excerpt = "" if description else implementation_excerpt(node, data)
        functions.append(Function(qualified, signature, offset + owner.start_point.row + 1,
                                  offset + owner.end_point.row + 1,
                                  description, excerpt))
    return sorted(set(functions), key=lambda fn: (fn.start, fn.end, fn.name, fn.signature))


def sources(root: Path, tracked: list[Path]):
    for path in tracked:
        if any(part in BLOCKLIST for part in path.parts):
            continue
        if any(
            part == "tests" or part.startswith("test_") or re.search(r"\.(test|spec)\.", part)
            for part in path.parts
        ):
            continue
        suffix = path.suffix
        if suffix in GRAMMARS:
            yield path, GRAMMARS[suffix][2], enumerate_functions((root / path).read_bytes(), suffix)
        if suffix == ".html":
            data = (root / path).read_bytes()
            found = []
            for match in SCRIPT.finditer(data):
                if re.search(rb"\bsrc\s*=|\btype\s*=\s*['\"][^'\"]*(?:json|importmap)", match[1], re.I):
                    continue
                found.extend(enumerate_functions(match[2], ".js", data.count(b"\n", 0, match.start(2))))
            yield path, "javascript", found


def usage_index(root: Path, tracked: list[Path], indexed):
    """Link calls whose absolute Python import resolves to an indexed definition."""
    symbols = defaultdict(set)
    for path, _, functions in indexed:
        if path.suffix != ".py":
            continue
        parts = list(path.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        # Repositories use either a top-level package or a src/python package layout.
        if parts and parts[0] in {"src", "python"}:
            parts = parts[1:]
        for fn in functions:
            if "." not in fn.name:
                symbols[".".join([*parts, fn.name])].add((path, fn.name))
    calls = defaultdict(list)
    for path in sorted(tracked, key=lambda p: (p.parts[0] != "examples", p)):
        if path.suffix != ".py" or not (path.parts[0] == "examples" or "tests" in path.parts):
            continue
        tree = ast.parse((root / path).read_text(), filename=str(path))
        imports = defaultdict(set)
        shadowed = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    binding = alias.asname or alias.name.split(".")[0]
                    if node not in tree.body or getattr(node, "level", 0):
                        shadowed.add(binding)
                    elif isinstance(node, ast.Import):
                        imports[binding].add(alias.name if alias.asname else binding)
                    elif alias.name == "*":
                        continue
                    else:
                        imports[binding].add(f"{node.module}.{alias.name}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                shadowed.add(node.name)
            elif isinstance(node, ast.arg):
                shadowed.add(node.arg)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                shadowed.add(node.id)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                shadowed.add(node.name)
        if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in tree.body):
            continue
        seen = set()
        for node in sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)), key=lambda n: n.lineno):
            expr = node.func
            parts = []
            while isinstance(expr, ast.Attribute):
                parts.append(expr.attr)
                expr = expr.value
            if not isinstance(expr, ast.Name) or expr.id in shadowed or len(imports[expr.id]) != 1:
                continue
            imported, = imports[expr.id]
            qualified = ".".join([imported, *reversed(parts)])
            targets = symbols.get(qualified, ())
            if len(targets) == 1 and qualified not in seen:
                target, = targets
                if len(calls[target]) < 3:
                    calls[target].append((path, node.lineno))
                seen.add(qualified)
    return calls


def relative_source(output: Path, path: Path, start: int, end: int | None = None) -> str:
    location = quote(os.path.relpath(path, output.parent), safe="/")
    lines = f"#L{start}-L{end}" if end and end > start else f"#L{start}"
    return location + lines


def render_module(output: Path, source: Path, language: str, fns, usage, project: str) -> str:
    items = [
        f"# {project} reference for {code_span(source.as_posix())}",
        "",
        f"[Function index]({'../' * (len(output.parts) - 3)}README.md) · "
        f"[Source file]({quote(os.path.relpath(source, output.parent), safe='/')})",
        "",
    ]
    for fn in fns:
        source_link = relative_source(output, source, fn.start, fn.end)
        items += [f"## {code_span(fn.name)}", "", f"```{language}", fn.signature, "```", ""]
        if fn.doc:
            lines = fn.doc.expandtabs().splitlines()
            for line in lines:
                # Keep source-native formatting literal, including comment markup.
                items.append("> " + line if line else ">")
            items.append("")
        elif fn.excerpt:
            fence = "~" * max(3, max((len(run) + 1 for run in re.findall(r"~+", fn.excerpt)), default=0))
            items.extend(["Implementation excerpt", "", f"{fence}{language}", fn.excerpt, fence, ""])
        links = [f"[Source]({source_link})"]
        for path, line in usage.get((source, fn.name), []):
            links.append(f"[Call site in {path.name}]({relative_source(output, path, line)})")
        items += [" · ".join(links), ""]
    return "\n".join(items).rstrip() + "\n"


def build(root: Path, project: str):
    tracked = [Path(raw) for raw in subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0") if raw]
    indexed = [(p, lang, found) for p, lang, found in sources(root, tracked) if found]
    usage = usage_index(root, tracked, indexed)
    pages = {}
    sections = defaultdict(list)
    count = 0
    for path, language, functions in indexed:
        output = Path("docs/reference/modules") / path.with_name(path.name + ".md")
        count += len(functions)
        pages[output] = render_module(output, path, language, functions, usage, project)
        sections[path.parts[0] if len(path.parts) > 1 else "Repository root"].append((path, output, len(functions)))
    readme = [
        f"# {project} Function Wiki",
        "",
        "[Documentation home](../Documentation.md) · [Feature examples](../examples/README.md)",
        "",
        f"Reference entries for **{count:,}** named functions, methods, and native declarations "
        f"in **{len(indexed)}** first-party source files. Each entry includes a signature and source link. "
        "Descriptions quote source comments. Definitions without comments show a short implementation excerpt where available. Example and test links resolve explicit imports.",
        "",
        "The reference includes internal helpers for contributors. Test definitions, imported fixtures, "
        "vendored dependencies, generated sources and anonymous callbacks are outside this index. "
        "A declaration and its implementation can both appear.",
        "",
    ]
    for section, entries in sorted(sections.items()):
        readme.extend([f"## {section}", ""])
        readme.extend(
            f"- [{path.as_posix()}]({quote(output.relative_to('docs/reference').as_posix(), safe='/')}) ({n})"
            for path, output, n in entries
        )
        readme.append("")
    pages[Path("docs/reference/README.md")] = "\n".join(readme).rstrip() + "\n"
    return pages, count, len(indexed)


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Verify the committed wiki without rewriting it.")
    cli.add_argument("--project", required=True)
    args = cli.parse_args()
    root = Path(__file__).resolve().parents[1]
    pages, count, files = build(root, args.project)
    excess = {path.relative_to(root) for path in (root / "docs/reference/modules").rglob("*.md")} - pages.keys()
    changed = sorted(path for path, content in pages.items() if not (root / path).is_file() or (root / path).read_text() != content)
    if args.check and (changed or excess):
        for path in sorted(set(changed) | excess):
            print(f"Stale function reference: {path}")
        return 1
    if not args.check:
        for path in changed:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(pages[path])
        for path in excess:
            (root / path).unlink()
    print(f"{args.project}: {count} function entries across {files} source files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
