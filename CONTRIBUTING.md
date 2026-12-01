# Contributing to AstroLab

Thank you for helping improve **AstroLab**!

## Development Setup

```bash
git clone https://github.com/HainaHuang729/astrolab.git
cd astrolab
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh
```

## Verification Gates

Before opening a Pull Request, please verify all automated gates pass:

```bash
# Full pytest suite + 52 scientific ground-truth benchmarks + GPU/Memory redline + UI contract
make release-check
```

If you are touching RAW or FITS decoding, also run the real-world multi-brand stress check:

```bash
.venv/bin/python scripts/realworld_stress_test.py
```

## Adding a Processing Tool

1. Implement your pure 32-bit `float32` kernel in `backend/engine/`.
2. Register `ProcessSpec` + `ParamSpec` in `backend/registry.py` (this automatically wires the Web Auto-UI, Live Preview, JSON Recipes, and `./astrolab` CLI).
3. Add UI taxonomy placement in `frontend/js/process_catalog.js`.
4. Add unit + API tests in `backend/tests/` and a quantitative ground-truth check in `backend/engine/benchmark.py` if applicable.

## Writing Custom Plugins (`~/.astrolab/plugins/`)

Single-file Python plugins placed in `~/.astrolab/plugins/*.py` with `PLUGIN_SPEC` and `def process(data, params)` are hot-loaded into the Pro workspace and CLI automatically inside an AST-validated sandbox.
