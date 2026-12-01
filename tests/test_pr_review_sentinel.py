from scripts.pr_review_sentinel import linked_issue_numbers, path_findings, secret_findings, title_findings

def test_conventional_commit_title_is_accepted():
    assert title_findings("feat(router): add safe routing") == []

def test_invalid_title_is_rejected():
    assert title_findings("Update stuff")

def test_closing_issue_references_are_extracted_and_deduplicated():
    assert linked_issue_numbers("Fixes #12 and closes #12; resolves #34") == [12, 34]

def test_sensitive_paths_are_blocked_but_examples_are_allowed():
    assert path_findings(["config/.env", "keys/signing.pem"])
    assert path_findings([".env.example", "docs/configuration.md"]) == []

def test_secret_scanner_detects_common_tokens_without_echoing_values():
    assert secret_findings("token = ghp_" + "a" * 36)
    assert secret_findings("-----BEGIN " + "PRIVATE KEY-----")
    assert secret_findings("ordinary documentation with no credentials") == []
