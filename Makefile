.PHONY: run test benchmark verify-v90 perf-gate macos-app app release-check release-check-60mp clean

run:
	./run.sh

test:
	.venv/bin/python -m pytest -v backend/tests/

benchmark:
	./astrolab benchmark

verify-v90:
	.venv/bin/python -m pytest -v backend/tests/test_v90.py backend/tests/test_raw_formats.py
	./astrolab benchmark

perf-gate:
	.venv/bin/python -c "import json; from backend.engine.gpu_metal import verify_gpu_cpu_parity_and_speedup; from backend.engine.memory_guard import run_memory_redline_stress_test; print(json.dumps({'gpu': verify_gpu_cpu_parity_and_speedup(True), 'memory_42mp': run_memory_redline_stress_test(42, 3, 10)}, indent=2, ensure_ascii=False))"

macos-app:
	bash macos_app/build_macos_app.sh

app: macos-app

release-check:
	.venv/bin/python scripts/release_check.py --megapixels 42

release-check-60mp:
	.venv/bin/python scripts/release_check.py --megapixels 60

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .pytest_cache
