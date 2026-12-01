# AstroLab · 32-bit linear astrophotography and scientific calibration

AstroLab is a macOS astrophotography workbench with FITS and RAW ingest, image stacking, a non-destructive process history, astrometry, local model inference and scientific calibration. The CLI reuses the same processing registry.

## Documentation

- [Basic examples by feature](examples/README.md)
- [Function Wiki and source references](reference/README.md)
- [中文首页](../README.md)
- [English readme](../README_EN.md)
- [路线图](../ROADMAP.md)
- [macOS 下载](https://github.com/HainaHuang729/astrolab/releases)

## Common questions

### 如何批量应用同一个处理流程？

在工作台导出 JSON 配方，然后使用 astrolab process 在新目录运行。CLI 会在写入前检查整批输出路径。

### 怎样验证发布版的科学精度？

运行 astrolab benchmark 获取科学真值和门槛。Apple Silicon 发布检查还包含浏览器、内存和应用打包验证。

## Versioned references

Examples and function signatures follow this branch. Open the same path under the release tag when working with an installed release.
