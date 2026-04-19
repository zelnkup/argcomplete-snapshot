UV := uv

.PHONY: sync fmt lint typecheck test check pre-commit benchmark clean

sync:
	$(UV) sync

fmt:
	$(UV) run ruff format

lint:
	$(UV) run ruff check --fix

typecheck:
	$(UV) run mypy

test:
	$(UV) run pytest

check: lint typecheck test

pre-commit:
	$(UV) run pre-commit run --all-files

benchmark:
	$(UV) run --group bench python -m benchmarks.run

clean:
	rm -rf .coverage .mypy_cache .pytest_cache .ruff_cache htmlcov
