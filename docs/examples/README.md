# AstroLab 基础功能样例

[文档总览](../Documentation.md) · [函数 Wiki](../reference/README.md) · [60 项注册处理操作](Registered-Processes.md)

从仓库根目录运行。按 [README](../../README.md) 建立 `.venv`。涉及实际图像的命令使用自己的数据副本，并将结果写到新的 `work/` 目录。配准与拼接输入应共享同一星场，HDR 输入需为已对齐的不同曝光，光谱定标使用带有效 WCS 的星场。

```sh
mkdir -p work
printf '%s\n' '{"steps":[{"op":"invert","params":{}}]}' > work/invert.json
```

## 命令行功能

### `info`

查看单张图像元数据与星点质量。

```sh
./astrolab info input.fits
```

### `inspect`

批量评估文件夹/多张亮场质量 (FWHM / 拉线 / 噪声)。

```sh
./astrolab inspect light1.fits light2.fits
```

### `stack`

WBPP 3.0 批量校准、配准与叠加。

```sh
./astrolab stack --lights light1.fits light2.fits --method average -o work/stack.fits
```

### `auto`

一键智能批处理 (GC + SPCC/NBN + MLT + MAS，或 `nightscape_milkyway` 银河广角预设)。

```sh
./astrolab auto input.fits --preset broadband_nebula -o work/auto.fits
```

### `process`

使用 Web 导出的配方 JSON 批量处理图像。

```sh
./astrolab process input.fits --recipe work/invert.json -o work/recipe.fits
```

### `convert`

批量格式转换 (支持可选自动 STF 拉伸)。

```sh
./astrolab convert input.fits --to tiff32 -o work/converted
```

### `serve`

启动 AstroLab 本地 Web 工作台。

```sh
./astrolab serve
```

### `list-ops`

列出所有标准化处理操作与参数默认值。

```sh
./astrolab list-ops
```

### `run`

对单张或整文件夹图像执行指定处理操作。

```sh
./astrolab run invert input.fits -o work/invert.fits
```

### `benchmark`

运行 52 项科学真值验证基准。

```sh
./astrolab benchmark -o work/benchmark.json
```

### `solve`

天体测量 WCS 解算与四星盲解并写入 FITS WCS 头。

```sh
./astrolab solve field.fits --object M42 --scale 1.5 -o work/solved.fits
```

### `mosaic`

多面板星野重叠配准与无缝马赛克拼接。

```sh
./astrolab mosaic panel1.fits panel2.fits -o work/mosaic.fits
```

### `hdr`

HDRComposition 多曝光高动态范围线性融合。

```sh
./astrolab hdr long.fits short.fits -o work/hdr.fits
```

### `comet`

CometAlignment 移动彗星与静止背景星场分离叠加。

```sh
./astrolab comet frame1.fits frame2.fits --start 20,24 --end 25,26 -o work/comet.fits
```

### `deband`

CanonBandingReduction / CMOS 传感器条纹降噪。

```sh
./astrolab deband input.fits --direction horizontal -o work/deband.fits
```

### `diagnose`

光学像场 3×3 诊断、Tilt 热力图与智能处理建议。

```sh
./astrolab diagnose field.fits --heatmap work/tilt.png
```

### `ai-run`

本地 ONNX Runtime / CoreML 分块滑窗 AI 推理（支持 OpenAstroAI `v1.2.0` 的 `denoise`、`starsep`、`deconv` 预设、线性自动归一化、`--cond` 条件控制、预拉伸/低 SNR 域警告，以及 `--stars-out` 可逆星点层导出）。省略 `--tile` / `--overlap` 时自动沿用 Profile 推荐分块配置。

```sh
./astrolab ai-run input.fits --profile openastroai_denoise --cond 1.0 0.65 -o work/denoised.fits
./astrolab ai-run input.fits --profile openastroai_starsep --stars-out work/stars.fits -o work/starless.fits
./astrolab ai-run input.fits --profile openastroai_deconv -o work/deconv.fits
```

### `ai-models`

查看、下载并 SHA-256 校验 OpenAstroAI `v1.2.0` 与预置 ONNX 模型。

```sh
./astrolab ai-models list
./astrolab ai-models download --all-openastroai
```

### `star-separate` 与 `star-recombine`

传统多尺度抠洞分离 `starless` / `stars` 双图层，以及 Screen 混合合并。

```sh
./astrolab star-separate input.fits --starless work/starless.fits --stars work/stars.fits
./astrolab star-recombine --starless work/starless.fits --stars work/stars.fits --strength 0.9 -o work/recombined.fits
```

### `nightscape`

广角星野地景多帧合成（`composite`：跟踪天空 + 静止地景 + 可选主体帧）与三脚架天地分离双叠加（`dual-stack`）。

```sh
./astrolab nightscape composite --sky sky.fits --ground ground.fits -o work/nightscape.fits
./astrolab nightscape dual-stack frame1.fits frame2.fits -o work/dual.fits
```

### `lucky`

行星幸运成像（支持 `.ser` / `.avi` / `.mp4` 视频或图像序列，自动挑选高锐度帧并用 AP 多点对齐叠加 + 小波锐化）。

```sh
./astrolab lucky capture.ser --keep 0.30 --ap-size 40 -o work/planet.fits
```

### `align`

独立 StarAlignment 跨通道对齐配准。

```sh
./astrolab align target.fits --ref ref.fits -o work/aligned.fits
```

### `nsg`

NormalizedScaleGradient 恒星测光梯度对齐。

```sh
./astrolab nsg target.fits --ref ref.fits -o work/nsg.fits
```

### `drizzle`

真水滴收缩 Drop-Shrink Sub-pixel Drizzle 超采样叠加。

```sh
./astrolab drizzle frame1.fits frame2.fits --scale 2 --drop 0.7 -o work/drizzle.fits
```

### `catalog`

离线 SQLite 星表管理与自定义 CSV 导入/锥形检索。

```sh
./astrolab catalog cone --ra 83.82 --dec -5.39 --radius 2 --limit 5
```

### `accel`

查看 Apple Silicon Numba 并行与 CoreML 加速引擎状态。

```sh
./astrolab accel
```

### `build-app`

打包生成可双击启动与拖放打开文件的 macOS AstroLab.app。

```sh
./astrolab build-app -o work/app
```

### `spfc`

SPFC 光谱通量定标并写入 FITS SPFC 定标关键字。

```sh
./astrolab spfc field.fits --white-ref G2V -o work/spfc.fits
```

### `mgc`

MultiscaleGradientCorrection 参考巡天/参考底图去光害。

```sh
./astrolab mgc field.fits --ref ref.fits -o work/mgc.fits
```

### `bxt-lite`

BXT-Lite 经验 2D PSF 光学像差修复与星云解耦反卷积。

```sh
./astrolab bxt-lite field.fits --correct-only -o work/bxt.fits
```

### `continuum`

Ha 连续谱扣除与星系/星云红区增强融合。

```sh
./astrolab continuum rgb.fits --ha ha.fits -o work/ha-blend.fits
```

### `blend`

ImageBlend 多混合模式 32-bit 图像融合。

```sh
./astrolab blend base.fits --top top.fits --mode screen -o work/blend.fits
```

### `plugins`

扫描并管理 ~/.astrolab/plugins 安全沙盒插件。

```sh
./astrolab plugins --dir work/plugins
```

### `photometry`

跨帧差分孔径时间序列测光与 AAVSO/CSV 光变曲线导出。

```sh
./astrolab photometry --demo --csv work/light-curve.csv
```

## 原生和 Web 工作台

| 功能 | 最小操作 | 验证入口 |
| --- | --- | --- |
| 文件导入、线性预览、像素探针与历史 | 导入 FITS 或 RAW 的副本，打开 Auto-STF 并检查像素探针；应用一次反相，再撤销。导出配方重放。 | [科学 I/O 回归](../../backend/tests/test_fits_regressions.py) |
| 蒙版、实时对比与工程文件 | 打开图像，绘制局部蒙版，做一次曲线调整并切换前后对比。导出 `.astrolab` 工程，重新打开并修改历史步骤。 | [工程往返与蒙版样例](../../backend/tests/test_v45.py) |
| 行星幸运成像 | 在行星工具载入短 SER 或 AVI，挑选并叠加清晰帧，再对叠加图使用行星小波。 | [SER/AVI 真机和合成夹具](../../backend/tests/test_v95.py) |
| 星野双栈与星点质量 | 用同一机位的星野序列，分别对齐天空和固定地景，再融合。对照 FWHM 和地景边缘。 | [双栈样例](../../backend/tests/test_v95.py) |
| 百帧流式校准、离线星表 | 先用小型数据验证条带归约；加载离线星表后，用带 WCS 的星场检查是否可以查询定标星。 | [流式和 XPSD 样例](../../backend/tests/test_v110.py) |
| 插件与差分测光 | 运行上面的测光演示导出 CSV。用所链接的最小插件和测试目录检查注册入口。 | [插件与测光样例](../../backend/tests/test_v115.py) |
| 延迟、GPU 与打包 | 在 Apple Silicon 上运行 `make release-check`。报告包含性能、内存、界面和本地构建结果。 | [CI 发布门禁](../../.github/workflows/release-check.yml) |
