# AstroLab — 32-bit Linear Astrophotography Studio for macOS (v11.5)

> **Apple Silicon 原生级全流程 32-bit 浮点线性天文摄影专业暗房、科研测光与开放插件工作台（WebGL2 Studio + Standalone macOS `.app/.dmg` + Batch CLI）**  
> 全面覆盖**深空长曝光、行星/月面/太阳高速幸运成像（`.SER` AP 网格叠加）、静态地景银河星野双栈、变星/系外行星差分孔径测光与全品牌真机相机 RAW（含 Fujifilm 6×6 X-Trans）**全题材（**73+ 项内置工具 + `~/.astrolab/plugins/` 热插拔生态**），内置 **连续极坐标 Zernike `BXT-Lite` 反卷积**、**2D FFT 频域对称陷波去条纹**、**300 帧 60MP 行条带磁盘流式 WBPP（Peak RSS ≤ 1.5 GB）**、**全天分块离线 Gaia DR3 / XPSD 光谱索引包**、**Apple Silicon Metal / MLX / NEON 加速算子**、**零依赖 macOS 独立原生包（`AstroLab.app`）** 以及 **52 项**已知物理真值反演定量校准基准（`52 / 52 PASS`）。

## v10.5 → v11.5 核心演进亮点

1. **物理反卷积跃升、频域编辑与开源 AI 热插拔（v10.5）**
   - **`BXT-Lite` 连续极坐标 Zernike 像差场 + L0/Huber 防黑环稀疏复原（`backend/engine/bxt_radial.py`）**：采用 KD-Tree 孤立星核曲率拟合 + Nadaraya-Watson 质心锁定连续极坐标模态 + MTF 各向同性包络逆算，边角严重彗差（椭圆率 `0.789`）复原至 **`0.132`（< 0.20）**，全视场零分块接缝且密集星场亮星 `2–5px` 环带零负向黑环。
   - **2D FFT 频域周期条纹消除（`backend/engine/fft_filter.py`）**：对数功率谱可视化 + 自动/交互共轭对称高斯陷波，SNR `-6 dB` 周期干扰能量衰减 **≥ 95%**，非条纹星云结构保真 **`SSIM ≥ 0.985`**。
   - **开源 ONNX 生态与外部权重热插拔（`backend/engine/ai_onnx.py`）**：内置 Seti Astro `CosmicClarity`（Denoise / Sharpen / StarRemoval）与 `two_stage_starless` 两阶段残差去星 Profile，`C¹` 升余弦分块接缝误差 **`< 1e-7`**，支持 `*.astrolab_ai.json` 外部模型包热插拔。

2. **百帧 60MP 流式 WBPP、全天离线 XPSD 光谱包与脏数据硬化（v11.0）**
   - **WBPP 行条带磁盘流式归约（`backend/engine/wbpp_streaming.py`）**：按水平条带从 `mmap`（配合 macOS `F_NOCACHE`）流式执行 Winsorized Sigma / Rosner ESD / LinearFit Clipping，**300 帧 60MP 级数据叠加 Peak RSS ≤ 0.5 GB（红线 ≤ 1.5 GB）**，与全内存基准像素误差 **`< 1e-6`**。
   - **可挂载分块全天离线 Gaia DR3 / XPSD 光谱索引包（`backend/engine/xpsd_catalog.py`）**：内置 `Sony IMX455 / IMX571 / IMX410 / Canon EOS Ra` QE 与滤镜透射曲线，单视场 `2°×2°` 检索 **< 1ms（≤ 15ms）**，无网百星 SPCC / SPFC 定标 **$R^2 > 0.999$（≥ 0.97）**。
   - **14 类真机“脏数据”全品牌硬化（`backend/engine/dirty_guard.py`）**：覆盖 Canon `.CR3`、Nikon `.NEF`、Sony `.ARW`、Fujifilm 6×6 X-Trans `.RAF` 原生解马赛克、ZWO 非 ASCII 头、`BZERO=32768`、`NaN/±Inf`、USB 中断截断 FITS、强薄云、零偏置死黑及长曝溢出，**0 未捕获异常**。

3. **AST 安全沙盒插件生态与时间序列孔径测光（v11.5）**
   - **安全沙盒单文件 Python 插件（`~/.astrolab/plugins/`，`backend/engine/plugin_sandbox.py`）**：放入带 `PLUGIN_SPEC` 的 `.py` 文件即在 **< 5ms（≤ 1s）** 自动注册进 `Process Registry`、Web Auto-UI 滑块面板与 `./astrolab` CLI；静态 AST 白名单 + 循环超时探针 **100% 拦截** `os/subprocess/socket/open/eval/exec/__import__/ctypes` 及双下划线逃逸。
   - **时间序列差分孔径测光（`backend/engine/photometry.py`）**：跨帧亚像素质心追踪目标变星、参考星系综与检验星，自适应 `2.85×FWHM` 孔径抵消视宁度抖动与薄云消光（40 帧凌星序列 **RMS = 0.0023 mag ≤ 0.015 mag**），一键导出 **AAVSO Extended Format**、**CSV** 与 **PNG 光变曲线图**。

## 快速启动与打包 (macOS Apple Silicon)

```bash
cd astrolab

# 1. 开发模式一键启动 WebGL2 暗房工作台 (http://127.0.0.1:8766)
./run.sh

# 2. 运行 v11.5 六大发布门禁一键全检 (pytest + 52/52 科学基准 + GPU/内存红线 + 冒烟 + UI)
make release-check

# 3. 构建签名版零依赖独立应用 dist/AstroLab.app 与安装包
make macos-app
```

## CLI 批处理与科研工具链 (`./astrolab` & `Makefile`)

```bash
# 运行全量 pytest 测试套件 (v1.0 -> v11.5 共 20 套测试集)
make test

# 运行全部 52 项物理真值反演与科学校准验证基准 (52 / 52 PASS)
./astrolab benchmark

# 扫描/重载 ~/.astrolab/plugins 安全沙盒插件并直接执行插件算子
./astrolab plugins --reload
./astrolab list-ops

# 运行 40 帧系外行星凌星差分孔径测光并导出 AAVSO / CSV / PNG 光变曲线
./astrolab photometry --demo --csv transit.csv --aavso transit_aavso.txt --plot transit.png

# 运行连续极坐标 Zernike BXT-Lite 反卷积与 2D FFT 频域陷波去条纹
./astrolab run bxt_radial target.fits -p sharpen_stars=0.5 -o target_bxt_radial.fits
./astrolab run fft_notch striped.fits -p auto_detect=true -o clean_fft.fits
```

## 仓库结构（Architecture）

```text
astrolab/
├── Makefile                  # 一键门禁与构建 (run / test / benchmark / perf-gate / macos-app / release-check)
├── astrolab                  # CLI 批处理入口脚本 (含 plugins / photometry / benchmark 等子命令)
├── run.sh                    # macOS 一键启动脚本
├── README.md & ROADMAP.md    # 项目文档与 v1.0 → v11.5 完整路线图与量化验收标准
├── macos_app/                # 零依赖 macOS 原生 .app / .dmg 打包器 (v11.5.0)、Info.plist 与 QuickLook
├── scripts/
│   ├── release_check.py          # v11.5 六合一自动化发布门禁校验器 (52/52 基准)
│   └── verify_v10_playwright.mjs # Playwright 1280×800 & 1440×900 零溢出与 WebGL2 性能门禁
├── backend/
│   ├── main.py               # FastAPI 应用入口 (v11.5.0)
│   ├── registry.py           # 标准化 Process Registry（单一真值源 + 插件自动热同步）
│   ├── api/                  # REST & SSE 路由 (含 v95 / v10 / v105 / v110 / v115_routes)
│   ├── engine/               # 32-bit 核心引擎 (bxt_radial, fft_filter, wbpp_streaming, xpsd_catalog, dirty_guard, plugin_sandbox, photometry 等)
│   └── tests/                # 20 套 pytest 全阶段量化验收测试 (test_all -> test_v115 & test_dirty_realdata)
└── frontend/                 # WebGL2 RGBA16F 暗房工作台前端 (v11.5)
```
