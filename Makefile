.PHONY: run test benchmark app clean

run:
	./run.sh

test:
	.venv/bin/python -m pytest -v backend/tests/

benchmark:
	./astrolab benchmark

app:
	./astrolab build-app -o ./dist

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .pytest_cache
