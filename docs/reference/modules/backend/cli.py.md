# AstroLab reference for `backend/cli.py`

[Function index](../../README.md) · [Source file](../../../../backend/cli.py)

## `_expand_inputs`

```python
def _expand_inputs(items: list[str]) -> list[Path]
```

> Expand files, directories, and glob patterns into sorted unique image paths.

[Source](../../../../backend/cli.py#L53-L73)

## `_load_file`

```python
def _load_file(path: Path) -> tuple[Any, dict[str, Any]]
```

Implementation excerpt

~~~python
return load_image_bytes(path.name, path.read_bytes())
~~~

[Source](../../../../backend/cli.py#L76-L77)

## `_write_new_file`

```python
def _write_new_file(path: Path, raw: bytes) -> None
```

Implementation excerpt

~~~python
output = path.open("xb")
try:
    with output:
        output.write(raw)
…
~~~

[Source](../../../../backend/cli.py#L80-L87)

## `_check_output_paths`

```python
def _check_output_paths(outputs: list[tuple[Path, Path]]) -> bool
```

> Reject conflicts for the entire batch before creating any outputs.

[Source](../../../../backend/cli.py#L90-L112)

## `_check_output_paths.comparison_key`

```python
def comparison_key(path: Path) -> str
```

Implementation excerpt

~~~python
resolved = str(path.resolve())
if sys.platform == "darwin":
    return unicodedata.normalize("NFC", resolved).casefold()
return os.path.normcase(resolved)
~~~

[Source](../../../../backend/cli.py#L92-L96)

## `_save_file`

```python
def _save_file( data: Any, header: dict[str, Any], out_path: Path, fmt: str | None = None, apply_stf: bool = False, linked_stf: bool = True, icc_profile: str = "srgb", *, overwrite: bool = True, ) -> Path
```

Implementation excerpt

~~~python
target_fmt = fmt or out_path.suffix.lstrip(".").lower() or "fits"
if target_fmt == "tif":
    target_fmt = "tiff16"
stf_params = compute_auto_stf(data, linked=linked_stf) if apply_stf else None
…
~~~

[Source](../../../../backend/cli.py#L115-L145)

## `cmd_info`

```python
def cmd_info(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
path = Path(args.file)
data, header = _load_file(path)
q = measure_subframe_quality(data)
ch = 1 if data.ndim == 2 else data.shape[2]
…
~~~

[Source](../../../../backend/cli.py#L148-L163)

## `cmd_inspect`

```python
def cmd_inspect(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
files = _expand_inputs(args.inputs)
if not files:
    print("未找到匹配的图像文件。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L166-L200)

## `cmd_stack`

```python
def cmd_stack(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
light_paths = _expand_inputs(args.lights)
if not light_paths:
    print("错误: 未找到亮场 (Light) 图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L203-L260)

## `cmd_stack.stage_frames`

```python
def stage_frames(paths: list[Path]) -> list[Path]
```

Implementation excerpt

~~~python
return [path for _, path, _ in staging.stage(((p.name, p) for p in paths), raw_cfa=pattern is not None)]
~~~

[Source](../../../../backend/cli.py#L212-L213)

## `_batch_run_steps`

```python
def _batch_run_steps( inputs: list[str], output: str, steps: list[dict[str, Any]], fmt: str | None, ) -> int
```

Implementation excerpt

~~~python
files = _expand_inputs(inputs)
if not files:
    print("未找到输入图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L263-L295)

## `cmd_auto`

```python
def cmd_auto(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
preset = AUTO_PRESETS.get(args.preset)
if preset is None:
    print(f"未知预设: {args.preset}，可选: {', '.join(AUTO_PRESETS)}", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L298-L303)

## `cmd_process`

```python
def cmd_process(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
recipe = json.loads(Path(args.recipe).read_text(encoding="utf-8"))
steps = recipe.get("steps") if isinstance(recipe, dict) else recipe
if not isinstance(steps, list) or not steps:
    print("配方 JSON 中未找到有效的 steps 列表。", file=sys.stderr)
…
~~~

[Source](../../../../backend/cli.py#L306-L312)

## `cmd_convert`

```python
def cmd_convert(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
files = _expand_inputs(args.inputs)
if not files:
    print("未找到输入图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L315-L347)

## `cmd_serve`

```python
def cmd_serve(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
root = Path(__file__).resolve().parent.parent
env = os.environ.copy()
env["ASTROLAB_PORT"] = str(args.port)
if args.no_browser:
…
~~~

[Source](../../../../backend/cli.py#L350-L357)

## `cmd_list_ops`

```python
def cmd_list_ops(_: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
print(f"{'操作 ID':24s} {'阶段':10s} {'分类':22s} {'默认参数'}")
print("-" * 92)
for spec in PROCESS_SPECS:
    defs = ", ".join(f"{p.name}={p.default}" for p in spec.params)
…
~~~

[Source](../../../../backend/cli.py#L360-L366)

## `cmd_run_op`

```python
def cmd_run_op(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
spec = get_process(args.op)
params: dict[str, Any] = {}
for kv in args.param or []:
    if "=" not in kv:
…
~~~

[Source](../../../../backend/cli.py#L369-L384)

## `cmd_benchmark`

```python
def cmd_benchmark(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
report = run_calibration_benchmark()
print(f"AstroLab 科学算法校准基准 — 通过 {report['passed']}/{report['total']} ({report['score_pct']}%) · 耗时 {report['total_ms']} ms")
print("-" * 98)
print(f"{'检查项':34s} {'状态':6s} {'实测结果':34s} {'判定标准'}")
…
~~~

[Source](../../../../backend/cli.py#L387-L401)

## `cmd_solve`

```python
def cmd_solve(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
path = Path(args.file)
data, hdr = _load_file(path)
new_hdr, info = solve_astrometry(
    data,
…
~~~

[Source](../../../../backend/cli.py#L404-L428)

## `cmd_mosaic`

```python
def cmd_mosaic(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
panel_paths = _expand_inputs(args.panels)
if len(panel_paths) < 2:
    print("错误: 马赛克拼接至少需要 2 张重叠面板图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L431-L450)

## `_parse_xy`

```python
def _parse_xy(raw: str | None) -> tuple[float, float] | None
```

Implementation excerpt

~~~python
if not raw:
    return None
parts = [p.strip() for p in raw.split(",")]
if len(parts) != 2:
…
~~~

[Source](../../../../backend/cli.py#L453-L459)

## `cmd_hdr`

```python
def cmd_hdr(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
paths = _expand_inputs(args.files)
if len(paths) < 2:
    print("错误: HDRComposition 至少需要 2 张不同曝光图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L462-L475)

## `cmd_comet`

```python
def cmd_comet(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
paths = _expand_inputs(args.files)
if len(paths) < 3:
    print("错误: CometAlignment 至少需要 3 帧序列。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L478-L497)

## `cmd_deband`

```python
def cmd_deband(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
data, hdr = _load_file(Path(args.input))
out, info = debanding_reduction(
    data,
    amount=args.amount,
…
~~~

[Source](../../../../backend/cli.py#L500-L513)

## `cmd_diagnose`

```python
def cmd_diagnose(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
data, hdr = _load_file(Path(args.file))
adv = smart_advisor_diagnose(data, hdr)
print(
    f"光学诊断总分: {adv['overall_score']}/100 | FWHM={adv['metrics']['center_fwhm']}px | "
…
~~~

[Source](../../../../backend/cli.py#L516-L532)

## `cmd_ai_run`

```python
def cmd_ai_run(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
data, hdr = _load_file(Path(args.file))
out, info = run_ai_task(
    data,
    task=args.task,
…
~~~

[Source](../../../../backend/cli.py#L535-L550)

## `cmd_catalog`

```python
def cmd_catalog(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
act = args.action
if act == "stats":
    print(json.dumps(get_catalog_db_stats(), ensure_ascii=False, indent=2))
    return 0
…
~~~

[Source](../../../../backend/cli.py#L553-L575)

## `cmd_accel`

```python
def cmd_accel(_args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
info = get_accel_info()
print(json.dumps(info, ensure_ascii=False, indent=2))
return 0
~~~

[Source](../../../../backend/cli.py#L578-L581)

## `cmd_build_app`

```python
def cmd_build_app(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
info = build_macos_app(output_dir=args.output_dir, app_name=args.name, port=args.port)
print(f"macOS 应用已生成: {info['app_path']}")
return 0
~~~

[Source](../../../../backend/cli.py#L584-L587)

## `cmd_spfc`

```python
def cmd_spfc(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
data, hdr = _load_file(Path(args.file))
out, info = spfc_calibrate(
    data,
    header=hdr,
…
~~~

[Source](../../../../backend/cli.py#L590-L606)

## `cmd_mgc`

```python
def cmd_mgc(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
tgt, tgt_hdr = _load_file(Path(args.file))
if args.ref:
    ref, ref_hdr = _load_file(Path(args.ref))
    ref_src = args.ref
…
~~~

[Source](../../../../backend/cli.py#L609-L633)

## `cmd_bxt_lite`

```python
def cmd_bxt_lite(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
data, hdr = _load_file(Path(args.file))
out, info = bxt_lite_deconvolution(
    data,
    correct_only=bool(args.correct_only),
…
~~~

[Source](../../../../backend/cli.py#L636-L653)

## `cmd_continuum`

```python
def cmd_continuum(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
rgb, hdr = _load_file(Path(args.rgb_file))
ha, _ = _load_file(Path(args.ha_file))
out, _, info = continuum_subtract_blend(
    rgb,
…
~~~

[Source](../../../../backend/cli.py#L656-L668)

## `cmd_blend`

```python
def cmd_blend(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
base, hdr = _load_file(Path(args.base_file))
top, _ = _load_file(Path(args.top_file))
out = blend_images(base, top, mode=args.mode, opacity=args.opacity, invert_top=bool(args.invert_top))
saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
…
~~~

[Source](../../../../backend/cli.py#L671-L677)

## `cmd_align`

```python
def cmd_align(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
tgt, _ = _load_file(Path(args.target))
ref, ref_hdr = _load_file(Path(args.ref))
aligned, info = star_align_standalone(tgt, ref, distortion_correction=args.tps)
saved = _save_file(aligned, ref_hdr, Path(args.output), fmt=args.format)
…
~~~

[Source](../../../../backend/cli.py#L680-L689)

## `cmd_nsg`

```python
def cmd_nsg(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
tgt, tgt_hdr = _load_file(Path(args.target))
ref, _ = _load_file(Path(args.ref))
out, info = normalized_scale_gradient(tgt, ref, grid_n=args.grid)
saved = _save_file(out, tgt_hdr, Path(args.output), fmt=args.format)
…
~~~

[Source](../../../../backend/cli.py#L692-L698)

## `cmd_drizzle`

```python
def cmd_drizzle(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
paths = _expand_inputs(args.files)
if len(paths) < 2:
    print("错误: Drop-Shrink Drizzle 至少需要 2 帧图像。", file=sys.stderr)
    return 1
…
~~~

[Source](../../../../backend/cli.py#L701-L713)

## `build_parser`

```python
def build_parser() -> argparse.ArgumentParser
```

Implementation excerpt

~~~python
parser = argparse.ArgumentParser(
    prog="astrolab",
    description="AstroLab macOS 天文摄影后期与批量校准 CLI 工具",
)
…
~~~

[Source](../../../../backend/cli.py#L716-L1001)

## `_cmd_photometry`

```python
def _cmd_photometry(args: argparse.Namespace) -> int
```

Implementation excerpt

~~~python
if args.demo:
    from backend.api.v115_routes import run_demo_exoplanet_transit_endpoint
    res = run_demo_exoplanet_transit_endpoint(40)
else:
…
~~~

[Source](../../../../backend/cli.py#L1004-L1045)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

Implementation excerpt

~~~python
try:
    discover_and_register_plugins(force_reload=False)
except Exception:
    pass
…
~~~

[Source](../../../../backend/cli.py#L1048-L1059) · [Call site in test_delivery_regressions.py](../../../../backend/tests/test_delivery_regressions.py#L146)
