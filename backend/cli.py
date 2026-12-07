"""AstroLab Batch CLI — inspect, stack (WBPP 2.x), auto-process, replay recipes, and convert astrophotography files."""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, is_dataclass
import glob
import json
import os
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np

from backend.engine.accel import get_accel_info
from backend.engine.advanced import comet_alignment, debanding_reduction, hdr_composition
from backend.engine.ai_onnx import (
    AI_MODEL_PROFILES,
    OPEN_SOURCE_MODEL_HUB,
    download_onnx_model,
    get_onnx_runtime_info,
    run_ai_task,
)
from backend.engine.astrometry import invalidate_quad_cache, solve_astrometry
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.catalog_db import get_catalog_db_stats, import_custom_csv, query_stars_cone
from backend.engine.color import blend_images, continuum_subtract_blend, spfc_calibrate
from backend.engine.denoise_sharpen import recombine_stars, separate_stars
from backend.engine.diagnostics import aberration_inspector, render_tilt_heatmap_png, smart_advisor_diagnose
from backend.engine.gpu_metal import detect_compute_backend
from backend.engine.io_handler import FITS_EXTS, SUPPORTED_IMAGE_EXTS, convert_fits_bytes, export_image_bytes, load_image_bytes
from backend.engine.lucky_imaging import SERSequenceReader, load_video_frames, run_lucky_imaging_pipeline
from backend.engine.macos_native import build_macos_app
from backend.engine.mgc import (
    SURVEY_PRESETS,
    fetch_hips_reference_survey,
    multiscale_gradient_correction,
)
from backend.engine.mosaic import stitch_mosaic
from backend.engine.pipeline import AUTO_PRESETS, execute_recipe
from backend.engine.preprocess import (
    drizzle_integrate_drop_shrink,
    measure_subframe_quality,
    normalized_scale_gradient,
    run_wbpp_pipeline,
    star_align_standalone,
)
from backend.engine.photometry import observation_metadata, render_light_curve_png, run_differential_photometry_sequence
from backend.engine.plugin_sandbox import discover_and_register_plugins
from backend.engine.starscape_stack import composite_nightscape, run_sky_ground_dual_stack
from backend.engine.stf import compute_auto_stf
from backend.engine.wbpp_inputs import WBPPStaging
from backend.registry import PROCESS_SPECS, get_process

SUPPORTED_EXTS = SUPPORTED_IMAGE_EXTS
CONVERT_EXTENSIONS = {"fits": "fits", "xisf": "xisf", "tiff16": "tiff", "tiff32": "tiff",
                      "png": "png", "jpeg": "jpg"}


def _expand_inputs(items: list[str]) -> list[Path]:
    """Expand files, directories, and glob patterns into sorted unique image paths."""
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in items:
        matched = glob.glob(raw, recursive=True)
        candidates = [Path(m) for m in matched] if matched else [Path(raw)]
        for p in candidates:
            if p.is_dir():
                for child in sorted(p.iterdir()):
                    if child.is_file() and child.suffix.lower() in SUPPORTED_EXTS:
                        rp = child.resolve()
                        if rp not in seen:
                            seen.add(rp)
                            paths.append(child)
            elif p.is_file():
                rp = p.resolve()
                if rp not in seen:
                    seen.add(rp)
                    paths.append(p)
    return paths


def _load_file(path: Path) -> tuple[Any, dict[str, Any]]:
    return load_image_bytes(path.name, path.read_bytes())


def _write_new_file(path: Path, raw: bytes) -> None:
    output = path.open("xb")
    try:
        with output:
            output.write(raw)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def _check_output_paths(outputs: list[tuple[Path, Path]]) -> bool:
    """Reject conflicts for the entire batch before creating any outputs."""
    def comparison_key(path: Path) -> str:
        resolved = str(path.resolve())
        if sys.platform == "darwin":
            return unicodedata.normalize("NFC", resolved).casefold()
        return os.path.normcase(resolved)

    inputs = {comparison_key(source): source for source, _ in outputs}
    planned: dict[str, Path] = {}
    for source, target in outputs:
        key = comparison_key(target)
        if key in inputs:
            print(f"输出路径冲突: {target} 是输入文件 {inputs[key]}", file=sys.stderr)
            return False
        if key in planned:
            print(f"输出路径冲突: {source} 和 {planned[key]} 都将写入 {target}", file=sys.stderr)
            return False
        if target.exists() or target.is_symlink():
            print(f"输出路径冲突: 输出已存在 {target}", file=sys.stderr)
            return False
        planned[key] = source
    return True


def _save_file(
    data: Any,
    header: dict[str, Any],
    out_path: Path,
    fmt: str | None = None,
    apply_stf: bool = False,
    linked_stf: bool = True,
    icc_profile: str = "srgb",
    *,
    overwrite: bool = True,
) -> Path:
    target_fmt = fmt or out_path.suffix.lstrip(".").lower() or "fits"
    if target_fmt == "tif":
        target_fmt = "tiff16"
    stf_params = compute_auto_stf(data, linked=linked_stf) if apply_stf else None
    raw, _, ext = export_image_bytes(
        data,
        header,
        fmt=target_fmt,
        stf_enabled=apply_stf,
        stf_params=stf_params,
        icc_profile=icc_profile,
    )
    if out_path.suffix == "":
        out_path = out_path.with_suffix(f".{ext}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if overwrite:
        out_path.write_bytes(raw)
    else:
        _write_new_file(out_path, raw)
    return out_path


def cmd_info(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data, header = _load_file(path)
    q = measure_subframe_quality(data)
    ch = 1 if data.ndim == 2 else data.shape[2]
    print(f"文件: {path}")
    print(f"尺寸: {data.shape[1]}x{data.shape[0]} · 通道: {ch} · float32 [0,1]")
    print(
        f"质量: 星点数={q['star_count']}  FWHM={q['median_fwhm']}px  "
        f"拉线(Ecc)={q['median_eccentricity']}  噪声MAD={q['noise_mad']}  综合评分={q['quality_score']}"
    )
    if header:
        print("FITS/元数据头:")
        for k, v in list(header.items())[:20]:
            print(f"  {k:12s} = {v}")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    files = _expand_inputs(args.inputs)
    if not files:
        print("未找到匹配的图像文件。", file=sys.stderr)
        return 1
    rows: list[dict[str, Any]] = []
    for f in files:
        try:
            data, _ = _load_file(f)
            q = measure_subframe_quality(data)
            rows.append({"file": f.name, "path": str(f), **q})
        except Exception as exc:
            print(f"跳过 {f.name}: {exc}", file=sys.stderr)

    rows.sort(key=lambda r: -r["quality_score"])
    print(f"{'文件名':32s} {'星点':>6s} {'FWHM':>7s} {'拉线':>7s} {'噪声MAD':>10s} {'评分':>9s}")
    print("-" * 76)
    for r in rows:
        print(
            f"{r['file'][:32]:32s} {r['star_count']:6d} {r['median_fwhm']:7.2f} "
            f"{r['median_eccentricity']:7.2f} {r['noise_mad']:10.6f} {r['quality_score']:9.3f}"
        )

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        if out_p.suffix.lower() == ".json":
            out_p.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            with out_p.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else [])
                writer.writeheader()
                writer.writerows(rows)
        print(f"已导出质量评估报告: {out_p}")
    return 0


def cmd_stack(args: argparse.Namespace) -> int:
    light_paths = _expand_inputs(args.lights)
    if not light_paths:
        print("错误: 未找到亮场 (Light) 图像。", file=sys.stderr)
        return 1

    pattern = None if args.debayer.upper() == "NONE" else args.debayer.upper()
    staging = WBPPStaging()
    with staging:
        def stage_frames(paths: list[Path]) -> list[Path]:
            return [path for _, path, _ in staging.stage(((p.name, p) for p in paths), raw_cfa=pattern is not None)]

        lights = staging.stage(((p.name, p) for p in light_paths), raw_cfa=pattern is not None)
        darks = stage_frames(_expand_inputs(args.darks or []))
        flats = stage_frames(_expand_inputs(args.flats or []))
        flat_darks = stage_frames(_expand_inputs(args.flat_darks or []))
        biases = stage_frames(_expand_inputs(args.biases or []))
        staging.prepare()
        master, diag = run_wbpp_pipeline(
            light_items=[(name, path) for name, path, _ in lights],
            scratch_dir=staging.root,
            darks=darks,
            flats=flats,
            flat_darks=flat_darks,
            biases=biases,
            do_cosmetic=not args.no_cosmetic,
            debayer_pattern=pattern,
            do_align=not args.no_align,
            distortion_correction=args.tps_distort,
            dark_optimization=args.dark_opt,
            pedestal=args.pedestal,
            do_local_norm=args.local_norm,
            drizzle_scale=args.drizzle,
            use_quality_weights=not args.equal_weights,
            max_fwhm=args.max_fwhm,
            max_eccentricity=args.max_ecc,
            integration_method=args.method,
            sigma_low=args.sigma_low,
            sigma_high=args.sigma_high,
        )

    print(f"{'帧文件':26s} {'角色':10s} {'星点':>5s} {'FWHM':>6s} {'拉线':>6s} {'权重':>7s} {'ΔX':>7s} {'ΔY':>7s} {'状态':8s}")
    print("-" * 92)
    for d in diag:
        print(
            f"{d['filename'][:26]:26s} {d['role']:10s} {d['stars']:5d} {d['fwhm']:6.2f} "
            f"{d.get('eccentricity', 0):6.2f} {d.get('weight', 1):7.3f} "
            f"{d['dx']:+7.2f} {d['dy']:+7.2f} {d['status']:8s}"
        )

    out_p = _save_file(
        master,
        {**staging.master_header(), "OBJECT": "AstroLab CLI Master", "NFRAMES": str(len(light_paths))},
        Path(args.output),
        fmt=args.format,
    )
    print(f"叠加完成，输出文件: {out_p}")
    return 0


def _batch_run_steps(
    inputs: list[str],
    output: str,
    steps: list[dict[str, Any]],
    fmt: str | None,
) -> int:
    files = _expand_inputs(inputs)
    if not files:
        print("未找到输入图像。", file=sys.stderr)
        return 1
    out_target = Path(output)
    is_dir_mode = len(files) > 1 or out_target.is_dir() or output.endswith(("/", "\\")) or out_target.suffix == ""
    target_fmt = fmt or ("fits" if is_dir_mode else out_target.suffix.lstrip("."))
    outputs = (
        [(source, out_target / f"{source.stem}.{CONVERT_EXTENSIONS[target_fmt]}") for source in files]
        if is_dir_mode else [(files[0], out_target)]
    )
    if not _check_output_paths(outputs):
        return 1
    if is_dir_mode:
        out_target.mkdir(parents=True, exist_ok=True)

    for source, target in outputs:
        data, hdr = _load_file(source)
        out_data, log = execute_recipe(data, steps, header=hdr)
        total_ms = sum(item["elapsed_ms"] for item in log)
        try:
            saved = _save_file(out_data, hdr, target, fmt=target_fmt, overwrite=False)
        except FileExistsError:
            print(f"输出路径冲突: 输出已存在 {target}", file=sys.stderr)
            return 1
        print(f"[OK] {source.name} -> {saved} ({len(log)} 步, {total_ms:.0f} ms)")
    return 0


def cmd_auto(args: argparse.Namespace) -> int:
    preset = AUTO_PRESETS.get(args.preset)
    if preset is None:
        print(f"未知预设: {args.preset}，可选: {', '.join(AUTO_PRESETS)}", file=sys.stderr)
        return 1
    return _batch_run_steps(args.inputs, args.output, preset["steps"], args.format)


def cmd_process(args: argparse.Namespace) -> int:
    recipe = json.loads(Path(args.recipe).read_text(encoding="utf-8"))
    steps = recipe.get("steps") if isinstance(recipe, dict) else recipe
    if not isinstance(steps, list) or not steps:
        print("配方 JSON 中未找到有效的 steps 列表。", file=sys.stderr)
        return 1
    return _batch_run_steps(args.inputs, args.output, steps, args.format)


def cmd_convert(args: argparse.Namespace) -> int:
    files = _expand_inputs(args.inputs)
    if not files:
        print("未找到输入图像。", file=sys.stderr)
        return 1
    out_dir = Path(args.output)
    extension = CONVERT_EXTENSIONS[args.to]
    conversions = [(source, out_dir / f"{source.stem}.{extension}") for source in files]
    if not _check_output_paths(conversions):
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    for source, target in conversions:
        try:
            if args.to == "fits" and source.suffix.lower() in FITS_EXTS:
                _write_new_file(target, convert_fits_bytes(source.read_bytes()))
            else:
                data, header = _load_file(source)
                _save_file(
                    data,
                    header,
                    target,
                    fmt=args.to,
                    apply_stf=args.stf,
                    linked_stf=not args.unlink,
                    icc_profile=getattr(args, "icc", "srgb"),
                    overwrite=False,
                )
        except FileExistsError:
            print(f"输出路径冲突: 输出已存在 {target}", file=sys.stderr)
            return 1
        print(f"[CONVERT] {source.name} -> {target}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    root = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["ASTROLAB_PORT"] = str(args.port)
    if args.no_browser:
        cmd = [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(args.port)]
        return subprocess.call(cmd, cwd=str(root), env=env)
    return subprocess.call(["bash", str(root / "run.sh")], cwd=str(root), env=env)


def cmd_list_ops(_: argparse.Namespace) -> int:
    print(f"{'操作 ID':24s} {'阶段':10s} {'分类':22s} {'默认参数'}")
    print("-" * 92)
    for spec in PROCESS_SPECS:
        defs = ", ".join(f"{p.name}={p.default}" for p in spec.params)
        print(f"{spec.id:24s} {spec.stage:10s} {spec.category[:20]:22s} {defs}")
    return 0


def cmd_run_op(args: argparse.Namespace) -> int:
    spec = get_process(args.op)
    params: dict[str, Any] = {}
    for kv in args.param or []:
        if "=" not in kv:
            print(f"参数格式错误 (应为 key=val): {kv}", file=sys.stderr)
            return 1
        k, v = kv.split("=", 1)
        k = k.strip()
        # Try JSON parse for lists/bools, else raw string coerced by registry
        try:
            params[k] = json.loads(v)
        except Exception:
            params[k] = v
    step = {"op": spec.id, "label": spec.name, "params": params}
    return _batch_run_steps(args.inputs, args.output, [step], args.format)


def cmd_benchmark(args: argparse.Namespace) -> int:
    report = run_calibration_benchmark()
    print(f"AstroLab 科学算法校准基准 — 通过 {report['passed']}/{report['total']} ({report['score_pct']}%) · 耗时 {report['total_ms']} ms")
    print("-" * 98)
    print(f"{'检查项':34s} {'状态':6s} {'实测结果':34s} {'判定标准'}")
    print("-" * 98)
    for chk in report["checks"]:
        flag = "PASS" if chk["passed"] else "FAIL"
        print(f"{chk['name'][:32]:34s} {flag:6s} {chk['measured'][:32]:34s} {chk['threshold']}")
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写入基准报告: {out_p}")
    return 0 if report["overall_pass"] else 1


def cmd_solve(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data, hdr = _load_file(path)
    new_hdr, info = solve_astrometry(
        data,
        hdr,
        object_hint=args.object,
        ra_deg=args.ra,
        dec_deg=args.dec,
        focal_mm=args.focal_mm,
        pixel_um=args.pixel_um,
        pixel_scale_arcsec=args.scale,
        rotation_deg=args.rotation,
        blind=args.blind,
        fit_sip=args.sip,
    )
    print(
        f"WCS 解算成功 ({info.get('solver_engine', 'tan')}): 中心={info['ra_hms']} {info['dec_dms']} · "
        f"像素尺度={info['pixel_scale_arcsec']}\"/px · 视场={info['fov_arcmin'][0]}×{info['fov_arcmin'][1]}′ · "
        f"星点={info['detected_stars']} · 命中天体={info['catalog_objects_in_fov']}"
    )
    if args.output:
        saved = _save_file(data, new_hdr, Path(args.output), fmt="fits")
        print(f"已写入含 WCS 头的 FITS: {saved}")
    return 0


def cmd_mosaic(args: argparse.Namespace) -> int:
    panel_paths = _expand_inputs(args.panels)
    if len(panel_paths) < 2:
        print("错误: 马赛克拼接至少需要 2 张重叠面板图像。", file=sys.stderr)
        return 1
    panels = [(p.name, _load_file(p)[0]) for p in panel_paths]
    mosaic, info = stitch_mosaic(
        panels,
        feather_px=args.feather,
        match_gradients=not args.no_match,
        blend_mode=args.blend,
    )
    saved = _save_file(
        mosaic,
        {"OBJECT": "AstroLab Mosaic", "NPANELS": str(info["panels_placed"])},
        Path(args.output),
        fmt=args.format,
    )
    print(f"马赛克拼接完成: {info['width']}×{info['height']} ({info['panels_placed']} 面板) -> {saved}")
    return 0


def _parse_xy(raw: str | None) -> tuple[float, float] | None:
    if not raw:
        return None
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 2:
        raise ValueError(f"坐标格式应为 x,y: {raw}")
    return float(parts[0]), float(parts[1])


def cmd_hdr(args: argparse.Namespace) -> int:
    paths = _expand_inputs(args.files)
    if len(paths) < 2:
        print("错误: HDRComposition 至少需要 2 张不同曝光图像。", file=sys.stderr)
        return 1
    frames = [_load_file(p)[0] for p in paths]
    out, info = hdr_composition(
        frames,
        binarizing_threshold=args.threshold,
        mask_smoothness=args.smooth,
    )
    saved = _save_file(out, {"OBJECT": "AstroLab HDRComposite"}, Path(args.output), fmt=args.format)
    print(f"HDRComposition 完成: 动态范围增益={info['dynamic_range_gain']}x -> {saved}")
    return 0


def cmd_comet(args: argparse.Namespace) -> int:
    paths = _expand_inputs(args.files)
    if len(paths) < 3:
        print("错误: CometAlignment 至少需要 3 帧序列。", file=sys.stderr)
        return 1
    frames = [(p.name, _load_file(p)[0]) for p in paths]
    res = comet_alignment(
        frames,
        start_xy=_parse_xy(args.start),
        end_xy=_parse_xy(args.end),
        star_subtract=not args.no_star_sub,
    )
    out_path = Path(args.output)
    saved = _save_file(res["combined"], {"OBJECT": "AstroLab CometCombined"}, out_path, fmt=args.format)
    if args.stars_out:
        _save_file(res["stars_only"], {"OBJECT": "Comet StarsOnly"}, Path(args.stars_out), fmt=args.format)
    if args.comet_out:
        _save_file(res["comet_only"], {"OBJECT": "Comet Only"}, Path(args.comet_out), fmt=args.format)
    print(f"CometAlignment 完成 ({res['n_frames']} 帧) -> {saved}")
    return 0


def cmd_deband(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.input))
    out, info = debanding_reduction(
        data,
        amount=args.amount,
        direction=args.direction,
        sigma_protect=args.sigma_protect,
        protect_highlights=not args.no_protect,
    )
    saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
    print(
        f"DeBanding 完成 ({info['direction']}): 条纹 RMS {info['banding_rms_before']:.5f} → {info['banding_rms_after']:.5f} -> {saved}"
    )
    return 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.file))
    adv = smart_advisor_diagnose(data, hdr)
    print(
        f"光学诊断总分: {adv['overall_score']}/100 | FWHM={adv['metrics']['center_fwhm']}px | "
        f"边角倾斜={adv['metrics']['corner_tilt_pct']}% | SNR={adv['metrics']['snr_db']} dB"
    )
    print(f"结论: {adv['metrics']['backfocus_diagnosis']}")
    if args.aberration:
        mosaic, _ = aberration_inspector(data)
        saved_ab = _save_file(mosaic, hdr, Path(args.aberration), fmt="fits")
        print(f"已导出 3×3 像场拼图: {saved_ab}")
    if args.heatmap:
        png_bytes, _ = render_tilt_heatmap_png(data)
        Path(args.heatmap).write_bytes(png_bytes)
        print(f"已导出 FWHM/Tilt 热力图: {args.heatmap}")
    return 0


def cmd_ai_run(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.file))
    out, info = run_ai_task(
        data,
        task=args.task,
        model_name=args.model,
        tile_size=args.tile,
        overlap=args.overlap,
        blend_amount=args.blend,
        prefer_coreml=not args.cpu,
        pre_stretch=bool(args.pre_stretch),
        profile=args.profile,
        cond_vec=args.cond,
        guard_margin=args.guard_margin,
        auto_linear_norm=args.auto_linear_norm,
    )
    saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
    extra: list[str] = []
    if info.get("dynamic_snr") is not None:
        extra.append(f"dyn_snr={info['dynamic_snr']}")
    if info.get("deconv_damped"):
        extra.append(f"damped_cond={info.get('cond_vec')}")
    extra_str = (" · " + " · ".join(extra)) if extra else ""
    print(
        f"AI 分块推理完成 ({info['engine']} · tiles={info['tiles_run']} · "
        f"auto_norm={info.get('auto_linear_norm')}{extra_str}) -> {saved}"
    )
    if args.stars_out:
        stars = np.clip(data.astype(np.float32, copy=False) - out, 0.0, 1.0).astype(np.float32)
        stars_saved = _save_file(stars, hdr, Path(args.stars_out), fmt=args.format)
        print(f"已导出可逆星点层 (stars) -> {stars_saved}")
    for msg in info.get("warnings") or []:
        print(f"[WARN] {msg}", file=sys.stderr)
    return 0


def cmd_ai_models(args: argparse.Namespace) -> int:
    act = args.action
    if act == "status":
        print(json.dumps(get_onnx_runtime_info(), ensure_ascii=False, indent=2))
        return 0
    if act == "list":
        print(f"{'模型 ID':28s} {'Profile':22s} {'文件名':30s} {'SHA-256':14s} {'说明'}")
        print("-" * 120)
        for item in OPEN_SOURCE_MODEL_HUB:
            sha = (item.get("sha256") or "-")[:12]
            print(
                f"{item['id'][:28]:28s} {item['profile'][:22]:22s} "
                f"{item['filename'][:30]:30s} {sha:14s} {item.get('description', '')}"
            )
        return 0
    if act == "download":
        targets = list(args.model_ids or [])
        if args.all_openastroai:
            for mid in ("openastroai_denoise_v1", "openastroai_starsep_v1", "openastroai_deconv_v1"):
                if mid not in targets:
                    targets.append(mid)
        if not targets:
            print("错误: 请指定至少一个 model_id，或传入 --all-openastroai", file=sys.stderr)
            return 1
        for mid in targets:
            res = download_onnx_model(model_id=mid, timeout=args.timeout)
            m = res["model"]
            print(f"[OK] {mid} -> {m['name']} ({m['size_kb']} KB)")
        return 0
    print(f"未知 ai-models 操作: {act}", file=sys.stderr)
    return 1


def cmd_star_separate(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.file))
    starless, stars = separate_stars(
        data,
        sensitivity=args.sensitivity,
        halo_radius=args.halo,
        edge_halo_radius=args.edge_halo,
    )
    sl_saved = _save_file(starless, hdr, Path(args.starless), fmt=args.format)
    print(f"传统去星完成: starless -> {sl_saved}")
    if args.stars:
        st_saved = _save_file(stars, hdr, Path(args.stars), fmt=args.format)
        print(f"已导出星点层: stars -> {st_saved}")
    return 0


def cmd_star_recombine(args: argparse.Namespace) -> int:
    starless, hdr = _load_file(Path(args.starless))
    stars, _ = _load_file(Path(args.stars))
    combined = recombine_stars(starless, stars, star_strength=args.strength)
    saved = _save_file(combined, hdr, Path(args.output), fmt=args.format)
    print(f"星点 Screen 合并完成 (strength={args.strength}) -> {saved}")
    return 0


def cmd_nightscape(args: argparse.Namespace) -> int:
    act = args.action
    if act == "composite":
        if not args.sky or not args.ground:
            print("错误: nightscape composite 需要同时指定 --sky 与 --ground", file=sys.stderr)
            return 1
        sky, sky_hdr = _load_file(Path(args.sky))
        ground, _ = _load_file(Path(args.ground))
        subject = _load_file(Path(args.subject))[0] if args.subject else None
        out, info = composite_nightscape(
            sky,
            ground,
            subject_frame=subject,
            pitch_offset=args.pitch_offset,
            horizon_bias=args.horizon_bias,
            forest_denoise=args.forest_denoise,
            canopy_clamp=args.canopy_clamp,
            horizon_veil=args.horizon_veil,
            subject_align=not args.no_subject_align,
        )
        saved = _save_file(out, sky_hdr, Path(args.output), fmt=args.format)
        print(
            f"星野地景合成完成 (地景像素={info.get('matte_ground_fraction')}, "
            f"天空={info.get('matte_sky_fraction')}) -> {saved}"
        )
        return 0
    if act == "dual-stack":
        paths = _expand_inputs(args.files or [])
        if len(paths) < 2:
            print("错误: nightscape dual-stack 至少需要 2 帧星野序列", file=sys.stderr)
            return 1
        frames = [_load_file(p)[0] for p in paths]
        _, hdr0 = _load_file(paths[0])
        out, info = run_sky_ground_dual_stack(
            frames,
            feather_px=args.feather,
            horizon_bias=args.horizon_bias,
            sigma_clip=args.sigma_clip,
        )
        saved = _save_file(out, hdr0, Path(args.output), fmt=args.format)
        print(
            f"星野天/地双叠加完成 ({info.get('n_frames', len(paths))} 帧, "
            f"RMS={info.get('sky_alignment_rms_px')}px) -> {saved}"
        )
        return 0
    print(f"未知 nightscape 操作: {act}", file=sys.stderr)
    return 1


def cmd_lucky(args: argparse.Namespace) -> int:
    raw_inputs = list(args.inputs)
    frames: list[np.ndarray] = []
    hdr0: dict[str, Any] = {"OBJECT": "AstroLab Lucky Stack"}
    if len(raw_inputs) == 1 and Path(raw_inputs[0]).is_file():
        src = Path(raw_inputs[0])
        suf = src.suffix.lower()
        if suf == ".ser":
            frames = SERSequenceReader(src).read_all(max_frames=args.max_frames)
        elif suf in (".avi", ".mp4", ".mov"):
            frames = load_video_frames(src, max_frames=args.max_frames)
    if not frames:
        paths = _expand_inputs(raw_inputs)
        if len(paths) < 2:
            print("错误: lucky 成像至少需要 1 个 SER/AVI 视频或 2 张图像序列", file=sys.stderr)
            return 1
        frames = [_load_file(p)[0] for p in paths[: args.max_frames]]
        _, hdr0 = _load_file(paths[0])
    wg = tuple(float(v) for v in args.wavelet)
    if len(wg) != 4:
        print("错误: --wavelet 必须提供 4 个浮点增益", file=sys.stderr)
        return 1
    out, info = run_lucky_imaging_pipeline(
        frames,
        keep_fraction=args.keep,
        ap_size=args.ap_size,
        ap_overlap=args.ap_overlap,
        wavelet_gains=wg,  # type: ignore[arg-type]
        denoise_sigma=args.denoise,
        rgb_align=not args.no_rgb_align,
    )
    saved = _save_file(out, hdr0, Path(args.output), fmt=args.format)
    print(
        f"行星幸运成像完成 (精选 {info.get('selected_frames')}/{info.get('total_frames')} 帧, "
        f"AP={info.get('ap_count')}) -> {saved}"
    )
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    act = args.action
    if act == "stats":
        print(json.dumps(get_catalog_db_stats(), ensure_ascii=False, indent=2))
        return 0
    if act == "import":
        if not args.csv_file:
            print("错误: catalog import 需要提供 CSV 文件路径", file=sys.stderr)
            return 1
        raw = Path(args.csv_file).expanduser().read_text(encoding="utf-8-sig")
        res = import_custom_csv(raw, catalog_name=args.name, kind=args.kind)
        invalidate_quad_cache()
        print(f"导入成功 ({res['kind']}/{res['catalog_name']}): +{res['imported']} 条, 跳过 {res['skipped']} 条")
        return 0
    if act == "cone":
        if args.ra is None or args.dec is None:
            print("错误: catalog cone 需要指定 --ra 与 --dec", file=sys.stderr)
            return 1
        stars = query_stars_cone(args.ra, args.dec, radius_deg=args.radius, limit=args.limit)
        print(json.dumps({"count": len(stars), "stars": stars}, ensure_ascii=False, indent=2))
        return 0
    print(f"未知 catalog 操作: {act}", file=sys.stderr)
    return 1


def cmd_accel(_args: argparse.Namespace) -> int:
    info = get_accel_info()
    backend = detect_compute_backend()
    info["gpu_metal"] = asdict(backend) if is_dataclass(backend) else dict(backend.__dict__)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_build_app(args: argparse.Namespace) -> int:
    info = build_macos_app(output_dir=args.output_dir, app_name=args.name, port=args.port)
    print(f"macOS 应用已生成: {info['app_path']}")
    return 0


def cmd_spfc(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.file))
    out, info = spfc_calibrate(
        data,
        header=hdr,
        white_ref=args.white_ref,
        sensor_profile=args.sensor,
        target_flux_scale=args.scale,
    )
    hdr_out = dict(hdr)
    hdr_out.update(info.get("header_updates", {}))
    saved = _save_file(out, hdr_out, Path(args.output), fmt=args.format)
    print(
        f"SPFC 光谱通量定标 ({info['calibration_mode']} · stars={info['stars_used']} · "
        f"R2={info['r2_per_channel']} · gains={info['gains']}) -> {saved}"
    )
    return 0


def cmd_mgc(args: argparse.Namespace) -> int:
    tgt, tgt_hdr = _load_file(Path(args.file))
    if args.ref:
        ref, ref_hdr = _load_file(Path(args.ref))
        ref_src = args.ref
    else:
        ref, ref_hdr = fetch_hips_reference_survey(
            tgt_hdr, tgt.shape[1], tgt.shape[0], survey=args.survey
        )
        ref_src = args.survey
    out, _, info = multiscale_gradient_correction(
        tgt,
        ref,
        target_header=tgt_hdr,
        ref_header=ref_hdr,
        gradient_scale=args.scale,
        structure_separation=args.sep,
        amount=args.amount,
    )
    saved = _save_file(out, tgt_hdr, Path(args.output), fmt=args.format)
    print(
        f"MGC 参考去光害 (ref={ref_src} · scales={info['scale_factors']} · "
        f"grad_drop={info['gradient_reduction_pct']}%) -> {saved}"
    )
    return 0


def cmd_bxt_lite(args: argparse.Namespace) -> int:
    data, hdr = _load_file(Path(args.file))
    out, info = bxt_lite_deconvolution(
        data,
        correct_only=bool(args.correct_only),
        sharpen_stars=args.sharpen_stars,
        adjust_halos=args.adjust_halos,
        sharpen_nonstellar=args.sharpen_nonstellar,
        grid_n=args.grid,
        iterations=args.iterations,
        align_channels=not args.no_ca,
    )
    saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
    print(
        f"BXT-Lite 完成 (ecc {info['ecc_before']}->{info['ecc_after']}, "
        f"FWHM {info['fwhm_before']}->{info['fwhm_after']}) -> {saved}"
    )
    return 0


def cmd_continuum(args: argparse.Namespace) -> int:
    rgb, hdr = _load_file(Path(args.rgb_file))
    ha, _ = _load_file(Path(args.ha_file))
    out, _, info = continuum_subtract_blend(
        rgb,
        ha,
        k_scale=args.k,
        ha_boost=args.boost,
        hb_ratio=args.hb,
    )
    saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
    print(f"ContinuumSubtraction 完成 (k={info['k_used']}, boost={info['ha_boost']}) -> {saved}")
    return 0


def cmd_blend(args: argparse.Namespace) -> int:
    base, hdr = _load_file(Path(args.base_file))
    top, _ = _load_file(Path(args.top_file))
    out = blend_images(base, top, mode=args.mode, opacity=args.opacity, invert_top=bool(args.invert_top))
    saved = _save_file(out, hdr, Path(args.output), fmt=args.format)
    print(f"ImageBlend ({args.mode}, opacity={args.opacity}) -> {saved}")
    return 0


def cmd_align(args: argparse.Namespace) -> int:
    tgt, _ = _load_file(Path(args.target))
    ref, ref_hdr = _load_file(Path(args.ref))
    aligned, info = star_align_standalone(tgt, ref, distortion_correction=args.tps)
    saved = _save_file(aligned, ref_hdr, Path(args.output), fmt=args.format)
    print(
        f"StarAlignment 完成 (匹配={info['matched_stars']} 星 · dx={info['dx']:.2f}, dy={info['dy']:.2f}, "
        f"θ={info['angle_deg']:.2f}°, TPS={info['tps_applied']}) -> {saved}"
    )
    return 0


def cmd_nsg(args: argparse.Namespace) -> int:
    tgt, tgt_hdr = _load_file(Path(args.target))
    ref, _ = _load_file(Path(args.ref))
    out, info = normalized_scale_gradient(tgt, ref, grid_n=args.grid)
    saved = _save_file(out, tgt_hdr, Path(args.output), fmt=args.format)
    print(f"NSG 测光对齐完成 (scales={info['scales']}, matched={info['matched_stars']}) -> {saved}")
    return 0


def cmd_drizzle(args: argparse.Namespace) -> int:
    paths = _expand_inputs(args.files)
    if len(paths) < 2:
        print("错误: Drop-Shrink Drizzle 至少需要 2 帧图像。", file=sys.stderr)
        return 1
    frames = [_load_file(p)[0] for p in paths]
    _, hdr0 = _load_file(paths[0])
    out, info = drizzle_integrate_drop_shrink(frames, scale=args.scale, drop_size=args.drop)
    saved = _save_file(out, hdr0, Path(args.output), fmt=args.format)
    print(
        f"Drop-Shrink Drizzle ({info['scale']}x, drop={info['drop_size']}, cov={info['coverage_pct']}%) -> {saved}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="astrolab",
        description="AstroLab macOS 天文摄影后期与批量校准 CLI 工具",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="查看单张图像元数据与星点质量")
    p_info.add_argument("file")
    p_info.set_defaults(func=cmd_info)

    p_insp = sub.add_parser("inspect", help="批量评估文件夹/多张亮场质量 (FWHM / 拉线 / 噪声)")
    p_insp.add_argument("inputs", nargs="+")
    p_insp.add_argument("-o", "--out", help="输出 CSV 或 JSON 报告路径")
    p_insp.set_defaults(func=cmd_inspect)

    p_stack = sub.add_parser("stack", help="WBPP 3.0 批量校准、配准与叠加")
    p_stack.add_argument("--lights", nargs="+", required=True)
    p_stack.add_argument("--darks", nargs="*")
    p_stack.add_argument("--flats", nargs="*")
    p_stack.add_argument("--flat-darks", nargs="*", dest="flat_darks")
    p_stack.add_argument("--biases", nargs="*")
    p_stack.add_argument("--debayer", default="NONE", choices=["NONE", "RGGB", "BGGR", "GRBG", "GBRG"])
    p_stack.add_argument(
        "--method",
        default="winsorized_sigma",
        choices=["winsorized_sigma", "esd", "linear_fit", "sigma_clip", "fast", "median", "average"],
    )
    p_stack.add_argument("--sigma-low", type=float, default=2.8)
    p_stack.add_argument("--sigma-high", type=float, default=2.8)
    p_stack.add_argument("--tps-distort", action="store_true", dest="tps_distort", help="启用 2D TPS 非刚性镜头畸变配准")
    p_stack.add_argument("--dark-opt", action="store_true", help="启用暗场自动热缩放优化")
    p_stack.add_argument("--pedestal", type=float, default=0.0, help="输出防黑场截断 Pedestal")
    p_stack.add_argument("--local-norm", action="store_true", help="启用局部梯度归一化 (LocalNormalization)")
    p_stack.add_argument("--drizzle", type=int, default=1, choices=[1, 2], help="Drizzle 过采样倍率 (1 或 2)")
    p_stack.add_argument("--max-fwhm", type=float, default=0.0, help="自动剔除 FWHM 超过阈值的帧")
    p_stack.add_argument("--max-ecc", type=float, default=0.0, help="自动剔除拉线(Eccentricity)超过阈值的帧")
    p_stack.add_argument("--equal-weights", action="store_true", help="关闭质量加权，使用等权叠加")
    p_stack.add_argument("--no-cosmetic", action="store_true")
    p_stack.add_argument("--no-align", action="store_true")
    p_stack.add_argument("-o", "--output", default="Master_Light.fits")
    p_stack.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_stack.set_defaults(func=cmd_stack)

    p_auto = sub.add_parser("auto", help="一键智能批处理 (GC + SPCC/NBN + MLT + MAS)")
    p_auto.add_argument("inputs", nargs="+")
    p_auto.add_argument("--preset", default="broadband_nebula", choices=list(AUTO_PRESETS.keys()))
    p_auto.add_argument("-o", "--output", required=True, help="输出文件或目录（拒绝覆盖）")
    p_auto.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_auto.set_defaults(func=cmd_auto)

    p_proc = sub.add_parser("process", help="使用 Web 导出的配方 JSON 批量处理图像")
    p_proc.add_argument("inputs", nargs="+")
    p_proc.add_argument("--recipe", required=True, help="配方 JSON 文件路径")
    p_proc.add_argument("-o", "--output", required=True, help="输出文件或目录（拒绝覆盖）")
    p_proc.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_proc.set_defaults(func=cmd_process)

    p_conv = sub.add_parser("convert", help="批量格式转换 (支持可选自动 STF 拉伸)")
    p_conv.add_argument("inputs", nargs="+")
    p_conv.add_argument("--to", required=True, choices=list(CONVERT_EXTENSIONS))
    p_conv.add_argument("-o", "--output", required=True, help="输出目录（同名输出存在时拒绝转换）")
    p_conv.add_argument("--stf", action="store_true", help="转换为 PNG/JPG 时应用 Auto-STF")
    p_conv.add_argument("--unlink", action="store_true", help="使用非联动通道 STF")
    p_conv.add_argument("--icc", default="srgb", choices=["srgb", "display_p3", "adobergb", "none"], help="嵌入 ICC 色彩配置文件")
    p_conv.set_defaults(func=cmd_convert)

    p_srv = sub.add_parser("serve", help="启动 AstroLab 本地 Web 工作台")
    p_srv.add_argument("--port", type=int, default=8766)
    p_srv.add_argument("--no-browser", action="store_true")
    p_srv.set_defaults(func=cmd_serve)

    p_lops = sub.add_parser("list-ops", help="列出所有标准化处理操作与参数默认值")
    p_lops.set_defaults(func=cmd_list_ops)

    p_run = sub.add_parser("run", help="对单张或整文件夹图像执行指定处理操作")
    p_run.add_argument("op", help="操作 ID（可通过 list-ops 查看）")
    p_run.add_argument("inputs", nargs="+")
    p_run.add_argument("-p", "--param", action="append", help="覆盖参数 key=value（可多次指定）")
    p_run.add_argument("-o", "--output", required=True, help="输出文件或目录（拒绝覆盖）")
    p_run.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_run.set_defaults(func=cmd_run_op)

    p_bm = sub.add_parser("benchmark", help="运行 52 项科学真值验证基准")
    p_bm.add_argument("-o", "--out", help="输出 JSON 报告路径")
    p_bm.set_defaults(func=cmd_benchmark)

    p_solve = sub.add_parser("solve", help="天体测量 WCS 解算与四星盲解并写入 FITS WCS 头")
    p_solve.add_argument("file")
    p_solve.add_argument("--object", help="目标天体名（如 M42, M31, M45）")
    p_solve.add_argument("--ra", type=float, help="中心赤经 (度)")
    p_solve.add_argument("--dec", type=float, help="中心赤纬 (度)")
    p_solve.add_argument("--focal-mm", type=float, dest="focal_mm", help="望远镜焦距 (mm)")
    p_solve.add_argument("--pixel-um", type=float, dest="pixel_um", help="相机像元尺寸 (μm)")
    p_solve.add_argument("--scale", type=float, help="像素尺度 (arcsec/px)")
    p_solve.add_argument("--rotation", type=float, default=0.0, help="视场旋转角 (度)")
    p_solve.add_argument("--blind", action="store_true", help="强制使用四星几何哈希无提示盲解星")
    p_solve.add_argument("--sip", action="store_true", help="拟合并写入 TAN-SIP 2阶光学畸变多项式")
    p_solve.add_argument("-o", "--output", help="输出带 WCS 头的 FITS 路径")
    p_solve.set_defaults(func=cmd_solve)

    p_mos = sub.add_parser("mosaic", help="多面板星野重叠配准与无缝马赛克拼接")
    p_mos.add_argument("panels", nargs="+")
    p_mos.add_argument("--feather", type=int, default=48, help="羽化融合宽度 (px)")
    p_mos.add_argument("--blend", default="feather", choices=["feather", "poisson"], help="拼接融合算法")
    p_mos.add_argument("--no-match", action="store_true", help="关闭重叠区亮度匹配")
    p_mos.add_argument("-o", "--output", default="Mosaic_Stitched.fits")
    p_mos.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_mos.set_defaults(func=cmd_mosaic)

    p_hdr = sub.add_parser("hdr", help="HDRComposition 多曝光高动态范围线性融合")
    p_hdr.add_argument("files", nargs="+")
    p_hdr.add_argument("--threshold", type=float, default=0.80, help="二值化过曝替换阈值")
    p_hdr.add_argument("--smooth", type=float, default=3.0, help="掩膜过渡羽化半径 (px)")
    p_hdr.add_argument("-o", "--output", default="HDR_Composite.fits")
    p_hdr.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_hdr.set_defaults(func=cmd_hdr)

    p_cmt = sub.add_parser("comet", help="CometAlignment 移动彗星与静止背景星场分离叠加")
    p_cmt.add_argument("files", nargs="+")
    p_cmt.add_argument("--start", help="首帧彗核坐标 x,y（省略则自动跟踪）")
    p_cmt.add_argument("--end", help="末帧彗核坐标 x,y")
    p_cmt.add_argument("--no-star-sub", action="store_true", dest="no_star_sub")
    p_cmt.add_argument("--stars-out", dest="stars_out")
    p_cmt.add_argument("--comet-out", dest="comet_out")
    p_cmt.add_argument("-o", "--output", default="Comet_Combined.fits")
    p_cmt.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_cmt.set_defaults(func=cmd_comet)

    p_deb = sub.add_parser("deband", help="CanonBandingReduction / CMOS 传感器条纹降噪")
    p_deb.add_argument("input")
    p_deb.add_argument("--direction", default="horizontal", choices=["horizontal", "vertical", "both"])
    p_deb.add_argument("--amount", type=float, default=0.8)
    p_deb.add_argument("--sigma-protect", type=float, default=1.5, dest="sigma_protect")
    p_deb.add_argument("--no-protect", action="store_true", dest="no_protect")
    p_deb.add_argument("-o", "--output", required=True)
    p_deb.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_deb.set_defaults(func=cmd_deband)

    p_diag = sub.add_parser("diagnose", help="光学像场 3×3 诊断、Tilt 热力图与智能处理建议")
    p_diag.add_argument("file")
    p_diag.add_argument("--aberration", help="导出 3×3 像场拼图 FITS 路径")
    p_diag.add_argument("--heatmap", help="导出 FWHM/Tilt 等高线热力图 PNG 路径")
    p_diag.set_defaults(func=cmd_diagnose)

    p_ai = sub.add_parser("ai-run", help="本地 ONNX Runtime / CoreML 分块滑窗 AI 推理")
    p_ai.add_argument("file")
    p_ai.add_argument("--task", default="starless", choices=["starless", "denoise", "deconv", "bg_extract", "custom"])
    p_ai.add_argument("--model", default="builtin", help="builtin 或 .onnx 模型路径")
    p_ai.add_argument("--profile", default=None, choices=list(AI_MODEL_PROFILES.keys()), help="预设模型管线配置")
    p_ai.add_argument("--pre-stretch", action="store_true", dest="pre_stretch", help="推理前自动可逆 MTF 拉伸并在推理后逆还原线性空间")
    p_ai.add_argument("--auto-linear-norm", action=argparse.BooleanOptionalAction, default=None, dest="auto_linear_norm", help="开关线性自动归一化与域/SNR 保护")
    p_ai.add_argument("--tile", type=int, default=None, help="滑窗块大小（省略则使用 Profile 默认值）")
    p_ai.add_argument("--overlap", type=int, default=None, help="滑窗重叠像素（省略则使用 Profile 默认值）")
    p_ai.add_argument("--guard-margin", type=int, default=None, dest="guard_margin", help="边缘保护裁剪宽度（省略则使用 Profile 默认值）")
    p_ai.add_argument("--cond", nargs="+", type=float, default=None, help="模型条件向量（如 Denoise [strength detail] 或 Deconv [correct stars nonstellar]）")
    p_ai.add_argument("--blend", type=float, default=1.0)
    p_ai.add_argument("--cpu", action="store_true", help="仅使用 CPUExecutionProvider")
    p_ai.add_argument("--stars-out", default=None, dest="stars_out", help="可选导出可逆 stars 差值层路径")
    p_ai.add_argument("-o", "--output", required=True)
    p_ai.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_ai.set_defaults(func=cmd_ai_run)

    p_aim = sub.add_parser("ai-models", help="查看/下载并 SHA-256 校验 OpenAstroAI 与预置 ONNX 模型")
    p_aim.add_argument("action", choices=["status", "list", "download"])
    p_aim.add_argument("model_ids", nargs="*", help="download 操作时指定的模型 ID")
    p_aim.add_argument("--all-openastroai", action="store_true", dest="all_openastroai", help="一键下载全部 3 个 OpenAstroAI v1.2.0 权重")
    p_aim.add_argument("--timeout", type=float, default=180.0)
    p_aim.set_defaults(func=cmd_ai_models)

    p_ss = sub.add_parser("star-separate", help="传统多尺度抠洞分离 Starless 与 Stars 双图层")
    p_ss.add_argument("file")
    p_ss.add_argument("--starless", required=True, help="输出无星底图路径")
    p_ss.add_argument("--stars", default=None, help="可选输出星点层路径")
    p_ss.add_argument("--sensitivity", type=float, default=3.5)
    p_ss.add_argument("--halo", type=int, default=3)
    p_ss.add_argument("--edge-halo", type=int, default=0, dest="edge_halo")
    p_ss.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_ss.set_defaults(func=cmd_star_separate)

    p_sr = sub.add_parser("star-recombine", help="Screen 混合合并 Starless 与 Stars 图层")
    p_sr.add_argument("--starless", required=True)
    p_sr.add_argument("--stars", required=True)
    p_sr.add_argument("--strength", type=float, default=1.0)
    p_sr.add_argument("-o", "--output", required=True)
    p_sr.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_sr.set_defaults(func=cmd_star_recombine)

    p_ns = sub.add_parser("nightscape", help="广角星野地景多帧合成 (composite) 与天地分离双叠加 (dual-stack)")
    p_ns.add_argument("action", choices=["composite", "dual-stack"])
    p_ns.add_argument("files", nargs="*", help="dual-stack 模式输入 2+ 帧星野序列")
    p_ns.add_argument("--sky", default=None, help="composite 模式：已跟踪/干净天空图")
    p_ns.add_argument("--ground", default=None, help="composite 模式：清晰静止地景图")
    p_ns.add_argument("--subject", default=None, help="composite 模式：可选人物/点亮主体帧")
    p_ns.add_argument("--pitch-offset", type=int, default=0, dest="pitch_offset")
    p_ns.add_argument("--horizon-bias", type=float, default=0.0, dest="horizon_bias")
    p_ns.add_argument("--forest-denoise", type=float, default=0.65, dest="forest_denoise")
    p_ns.add_argument("--canopy-clamp", type=float, default=0.85, dest="canopy_clamp")
    p_ns.add_argument("--horizon-veil", type=float, default=0.12, dest="horizon_veil")
    p_ns.add_argument("--no-subject-align", action="store_true", dest="no_subject_align")
    p_ns.add_argument("--feather", type=float, default=12.0, help="dual-stack 地平线过渡羽化像素")
    p_ns.add_argument("--sigma-clip", type=float, default=2.6, dest="sigma_clip")
    p_ns.add_argument("-o", "--output", required=True)
    p_ns.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_ns.set_defaults(func=cmd_nightscape)

    p_lk = sub.add_parser("lucky", help="行星幸运成像 (SER/AVI 视频或图像序列 AP 多点对齐叠加与小波锐化)")
    p_lk.add_argument("inputs", nargs="+", help="单个 SER/AVI 视频文件或 2+ 张图像文件")
    p_lk.add_argument("--keep", type=float, default=0.30, help="优选保留帧比例 (0-1)")
    p_lk.add_argument("--ap-size", type=int, default=40, dest="ap_size")
    p_lk.add_argument("--ap-overlap", type=float, default=0.50, dest="ap_overlap")
    p_lk.add_argument("--wavelet", nargs=4, type=float, default=[2.05, 1.55, 1.22, 1.04])
    p_lk.add_argument("--denoise", type=float, default=0.65)
    p_lk.add_argument("--no-rgb-align", action="store_true", dest="no_rgb_align")
    p_lk.add_argument("--max-frames", type=int, default=300, dest="max_frames")
    p_lk.add_argument("-o", "--output", default="Lucky_Stack.fits")
    p_lk.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_lk.set_defaults(func=cmd_lucky)

    p_al = sub.add_parser("align", help="独立 StarAlignment 跨通道对齐配准")
    p_al.add_argument("target")
    p_al.add_argument("--ref", required=True, help="参考对齐基准图像")
    p_al.add_argument("--tps", action="store_true", help="启用 2D TPS 非刚性纠偏")
    p_al.add_argument("-o", "--output", required=True)
    p_al.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_al.set_defaults(func=cmd_align)

    p_nsg = sub.add_parser("nsg", help="NormalizedScaleGradient 恒星测光梯度对齐")
    p_nsg.add_argument("target")
    p_nsg.add_argument("--ref", required=True, help="测光对齐参考基准图像")
    p_nsg.add_argument("--grid", type=int, default=3)
    p_nsg.add_argument("-o", "--output", required=True)
    p_nsg.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_nsg.set_defaults(func=cmd_nsg)

    p_dr = sub.add_parser("drizzle", help="真水滴收缩 Drop-Shrink Sub-pixel Drizzle 超采样叠加")
    p_dr.add_argument("files", nargs="+")
    p_dr.add_argument("--scale", type=int, default=2, choices=[2, 3])
    p_dr.add_argument("--drop", type=float, default=0.7)
    p_dr.add_argument("-o", "--output", default="Drizzle_Master.fits")
    p_dr.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_dr.set_defaults(func=cmd_drizzle)

    p_cat = sub.add_parser("catalog", help="离线 SQLite 星表管理与自定义 CSV 导入/锥形检索")
    p_cat.add_argument("action", choices=["stats", "import", "cone"])
    p_cat.add_argument("csv_file", nargs="?", help="import 操作时的 CSV 文件路径")
    p_cat.add_argument("--name", default="custom", help="自定义星表源名称")
    p_cat.add_argument("--kind", default="stars", choices=["stars", "dso"])
    p_cat.add_argument("--ra", type=float, help="cone 查询中心 RA (°)")
    p_cat.add_argument("--dec", type=float, help="cone 查询中心 Dec (°)")
    p_cat.add_argument("--radius", type=float, default=2.0, help="cone 查询半径 (°)")
    p_cat.add_argument("--limit", type=int, default=50)
    p_cat.set_defaults(func=cmd_catalog)

    p_acc = sub.add_parser("accel", help="查看 Apple Silicon Numba 并行与 CoreML 加速引擎状态")
    p_acc.set_defaults(func=cmd_accel)

    p_app = sub.add_parser("build-app", help="打包生成可双击启动与拖放打开文件的 macOS AstroLab.app")
    p_app.add_argument("-o", "--output-dir", dest="output_dir", default=None, help="输出目录（默认 dist/）")
    p_app.add_argument("--name", default="AstroLab")
    p_app.add_argument("--port", type=int, default=8766)
    p_app.set_defaults(func=cmd_build_app)

    p_spfc = sub.add_parser("spfc", help="SPFC 光谱通量定标并写入 FITS SPFC 定标关键字")
    p_spfc.add_argument("file")
    p_spfc.add_argument("--white-ref", dest="white_ref", default="G2V")
    p_spfc.add_argument("--sensor", default="generic_osc")
    p_spfc.add_argument("--scale", type=float, default=1.0)
    p_spfc.add_argument("-o", "--output", required=True)
    p_spfc.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_spfc.set_defaults(func=cmd_spfc)

    p_mgc = sub.add_parser("mgc", help="MultiscaleGradientCorrection 参考巡天/参考底图去光害")
    p_mgc.add_argument("file")
    p_mgc.add_argument("--ref", default=None, help="本地参考底图文件路径（不指定则自动从 HiPS 下载）")
    p_mgc.add_argument("--survey", default="dss2_color", choices=list(SURVEY_PRESETS.keys()))
    p_mgc.add_argument("--scale", type=float, default=0.35)
    p_mgc.add_argument("--sep", type=float, default=0.65)
    p_mgc.add_argument("--amount", type=float, default=1.0)
    p_mgc.add_argument("-o", "--output", required=True)
    p_mgc.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_mgc.set_defaults(func=cmd_mgc)

    p_bxt = sub.add_parser("bxt-lite", help="BXT-Lite 经验 2D PSF 光学像差修复与星云解耦反卷积")
    p_bxt.add_argument("file")
    p_bxt.add_argument("--correct-only", action="store_true", dest="correct_only")
    p_bxt.add_argument("--sharpen-stars", type=float, default=0.45, dest="sharpen_stars")
    p_bxt.add_argument("--adjust-halos", type=float, default=0.25, dest="adjust_halos")
    p_bxt.add_argument("--sharpen-nonstellar", type=float, default=0.40, dest="sharpen_nonstellar")
    p_bxt.add_argument("--grid", type=int, default=3)
    p_bxt.add_argument("--iterations", type=int, default=12)
    p_bxt.add_argument("--no-ca", action="store_true", dest="no_ca")
    p_bxt.add_argument("-o", "--output", required=True)
    p_bxt.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_bxt.set_defaults(func=cmd_bxt_lite)

    p_cont = sub.add_parser("continuum", help="Ha 连续谱扣除与星系/星云红区增强融合")
    p_cont.add_argument("rgb_file")
    p_cont.add_argument("--ha", required=True, dest="ha_file")
    p_cont.add_argument("--k", type=float, default=0.0)
    p_cont.add_argument("--boost", type=float, default=0.85)
    p_cont.add_argument("--hb", type=float, default=0.15)
    p_cont.add_argument("-o", "--output", required=True)
    p_cont.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_cont.set_defaults(func=cmd_continuum)

    p_bl = sub.add_parser("blend", help="ImageBlend 多混合模式 32-bit 图像融合")
    p_bl.add_argument("base_file")
    p_bl.add_argument("--top", required=True, dest="top_file")
    p_bl.add_argument("--mode", default="screen", choices=["screen", "soft_light", "overlay", "multiply", "lighten", "darken", "add", "luminance", "color"])
    p_bl.add_argument("--opacity", type=float, default=0.75)
    p_bl.add_argument("--invert-top", action="store_true", dest="invert_top")
    p_bl.add_argument("-o", "--output", required=True)
    p_bl.add_argument("--format", choices=["fits", "xisf", "tiff16", "tiff32", "png", "jpeg"])
    p_bl.set_defaults(func=cmd_blend)

    p_plg = sub.add_parser("plugins", help="扫描并管理 ~/.astrolab/plugins 安全沙盒插件")
    p_plg.add_argument("--dir", default=None, help="自定义插件目录路径")
    p_plg.add_argument("--reload", action="store_true", help="强制重新校验并加载全部插件")
    p_plg.set_defaults(
        func=lambda a: (
            print(json.dumps(discover_and_register_plugins(a.dir, force_reload=bool(a.reload)), ensure_ascii=False, indent=2))
            or 0
        )
    )

    p_phot = sub.add_parser("photometry", help="跨帧差分孔径时间序列测光与 AAVSO/CSV 光变曲线导出")
    p_phot.add_argument("files", nargs="*", help="时间序列图像文件列表（留空并加 --demo 运行 40 帧合成凌星基准）")
    p_phot.add_argument("--demo", action="store_true", help="运行内置 40 帧视宁度/薄云凌星测光演示")
    p_phot.add_argument("--target", default="48,48", help="目标变星坐标 x,y")
    p_phot.add_argument("--comps", nargs="+", default=["20,22", "76,24", "24,74"], help="参考星坐标列表 x,y")
    p_phot.add_argument("--times-jd", nargs="+", type=float, help="按输入顺序指定各帧曝光中点的 UTC JD")
    p_phot.add_argument("--filter", dest="filter_band", help="覆盖 FITS FILTER 波段")
    p_phot.add_argument("--comp-mags", nargs="+", type=float, help="按参考星顺序指定星等")
    p_phot.add_argument("--obscode", default="ALAB", help="AAVSO 观测者代码")
    p_phot.add_argument("--name", default="TARGET-VAR", help="AAVSO 目标星名称")
    p_phot.add_argument("--csv", default=None, help="导出 CSV 路径")
    p_phot.add_argument("--aavso", default=None, help="导出 AAVSO Extended 路径")
    p_phot.add_argument("--plot", default=None, help="导出 PNG 光变曲线图路径")
    p_phot.set_defaults(func=_cmd_photometry)

    return parser


def _cmd_photometry(args: argparse.Namespace) -> int:
    if args.demo:
        from backend.api.v115_routes import run_demo_exoplanet_transit_endpoint
        res = run_demo_exoplanet_transit_endpoint(40)
    else:
        paths = _expand_inputs(args.files)
        if len(paths) < 2:
            print("错误: 差分测光至少需要 2 帧图像（或使用 --demo）", file=sys.stderr)
            return 1
        try:
            frames, headers = zip(*[_load_file(p) for p in paths])
            times_jd, band = observation_metadata(headers, args.times_jd, args.filter_band)
            txy = _parse_xy(args.target)
            cxys = [_parse_xy(c) for c in args.comps]
            if txy is None or any(xy is None for xy in cxys):
                raise ValueError("请提供目标和参考星坐标")
            order = sorted(range(len(frames)), key=times_jd.__getitem__)
            res = run_differential_photometry_sequence(
                [frames[i] for i in order], target_xy=txy, comp_xys=cxys,
                comp_mags=args.comp_mags, times_jd=[times_jd[i] for i in order],
                target_name=args.name, filter_band=band, obscode=args.obscode,
            )
        except (ValueError, OSError) as exc:
            print(f"测光失败: {exc}", file=sys.stderr)
            return 1
    if args.csv:
        Path(args.csv).write_text(res["csv"], encoding="utf-8")
    if args.aavso:
        Path(args.aavso).write_text(res["aavso"], encoding="utf-8")
    if args.plot:
        Path(args.plot).write_bytes(render_light_curve_png(res))
    print(
        f"差分测光完成 ({res['n_frames']} 帧, 参考星={res['n_comp_stars']}, "
        f"中位星等={res['mag_median']}, 变幅={res['mag_ptp']} mag"
        + (f", 真值RMS={res['rms_error_mag']} mag)" if 'rms_error_mag' in res else ")")
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        discover_and_register_plugins(force_reload=False)
    except Exception:
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
