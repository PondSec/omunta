PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src
.PHONY: check research smoke doctor
check:
	$(PYTHON) -m pytest -q
research:
	$(PYTHON) tools/model_check.py
	$(PYTHON) tools/graph_stress.py
smoke:
	$(PYTHON) -m c3t_cash.cli demo
	$(PYTHON) tools/lab_smoke.py
doctor:
	$(PYTHON) -m c3t_cash.cli doctor
