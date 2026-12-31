import io
import json
import unittest
import zipfile
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from tools.build_buddy_failure_observations import (
    LogRedirectHandler,
    build_observations,
    build_report,
    fetch_failed_job_logs,
    sanitized_job_log_signature,
)


class BuddyFailureObservationTests(unittest.TestCase):
    def test_ignores_successful_and_skipped_jobs(self):
        run = {
            "id": 7,
            "name": "CI",
            "conclusion": "failure",
            "jobs": [
                {"name": "passed", "conclusion": "success", "steps": []},
                {"name": "not-run", "conclusion": "skipped", "steps": []},
            ],
        }
        self.assertEqual(build_observations(run), [])

    def test_extracts_failed_step_without_copying_logs(self):
        run = {
            "id": 9,
            "name": "Actions Health",
            "url": "https://github.com/example/repo/actions/runs/9",
            "headSha": "a" * 40,
            "jobs": [
                {
                    "name": "contract-tests",
                    "conclusion": "failure",
                    "steps": [
                        {"name": "Checkout", "conclusion": "success"},
                        {"name": "Validate inventory", "conclusion": "failure"},
                    ],
                },
            ],
        }
        observations = build_observations(run)
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["failed_step"], "Validate inventory")
        self.assertEqual(observations[0]["run_id"], "9")
        self.assertNotIn("logs", observations[0])
        self.assertNotIn("stdout", observations[0])
        self.assertEqual(observations[0]["signature_source"], "")

    def test_job_logs_are_redacted_and_only_the_digest_is_retained(self):
        from tools.build_buddy_failure_observations import sanitized_job_log_signature

        secret = "gh" + "p_" + "A" * 36
        log = f"FAILED test_checkout.py:123\nAuthorization: Bearer {secret}\nuser@example.com"
        signature = sanitized_job_log_signature(log)
        self.assertRegex(signature, r"^[0-9a-f]{64}$")
        self.assertNotIn(secret, signature)
        self.assertNotIn("user@example.com", signature)
        self.assertEqual(
            signature, sanitized_job_log_signature(log.replace(":123", ":456"))
        )

    def test_signatures_ignore_timestamps_and_source_line_numbers(self):
        from tools.build_buddy_failure_observations import sanitized_job_log_signature

        first = "2026-12-21T23:42:39Z FAILED tests/test_checkout.py:123\nAssertionError: expected stable result"
        second = "2026-12-22T04:12:01Z FAILED tests/test_checkout.py:456\nAssertionError: expected stable result"
        self.assertEqual(
            sanitized_job_log_signature(first), sanitized_job_log_signature(second)
        )

    def test_report_clusters_matching_sanitized_job_logs(self):
        log = "FAILED tests/test_checkout.py:123 - assertion mismatch"
        run = {
            "id": 11,
            "name": "CI",
            "conclusion": "failure",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "jobs": [
                {
                    "name": "pytest unit",
                    "conclusion": "failure",
                    "log_fetch_status": "EXACT_JOB_LOG_DIGEST",
                    "sanitized_error_signature": sanitized_job_log_signature(log),
                    "failure_class": "test",
                    "steps": [{"name": "pytest", "conclusion": "failure"}],
                },
                {
                    "name": "release formatter",
                    "conclusion": "failure",
                    "log_fetch_status": "EXACT_JOB_LOG_DIGEST",
                    "sanitized_error_signature": sanitized_job_log_signature(log),
                    "failure_class": "formatting",
                    "steps": [{"name": "formatter", "conclusion": "failure"}],
                },
            ],
        }
        observations = build_observations(run)
        self.assertEqual(len(observations), 2)
        self.assertTrue(
            all(
                x["signature_source"] == "sanitized_job_log_sha256"
                for x in observations
            )
        )
        self.assertNotIn("log_text", observations[0])
        report = build_report(run, {"records": []}, {"incidents": []})
        self.assertEqual(len(report["root_cause_candidates"]["groups"]), 1)
        self.assertEqual(
            report["root_cause_candidates"]["groups"][0]["observation_count"], 2
        )
        self.assertEqual(
            report["root_cause_candidates"]["groups"][0]["failure_class"], "multiple"
        )
        self.assertEqual(
            report["root_cause_candidates"]["groups"][0]["failure_classes"],
            ["formatting", "test"],
        )

    def test_fetches_failed_job_logs_and_retains_only_a_redacted_digest(self):
        secret = "gh" + "p_" + "A" * 36
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr(
                "job.txt",
                f"FAILED test.py:123\nAuthorization: Bearer {secret}\nuser@example.com",
            )
        run = {
            "id": 12,
            "name": "CI",
            "headSha": "a" * 40,
            "repository": "DreamCo-Technologies/Dreamcobots",
            "jobs": [
                {
                    "id": 123,
                    "name": "pytest",
                    "conclusion": "failure",
                    "steps": [{"name": "pytest", "conclusion": "failure"}],
                }
            ],
        }
        url = "https://api.github.com/repos/" + run["repository"] + "/actions/jobs/123"
        meta = {
            "id": 123,
            "run_id": 12,
            "head_sha": "a" * 40,
            "url": url,
            "status": "completed",
            "conclusion": "failure",
        }
        response = io.BytesIO(json.dumps(meta).encode())
        response.geturl = lambda: url
        with patch("tools.build_buddy_failure_observations.build_opener") as opener:
            opener.return_value.open.side_effect = [
                response,
                io.BytesIO(payload.getvalue()),
            ]
            summary = fetch_failed_job_logs(run, run["repository"], "test-token")
        self.assertNotIn("log_text", run["jobs"][0])
        self.assertEqual(summary["fetched_jobs"], 1)
        observations = build_observations(run)
        self.assertEqual(
            observations[0]["signature_source"], "sanitized_job_log_sha256"
        )
        self.assertRegex(
            observations[0]["sanitized_error_signature"], r"^[0-9a-f]{64}$"
        )
        self.assertNotIn(secret, str(observations))
        self.assertNotIn("user@example.com", str(observations))
        self.assertNotIn("log_text", str(observations))

    def test_job_from_other_run_never_fetches_logs(self):
        repo = "DreamCo-Technologies/Dreamcobots"
        url = f"https://api.github.com/repos/{repo}/actions/jobs/123"
        run = {
            "id": 12,
            "headSha": "a" * 40,
            "repository": repo,
            "jobs": [{"id": 123, "conclusion": "failure", "log_text": "FAILED fake"}],
        }
        response = io.BytesIO(
            json.dumps(
                {
                    "id": 123,
                    "run_id": 99,
                    "head_sha": "a" * 40,
                    "url": url,
                    "status": "completed",
                    "conclusion": "failure",
                }
            ).encode()
        )
        response.geturl = lambda: url
        with patch("tools.build_buddy_failure_observations.build_opener") as opener:
            opener.return_value.open.return_value = response
            summary = fetch_failed_job_logs(run, repo, "test-token")
        self.assertEqual(summary["failed_jobs"], 1)
        self.assertEqual(opener.return_value.open.call_count, 1)
        self.assertEqual(build_observations(run)[0]["sanitized_error_signature"], "")

    def test_redirect_strips_auth_and_rejects_arbitrary_hosts(self):
        request = Request(
            "https://api.github.com/repos/example/repo/actions/jobs/123/logs",
            headers={"Authorization": "Bearer test-token"},
        )
        handler = LogRedirectHandler()
        target = handler.redirect_request(
            request, None, 302, "", {}, "https://signed.blob.core.windows.net/log?sig=x"
        )
        self.assertIsNone(target.get_header("Authorization"))
        for url in (
            "http://signed.blob.core.windows.net/log",
            "https://evil.example/log",
            "https://signed.blob.core.windows.net.evil.example/log",
        ):
            with self.assertRaises(HTTPError):
                handler.redirect_request(request, None, 302, "", {}, url)

    def test_plain_text_logs_and_unverified_local_raw_text(self):
        repo = "DreamCo-Technologies/Dreamcobots"
        url = f"https://api.github.com/repos/{repo}/actions/jobs/123"
        run = {
            "id": 12,
            "headSha": "a" * 40,
            "repository": repo,
            "jobs": [{"id": 123, "conclusion": "failure", "log_text": "FAILED fake"}],
        }
        self.assertEqual(build_observations(run)[0]["sanitized_error_signature"], "")
        response = io.BytesIO(
            json.dumps(
                {
                    "id": 123,
                    "run_id": 12,
                    "head_sha": "a" * 40,
                    "url": url,
                    "status": "completed",
                    "conclusion": "failure",
                }
            ).encode()
        )
        response.geturl = lambda: url
        with patch("tools.build_buddy_failure_observations.build_opener") as opener:
            opener.return_value.open.side_effect = [
                response,
                io.BytesIO(b"FAILED actual test"),
            ]
            summary = fetch_failed_job_logs(run, repo, "test-token")
        self.assertEqual(summary["fetched_jobs"], 1)
        self.assertEqual(
            build_observations(run)[0]["sanitized_error_signature"],
            sanitized_job_log_signature("FAILED actual test"),
        )

    def test_no_explicit_failure_signal_is_not_guessed(self):
        self.assertEqual(
            sanitized_job_log_signature("Completed cleanup, see metadata"), ""
        )

    def test_missing_exact_run_identity_never_requests_logs(self):
        repo = "DreamCo-Technologies/Dreamcobots"
        with (
            patch("tools.build_buddy_failure_observations.build_opener") as opener,
            self.assertRaises(ValueError),
        ):
            fetch_failed_job_logs({"id": 12, "repository": repo}, repo, "test-token")
        opener.assert_not_called()

    def test_log_intake_fails_closed_without_repository_or_token(self):
        with self.assertRaises(ValueError):
            fetch_failed_job_logs({"jobs": []}, "invalid-repository", "token")
        with self.assertRaises(ValueError):
            fetch_failed_job_logs({"jobs": []}, "DreamCo-Technologies/Dreamcobots", "")

    def test_report_includes_candidates_but_never_marks_them_verified(self):
        run = {
            "id": 10,
            "name": "Actions Health",
            "conclusion": "failure",
            "jobs": [
                {
                    "name": "contract-tests",
                    "conclusion": "failure",
                    "steps": [{"name": "inventory mismatch", "conclusion": "failure"}],
                }
            ],
        }
        history = {
            "records": [
                {
                    "commit": "b" * 40,
                    "subject": "inventory mismatch repair",
                    "search_terms": ["inventory", "mismatch"],
                    "changed_paths": ["tools/inventory.py"],
                    "test_paths": ["tests/test_inventory.py"],
                    "verified_fix": False,
                    "training_eligible": False,
                }
            ]
        }
        report = build_report(run, history, {"incidents": []})
        self.assertEqual(report["observation_count"], 1)
        self.assertEqual(report["root_cause_candidates"]["groups"], [])
        self.assertEqual(
            report["root_cause_candidates"]["ungrouped"][0]["disposition"],
            "NEEDS_TRUSTED_SANITIZED_LOG_SIGNATURE",
        )
        candidate = report["recommendations"][0]["recommendation"][
            "historical_candidates"
        ][0]
        self.assertFalse(candidate["verified_fix"])
        self.assertFalse(candidate["auto_apply_allowed"])
        self.assertFalse(report["policy"]["incident_memory_written"])


if __name__ == "__main__":
    unittest.main()
