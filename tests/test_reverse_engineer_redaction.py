"""Redaction must cover common credential shapes without breaking the source text."""

import ast

import pytest

from reverse_engineer.policy_gate import PolicyGate

OWNER = {"authorized": True, "target_kind": "user_owned"}
VALUE = "E" * 32


def scrub(text):
    result = PolicyGate().authorize_and_scrub(text, OWNER)
    assert result.allowed
    assert "secrets_redacted" in result.findings
    return result.sanitized_content


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("key " + "AKIA" + "F" * 16, "AKIA" + "F" * 16),
        ("key " + "ASIA" + "F" * 16, "ASIA" + "F" * 16),
        ("github" + "_pat_" + "a" * 30, "a" * 30),
        ("Authorization: Bearer " + VALUE, VALUE),
        ("DREAMCO_API_KEY=" + VALUE, VALUE),
        ("my_password = " + VALUE, VALUE),
    ],
)
def test_credential_shapes_are_redacted(text, secret):
    assert secret not in scrub(text)


def test_redacted_aws_assignment_is_still_valid_python():
    clean = scrub("aws_secret_access_key = " + repr(VALUE) + "\nvalue = 1\n")
    ast.parse(clean)
    assert VALUE not in clean
    assert "aws_secret_access_key = '[REDACTED_SECRET]'" in clean
