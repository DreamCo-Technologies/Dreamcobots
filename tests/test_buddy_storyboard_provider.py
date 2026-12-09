from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from buddy.media.nl_script_writer import BuddyStoryboardProvider


CONTEXT = {"tenant_id": "tenant-1", "authenticated_owner_id": "user-1"}


def public_classification(*, prompt, tenant_id, authenticated_owner_id):
    assert "Build a storyboard." in prompt
    return {
        "decision": "approved",
        "classification": "public",
        "tenant_id": tenant_id,
        "authenticated_owner_id": authenticated_owner_id,
        "evidence_id": "class-evidence-1",
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }


def approved_spend(**kwargs):
    return {
        "decision": "approved",
        "approval_id": kwargs["approval_id"],
        "provider_id": kwargs["provider_id"],
        "model": kwargs["model"],
        "tenant_id": kwargs["tenant_id"],
        "authenticated_owner_id": kwargs["authenticated_owner_id"],
        "prompt_sha256": kwargs["prompt_sha256"],
        "max_tokens": kwargs["max_tokens"],
        "reserved_budget_usd": 0.05,
        "reservation_id": "reservation-1",
        "revoked": False,
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
    }


def build_adapter(*, completion, classification_verifier=public_classification, approval_verifier=approved_spend, usage_recorder=None):
    return BuddyStoryboardProvider(
        provider_id="openai",
        model="gpt-5.4-mini",
        paid_approval_id="approval-test-001",
        classification_verifier=classification_verifier,
        approval_verifier=approval_verifier,
        approval_usage_recorder=usage_recorder or (lambda **kwargs: None),
        completion=completion,
    )


def test_buddy_provider_requires_public_classification_and_scoped_paid_approval():
    calls = []
    settlements = []

    def fake_completion(provider, model, messages, **kwargs):
        calls.append((provider, model, messages, kwargs))
        return {"response_text": json.dumps({"title": "Test", "scenes": []}), "usage": {"total_tokens": 19}}

    adapter = build_adapter(completion=fake_completion, usage_recorder=lambda **kwargs: settlements.append(kwargs))
    result = adapter.create_storyboard(
        prompt="Build a storyboard.",
        schema_version="dreamco.storyboard.v1",
        provider_context=CONTEXT,
    )

    assert result["title"] == "Test"
    assert calls[0][0:2] == ("openai", "gpt-5.4-mini")
    assert calls[0][3]["paid_approval_id"] == "approval-test-001"
    assert calls[0][3]["data_classification"] == "public"
    assert settlements[0]["reservation_id"] == "reservation-1"
    assert settlements[0]["outcome"] == "COMPLETED"
    assert settlements[0]["usage"]["total_tokens"] == 19


def test_paid_provider_adapter_requires_approval_id():
    with pytest.raises(PermissionError):
        BuddyStoryboardProvider(
            provider_id="openai",
            model="gpt-5.4-mini",
            paid_approval_id="",
            classification_verifier=public_classification,
            approval_verifier=approved_spend,
            approval_usage_recorder=lambda **kwargs: None,
        )


def test_provider_fails_closed_when_classification_or_spend_verifiers_are_missing():
    with pytest.raises(PermissionError, match="classification verifier"):
        BuddyStoryboardProvider(
            provider_id="openai", model="gpt-5.4-mini", paid_approval_id="approval-1",
            approval_verifier=approved_spend, approval_usage_recorder=lambda **kwargs: None,
        )
    with pytest.raises(PermissionError, match="approval verifier"):
        BuddyStoryboardProvider(
            provider_id="openai", model="gpt-5.4-mini", paid_approval_id="approval-1",
            classification_verifier=public_classification, approval_usage_recorder=lambda **kwargs: None,
        )


def test_private_brief_is_not_downgraded_to_public_or_sent_to_provider():
    called = []

    def private_classification(*, prompt, tenant_id, authenticated_owner_id):
        return {
            "decision": "approved",
            "classification": "confidential",
            "tenant_id": tenant_id,
            "authenticated_owner_id": authenticated_owner_id,
            "evidence_id": "class-evidence-private",
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        }

    adapter = build_adapter(
        completion=lambda *args, **kwargs: called.append(True),
        classification_verifier=private_classification,
    )
    with pytest.raises(PermissionError, match="public data only"):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
    assert called == []


def test_provider_requires_trusted_authenticated_context():
    adapter = build_adapter(completion=lambda *args, **kwargs: {"response_text": "{}"})
    with pytest.raises(PermissionError, match="authenticated provider context"):
        adapter.create_storyboard(prompt="Build a storyboard.", schema_version="dreamco.storyboard.v1")


def test_paid_approval_must_match_tenant_user_provider_and_model():
    def wrong_scope(**kwargs):
        evidence = approved_spend(**kwargs)
        evidence["authenticated_owner_id"] = "another-user"
        return evidence

    called = []
    adapter = build_adapter(
        completion=lambda *args, **kwargs: called.append(True),
        approval_verifier=wrong_scope,
    )
    with pytest.raises(PermissionError, match="scope"):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
    assert called == []


@pytest.mark.parametrize("change", ["revoked", "expired", "no_budget", "no_reservation", "insufficient_tokens"])
def test_classification_evidence_must_match_the_exact_prompt_hash():
    def stale_classification(*, prompt, tenant_id, authenticated_owner_id):
        evidence = public_classification(
            prompt=prompt, tenant_id=tenant_id, authenticated_owner_id=authenticated_owner_id,
        )
        evidence["prompt_sha256"] = "0" * 64
        return evidence

    called = []
    adapter = build_adapter(
        completion=lambda *args, **kwargs: called.append(True),
        classification_verifier=stale_classification,
    )
    with pytest.raises(PermissionError, match="public data only"):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
    assert called == []


def test_paid_approval_must_match_the_exact_prompt_hash():
    def wrong_prompt_approval(**kwargs):
        evidence = approved_spend(**kwargs)
        evidence["prompt_sha256"] = "f" * 64
        return evidence

    called = []
    adapter = build_adapter(
        completion=lambda *args, **kwargs: called.append(True),
        approval_verifier=wrong_prompt_approval,
    )
    with pytest.raises(PermissionError, match="scope"):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
    assert called == []

def test_paid_approval_must_be_current_unrevoked_and_budget_reserved(change):
    def invalid_approval(**kwargs):
        evidence = approved_spend(**kwargs)
        if change == "revoked":
            evidence["revoked"] = True
        elif change == "expired":
            evidence["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        elif change == "no_budget":
            evidence["reserved_budget_usd"] = 0
        elif change == "no_reservation":
            evidence["reservation_id"] = ""
        elif change == "insufficient_tokens":
            evidence["max_tokens"] = 1
        return evidence

    adapter = build_adapter(
        completion=lambda *args, **kwargs: pytest.fail("provider must not be called"),
        approval_verifier=invalid_approval,
    )
    with pytest.raises(PermissionError):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )


def test_usage_is_settled_as_failed_when_provider_response_is_invalid():
    settlements = []
    adapter = build_adapter(
        completion=lambda *args, **kwargs: {"response_text": "[1, 2]", "usage": {"total_tokens": 7}},
        usage_recorder=lambda **kwargs: settlements.append(kwargs),
    )
    with pytest.raises(ValueError, match="JSON object"):
        adapter.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
    assert settlements[0]["outcome"] == "FAILED"
    assert settlements[0]["usage"]["total_tokens"] == 7


def test_provider_rejects_non_object_or_invalid_json():
    malformed = build_adapter(completion=lambda *args, **kwargs: {"response_text": "not json"})
    with pytest.raises(json.JSONDecodeError):
        malformed.create_storyboard(
            prompt="Build a storyboard.",
            schema_version="dreamco.storyboard.v1",
            provider_context=CONTEXT,
        )
