from __future__ import annotations

import json
import pytest

from buddy.media.nl_script_writer import BuddyStoryboardProvider


def test_buddy_provider_uses_existing_paid_approval_and_public_data_gate():
    calls = []

    def fake_completion(provider, model, messages, **kwargs):
        calls.append((provider, model, messages, kwargs))
        return {"response_text": json.dumps({"title": "Test", "scenes": []})}

    adapter = BuddyStoryboardProvider(
        provider_id="openai",
        model="gpt-5.4-mini",
        paid_approval_id="approval-test-001",
        completion=fake_completion,
    )
    result = adapter.create_storyboard(prompt="Build a storyboard.", schema_version="dreamco.storyboard.v1")

    assert result["title"] == "Test"
    assert calls[0][0:2] == ("openai", "gpt-5.4-mini")
    assert calls[0][3]["paid_approval_id"] == "approval-test-001"
    assert calls[0][3]["data_classification"] == "public"


def test_paid_provider_adapter_requires_approval_id():
    with pytest.raises(PermissionError):
        BuddyStoryboardProvider(provider_id="openai", model="gpt-5.4-mini", paid_approval_id="")


def test_provider_rejects_non_object_or_invalid_json():
    adapter = BuddyStoryboardProvider(
        provider_id="openai",
        model="gpt-5.4-mini",
        paid_approval_id="approval-test-002",
        completion=lambda *args, **kwargs: {"response_text": "[1, 2]"},
    )
    with pytest.raises(ValueError):
        adapter.create_storyboard(prompt="Build a storyboard.", schema_version="dreamco.storyboard.v1")

    malformed = BuddyStoryboardProvider(
        provider_id="openai",
        model="gpt-5.4-mini",
        paid_approval_id="approval-test-003",
        completion=lambda *args, **kwargs: {"response_text": "not json"},
    )
    with pytest.raises(json.JSONDecodeError):
        malformed.create_storyboard(prompt="Build a storyboard.", schema_version="dreamco.storyboard.v1")
