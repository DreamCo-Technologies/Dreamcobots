PYTHON ?= python3
.PHONY: test-all test-contracts test-stages test-ci-tools test-repair-stage test-watchtower test-media-foundry test-reverse-engineer compile build-sandbox test-sandbox-integration test-report audit-ip audit-ip-offline test-ip install-hooks test-bootcamp-tracks
test-all: test-contracts test-stages test-ci-tools test-repair-stage test-watchtower test-media-foundry test-reverse-engineer test-bootcamp-tracks compile
test-contracts:
	$(PYTHON) -m pytest -q tests/test_pipeline_contracts.py
test-stages:
	$(PYTHON) -m pytest -q tests/test_pipeline_stages.py tests/test_pipeline_sandbox.py tests/test_intake_parser_stage.py tests/test_sandbox_verifier_stage.py
test-ci-tools:
	$(PYTHON) -m pytest -q tests/test_repair_pr_guard.py tests/test_ci_failure_report.py tests/test_repair_hardening_regressions.py tests/test_buddy_safe_repair.py tests/test_generated_artifact_pr_guard.py tests/test_buddy_fleet_workflow_safety.py tests/test_pr_recovery_inventory.py
test-repair-stage:
	$(PYTHON) -m pytest -q tests/test_repo_repair_stage.py
test-watchtower:
	$(PYTHON) -m pytest -q tests/test_watchtower_engine.py
test-media-foundry:
	$(PYTHON) -m pytest -q tests/test_media_foundry.py

test-reverse-engineer:
	$(PYTHON) -m pytest -q tests/test_reverse_engineer.py tests/test_reverse_engineering_contract_gap.py
compile:
	$(PYTHON) -m compileall -q stages reverse_engineer
build-sandbox:
	docker build --network=default -f stages/05_sandbox_verifier/Dockerfile -t dreamco-verifier:local .
test-sandbox-integration:
	DREAMCO_RUN_ROOTLESS_DOCKER_TESTS=1 $(PYTHON) -m pytest -q tests/test_rootless_docker_integration.py
test-report:
	mkdir -p reports
	PYTEST_ADDOPTS="--json-report --json-report-file=reports/pytest-report.json" $(PYTHON) -m pytest -q tests

## Run offline IP/compliance tests and clean-room screening (does not perform live Hub checks).
audit-ip: audit-ip-offline

## Run offline IP/compliance tests and clean-room screening (does not perform live Hub checks).
audit-ip-offline:
	$(PYTHON) scripts/run_ip_audit.py --skip-hub

## Run the focused rights and clean-room regression suites.
test-ip:
	$(PYTHON) -m pytest -q tests/test_license_provenance_gate.py tests/test_cleanroom_gate.py tests/test_run_ip_audit.py

## Run the Google and freeCodeCamp track contracts plus the combined offline readiness preflight.
test-bootcamp-tracks:
	$(PYTHON) -m pytest -q tests/test_first_bootcamp_pass.py tests/test_bootcamp_candidate_hydrator.py
	$(PYTHON) -m unittest discover -s tests -p 'test_google_bootcamp_track.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_buddy_course_track_registry.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_freecodecamp_learning_inventory.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_freecodecamp_catalog.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_freecodecamp_catalog_categories.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_freecodecamp_study_guides.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_freecodecamp_github_curriculum_ingest.py' -v
	$(PYTHON) -m unittest discover -s tests -p 'test_bootcamp_track_readiness.py' -v
	$(PYTHON) tools/audit_bootcamp_track_readiness.py

## Install the committed hook into the active Git hooks directory.
install-hooks:
	@hooks_dir="$$(git rev-parse --git-path hooks)" && mkdir -p "$$hooks_dir" && target="$$hooks_dir/pre-commit" && { if [ -e "$$target" ] && ! cmp -s scripts/git_hooks/pre-commit "$$target"; then echo "Existing pre-commit hook preserved at $$target; review and chain it manually before installing DreamCo's hook." >&2; exit 1; fi; install -m 0755 scripts/git_hooks/pre-commit "$$target"; echo "Installed $$target"; }

.PHONY: build test lint re test-re-inspect
build: compile

test: test-all test-re-inspect test-gametitan

test-re-inspect:
	$(PYTHON) -m pytest -q tests/test_re_inspect.py

lint:
	ruff check reverse_engineer scripts/re_inspect.py
	ruff format --check reverse_engineer scripts/re_inspect.py

re:
	$(PYTHON) scripts/re_inspect.py --root reverse_engineer --output build/re

.PHONY: test-gametitan
test-gametitan:
	$(PYTHON) -m py_compile divisions/gaming_studio/vibe_and_reverse_engine.py divisions/gaming_studio/genre_matrix.py
	$(PYTHON) -m pytest -q tests/test_gaming_ir_validation.py
	$(PYTHON) -m unittest discover -s tests -p test_vibe_and_reverse_engine.py -v
	$(PYTHON) -m unittest discover -s tests -p test_genre_matrix.py -v
	node --test tests/gametitan-genre.test.mjs tests/dream-maker.test.mjs tests/world-view-and-play.test.mjs tests/buddy-maker-routing.test.mjs
