"""Safe AST-based PixelMath expression evaluator inspired by PixInsight PixelMath."""

from __future__ import annotations

import ast
import operator
import re
from typing import Any

import numpy as np

from backend.engine.stf import mtf

_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: lambda a, b: np.divide(a, np.where(np.abs(b) < 1e-8, 1e-8, b)),
    ast.Pow: lambda a, b: np.power(np.clip(a, 0.0, 1e6), b),
}

_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: lambda a: a,
    ast.USub: lambda a: -a,
    ast.Invert: lambda a: 1.0 - a,  # '~x' -> 1 - x (Screen blend ~(~A * ~B))
}

_CMP_OPS: dict[type[ast.cmpop], Any] = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}


def _fn_iif(cond: Any, a: Any, b: Any) -> np.ndarray | float:
    return np.where(np.asarray(cond, dtype=bool), a, b)


def _fn_clamp(x: Any, lo: float = 0.0, hi: float = 1.0) -> np.ndarray | float:
    return np.clip(x, float(lo), float(hi))


_SAFE_FUNCS: dict[str, Any] = {
    "mtf": lambda m, x: mtf(float(np.mean(m)), x),
    "min": lambda a, b: np.minimum(a, b),
    "max": lambda a, b: np.maximum(a, b),
    "clamp": _fn_clamp,
    "abs": lambda x: np.abs(x),
    "sqrt": lambda x: np.sqrt(np.maximum(x, 0.0)),
    "pow": lambda a, b: np.power(np.maximum(a, 0.0), b),
    "log": lambda x: np.log(np.maximum(x, 1e-8)),
    "exp": lambda x: np.exp(np.clip(x, -20.0, 20.0)),
    "sin": lambda x: np.sin(x),
    "cos": lambda x: np.cos(x),
    "med": lambda x: float(np.median(x)),
    "mean": lambda x: float(np.mean(x)),
    "std": lambda x: float(np.std(x)),
    "iif": _fn_iif,
}


def _preprocess_expr(expr: str) -> str:
    """Translate '$T' tokens to '_T' so Python AST parser accepts them cleanly."""
    return re.sub(r"\$T\b", "_T", expr.strip())


def _eval_ast(node: ast.AST, env: dict[str, np.ndarray], channel_idx: int | None) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body, env, channel_idx)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError(f"不允许的常量类型: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ValueError(f"未定义的图像或变量名: {node.id}")
        arr = env[node.id]
        if channel_idx is not None and arr.ndim == 3:
            return arr[..., min(channel_idx, arr.shape[2] - 1)]
        return arr

    if isinstance(node, ast.Subscript):
        if not isinstance(node.value, ast.Name) or node.value.id not in env:
            raise ValueError("下标只能用于已打开的图像变量")
        arr = env[node.value.id]
        sl = node.slice
        if not isinstance(sl, ast.Constant) or not isinstance(sl.value, int):
            raise ValueError("通道下标必须是整数 0、1 或 2")
        idx = sl.value
        if idx < 0 or idx > 2:
            raise ValueError("通道下标范围必须为 0..2")
        if arr.ndim == 2:
            return arr
        return arr[..., min(idx, arr.shape[2] - 1)]

    if isinstance(node, ast.UnaryOp):
        fn = _UNARY_OPS.get(type(node.op))
        if fn is None:
            raise ValueError(f"不支持的一元运算符: {type(node.op).__name__}")
        return fn(_eval_ast(node.operand, env, channel_idx))

    if isinstance(node, ast.BinOp):
        fn = _BIN_OPS.get(type(node.op))
        if fn is None:
            raise ValueError(f"不支持的二元运算符: {type(node.op).__name__}")
        return fn(
            _eval_ast(node.left, env, channel_idx),
            _eval_ast(node.right, env, channel_idx),
        )

    if isinstance(node, ast.Compare):
        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise ValueError("暂不支持链式比较表达式")
        fn = _CMP_OPS.get(type(node.ops[0]))
        if fn is None:
            raise ValueError(f"不支持的比较运算符: {type(node.ops[0]).__name__}")
        return fn(
            _eval_ast(node.left, env, channel_idx),
            _eval_ast(node.comparators[0], env, channel_idx),
        )

    if isinstance(node, ast.IfExp):
        cond = _eval_ast(node.test, env, channel_idx)
        return np.where(
            np.asarray(cond, dtype=bool),
            _eval_ast(node.body, env, channel_idx),
            _eval_ast(node.orelse, env, channel_idx),
        )

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _SAFE_FUNCS:
            fname = getattr(node.func, "id", type(node.func).__name__)
            raise ValueError(f"不允许调用函数: {fname}")
        if node.keywords:
            raise ValueError("PixelMath 函数调用不支持关键字参数")
        args = [_eval_ast(a, env, channel_idx) for a in node.args]
        return _SAFE_FUNCS[node.func.id](*args)

    raise ValueError(f"不允许的表达式语法节点: {type(node).__name__}")


def evaluate_pixelmath(
    target_data: np.ndarray,
    named_images: dict[str, np.ndarray],
    use_single: bool = True,
    expr_rgb: str = "$T",
    expr_r: str = "$T[0]",
    expr_g: str = "$T[1]",
    expr_b: str = "$T[2]",
    *,
    used_images: set[str] | None = None,
) -> np.ndarray:
    """Safely evaluate PixelMath expressions against $T and open named documents."""
    env: dict[str, np.ndarray] = {"_T": target_data.astype(np.float32, copy=False)}
    for k, arr in named_images.items():
        if k != "_T" and arr.shape[:2] == target_data.shape[:2]:
            env[k] = arr.astype(np.float32, copy=False)

    def _run_expr(raw_expr: str, ch_idx: int | None, ref_shape: tuple[int, ...]) -> np.ndarray:
        code = _preprocess_expr(raw_expr)
        if not code:
            raise ValueError("表达式不能为空")
        try:
            tree = ast.parse(code, mode="eval")
        except SyntaxError as exc:
            raise ValueError(f"表达式语法错误: {exc.msg}") from exc
        res = _eval_ast(tree, env, ch_idx)
        if used_images is not None:
            call_targets = {node.func for node in ast.walk(tree) if isinstance(node, ast.Call)}
            used_images.update(
                node.id for node in ast.walk(tree)
                if isinstance(node, ast.Name) and node not in call_targets and node.id in env and node.id != "_T"
            )
        arr = np.asarray(res, dtype=np.float32)
        if arr.ndim == 0:
            arr = np.full(ref_shape, float(arr), dtype=np.float32)
        elif arr.shape != ref_shape:
            arr = np.broadcast_to(arr, ref_shape).astype(np.float32)
        return np.clip(np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)

    h, w = target_data.shape[:2]
    if use_single:
        if target_data.ndim == 2:
            return _run_expr(expr_rgb, None, (h, w))
        planes = [_run_expr(expr_rgb, c, (h, w)) for c in range(3)]
        return np.stack(planes, axis=-1).astype(np.float32)

    r_p = _run_expr(expr_r, 0, (h, w))
    g_p = _run_expr(expr_g, 1, (h, w))
    b_p = _run_expr(expr_b, 2, (h, w))
    return np.stack([r_p, g_p, b_p], axis=-1).astype(np.float32)
