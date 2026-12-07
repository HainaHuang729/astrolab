# AstroLab 注册处理操作样例

[更多功能样例](README.md) · [函数 Wiki](../reference/README.md)

运行单个命令或将操作名改为 `all`。样例生成固定的合成星场，对 CFA 使用二维数据，并为标记类操作提供必要参数。命令输出结果形状和类型。可附加 `--output-dir work/outputs` 生成 FITS 文件。

- [样例源码](../../examples/process_registry_demo.py)
- [处理注册表](../../backend/registry.py)

## 几何裁剪 / 旋转 / Binning · `geometry`

归一化裁剪黑边、旋转构图或整数倍 Binning 合并像素提升信噪比。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py geometry
```

## LinearFit 线性通道拟合 · `linear_fit`

线性阶段将 RGB 三通道背景与亮星基准对齐到参考通道，常用于去强烈色偏。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py linear_fit
```

## GC 多尺度去光害 · `gradient_correction`

无需手动选点，自动识别星点与星云结构并剥离城市光害梯度。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py gradient_correction
```

## ABE 自动背景提取 · `abe`

用低阶二维多项式拟合大尺度天光梯度。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py abe
```

## DBE 交互背景提取 · `dbe`

在画布暗空区域点击放置采样点，避开星云与亮星后进行 TPS 曲面扣除。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py dbe
```

## SPCC 光谱色彩校准 · `spcc`

检测视场未饱和恒星孔径光度并中和天光，还原真实的星色与星云色彩。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py spcc
```

## SPFC 光谱通量定标 · `spfc`

基于 Gaia/SQLite 星表星等拟合各通道绝对光谱通量比例并写入 FITS SPFC 定标系数。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py spfc
```

## 背景中和 · `background_neutralization`

将 R/G/B 暗空背景中位数对齐为中性灰黑。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py background_neutralization
```

## 传统色彩校准 · `color_calibration`

自动背景中和并基于亮星白点参考进行通道增益平衡。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py color_calibration
```

## NBN 窄带标准化 · `nbn`

自动均衡偏弱的 OIII/SII 与强 Ha 信号，支持 SHO/HOO/Foraxx 色板。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py nbn
```

## SCNR 去绿噪 · `scnr`

快速消除暗部或窄带合成中多余的绿色偏色噪点。

分类为「背景与色彩 (线性)」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py scnr
```

## 色彩饱和度 (ColorSaturation) · `color_saturation`

按色相区间精准提升红(Ha)/金(SII)/青(OIII)/蓝星点饱和度，并自动保护暗空不产生彩噪。

分类为「背景与色彩 (线性)」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py color_saturation
```

## SelectiveColor 分色精调 · `selective_color`

PixInsight 1.9.x 同款按红/黄/绿/青/蓝/品红及亮暗调区单独调控 CMY 偏色、明度、饱和度与对比度。

分类为「背景与色彩 (线性)」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py selective_color
```

## MAS 多尺度自适应拉伸 · `mas`

一键式自适应多尺度拉伸，提亮暗弱星云同时保护高亮核心与星色。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py mas
```

## MaskedStretch 蒙版保护拉伸 · `masked_stretch`

通过多轮迭代反亮度蒙版拉伸，显著抑制亮星膨胀同时均匀拉出暗弱背景星云。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py masked_stretch
```

## 直方图变换 (MTF) · `histogram`

经典黑场/中间调/白场 MTF 永久拉伸。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py histogram
```

## 曲线变换 (Curves) · `curves`

自由调整对比度 (RGB/K)、亮度 (L) 或饱和度 (S) 样条曲线。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py curves
```

## Arcsinh 保色拉伸 · `arcsinh`

保留恒星与星云原始色彩比率的经典双曲正弦拉伸。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py arcsinh
```

## 广义双曲拉伸 (GHS) · `ghs`

精细控制对称枢轴 SP 与暗部/高光保护区间。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py ghs
```

## HDR 多尺度压缩 · `hdrmt`

压缩星系/星云明亮核心动态范围，凸显隐藏暗尘埃带。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py hdrmt
```

## 局部对比度增强 · `lhe`

局部直方图均衡化，增强星云丝状纹理对比度。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py lhe
```

## MLT 多尺度小波降噪 · `mlt`

在 À trous 小波空间按尺度抑制背景噪点，避免涂抹星点细节。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py mlt
```

## MMT 多尺度中值降噪 · `mmt`

使用多尺度中值滤波器分解细节并降噪，彻底避免亮星周围出现黑色振铃圈。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py mmt
```

## TGV 保边降噪 · `tgv_denoise`

全变分保边平滑算法，显著消除色彩斑块噪点同时保持星云边缘锐利。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py tgv_denoise
```

## MultiscaleTGV 多尺度保边降噪 · `multiscale_tgv`

多尺度小波域 TGV 正则化平滑 + Sobel 边缘锁定保护，大尺度平滑暗场且毫发毕现保留星核与细丝。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py multiscale_tgv
```

## DynamicPSF 自动反卷积 · `dynamic_psf_deconv`

自动采样视场恒星拟合当前实测 PSF (FWHM/2.355)，比手动猜半径更准确安全。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py dynamic_psf_deconv
```

## Richardson-Lucy 反卷积 · `deconvolution`

手动指定高斯 PSF 半径执行 Richardson-Lucy 光学反卷积锐化。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py deconvolution
```

## UnsharpMask 非锐化掩膜 · `unsharp_mask`

带暗空噪声阈值保护的高斯 USM 锐化，适合非线性阶段提炼星云纹理。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py unsharp_mask
```

## 星点缩星 · `star_reduction`

用形态学星点蒙版收敛过大的星点直径，让星云主体更突出。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py star_reduction
```

## 坏点/热噪修复 · `cosmetic_correction`

剔除单帧中的孤立热噪与冷噪像素。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py cosmetic_correction
```

## Bayer 解拜耳 · `debayer`

将单色 Bayer 原始帧转换为 RGB 彩色图像。

分类为「几何与通道」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py debayer
```

## ChannelMatch 通道对齐 · `channel_match`

亚像素对齐 R/B 通道至 G 通道，消除大气色散或折射镜红蓝边缘错位。

分类为「背景与色彩 (线性)」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py channel_match
```

## 品红星点校正 · `correct_magenta_stars`

利用反相 SCNR 快速去除窄带 SHO 或彩色合成星点周边的品红色光晕。

分类为「背景与色彩 (线性)」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py correct_magenta_stars
```

## DarkStructureEnhance 暗尘埃增强 · `dark_structure_enhance`

在不压暗亮星与高亮核心的前提下，增强发射星云中的暗星云与尘埃带立体反差。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py dark_structure_enhance
```

## MorphologicalTransformation 形态学 · `morphological_transform`

通过腐蚀/膨胀/开闭或中值圆核微调星点尺寸与去除微小孤立噪点。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py morphological_transform
```

## ACDNR 自适应降噪 · `acdnr`

亮度与色度分离的保边自适应降噪，内置亮度倒数保护遮罩防止涂抹星云细节。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py acdnr
```

## 3×3 Moffat 空间变化反卷积 · `spatially_variant_deconv`

基于 2D 椭圆 Moffat(β) 模型分 3×3 子域实测 PSF，针对视场中心与边角不同像差独立执行 RL 反卷积。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py spatially_variant_deconv
```

## Canon/CMOS 条纹去噪 · `debanding`

消除单反与 CMOS 传感器行/列方向固定条纹底噪 (Band Noise)，保留星云梯度与星点高光。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py debanding
```

## LinearDefect 坏列/坏行修复 · `linear_defect`

基于横向/纵向中值剖面 MAD 自动定位异常坏列或热像素条纹列，并邻域线性插值修复。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py linear_defect
```

## ExponentialTransform 暗晕提亮 · `exp_transform`

PixInsight 指数增强 (PIP/SMI)，温和拉出极暗分子云与星系外晕同时防止核心过曝。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py exp_transform
```

## Invert 图像反相 · `invert`

32-bit 浮点反相 (1 - x)，常用于负片检视暗弱 IFN 分子云或星系外流。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py invert
```

## FFT 频域周期条纹消除 · `fft_notch`

基于 2D rfft2 对数功率谱自动检测周期性异常频峰（交流电水波纹/CMOS 规则干扰/条纹），执行共轭对称高斯陷波消除。

分类为「预处理与坏点」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py fft_notch
```

## BXT-Lite 物理像差修复反卷积 · `bxt_lite`

基于视场分区真实 2D 经验非对称 PSF 自动修复边角彗差/像散/导星拉线，并解耦独立锐化星点(压晕)与星云细丝(防黑环)。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py bxt_lite
```

## BXT-Lite 连续极坐标 Zernike 复原 · `bxt_radial`

v10.5 连续极坐标 Zernike 二阶矩 PSF 多项式 + Nadaraya-Watson 质心锁定 + L0/Huber 防黑环稀疏反卷积，消除分块接缝与严重边角彗差。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py bxt_radial
```

## LinearDehaze 线性物理去雾 · `linear_dehaze`

在线性光学空间执行暗通道先验(DCP) + 快速导向滤波大气散射反演，联合曝光恢复、暗角补偿与抗光晕局部微反差，适合大雾/远景/RAW 底片信息提取。

分类为「背景与色彩校准」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py linear_dehaze
```

## AutoCrop 自动有效区裁边 · `auto_crop`

自动求解多夜旋转叠加/马赛克后的最大无黑边内接有效矩形，一键裁净斜边黑三角。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py auto_crop
```

## Rescale 动态范围归一化 · `rescale`

将像素区间线性拉伸映射至 [0.0, 1.0]，消除余量浪费或低对比度蒙版。

分类为「拉伸与动态范围」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py rescale
```

## Convolution 椭圆高斯卷积 · `convolution`

支持倾角与形状因子的广义二维高斯平滑核，常用于蒙版羽化与底噪模糊。

分类为「降噪、星云分离与锐化」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py convolution
```

## Binarize 二值化阈值 · `binarize`

按设定线性阈值将图像或蒙版硬切分为 0.0 / 1.0。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py binarize
```

## CloneStamp 32-bit 仿制图章 · `clone_stamp`

32-bit 线性空间仿制图章交互修补。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py clone_stamp
```

## PixelMath 像素数学 · `pixelmath`

安全像素表达式计算。

分类为「几何与通道」，处理阶段为 `utility`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py pixelmath
```

## Dynamic SHO / Foraxx 动态窄带混色 · `dynamic_palette`

实时连续调节 SII / Ha / OIII 通道权重与 Foraxx 非线性幂次，支持高光软压缩与 SCNR 去绿。

分类为「背景与色彩校准」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py dynamic_palette
```

## RegiStax 行星四层小波锐化 · `planetary_wavelet`

4 尺度二进高斯小波细节增益 + 首层噪声门限抑制 + RGB 大气色散自动亚像素微调，专为木星/土星/月面设计。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py planetary_wavelet
```

## LinearDehaze (Apple Silicon 极速金字塔) · `gpu_dehaze_fast`

Apple Silicon Metal / 分条 NEON SIMD 多尺度快速导向滤波物理去雾，42MP 大画幅秒级完成且亮星零光晕。

分类为「背景与色彩校准」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py gpu_dehaze_fast
```

## BXT-Lite (Apple Silicon 极速反卷积) · `gpu_bxt_fast`

Apple Silicon Metal FFT / 分离核 SIMD 阻尼 Richardson-Lucy 光学反卷积，4K 图像亚秒级完成。

分类为「降噪、星云分离与锐化」，处理阶段为 `linear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py gpu_bxt_fast
```

## 广角去紫/蓝边 (Defringe) · `widefield_defringe`

抑制大光圈广角镜头星周的蓝紫/品红轴向色差与高饱和艳蓝球差晕，同时自动保护真实 Hα 红区与凉蓝夜空。

分类为「背景与色彩 (线性)」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py widefield_defringe
```

## 边角星点圆化 (EdgeRound) · `round_edge_stars`

自动识别四边与四角彗差/像散拖尾，在星点质心重建对称圆形点源星像，不损伤中心星场。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py round_edge_stars
```

## 按星等减星 (StarThin) · `thin_faint_stars`

按局部星等峰值选择性压薄暗弱背景碎星，保留明亮主星与星座骨架，让银河星云更干净通透。

分类为「降噪、星云分离与锐化」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py thin_faint_stars
```

## Orton 梦幻柔光 · `orton_dream_glow`

双尺度 Screen 柔雾氛围叠加去色亮星 Pro-Mist 光晕，提升银河星野的通透朦胧感。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py orton_dream_glow
```

## 固化 STF 拉伸 · `stf_bake`

将自动屏幕传输函数永久应用到像素矩阵。

分类为「拉伸与动态范围」，处理阶段为 `nonlinear`。

```sh
PYTHONPATH=. .venv/bin/python examples/process_registry_demo.py stf_bake
```
