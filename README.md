# AstroLab — 32-bit Linear Astrophotography & RAW Darkroom

[文档总览](docs/Documentation.md) · [函数 Wiki](docs/reference/README.md) · [基础样例](docs/examples/README.md)

> **中文** | **[English](README_EN.md)**  
> **开源协议**: [MIT License](LICENSE) · **版本**: `v11.5.0` · **平台**: macOS Apple Silicon (`.dmg` 原生包) / Linux & Windows (Web 源码模式)

**AstroLab** 是一款全流程 **32-bit 浮点线性** 天文摄影后期与相机 RAW 暗房工作台：集成了 **WBPP 3.0 多夜校准叠加、SPCC/SPFC 光谱定标、物理像差复原 (`BXT-Lite`)、2D FFT 周期条纹消除、线性物理去雾 (`LinearDehaze`)、行星 `.SER` 幸运成像、星野地景双栈** 以及 **WebGL2 `RGBA16F` 零延迟实时视口**。

![AstroLab Darkroom UI](docs/images/astrolab_darkroom_ui.png)

---

## 实拍效果：`LinearDehaze` 线性物理去雾（Sony A7R II 42MP `.ARW` 100% 局部对比）

在未做 Gamma 压缩的 32-bit 线性光强空间执行暗通道先验 + 快速导向滤波大气散射反演，从重度海雾中无光晕还原远方青州航道桥主塔、澳门天际线与降落中的波音 747 货机：

![LinearDehaze 100% Comparison](docs/images/dehaze_comparison.jpg)

---

## 快速安装与上手（30 秒开用）

### 方式一：macOS Apple Silicon 独立安装包（推荐）
1. 前往 [**GitHub Releases**](https://github.com/HainaHuang729/astrolab/releases) 下载 `AstroLab-11.5.0-AppleSilicon.dmg`。
2. 打开 `.dmg`，将 **`AstroLab.app`** 拖入 `应用程序 (Applications)` 文件夹。
3. **首次打开解除 macOS Gatekeeper 拦截**（因采用免费 Ad-hoc 签名，首次启动会提示“无法验证开发者”）：
   - **方法 A**：在 `应用程序` 中 **按住 `Control` 点击（或右键点击）`AstroLab.app` → 打开 → 再次点击“打开”**（仅需一次）。
   - **方法 B**：或在终端执行一行命令：
     ```bash
     xattr -cr /Applications/AstroLab.app && open /Applications/AstroLab.app
     ```

### 方式二：源码启动（macOS / Linux / Windows）
```bash
git clone https://github.com/HainaHuang729/astrolab.git
cd astrolab
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh
# 浏览器打开 http://127.0.0.1:8766
```

---

## 三分钟出片指南

### 场景 A：深空 FITS / XISF 全链路后期
1. **叠加校准**：点击顶栏 **`叠加`** 打开 WBPP 3.0，导入亮场 / 暗场 / 偏置 / 平场（支持 macOS 本地目录直读及 `.SER` / `CFA Drizzle` / 多滤镜自动分组）。
2. **线性冲洗（顶栏 `冲洗` 标签）**：
   - `1 裁边`（`AutoCrop` 自动净切黑边）→ `2 去光害`（`GC` 多尺度 / `MGC` 巡天参考）→ `3 校色`（`SPCC` / `SPFC` + `SCNR`）→ `4 复原降噪`（连续径向 `BXT-Lite` 像差复原 + `MLT` / `MultiscaleTGV`）。
   - 也可直接点击顶栏 **`⚡ 一键处理 ▾`** 跑完「宽带星云 / 窄带 SHO / 星系细节」预设。
3. **非线性精修（顶栏 `编辑` 标签）**：`MAS` 自适应拉伸 / `GHS` → `Curves` 曲线 / `HDRMT` / `LHE` → `SelectiveColor` 分色 → 星云分离与 `Ha` 连续谱净注入。
4. **导出**：点击右上角金色 **`导出`**，支持 16/32-bit TIFF、FITS、XISF 与 `Display P3 / AdobeRGB / sRGB` ICC 嵌入。

### 场景 B：相机 RAW（`.ARW / .CR3 / .NEF / .RAF / .DNG / .ORF`）信息提取
1. 在顶栏左上角选择解码模式：**`RAW:天文线性`**（纯线性无白平衡）、**`RAW:摄影色彩`**（保留相机白平衡）或 **`RAW:原始CFA`**。
2. 左侧自动解析相机 `EXIF`（机型 / 镜头 / 焦距 / 光圈 / 快门 / ISO / Bayer 阵列）。
3. 进入 **`冲洗 → 2 去光害 → 物理去雾 Dehaze`**，在线性空间一键拉回欠曝高光、补偿暗角并穿透灰雾。

---

## 核心能力矩阵（`v11.5.0`）

| 模块 | 核心特性 |
| :--- | :--- |
| **线性 I/O 与硬件加速** | FITS / XISF / 16·32-bit TIFF / 26 种相机 RAW（含 6×6 X-Trans）；Apple Silicon NEON/SIMD 加速（42MP Dehaze `~0.29s`，4K BXT `~0.30s`）；`mmap` 内存红线（3×42MP 峰值 `< 1 GB`） |
| **深空校准与叠加** | 300 帧 60MP 行条带磁盘流式 WBPP、Winsorized Sigma / Rosner ESD / LinearFit Clipping、`NSG` 测光梯度对齐、2× Drop-Shrink & CFA Drizzle |
| **天文测绘与星表** | 无提示 Quad-Hash + TAN-SIP 盲解星、WCS 矢量星图叠加与铭牌烧录、可挂载离线 `Gaia DR3 / XPSD` 35 波段光谱索引、时间序列差分孔径测光（AAVSO / CSV / PNG） |
| **复原、频域与扩展** | 连续径向 `BXT-Lite`、2D FFT 周期条纹陷波消除、开放安全沙盒插件目录（`~/.astrolab/plugins/*.py`）、Local ONNX/CoreML 开源模型宿主（StarNet++ v2 / GraXpert / CosmicClarity） |
| **多题材全覆盖** | 行星/月面 `.SER` 幸运成像（AP 网格叠加 + 小波锐化）、银河星野地景双栈、泊松无缝马赛克、多暴露 HDR、彗星分离 |

---

## CLI 批处理与自检门禁

```bash
# 运行全部 6 大发布门禁 (100 pytest + 52 科学基准 + GPU/内存红线 + 独立包冒烟 + UI 契约)
make release-check

# 多品牌真机 RAW & 深空 FITS 端到端压测
.venv/bin/python scripts/realworld_stress_test.py

# 命令行一键出图与批处理
./astrolab auto input.fits -o output.fits --preset broadband_nebula
./astrolab bxt-lite target.fits -o target_bxt.fits
./astrolab benchmark
```

WBPP 将中间帧暂存到磁盘。流程采用共同的 FITS 像素缩放，主图头中的 `WBPPFSCL` 记录缩放除数。
测光 CLI 读取 FITS 时间和滤镜，时间也可用 `--times-jd` 指定为曝光中点的 UTC JD，滤镜可用 `--filter` 指定。

---

## 致谢与社区参与
欢迎通过 [Issues](https://github.com/HainaHuang729/astrolab/issues) 提交 Bug 或各品牌相机 RAW / 非标 FITS 兼容样本，贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。

WBPP 会在主校准帧的尺寸或通道不匹配时报错。没有参考星表星等时，测光导出相对星等 CSV。生成标准 AAVSO 报告请指定星表零点和观测元数据。 [校准与测光示例](docs/examples/README.md#校准帧与测光零点的可复现实例)
