from tools.buddy_transient_failure_classifier import classify_log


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
