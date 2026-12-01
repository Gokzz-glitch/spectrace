PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: demo install test eval fixtures docker clean

$(BIN)/python:
	$(PY) -m venv $(VENV)
	$(BIN)/pip install -q -r requirements-dev.txt

install: $(BIN)/python

demo: install            ## local web UI on http://localhost:8000
	$(BIN)/python -m spectrace serve

test: install
	$(BIN)/python -m pytest -q

eval: install            ## re-score fixtures and rewrite docs/eval/latest.md
	$(BIN)/python -m spectrace eval --write docs/eval/latest.md

fixtures: install
	$(BIN)/python -m spectrace fixtures

docker:
	docker compose up --build

clean:
	rm -rf $(VENV) runs .pytest_cache
