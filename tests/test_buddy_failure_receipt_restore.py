"""Offline restore and replay contract."""

import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from tools.buddy_failure_receipt_restore import ARTIFACT, WORKFLOW, restore
from tools.buddy_failure_receipts import (
    REPOSITORY,
    empty_ledger,
    load_ledger,
    reconcile,
)

NOW = datetime(2026, 12, 28, tzinfo=UTC)


def fixture():
    failed = {
        "repository": REPOSITORY,
        "databaseId": 7,
        "url": f"https://github.com/{REPOSITORY}/actions/runs/7",
        "headSha": "b" * 40,
        "conclusion": "failure",
        "jobs": [{"databaseId": 8, "conclusion": "failure"}],
    }
    ledger = reconcile(empty_ledger(), failed)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("failure-receipts.json", json.dumps(ledger))
    data = buffer.getvalue()
    repo = {"id": 42, "full_name": REPOSITORY}
    artifact = {
        "id": 12,
        "name": ARTIFACT,
        "created_at": "2026-12-27T23:00:00Z",
        "expires_at": "2026-12-30T00:00:00Z",
        "expired": False,
        "size_in_bytes": len(data),
        "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
        "workflow_run": {
            "id": 10,
            "head_sha": "a" * 40,
            "head_branch": "main",
            "repository_id": 42,
            "head_repository_id": 42,
        },
    }
    run = {
        "id": 10,
        "head_sha": "a" * 40,
        "head_branch": "main",
        "path": WORKFLOW,
        "event": "schedule",
        "status": "completed",
        "repository": repo,
        "head_repository": dict(repo),
    }
    return failed, ledger, artifact, run, data


class RestoreTests(unittest.TestCase):
    def invoke(self, artifact, run, data, path, *, bootstrap=False, total=None):
        rows = [] if artifact is None else [artifact]

        def get(url):
            if url.startswith("/actions/artifacts?"):
                return {
                    "artifacts": rows,
                    "total_count": len(rows) if total is None else total,
                }
            self.assertEqual(url, "/actions/runs/10")
            return run

        def download(identity):
            self.assertEqual(identity, 12)
            return data

        return restore(get, download, path, 20, 42, NOW, bootstrap=bootstrap)

    def test_bootstrap_requires_explicit_owner_dispatch(self):
        from tools.buddy_failure_receipt_restore import main

        for event, actor in [
            ("schedule", "ireanjordan24"),
            ("workflow_dispatch", "another-user"),
        ]:
            env = {
                "GITHUB_REPOSITORY": REPOSITORY,
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_EVENT_NAME": event,
                "GITHUB_ACTOR": actor,
                "GITHUB_TRIGGERING_ACTOR": actor,
            }
            with (
                patch.dict(os.environ, env, clear=True),
                patch(
                    "sys.argv",
                    ["restore", "--output", "not-written.json", "--bootstrap"],
                ),
                self.assertRaises(ValueError),
            ):
                main()

    def test_real_restart_and_replay(self):
        failed, ledger, artifact, run, data = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.json"
            self.assertEqual(
                self.invoke(artifact, run, data, path),
                "RESTORED_ADVISORY_HISTORY_INCOMPLETE",
            )
            self.assertEqual(load_ledger(path), ledger)
            self.assertEqual(reconcile(load_ledger(path), failed), ledger)
            with self.assertRaises(ValueError):
                self.invoke(artifact, run, data, path)

    def test_bootstrap_never_silent(self):
        _, _, artifact, run, data = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.json"
            with self.assertRaises(ValueError):
                self.invoke(None, run, data, path)
            with self.assertRaises(ValueError):
                self.invoke(artifact, run, data, path, bootstrap=True)
            self.assertFalse(path.exists())
            self.assertEqual(
                self.invoke(None, run, data, path, bootstrap=True),
                "EXPLICIT_NEW_EPOCH_HISTORY_UNKNOWN",
            )
            self.assertEqual(load_ledger(path), empty_ledger())

    def test_untrusted_metadata_archive_and_incomplete_inventory(self):
        _, _, artifact, run, data = fixture()
        cases = []
        for key, value in [
            ("expired", True),
            ("size_in_bytes", 99999999),
            ("digest", "sha256:" + "0" * 64),
        ]:
            changed = deepcopy(artifact)
            changed[key] = value
            cases.append((changed, run, data, None))
        for key, value in [
            ("path", ".github/workflows/other.yml"),
            ("head_sha", "c" * 40),
            ("event", "pull_request"),
            ("status", "in_progress"),
        ]:
            changed = deepcopy(run)
            changed[key] = value
            cases.append((artifact, changed, data, None))
        changed = deepcopy(artifact)
        changed["workflow_run"]["head_repository_id"] = 99
        cases.append((changed, run, data, None))
        cases.append((artifact, run, data, 2))
        cases.append((artifact, run, data + b"tamper", None))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.json"
            for a, r, d, total in cases:
                with self.subTest(a=a["id"], r=r["path"], total=total):
                    with self.assertRaises(ValueError):
                        self.invoke(a, r, d, path, total=total)
                    self.assertFalse(path.exists())

    def test_archive_member_is_not_extracted(self):
        _, _, artifact, run, _ = fixture()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("../escape", json.dumps(empty_ledger()))
        data = buffer.getvalue()
        artifact["size_in_bytes"] = len(data)
        artifact["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.json"
            with self.assertRaises(ValueError):
                self.invoke(artifact, run, data, path)
            self.assertEqual(list(Path(directory).iterdir()), [])
