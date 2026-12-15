PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src
.PHONY: check research smoke doctor dsce pq admission rioc resource arq resilience poea poea-v18
check:
	$(PYTHON) -m pytest -q
research:
	$(PYTHON) tools/model_check.py
	$(PYTHON) tools/graph_stress.py
	$(PYTHON) tools/continuity_model.py
	$(PYTHON) tools/dsce_model.py
smoke:
	$(PYTHON) -m c3t_cash.cli demo
	$(PYTHON) tools/lab_smoke.py
	$(PYTHON) tools/lab_smoke.py --durable
	$(PYTHON) tools/dsce_smoke.py
doctor:
	$(PYTHON) -m c3t_cash.cli doctor

dsce:
	$(PYTHON) -m pytest -q tests/test_dsce.py
	$(PYTHON) tools/dsce_model.py
	$(PYTHON) tools/dsce_smoke.py

# Requires OpenSSL/libcrypto 3.5+
pq:
	$(PYTHON) -m pytest -q tests/test_v11.py
	$(PYTHON) tools/v11_model.py
	$(PYTHON) tools/v11_network_smoke.py

admission:
	$(PYTHON) -m pytest -q tests/test_v12_admission.py
	$(PYTHON) tools/v12_admission_model.py

rioc:
	$(PYTHON) -m pytest -q tests/test_rioc.py
	$(PYTHON) tools/rioc_model.py
	$(PYTHON) -m c3t_cash.rioc_cli demo

resource:
	$(PYTHON) -m pytest -q tests/test_resource_election.py
	$(PYTHON) tools/resource_election_model.py
	$(PYTHON) -m c3t_cash.resource_cli --total 10000 --bad 2000 --seats 301

# Research only; no monetary integration
arq:
	$(PYTHON) -m pytest -q tests/test_regional_quorum.py
	$(PYTHON) tools/arq_model.py
	$(PYTHON) -m c3t_cash.arq_cli --sizes 90,4,3,3 --compromised 90,0,0,0

# Research only: conditional cost models, no monetary integration
resilience:
	$(PYTHON) -m pytest -q tests/test_resilience.py
	$(PYTHON) tools/resilience_model.py
	$(PYTHON) -m c3t_cash.resilience_cli demo

# Research only: isolated PoEA accounting, native ML-DSA and loopback gossip
poea:
	$(PYTHON) -m pytest -q tests/test_poea.py
	$(PYTHON) tools/poea_model.py
	$(PYTHON) -m c3t_cash.poea_cli demo

# Research only: conserved recycling, lineage, probation, proof gossip
poea-v18:
	$(PYTHON) -m pytest -q tests/test_poea_v18.py
	$(PYTHON) tools/poea_v18_model.py
	$(PYTHON) -m c3t_cash.poea_v18_cli demo
