from tools.buddy_transient_failure_classifier import classify_log, is_safe_rerun_target


def test_known_network_failures_are_transient():
    result = classify_log("Connection reset by peer; ETIMEDOUT from package mirror")
    assert result["classification"] == "TRANSIENT_INFRASTRUCTURE"
    assert result["matched_signals"] == ["connection_reset", "network_timeout"]
    assert result["raw_log_included"] is False


def test_gateway_and_runner_failures_are_transient():
    result = classify_log("503 Service Unavailable; hosted runner lost communication")
    assert result["classification"] == "TRANSIENT_INFRASTRUCTURE"
    assert result["matched_signals"] == ["gateway_503", "runner_communication"]


def test_code_and_assertion_failures_are_not_retried():
    result = classify_log("AssertionError: expected 3, got 2; TypeError in application code")
    assert result["classification"] == "NON_TRANSIENT_OR_UNKNOWN"
    assert result["matched_signals"] == []


def test_empty_logs_do_not_trigger_a_retry():
    assert classify_log("")["classification"] == "NON_TRANSIENT_OR_UNKNOWN"


def test_only_allowlisted_read_only_ci_workflows_can_be_retried():
    assert is_safe_rerun_target("Repository Test Matrix", "pull_request") is True
    assert is_safe_rerun_target("CodeQL Security Scan", "push") is True
    assert is_safe_rerun_target("Production Deployment", "push") is False
    assert is_safe_rerun_target("Repository Test Matrix", "issue_comment") is False
