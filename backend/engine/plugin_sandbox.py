"""AST-Sandboxed Single-File Python Plugin Ecosystem (`~/.astrolab/plugins/`) for AstroLab v11.5.

Drop-in single-file `.py` plugins defining `PLUGIN_SPEC: dict` and `def process(data, params)`
hot-register in `<= 1s` (typically `< 10ms`) into `backend/registry.py`, automatically powering:
- Web Auto-UI parameter sliders, toggles & dropdowns (`/api/processes/catalog`)
- Non-destructive Live Preview & History replay
- `./astrolab run <plugin_id>` CLI batch execution

Security Architecture:
1. Static AST Whitelist Inspection (`validate_plugin_source_ast`):
   - Rejects any import outside pure scientific math (`math`, `numpy`, `scipy`, `scipy.ndimage`,
     `scipy.signal`, `scipy.special`, `typing`, `__future__`).
   - Rejects all dangerous builtins (`eval`, `exec`, `compile`, `__import__`, `open`, `getattr`,
     `setattr`, `delattr`, `globals`, `locals`, `vars`, `breakpoint`, `input`) and all dunder
     object-graph traversal (`__subclasses__`, `__globals__`, `__builtins__`, `__code__`, `__class__`).
2. AST Loop-Deadline Injection + Non-blocking ThreadPool Timeout Guard (`timeout_sec`, default 15s).
"""

from __future__ import annotations

import ast
import concurrent.futures
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy
import scipy.ndimage
import scipy.signal
import scipy.special


class PluginSecurityError(ValueError):
    """Raised when a plugin violates AST sandbox rules (blocked import, builtin, or dunder escape)."""


ALLOWED_IMPORT_MODULES: frozenset[str] = frozenset(
    {
        "__future__",
        "math",
        "typing",
        "numpy",
        "scipy",
        "scipy.ndimage",
        "scipy.signal",
        "scipy.special",
    }
)

FORBIDDEN_CALL_NAMES: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "input",
        "breakpoint",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
        "memoryview",
        "help",
        "exit",
        "quit",
    }
)

FORBIDDEN_DUNDER_ATTRS: frozenset[str] = frozenset(
    {
        "__subclasses__",
        "__bases__",
        "__mro__",
        "__class__",
        "__globals__",
        "__builtins__",
        "__code__",
        "__closure__",
        "__dict__",
        "__import__",
        "__loader__",
        "__spec__",
    }
)


def default_plugin_dir() -> Path:
    override = os.environ.get("ASTROLAB_PLUGIN_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".astrolab" / "plugins").resolve()


def validate_plugin_source_ast(source_code: str, filename: str = "<plugin>") -> ast.Module:
    """Parse and strictly validate plugin Python AST before compilation."""
    try:
        tree = ast.parse(source_code, filename=filename, mode="exec")
    except SyntaxError as exc:
        raise PluginSecurityError(f"插件语法错误 ({filename}): {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod_name = alias.name.strip()
                if mod_name not in ALLOWED_IMPORT_MODULES:
                    raise PluginSecurityError(
                        f"AST 安全沙盒拦截非法模块导入: 'import {mod_name}' (仅允许 numpy/scipy/math)"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod_name = (node.module or "").strip()
            if node.level != 0 or mod_name not in ALLOWED_IMPORT_MODULES:
                raise PluginSecurityError(
                    f"AST 安全沙盒拦截非法模块导入: 'from {mod_name} import ...' (仅允许 numpy/scipy/math)"
                )
            for alias in node.names:
                if alias.name == "*" or alias.name.startswith("__"):
                    raise PluginSecurityError(f"AST 安全沙盒禁止通配符或双下划线导入: '{alias.name}'")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
                raise PluginSecurityError(f"AST 安全沙盒拦截危险内建函数调用: '{node.func.id}()'")
            if isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_CALL_NAMES:
                raise PluginSecurityError(f"AST 安全沙盒拦截危险方法调用: '.{node.func.attr}()'")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_DUNDER_ATTRS or (node.attr.startswith("__") and node.attr.endswith("__")):
                raise PluginSecurityError(f"AST 安全沙盒拦截双下划线内省属性访问: '.{node.attr}'")
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_DUNDER_ATTRS or node.id in ("__builtins__", "__import__", "__loader__"):
                raise PluginSecurityError(f"AST 安全沙盒拦截受限标识符: '{node.id}'")

    return tree


class _LoopTimeoutInjector(ast.NodeTransformer):
    """Inject `_astrolab_check_deadline()` into every `while` and `for` loop body so runaway plugins exit cleanly."""

    def _inject(self, body: list[ast.stmt]) -> list[ast.stmt]:
        guard = ast.Expr(
            value=ast.Call(
                func=ast.Name(id="_astrolab_check_deadline", ctx=ast.Load()),
                args=[],
                keywords=[],
            )
        )
        return [guard] + body

    def visit_While(self, node: ast.While) -> ast.AST:
        self.generic_visit(node)
        node.body = self._inject(node.body)
        return node

    def visit_For(self, node: ast.For) -> ast.AST:
        self.generic_visit(node)
        node.body = self._inject(node.body)
        return node


_ALLOWED_MODULE_OBJECTS: dict[str, Any] = {
    "math": math,
    "numpy": np,
    "scipy": scipy,
    "scipy.ndimage": scipy.ndimage,
    "scipy.signal": scipy.signal,
    "scipy.special": scipy.special,
}


def _restricted_import(
    name: str,
    globals_dict: dict[str, Any] | None = None,
    locals_dict: dict[str, Any] | None = None,
    fromlist: tuple[str, ...] = (),
    level: int = 0,
) -> Any:
    if level != 0 or name not in ALLOWED_IMPORT_MODULES:
        raise PluginSecurityError(f"运行时沙盒拒绝导入模块: {name}")
    if name in ("__future__", "typing"):
        return __import__(name, globals_dict, locals_dict, fromlist, level)
    if name in _ALLOWED_MODULE_OBJECTS:
        if fromlist:
            return _ALLOWED_MODULE_OBJECTS[name]
        root = name.split(".")[0]
        return _ALLOWED_MODULE_OBJECTS[root]
    raise PluginSecurityError(f"运行时沙盒拒绝导入模块: {name}")


def _build_safe_builtins() -> dict[str, Any]:
    return {
        "__import__": _restricted_import,
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "Exception": Exception,
        "filter": filter,
        "float": float,
        "int": int,
        "isinstance": isinstance,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "pow": pow,
        "range": range,
        "reversed": reversed,
        "round": round,
        "RuntimeError": RuntimeError,
        "set": set,
        "slice": slice,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "True": True,
        "False": False,
        "None": None,
        "tuple": tuple,
        "ValueError": ValueError,
        "zip": zip,
    }


@dataclass
class LoadedPluginRecord:
    plugin_id: str
    name: str
    file_path: str
    mtime_ns: int
    timeout_sec: float = 15.0


_LOADED_PLUGINS: dict[str, LoadedPluginRecord] = {}
_BLOCKED_PLUGINS: dict[str, str] = {}


def load_plugin_from_source(
    source_code: str,
    filename: str = "<plugin.py>",
    timeout_sec: float = 15.0,
) -> Any:
    """Validate, compile, and register a single-file Python plugin into `backend.registry`."""
    from backend.registry import PROCESS_REGISTRY, PROCESS_SPECS, ParamSpec, ProcessSpec

    tree = validate_plugin_source_ast(source_code, filename=filename)
    tree = ast.fix_missing_locations(_LoopTimeoutInjector().visit(tree))
    code_obj = compile(tree, filename=filename, mode="exec")

    deadline_box: list[float] = [0.0]

    def _astrolab_check_deadline() -> None:
        dl = deadline_box[0]
        if dl > 0.0 and time.perf_counter() > dl:
            raise TimeoutError("Plugin loop execution exceeded sandbox timeout")

    sandbox_globals: dict[str, Any] = {
        "__builtins__": _build_safe_builtins(),
        "__name__": "__astrolab_plugin__",
        "np": np,
        "math": math,
        "_astrolab_check_deadline": _astrolab_check_deadline,
    }
    deadline_box[0] = time.perf_counter() + 2.0
    exec(code_obj, sandbox_globals, sandbox_globals)
    deadline_box[0] = 0.0

    raw_spec = sandbox_globals.get("PLUGIN_SPEC")
    if not isinstance(raw_spec, dict):
        raise PluginSecurityError(f"插件 '{filename}' 缺少字典类型的 PLUGIN_SPEC 定义")

    proc_fn = sandbox_globals.get("process") or raw_spec.get("fn")
    if not callable(proc_fn):
        raise PluginSecurityError(f"插件 '{filename}' 缺少可调用函数 def process(data, params)")

    pid = str(raw_spec.get("id", "")).strip().lower()
    if not pid or not all(ch.isalnum() or ch == "_" for ch in pid):
        raise PluginSecurityError(f"插件 ID 非法: '{pid}' (仅允许小写字母、数字与下划线)")

    params_list: list[ParamSpec] = []
    for p in raw_spec.get("params", []):
        if not isinstance(p, dict):
            continue
        params_list.append(
            ParamSpec(
                name=str(p["name"]),
                label=str(p.get("label", p["name"])),
                type=str(p.get("type", "float")),
                default=p.get("default", 0.0),
                min=float(p["min"]) if p.get("min") is not None else None,
                max=float(p["max"]) if p.get("max") is not None else None,
                step=float(p["step"]) if p.get("step") is not None else None,
                options=p.get("options"),
            )
        )

    eff_timeout = max(0.2, min(60.0, float(raw_spec.get("timeout_sec", timeout_sec))))

    def _sandboxed_runner(data: np.ndarray, clean_params: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
        arr_in = np.clip(np.asarray(data, dtype=np.float32), 0.0, 1.0).copy()
        arr_in.setflags(write=False)

        deadline_box[0] = time.perf_counter() + eff_timeout
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = pool.submit(proc_fn, arr_in, dict(clean_params))
            res = fut.result(timeout=eff_timeout + 0.15)
        except (concurrent.futures.TimeoutError, TimeoutError) as exc:
            raise TimeoutError(f"插件 '{pid}' 执行超时 (> {eff_timeout:.1f}s)") from exc
        finally:
            deadline_box[0] = 0.0
            pool.shutdown(wait=False, cancel_futures=True)

        if isinstance(res, tuple) and len(res) == 2:
            out_raw, meta = res
        else:
            out_raw, meta = res, {}

        out_arr = np.asarray(out_raw, dtype=np.float32)
        out_arr = np.nan_to_num(out_arr, nan=0.0, posinf=1.0, neginf=0.0)
        out_arr = np.clip(out_arr, 0.0, 1.0).astype(np.float32)
        meta_dict = dict(meta) if isinstance(meta, dict) else {}
        meta_dict["plugin_id"] = pid
        return out_arr, meta_dict

    spec = ProcessSpec(
        id=pid,
        name=str(raw_spec.get("name", pid)),
        category=str(raw_spec.get("category", "用户扩展插件 (Plugins)")),
        stage=str(raw_spec.get("stage", "nonlinear")),
        tier=str(raw_spec.get("tier", "pro")),
        tag=str(raw_spec.get("tag", "插件")),
        tip=str(raw_spec.get("tip", f"用户自定义沙盒插件 ({Path(filename).name})")),
        params=params_list,
        fn=_sandboxed_runner,
        custom_ui=False,
        disables_stf=bool(raw_spec.get("disables_stf", False)),
        aliases=[str(a).lower() for a in raw_spec.get("aliases", [])],
    )

    PROCESS_SPECS[:] = [s for s in PROCESS_SPECS if s.id != pid]
    PROCESS_SPECS.append(spec)
    PROCESS_REGISTRY[pid] = spec
    for alias in spec.aliases:
        PROCESS_REGISTRY[alias] = spec
    return spec


def discover_and_register_plugins(
    plugin_dir: Path | str | None = None,
    force_reload: bool = False,
) -> dict[str, Any]:
    """Scan `~/.astrolab/plugins/` (`<= 1s`) and hot-register valid `.py` plugins while blocking malicious ones."""
    t0 = time.perf_counter()
    p_dir = Path(plugin_dir).expanduser().resolve() if plugin_dir is not None else default_plugin_dir()
    p_dir.mkdir(parents=True, exist_ok=True)

    loaded: list[dict[str, Any]] = []
    blocked: list[dict[str, str]] = []

    seen_files: set[str] = set()
    for py_file in sorted(p_dir.glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        f_str = str(py_file)
        seen_files.add(f_str)
        st = py_file.stat()
        mtime_ns = int(st.st_mtime_ns)

        existing = next((rec for rec in _LOADED_PLUGINS.values() if rec.file_path == f_str), None)
        if not force_reload and existing is not None and existing.mtime_ns == mtime_ns:
            loaded.append({"id": existing.plugin_id, "name": existing.name, "file": py_file.name, "cached": True})
            continue

        try:
            src = py_file.read_text(encoding="utf-8")
            spec = load_plugin_from_source(src, filename=f_str)
            _LOADED_PLUGINS[spec.id] = LoadedPluginRecord(
                plugin_id=spec.id,
                name=spec.name,
                file_path=f_str,
                mtime_ns=mtime_ns,
            )
            _BLOCKED_PLUGINS.pop(py_file.name, None)
            loaded.append({"id": spec.id, "name": spec.name, "file": py_file.name, "cached": False})
        except Exception as exc:
            reason = str(exc)
            _BLOCKED_PLUGINS[py_file.name] = reason
            blocked.append({"file": py_file.name, "reason": reason})

    from backend.registry import PROCESS_REGISTRY, PROCESS_SPECS

    for pid in list(_LOADED_PLUGINS.keys()):
        rec = _LOADED_PLUGINS[pid]
        if rec.file_path not in seen_files and Path(rec.file_path).parent == p_dir:
            _LOADED_PLUGINS.pop(pid, None)
            PROCESS_SPECS[:] = [s for s in PROCESS_SPECS if s.id != pid]
            PROCESS_REGISTRY.pop(pid, None)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "plugin_dir": str(p_dir),
        "loaded": loaded,
        "blocked": blocked,
        "scan_ms": round(elapsed_ms, 3),
    }
