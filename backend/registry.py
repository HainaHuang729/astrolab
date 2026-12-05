"""Declarative Standardized Process Registry for AstroLab v3.0.

Every processing algorithm registers its metadata, parameter schema, defaults,
and execution handler here so Web Auto-UI, Live Preview, Recipes, and Batch CLI
share a single source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from backend.engine.advanced import apply_defect_map, debanding_reduction, detect_linear_defects, orton_dream_glow
from backend.engine.background import abe, auto_background_samples, dbe, gradient_correction
from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.bxt_radial import bxt_radial_continuous_deconvolution
from backend.engine.dehaze import linear_physical_dehaze
from backend.engine.fft_filter import fft_notch_filter
from backend.engine.gpu_metal import gpu_bxt_lite_deconv, gpu_linear_dehaze
from backend.engine.lucky_imaging import registax_wavelet_sharpen
from backend.engine.palette_live import mix_dynamic_narrowband_doc
from backend.engine.color import (
    background_neutralization,
    channel_match,
    color_calibration,
    color_saturation,
    correct_magenta_stars,
    dark_structure_enhance,
    linear_fit,
    narrowband_normalization,
    scnr,
    selective_color_correction,
    spcc_calibrate,
    spfc_calibrate,
    widefield_defringe,
)
from backend.engine.denoise_sharpen import (
    acdnr_denoise,
    dynamic_psf_deconvolution,
    mlt_denoise,
    mmt_denoise,
    morphological_transform,
    multiscale_tgv_denoise,
    rl_deconvolution,
    round_edge_stars,
    spatially_variant_deconvolution,
    star_reduction,
    tgv_denoise,
    thin_faint_stars,
    unsharp_mask,
)
from backend.engine.geometry import (
    auto_crop_valid_rect,
    binarize_image,
    convolution_blur,
    geometry_transform,
    invert_image,
    rescale_image,
)
from backend.engine.painting import apply_clone_stamp
from backend.engine.pixelmath import evaluate_pixelmath
from backend.engine.preprocess import cosmetic_correction, debayer
from backend.engine.stf import apply_stf_params
from backend.engine.stretch import (
    arcsinh_stretch,
    curves_transform,
    exponential_transformation,
    ghs_stretch,
    hdrmt,
    histogram_transform,
    local_histogram_equalization,
    mas_stretch,
    masked_stretch,
)


@dataclass
class ParamSpec:
    name: str
    label: str
    type: str  # float | int | bool | select | json
    default: Any
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: list[dict[str, str]] | None = None

    def coerce(self, value: Any) -> Any:
        if value is None:
            return self.default
        if self.type == "int":
            return int(float(value))
        if self.type == "float":
            return float(value)
        if self.type == "bool":
            if isinstance(value, bool):
                return value
            return str(value).lower() in ("1", "true", "yes", "on")
        return value

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "type": self.type,
            "default": self.default,
            "min": self.min,
            "max": self.max,
            "step": self.step,
            "options": self.options,
        }


@dataclass
class ProcessSpec:
    id: str
    name: str
    category: str
    stage: str  # linear | nonlinear | utility
    tag: str
    tip: str
    params: list[ParamSpec]
    fn: Callable[[np.ndarray, dict[str, Any]], tuple[np.ndarray, dict[str, Any]]]
    tier: str = "pro"  # basic | pro
    custom_ui: bool = False
    disables_stf: bool = False
    aliases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "stage": self.stage,
            "tier": self.tier,
            "tag": self.tag,
            "tip": self.tip,
            "custom_ui": self.custom_ui,
            "disables_stf": self.disables_stf,
            "params": [p.to_dict() for p in self.params],
        }


def _wrap_simple(func: Callable[..., np.ndarray]) -> Callable[[np.ndarray, dict[str, Any]], tuple[np.ndarray, dict[str, Any]]]:
    def _runner(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
        return func(data, **p), {}

    return _runner


def _run_abe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    out, _ = abe(data, **p)
    return out, {}


def _run_bxt_lite(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return bxt_lite_deconvolution(data, **p)


def _run_linear_dehaze(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return linear_physical_dehaze(data, **p)


def _run_fft_notch(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return fft_notch_filter(data, **p)


def _run_auto_crop(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    out, meta = auto_crop_valid_rect(data, **p)
    meta["pixel_transform"] = [[1, 0, meta["x0"]], [0, 1, meta["y0"]], [0, 0, 1]]
    return out, meta


def _run_geometry(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    meta: dict[str, Any] = {}
    out = geometry_transform(
        data, crop_x=p["crop_x"], crop_y=p["crop_y"], crop_w=p["crop_w"], crop_h=p["crop_h"],
        rotate_deg=p["rotate_deg"], flip_h=p["flip_h"], flip_v=p["flip_v"], bin_factor=int(p["bin_factor"]), meta=meta,
    )
    return out, meta


def _run_dbe(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    samples = p.get("samples")
    if not isinstance(samples, list) or len(samples) < 3:
        samples = auto_background_samples(data)
    out, _ = dbe(
        data,
        samples=samples,
        sample_radius=int(p.get("sample_radius", 12)),
        smoothing=float(p.get("smoothing", 0.5)),
        method=str(p.get("method", "tps")),
        poly_degree=int(p.get("poly_degree", 2)),
        correction=str(p.get("correction", "subtract")),
    )
    return out, {}


def _run_gc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    out, _ = gradient_correction(data, **p)
    return out, {}


def _run_spcc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    if data.ndim == 2:
        return data.copy(), {"skipped": "单色图像跳过 SPCC"}
    return spcc_calibrate(data, **p)


def _run_spfc(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return spfc_calibrate(
        data,
        header=p.get("header"),
        white_ref=str(p.get("white_ref", "G2V")),
        sensor_profile=str(p.get("sensor_profile", "generic_osc")),
        bg_upper_limit=float(p.get("bg_upper_limit", 0.25)),
        target_flux_scale=float(p.get("target_flux_scale", 1.0)),
    )


def _run_scnr(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    if data.ndim == 2:
        return data.copy(), {"skipped": "单色图像跳过 SCNR"}
    return scnr(data, **p), {}


def _run_nbn(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    if data.ndim == 2:
        return data.copy(), {"skipped": "单色图像跳过 NBN"}
    return narrowband_normalization(data, **p), {}


def _run_mlt(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return mlt_denoise(data, layers_config=p.get("layers")), {}


def _run_dyn_deconv(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    return dynamic_psf_deconvolution(data, **p)


def _run_channel_match(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    if data.ndim == 2:
        return data.copy(), {"skipped": "单色图像跳过通道对齐"}
    return channel_match(data, **p)


def _run_clone_stamp(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    strokes = p.get("strokes") or []
    return apply_clone_stamp(data, strokes), {"strokes": len(strokes)}


def _run_pixelmath(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    out = evaluate_pixelmath(
        data,
        {},
        bool(p.get("use_single", True)),
        str(p.get("expr_rgb", "$T")),
        str(p.get("expr_r", "$T")),
        str(p.get("expr_g", "$T")),
        str(p.get("expr_b", "$T")),
    )
    return out, {}


def _run_stf_bake(data: np.ndarray, p: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    stf_params = p.get("stf_params") or {}
    if not stf_params:
        return data.copy(), {}
    return apply_stf_params(data, stf_params), {}


PROCESS_SPECS: list[ProcessSpec] = [
    # --- 1. Geometry & Calibration Prep ---
    ProcessSpec(
        id="geometry",
        name="几何裁剪 / 旋转 / Binning",
        category="几何与通道",
        stage="utility",
        tier="basic",
        tag="裁剪",
        tip="归一化裁剪黑边、旋转构图或整数倍 Binning 合并像素提升信噪比。",
        params=[
            ParamSpec("crop_x", "左边界 (X 比例)", "float", 0.0, 0.0, 0.9, 0.01),
            ParamSpec("crop_y", "上边界 (Y 比例)", "float", 0.0, 0.0, 0.9, 0.01),
            ParamSpec("crop_w", "宽度比例", "float", 1.0, 0.1, 1.0, 0.01),
            ParamSpec("crop_h", "高度比例", "float", 1.0, 0.1, 1.0, 0.01),
            ParamSpec("rotate_deg", "顺时针旋转角度 (°)", "float", 0.0, -180.0, 180.0, 1.0),
            ParamSpec("flip_h", "水平镜像", "bool", False),
            ParamSpec("flip_v", "垂直镜像", "bool", False),
            ParamSpec(
                "bin_factor",
                "软件 Binning (信噪比倍增)",
                "select",
                "1",
                options=[
                    {"value": "1", "label": "1x1 (原始分辨率)"},
                    {"value": "2", "label": "2x2 (SNR ×2)"},
                    {"value": "3", "label": "3x3 (SNR ×3)"},
                ],
            ),
        ],
        fn=_run_geometry,
    ),
    ProcessSpec(
        id="linear_fit",
        name="LinearFit 线性通道拟合",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="LF",
        tip="线性阶段将 RGB 三通道背景与亮星基准对齐到参考通道，常用于去强烈色偏。",
        params=[
            ParamSpec(
                "reference",
                "参考基准通道",
                "select",
                "auto_min",
                options=[
                    {"value": "auto_min", "label": "自动 (选背景最低通道)"},
                    {"value": "R", "label": "Red (R)"},
                    {"value": "G", "label": "Green (G)"},
                    {"value": "B", "label": "Blue (B)"},
                ],
            ),
            ParamSpec("reject_low", "低亮度剔除下限", "float", 0.0, 0.0, 0.2, 0.005),
            ParamSpec("reject_high", "高亮度剔除上限", "float", 0.92, 0.5, 1.0, 0.02),
        ],
        fn=_wrap_simple(linear_fit),
    ),
    ProcessSpec(
        id="gradient_correction",
        name="GC 多尺度去光害",
        category="背景与色彩 (线性)",
        stage="linear",
        tier="basic",
        tag="去光害",
        tip="无需手动选点，自动识别星点与星云结构并剥离城市光害梯度。",
        aliases=["gc"],
        custom_ui=True,
        params=[
            ParamSpec("scale", "梯度空间尺度", "float", 4.0, 1.0, 8.0, 0.5),
            ParamSpec("smoothness", "TPS 平滑度", "float", 0.6, 0.1, 2.5, 0.1),
            ParamSpec("structure_protection", "星云结构保护", "float", 0.8, 0.2, 1.4, 0.1),
            ParamSpec(
                "correction",
                "校正方式",
                "select",
                "subtract",
                options=[
                    {"value": "subtract", "label": "减去光害梯度"},
                    {"value": "divide", "label": "除以暗角梯度"},
                ],
            ),
            ParamSpec("protect_ground", "保护地景（仅提取天空背景）", "bool", False),
        ],
        fn=_run_gc,
    ),
    ProcessSpec(
        id="abe",
        name="ABE 自动背景提取",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="多项式",
        tip="用低阶二维多项式拟合大尺度天光梯度。",
        custom_ui=True,
        params=[
            ParamSpec("degree", "多项式阶数", "int", 2, 1, 4, 1),
            ParamSpec("box_radius", "采样半径", "int", 12, 4, 40, 2),
            ParamSpec("tolerance", "暗背景容差 (MAD σ)", "float", 1.5, 0.5, 4.0, 0.1),
            ParamSpec("correction", "校正方式", "select", "subtract"),
            ParamSpec("protect_ground", "保护地景（仅提取天空背景）", "bool", False),
        ],
        fn=_run_abe,
    ),
    ProcessSpec(
        id="dbe",
        name="DBE 交互背景提取",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="TPS",
        tip="在画布暗空区域点击放置采样点，避开星云与亮星后进行 TPS 曲面扣除。",
        custom_ui=True,
        params=[
            ParamSpec("sample_radius", "采样半径", "int", 12, 4, 40, 2),
            ParamSpec("smoothing", "TPS 平滑因子", "float", 0.5, 0.0, 3.0, 0.1),
            ParamSpec("method", "插值模型", "select", "tps"),
            ParamSpec("correction", "校正方式", "select", "subtract"),
        ],
        fn=_run_dbe,
    ),
    ProcessSpec(
        id="spcc",
        name="SPCC 光谱色彩校准",
        category="背景与色彩 (线性)",
        stage="linear",
        tier="basic",
        tag="色彩校准",
        tip="检测视场未饱和恒星孔径光度并中和天光，还原真实的星色与星云色彩。",
        custom_ui=True,
        params=[
            ParamSpec("white_ref", "白点光谱基准", "select", "G2V"),
            ParamSpec("sensor_profile", "传感器/滤镜曲线", "select", "generic_osc"),
            ParamSpec("bg_upper_limit", "背景亮度上限", "float", 0.25, 0.05, 0.6, 0.02),
        ],
        fn=_run_spcc,
    ),
    ProcessSpec(
        id="spfc",
        name="SPFC 光谱通量定标",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="通量定标",
        tip="基于 Gaia/SQLite 星表星等拟合各通道绝对光谱通量比例并写入 FITS SPFC 定标系数。",
        custom_ui=True,
        params=[
            ParamSpec("white_ref", "白点光谱基准", "select", "G2V"),
            ParamSpec("sensor_profile", "传感器/滤镜曲线", "select", "generic_osc"),
            ParamSpec("bg_upper_limit", "背景亮度上限", "float", 0.25, 0.05, 0.6, 0.02),
            ParamSpec("target_flux_scale", "目标通量倍率", "float", 1.0, 0.2, 3.0, 0.05),
        ],
        fn=_run_spfc,
    ),
    ProcessSpec(
        id="background_neutralization",
        name="背景中和",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="BN",
        tip="将 R/G/B 暗空背景中位数对齐为中性灰黑。",
        custom_ui=True,
        params=[ParamSpec("upper_limit", "背景亮度上限", "float", 0.25, 0.02, 0.8, 0.02)],
        fn=_wrap_simple(background_neutralization),
    ),
    ProcessSpec(
        id="color_calibration",
        name="传统色彩校准",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="CC",
        tip="自动背景中和并基于亮星白点参考进行通道增益平衡。",
        custom_ui=True,
        params=[
            ParamSpec("white_percentile", "白点分位数", "float", 99.2, 90.0, 99.8, 0.2),
            ParamSpec("upper_limit", "背景上限", "float", 0.25, 0.02, 0.8, 0.02),
        ],
        fn=_wrap_simple(color_calibration),
    ),
    ProcessSpec(
        id="nbn",
        name="NBN 窄带标准化",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="SHO/HOO",
        tip="自动均衡偏弱的 OIII/SII 与强 Ha 信号，支持 SHO/HOO/Foraxx 色板。",
        aliases=["narrowband_normalization"],
        custom_ui=True,
        params=[
            ParamSpec("palette", "色板", "select", "SHO"),
            ParamSpec("oiii_boost", "OIII 增益", "float", 1.4, 0.4, 3.0, 0.05),
            ParamSpec("sii_boost", "SII 增益", "float", 1.2, 0.4, 3.0, 0.05),
            ParamSpec("ha_boost", "Ha 增益", "float", 1.0, 0.4, 2.5, 0.05),
            ParamSpec("scnr_amount", "绿噪抑制", "float", 0.75, 0.0, 1.0, 0.05),
            ParamSpec("highlight_protect", "高光保护", "float", 0.6, 0.0, 1.0, 0.05),
            ParamSpec("lightness_mode", "亮度注入", "select", "off"),
        ],
        fn=_run_nbn,
    ),
    ProcessSpec(
        id="scnr",
        name="SCNR 去绿噪",
        category="背景与色彩 (线性)",
        stage="nonlinear",
        tier="basic",
        tag="去绿",
        tip="快速消除暗部或窄带合成中多余的绿色偏色噪点。",
        custom_ui=True,
        params=[
            ParamSpec("channel", "通道", "select", "G"),
            ParamSpec("method", "算法", "select", "average_neutral"),
            ParamSpec("amount", "强度", "float", 1.0, 0.0, 1.0, 0.05),
        ],
        fn=_run_scnr,
    ),
    ProcessSpec(
        id="color_saturation",
        name="色彩饱和度 (ColorSaturation)",
        category="背景与色彩 (线性)",
        stage="nonlinear",
        tier="basic",
        tag="饱和",
        tip="按色相区间精准提升红(Ha)/金(SII)/青(OIII)/蓝星点饱和度，并自动保护暗空不产生彩噪。",
        params=[
            ParamSpec("amount", "饱和度增益", "float", 0.35, -0.8, 1.5, 0.05),
            ParamSpec(
                "target_hue",
                "目标色相范围",
                "select",
                "all",
                options=[
                    {"value": "all", "label": "全色相均衡提升"},
                    {"value": "red_ha", "label": "红 / 品红 (Ha 发射星云)"},
                    {"value": "gold_sii", "label": "金 / 橙黄 (SHO SII)"},
                    {"value": "cyan_oiii", "label": "青 / 绿松石 (OIII)"},
                    {"value": "blue", "label": "深蓝 (反射星云/O型星)"},
                ],
            ),
            ParamSpec("bg_protect", "暗空噪声保护", "float", 0.25, 0.0, 1.0, 0.05),
        ],
        fn=_wrap_simple(color_saturation),
    ),
    ProcessSpec(
        id="selective_color",
        name="SelectiveColor 分色精调",
        category="背景与色彩 (线性)",
        stage="nonlinear",
        tier="basic",
        tag="分色",
        tip="PixInsight 1.9.x 同款按红/黄/绿/青/蓝/品红及亮暗调区单独调控 CMY 偏色、明度、饱和度与对比度。",
        params=[
            ParamSpec(
                "target",
                "目标色彩/影调范围",
                "select",
                "reds",
                options=[
                    {"value": "reds", "label": "红色系 (Reds / Ha)"},
                    {"value": "yellows", "label": "黄色系 (Yellows / SII)"},
                    {"value": "greens", "label": "绿色系 (Greens)"},
                    {"value": "cyans", "label": "青色系 (Cyans / OIII)"},
                    {"value": "blues", "label": "蓝色系 (Blues)"},
                    {"value": "magentas", "label": "品红系 (Magentas)"},
                    {"value": "highlights", "label": "高光 (Highlights)"},
                    {"value": "midtones", "label": "中间调 (Midtones)"},
                    {"value": "shadows", "label": "阴影 (Shadows)"},
                ],
            ),
            ParamSpec("cyan", "青色调制 (Cyan)", "float", 0.0, -1.0, 1.0, 0.05),
            ParamSpec("magenta", "品红调制 (Magenta)", "float", 0.0, -1.0, 1.0, 0.05),
            ParamSpec("yellow", "黄色调制 (Yellow)", "float", 0.0, -1.0, 1.0, 0.05),
            ParamSpec("luminance", "目标明度微调", "float", 0.0, -0.5, 0.5, 0.02),
            ParamSpec("saturation", "目标饱和度增益", "float", 0.0, -1.0, 1.0, 0.05),
            ParamSpec("contrast", "目标局部对比度", "float", 0.0, -0.5, 0.5, 0.02),
            ParamSpec("smoothness", "色相过渡羽化", "float", 0.35, 0.05, 1.0, 0.05),
            ParamSpec("protect_background", "暗空背景锁定保护", "bool", True),
        ],
        fn=_wrap_simple(selective_color_correction),
    ),
    # --- 2. Stretches & Dynamic Range ---
    ProcessSpec(
        id="mas",
        name="MAS 多尺度自适应拉伸",
        category="拉伸与动态范围",
        stage="nonlinear",
        tier="basic",
        tag="自适应",
        tip="一键式自适应多尺度拉伸，提亮暗弱星云同时保护高亮核心与星色。",
        custom_ui=True,
        disables_stf=True,
        params=[
            ParamSpec("target_bg", "目标背景", "float", 0.20, 0.08, 0.35, 0.01),
            ParamSpec("aggressiveness", "拉伸强度", "float", 0.65, 0.1, 1.0, 0.05),
            ParamSpec("highlight_protect", "高光保护", "float", 0.75, 0.0, 1.0, 0.05),
            ParamSpec("color_preserve", "星点保色", "float", 0.80, 0.0, 1.0, 0.05),
        ],
        fn=_wrap_simple(mas_stretch),
    ),
    ProcessSpec(
        id="masked_stretch",
        name="MaskedStretch 蒙版保护拉伸",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="防膨胀",
        tip="通过多轮迭代反亮度蒙版拉伸，显著抑制亮星膨胀同时均匀拉出暗弱背景星云。",
        disables_stf=True,
        params=[
            ParamSpec("target_bg", "目标背景亮度", "float", 0.14, 0.06, 0.32, 0.01),
            ParamSpec("iterations", "迭代轮数", "int", 12, 4, 30, 1),
            ParamSpec("clip_fraction", "极暗黑场裁切比例", "float", 0.0005, 0.0, 0.01, 0.0005),
        ],
        fn=_wrap_simple(masked_stretch),
    ),
    ProcessSpec(
        id="histogram",
        name="直方图变换 (MTF)",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="HT",
        tip="经典黑场/中间调/白场 MTF 永久拉伸。",
        custom_ui=True,
        disables_stf=True,
        params=[
            ParamSpec("shadows", "黑场", "float", 0.0, 0.0, 0.5, 0.002),
            ParamSpec("midtones", "中间调", "float", 0.25, 0.005, 0.995, 0.005),
            ParamSpec("highlights", "白场", "float", 1.0, 0.5, 1.0, 0.005),
            ParamSpec("channel", "通道", "select", "RGB"),
        ],
        fn=_wrap_simple(histogram_transform),
    ),
    ProcessSpec(
        id="curves",
        name="曲线变换 (Curves)",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="样条",
        tip="自由调整对比度 (RGB/K)、亮度 (L) 或饱和度 (S) 样条曲线。",
        custom_ui=True,
        params=[
            ParamSpec("points", "控制点", "json", [[0.0, 0.0], [0.25, 0.25], [0.75, 0.75], [1.0, 1.0]]),
            ParamSpec("channel", "通道", "select", "RGB"),
        ],
        fn=_wrap_simple(curves_transform),
    ),
    ProcessSpec(
        id="arcsinh",
        name="Arcsinh 保色拉伸",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="星色",
        tip="保留恒星与星云原始色彩比率的经典双曲正弦拉伸。",
        custom_ui=True,
        disables_stf=True,
        params=[
            ParamSpec("stretch_factor", "拉伸系数", "float", 25.0, 1.0, 200.0, 1.0),
            ParamSpec("black_point", "黑点裁切", "float", 0.0, 0.0, 0.2, 0.002),
            ParamSpec("human_luminance", "Rec.709 亮度加权", "bool", True),
        ],
        fn=_wrap_simple(arcsinh_stretch),
    ),
    ProcessSpec(
        id="ghs",
        name="广义双曲拉伸 (GHS)",
        category="拉伸与动态范围",
        stage="nonlinear",
        tier="basic",
        tag="双曲拉伸",
        tip="精细控制对称枢轴 SP 与暗部/高光保护区间。",
        custom_ui=True,
        disables_stf=True,
        params=[
            ParamSpec("D", "强度 D", "float", 2.5, 0.0, 10.0, 0.1),
            ParamSpec("b", "局部聚焦 b", "float", 1.2, -0.8, 8.0, 0.1),
            ParamSpec("SP", "对称点 SP", "float", 0.05, 0.0, 0.8, 0.005),
            ParamSpec("LP", "暗部保护 LP", "float", 0.0, 0.0, 0.5, 0.005),
            ParamSpec("HP", "高光保护 HP", "float", 1.0, 0.5, 1.0, 0.01),
        ],
        fn=_wrap_simple(ghs_stretch),
    ),
    ProcessSpec(
        id="hdrmt",
        name="HDR 多尺度压缩",
        category="拉伸与动态范围",
        stage="nonlinear",
        tier="basic",
        tag="防过曝",
        tip="压缩星系/星云明亮核心动态范围，凸显隐藏暗尘埃带。",
        custom_ui=True,
        params=[
            ParamSpec("n_layers", "小波层数", "int", 6, 3, 8, 1),
            ParamSpec("iterations", "迭代次数", "int", 1, 1, 4, 1),
            ParamSpec("amount", "强度", "float", 0.65, 0.1, 1.0, 0.05),
            ParamSpec("lightness_only", "仅亮度", "bool", True),
        ],
        fn=_wrap_simple(hdrmt),
    ),
    ProcessSpec(
        id="lhe",
        name="局部对比度增强",
        category="拉伸与动态范围",
        stage="nonlinear",
        tier="basic",
        tag="LHE",
        tip="局部直方图均衡化，增强星云丝状纹理对比度。",
        custom_ui=True,
        params=[
            ParamSpec("kernel_radius", "核半径", "int", 64, 16, 200, 8),
            ParamSpec("contrast_limit", "对比度限制", "float", 2.0, 1.1, 6.0, 0.1),
            ParamSpec("amount", "混合比例", "float", 0.45, 0.05, 1.0, 0.05),
        ],
        fn=_wrap_simple(local_histogram_equalization),
    ),
    # --- 3. Denoise, Sharpen & Star Tools ---
    ProcessSpec(
        id="mlt",
        name="MLT 多尺度小波降噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tier="basic",
        tag="小波降噪",
        tip="在 À trous 小波空间按尺度抑制背景噪点，避免涂抹星点细节。",
        custom_ui=True,
        params=[],
        fn=_run_mlt,
    ),
    ProcessSpec(
        id="mmt",
        name="MMT 多尺度中值降噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="无振铃",
        tip="使用多尺度中值滤波器分解细节并降噪，彻底避免亮星周围出现黑色振铃圈。",
        params=[
            ParamSpec("n_layers", "中值尺度层数", "int", 4, 2, 5, 1),
            ParamSpec("sigma_scale", "降噪阈值 (σ)", "float", 2.5, 0.5, 6.0, 0.2),
            ParamSpec("amount", "降噪强度", "float", 0.65, 0.05, 1.0, 0.05),
        ],
        fn=_wrap_simple(mmt_denoise),
    ),
    ProcessSpec(
        id="tgv_denoise",
        name="TGV 保边降噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="TV保边",
        tip="全变分保边平滑算法，显著消除色彩斑块噪点同时保持星云边缘锐利。",
        params=[
            ParamSpec("strength", "亮度降噪强度", "float", 0.035, 0.005, 0.15, 0.005),
            ParamSpec("chrominance_boost", "色度降噪倍率", "float", 1.6, 0.8, 3.5, 0.1),
            ParamSpec("max_iter", "优化迭代次数", "int", 40, 15, 80, 5),
        ],
        fn=_wrap_simple(tgv_denoise),
    ),
    ProcessSpec(
        id="multiscale_tgv",
        name="MultiscaleTGV 多尺度保边降噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="保边降噪",
        tip="多尺度小波域 TGV 正则化平滑 + Sobel 边缘锁定保护，大尺度平滑暗场且毫发毕现保留星核与细丝。",
        params=[
            ParamSpec("n_scales", "小波分解层数", "int", 4, 2, 6, 1),
            ParamSpec("strength", "基础 TV 降噪强度", "float", 0.045, 0.005, 0.20, 0.005),
            ParamSpec("scale_decay", "尺度衰减系数", "float", 0.65, 0.35, 0.95, 0.05),
            ParamSpec("edge_protection", "边缘与星核保护", "float", 0.70, 0.0, 0.98, 0.05),
            ParamSpec("chrominance_boost", "色度增强倍率", "float", 1.8, 0.5, 4.0, 0.1),
            ParamSpec("max_iter", "优化迭代次数", "int", 30, 10, 60, 5),
        ],
        fn=_wrap_simple(multiscale_tgv_denoise),
    ),
    ProcessSpec(
        id="dynamic_psf_deconv",
        name="DynamicPSF 自动反卷积",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="自动PSF",
        tip="自动采样视场恒星拟合当前实测 PSF (FWHM/2.355)，比手动猜半径更准确安全。",
        params=[
            ParamSpec("iterations", "RL 迭代次数", "int", 10, 2, 30, 1),
            ParamSpec("sigma_scale", "PSF 半径微调倍率", "float", 1.0, 0.6, 1.5, 0.05),
            ParamSpec("deringing", "防振铃抑制", "float", 0.015, 0.0, 0.08, 0.005),
            ParamSpec("luminance_only", "仅锐化亮度通道", "bool", True),
        ],
        fn=_run_dyn_deconv,
    ),
    ProcessSpec(
        id="deconvolution",
        name="Richardson-Lucy 反卷积",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="锐化",
        tip="手动指定高斯 PSF 半径执行 Richardson-Lucy 光学反卷积锐化。",
        custom_ui=True,
        params=[
            ParamSpec("psf_sigma", "PSF 半径", "float", 1.4, 0.5, 3.5, 0.1),
            ParamSpec("iterations", "迭代次数", "int", 10, 2, 30, 1),
            ParamSpec("deringing", "防振铃", "float", 0.01, 0.0, 0.08, 0.005),
            ParamSpec("luminance_only", "仅亮度", "bool", True),
        ],
        fn=_wrap_simple(rl_deconvolution),
    ),
    ProcessSpec(
        id="unsharp_mask",
        name="UnsharpMask 非锐化掩膜",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tag="USM",
        tip="带暗空噪声阈值保护的高斯 USM 锐化，适合非线性阶段提炼星云纹理。",
        params=[
            ParamSpec("sigma", "模糊半径 (px)", "float", 2.0, 0.5, 8.0, 0.2),
            ParamSpec("amount", "锐化强度", "float", 0.5, 0.05, 2.0, 0.05),
            ParamSpec("threshold", "噪声保护阈值", "float", 0.015, 0.0, 0.15, 0.005),
            ParamSpec("luminance_only", "仅锐化亮度通道", "bool", True),
        ],
        fn=_wrap_simple(unsharp_mask),
    ),
    ProcessSpec(
        id="star_reduction",
        name="星点缩星",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tier="basic",
        tag="缩星",
        tip="用形态学星点蒙版收敛过大的星点直径，让星云主体更突出。",
        custom_ui=True,
        params=[
            ParamSpec("strength", "缩星强度", "float", 0.45, 0.05, 1.0, 0.05),
            ParamSpec("radius", "腐蚀半径", "int", 2, 1, 5, 1),
            ParamSpec("threshold_sigma", "星点阈值", "float", 4.0, 2.0, 8.0, 0.5),
        ],
        fn=_wrap_simple(star_reduction),
    ),
    # --- 4. Internal / CLI utilities ---
    ProcessSpec(
        id="cosmetic_correction",
        name="坏点/热噪修复",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="Cosm",
        tip="剔除单帧中的孤立热噪与冷噪像素。",
        custom_ui=False,
        params=[
            ParamSpec("hot_sigma", "热噪 σ", "float", 5.0, 2.0, 12.0, 0.5),
            ParamSpec("cold_sigma", "冷噪 σ", "float", 5.0, 2.0, 12.0, 0.5),
        ],
        fn=_wrap_simple(cosmetic_correction),
    ),
    ProcessSpec(
        id="debayer",
        name="Bayer 解拜耳",
        category="几何与通道",
        stage="linear",
        tag="CFA",
        tip="将单色 Bayer 原始帧转换为 RGB 彩色图像。",
        custom_ui=False,
        params=[ParamSpec("pattern", "Bayer 排列", "select", "RGGB", options=[
            {"value": "RGGB", "label": "RGGB"},
            {"value": "BGGR", "label": "BGGR"},
            {"value": "GRBG", "label": "GRBG"},
            {"value": "GBRG", "label": "GBRG"},
        ])],
        fn=_wrap_simple(debayer),
    ),
    ProcessSpec(
        id="channel_match",
        name="ChannelMatch 通道对齐",
        category="背景与色彩 (线性)",
        stage="linear",
        tag="色散对齐",
        tip="亚像素对齐 R/B 通道至 G 通道，消除大气色散或折射镜红蓝边缘错位。",
        params=[
            ParamSpec("auto_align", "自动相位相关亚像素对齐", "bool", True),
            ParamSpec("r_dx", "R 水平微调 (px)", "float", 0.0, -8.0, 8.0, 0.1),
            ParamSpec("r_dy", "R 垂直微调 (px)", "float", 0.0, -8.0, 8.0, 0.1),
            ParamSpec("b_dx", "B 水平微调 (px)", "float", 0.0, -8.0, 8.0, 0.1),
            ParamSpec("b_dy", "B 垂直微调 (px)", "float", 0.0, -8.0, 8.0, 0.1),
        ],
        fn=_run_channel_match,
    ),
    ProcessSpec(
        id="correct_magenta_stars",
        name="品红星点校正",
        category="背景与色彩 (线性)",
        stage="nonlinear",
        tag="去品红",
        tip="利用反相 SCNR 快速去除窄带 SHO 或彩色合成星点周边的品红色光晕。",
        params=[
            ParamSpec("amount", "去除强度", "float", 0.75, 0.0, 1.0, 0.05),
        ],
        fn=_wrap_simple(correct_magenta_stars),
    ),
    ProcessSpec(
        id="dark_structure_enhance",
        name="DarkStructureEnhance 暗尘埃增强",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="DSE",
        tip="在不压暗亮星与高亮核心的前提下，增强发射星云中的暗星云与尘埃带立体反差。",
        params=[
            ParamSpec("n_layers", "结构尺度层数", "int", 6, 3, 8, 1),
            ParamSpec("amount", "暗部微反差强度", "float", 0.35, 0.0, 1.0, 0.05),
        ],
        fn=_wrap_simple(dark_structure_enhance),
    ),
    ProcessSpec(
        id="morphological_transform",
        name="MorphologicalTransformation 形态学",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tag="形态学",
        tip="通过腐蚀/膨胀/开闭或中值圆核微调星点尺寸与去除微小孤立噪点。",
        params=[
            ParamSpec(
                "operator",
                "形态学算子",
                "select",
                "erosion",
                options=[
                    {"value": "erosion", "label": "Erosion 腐蚀 (收敛星点)"},
                    {"value": "dilation", "label": "Dilation 膨胀"},
                    {"value": "opening", "label": "Opening 开运算"},
                    {"value": "closing", "label": "Closing 闭运算"},
                    {"value": "median", "label": "Median 中值核"},
                ],
            ),
            ParamSpec("radius", "核半径 (px)", "int", 2, 1, 6, 1),
            ParamSpec("amount", "混合强度", "float", 0.5, 0.0, 1.0, 0.05),
            ParamSpec("iterations", "迭代次数", "int", 1, 1, 5, 1),
        ],
        fn=_wrap_simple(morphological_transform),
    ),
    ProcessSpec(
        id="acdnr",
        name="ACDNR 自适应降噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="ACDNR",
        tip="亮度与色度分离的保边自适应降噪，内置亮度倒数保护遮罩防止涂抹星云细节。",
        params=[
            ParamSpec("lum_sigma", "亮度空间尺度 σ", "float", 1.5, 0.3, 6.0, 0.1),
            ParamSpec("lum_amount", "亮度降噪强度", "float", 0.5, 0.0, 1.0, 0.05),
            ParamSpec("chrom_sigma", "色度平滑尺度 σ", "float", 2.5, 0.5, 8.0, 0.2),
            ParamSpec("chrom_amount", "色度降噪强度", "float", 0.7, 0.0, 1.0, 0.05),
            ParamSpec("lightness_mask", "启用暗空保护遮罩", "bool", True),
        ],
        fn=_wrap_simple(acdnr_denoise),
    ),
    ProcessSpec(
        id="spatially_variant_deconv",
        name="3×3 Moffat 空间变化反卷积",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="空间反卷积",
        tip="基于 2D 椭圆 Moffat(β) 模型分 3×3 子域实测 PSF，针对视场中心与边角不同像差独立执行 RL 反卷积。",
        params=[
            ParamSpec("grid_n", "分块网格密度", "int", 3, 2, 4, 1),
            ParamSpec("iterations", "RL 迭代次数", "int", 8, 2, 24, 1),
            ParamSpec("deringing", "防振铃抑制", "float", 0.015, 0.0, 0.08, 0.005),
            ParamSpec("sigma_scale", "PSF 强度系数", "float", 1.0, 0.5, 1.8, 0.05),
            ParamSpec("luminance_only", "仅锐化亮度通道", "bool", True),
        ],
        fn=lambda d, p: spatially_variant_deconvolution(d, **p),
    ),
    ProcessSpec(
        id="debanding",
        name="Canon/CMOS 条纹去噪",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="条纹去噪",
        tip="消除单反与 CMOS 传感器行/列方向固定条纹底噪 (Band Noise)，保留星云梯度与星点高光。",
        params=[
            ParamSpec("amount", "去条纹强度", "float", 0.8, 0.0, 1.0, 0.05),
            ParamSpec(
                "direction",
                "条纹方向",
                "select",
                "horizontal",
                options=[
                    {"value": "horizontal", "label": "水平行条纹 (Horizontal)"},
                    {"value": "vertical", "label": "垂直列条纹 (Vertical)"},
                    {"value": "both", "label": "双向全消除 (Both)"},
                ],
            ),
            ParamSpec("sigma_protect", "背景采样阈值 (σ)", "float", 1.5, 0.5, 5.0, 0.2),
            ParamSpec("protect_highlights", "保护亮星高亮核心", "bool", True),
        ],
        fn=lambda d, p: debanding_reduction(d, **p),
        aliases=["canon_banding"],
    ),
    ProcessSpec(
        id="linear_defect",
        name="LinearDefect 坏列/坏行修复",
        category="降噪、星云分离与锐化",
        stage="linear",
        tag="坏列修复",
        tip="基于横向/纵向中值剖面 MAD 自动定位异常坏列或热像素条纹列，并邻域线性插值修复。",
        params=[
            ParamSpec("sigma_threshold", "检测敏感度 (σ)", "float", 4.0, 1.5, 12.0, 0.5),
            ParamSpec(
                "orientation",
                "检测方向",
                "select",
                "both",
                options=[
                    {"value": "both", "label": "双向列与行 (Both)"},
                    {"value": "columns", "label": "仅传感器坏列"},
                    {"value": "rows", "label": "仅传感器坏行"},
                ],
            ),
        ],
        fn=lambda d, p: (
            (lambda info: (apply_defect_map(d, info["defect_cols"], info["defect_rows"]), info))(
                detect_linear_defects(
                    d,
                    sigma_threshold=p["sigma_threshold"],
                    orientation=p["orientation"],
                )
            )
        ),
    ),
    ProcessSpec(
        id="exp_transform",
        name="ExponentialTransform 暗晕提亮",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="暗晕增强",
        disables_stf=True,
        tip="PixInsight 指数增强 (PIP/SMI)，温和拉出极暗分子云与星系外晕同时防止核心过曝。",
        params=[
            ParamSpec(
                "mode",
                "指数模型",
                "select",
                "smi",
                options=[
                    {"value": "smi", "label": "SMI (滤色遮罩插值 · 更护高光)"},
                    {"value": "pip", "label": "PIP (反幂次提亮)"},
                ],
            ),
            ParamSpec("order", "阶数 (Order)", "float", 1.5, 0.5, 4.0, 0.1),
            ParamSpec("lightness_mask", "亮度遮罩高光保护", "bool", True),
        ],
        fn=lambda d, p: (exponential_transformation(d, **p), {}),
    ),
    ProcessSpec(
        id="invert",
        name="Invert 图像反相",
        category="几何与通道",
        stage="utility",
        tag="图像反相",
        tip="32-bit 浮点反相 (1 - x)，常用于负片检视暗弱 IFN 分子云或星系外流。",
        params=[],
        fn=lambda d, p: (invert_image(d), {}),
    ),
    ProcessSpec(
        id="fft_notch",
        name="FFT 频域周期条纹消除",
        category="预处理与坏点",
        stage="linear",
        tier="pro",
        tag="频域滤波",
        tip="基于 2D rfft2 对数功率谱自动检测周期性异常频峰（交流电水波纹/CMOS 规则干扰/条纹），执行共轭对称高斯陷波消除。",
        aliases=["fft", "notch", "periodic_noise"],
        params=[
            ParamSpec("auto_detect", "自动检测周期频峰", "bool", True),
            ParamSpec("threshold_sigma", "频峰检出阈值 (σ)", "float", 5.5, 2.5, 12.0, 0.5),
            ParamSpec("notch_radius", "陷波高斯半径 (px)", "float", 4.0, 1.5, 16.0, 0.5),
            ParamSpec("dc_protect_radius", "低频直流保护半径", "int", 12, 4, 48, 2),
            ParamSpec("strength", "抑制强度", "float", 1.0, 0.1, 1.0, 0.05),
        ],
        fn=_run_fft_notch,
    ),
    ProcessSpec(
        id="bxt_lite",
        name="BXT-Lite 物理像差修复反卷积",
        category="降噪、星云分离与锐化",
        stage="linear",
        tier="basic",
        tag="像差修复",
        tip="基于视场分区真实 2D 经验非对称 PSF 自动修复边角彗差/像散/导星拉线，并解耦独立锐化星点(压晕)与星云细丝(防黑环)。",
        params=[
            ParamSpec("correct_only", "仅修复像差与拉线 (Correct Only)", "bool", False),
            ParamSpec("sharpen_stars", "星点收紧锐化", "float", 0.45, 0.0, 1.0, 0.05),
            ParamSpec("adjust_halos", "星芒光晕抑制", "float", 0.25, -0.5, 1.0, 0.05),
            ParamSpec("sharpen_nonstellar", "星云/星系非恒星细节锐化", "float", 0.40, 0.0, 1.0, 0.05),
            ParamSpec("grid_n", "视场经验 PSF 分区网格", "int", 3, 1, 4, 1),
            ParamSpec("iterations", "正则化 RL 迭代", "int", 12, 4, 24, 2),
            ParamSpec("align_channels", "先对齐 RGB 大气/边缘色散", "bool", True),
        ],
        fn=_run_bxt_lite,
    ),
    ProcessSpec(
        id="bxt_radial",
        name="BXT-Lite 连续极坐标 Zernike 复原",
        category="降噪、星云分离与锐化",
        stage="linear",
        tier="pro",
        tag="连续像差场",
        tip="v10.5 连续极坐标 Zernike 二阶矩 PSF 多项式 + Nadaraya-Watson 质心锁定 + L0/Huber 防黑环稀疏反卷积，消除分块接缝与严重边角彗差。",
        params=[
            ParamSpec("correct_only", "仅修复边角彗差 (Correct Only)", "bool", False),
            ParamSpec("sharpen_stars", "星点各向同性收紧", "float", 0.50, 0.0, 1.0, 0.05),
            ParamSpec("adjust_halos", "星芒光晕抑制", "float", 0.25, -0.5, 1.0, 0.05),
            ParamSpec("sharpen_nonstellar", "星云非恒星细节锐化", "float", 0.40, 0.0, 1.0, 0.05),
            ParamSpec("l0_sparsity", "L0/Huber 稀疏防黑环强度", "float", 0.010, 0.0, 0.05, 0.002),
            ParamSpec("radial_nodes", "连续径向环模态阶数", "int", 4, 3, 5, 1),
            ParamSpec("iterations", "抛光迭代次数", "int", 12, 4, 24, 2),
            ParamSpec("align_channels", "先对齐 RGB 大气色散", "bool", True),
        ],
        fn=lambda d, p: bxt_radial_continuous_deconvolution(d, **p),
    ),
    ProcessSpec(
        id="linear_dehaze",
        name="LinearDehaze 线性物理去雾",
        category="背景与色彩校准",
        stage="linear",
        tier="basic",
        tag="物理去雾",
        tip="在线性光学空间执行暗通道先验(DCP) + 快速导向滤波大气散射反演，联合曝光恢复、暗角补偿与抗光晕局部微反差，适合大雾/远景/RAW 底片信息提取。",
        aliases=["dehaze", "atmospheric_dehaze"],
        params=[
            ParamSpec("strength", "物理去雾强度", "float", 0.82, 0.0, 0.96, 0.02),
            ParamSpec("min_transmission", "最小透射率下限", "float", 0.15, 0.05, 0.50, 0.01),
            ParamSpec("auto_exposure", "自动曝光回正", "bool", True),
            ParamSpec("exposure_ev", "手动曝光微调 (EV)", "float", 0.0, -2.0, 4.0, 0.1),
            ParamSpec("vignette_strength", "边缘暗角补偿", "float", 0.35, 0.0, 1.0, 0.05),
            ParamSpec("shadow_lift", "线性暗部提亮", "float", 0.28, 0.0, 1.0, 0.05),
            ParamSpec("detail_boost", "亮度局部微反差", "float", 0.30, 0.0, 1.0, 0.05),
            ParamSpec("halo_suppress", "亮目标抗光晕保护", "float", 0.80, 0.0, 1.0, 0.05),
            ParamSpec("preserve_sky_tone", "天空与高光色调保护", "bool", True),
            ParamSpec("auto_wb", "自动白平衡校正 (RAW 绿偏)", "bool", False),
        ],
        fn=_run_linear_dehaze,
    ),
    ProcessSpec(
        id="auto_crop",
        name="AutoCrop 自动有效区裁边",
        category="几何与通道",
        stage="utility",
        tier="basic",
        tag="自动裁边",
        tip="自动求解多夜旋转叠加/马赛克后的最大无黑边内接有效矩形，一键裁净斜边黑三角。",
        params=[
            ParamSpec("threshold", "有效像素检测阈值", "float", 0.0002, 0.0, 0.05, 0.0005),
            ParamSpec("margin_px", "内缩安全边距 (px)", "int", 2, 0, 16, 1),
        ],
        fn=_run_auto_crop,
    ),
    ProcessSpec(
        id="rescale",
        name="Rescale 动态范围归一化",
        category="拉伸与动态范围",
        stage="utility",
        tag="归一化",
        tip="将像素区间线性拉伸映射至 [0.0, 1.0]，消除余量浪费或低对比度蒙版。",
        params=[
            ParamSpec("low_pct", "低端百分位 (%)", "float", 0.0, 0.0, 25.0, 0.5),
            ParamSpec("high_pct", "高端百分位 (%)", "float", 100.0, 75.0, 100.0, 0.5),
        ],
        fn=lambda d, p: (rescale_image(d, **p), {}),
    ),
    ProcessSpec(
        id="convolution",
        name="Convolution 椭圆高斯卷积",
        category="降噪、星云分离与锐化",
        stage="utility",
        tag="高斯卷积",
        tip="支持倾角与形状因子的广义二维高斯平滑核，常用于蒙版羽化与底噪模糊。",
        params=[
            ParamSpec("sigma_x", "水平标准差 σx", "float", 2.0, 0.3, 15.0, 0.2),
            ParamSpec("sigma_y", "垂直标准差 σy", "float", 2.0, 0.3, 15.0, 0.2),
            ParamSpec("angle_deg", "核旋转角 (°)", "float", 0.0, -90.0, 90.0, 5.0),
            ParamSpec("shape", "形状指数", "float", 2.0, 0.5, 6.0, 0.2),
        ],
        fn=lambda d, p: (convolution_blur(d, **p), {}),
    ),
    ProcessSpec(
        id="binarize",
        name="Binarize 二值化阈值",
        category="几何与通道",
        stage="utility",
        tag="二值化",
        tip="按设定线性阈值将图像或蒙版硬切分为 0.0 / 1.0。",
        params=[
            ParamSpec("threshold", "二值化阈值", "float", 0.5, 0.01, 0.99, 0.02),
        ],
        fn=lambda d, p: (binarize_image(d, **p), {}),
    ),
    ProcessSpec(
        id="clone_stamp",
        name="CloneStamp 32-bit 仿制图章",
        category="几何与通道",
        stage="utility",
        tag="修补",
        tip="32-bit 线性空间仿制图章交互修补。",
        custom_ui=True,
        params=[],
        fn=_run_clone_stamp,
    ),
    ProcessSpec(
        id="pixelmath",
        name="PixelMath 像素数学",
        category="几何与通道",
        stage="utility",
        tag="AST",
        tip="安全像素表达式计算。",
        custom_ui=True,
        params=[],
        fn=_run_pixelmath,
    ),
    ProcessSpec(
        id="dynamic_palette",
        name="Dynamic SHO / Foraxx 动态窄带混色",
        category="背景与色彩校准",
        stage="nonlinear",
        tier="basic",
        tag="动态色板",
        tip="实时连续调节 SII / Ha / OIII 通道权重与 Foraxx 非线性幂次，支持高光软压缩与 SCNR 去绿。",
        aliases=["foraxx_live"],
        params=[
            ParamSpec(
                "mode",
                "动态调色板模型",
                "select",
                "foraxx",
                options=[
                    {"value": "foraxx", "label": "Dynamic Foraxx (自适应金青红)"},
                    {"value": "sho", "label": "SHO (经典哈勃色板)"},
                    {"value": "hoo", "label": "HOO (双窄带红青)"},
                    {"value": "hso", "label": "HSO (氢硫氧)"},
                ],
            ),
            ParamSpec("sii_weight", "SII (或 R) 增益", "float", 1.15, 0.2, 2.5, 0.05),
            ParamSpec("ha_weight", "Ha (或 G) 增益", "float", 1.00, 0.2, 2.5, 0.05),
            ParamSpec("oiii_weight", "OIII (或 B) 增益", "float", 1.25, 0.2, 2.5, 0.05),
            ParamSpec("foraxx_power", "Foraxx 非线性动态指数", "float", 1.00, 0.3, 2.5, 0.05),
            ParamSpec("scnr_green", "SCNR 绿偏抑制", "float", 0.35, 0.0, 1.0, 0.05),
            ParamSpec("highlight_compress", "亮核防过曝软压缩", "float", 0.25, 0.0, 0.9, 0.05),
        ],
        fn=lambda d, p: mix_dynamic_narrowband_doc(d, **p),
    ),
    ProcessSpec(
        id="planetary_wavelet",
        name="RegiStax 行星四层小波锐化",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tier="basic",
        tag="行星小波",
        tip="4 尺度二进高斯小波细节增益 + 首层噪声门限抑制 + RGB 大气色散自动亚像素微调，专为木星/土星/月面设计。",
        aliases=["registax_wavelet"],
        params=[
            ParamSpec("g1", "第 1 层微细节增益 (0.9px)", "float", 1.85, 0.8, 3.5, 0.05),
            ParamSpec("g2", "第 2 层细纹理增益 (1.8px)", "float", 1.45, 0.8, 3.0, 0.05),
            ParamSpec("g3", "第 3 层中尺度云带 (3.6px)", "float", 1.18, 0.8, 2.5, 0.05),
            ParamSpec("g4", "第 4 层大尺度反差 (7.2px)", "float", 1.02, 0.8, 2.0, 0.05),
            ParamSpec("denoise_sigma", "首层高频抑噪门限 (σ)", "float", 0.65, 0.0, 2.5, 0.05),
            ParamSpec("rgb_align", "自动对齐 RGB 大气色散", "bool", True),
        ],
        fn=lambda d, p: registax_wavelet_sharpen(
            d,
            gains=(p["g1"], p["g2"], p["g3"], p["g4"]),
            denoise_sigma=p["denoise_sigma"],
            rgb_align=p["rgb_align"],
        ),
    ),
    ProcessSpec(
        id="gpu_dehaze_fast",
        name="LinearDehaze (Apple Silicon 极速金字塔)",
        category="背景与色彩校准",
        stage="linear",
        tier="pro",
        tag="GPU去雾",
        tip="Apple Silicon Metal / 分条 NEON SIMD 多尺度快速导向滤波物理去雾，42MP 大画幅秒级完成且亮星零光晕。",
        params=[
            ParamSpec("strength", "物理去雾强度", "float", 0.85, 0.1, 0.96, 0.02),
            ParamSpec("t_min", "最小透射率保护", "float", 0.20, 0.08, 0.50, 0.01),
            ParamSpec("subsample", "金字塔加速倍率", "int", 4, 1, 8, 1),
        ],
        fn=lambda d, p: gpu_linear_dehaze(d, **p),
    ),
    ProcessSpec(
        id="gpu_bxt_fast",
        name="BXT-Lite (Apple Silicon 极速反卷积)",
        category="降噪、星云分离与锐化",
        stage="linear",
        tier="pro",
        tag="GPU反卷积",
        tip="Apple Silicon Metal FFT / 分离核 SIMD 阻尼 Richardson-Lucy 光学反卷积，4K 图像亚秒级完成。",
        params=[
            ParamSpec("psf_sigma", "光学 PSF 半径 (px)", "float", 1.8, 0.6, 4.0, 0.1),
            ParamSpec("iterations", "阻尼迭代次数", "int", 6, 2, 20, 1),
            ParamSpec("damping", "防黑环阻尼系数", "float", 0.08, 0.0, 0.30, 0.01),
            ParamSpec("luminance_only", "仅锐化亮度通道", "bool", True),
        ],
        fn=lambda d, p: gpu_bxt_lite_deconv(d, **p),
    ),
    ProcessSpec(
        id="widefield_defringe",
        name="广角去紫/蓝边 (Defringe)",
        category="背景与色彩 (线性)",
        stage="nonlinear",
        tier="basic",
        tag="去紫蓝",
        tip="抑制大光圈广角镜头星周的蓝紫/品红轴向色差与高饱和艳蓝球差晕，同时自动保护真实 Hα 红区与凉蓝夜空。",
        custom_ui=False,
        params=[
            ParamSpec("purple_strength", "去紫/品红边强度", "float", 0.85, 0.0, 1.0, 0.05),
            ParamSpec("blue_compress", "艳蓝球差晕压缩", "float", 0.70, 0.0, 1.0, 0.05),
            ParamSpec("protect_ha", "自动保护 Hα 红区", "bool", True),
            ParamSpec("stars_only_mode", "纯星点图层模式", "bool", False),
        ],
        fn=_wrap_simple(widefield_defringe),
    ),
    ProcessSpec(
        id="round_edge_stars",
        name="边角星点圆化 (EdgeRound)",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tier="basic",
        tag="圆星",
        tip="自动识别四边与四角彗差/像散拖尾，在星点质心重建对称圆形点源星像，不损伤中心星场。",
        custom_ui=False,
        params=[
            ParamSpec("strength", "圆化替换强度", "float", 0.85, 0.0, 1.0, 0.05),
            ParamSpec("inner_radius", "边缘起始半径", "float", 0.52, 0.2, 0.85, 0.02),
            ParamSpec("core_sigma", "点源核半径 (px)", "float", 1.2, 0.6, 3.0, 0.1),
            ParamSpec("peak_threshold", "星峰检测门限", "float", 0.04, 0.01, 0.20, 0.01),
            ParamSpec("chromatic_clamp", "边缘色差钳制", "float", 0.85, 0.0, 1.0, 0.05),
            ParamSpec("corner_attenuate", "最外角渐暗收敛", "float", 0.15, 0.0, 0.50, 0.02),
        ],
        fn=_wrap_simple(round_edge_stars),
    ),
    ProcessSpec(
        id="thin_faint_stars",
        name="按星等减星 (StarThin)",
        category="降噪、星云分离与锐化",
        stage="nonlinear",
        tier="basic",
        tag="减碎星",
        tip="按局部星等峰值选择性压薄暗弱背景碎星，保留明亮主星与星座骨架，让银河星云更干净通透。",
        custom_ui=False,
        params=[
            ParamSpec("amount", "暗星压薄强度", "float", 0.65, 0.0, 1.0, 0.05),
            ParamSpec("magnitude_pivot", "亮暗星分界亮度", "float", 0.18, 0.05, 0.50, 0.01),
            ParamSpec("star_sensitivity", "星点分离灵敏度 (σ)", "float", 2.8, 1.5, 6.0, 0.1),
            ParamSpec("halo_radius", "星点抽取半径 (px)", "int", 3, 1, 6, 1),
        ],
        fn=_wrap_simple(thin_faint_stars),
    ),
    ProcessSpec(
        id="orton_dream_glow",
        name="Orton 梦幻柔光",
        category="拉伸与动态范围",
        stage="nonlinear",
        tier="basic",
        tag="柔光",
        tip="双尺度 Screen 柔雾氛围叠加去色亮星 Pro-Mist 光晕，提升银河星野的通透朦胧感。",
        custom_ui=False,
        params=[
            ParamSpec("amount", "Orton 柔光强度", "float", 0.25, 0.0, 0.80, 0.02),
            ParamSpec("radius_mid", "中尺度柔光半径", "float", 12.0, 3.0, 40.0, 1.0),
            ParamSpec("radius_wide", "宽尺度氛围半径", "float", 32.0, 10.0, 96.0, 2.0),
            ParamSpec("lum_threshold", "柔光起始亮度阈值", "float", 0.08, 0.0, 0.40, 0.02),
            ParamSpec("star_bloom", "亮星 Pro-Mist 溢光", "float", 0.18, 0.0, 0.60, 0.02),
            ParamSpec("bloom_desaturate", "溢光去色度 (防蓝晕)", "float", 0.65, 0.0, 1.0, 0.05),
        ],
        fn=_wrap_simple(orton_dream_glow),
    ),
    ProcessSpec(
        id="stf_bake",
        name="固化 STF 拉伸",
        category="拉伸与动态范围",
        stage="nonlinear",
        tag="STF",
        tip="将自动屏幕传输函数永久应用到像素矩阵。",
        custom_ui=True,
        params=[],
        fn=_run_stf_bake,
    ),
]

PROCESS_REGISTRY: dict[str, ProcessSpec] = {}
for _spec in PROCESS_SPECS:
    PROCESS_REGISTRY[_spec.id] = _spec
    for _alias in _spec.aliases:
        PROCESS_REGISTRY[_alias] = _spec


def _auto_sync_user_plugins() -> None:
    try:
        from backend.engine.plugin_sandbox import discover_and_register_plugins
        discover_and_register_plugins(force_reload=False)
    except Exception:
        pass


def get_process(op_id: str) -> ProcessSpec:
    key = op_id.lower().strip()
    if key not in PROCESS_REGISTRY:
        _auto_sync_user_plugins()
    if key not in PROCESS_REGISTRY:
        raise ValueError(f"未知的处理操作: {op_id}")
    return PROCESS_REGISTRY[key]


def list_catalog() -> list[dict[str, Any]]:
    """Return deduplicated list of registered ProcessSpecs (including hot-reloaded ~/.astrolab/plugins)."""
    _auto_sync_user_plugins()
    return [spec.to_dict() for spec in PROCESS_SPECS]


def run_registered_process(
    op_id: str,
    data: np.ndarray,
    raw_params: dict[str, Any] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Validate/coerce parameters against ProcessSpec and execute."""
    spec = get_process(op_id)
    incoming = dict(raw_params or {})
    clean_params: dict[str, Any] = {}
    if spec.params:
        for pspec in spec.params:
            if pspec.name in incoming:
                clean_params[pspec.name] = pspec.coerce(incoming[pspec.name])
            else:
                clean_params[pspec.name] = pspec.default
        # Preserve special extra args like dbe samples or roi if passed
        for extra_k in ("samples", "roi", "bg_roi"):
            if extra_k in incoming and extra_k not in clean_params:
                clean_params[extra_k] = incoming[extra_k]
    else:
        clean_params = incoming

    return spec.fn(data, clean_params)
