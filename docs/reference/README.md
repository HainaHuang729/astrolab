# AstroLab Function Wiki

[Documentation home](../Documentation.md) · [Feature examples](../examples/README.md)

Reference entries for **1,053** named functions, methods, and native declarations in **83** first-party source files. Each entry includes a signature and source link. Descriptions quote source comments. Definitions without comments show a short implementation excerpt where available. Example and test links resolve explicit imports.

The reference includes internal helpers for contributors. Test definitions, imported fixtures, vendored dependencies, generated sources and anonymous callbacks are outside this index. A declaration and its implementation can both appear.

## Repository root

- [run.sh](modules/run.sh.md) (1)

## backend

- [backend/api/documents.py](modules/backend/api/documents.py.md) (38)
- [backend/api/downloads.py](modules/backend/api/downloads.py.md) (1)
- [backend/api/jobs.py](modules/backend/api/jobs.py.md) (16)
- [backend/api/processes.py](modules/backend/api/processes.py.md) (39)
- [backend/api/stacking.py](modules/backend/api/stacking.py.md) (6)
- [backend/api/tools.py](modules/backend/api/tools.py.md) (43)
- [backend/api/v105_routes.py](modules/backend/api/v105_routes.py.md) (5)
- [backend/api/v10_routes.py](modules/backend/api/v10_routes.py.md) (7)
- [backend/api/v110_routes.py](modules/backend/api/v110_routes.py.md) (6)
- [backend/api/v115_routes.py](modules/backend/api/v115_routes.py.md) (5)
- [backend/api/v95_routes.py](modules/backend/api/v95_routes.py.md) (9)
- [backend/cli.py](modules/backend/cli.py.md) (40)
- [backend/engine/accel.py](modules/backend/engine/accel.py.md) (12)
- [backend/engine/advanced.py](modules/backend/engine/advanced.py.md) (16)
- [backend/engine/ai_onnx.py](modules/backend/engine/ai_onnx.py.md) (21)
- [backend/engine/astrometry.py](modules/backend/engine/astrometry.py.md) (21)
- [backend/engine/background.py](modules/backend/engine/background.py.md) (9)
- [backend/engine/benchmark.py](modules/backend/engine/benchmark.py.md) (3)
- [backend/engine/bxt_lite.py](modules/backend/engine/bxt_lite.py.md) (9)
- [backend/engine/bxt_radial.py](modules/backend/engine/bxt_radial.py.md) (7)
- [backend/engine/catalog_db.py](modules/backend/engine/catalog_db.py.md) (12)
- [backend/engine/catalogs.py](modules/backend/engine/catalogs.py.md) (5)
- [backend/engine/color.py](modules/backend/engine/color.py.md) (24)
- [backend/engine/dehaze.py](modules/backend/engine/dehaze.py.md) (6)
- [backend/engine/demo.py](modules/backend/engine/demo.py.md) (1)
- [backend/engine/denoise_sharpen.py](modules/backend/engine/denoise_sharpen.py.md) (31)
- [backend/engine/diagnostics.py](modules/backend/engine/diagnostics.py.md) (7)
- [backend/engine/dirty_guard.py](modules/backend/engine/dirty_guard.py.md) (9)
- [backend/engine/fft_filter.py](modules/backend/engine/fft_filter.py.md) (5)
- [backend/engine/geometry.py](modules/backend/engine/geometry.py.md) (6)
- [backend/engine/gpu_metal.py](modules/backend/engine/gpu_metal.py.md) (11)
- [backend/engine/image_wcs.py](modules/backend/engine/image_wcs.py.md) (4)
- [backend/engine/io_handler.py](modules/backend/engine/io_handler.py.md) (24)
- [backend/engine/jobs.py](modules/backend/engine/jobs.py.md) (19)
- [backend/engine/lucky_imaging.py](modules/backend/engine/lucky_imaging.py.md) (19)
- [backend/engine/macos_native.py](modules/backend/engine/macos_native.py.md) (3)
- [backend/engine/mask.py](modules/backend/engine/mask.py.md) (9)
- [backend/engine/memory_guard.py](modules/backend/engine/memory_guard.py.md) (21)
- [backend/engine/mgc.py](modules/backend/engine/mgc.py.md) (3)
- [backend/engine/mosaic.py](modules/backend/engine/mosaic.py.md) (5)
- [backend/engine/painting.py](modules/backend/engine/painting.py.md) (1)
- [backend/engine/palette_live.py](modules/backend/engine/palette_live.py.md) (7)
- [backend/engine/photometry.py](modules/backend/engine/photometry.py.md) (8)
- [backend/engine/pipeline.py](modules/backend/engine/pipeline.py.md) (2)
- [backend/engine/pixelmath.py](modules/backend/engine/pixelmath.py.md) (6)
- [backend/engine/plugin_sandbox.py](modules/backend/engine/plugin_sandbox.py.md) (11)
- [backend/engine/preprocess.py](modules/backend/engine/preprocess.py.md) (29)
- [backend/engine/project.py](modules/backend/engine/project.py.md) (4)
- [backend/engine/pyramid.py](modules/backend/engine/pyramid.py.md) (7)
- [backend/engine/starscape_stack.py](modules/backend/engine/starscape_stack.py.md) (10)
- [backend/engine/stf.py](modules/backend/engine/stf.py.md) (9)
- [backend/engine/stretch.py](modules/backend/engine/stretch.py.md) (15)
- [backend/engine/v115_benchmarks.py](modules/backend/engine/v115_benchmarks.py.md) (2)
- [backend/engine/v95_benchmarks.py](modules/backend/engine/v95_benchmarks.py.md) (11)
- [backend/engine/wbpp_inputs.py](modules/backend/engine/wbpp_inputs.py.md) (6)
- [backend/engine/wbpp_streaming.py](modules/backend/engine/wbpp_streaming.py.md) (7)
- [backend/engine/xpsd_catalog.py](modules/backend/engine/xpsd_catalog.py.md) (11)
- [backend/main.py](modules/backend/main.py.md) (3)
- [backend/registry.py](modules/backend/registry.py.md) (27)
- [backend/state.py](modules/backend/state.py.md) (50)

## examples

- [examples/measurement_inputs.py](modules/examples/measurement_inputs.py.md) (1)
- [examples/process_registry_demo.py](modules/examples/process_registry_demo.py.md) (3)

## frontend

- [frontend/js/api.js](modules/frontend/js/api.js.md) (105)
- [frontend/js/app.js](modules/frontend/js/app.js.md) (56)
- [frontend/js/blink.js](modules/frontend/js/blink.js.md) (4)
- [frontend/js/curves.js](modules/frontend/js/curves.js.md) (7)
- [frontend/js/histogram.js](modules/frontend/js/histogram.js.md) (1)
- [frontend/js/process_catalog.js](modules/frontend/js/process_catalog.js.md) (4)
- [frontend/js/stacking.js](modules/frontend/js/stacking.js.md) (7)
- [frontend/js/store.js](modules/frontend/js/store.js.md) (3)
- [frontend/js/viewport.js](modules/frontend/js/viewport.js.md) (23)
- [frontend/js/webgl_renderer.js](modules/frontend/js/webgl_renderer.js.md) (13)

## macos_app

- [macos_app/AstroLabLauncher.m](modules/macos_app/AstroLabLauncher.m.md) (17)
- [macos_app/QuickLook/generate_ql_preview.py](modules/macos_app/QuickLook/generate_ql_preview.py.md) (1)
- [macos_app/astro_app_entry.py](modules/macos_app/astro_app_entry.py.md) (10)

## scripts

- [scripts/build_macos_app.py](modules/scripts/build_macos_app.py.md) (1)
- [scripts/generate_function_reference.py](modules/scripts/generate_function_reference.py.md) (19)
- [scripts/realworld_stress_test.py](modules/scripts/realworld_stress_test.py.md) (8)
- [scripts/release_check.py](modules/scripts/release_check.py.md) (2)
- [scripts/render_wiki_index.py](modules/scripts/render_wiki_index.py.md) (1)
- [scripts/verify_v10_playwright.mjs](modules/scripts/verify_v10_playwright.mjs.md) (2)
- [scripts/verify_v90_playwright.mjs](modules/scripts/verify_v90_playwright.mjs.md) (1)
