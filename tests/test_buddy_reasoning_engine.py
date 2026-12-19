from pathlib import Path
import pytest
from buddy.reasoning import BuddyReasoningEngine, FailClosedError, PIPELINE_PRESETS, REASONING_STRATEGIES, ReasoningContext, get_strategy

def passing_executor(spec, context, prior):
    return {"passed":True,"confidence":0.91,"tokens_used":12,"summary":f"Verified {spec.strategy_id}","output":{"checked":True}}

def test_registry_has_exactly_100_unique_ids():
    assert len(REASONING_STRATEGIES) == 100
    assert list(REASONING_STRATEGIES) == [f"RS-{i:03d}" for i in range(1,101)]

def test_presets_end_in_fail_closed_and_reference_valid_ids():
    for ids in PIPELINE_PRESETS.values():
        assert ids[-1] == "RS-100"
        assert all(get_strategy(i) for i in ids)

def test_engine_runs_injected_executor_and_persists(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t1","Fix failing test","bug_fix"))
    assert receipt.status == "PASSED"
    assert len(receipt.steps) == len(PIPELINE_PRESETS["bug_fix"])
    assert all(len(s.receipt_hash) == 64 for s in receipt.steps)
    assert len(engine.get_strategy_leaderboard()) == len(receipt.steps)

def test_no_executor_never_claims_strategy_completed(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite")
    receipt = engine.execute(ReasoningContext("t2","Investigate architecture","general"), ["RS-010"])
    assert receipt.status == "FAILED"
    assert receipt.steps[0].status == "NO_EXECUTOR"

def test_production_write_requires_human_approval(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    ctx = ReasoningContext("t3","Deploy migration","autonomous_execution",metadata={"mutates_production":True})
    with pytest.raises(FailClosedError):
        engine.execute(ctx, raise_on_fail_closed=True)

def test_secret_detection_blocks_evidence(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    ctx = ReasoningContext("t4","Security audit","security_audit",evidence={"token":"AKIA1234567890ABCDEF"})
    with pytest.raises(FailClosedError):
        engine.execute(ctx, raise_on_fail_closed=True)

def test_budget_is_enforced_before_strategy(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    receipt = engine.execute(ReasoningContext("t5","Design architecture","architecture_design",token_budget=1))
    assert receipt.status == "BUDGET_EXCEEDED"
    assert not receipt.steps

def test_invalid_executor_accounting_fails_closed(tmp_path: Path):
    def invalid(spec, ctx, prior):
        return {"passed":True,"confidence":4,"tokens_used":-1}
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", invalid)
    receipt = engine.execute(ReasoningContext("t6","Fix test","bug_fix"))
    assert receipt.status == "FAILED"

def test_default_domain_uses_keyword_routing(tmp_path: Path):
    engine = BuddyReasoningEngine(tmp_path / "telemetry.sqlite", passing_executor)
    ctx = ReasoningContext("t7", "Fix broken authentication traceback")
    assert engine.classify_domain(ctx.objective, ctx.domain) == "bug_fix"
    assert [s.strategy_id for s in engine.select_pipeline(ctx)] == PIPELINE_PRESETS["bug_fix"]

def test_registry_does_not_claim_unimplemented_strategy_adapters():
    assert all(spec.implemented is False for spec in REASONING_STRATEGIES.values())

def test_provider_executor_requires_verifier():
    from buddy.reasoning.provider_executor import create_provider_executor
    with pytest.raises(TypeError):
        create_provider_executor(provider_id="openai", model_id="gpt-5.4-mini", paid_approval_id="approved", verifier=None)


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
