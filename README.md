# AstroLab — 32-bit Linear Astrophotography Studio for macOS

> **全流程 32-bit 浮点线性天文摄影后期与科学校准工作台（Web Studio + macOS App + Batch CLI）**  
> 全面对标 **PixInsight 1.9.6 (Lockhart)** 核心工具矩阵（含 **BXT-Lite 物理空间 PSF 像差修复**、**MGC 参考巡天去光害**、**SPFC/SPCC**、**MultiscaleTGVDenoise**、**SelectiveColor**、**Ha 连续谱扣除与注入**、**ImageBlend**、**AutoCrop**），内置 **38 项**已知物理真值反演定量校准基准，支持离线 SQLite 空间星表、开源 `.onnx` 模型仓一键下载、Apple Silicon CoreML / ONNX 可逆 MTF 预拉伸推理与全管线 Numba `@njit(parallel=True)` 多核加速。

---

## 核心特性总览 (v1.0 → v8.5)

### 1. 科学 I/O、广色域管理与大画幅磁盘缓存
- 支持读写 **FITS (16/32-bit，含可写 `FITSHeader` 编辑器)、XISF 1.0 (含 zlib 压缩)、TIFF (16/32-bit)、相机 RAW (`rawpy`)、PNG/JPEG**。
- **macOS ColorSync ICC 广色域**：导出 PNG / JPEG / TIFF 支持嵌入 **Display P3 / AdobeRGB 1998 / sRGB** ICC Profile。
- **Disk-Backed `mmap` 历史缓存 + 零上传直读**：非活动历史快照自动零拷贝落盘至 `np.memmap`；支持直接输入 macOS 本地文件/文件夹路径原地做 WBPP 与 Blink，以及保存跨会话复用**桌面工艺图标（Process Icons）**。

### 2. WBPP 3.0 校准、配准与高精度叠加
- **物理校准**：Bias / Master Dark（含 **Dark Optimization** 自动热缩放求解）/ Flat / FlatDark / Output Pedestal 防黑场截断 / 坏像素热噪修复 / `LinearDefectDetection` 坏列坏行定位修复。
- **质量挑片与去中心化对齐**：SubframeSelector 定量统计 **FWHM、Eccentricity 拉线率、`PSFSignalWeight`** 与交互式散点挑片；**Blink** 快捷键闪烁对比。
- **配准与异常剔除**：三角形几何不变量 `cKDTree` + `RANSAC` 亚像素配准、**2D TPS 非刚性镜头畸变配准**、**CFA Bayer Drizzle 2x 超采样**、Winsorized Sigma Clipping（Numba `@njit` 并行）、Rosner **ESD**、**LinearFit Clipping** 及 `LocalNormalization`。

### 3. PixInsight 1.8 / 1.9.x 全家桶核心算法矩阵
- **线性阶段**：`GradientCorrection` (多尺度免选点去光害)、`ABE` / `DBE`（画布交互 TPS）、**`SPCC`**（全天 161 颗光度星表 $B-V$ 黑体校准 + 传感器 QE）、`BackgroundNeutralization`、`ColorCalibration`、`LinearFit`、`ChannelMatch`（亚像素大气色散配准）、`CanonBandingReduction / DeBanding`（CMOS 条纹去噪）。
- **锐化与降噪**：`DynamicPSF`、**`3×3` 椭圆 Moffat ($\beta$) 空间变化反卷积**、`MLT` 小波降噪、`MMT` 无振铃中值降噪、`TGVDenoise`、`ACDNR`、`UnsharpMask`、`DarkStructureEnhance`、32-bit 星点/星云无损分离与 Screen 回填、`CloneStamp` 32-bit 浮点修补。
- **非线性与调色**：PixInsight 同款 `MTF(m, x)` Auto-STF（联动/独立 + 手动滑杆 + 1x/4x/16x 缩放直方图）、`GHS`、`MAS`（多尺度自适应拉伸）、`MaskedStretch`、`Arcsinh`、`HDRMT`、`LHE`、`ExponentialTransformation` (PIP/SMI)、`NBN` (SHO/HOO/HSO/Foraxx)、`SCNR`、`CorrectMagentaStars`、`ColorSaturation`、安全 AST `PixelMath`。
- **蒙版与高阶专项**：`StarMask`、`RangeSelection`、`ColorMask`、**`GAME` 画布拖拽椭圆蒙版**、**`HDRComposition`**（多曝光线性斜率无缝融合）、**`CometAlignment`**（移动彗星与静止星场双路分离叠加）、**`DynamicAlignment`**（相似/仿射/单应/TPS 控制点配准）、泊松梯度域 **多面板马赛克无缝拼接**。

### 4. 天体测量、光学像场诊断与本地 AI 引擎
- **全天多星表盲解与畸变建模**：内置 110 个 **Messier** + 65 个 **Caldwell/NGC** + 35 个 **Sharpless HII** + 25 个 **Barnard 暗星云** + 161 颗全天光度定标星（含真实长短轴与方位角 PA），支持 **4 星几何哈希无提示盲解星**、**2 阶 TAN-SIP 畸变拟合**、`WCS Reproject`、Gaia DR3 TAP 查询、画布 **WCS 角距测量尺** 与星图烧录导出。
- **光学像场诊断（v6.0）**：一键生成 **3×3 像场九宫格** 100% 像素拼图、全画幅 **Moffat FWHM / Sensor Tilt 热力图** 与传感器倾斜/后截距偏短偏长智能诊断及一键推荐。
- **本地 ONNX Runtime / CoreML 分块推理宿主（v6.0）**：支持 Hann 羽化重叠滑窗在 32-bit 浮点空间运行自定义 `.onnx` 模型或内置分块任务（去星/降噪/去光害），优先调度 Apple Silicon `CoreMLExecutionProvider`。

---

## 快速启动 (macOS)

```bash
cd astrolab
./run.sh
```

脚本会自动检测/创建 `.venv`、安装 `requirements.txt` 依赖，在 `http://127.0.0.1:8766` 启动服务并打开浏览器工作台。

---

## CLI 批处理工具 (`./astrolab`)

```bash
# 运行 38 项物理真值反演与科学校准验证基准
./astrolab benchmark

# BXT-Lite 物理像差复原 / Ha 连续谱扣除净注入 / ImageBlend 图层混合
./astrolab bxt-lite target.fits -o target_bxt.fits
./astrolab continuum rgb.fits --ha ha.fits -o rgb_ha.fits
./astrolab blend base.fits --top top.fits --mode screen --opacity 0.75 -o blended.fits

# PI 1.9.6 MGC 参考巡天去光害 / SPFC 光谱通量定标
./astrolab mgc target.fits --survey dss2_color -o target_mgc.fits
./astrolab spfc target.fits --white-ref G2V -o target_spfc.fits

# 查看 Apple Silicon Numba 并行线程与 CoreML 状态 / 生成双击 AstroLab.app
./astrolab accel
./astrolab build-app -o ./dist

# 离线 SQLite 空间星表状态、自定义 CSV 导入与锥形检索
./astrolab catalog stats
./astrolab catalog import ./my_stars.csv --name custom --kind stars
./astrolab catalog cone --ra 83.82 --dec -5.39 --radius 1.5

# 带线性可逆 MTF 预拉伸的 ONNX AI 推理
./astrolab ai-run master.fits --profile starnet_v2 --pre-stretch -o starless.fits

# 查看所有 44 个标准化处理操作与参数默认值
./astrolab list-ops

# 独立跨通道配准 / NSG 测光对齐 / 真水滴收缩 Drizzle / 嵌入 P3 ICC 导出
./astrolab align Ha.fits --ref L.fits --tps -o Ha_aligned.fits
./astrolab nsg night2.fits --ref night1.fits -o night2_nsg.fits
./astrolab drizzle sub_*.fits --scale 2 --drop 0.65 -o drizzle2x.fits
./astrolab convert master.fits --to png --stf --icc display_p3 -o ./out/

# WBPP 批量校准与 ESD / TPS 畸变配准叠加
./astrolab stack --lights ./lights/*.fits --darks ./darks/*.fits --method esd --tps-distort -o master.fits

# 盲解星 + 2 阶 TAN-SIP 畸变拟合
./astrolab solve ./master.fits --blind --sip -o solved.fits

# 泊松梯度域多面板马赛克拼接
./astrolab mosaic panel1.fits panel2.fits --blend poisson -o mosaic.fits

# 多曝光 HDR 融合 / 移动彗星分离 / CMOS 去条纹
./astrolab hdr long.fits short.fits -o hdr_master.fits
./astrolab comet sub_*.fits --start 92,145 --end 156,109 -o comet_combined.fits
./astrolab deband sub_01.fits --direction horizontal -o sub_01_debanded.fits

# 光学像场 3×3 诊断与 Tilt 热力图导出 / 本地 ONNX CoreML 分块推理
./astrolab diagnose master.fits --aberration ab3x3.fits --heatmap tilt.png
./astrolab ai-run master.fits --task denoise --tile 256 --overlap 32 -o master_ai.fits
```

---

## 项目结构

```text
astrolab/
├── astrolab                  # CLI 入口脚本
├── run.sh                    # macOS 一键启动脚本
├── requirements.txt          # Python 依赖声明
├── ROADMAP.md                # v1.0 → v6.0 演进路线图
├── backend/
│   ├── main.py               # FastAPI 应用入口
│   ├── state.py              # 多文档状态与 Disk-Backed mmap 缓存管理
│   ├── registry.py           # 标准化 Process Registry（驱动 UI / Live Preview / CLI）
│   ├── cli.py                # 批处理 CLI 子命令集合
│   ├── api/                  # REST API 路由 (documents / processes / stacking / tools)
│   ├── engine/               # 核心 32-bit 天文算法引擎 (WCS, WBPP, PSF, HDR, AI ONNX 等)
│   └── tests/                # 8 套 pytest 单元测试与端到端基准测试
└── frontend/
    ├── index.html            # Darkroom 暗房 UI 骨架
    ├── styles.css            # 适配 1280px+ 的专业深色主题样式
    └── js/                   # 模块化视口、WCS 矢量覆盖、直方图、曲线、WBPP、Blink 挑片
```

## 测试运行

```bash
.venv/bin/python -m pytest -v backend/tests/
```
