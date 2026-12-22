MAIN ?= main.py
MAP ?= maps/easy/02_simple_fork.txt
MYPY_FLAGS = --warn-return-any --warn-unused-ignores --ignore-missing-imports \
	--disallow-untyped-defs --check-untyped-defs --exclude '(^|/)\.venv/'
FLAKE8_FLAGS = --exclude .venv,__pycache__,.mypy_cache
PYTHON_MIN = 3.10

.PHONY: install run debug clean lint lint-strict

install:
	@if [ -f pyproject.toml ]; then \
		uv sync; \
	else \
		uv init --bare --python ">=$(PYTHON_MIN)" && \
		uv add regex pydantic pygame && \
		uv add --dev flake8 mypy; \
	fi

run:
	@uv run python $(MAIN) $(MAP)

debug:
	uv run python -m pdb $(MAIN) $(MAP)

clean:
	find . -path ./.venv -prune -o -type d \
		\( -name __pycache__ -o -name .mypy_cache -o -name .pytest_cache \) \
		-exec rm -rf {} +

lint:
	uv run flake8 . $(FLAKE8_FLAGS)
	uv run mypy . $(MYPY_FLAGS)

lint-strict:
	uv run flake8 . $(FLAKE8_FLAGS)
	uv run mypy . --strict --ignore-missing-imports --exclude '(^|/)\.venv/'
