import unittest
from dataclasses import replace
from unittest.mock import patch

from buddy.integration.cross_repo_dispatcher import CrossRepoMCPDispatcher
from buddy.integration.repository_task_selector import (
    MAIN,
    NATIVE_PROFILES,
    TaskRequirements,
    select_repository,
)

RUST = "DreamCo-Technologies/dreamco-rust-runtime"
C = "DreamCo-Technologies/dreamco-c-embedded"
CPP = "DreamCo-Technologies/dreamco-cpp-inference"
SWIFT = "DreamCo-Technologies/dreamco-swift-platform"
REPOS = frozenset(NATIVE_PROFILES)
REFS = {repo: "a" * 40 for repo in REPOS}
TASK = TaskRequirements(
    "parse_records",
    "linux",
    "local-test",
    "b" * 64,
    "c" * 64,
    ("preserve_native_features",),
    ("python", "c", "cpp", "rust", "swift"),
)


def receipt(repo, revision, task, latency=100):
    return {
        "repository": repo,
        "revision": revision,
        "capability": task.capability,
        "platform": task.platform,
        "hardware_cohort": task.hardware_cohort,
        "workload_sha256": task.workload_sha256,
        "protocol_sha256": task.protocol_sha256,
        "language": NATIVE_PROFILES[repo][0],
        "verified_feature_ids": list(task.feature_ids),
        "evidence_sha256": "d" * 64,
        "toolchain_id": "test-fixture-1",
        "p95_ns": latency,
        "measured_repetitions": 5,
        **dict.fromkeys(
            (
                "build_passed",
                "runtime_passed",
                "correctness_passed",
                "security_passed",
                "feature_retention_passed",
                "independent_holdout_passed",
            ),
            True,
        ),
    }


class RepositoryTaskSelectorTests(unittest.TestCase):
    def select(self, task=TASK, repos=REPOS, refs=REFS, verifier=None):
        with patch("urllib.request.build_opener") as network:
            result = select_repository(
                task,
                authorized_repositories=repos,
                current_revisions=refs,
                evidence_verifier=verifier,
            )
        network.assert_not_called()
        self.assertFalse(result["execution_authorized"])
        return result

    def test_dispatcher_exposes_only_advisory_selection(self):
        dispatcher = CrossRepoMCPDispatcher(allow_remote=True)
        with patch.object(dispatcher, "dispatch_workflow") as dispatch:
            result = dispatcher.recommend_repository(
                TASK, authorized_repositories=REPOS, current_revisions=REFS
            )
            dispatch.assert_not_called()
        self.assertIsNone(result["selected_repository"])
        self.assertFalse(result["execution_authorized"])

    def test_all_five_are_candidates_without_unearned_readiness(self):
        result = self.select()
        self.assertEqual(result["eligible_count"], 5)
        self.assertEqual(result["verified_count"], 0)
        self.assertIsNone(result["selected_repository"])

    def test_exact_comparable_receipt_and_user_permissions(self):
        def verifier(repo, revision, task):
            return receipt(repo, revision, task, 25 if repo == RUST else 100)

        result = self.select(verifier=verifier)
        self.assertEqual(result["status"], "BEST_MEASURED_AUTHORIZED_CANDIDATE")
        self.assertEqual(result["selected_repository"], RUST)
        result = self.select(repos=frozenset({MAIN}), verifier=verifier)
        self.assertEqual(result["selected_repository"], MAIN)
        result = self.select(repos=frozenset(), verifier=verifier)
        self.assertIsNone(result["selected_repository"])

    def test_declared_scope_hint_without_claiming_measured_winner(self):
        for capability, repo in (
            ("dreamco.embedded_control", C),
            ("dreamco.inference", CPP),
            ("dreamco.memory_safe_systems", RUST),
            ("dreamco.apple_ui", SWIFT),
            ("dreamco.orchestration", MAIN),
        ):
            with self.subTest(capability=capability):
                result = self.select(replace(TASK, capability=capability))
                self.assertEqual(result["ownership_candidate"]["repository"], repo)
                self.assertIsNone(result["selected_repository"])
                excluded = self.select(
                    replace(TASK, capability=capability), repos=REPOS - {repo}
                )
                self.assertIsNone(excluded["ownership_candidate"])

    def test_language_and_platform_constraint(self):
        conflict = self.select(
            replace(TASK, capability="dreamco.rust_runtime", languages=("swift",))
        )
        self.assertIsNone(conflict["ownership_candidate"])
        self.assertEqual([x["repository"] for x in conflict["candidates"]], [SWIFT])
        task = replace(TASK, platform="ios", languages=("swift",))
        self.assertEqual(
            self.select(task, verifier=receipt)["selected_repository"], SWIFT
        )
        task = replace(TASK, platform="embedded", languages=("c",))
        self.assertEqual(self.select(task, verifier=receipt)["selected_repository"], C)
        task = replace(TASK, languages=("cpp",))
        self.assertEqual(
            self.select(task, verifier=receipt)["selected_repository"], CPP
        )

    def test_partial_evidence_never_claims_best(self):
        result = self.select(
            verifier=lambda repo, revision, task: (
                receipt(repo, revision, task) if repo == MAIN else None
            )
        )
        self.assertEqual(result["status"], "VERIFIED_CANDIDATE_COMPARISON_INCOMPLETE")
        self.assertEqual(result["selected_repository"], MAIN)
        self.assertEqual(self.select(verifier=receipt)["status"], "VERIFIED_TIE")

    def test_wrong_revision_feature_gate_and_malicious_receipts(self):
        for change in (
            {"revision": "e" * 40},
            {"workload_sha256": "e" * 64},
            {"platform": "windows"},
            {"hardware_cohort": "other"},
            {"verified_feature_ids": []},
            {"runtime_passed": False},
            {"feature_retention_passed": False},
            {"independent_holdout_passed": False},
            {"p95_ns": True},
            {"measured_repetitions": 1},
            {"security_passed": "true"},
            {"language": "javascript"},
        ):
            with self.subTest(change=change):
                r = self.select(
                    verifier=lambda repo, revision, task, change=change: {
                        **receipt(repo, revision, task),
                        **change,
                    }
                )
                self.assertEqual(r["verified_count"], 0)
                self.assertIsNone(r["selected_repository"])

    def test_latency_revision_and_input_fail_closed(self):
        self.assertEqual(
            self.select(replace(TASK, max_p95_ns=10), verifier=receipt)[
                "verified_count"
            ],
            0,
        )
        self.assertEqual(self.select(refs={}, verifier=receipt)["verified_count"], 0)
        with self.assertRaises(ValueError):
            self.select(replace(TASK, capability="../../attacker"))
        with self.assertRaises(ValueError):
            self.select(repos=frozenset({"attacker/repo"}))
        with self.assertRaises(ValueError):
            self.select(replace(TASK, max_p95_ns=True))

        def fault(*_):
            raise RuntimeError("verifier inaccessible")

        self.assertEqual(self.select(verifier=fault)["verified_count"], 0)


if __name__ == "__main__":
    unittest.main()
