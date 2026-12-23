export PYGAME_HIDE_SUPPORT_PROMPT = 1

MAIN = main.py
MAP ?= maps/easy/02_simple_fork.txt
MYPY_FLAGS = --warn-return-any --warn-unused-ignores --ignore-missing-imports \
	--disallow-untyped-defs --check-untyped-defs --exclude '(^|/)\.venv/'
FLAKE8_FLAGS = --exclude .venv,__pycache__,.mypy_cache \
	--docstring-convention=google
PYTHON_MIN = 3.10


TARGETS = install run run--no-gui debug clean lint lint-strict .PHONY
BAD_TARGETS := $(filter-out $(TARGETS),$(MAKECMDGOALS))

ifneq ($(strip $(BAD_TARGETS)),)
$(error Unknown target: $(BAD_TARGETS). Allowed: $(TARGETS))
endif

.PHONY: install run run-no-gui debug lint lint-strict clean

install:
	@if [ -f pyproject.toml ]; then \
		uv sync; \
	else \
		uv init --bare --python ">=$(PYTHON_MIN)" && \
		uv add pydantic pygame && \
		uv add --dev flake8 mypy flake8-docstrings; \
	fi

run:
	@uv run python $(MAIN) $(MAP)

run--no-gui:
	@uv run python $(MAIN) $(MAP) --no-gui

debug:
	uv run python -m pdb $(MAIN) $(MAP)

clean:
	find . -path ./.venv -prune -o -type d \
		\( -name __pycache__ -o -name .mypy_cache -o -name .pytest_cache \) \
		-exec rm -rf {} +
		rm -rf .venv

lint:
	uv run flake8 . $(FLAKE8_FLAGS)
	uv run mypy . $(MYPY_FLAGS)

lint-strict:
	uv run flake8 . $(FLAKE8_FLAGS)
	uv run mypy . --strict --ignore-missing-imports --exclude '(^|/)\.venv/'
