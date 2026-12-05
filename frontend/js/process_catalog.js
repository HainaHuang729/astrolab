/** Guided processing steps and the task-based AstroLab tool catalog. */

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
    matchOps: ["curves", "hdrmt", "lhe", "exp_transform", "orton_dream_glow"],
    matchLabels: ["Curves", "曲线", "HDR", "LHE", "指数", "Orton", "柔光"],
  },
  {
    id: "finish_color",
    num: 3,
    label: "色彩",
    tools: [
      { id: "color_saturation", label: "饱和度" },
      { id: "selective_color", label: "分色精调" },
    ],
    matchOps: ["color_saturation", "selective_color", "nbn", "widefield_defringe"],
    matchLabels: ["饱和", "SelectiveColor", "分色", "NBN", "去紫蓝", "Defringe"],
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
    matchOps: ["star_sep", "star_reduction", "star_reduce", "round_edge_stars", "thin_faint_stars", "continuum_blend", "image_blend"],
    matchLabels: ["星点", "星云", "缩星", "圆星", "减碎星", "连续谱", "ImageBlend"],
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
  {
    id: "nightscape_milkyway",
    name: "广域银河",
    sub: "护地去光害 · 去紫圆星 · Orton 柔光",
    gradient: "linear-gradient(180deg, #1b243b 0%, #4a3f6b 45%, #8f5662 72%, #111512 100%)",
  },
];

export const PROCESS_CATEGORIES = [
  {
    id: "stack",
    title: "叠加与配准",
    groups: [
      {
        title: "叠加工作台",
        items: [
          { id: "wbpp", name: "WBPP 校准与叠加", action: "btn-open-stacking", keywords: "叠片 叠图 亮场 暗场 平场 偏置场 drizzle deep sky stack" },
          { id: "blink", name: "Blink 闪烁挑片", action: "btn-open-blink", keywords: "帧质量 筛片 审片 闪烁 subframe reject" },
          { id: "mosaic", name: "多面板马赛克拼接", action: "btn-open-mosaic", keywords: "全景 拼图 mosaic panels stitch" },
        ],
      },
      {
        title: "配准与归一化",
        items: [
          { id: "star_align", name: "StarAlignment 跨夜配准", tag: "配准", tier: "pro", stage: "linear", keywords: "register align tps multi-night" },
          { id: "dynamic_align", name: "DynamicAlignment 控制点配准", tag: "控点", tier: "pro", stage: "utility", keywords: "control points homography" },
          { id: "nsg", name: "NSG 测光梯度对齐", tag: "NSG", tier: "pro", stage: "linear", keywords: "normalized scale gradient photometry" },
        ],
      },
      {
        title: "按题材叠加",
        items: [
          { id: "lucky_imaging", name: "行星幸运成像 AP 叠加 (.SER)", tag: "幸运成像", tier: "basic", stage: "linear", keywords: "lucky imaging planetary lunar solar ser avi autostakkert ap grid" },
          { id: "starscape_stack", name: "星野地景双栈融合", tag: "星野双栈", tier: "basic", stage: "linear", keywords: "starscape milky way landscape horizon dual stack sequator" },
          { id: "comet_align", name: "CometAlignment 彗星分离", tag: "彗星", tier: "pro", stage: "linear", keywords: "comet stars separate" },
          { id: "hdr_comp", name: "HDRComposition 多曝光融合", tag: "多曝光", tier: "pro", stage: "linear", keywords: "hdr core multi exposure" },
        ],
      },
    ],
  },
  {
    id: "prepare",
    title: "裁剪与修复",
    groups: [
      {
        title: "几何与解码",
        items: [
          { id: "auto_crop", name: "AutoCrop 自动裁边", tag: "裁边", tier: "basic", stage: "utility", keywords: "黑边 边框 crop border stack black margin" },
          { id: "geometry", name: "几何裁剪与旋转", tag: "裁剪", tier: "basic", stage: "utility", keywords: "rotate flip bin crop" },
          { id: "debayer", name: "Bayer 拜耳解马赛克", tag: "CFA", tier: "pro", stage: "linear", keywords: "rggb bayer osc raw" },
        ],
      },
      {
        title: "坏点与条纹",
        items: [
          { id: "cosmetic_correction", name: "坏点与热噪修复", tag: "热噪", tier: "pro", stage: "linear", keywords: "cosmetic hot cold pixel" },
          { id: "linear_defect", name: "LinearDefect 坏列修复", tag: "坏列", tier: "pro", stage: "linear", keywords: "defect column row hot" },
          { id: "debanding", name: "CMOS 条纹去噪", tag: "条纹", tier: "pro", stage: "linear", keywords: "canon banding horizontal vertical" },
          { id: "fft_notch", name: "FFT 频域周期条纹消除", tag: "频域", tier: "pro", stage: "linear", keywords: "fft notch periodic pattern interference banding" },
        ],
      },
      {
        title: "局部修补",
        items: [
          { id: "clone_stamp", name: "CloneStamp 32-bit 修补", tag: "修补", tier: "pro", stage: "utility", keywords: "clone stamp paint dust satellite" },
        ],
      },
    ],
  },
  {
    id: "background",
    title: "背景与去雾",
    groups: [
      {
        title: "背景与光害",
        items: [
          { id: "gc", name: "GC 多尺度去光害", tag: "去光害", tier: "basic", stage: "linear", keywords: "背景梯度 光污染 gradient background light pollution" },
          { id: "mgc", name: "MGC 参考巡天去光害", tag: "巡天", tier: "pro", stage: "linear", keywords: "hips dss2 panstarrs ifn gradient" },
          { id: "abe", name: "ABE 自动背景提取", tag: "多项式", tier: "pro", stage: "linear", keywords: "polynomial background" },
          { id: "dbe", name: "DBE 交互背景提取", tag: "TPS", tier: "pro", stage: "linear", keywords: "samples manual tps background" },
          { id: "bg_neutral", name: "背景中和 (BN)", tag: "中和", tier: "pro", stage: "linear", keywords: "background neutralization" },
        ],
      },
      {
        title: "物理去雾",
        items: [
          { id: "linear_dehaze", name: "LinearDehaze 线性物理去雾", tag: "去雾", tier: "basic", stage: "linear", keywords: "灰雾 海雾 雾霾 dehaze haze fog atmospheric dcp transmission vignette" },
          { id: "gpu_dehaze_fast", name: "LinearDehaze (GPU 极速金字塔)", tag: "GPU去雾", tier: "pro", stage: "linear", keywords: "gpu metal neon fast guided dehaze 42mp" },
        ],
      },
    ],
  },
  {
    id: "restore",
    title: "复原与降噪",
    groups: [
      {
        title: "像差复原与锐化",
        items: [
          { id: "bxt_lite", name: "BXT-Lite 像差复原锐化", tag: "像差", tier: "basic", stage: "linear", keywords: "拖线 慧差 星点变形 blurxterminator psf coma trailing sharpen" },
          { id: "bxt_radial", name: "BXT-Lite 连续极坐标 Zernike 复原", tag: "连续像差场", tier: "pro", stage: "linear", keywords: "zernike radial coma l0 huber continuous bxt" },
          { id: "gpu_bxt_fast", name: "BXT-Lite (Apple Silicon 极速)", tag: "GPU反卷积", tier: "pro", stage: "linear", keywords: "gpu metal mlx fft deconvolution 4k" },
          { id: "dynamic_psf_deconv", name: "DynamicPSF 自动反卷积", tag: "自动PSF", tier: "pro", stage: "linear", keywords: "psf deconvolution rl" },
          { id: "spatially_variant_deconv", name: "3×3 Moffat 空间反卷积", tag: "网格", tier: "pro", stage: "linear", keywords: "moffat grid spatial deconv" },
          { id: "deconv", name: "Richardson-Lucy 反卷积", tag: "RL", tier: "pro", stage: "linear", keywords: "deconvolution sharpen" },
          { id: "unsharp_mask", name: "UnsharpMask 锐化", tag: "USM", tier: "pro", stage: "nonlinear", keywords: "unsharp sharpen detail" },
          { id: "planetary_wavelet", name: "RegiStax 行星四层小波锐化", tag: "行星小波", tier: "basic", stage: "nonlinear", keywords: "planetary lunar solar wavelet registax sharpen" },
        ],
      },
      {
        title: "降噪",
        items: [
          { id: "mlt", name: "MLT 多尺度小波降噪", tag: "小波", tier: "basic", stage: "linear", keywords: "wavelet denoise smooth" },
          { id: "mmt", name: "MMT 多尺度中值降噪", tag: "中值", tier: "pro", stage: "linear", keywords: "median wavelet denoise" },
          { id: "multiscale_tgv", name: "MultiscaleTGV 保边降噪", tag: "保边", tier: "pro", stage: "linear", keywords: "tgv edge denoise multiscale" },
          { id: "tgv_denoise", name: "TGV 总变分降噪", tag: "TV", tier: "pro", stage: "linear", keywords: "total variation denoise" },
          { id: "acdnr", name: "ACDNR 自适应降噪", tag: "自适应", tier: "pro", stage: "nonlinear", keywords: "chrominance luminance denoise" },
        ],
      },
      {
        title: "星点处理",
        items: [
          { id: "star_sep", name: "星点/星云分离与回填", tag: "星云", tier: "basic", stage: "nonlinear", keywords: "starless stars separate screen" },
          { id: "star_reduce", name: "星点缩星 (StarReduce)", tag: "缩星", tier: "basic", stage: "nonlinear", keywords: "shrink star reduction" },
          { id: "round_edge_stars", name: "边角星点圆化 (EdgeRound)", tag: "圆星", tier: "basic", stage: "nonlinear", keywords: "edge corner coma astigmatism round stars widefield" },
          { id: "thin_faint_stars", name: "按星等减星 (StarThin)", tag: "减碎星", tier: "basic", stage: "nonlinear", keywords: "thin faint stars magnitude density milky way" },
        ],
      },
    ],
  },
  {
    id: "tone",
    title: "拉伸与影调",
    groups: [
      {
        title: "拉伸",
        items: [
          { id: "mas", name: "MAS 自适应一键拉伸", tag: "自适应", tier: "basic", stage: "nonlinear", keywords: "stretch nonlinear auto" },
          { id: "ghs", name: "GHS 广义双曲拉伸", tag: "双曲", tier: "basic", stage: "nonlinear", keywords: "generalized hyperbolic stretch" },
          { id: "histogram", name: "Histogram 经典 MTF", tag: "HT", tier: "pro", stage: "nonlinear", keywords: "mtf shadows midtones" },
          { id: "masked_stretch", name: "MaskedStretch 保护拉伸", tag: "防膨胀", tier: "pro", stage: "nonlinear", keywords: "masked iterative stretch" },
          { id: "arcsinh", name: "Arcsinh 保色拉伸", tag: "星色", tier: "pro", stage: "nonlinear", keywords: "asinh color preserve stretch" },
          { id: "stf_bake", name: "固化 STF 拉伸", action: "btn-stf-bake", keywords: "屏幕拉伸 bake screen transfer" },
        ],
      },
      {
        title: "亮度与对比",
        items: [
          { id: "curves", name: "Curves 样条曲线", tag: "曲线", tier: "basic", stage: "nonlinear", keywords: "spline contrast saturation curve" },
          { id: "hdrmt", name: "HDRMT 多尺度防过曝", tag: "HDR", tier: "basic", stage: "nonlinear", keywords: "core compress galaxy hdr" },
          { id: "lhe", name: "LHE 局部对比度增强", tag: "LHE", tier: "basic", stage: "nonlinear", keywords: "local histogram contrast detail" },
          { id: "exp_transform", name: "Exponential 暗晕提亮", tag: "暗晕", tier: "pro", stage: "nonlinear", keywords: "smi pip faint dust" },
          { id: "rescale", name: "Rescale 动态范围归一化", tag: "归一化", tier: "pro", stage: "utility", keywords: "normalize clip rescale" },
          { id: "dark_structure_enhance", name: "暗尘埃结构增强 (DSE)", tag: "DSE", tier: "pro", stage: "nonlinear", keywords: "dark dust nebula lane" },
          { id: "orton_dream_glow", name: "Orton 梦幻柔光", tag: "柔光", tier: "basic", stage: "nonlinear", keywords: "orton dream glow mist haze pro-mist nightscape" },
        ],
      },
    ],
  },
  {
    id: "color",
    title: "色彩与合成",
    groups: [
      {
        title: "色彩校准",
        items: [
          { id: "spcc", name: "SPCC 光谱色彩校准", tag: "校色", tier: "basic", stage: "linear", keywords: "白平衡 校白 色偏 color calibration white balance g2v" },
          { id: "color_calib", name: "传统色彩校准 (CC)", tag: "CC", tier: "pro", stage: "linear", keywords: "color calibration white reference" },
          { id: "linear_fit", name: "LinearFit 通道拟合", tag: "拟合", tier: "pro", stage: "linear", keywords: "channel match linear fit" },
          { id: "scnr", name: "SCNR 去绿噪", tag: "去绿", tier: "basic", stage: "nonlinear", keywords: "green cast removal" },
          { id: "channel_match", name: "ChannelMatch 色散对齐", tag: "对齐", tier: "pro", stage: "linear", keywords: "dispersion rgb shift align" },
        ],
      },
      {
        title: "调色",
        items: [
          { id: "color_saturation", name: "ColorSaturation 饱和度", tag: "饱和", tier: "basic", stage: "nonlinear", keywords: "saturation hue vibrance" },
          { id: "selective_color", name: "SelectiveColor 分色精调", tag: "分色", tier: "basic", stage: "nonlinear", keywords: "cmy hsl reds cyans selective" },
          { id: "dynamic_palette", name: "Dynamic Foraxx/SHO 窄带混色", tag: "动态色板", tier: "basic", stage: "nonlinear", keywords: "foraxx sho hoo hso dynamic narrowband live" },
          { id: "nbn", name: "NBN 窄带调色板", tag: "SHO", tier: "pro", stage: "nonlinear", keywords: "hoo sho hso foraxx palette" },
          { id: "correct_magenta_stars", name: "品红星点校正", tag: "去品红", tier: "pro", stage: "nonlinear", keywords: "magenta stars narrowband" },
          { id: "widefield_defringe", name: "广角去紫/蓝边 (Defringe)", tag: "去紫蓝", tier: "basic", stage: "nonlinear", keywords: "defringe purple violet blue loca chromatic aberration nightscape" },
        ],
      },
      {
        title: "通道与图层",
        items: [
          { id: "channels", name: "通道拆分 / LRGB 合成", tag: "通道", tier: "pro", stage: "utility", keywords: "rgb lab hsv split combine lrgb" },
          { id: "continuum_blend", name: "Ha 连续谱扣除与注入", tag: "Ha", tier: "basic", stage: "linear", keywords: "continuum subtraction halpha hb blend" },
          { id: "image_blend", name: "ImageBlend 多图层混合", tag: "混合", tier: "basic", stage: "utility", keywords: "screen soft light overlay blend layers" },
        ],
      },
    ],
  },
  {
    id: "mask",
    title: "遮罩与像素",
    groups: [
      {
        title: "遮罩和选区",
        items: [
          { id: "local_mask", name: "智能分区遮罩 (渐变/径向/天空)", tag: "分区遮罩", tier: "basic", stage: "utility", keywords: "蒙版 局部调整 天地分离 local mask gradient radial sky ground horizon dehaze" },
          { id: "mask", name: "蒙版与 GAME 椭圆选区", tag: "蒙版", tier: "pro", stage: "utility", keywords: "starmask range colormask game mask" },
          { id: "mask_overlay", name: "显示遮罩覆盖", action: "btn-mask-overlay", keywords: "蒙版 保护 mask overlay" },
        ],
      },
      {
        title: "像素运算",
        items: [
          { id: "pixelmath", name: "PixelMath 像素公式", tag: "公式", tier: "pro", stage: "utility", keywords: "expression ast math" },
          { id: "invert", name: "Invert 图像反相", tag: "反相", tier: "pro", stage: "utility", keywords: "invert negative ifn" },
          { id: "binarize", name: "Binarize 二值化阈值", tag: "二值", tier: "pro", stage: "utility", keywords: "binary threshold mask" },
          { id: "morphological_transform", name: "形态学核变换", tag: "形态学", tier: "pro", stage: "nonlinear", keywords: "erode dilate median morph" },
          { id: "convolution", name: "Convolution 椭圆高斯卷积", tag: "卷积", tier: "pro", stage: "utility", keywords: "blur gaussian mask soften" },
        ],
      },
    ],
  },
  {
    id: "measure",
    title: "测绘与诊断",
    groups: [
      {
        title: "坐标与标注",
        items: [
          { id: "astrometry", name: "WCS 盲解与星图标注", tag: "测绘", tier: "pro", stage: "utility", keywords: "plate solve wcs sip gaia catalog" },
          { id: "wcs_overlay", name: "WCS 天球星图", action: "btn-wcs-overlay", keywords: "星图 标注 星表 网格 catalog overlay" },
          { id: "ruler", name: "天球角距尺", action: "btn-ruler-mode", keywords: "角距 角秒 测距 position angle ruler distance" },
        ],
      },
      {
        title: "测光与像场",
        items: [
          { id: "spfc", name: "SPFC 光谱通量定标", tag: "通量", tier: "pro", stage: "linear", keywords: "flux gaia photometry zp" },
          { id: "psf_probe", name: "PSF 测光探针", action: "btn-psf-probe", keywords: "星点 光度 半高宽 FWHM HFR aperture" },
          { id: "aberration", name: "像场九宫格与智能顾问", tag: "诊断", tier: "pro", stage: "utility", keywords: "tilt fwhm aberration 3x3 inspector" },
        ],
      },
    ],
  },
  {
    id: "system",
    title: "系统与扩展",
    groups: [
      {
        title: "模型",
        items: [
          { id: "ai_onnx", name: "本地 ONNX / CoreML 模型", tag: "AI", tier: "pro", stage: "utility", keywords: "onnx coreml starnet graxpert hub download" },
        ],
      },
      {
        title: "本机与验证",
        items: [
          { id: "local_open", name: "本地直读与工艺图标库", tag: "本地", tier: "pro", stage: "utility", keywords: "finder local process icon macos app" },
          { id: "benchmark", name: "算法基准", action: "btn-open-benchmark", keywords: "性能 校验 自检 benchmark test" },
        ],
      },
    ],
  },
];

const processMeta = new Map(
  PROCESS_CATEGORIES.flatMap((category) => category.groups.flatMap((group) =>
    group.items.map((item) => [item.id, { ...item, categoryTitle: category.title }])
  ))
);

export function getProcessMeta(id) {
  return processMeta.get(id) || null;
}

export function filterProcessCategories(categoryId, query) {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return PROCESS_CATEGORIES
    .filter((category) => categoryId === "all" || category.id === categoryId)
    .map((category) => ({
      ...category,
      groups: category.groups
        .map((group) => ({
          ...group,
          items: group.items.filter(({ id, name, tag, keywords }) => {
            const text = [category.title, group.title, id, name, tag, keywords].join(" ").toLowerCase();
            return words.every((word) => text.includes(word));
          }),
        }))
        .filter((group) => group.items.length),
    }))
    .filter((category) => category.groups.length);
}
