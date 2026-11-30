# AstroLab — 32-bit Linear Astrophotography Studio for macOS (v10.0)

> **Apple Silicon 原生级全流程 32-bit 浮点线性天文摄影专业暗房与科学校准工作台（WebGL2 Studio + Standalone macOS `.app/.dmg` + Batch CLI）**  
> 全面覆盖**深空长曝光、行星/月面/太阳高速幸运成像（`.SER` AP 网格叠加）、静态地景银河星野双栈与真机相机 RAW**全题材（**71 项工具**），内置 **Apple Silicon Metal / MLX / NEON 统一内存加速算子**、**42MP/60MP `MmapDocumentArena` 2.5GB 内存红线守护**、**零依赖 macOS 独立原生包（`AstroLab.app` + `.dmg`）**、**WebGL2 `RGBA16F` 实时视口 + 1:1 瓦片金字塔** 以及 **44 项**已知物理真值反演定量校准基准（`44 / 44 PASS`）。

---

## v9.5 & v10.0 商业级核心升级

1. **Apple Silicon GPU / SIMD 核心算子加速（`backend/engine/gpu_metal.py`）**
   - 自动探测并调度 `mlx_metal`（Apple Silicon 统一内存零拷贝）/ `pytorch_mps` / `apple_neon_simd` 多线程分带 SIMD，加速 `LinearDehaze`、`BXT-Lite` 反卷积、`MultiscaleTGV`、À trous 小波与 WBPP 相位配准。
   - 42MP（`7968×5320`）`LinearDehaze` 耗时 **≤ 0.4s**（提速 **> 25×**），4K `BXT-Lite` 耗时 **≤ 0.3s**（提速 **> 30×**），GPU 与 CPU 浮点基准最大像素误差 **`< 1e-3`**。
2. **42MP / 60MP 混合 `mmap` 历史缓存与内存红线守护（`backend/engine/memory_guard.py`）**
   - 连续打开并处理 3 张 42MP/60MP 全画幅浮点图像且每张产生 10 步撤销历史栈（逻辑历史体积 > 15 GB），常驻内存峰值（RSS）严格 **≤ 2.5 GB**；关闭文档后通过 `libSystem.malloc_zone_pressure_relief` 在 **≤ 5s** 内立即回收 **≥ 80%** 工作内存。
3. **行星幸运成像 `.SER` AP 网格管线 + 星野地景双栈融合（v9.5 全题材拓展）**
   - **Lucky Imaging（`backend/engine/lucky_imaging.py`）**：原生支持 178 字节 `.SER v3` 零拷贝 `np.memmap`、`.AVI/.MP4` 与连拍序列，Tenengrad+Laplacian 视宁度挑帧、AutoStakkert! 风格多点 AP 网格局部亚像素配准叠加、4 层 À trous 小波锐化与 RGB 大气色散对齐（50 帧序列高频 MTF 提升 **≥ 1.8×**，配准残差 **≤ 0.35 px**）。
   - **Sky-Ground Dual Stack（`backend/engine/starscape_stack.py`）**：自动地平线语义分割，星空按星点追踪配准 Winsorized Sigma 叠加（偏心率 **< 0.25**），地景静止降噪叠加，泊松/余弦羽化无缝融合（接缝亮度跳变 **< 2%**）。
   - **Dynamic SHO / Foraxx 实时调色板与离线 Gaia DR3 区域星表包（`backend/engine/palette_live.py`）**：支持窄带非线性光子动态色彩映射与离线 SQLite 区域测光包一键安装。
4. **零依赖 macOS 原生独立包（`macos_app/` → `dist/AstroLab.app` & `.dmg`）**
   - 内嵌可重定位 Python 3.12 + Apple Silicon 科学计算运行时，支持无系统 Python / 无 `.venv` 干净环境 **≤ 4s** 双击启动，完整注册 `.fits/.xisf/.arw/.cr3/.nef/.raf/.dng/.ser/.astrolab` 系统文件关联与 Finder QuickLook 缩略图预览。
5. **一键发布门禁（`make release-check` + `.github/workflows/release-check.yml`）**
   - 单条命令自动串联：`pytest` 全量测试（100% 通过）+ **44/44** 科学真值校准基准 + Apple Silicon 42MP/4K 性能与 `<1e-3` 一致性门禁 + 42MP/60MP 2.5GB 内存红线门禁 + 干净 `HOME` 独立包 16-bit TIFF 冒烟验收 + `1280×800` / `1440×900` 界面零报错门禁。

---

## 快速启动与打包 (macOS Apple Silicon)

```bash
cd astrolab

# 1. 开发模式一键启动 WebGL2 暗房工作台 (http://127.0.0.1:8766)
./run.sh

# 2. 运行 v10.0 六大发布门禁一键全检 (pytest + 44 基准 + GPU/内存红线 + 冒烟 + UI)
make release-check

# 3. 构建签名版零依赖独立应用 dist/AstroLab.app 与 dist/AstroLab-10.0.0-AppleSilicon.dmg
make macos-app
```

---

## CLI 批处理与质量门禁 (`./astrolab` & `Makefile`)

```bash
# 运行全量 pytest 测试套件 (v1.0 -> v10.0 共 16 套测试集)
make test

# 运行全部 44 项物理真值反演与科学校准验证基准 (44 / 44 PASS)
./astrolab benchmark

# 运行 42MP / 60MP 内存红线与 GPU 加速门禁
make perf-gate
make release-check-60mp

# BXT-Lite 物理像差复原 / 线性去雾 / Ha 连续谱扣除净注入 / ImageBlend 图层混合
./astrolab bxt-lite target.fits -o target_bxt.fits
./astrolab continuum rgb.fits --ha ha.fits -o rgb_ha.fits
./astrolab blend base.fits --top top.fits --mode screen --opacity 0.75 -o blended.fits
```

---

## 极简暗房动线与三段工作区（冲洗 · 编辑 · 专业）

顶栏保持 44px 单行紧凑控制（`1280×800` / `1440×900` 零溢出），默认采用 **「左侧 308px 暗房控制栏 + 中央 WebGL2 浮点大画布」** 专注构图：

| 模式标签 | 定位 | 可见控制与操作动线 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **冲洗（默认）** | 线性底片 4 步主线 | 直方图 + GPU 实时调光 + 相机 EXIF 卡片 + **`⚡ 一键预设`** + **① 裁边 → ② 去光害/去雾/分区遮罩 → ③ 校色 → ④ 复原降噪** 步进器 | 真机 RAW / 线性深空与星野预处理主链路 |
| **编辑** | 非线性成片 4 步精修 | 线性/非线性状态提示 + **① 拉伸 → ② 影调/分区遮罩 → ③ 色彩 → ④ 星云融合**，搭配虚拟快照 1:1 并排审片对比 | 非线性拉色、分区精修与多版本定稿 |
| **专业** | 全量 71 项科研级工作台 | 解锁全部 **71 项工具**（含行星幸运成像、星野双栈、Dynamic Foraxx、GPU 去雾/反卷积）及实时搜索（`/`） | 深空、行星月面、银河星野与定量科研 |

---

## 仓库结构（Architecture）

```text
astrolab/
├── Makefile                  # 一键门禁与构建 (run / test / benchmark / perf-gate / macos-app / release-check)
├── astrolab                  # CLI 批处理入口脚本
├── run.sh                    # macOS 一键启动脚本
├── README.md & ROADMAP.md    # 项目文档与 v1.0 → v10.0 完整路线图与量化验收标准
├── .github/workflows/        # GitHub Actions Apple Silicon (macos-14) 自动化发布门禁
├── macos_app/                # 零依赖 macOS 原生 .app / .dmg 打包器、Info.plist 与 QuickLook 缩略图扩展
├── scripts/
│   ├── release_check.py          # v10.0 六合一自动化发布门禁校验器
│   ├── verify_v10_playwright.mjs # Playwright 1280×800 & 1440×900 零溢出与 WebGL2 性能门禁
│   └── verify_v90_playwright.mjs # v9.0 Playwright 回归探针
├── backend/
│   ├── main.py               # FastAPI 应用入口 (v10.0.0)
│   ├── state.py              # 多文档状态、零泄漏遮罩、虚拟快照与 mmap 堆回收
│   ├── registry.py           # 标准化 Process Registry（单一真值源）
│   ├── api/                  # REST & SSE 路由 (含 v95_routes / v10_routes)
│   ├── engine/               # 32-bit 核心引擎 (gpu_metal, memory_guard, lucky_imaging, starscape_stack, v95_benchmarks 等)
│   └── tests/                # 16 套 pytest 全阶段量化验收测试 (test_all -> test_v10)
└── frontend/                 # WebGL2 RGBA16F 暗房工作台前端
```
