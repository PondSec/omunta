PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src
.PHONY: check research smoke doctor dsce pq admission rioc resource arq resilience poea poea-v18 \
        v19 v19-test v19-e2e v19-tla v19-interop v19-image v19-devnet v19-compose v19-release v20-test \
        todo-check todo-update todo-diff todo-hook todo-test whitepaper site-preview

# ---------------------------------------------------------------- TODO.md (TODO-001)
# Single authoritative task list; rules in CONTRIBUTING.md. BASE defaults to dev.
BASE ?= dev
todo-check:
	$(PYTHON) tools/todo/todo_check.py check

todo-update:
	$(PYTHON) tools/todo/todo_check.py generate

todo-diff:
	$(PYTHON) tools/todo/todo_check.py diff --base $(BASE)

todo-hook:
	sh tools/todo/install_hook.sh

todo-test:
	$(PYTHON) -m pytest -q tests/todo

# ---------------------------------------------------------------- v0.19
v19: v19-test v19-e2e

v20-test:
	$(PYTHON) -m pytest -q tests/v20

v19-test:
	$(PYTHON) -m pytest -q tests/v19

v19-e2e:
	$(PYTHON) tools/v19/e2e_acceptance.py --report e2e-acceptance.md

v19-tla:
	research/v19/tla/run_tlc.sh

v19-interop: v19-image
	docker run --rm -i -v $(CURDIR)/tools/v19:/t:ro --entrypoint python omunta:0.19 /t/pq_interop.py emit | $(PYTHON) tools/v19/pq_interop.py check
	$(PYTHON) tools/v19/pq_interop.py emit | docker run --rm -i -v $(CURDIR)/tools/v19:/t:ro --entrypoint python omunta:0.19 /t/pq_interop.py check

v19-image:
	docker build -f docker/Dockerfile -t omunta:0.19 .

v19-devnet: v19-image
	docker compose up -d --no-build

v19-compose:
	$(PYTHON) tools/v19/gen_compose.py --sizes 4 > docker-compose.yml
	$(PYTHON) tools/v19/gen_compose.py --sizes 4,4,4,4 --full-nodes 2 --context .. > docker/compose.16-guardians.yml

v19-release:
	$(PYTHON) tools/v19/release.py --out release-artifacts

# ------------------------------------------------- whitepaper and website (DOC-002, WEB-001)
whitepaper:
	$(PYTHON) tools/whitepaper/build.py
site-preview:
	$(PYTHON) -m http.server -d site 8000

# ------------------------------------------------- historical research (v0.9–v0.18)
check:
	$(PYTHON) -m pytest -q tests --ignore=tests/v19
research:
	$(PYTHON) tools/model_check.py
	$(PYTHON) tools/graph_stress.py
	$(PYTHON) tools/continuity_model.py
	$(PYTHON) tools/dsce_model.py
smoke:
	$(PYTHON) -m omunta_legacy.cli demo
	$(PYTHON) tools/lab_smoke.py
	$(PYTHON) tools/lab_smoke.py --durable
	$(PYTHON) tools/dsce_smoke.py
doctor:
	$(PYTHON) -m omunta_legacy.cli doctor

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
	$(PYTHON) -m omunta_legacy.rioc_cli demo

resource:
	$(PYTHON) -m pytest -q tests/test_resource_election.py
	$(PYTHON) tools/resource_election_model.py
	$(PYTHON) -m omunta_legacy.resource_cli --total 10000 --bad 2000 --seats 301

# Research only; no monetary integration
arq:
	$(PYTHON) -m pytest -q tests/test_regional_quorum.py
	$(PYTHON) tools/arq_model.py
	$(PYTHON) -m omunta_legacy.arq_cli --sizes 90,4,3,3 --compromised 90,0,0,0

# Research only: conditional cost models, no monetary integration
resilience:
	$(PYTHON) -m pytest -q tests/test_resilience.py
	$(PYTHON) tools/resilience_model.py
	$(PYTHON) -m omunta_legacy.resilience_cli demo

# Research only: isolated PoEA accounting, native ML-DSA and loopback gossip
poea:
	$(PYTHON) -m pytest -q tests/test_poea.py
	$(PYTHON) tools/poea_model.py
	$(PYTHON) -m omunta_legacy.poea_cli demo

# Research only: conserved recycling, lineage, probation, proof gossip
poea-v18:
	$(PYTHON) -m pytest -q tests/test_poea_v18.py
	$(PYTHON) tools/poea_v18_model.py
	$(PYTHON) -m omunta_legacy.poea_v18_cli demo
