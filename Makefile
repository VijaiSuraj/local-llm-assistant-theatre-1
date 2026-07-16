.DEFAULT_GOAL := help
CONFIG := config.json
VENV := .venv

ifeq ($(OS),Windows_NT)
	PYTHON := $(VENV)/Scripts/python.exe
	PIP := $(VENV)/Scripts/pip.exe
	PY_BOOTSTRAP := python
else
	PYTHON := $(VENV)/bin/python
	PIP := $(VENV)/bin/pip
	PY_BOOTSTRAP := python3
endif

MODEL := $(shell $(PY_BOOTSTRAP) -c "import json;print(json.load(open('$(CONFIG)'))['model']['name'])")

.PHONY: help
help:
	@echo "Phase 1 targets: setup install model index run test clean"
	@echo "MCP targets:     mcp-up mcp-down mcp-status"
	@echo "Phase 2-4 stubs: index-full multi-agent workstation-setup multi-gpu-setup"

# ---------- Week 0: environment ----------
.PHONY: setup
setup:
	$(PY_BOOTSTRAP) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

.PHONY: install
install: setup model

.PHONY: model
model:
	ollama pull $(MODEL)
	ollama pull $(shell $(PY_BOOTSTRAP) -c "import json;print(json.load(open('$(CONFIG)'))['embeddings']['model'])")

# ---------- Week 3-4: RAG index ----------
.PHONY: index
index:
	$(PYTHON) scripts/build_index.py --config $(CONFIG)

# ---------- Week 6: MCP servers ----------
.PHONY: mcp-up
mcp-up:
	$(PYTHON) scripts/mcp_launcher.py --config $(CONFIG) --action up

.PHONY: mcp-down
mcp-down:
	$(PYTHON) scripts/mcp_launcher.py --config $(CONFIG) --action down

.PHONY: mcp-status
mcp-status:
	$(PYTHON) scripts/mcp_launcher.py --config $(CONFIG) --action status

# ---------- Week 1-7: run & test ----------
.PHONY: run
run:
	$(PYTHON) src/main.py --config $(CONFIG)

.PHONY: test
test:
	$(PYTHON) -m pytest tests/ -v

.PHONY: lint
lint:
	$(PYTHON) -m ruff check src/

.PHONY: clean
ifeq ($(OS),Windows_NT)
clean:
	if exist $(VENV) rmdir /s /q $(VENV)
	if exist data\vectorstore rmdir /s /q data\vectorstore
	if exist logs del /q logs\*.log 2>nul
	for /d /r %%d in (__pycache__) do @if exist "%%d" rmdir /s /q "%%d"
else
clean:
	rm -rf $(VENV) data/vectorstore/* logs/*.log
	find . -type d -name "__pycache__" -exec rm -rf {} +
endif

# ---------- Phase 2 stubs (local indexing at scale, multi-agent) ----------
.PHONY: index-full
index-full:
	@echo "Phase 2: not yet implemented — enable phase_flags.phase2_local_indexing in $(CONFIG) first"

.PHONY: multi-agent
multi-agent:
	@echo "Phase 2: not yet implemented — enable phase_flags.phase2_multi_agent in $(CONFIG) first"

# ---------- Phase 3 stub (dedicated workstation) ----------
.PHONY: workstation-setup
workstation-setup:
	@echo "Phase 3: not yet implemented — enable phase_flags.phase3_dedicated_workstation in $(CONFIG) first"

# ---------- Phase 4 stub (multi-GPU) ----------
.PHONY: multi-gpu-setup
multi-gpu-setup:
	@echo "Phase 4: not yet implemented — enable phase_flags.phase4_multi_gpu in $(CONFIG) first"
