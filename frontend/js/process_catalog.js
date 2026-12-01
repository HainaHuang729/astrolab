/** Stage-ordered AstroLab process taxonomy with SpektraLab-style Develop / Edit / Pro workspace curation. */

export const DEVELOP_STEPS = [
  {
    id: "crop",
    num: 1,
    label: "裁边",
    tools: [
      { id: "auto_crop", label: "自动裁边" },
      { id: "geometry", label: "手动裁剪/旋转" },
    ],
    matchOps: ["auto_crop", "geometry"],
    matchLabels: ["AutoCrop", "裁剪"],
  },
  {
    id: "bg",
    num: 2,
    label: "去光害",
    tools: [
      { id: "gc", label: "GC 自动去光害" },
      { id: "linear_dehaze", label: "物理去雾 Dehaze" },
      { id: "local_mask", label: "分区遮罩" },
    ],
    matchOps: ["gradient_correction", "gc", "abe", "dbe", "mgc", "linear_dehaze", "dehaze"],
    matchLabels: ["去光害", "背景提取", "GC", "MGC", "ABE", "DBE", "去雾", "Dehaze"],
  },
  {
    id: "color",
    num: 3,
    label: "校色",
    tools: [
      { id: "spcc", label: "SPCC 光谱校色" },
      { id: "scnr", label: "SCNR 去绿" },
    ],
    matchOps: ["spcc", "scnr", "color_calibration", "background_neutralization", "spfc"],
    matchLabels: ["SPCC", "SCNR", "色彩校准", "背景中和", "SPFC"],
  },
  {
    id: "restore",
    num: 4,
    label: "复原降噪",
    tools: [
      { id: "bxt_lite", label: "BXT 像差复原" },
      { id: "mlt", label: "MLT 小波降噪" },
    ],
    matchOps: ["bxt_lite", "bxt_radial", "mlt", "mmt", "tgv_denoise", "multiscale_tgv", "dynamic_psf_deconv"],
    matchLabels: ["BXT", "MLT", "MMT", "TGV", "反卷积", "降噪"],
  },
];

export const EDIT_STEPS = [
  {
    id: "stretch",
    num: 1,
    label: "拉伸",
    tools: [
      { id: "mas", label: "MAS 自适应" },
      { id: "ghs", label: "GHS 双曲" },
    ],
    matchOps: ["mas", "ghs", "histogram", "arcsinh", "masked_stretch", "stf_bake"],
    matchLabels: ["MAS", "GHS", "直方图", "拉伸", "Arcsinh", "STF"],
  },
  {
    id: "tone",
    num: 2,
    label: "影调",
    tools: [
      { id: "curves", label: "Curves 曲线" },
      { id: "hdrmt", label: "HDR 压光" },
      { id: "lhe", label: "局部对比 LHE" },
      { id: "local_mask", label: "分区遮罩" },
    ],
    matchOps: ["curves", "hdrmt", "lhe", "exp_transform"],
    matchLabels: ["Curves", "曲线", "HDR", "LHE", "指数"],
  },
  {
    id: "finish_color",
    num: 3,
    label: "色彩",
    tools: [
      { id: "color_saturation", label: "饱和度" },
      { id: "selective_color", label: "分色精调" },
    ],
    matchOps: ["color_saturation", "selective_color", "nbn"],
    matchLabels: ["饱和", "SelectiveColor", "分色", "NBN"],
  },
  {
    id: "blend",
    num: 4,
    label: "星云融合",
    tools: [
      { id: "star_sep", label: "星云分离" },
      { id: "star_reduce", label: "缩星" },
      { id: "continuum_blend", label: "Ha 注入" },
      { id: "image_blend", label: "图层混合" },
    ],
    matchOps: ["star_sep", "star_reduction", "star_reduce", "continuum_blend", "image_blend"],
    matchLabels: ["星点", "星云", "缩星", "连续谱", "ImageBlend"],
  },
];

export const DEVELOP_QUICK_TOOLS = DEVELOP_STEPS.flatMap((s) => s.tools);
export const EDIT_QUICK_TOOLS = EDIT_STEPS.flatMap((s) => s.tools);

export function findStepForProcess(tab, pid) {
  const list = tab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
  return list.find((s) => s.tools.some((t) => t.id === pid)) || list[0];
}

export function isStepCompleted(step, doc) {
  if (!doc || !Array.isArray(doc.history) || doc.history_index <= 0) return false;
  const activeHist = doc.history.slice(1, doc.history_index + 1).filter((h) => h && h.enabled !== false);
  return activeHist.some((h) => {
    const op = String(h.op || "").toLowerCase();
    const lbl = String(h.label || "");
    if (op && step.matchOps.some((m) => op === m || op.includes(m))) return true;
    return (step.matchLabels || []).some((kw) => lbl.includes(kw));
  });
}

export const PRESET_CARDS = [
  {
    id: "broadband_nebula",
    name: "宽带星云",
    sub: "去光害 · 校色 · 自适应拉伸",
    gradient: "radial-gradient(circle at 35% 40%, #c86472 0%, #5b6a9a 52%, #191c26 100%)",
  },
  {
    id: "narrowband_sho",
    name: "窄带 SHO",
    sub: "哈勃金青双色阶调",
    gradient: "radial-gradient(circle at 60% 35%, #d69f4c 0%, #3d8ea6 54%, #171c22 100%)",
  },
  {
    id: "galaxy_detail",
    name: "星系细节",
    sub: "亮核防过曝 · 旋臂锐化",
    gradient: "radial-gradient(circle at 50% 50%, #e7cf9d 0%, #6482b4 48%, #161820 100%)",
  },
  {
    id: "quick_clean",
    name: "裁边去光害",
    sub: "仅线性净化，留足调色空间",
    gradient: "radial-gradient(circle at 40% 55%, #4b556b 0%, #242834 55%, #121318 100%)",
  },
];

export const PROCESS_CATEGORIES = [
  {
    id: "preprocess",
    title: "① 预处理与裁边",
    items: [
      { id: "auto_crop", name: "AutoCrop 自动裁边", tag: "裁边", tier: "basic", stage: "utility", wfGroup: "gc", keywords: "crop border stack black margin" },
      { id: "geometry", name: "几何裁剪与旋转", tag: "裁剪", tier: "basic", stage: "utility", wfGroup: "gc", keywords: "rotate flip bin crop" },
      { id: "debayer", name: "Bayer 拜耳解马赛克", tag: "CFA", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "rggb bayer osc raw" },
      { id: "debanding", name: "CMOS 条纹去噪", tag: "条纹", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "canon banding horizontal vertical" },
      { id: "fft_notch", name: "FFT 频域周期条纹消除", tag: "频域", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "fft notch periodic pattern interference banding" },
      { id: "linear_defect", name: "LinearDefect 坏列修复", tag: "坏列", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "defect column row hot" },
      { id: "cosmetic_correction", name: "坏点与热噪修复", tag: "热噪", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "cosmetic hot cold pixel" },
    ],
  },
  {
    id: "bg_color_linear",
    title: "② 背景与色彩校准",
    items: [
      { id: "gc", name: "GC 多尺度去光害", tag: "去光害", tier: "basic", stage: "linear", wfGroup: "gc", keywords: "gradient background light pollution" },
      { id: "linear_dehaze", name: "LinearDehaze 线性物理去雾", tag: "去雾", tier: "basic", stage: "linear", wfGroup: "gc", keywords: "dehaze haze fog atmospheric dcp transmission vignette" },
      { id: "gpu_dehaze_fast", name: "LinearDehaze (GPU 极速金字塔)", tag: "GPU去雾", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "gpu metal neon fast guided dehaze 42mp" },
      { id: "spcc", name: "SPCC 光谱色彩校准", tag: "校色", tier: "basic", stage: "linear", wfGroup: "spcc", keywords: "color calibration white balance g2v" },
      { id: "scnr", name: "SCNR 去绿噪", tag: "去绿", tier: "basic", stage: "nonlinear", wfGroup: "spcc", keywords: "green cast removal" },
      { id: "mgc", name: "MGC 参考巡天去光害", tag: "巡天", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "hips dss2 panstarrs ifn gradient" },
      { id: "abe", name: "ABE 自动背景提取", tag: "多项式", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "polynomial background" },
      { id: "dbe", name: "DBE 交互背景提取", tag: "TPS", tier: "pro", stage: "linear", wfGroup: "gc", keywords: "samples manual tps background" },
      { id: "spfc", name: "SPFC 光谱通量定标", tag: "通量", tier: "pro", stage: "linear", wfGroup: "spcc", keywords: "flux gaia photometry zp" },
      { id: "linear_fit", name: "LinearFit 通道拟合", tag: "拟合", tier: "pro", stage: "linear", wfGroup: "spcc", keywords: "channel match linear fit" },
      { id: "bg_neutral", name: "背景中和 (BN)", tag: "中和", tier: "pro", stage: "linear", wfGroup: "spcc", keywords: "background neutralization" },
      { id: "color_calib", name: "传统色彩校准 (CC)", tag: "CC", tier: "pro", stage: "linear", wfGroup: "spcc", keywords: "color calibration white reference" },
      { id: "channel_match", name: "ChannelMatch 色散对齐", tag: "对齐", tier: "pro", stage: "linear", wfGroup: "spcc", keywords: "dispersion rgb shift align" },
    ],
  },
  {
    id: "restore_denoise",
    title: "③ 像差复原、降噪与分离",
    items: [
      { id: "bxt_lite", name: "BXT-Lite 像差复原锐化", tag: "像差", tier: "basic", stage: "linear", wfGroup: "bxt_lite", keywords: "blurxterminator psf coma trailing sharpen" },
      { id: "bxt_radial", name: "BXT-Lite 连续极坐标 Zernike 复原", tag: "连续像差场", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "zernike radial coma l0 huber continuous bxt" },
      { id: "planetary_wavelet", name: "RegiStax 行星四层小波锐化", tag: "行星小波", tier: "basic", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "planetary lunar solar wavelet registax sharpen" },
      { id: "gpu_bxt_fast", name: "BXT-Lite (Apple Silicon 极速)", tag: "GPU反卷积", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "gpu metal mlx fft deconvolution 4k" },
      { id: "mlt", name: "MLT 多尺度小波降噪", tag: "小波", tier: "basic", stage: "linear", wfGroup: "bxt_lite", keywords: "wavelet denoise smooth" },
      { id: "star_sep", name: "星点/星云分离与回填", tag: "星云", tier: "basic", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "starless stars separate screen" },
      { id: "star_reduce", name: "星点缩星 (StarReduce)", tag: "缩星", tier: "basic", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "shrink star reduction" },
      { id: "multiscale_tgv", name: "MultiscaleTGV 保边降噪", tag: "保边", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "tgv edge denoise multiscale" },
      { id: "mmt", name: "MMT 多尺度中值降噪", tag: "中值", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "median wavelet denoise" },
      { id: "tgv_denoise", name: "TGV 总变分降噪", tag: "TV", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "total variation denoise" },
      { id: "acdnr", name: "ACDNR 自适应降噪", tag: "自适应", tier: "pro", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "chrominance luminance denoise" },
      { id: "dynamic_psf_deconv", name: "DynamicPSF 自动反卷积", tag: "自动PSF", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "psf deconvolution rl" },
      { id: "spatially_variant_deconv", name: "3×3 Moffat 空间反卷积", tag: "网格", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "moffat grid spatial deconv" },
      { id: "deconv", name: "Richardson-Lucy 反卷积", tag: "RL", tier: "pro", stage: "linear", wfGroup: "bxt_lite", keywords: "deconvolution sharpen" },
      { id: "unsharp_mask", name: "UnsharpMask 锐化", tag: "USM", tier: "pro", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "unsharp sharpen detail" },
      { id: "convolution", name: "Convolution 椭圆高斯卷积", tag: "卷积", tier: "pro", stage: "utility", wfGroup: "bxt_lite", keywords: "blur gaussian mask soften" },
      { id: "morphological_transform", name: "形态学核变换", tag: "形态学", tier: "pro", stage: "nonlinear", wfGroup: "bxt_lite", keywords: "erode dilate median morph" },
    ],
  },
  {
    id: "stretch_hdr",
    title: "④ 拉伸与动态范围",
    items: [
      { id: "mas", name: "MAS 自适应一键拉伸", tag: "自适应", tier: "basic", stage: "nonlinear", wfGroup: "mas", keywords: "stretch nonlinear auto" },
      { id: "ghs", name: "GHS 广义双曲拉伸", tag: "双曲", tier: "basic", stage: "nonlinear", wfGroup: "mas", keywords: "generalized hyperbolic stretch" },
      { id: "curves", name: "Curves 样条曲线", tag: "曲线", tier: "basic", stage: "nonlinear", wfGroup: "curves", keywords: "spline contrast saturation curve" },
      { id: "hdrmt", name: "HDRMT 多尺度防过曝", tag: "HDR", tier: "basic", stage: "nonlinear", wfGroup: "mas", keywords: "core compress galaxy hdr" },
      { id: "lhe", name: "LHE 局部对比度增强", tag: "LHE", tier: "basic", stage: "nonlinear", wfGroup: "mas", keywords: "local histogram contrast detail" },
      { id: "histogram", name: "Histogram 经典 MTF", tag: "HT", tier: "pro", stage: "nonlinear", wfGroup: "mas", keywords: "mtf shadows midtones" },
      { id: "masked_stretch", name: "MaskedStretch 保护拉伸", tag: "防膨胀", tier: "pro", stage: "nonlinear", wfGroup: "mas", keywords: "masked iterative stretch" },
      { id: "arcsinh", name: "Arcsinh 保色拉伸", tag: "星色", tier: "pro", stage: "nonlinear", wfGroup: "mas", keywords: "asinh color preserve stretch" },
      { id: "exp_transform", name: "Exponential 暗晕提亮", tag: "暗晕", tier: "pro", stage: "nonlinear", wfGroup: "mas", keywords: "smi pip faint dust" },
      { id: "rescale", name: "Rescale 动态范围归一化", tag: "归一化", tier: "pro", stage: "utility", wfGroup: "mas", keywords: "normalize clip rescale" },
      { id: "dark_structure_enhance", name: "暗尘埃结构增强 (DSE)", tag: "DSE", tier: "pro", stage: "nonlinear", wfGroup: "mas", keywords: "dark dust nebula lane" },
    ],
  },
  {
    id: "color_blend",
    title: "⑤ 色彩精修与图层融合",
    items: [
      { id: "color_saturation", name: "ColorSaturation 饱和度", tag: "饱和", tier: "basic", stage: "nonlinear", wfGroup: "curves", keywords: "saturation hue vibrance" },
      { id: "selective_color", name: "SelectiveColor 分色精调", tag: "分色", tier: "basic", stage: "nonlinear", wfGroup: "curves", keywords: "cmy hsl reds cyans selective" },
      { id: "continuum_blend", name: "Ha 连续谱扣除与注入", tag: "Ha", tier: "basic", stage: "linear", wfGroup: "curves", keywords: "continuum subtraction halpha hb blend" },
      { id: "image_blend", name: "ImageBlend 多图层混合", tag: "混合", tier: "basic", stage: "utility", wfGroup: "curves", keywords: "screen soft light overlay blend layers" },
      { id: "dynamic_palette", name: "Dynamic Foraxx/SHO 窄带混色", tag: "动态色板", tier: "basic", stage: "nonlinear", wfGroup: "curves", keywords: "foraxx sho hoo hso dynamic narrowband live" },
      { id: "nbn", name: "NBN 窄带调色板", tag: "SHO", tier: "pro", stage: "nonlinear", wfGroup: "curves", keywords: "hoo sho hso foraxx palette" },
      { id: "correct_magenta_stars", name: "品红星点校正", tag: "去品红", tier: "pro", stage: "nonlinear", wfGroup: "curves", keywords: "magenta stars narrowband" },
      { id: "channels", name: "通道拆分 / LRGB 合成", tag: "通道", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "rgb lab hsv split combine lrgb" },
    ],
  },
  {
    id: "pro_lab",
    title: "⑥ 蒙版、测绘、多帧与 AI",
    items: [
      { id: "local_mask", name: "智能分区遮罩 (渐变/径向/天空)", tag: "分区遮罩", tier: "basic", stage: "utility", wfGroup: "curves", keywords: "local mask gradient radial sky ground horizon dehaze" },
      { id: "mask", name: "蒙版与 GAME 椭圆选区", tag: "蒙版", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "starmask range colormask game mask" },
      { id: "pixelmath", name: "PixelMath 像素公式", tag: "公式", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "expression ast math" },
      { id: "clone_stamp", name: "CloneStamp 32-bit 修补", tag: "修补", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "clone stamp paint dust satellite" },
      { id: "astrometry", name: "WCS 盲解与星图标注", tag: "测绘", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "plate solve wcs sip gaia catalog" },
      { id: "aberration", name: "像场九宫格与智能顾问", tag: "诊断", tier: "pro", stage: "utility", wfGroup: "bxt_lite", keywords: "tilt fwhm aberration 3x3 inspector" },
      { id: "ai_onnx", name: "本地 ONNX / CoreML 模型", tag: "AI", tier: "pro", stage: "utility", wfGroup: "bxt_lite", keywords: "onnx coreml starnet graxpert hub download" },
      { id: "star_align", name: "StarAlignment 跨夜配准", tag: "配准", tier: "pro", stage: "linear", wfGroup: "stacking", keywords: "register align tps multi-night" },
      { id: "nsg", name: "NSG 测光梯度对齐", tag: "NSG", tier: "pro", stage: "linear", wfGroup: "stacking", keywords: "normalized scale gradient photometry" },
      { id: "hdr_comp", name: "HDRComposition 多曝光融合", tag: "多曝光", tier: "pro", stage: "linear", wfGroup: "stacking", keywords: "hdr core multi exposure" },
      { id: "lucky_imaging", name: "行星幸运成像 AP 叠加 (.SER)", tag: "幸运成像", tier: "basic", stage: "linear", wfGroup: "stacking", keywords: "lucky imaging planetary lunar solar ser avi autostakkert ap grid" },
      { id: "starscape_stack", name: "星野地景双栈融合", tag: "星野双栈", tier: "basic", stage: "linear", wfGroup: "stacking", keywords: "starscape milky way landscape horizon dual stack sequator" },
      { id: "comet_align", name: "CometAlignment 彗星分离", tag: "彗星", tier: "pro", stage: "linear", wfGroup: "stacking", keywords: "comet stars separate" },
      { id: "dynamic_align", name: "DynamicAlignment 控制点配准", tag: "控点", tier: "pro", stage: "utility", wfGroup: "stacking", keywords: "control points homography" },
      { id: "invert", name: "Invert 图像反相", tag: "反相", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "invert negative ifn" },
      { id: "binarize", name: "Binarize 二值化阈值", tag: "二值", tier: "pro", stage: "utility", wfGroup: "curves", keywords: "binary threshold mask" },
      { id: "local_open", name: "本地直读与工艺图标库", tag: "本地", tier: "pro", stage: "utility", wfGroup: "export", keywords: "finder local process icon macos app" },
    ],
  },
];

export const PROCESS_TITLES = Object.fromEntries(
  PROCESS_CATEGORIES.flatMap((cat) => cat.items.map((item) => [item.id, item.name]))
);

const _META_MAP = Object.fromEntries(
  PROCESS_CATEGORIES.flatMap((cat) => cat.items.map((item) => [item.id, { ...item, categoryTitle: cat.title }]))
);

export function getProcessMeta(id) {
  return _META_MAP[id] || null;
}

export function getTierCounts() {
  let basic = 0;
  let pro = 0;
  for (const cat of PROCESS_CATEGORIES) {
    for (const item of cat.items) {
      if (item.tier === "basic") basic += 1;
      else pro += 1;
    }
  }
  return { basic, pro, total: basic + pro };
}
