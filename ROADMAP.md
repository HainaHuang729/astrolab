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
