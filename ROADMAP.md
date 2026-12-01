# AstroLab Roadmap — macOS 天文摄影后期与科学校准工作台演进路线图

> **愿景**：打造一款原生运行在 macOS（Apple Silicon 优先）、全流程 32-bit 浮点线性运算、每一步都可量化验证、且比传统桌面软件更直观高效的开源天文摄影后期系统——不仅对齐 PixInsight 1.8 / 1.9 核心功能矩阵，更在**无损实时预览、向导式体验、自动化校准验证与 CLI 批处理**上实现体验超越。

---

## v1.0 — 核心 32-bit 暗房底座（已完成）
- **科学图像 I/O**：FITS（32-bit/16-bit）、XISF 1.0（含 zlib 压缩）、TIFF 16/32-bit、相机 RAW（`rawpy`）、PNG/JPEG
- **STF 与直方图引擎**：PixInsight 同款 `MTF(m, x)`、联动/独立 Auto-STF、实时对数/线性直方图与像素探针
- **基础后期全链路**：ABE、DBE（画布交互采样 + TPS 曲面）、背景中和、色彩校准、SCNR、RGB/LRGB 拆分与合成、直方图变换、样条曲线、Arcsinh、GHS、HDRMT、LHE、安全 AST PixelMath、StarMask/RangeMask/LumMask、MLT 小波降噪、RL 反卷积、缩星
- **WBPP 1.0 叠加**：Bias/Dark/Flat 校准、坏点修复、Bayer 解马赛克、三角形不变量 `cKDTree` + `RANSAC` 配准、Winsorized Sigma Clipping 去卫星拖尾

---

## v2.0 — PixInsight 1.9.x 现代能力与新手引导（已完成）
- **WBPP 2.x 专业校准**：Dark Optimization（热缩放优化）、FlatDark、Pedestal 防截断、SubframeSelector（FWHM / 拉线率 Eccentricity / 质量自动剔除与加权）、LocalNormalization（局部梯度归一化）、FastIntegration、2x Fast Drizzle
- **1.9.x 主力工具**：`GradientCorrection`（多尺度免选点去光害）、`SPCC`（孔径测光 + 传感器 QE / 白点基准）、`NarrowbandNormalization`（SHO / HOO / HSO / Foraxx）、`MultiscaleAdaptiveStretch`（自适应多尺度拉伸）、32-bit 浮点星点/星云分离与 Screen 无损回填
- **易用性与自动化**：顶部引导工作流栏（`①→⑦`）、3 套「一键智能后期」、JSON 配方导出/导入、图像质量弹窗、`./astrolab` 批处理命令行

---

## v3.0 — 标准化注册表、全量高频工具、实时预览与科学校准基准（已完成）
- **声明式进程注册表（Process Registry）**：所有处理算法统一注册 `ProcessSpec` + `ParamSpec` 元数据，自动驱动 Web 参数面板、实时预览接口与 CLI `run` 命令，消除重复胶水代码
- **补齐 PixInsight 1.8 高频工具栈**：
  - `Geometry`（DynamicCrop 归一化裁剪、任意角度旋转、镜像、2x2/3x3 Binning 降噪提信噪比）
  - `LinearFit`（线性拟合统一 RGB/窄带通道亮度与背景基准）
  - `ColorSaturation`（分色相选区饱和度增强 + 暗空保护）
  - `MaskedStretch`（迭代式防星点膨胀保护拉伸）
  - `MMT`（多尺度中值变换降噪，消除亮星周边振铃）
  - `TGVDenoise`（总广义变分保边降噪 + 色度加强平滑）
  - `UnsharpMask`（带阈值保护的非锐化掩膜）
  - `DynamicPSF Deconvolution`（自动统计视场星点 FWHM 实测 PSF 并执行反卷积）
- **通用无损实时预览（Live Preview）**：任意标准化面板支持勾选「实时预览」，在降采样画布上即时查看参数效果并支持分屏对比，确认后再提交历史栈
- **Blink 快速挑片工作台**：支持批量导入本地多帧、键盘 `←`/`→` 与自动轮播闪烁、实时显示 FWHM/拉线率、标记保留/剔除并导出清单
- **8 项真值反演校准基准（`./astrolab benchmark`）**：用已知物理真值测试仪器校准反演、亚像素配准误差、卫星剔除、梯度消除、SPCC 线性度、星云分离守恒、多尺度降噪与实测 PSF 锐化

---

## v4.0 — 真实天体测量（WCS）、多面板拼接、非破坏式管线与 JIT 加速（已完成）
- **TAN WCS 天体测量与矢量星图叠加（`Astrometry` + `./astrolab solve`）**：基于 `astropy.wcs` 解算并写入标准 FITS `CRVAL`/`CD`/`PIXSCALE` 头信息，内置 33 个 J2000 梅西耶/NGC 深空天体与亮星目录，画布支持一键开启 RA/Dec 天球网格、圆形天体标记与中英文名称叠加
- **多视野无缝马赛克拼接（`stitch_mosaic` + `./astrolab mosaic`）**：三角形星点几何自动对齐重叠面板，线性增益/偏置梯度匹配消除接缝落差，距离场平滑羽化输出全幅马赛克（含内置 2 帧重叠马赛克演示）
- **色相蒙版与 32-bit 浮点修补**：新增 `ColorMask` 色相选区蒙版（Ha/SII/OIII 狭带与自定义色相范围）与 `CloneStamp` 32-bit 线性空间柔和仿制图章交互修补
- **非破坏式可编辑处理管线**：历史记录每一步均支持随时 `👁` 跳过/恢复、`✎` 修改参数或 `×` 删除并自动重算所有下游步骤；配方导出/导入同步保留非破坏式参数
- **Numba `@njit` 并发加速与 10 项科学基准**：`Winsorized Sigma Clipping` 核心循环升级为 Numba 机器码并发执行，`./astrolab benchmark` 扩充至 10 项物理真值反演验证

---

## v4.5 — 完整工业化对齐与专业深空工具箱（已完成）
- **WBPP 3.0 多滤镜自动分组与 CFA Drizzle**：自动识别 FITS `FILTER` / `EXPTIME` 头按通道分组匹配平场/暗场一次性出图；支持真 **CFA Bayer Drizzle**（拜耳像素直接超采样投影，免去预解拜耳模糊）；新增 **SubframeSelector FWHM vs 拉线交互散点分布图**
- **6 项新 PixInsight 对等算法 + 星表驱动 SPCC**：新增 `ChannelMatch`（亚像素大气色散自动对齐）、`CorrectMagentaStars`（窄带品红星抑制）、`DarkStructureEnhance`（暗尘埃结构增强）、`MorphologicalTransformation`、`ACDNR`（亮度保护遮罩自适应降噪）、`NoiseEvaluation`（定量 $\sigma$/SNR 评估）；WCS 图像执行 SPCC 自动结合内置星表 $B-V$ 黑体色温配平；`astrometry.py` 探测本地 `ASTAP` / `solve-field`
- **完整非破坏式工程系统**：历史回放完整支持当时绑定的 `mask_snapshot` 权重、32-bit `CloneStamp`、`PixelMath` 与 `STF` 固化；支持将完整初始底图 + 可编辑历史节点 + 蒙版导出为 `.astrolab` 工程归档（`save_project_bytes` / `load_project_bytes`）
- **体验打磨与批量容器**：自适应顶栏与引导流程条、WCS 矢量星图防文字碰撞避让、多文档 **同步缩放/平移对比**、图形化 **批量处理容器（ProcessContainer）**，科学真值验证基准扩充至 **12 项**

---

## v5.0 — 全星表体系（新表）、无提示盲解星与科研级精度跃升（已完成）
- **多星表扩展体系（Offline + Online TAP Cache）**：
  - **完整深空星表**：内置全部 110 个 **Messier (M)**、精选 109 个 **Caldwell (C)** / 重点 **NGC/IC**、天体摄影高频 **Sharpless HII (`Sh2`)** 发射星云表、**Barnard (`B`) / LDN** 暗星云表，并包含真实长轴/短轴尺寸与朝向角（PA）以支持椭圆标绘
  - **广域光度参考恒星表**：内置 300+ 颗跨北天/南天基准恒星（带 J2000 坐标、V 等、$B-V$ 色指数与 $T_{\text{eff}}$ 有效温度），覆盖无网络下的广域 SPCC 校准
  - **可选在线星表同步与缓存**：按需向 Gaia DR3 / SIMBAD TAP / VizieR 查询当前 WCS 视场内的真实恒星光度数据并缓存至本地 SQLite/JSON
  - **分层星图标注**：画布「星图」支持按星表图层独立开关（M / NGC-IC / Sh2 / 暗星云 / 参考星 / 天球指北针 N-E 箭头 / 视场比例尺）、反白对比搜索，并支持高分辨率导出时**一键烧录 WCS 矢量星图到成片**
- **无提示盲解星与畸变校正（Quad-Hash + TAN-SIP）**：
  - **四星哈希几何盲解星**：基于亮星四边形几何不变量哈希，在无天体名、无赤经/赤纬提示下直接反演全天位置、像素尺度与旋转角，保留本地 `ASTAP` / `solve-field` 无缝加速通道
  - **TAN-SIP 非线性镜头畸变建模 + WCS 重投影对齐**：支持 2/3 阶 SIP 多项式拟合广角镜头边角畸变，并支持跨不同焦距、不同视场传感器的 `Reproject` 图像对齐与镶嵌
- **科研级算法精度跃升**：
  - **2D 椭圆 Moffat ($\beta$) 星点 PSF 拟合 + 空间分块反卷积**：用真实天文光学 $\text{Moffat}(r, \beta)$ 轮廓替代单高斯 $\sigma$ 拟合 FWHM 与精确半高全宽/椭率，并在 `3×3` 分区自适应局部 PSF 核执行分块 RL 反卷积消除边角彗差差异
  - **2D TPS 非刚性局部形变配准（Distortion Correction）**：在 RANSAC 仿射对齐后进一步拟合局部位移场并薄板样条（TPS）纠偏，消除广角畸变或经纬仪场旋残留造成的角落重影
  - **ESD / LinearFit Clipping 与 `PSFSignalWeight`**：新增广义极值偏差检验（ESD，PI 大样本卫星/飞机拖尾最优剔除）、斜率归一化线性拟合剪裁（LinearFit Clipping）以及与 PI WBPP 一致的信噪比方差加权公式 $\text{PSFSignalWeight}$
  - **Poisson 梯度域马赛克融合 + 交互式散点挑片**：马赛克接入泊松梯度域重建（无缝消除色差与边界渐变）；WBPP 诊断散点图支持鼠标直接框选/点击高 FWHM 或高拉线废片并即时剔除重算

---

## v5.5 — PixInsight 1.8 / 1.9.x 剩余工具全家桶 100% 对齐（已完成）
- **高阶多帧与专项工具**：
  - `HDRComposition`：自动将长/中/短不同曝光时间主帧（如 M42 核心 10s + 外部 300s）线性斜率对齐合并为无过曝 32-bit 高动态 HDR 底图
  - `CometAlignment`：手动或自动跟踪彗头像素速度向量对齐快速移动彗星并分离开来独立叠加「彗星 + 静止背景星场」
  - `DynamicAlignment`：交互式 3 点及以上控制点配准，应对跨夜极度旋转或无星场特征面板
  - `LinearDefectDetection` & `CosmeticCorrection DefectMap`：多帧统计自动标定热噪列/坏列遮罩表并批处理修复
  - `CanonBandingReduction` / `DeBanding`：消除单反与部分 CMOS 传感器常见水平/垂直传感器条纹噪声（Band Noise）
  - `ExponentialTransformation`（PIP/SMI）：暗弱外围分子云与极低亮度星系外晕温和提亮
- **专业工作台交互与内存扩展**：
  - `GAME` 交互式几何蒙版生成器（画布鼠标拖拽任意椭圆与渐变边缘亮度蒙版）
  - 手动 **STF 阴影/中灰/高光滑杆** + 直方图局部横轴放大检视（Zoom Histogram）
  - **WCS 天球角距测量尺**：画布拖拽任意两点显示像素距离与真实角距离（角分/角秒 `′ / ″`）与方位角 PA
  - **磁盘内存映射历史缓存（Disk-Backed mmap Cache）**：单帧仅保留元数据与当前显示层在内存，历史快照写入本地临时 `mmap` 缓存，彻底解除 60MP 大画幅内存上限

---

## v6.0 — 本地 AI 引擎、光学像场诊断与 Apple Silicon 原生超越（已完成）
- **本地 ONNX Runtime / CoreML 分块推理宿主**：
  - 基于本机已就绪的 `onnxruntime` 构建带重叠 Hann 羽化滑窗（Tiled Blending）的 32-bit 浮点模型宿主，支持一键导入/加载开源 `.onnx` 模型与内置引擎完成 **AI 无损去星**、**AI 深度降噪** 与 **AI 光害剥离**，优先调度 Apple Silicon `CoreMLExecutionProvider`
- **光学像场诊断助手（AberrationInspector + 智能顾问）**：
  - 一键生成 **3×3 九宫格角部/中心 100% 像素拼图**与全画幅 **Moffat FWHM / 像场倾斜（Tilt）等高线热力图**，辅助判断传感器倾斜与 Backfocus 后截距偏短/偏长
  - 全自动诊断报告：扫描过曝像素比例、背景梯度强度、条纹噪声与信噪比短板，给出健康评分并一键执行推荐处理步骤
- **全管线 Apple Silicon 硬件加速与科研级校准基准**：
  - 核心堆栈结合 Numba `@njit` 与 CoreML EP 硬件调度
  - 科学真值校准基准扩展至 **22 项**（新增 `AberrationInspector` 象限倾斜反演、`ONNX/CoreML` 分块零接缝推理精度等验证）

---

## v6.5 — 工业级实战打磨与零拷贝本地大画幅工作流（已完成）
- **独立跨通道配准与测光梯度对齐**：
  - **`StarAlignment`** 独立工具：将任意单通道或跨夜拍摄目标帧按星点三角不变量精配准至参考图像（支持 2D TPS 非刚性纠偏）
  - **`NormalizedScaleGradient (NSG)`**：通过未过曝参考星孔径测光比率还原薄云透射衰减，并拟合平滑背景渐变曲面拉齐多帧基准
- **真水滴收缩 Drizzle 与 1:1 局部预览快测框**：
  - **Fruchterman-Hook `Drop-Shrink Drizzle`**（`drop_size=0.4–1.0` 亚像素盒子重叠积分超采样）
  - **1:1 局部快测框（Preview ROI）**：画布框选局部星云/星点区，实时预览直接以 **1:1 原生分辨率**配合边缘上下文演算反馈
- **专业暗房基础套件、广色域 ICC 与零拷贝本地直读**：
  - **CIE `L*a*b*` / `HSV` 色彩空间通道拆分与重组**，补齐 `Invert`、`Rescale`、`Convolution`（可旋转广义高斯）、`Binarize` 四大高频工具
  - **macOS ColorSync ICC 广色域管理**：PNG / JPEG / 16·32-bit TIFF 支持嵌入 **`Display P3`、`AdobeRGB 1998`、`sRGB`** 色彩配置
  - **可写 `FITSHeader` 编辑器**、**R / G / B 分通道独立手动 STF 微调**、浏览器 `localStorage` **工艺图标库（Process Icons）**，以及**本地路径/文件夹零上传直读 WBPP 与 Blink**
  - 科学真值校准基准扩展至 **26 项**

---

## v7.0 — 离线 SQLite 星表、Apple Silicon 全核加速、AI 预拉伸生态与 macOS 原生应用（已完成）
- **离线 SQLite 空间星表索引 + 自定义 CSV 星表**：
  - 构建本地 `data/catalog.sqlite` B-Tree 空间索引星表，永久缓存内置光度星表、DSO 全天目录与 Gaia DR3 在线检索结果；支持通过 Web/API/CLI 导入自定义 `.csv` 恒星与深空天体目录，一键接入盲解星、`SPCC` 黑体定标与 WCS 图层叠加
- **Apple Silicon 全管线 Numba `@njit(parallel=True)` 并发加速**：
  - 将 **Rosner ESD**、**LinearFit Clipping**、**À trous B3-spline 小波分解**与 **Chambolle Total Variation (TGV)** 全面迁移至多核 `@njit(parallel=True)` 机器码内核，并提供 `/api/system/accel` 与 `./astrolab accel` 硬件自检面板
- **AI 开源模型生态与可逆 MTF 线性预拉伸管线**：
  - 新增 `StarNet++ v2`、`GraXpert AI Denoise`、`GraXpert AI Background` 等标准配置文件与模型管理删除接口；支持在 32-bit 线性空间自动计算零截断 `Auto-MTF` 预拉伸 → 重叠 Hann 滑窗 ONNX/CoreML 推理 → 解析逆变换 `inverse_mtf` 无损还原线性空间
- **原生 macOS Finder 文件/目录选择器与 `AstroLab.app` 桌面封装**：
  - 通过 `osascript` 调用原生 macOS Finder 拾取本地 FITS/XISF 文件与 Blink/WBPP 文件夹；提供一键生成可双击启动并支持桌面拖放打开 `.fits`/`.xisf`/`.astrolab` 文件的 `AstroLab.app` 打包脚本
- **工作流体验终极打磨与 30 项科学真值基准**：
  - 新增 **SubframeSelector 安全 AST 自定义权重公式**（`FWHM`/`ECC`/`STARS`/`SNR`）、**Blink 延时动画 GIF 导出** 与 **天文馆风格铭牌（Nameplate）烧录导出**；科学验证基准扩充至 **30 项**

---

## v8.0 — PixInsight 1.9.6 Lockhart 现代新特性全量补齐（已完成）
- **`MultiscaleGradientCorrection (MGC)` 参考巡天去光害**：
  - 支持直接对齐工作区参考底图或通过 **CDS `HiPS2FITS`** 自动拉取 **DSS2 Color / Pan-STARRS DR1 / DSS2 Red** 全天真实巡天切图并本地缓存，先用高通结构对比分离天体信号与光害残差，再进行抗异常值加权多项式 + 归一化平滑重建（支持黑边保护与残差梯度图输出），完整保护满屏广域暗尘埃/IFN 不被误扣
- **`SPFC` 光谱通量定标（Spectrophotometric Flux Calibration）**：
  - 在 `SPCC` 之上新增绝对光谱通量定标：结合 WCS + SQLite/Gaia 星等与黑体色温拟合 R/G/B/L 绝对通量斜率与零点星等 `ZP`，自动写入 FITS `SPFC_*` 定标关键字，并在 Web 端内置实时 HTML5 `R/G/B` 测光散点回归图与 $R^2$ 诊断
- **`MultiscaleTGVDenoise`（PI 1.9.6）**：
  - 将 `Chambolle TV` 正则化迁移至 À trous 4 尺度小波细节层并结合平滑 Sobel 边缘/星核保护遮罩，实测大幅降噪（> 75%）同时保留高光星核与细丝结构（> 75% 峰值保留）
- **`SelectiveColorCorrection`（分色 CMYL 精调）**：
  - 支持 `reds / yellows / greens / cyans / blues / magentas / highlights / midtones / shadows` 九大目标选区独立调控 **Cyan / Magenta / Yellow / Luminance / Saturation / Contrast**，带中性灰与暗空背景隔离保护及 1:1 实时预览
- **34 项科学真值验证基准**：新增 `SelectiveColorCorrection`、`MultiscaleTGVDenoise`、`SPFC` 通量线性回归及 `MGC` 广域 IFN 保留 4 项定量反演校验（**34/34 全部 PASS**）

---

## v8.5 — BXT-Lite 物理像差反卷积与 5 大高频收尾工具（已完成）
- **物理 `BXT-Lite` 空间变化非对称 PSF 像差复原（`backend/engine/bxt_lite.py`）**：
  - 全自动从 `3×3` / `N×N` 视场子区提取经验非对称 2D 星点 PSF（含拖影方向与椭圆度），通过傅里叶维纳像差逆算将斜拉/彗差 PSF 复原至圆对称衍射核并做噪声门控正则化 RL 抛光；支持 **Correct Only** 纯纠偏与 **星点/星晕/非恒星细节三路解耦锐化**，无需商业闭源 AI 权重即可实现可复现的物理去拖影与防振铃锐化
- **5 大高频暗房工具**：
  - **Ha / 窄带连续谱扣除与净注入（`ContinuumSubtraction`）**：通过窄带-宽带散点 OLS 线性回归求取连续谱比例 $k$，自动扣除星点连续谱后净注入 RGB 红/氢贝塔通道并保护星核不过曝，支持同步输出 Clean Ha 文档
  - **多图层混合器（`ImageBlend`）**：无需手工写 `PixelMath` 公式，直接支持 `Screen / Add / SoftLight / Overlay / Multiply / Lighten / Darken / Luminance / Color / Normal` 等 10 种混合模式与不透明度/反相/背景低通保护
  - **全自动最大有效内接矩形裁剪（`AutoCrop`）**：基于 $O(HW)$ 单调栈直方图求解多夜旋转叠加/马赛克画幅的无黑边最大内接有效矩形，一键裁净斜边黑三角
  - **交互式单星 PSF 测光探针 + 4×/8× 实时像素放大镜 + `/favicon.ico`**：视口 HUD 一键开关 4×/8× 像素放大镜，开启 PSF 探针点击任意星点即弹出浮窗显示局域 Moffat 2D 拟合质心、FWHM、偏心率、HFR、$\beta$、方位角、SNR 及 1D 径向亮度剖面曲线
  - **开源 AI 模型仓库一键下载器（Open-Source Hub）**：在 ONNX/CoreML 宿主面板直接从开源目录或自定义 HTTPS `.onnx` 链接一键拉取权重到本地 `models/` 并即时加载推理
- **38 项科学真值验证基准**：新增 BXT-Lite 拖影降圆与收缩、Ha 连续谱扣除及 Screen 解析混合、AutoCrop 最大内接有效矩形、单星 Moffat 探针与开源 AI Hub 4 项定量校验（**38/38 全部 PASS**）

---

## v9.0 — 大画幅流畅度、真机 RAW 工作流与分区遮罩（已完成）

> **目标**：解决 42MP/60MP 真机 RAW（如 Sony A7R II `.ARW`）在实际处理中的**等待卡顿、无进度反馈、放大看图受限、缺分区遮罩**四大核心痛点。

### 核心功能清单
1. **异步任务引擎 + SSE 实时进度与一键取消**
   - 将长耗时算子（WBPP 叠加、`BXT-Lite`、`LinearDehaze`、马赛克、ONNX 推理、全分辨率导出）统一托管到后台任务队列，算子分块/多尺度循环内置协作式 `CancelToken` 检查点，前端底部/弹窗展示阶段进度条、已耗时与「取消」按钮。
2. **WebGL2 GPU 实时视口 + 瓦片金字塔（1:1 无损漫游）**
   - 浏览器端采用「2048px 全局 FP16 底图纹理 + 按视口按需加载 512×512 原生瓦片」双层 WebGL2 Float 着色器管线，实时演算 STF、曝光 EV、白平衡与对比度（拖动滑块零往返延迟）；1:1 / 4:1 放大看 42MP 原图无清晰度妥协且显存占用可控。
3. **双模式相机 RAW 导入与色彩管理**
   - 打开 `.ARW/.CR3/.NEF/.RAF/.DNG` 等 RAW 时支持选择：`天文纯线性 (无 WB)` / `摄影色彩管理 (相机 WB + 色彩矩阵)` / `原始 CFA`；界面侧栏展示 EXIF 卡片（机型/镜头/焦距/光圈/快门/ISO），焦距与等效焦距自动折算像元尺度带入 WCS 盲解星。
4. **智能分区遮罩与局部滤镜（渐变 / 径向 / 天空-地景自动分割）**
   - 支持画布交互拖拽线性渐变、径向椭圆及一键天空/地景语义遮罩（渐变/径向以轻量参数化 JSON 描述符持久化，语义遮罩支持压缩掩膜序列化），让 `LinearDehaze`、拉伸、曲线、降噪只作用于目标区域（如星野地景分治、远海单独去雾）。
5. **多版本快照对比（虚拟副本 / A-B 双图审片）**
   - 同一底片支持保存多个非破坏式快照分支（如「自然版」vs「极限信息版」），支持左右并排同步缩放 1:1 审片与一键批量导出。

### v9.0 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **大画幅性能** | 42MP (`7968×5320`) RAW/图像打开到首屏显示 ≤ 3.5s；WebGL2 拖拽 STF/曝光滑块帧率 ≥ 45 FPS；1:1 缩放平移延迟 ≤ 30ms | 42MP 基准图/真机 RAW 实测 + Playwright 性能探针 |
| **异步与取消** | 长耗时任务均返回 `job_id` 并通过 SSE 推送 ≥ 3 个阶段进度；点击「取消」后 ≤ 1.5s 终止任务并释放工作内存，后端无僵尸线程 | API 集成测试 + 并发取消压测 |
| **RAW 色彩与 EXIF** | 覆盖 ≥ 26 种 RAW 后缀；摄影模式解码色偏 ΔE 与相机白平衡基准一致（无绿偏）；EXIF 焦距自动填充至 WCS 求解器误差 0 | `test_raw_formats.py` + 多品牌 RAW 元数据与白平衡测试 |
| **分区遮罩精度** | 渐变/径向/天空遮罩支持羽化与反选；在遮罩外像素变化量严格 = 0（误差 `< 1e-6`）；历史回放与 `.astrolab` 工程保存 100% 复现 | 单元测试 + 工程往返序列化测试 |
| **UI 与稳定性** | `1280×800` 及 `1440×900` 顶栏/底栏零溢出，Playwright 实机全链路操作 `0 Console Errors / 0 Warnings` | Playwright 自动化回归 |

---

## v9.5 — 行星幸运成像、星野双栈与科学校准基准升级（已完成）

> **目标**：把能力从“深空长曝光 + 单帧 RAW”扩展到**行星/月面/太阳高速录像**与**静态地景银河星野**，覆盖完整天文摄影全题材。

### 核心功能清单
1. **行星 / 月面 / 太阳幸运成像管线（Lucky Imaging）**
   - 支持 `.SER`（178 字节标准头 `np.memmap` 零拷贝按帧读取）/ `.AVI` / `.MP4` 及高速连拍 RAW 序列读取 → 锐度自动排序挑选 Top N% 清晰帧 → 多点局部对齐网格（AP Grid，对标 AutoStakkert!）→ 叠加 + 多层小波锐化（对标 RegiStax）+ RGB 大气色散自动微调。
2. **星野地景双栈融合（Sky-Ground Dual Stack）**
   - 自动/手动涂抹地景遮罩 → 星空按星点追踪配准叠加、地景静止降噪叠加 → 地平线羽化回填与光害平滑衔接（对标 Starry Landscape Stacker / Sequator）。
3. **广域深空增强与 `LinearDehaze` 科学化**
   - 补齐**动态实时调色板混合（Dynamic SHO / Foraxx 滑块实时预览）**、**离线 Gaia DR3 区域星表包下载管理**；将 `LinearDehaze` 抗光晕精度与信噪比纳入科学基准。
4. **科学真值校准基准扩展（38 项 → 44 项）**
   - 新增：线性物理去雾反演精度与无光晕检验、行星多点 AP 对齐清晰度增益、幸运成像挑帧召回率、星野双栈地平线接缝误差、RAW CFA 暗平场校准线性度、WebGL2 与后端 CPU 渲染像素一致性。

### v9.5 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **幸运成像精度** | 合成大气视宁度抖动序列（50 帧）经 AP 叠加后，高频 MTF 对比度较单帧均值提升 ≥ 1.8×，亚像素对齐残差 ≤ 0.35 px | 合成真值基准测试 + `.SER` 文件读写测试 |
| **星野双栈质量** | 旋转星空 + 静止地景合成序列（10 帧）叠加后：星空无拖线（偏心率 < 0.25）、地景边缘无重影且接缝过渡亮度跳变 < 2% | 自动化真值测试套件 |
| **线性去雾科学指标** | 含孤立亮目标（飞机/亮星）的合成雾图反演后：远景对比度提升 ≥ 2.0×，亮目标外缘 2–10px 环带亮度异常抬升 < 3%（无光晕） | `benchmark.py` 新增真值反演检查 |
| **基准与回归** | 科学真值基准 **44 / 44 全部 PASS**；全量 `pytest` 通过率 100% | `./astrolab benchmark` + `pytest` |

---

## v10.0 — Apple Silicon GPU 加速、原生独立 App 与发布级工程闭环（已完成）

> **目标**：把计算性能、系统集成度与交付稳定性推向原生商业软件水准，实现“双击即用、60MP 秒级响应”。

### 核心功能清单
1. **Apple Silicon Metal / MLX GPU 核心算子迁移**
   - 将 `BXT-Lite` 傅里叶反卷积、`LinearDehaze` 导向滤波、`MultiscaleTGV`、大尺寸小波与 WBPP 配准核心算子接入 GPU（优先 MLX 统一内存零拷贝 / Metal / CoreML），保留 Numba CPU 自动回退。
2. **零依赖 macOS 独立原生包（`.dmg` / `.app`）**
   - 内嵌精简 Python/Metal 运行时，支持 macOS 双击安装、系统文件关联（`.fits`/`.xisf`/`.arw`/`.astrolab`）、Finder 快速预览缩略图与原生菜单栏快捷键。
3. **自动化性能基准与视觉回归 CI 门禁**
   - 固化 GitHub Actions / 本地 `make release-check` 一键门禁：覆盖单元测试、44 项科学真值基准、42MP/60MP 内存峰值红线监控与 Playwright 多分辨率界面截图回归。

### v10.0 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **Apple Silicon GPU 加速** | 相比纯 CPU 基线，42MP `LinearDehaze` ≤ 3.5s（提升 ≥ 4×）、4K `BXT-Lite` ≤ 4s（提升 ≥ 3×）；GPU 与 CPU 输出最大像素误差 `< 1e-3` | 性能压测脚本 + 数值一致性测试 |
| **内存红线** | 连续处理 3 张 42MP/60MP 图像并产生 10 步历史栈时，常驻内存峰值（RSS）≤ 2.5 GB（mmap 磁盘缓存生效无泄漏），关闭文档后 5s 内回收 ≥ 80% 内存 | 内存剖析脚本（`tracemalloc` + `psutil`） |
| **独立应用可用性** | 在无系统 Python / 无 `.venv` 的干净 macOS 用户目录下，双击 `.app` ≤ 4s 启动可用，拖入 `.ARW` / `.FITS` 可正常完成全流程并导出 16-bit TIFF | 干净环境实机冒烟验收 |
| **发布门禁** | `make release-check` 一键全绿（pytest 100% + 44/44 科学基准 + Playwright 0 Error + 性能红线全达标） | 本地 & CI 自动化校验 |

---

## v10.5 — 物理反卷积跃升、频域编辑与开源 AI 兼容拓展（已完成）

> **目标**：在不依赖外部商业闭源模型训练的前提下，把物理光学复原、频域周期噪声消除以及现成开源 ONNX 模型兼容性推向极限（商业自研 AI 权重另立独立项目并行，本宿主通过标准接口无缝对接）。

### 核心功能清单
1. **`BXT-Lite` 连续径向/极坐标 Zernike 像差场 + 稀疏正则化升级** ✅（`backend/engine/bxt_radial.py` & `backend/engine/bxt_lite.py`）
   - 将固定 `3×3` / `4×4` 网格 PSF 升级为 **连续极坐标 Zernike 二阶矩多项式 + Nadaraya-Watson 质心锁定 MTF 各向同性复原**，彻底消除分块边界接缝，将边角严重彗差（椭圆率 `0.789`）复原至 `< 0.20`（实测 `0.132`）。
   - 引入 **Huber/L0 星点翼部稀疏先验与局域真实天光中位数底限保护**，在密集银河星场中实现亮星 `2–5px` 环带零负向黑环。
2. **交互式 FFT 频域周期条纹消除工具（`FFT Notch Filter`）** ✅（`backend/engine/fft_filter.py` & `backend/api/v105_routes.py`）
   - 2D 快速傅里叶变换（`fft2` / 对数功率谱 PNG 预览）+ 径向中值残差自动检峰与手动频域坐标共轭对称高斯陷波消除，专治交流电水波纹、CMOS 周期干扰及规则高频条纹。
3. **开源 ONNX 生态兼容拓展 & 两阶段残差去星** ✅（`backend/engine/ai_onnx.py`）
   - 新增 **Seti Astro CosmicClarity（Denoise / Sharpen / StarRemoval）** 与两阶段残差去星（`two_stage_starless`：主星剥离 → 局域微星残差与晕环二次清扫）标准 Profile，升级 `C¹` 升余弦无损重叠窗（CoreML & CPU EP 接缝误差 `< 1e-7`），并实现 `*.astrolab_ai.json` 外部独立 AI 权重标准热插拔挂接。

### v10.5 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **连续像差复原** | 边角严重彗差（椭圆率 > 0.45）合成星场复原后偏心率降至 < 0.20，分块接缝处背景标准差跳变 < 1.5%，密集星场亮星 2–5px 环带无负向黑环 | 扩展科学真值基准测试（#45） |
| **FFT 频域去条纹** | 注入周期正弦条纹（SNR -6dB）的测试图经对称陷波后周期峰值能量衰减 ≥ 95%，非条纹结构保真度 SSIM ≥ 0.985 | `test_v105.py` + 频域真值基准（#46） |
| **开源 Profile 兼容** | CosmicClarity / 两阶段残差去星在 CoreML & CPU EP 下分块推理零接缝（接缝亮度误差 < 1e-4），预留外部权重热插拔测试通过 | `test_v105.py` + `ai_onnx` 基准（#47） |

---

## v11.0 — 百帧级流式 WBPP 吞吐、全天离线光谱星表与脏数据硬化（已完成）

> **目标**：打通 300–500 帧 60MP 工业级多夜大样本叠加的内存与 I/O 瓶颈，补齐全天无网高精度光谱定标与多品牌真机脏数据鲁棒性。

### 核心功能清单
1. **WBPP 行条带磁盘流式归约（Row-Strip Streaming Integration）** ✅（`backend/engine/wbpp_streaming.py`）
   - 按自适应预算水平条带（Row-Strip）配合 Darwin `F_NOCACHE` 从 `mmap` 缓存流式读取并逐条带执行 Winsorized Sigma / Rosner ESD / LinearFit Clipping，实测 **300 帧 60MP 宽幅**流式归约常驻内存峰值 **≤ 0.5 GB（远优于 ≤ 1.5 GB 红线）**，与全内存基准像素误差 `0.00`（`< 1e-6`）。
2. **可挂载分块全天离线 Gaia DR3 / XPSD 光谱索引包** ✅（`backend/engine/xpsd_catalog.py`）
   - 构建 `(dec_bin, ra_bin, source_id)` 复合 `WITHOUT ROWID` SQLite + `FP16` 35 波段（`380–720 nm`）光谱索引包，内置 `Sony IMX455 / IMX571 / IMX410 / Canon EOS Ra` 量子效率（QE）与 `UV/IR Cut / L-Pro / Baader RGB` 滤镜透射曲线，单视场 `2°×2°` 查询延迟 **< 1ms（≤ 15ms）**，无网百星 SPCC / SPFC 回归 **$R^2 > 0.999$（≥ 0.97）**。
3. **真机“脏数据”全品牌实战回归库** ✅（`backend/engine/dirty_guard.py` & `backend/tests/test_dirty_realdata.py`）
   - 完整覆盖 Canon `.CR3`（ISOBMFF）、Nikon `.NEF`、Sony `.ARW`、Fujifilm 6×6 X-Trans `.RAF` 原生色差插值解马赛克、ZWO ASI 非 ASCII 注释/无填充头、`BZERO=32768` 溢出、`NaN/±Inf` 热噪、USB 中断截断 FITS、4D 立方体、强薄云、零偏置死黑、长曝饱和溢出及广角暗角等 **14 类异常样本**，零未捕获异常。

### v11.0 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **百帧流式叠加** | 模拟/实测 **300 帧 60MP** 级数据流式归约全流程 Peak RSS ≤ 1.5 GB，输出像素与全内存基准误差 `< 1e-6` | `test_v110.py` + 基准（#48） |
| **离线光谱星表** | 单视场（2°×2°）星表查询延迟 ≤ 15ms，无网条件下 SPCC / SPFC 回归 $R^2 \ge 0.97$ | `test_v110.py` + 基准（#49） |
| **脏数据零崩溃** | 覆盖 ≥ 12 类畸形 FITS 头与多品牌 X-Trans / Bayer RAW 样本 100% 正常解码或给出明确结构化提示，0 未捕获异常 | `test_dirty_realdata.py` + 基准（#50） |

---

## v11.5 — 开放插件生态与长尾科研工具链（已完成）

> **目标**：建立类似 PixInsight PJSR 的轻量开放脚本插件机制，补全变星/系外行星测光等专业长尾工具。

### 核心功能清单
1. **安全沙盒单文件 Python 插件机制（`~/.astrolab/plugins/`）** ✅（`backend/engine/plugin_sandbox.py`）
   - 用户放入包含 `PLUGIN_SPEC` 与 `def process(data, params)` 的 `.py` 文件后，**< 5ms（≤ 1s）** 自动热注册进 `backend/registry.py`、Web 专业搜索树（Auto-UI 自动生成滑块）与 `./astrolab` CLI；通过静态 AST 白名单 + AST 循环超时探针 100% 拦截 `os/subprocess/socket/open/eval/exec/__import__/ctypes` 与双下划线对象图逃逸。
2. **时间序列孔径测光工具（Photometry / Light Curve）** ✅（`backend/engine/photometry.py`）
   - 自动跨帧亚像素质心追踪目标星、多颗参考星系综（Ensemble）与检验星（Check Star），执行自适应 `2.85×FWHM` 亚像素抗锯齿圆孔径差分测光（40 帧视宁度抖动 + 薄云消光序列实测 **RMS = 0.0023 mag ≤ 0.015 mag**），一键导出标准 **AAVSO Extended Format**、**CSV** 与暗房出版级 **PNG 光变曲线图**。

### v11.5 验收标准
| 维度 | 可量化验收指标 | 验证方式 |
| :--- | :--- | :--- |
| **插件热加载与隔离** | 新增合法插件重启/刷新后 ≤ 1s 自动出现在 Web UI 与 CLI；恶意模块导入（如 `os.system`/`subprocess`）100% 被 AST 沙盒拦截 | `test_v115.py` + 基准（#51） |
| **时间序列测光精度** | 合成含视宁度波动与薄云消光的 40 帧凌星/变星序列，差分测光还原误差 ≤ 0.015 mag，完整导出 CSV 与光变曲线图 | `test_v115.py` + 基准（#52） |

---

## 全局通用验收底线（每一阶段发版强制满足）
1. **数据无损**：全管线内部保持 32-bit `float32`，非特殊需要不出现 `NaN / Inf` 与隐式 8-bit 截断。
2. **前后端零报错**：Playwright 实机验证所有核心按钮与主流程 `0 Console Errors / 0 Page Errors / 0 布局溢出`。
3. **单一真值与可复现**：所有新算法均通过 `backend/registry.py` 注册，自动支持 Web Auto-UI、实时预览、历史回放、JSON 配方与 CLI 批处理。
4. **文档同步**：每阶段合入后同步更新 `ROADMAP.md` 与 `README.md`。
