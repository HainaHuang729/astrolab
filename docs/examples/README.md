# AstroLab 基础功能样例

[文档总览](../Documentation.md) · [函数 Wiki](../reference/README.md) · [56 项注册处理操作](Registered-Processes.md)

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

WBPP 2.x 批量校准、配准与叠加。

```sh
./astrolab stack --lights light1.fits light2.fits --method average -o work/stack.fits
```

### `auto`

一键智能批处理 (GC + SPCC/NBN + MLT + MAS)。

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

本地 ONNX Runtime / CoreML 分块滑窗 AI 推理。

```sh
./astrolab ai-run input.fits --model builtin --task starless --cpu -o work/starless.fits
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

### 导出、坐标与 WBPP 输入

下面的样例在临时目录生成输入图像，可从仓库根目录直接运行。

```sh
.venv/bin/python -m pytest -q backend/tests/test_delivery_regressions.py -k 'geometry_wcs_survives or unicode_attachment_names or wbpp_entrypoints_stream'
```

- **裁剪后导出 WCS**。样例把一颗合成星放在赤经 90°、赤纬 30°，裁剪、旋转并重新打开工程。导出的 FITS 应在新像素位置给出相同天球坐标。
- **带中文名的附件**。下载图像及工程等附件，检查响应头能还原文件名。
- **WBPP 批处理**。样例生成亮场和暗场，分别通过本地目录、上传、异步任务和 CLI 叠加。读取输出 FITS，像素乘以 `WBPPFSCL` 后应等于输入亮场减去暗场。

[示例输入、操作与断言](../../backend/tests/test_delivery_regressions.py)

| 功能 | 最小操作 | 验证入口 |
| --- | --- | --- |
| 文件导入、线性预览、像素探针与历史 | 导入 FITS 或 RAW 的副本，打开 Auto-STF 并检查像素探针；应用一次反相，再撤销。导出配方重放。 | [科学 I/O 回归](../../backend/tests/test_fits_regressions.py) |
| 蒙版、实时对比与工程文件 | 打开图像，绘制局部蒙版，做一次曲线调整并切换前后对比。导出 `.astrolab` 工程，重新打开并修改历史步骤。 | [工程往返与蒙版样例](../../backend/tests/test_v45.py) |
| 行星幸运成像 | 在行星工具载入短 SER 或 AVI，挑选并叠加清晰帧，再对叠加图使用行星小波。 | [SER/AVI 真机和合成夹具](../../backend/tests/test_v95.py) |
| 星野双栈与星点质量 | 用同一机位的星野序列，分别对齐天空和固定地景，再融合。对照 FWHM 和地景边缘。 | [双栈样例](../../backend/tests/test_v95.py) |
| 百帧流式校准、离线星表 | 先用小型数据验证条带归约；加载离线星表后，用带 WCS 的星场检查是否可以查询定标星。 | [流式和 XPSD 样例](../../backend/tests/test_v110.py) |
| 插件与差分测光 | 运行上面的测光演示导出 CSV。用所链接的最小插件和测试目录检查注册入口。 | [插件与测光样例](../../backend/tests/test_v115.py) |
| 延迟、GPU 与打包 | 在 Apple Silicon 上运行 `make release-check`。报告包含性能、内存、界面和本地构建结果。 | [CI 发布门禁](../../.github/workflows/release-check.yml) |

### 42MP 图像打开、历史与去雾

下面的测试在内存中生成单色、RGB 与 7968×5320 合成图像。可在 Apple Silicon 上从仓库根目录运行。

```sh
.venv/bin/python -m pytest -q backend/tests/test_v90.py backend/tests/test_v10.py -k 'striped_open or 42mp_large or gpu_parity_42mp or dehaze_parallel_rows'
```

安装项目依赖（含 Numba）时预期为六项通过。打开 42MP RGB 图像时，Auto-STF 和宽 2048 像素的 RGBA16F 首图应在 3.5 秒内完成，512×512 原始瓦片请求应在 30 毫秒内返回。修改当前像素后，原始历史仍保留打开时的值。去雾样例检查 42MP 处理时间不超过 3.5 秒，像素误差小于 0.001，并在奇数尺寸的灰度和 RGB 图像上核对并行分块的边缘像素。

### 校准帧与测光零点的可复现实例

从仓库根目录准备一组新目录中的合成 FITS 文件。

```sh
d=$(mktemp -d)
.venv/bin/python examples/measurement_inputs.py "$d"
./astrolab photometry "$d"/stars*.fits --target 20,45 --comps 70,45 --csv "$d/relative.csv"
./astrolab photometry "$d"/stars*.fits --target 20,45 --comps 70,45 --comp-mags 10 --comp-label C1 --name SYNTHETIC --obscode TEST --chart TESTCHART --aavso "$d/test-report.txt"
```

两颗合成星等亮。第一条测光命令的 CSV 给出 `Mag=0.00000`、`MagnitudeType=differential`，量的是目标相对参考星总流量的星等差。第二条给参考星设置 10 等零点，报告给出 `10.0000`、`MTYPE=STD`、`CNAME=C1` 和 `CHART=TESTCHART`。示例中的观测者和星表编号只标识合成数据。真实观测请填写实际的观测者代码、序列表编号及参考星标识。使用多颗参考星导出 AAVSO 时，另用 `--check x,y --check-label ID` 提供独立检验星。缺少星表零点时请求 `--aavso` 会返回错误。

```sh
./astrolab stack --lights "$d/light.fits" --darks "$d/dark.fits" --no-align --no-cosmetic --equal-weights --method average -o "$d/master.fits"
.venv/bin/python -c 'from astropy.io import fits; import sys; print(fits.getdata(sys.argv[1]).mean())' "$d/master.fits"
./astrolab stack --lights "$d/light.fits" --darks "$d/other-dark.fits" -o "$d/bad-master.fits"
```

相同尺寸的亮场和暗场产生均值为 `0.375` 的主帧。最后一条刻意使用 16×16 暗场配 32×32 亮场，会列出不匹配的尺寸并以状态 1 退出。偏置场、平场和暗平场同样需要与亮场的像素网格和通道一致。
