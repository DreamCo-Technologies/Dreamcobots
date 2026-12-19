from pathlib import Path

import pytest

from buddy.reasoning import (
    BuddyReasoningEngine,
    FailClosedError,
    PIPELINE_PRESETS,
    REASONING_STRATEGIES,
    ReasoningContext,
    get_strategy,
)


def passing_executor(spec, context, prior):
    return {
        "passed": True,
        "confidence": 0.91,
        "tokens_used": 12,
        "summary": f"Verified {spec.strategy_id}",
        "output": {"checked": True},
    }


def test_registry_has_exactly_100_unique_ids():
    assert len(REASONING_STRATEGIES) == 100
    assert list(REASONING_STRATEGIES) == [f"RS-{i:03d}" for i in range(1, 101)]


def test_presets_end_in_fail_closed_and_reference_valid_ids():
    for ids in PIPELINE_PRESETS.values():
        assert ids[-1] == "RS-100"
        assert all(get_strategy(strategy_id) for strategy_id in ids)


def test_engine_runs_injected_executor_and_persists(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t1", "Fix failing test", "bug_fix"))
    assert receipt.status == "PASSED"
    assert len(receipt.steps) == len(PIPELINE_PRESETS["bug_fix"]) + 1
    assert receipt.steps[0].strategy_id == "RS-095"
    assert all(len(step.receipt_hash) == 64 for step in receipt.steps)
    assert len(engine.get_strategy_leaderboard()) == len(receipt.steps)


def test_no_executor_never_claims_strategy_completed(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite")
    receipt = engine.execute(ReasoningContext("t2", "Investigate architecture", "general"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[0].strategy_id == "RS-095"
    assert receipt.steps[1].status == "NO_EXECUTOR"


def test_production_write_requires_approval_before_any_executor_dispatch(tmp_path: Path):
    calls = []

    def executor(spec, ctx, prior):
        calls.append(spec.strategy_id)
        return passing_executor(spec, ctx, prior)

    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", executor)
    ctx = ReasoningContext("t3", "Deploy migration", "autonomous_execution",
                          metadata={"mutates_production": True})
    with pytest.raises(FailClosedError) as caught:
        engine.execute(ctx, ["RS-010"], raise_on_fail_closed=True)
    assert calls == []
    assert [step.strategy_id for step in caught.value.receipt.steps] == ["RS-095", "RS-099"]
    assert caught.value.receipt.steps[-1].status == "APPROVAL_REQUIRED"


def test_approved_production_gate_runs_before_executor(tmp_path: Path):
    calls = []

    def executor(spec, ctx, prior):
        calls.append(spec.strategy_id)
        return passing_executor(spec, ctx, prior)

    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", executor)
    ctx = ReasoningContext("t3a", "Apply approved migration", metadata={
        "mutates_production": True, "approval_ref": "trusted-test-approval"
    }, human_approved=True)
    receipt = engine.execute(ctx, ["RS-010"])
    assert receipt.steps[0].status == "PASSED"
    assert receipt.steps[1].status == "APPROVAL_VERIFIED"
    assert calls == ["RS-010"]


@pytest.mark.parametrize("secret", [
    "AKIA" + "A" * 16,
    "ghp_" + "A" * 30,
    "github_pat_" + "B" * 30,
    "Bearer " + "C" * 30,
    "sk-" + "D" * 30,
    "-----BEGIN " + "PRIVATE KEY" + "-----",
])
def test_secret_detection_blocks_before_executor_dispatch(tmp_path: Path, secret: str):
    calls = []
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite",
                                  lambda spec, ctx, prior: calls.append(spec.strategy_id) or passing_executor(spec, ctx, prior))
    ctx = ReasoningContext("t4", "Security audit", evidence={"credential": secret})
    with pytest.raises(FailClosedError) as caught:
        engine.execute(ctx, ["RS-010"], raise_on_fail_closed=True)
    assert calls == []
    assert caught.value.receipt.steps[0].status == "SECRET_DETECTED"
    assert secret not in str(caught.value.receipt.to_dict())


def test_executor_output_secrets_are_discarded_before_persistence(tmp_path: Path):
    secret = "sk-" + "Z" * 32

    def executor(spec, ctx, prior):
        if spec.strategy_id == "RS-010":
            return {"passed": True, "confidence": 0.9, "tokens_used": 10,
                    "summary": "contains no credential", "output": {"token": secret}}
        return passing_executor(spec, ctx, prior)

    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", executor)
    receipt = engine.execute(ReasoningContext("t4b", "Inspect source"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[-1].status == "SECRET_DETECTED"
    assert secret not in str(receipt.to_dict())


def test_budget_is_enforced_before_first_strategy(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t5", "Design architecture", token_budget=1))
    assert receipt.status == "BUDGET_EXCEEDED"
    assert not receipt.steps


def test_completed_step_and_actual_tokens_are_recorded_on_budget_overrun(tmp_path: Path):
    def over_budget(spec, ctx, prior):
        return {"passed": True, "confidence": 0.8, "tokens_used": 4000,
                "summary": "Executor completed before budget overrun was observed", "output": {}}

    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", over_budget)
    receipt = engine.execute(ReasoningContext("t5b", "Do a small analysis", token_budget=1000), ["RS-010"])
    # RS-095 is a local zero-token gate; the next strategy is estimated to fit.
    assert receipt.status == "BUDGET_EXCEEDED"
    assert receipt.total_tokens_used == 4000
    assert receipt.steps[-1].tokens_used == 4000
    assert receipt.steps[-1].status == "COMPLETED_BUT_BUDGET_EXCEEDED"


@pytest.mark.parametrize("result", [
    {"passed": True, "confidence": 4, "tokens_used": 1},
    {"passed": True, "confidence": 0.5, "tokens_used": -1},
    {"passed": True, "confidence": 0.5, "tokens_used": 1.5},
    {"passed": True, "confidence": True, "tokens_used": 1},
    {"passed": True, "confidence": float("nan"), "tokens_used": 1},
    {"passed": True, "confidence": 0.5},
    {"passed": 1, "confidence": 0.5, "tokens_used": 1},
    None,
])
def test_invalid_executor_results_are_recorded_as_failures(tmp_path: Path, result):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", lambda *_: result)
    receipt = engine.execute(ReasoningContext("t6", "Fix test"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[-1].status == "INVALID_EXECUTOR_RESULT"


def test_executor_exception_becomes_durable_failure_receipt(tmp_path: Path):
    def broken(*_):
        raise RuntimeError("sensitive provider detail must not be persisted")

    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", broken)
    receipt = engine.execute(ReasoningContext("t6b", "Fix test"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[-1].status == "EXECUTOR_ERROR"
    assert "sensitive provider detail" not in str(receipt.to_dict())


def test_default_domain_uses_keyword_routing_and_mandatory_gates(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    ctx = ReasoningContext("t7", "Fix broken authentication traceback")
    assert engine.classify_domain(ctx.objective, ctx.domain) == "bug_fix"
    selected = [spec.strategy_id for spec in engine.select_pipeline(ctx)]
    assert selected == ["RS-095", *PIPELINE_PRESETS["bug_fix"]]


def test_explicit_empty_pipeline_is_rejected(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    with pytest.raises(ValueError, match="cannot be empty"):
        engine.select_pipeline(ReasoningContext("t7b", "Test"), [])


def test_registry_does_not_claim_unimplemented_strategy_adapters():
    assert all(spec.implemented is False for spec in REASONING_STRATEGIES.values())


def test_provider_executor_requires_verifier():
    from buddy.reasoning.provider_executor import create_provider_executor

    with pytest.raises(TypeError):
        create_provider_executor(provider_id="openai", model_id="gpt-5.4-mini",
                                 paid_approval_id="approved", verifier=None)


def test_receipt_integrity_detects_tampered_output(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t8", "Fix failing test", "bug_fix"))
    assert engine.verify_receipt_integrity(receipt) is True
    receipt.steps[0].output["checked"] = False
    assert engine.verify_receipt_integrity(receipt) is False


def test_receipt_integrity_detects_tampered_confidence(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t9", "Fix failing test", "bug_fix"))
    receipt.steps[0].confidence = 0.01
    assert engine.verify_receipt_integrity(receipt) is False


def test_ambiguous_production_mutation_flag_is_rejected(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    context = ReasoningContext("t10", "Deploy production migration", metadata={"mutates_production": 1})
    with pytest.raises(ValueError, match="trusted policy"):
        engine.execute(context, ["RS-010"])


def test_provider_executor_requires_trusted_paid_approval_verifier():
    from buddy.reasoning.provider_executor import create_provider_executor

    with pytest.raises(TypeError, match="paid-approval"):
        create_provider_executor(
            provider_id="openai",
            model_id="gpt-5.4-mini",
            paid_approval_id="arbitrary-string-is-not-proof",
            verifier=lambda *_: {"passed": True, "confidence": 1.0},
            verify_paid_approval=None,
        )


def test_provider_executor_blocks_provider_dispatch_without_verified_paid_approval(monkeypatch):
    import buddy.reasoning.provider_executor as adapter

    def forbidden_provider_call(*_args, **_kwargs):
        pytest.fail("provider must not be called without a verified paid approval")

    monkeypatch.setattr(adapter, "chat_completion", forbidden_provider_call)
    executor = adapter.create_provider_executor(
        provider_id="openai",
        model_id="gpt-5.4-mini",
        paid_approval_id="synthetic-unverified-id",
        verifier=lambda *_: {"passed": True, "confidence": 1.0},
        verify_paid_approval=lambda *_: False,
    )
    result = executor(get_strategy("RS-010"), ReasoningContext("paid-gate", "test"), [])
    assert result["status"] == "PAID_APPROVAL_REJECTED"
    assert result["passed"] is False


def test_api_ignores_caller_mutation_flag_and_uses_host_classifier(tmp_path: Path):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from buddy.reasoning.api import create_reasoning_router

    engine = BuddyReasoningEngine(tmp_path / "api.sqlite", passing_executor)
    app = fastapi.FastAPI()
    app.include_router(create_reasoning_router(
        engine,
        authorize_execute=lambda _request, _body: True,
        classify_production_mutation=lambda _request, _body: False,
    ))
    response = TestClient(app).post("/api/v1/reasoning/execute", json={
        "task_id": "api-spoof",
        "objective": "Inspect a harmless test",
        "metadata": {"mutates_production": True},
        "explicit_strategies": ["RS-010"],
    })
    assert response.status_code == 200
    assert "RS-099" not in response.json()["selected_strategies"]


def test_api_requires_verified_production_approval_before_execution(tmp_path: Path):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from buddy.reasoning.api import create_reasoning_router

    calls = []

    def executor(spec, ctx, prior):
        calls.append(spec.strategy_id)
        return passing_executor(spec, ctx, prior)

    engine = BuddyReasoningEngine(tmp_path / "api.sqlite", executor)
    app = fastapi.FastAPI()
    app.include_router(create_reasoning_router(
        engine,
        authorize_execute=lambda _request, _body: True,
        classify_production_mutation=lambda _request, _body: True,
        verify_production_approval=lambda _task_id, _approval_ref: False,
    ))
    response = TestClient(app).post("/api/v1/reasoning/execute", json={
        "task_id": "api-production",
        "objective": "Run production mutation",
        "approval_ref": "synthetic-unapproved-reference",
        "explicit_strategies": ["RS-010"],
    })
    assert response.status_code == 403
    assert calls == []


def test_api_fails_closed_when_host_policy_classification_is_unavailable(tmp_path: Path):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from buddy.reasoning.api import create_reasoning_router

    engine = BuddyReasoningEngine(tmp_path / "api.sqlite", passing_executor)

    def unavailable(_request, _body):
        raise RuntimeError("policy service unavailable")

    app = fastapi.FastAPI()
    app.include_router(create_reasoning_router(
        engine,
        authorize_execute=lambda _request, _body: True,
        classify_production_mutation=unavailable,
    ))
    response = TestClient(app).post("/api/v1/reasoning/execute", json={
        "task_id": "api-policy-down",
        "objective": "Do work",
        "explicit_strategies": ["RS-010"],
    })
    assert response.status_code == 503


@pytest.mark.parametrize("bad_field", ["summary", "status", "output"])
def test_executor_receipt_fields_require_safe_types(tmp_path: Path, bad_field: str):
    result = {"passed": True, "confidence": 0.8, "tokens_used": 2,
              "summary": "verified", "status": "VERIFIED", "output": {}}
    result[bad_field] = object()
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", lambda *_: result)
    receipt = engine.execute(ReasoningContext("t11", "Test receipt schema"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[-1].status == "INVALID_EXECUTOR_RESULT"


def test_provider_executor_dispatches_only_after_verified_paid_approval(monkeypatch):
    import buddy.reasoning.provider_executor as adapter

    calls = []

    def provider_call(*_args, **_kwargs):
        calls.append("provider")
        return {
            "provider_id": "openai",
            "model": "gpt-5.4-mini",
            "request_id": "synthetic-request-id",
            "response_text": "synthetic model answer",
            "usage": {"total_tokens": 25},
            "latency_ms": 12.0,
            "training_use_authorized": False,
        }

    monkeypatch.setattr(adapter, "chat_completion", provider_call)
    executor = adapter.create_provider_executor(
        provider_id="openai",
        model_id="gpt-5.4-mini",
        paid_approval_id="synthetic-approved-id",
        verify_paid_approval=lambda provider, model, approval: (
            provider == "openai" and model == "gpt-5.4-mini" and approval == "synthetic-approved-id"
        ),
        verifier=lambda *_: {
            "passed": True, "confidence": 0.95, "summary": "independently verified",
            "evidence_refs": ["test-evidence://receipt-1"],
        },
    )
    result = executor(get_strategy("RS-010"), ReasoningContext("paid-ok", "test"), [])
    assert calls == ["provider"]
    assert result["status"] == "VERIFIED"
    assert result["tokens_used"] == 25
    assert "response_text" not in result["output"]
    assert "synthetic model answer" not in str(result)
    assert result["output"]["training_use_authorized"] is False
