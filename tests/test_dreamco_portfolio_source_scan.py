import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from tools.dreamco_portfolio_source_scan import merge_bootcamp_queue, render_markdown, scan_checkout, scan_portfolio


def git_repo(root: Path):
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "buddy" / "bootcamp").mkdir(parents=True)
    (root / "src" / "unfinished.py").write_text("def build():\n    raise NotImplementedError()\n", encoding="utf-8")
    (root / "tests" / "test_demo.py").write_text("# TODO: implement fixture later\n", encoding="utf-8")
    (root / "buddy" / "bootcamp" / "exercise.py").write_text("# TODO: implement this learner exercise\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=root, check=True)


def test_source_scan_distinguishes_production_stubs_from_tests_and_exercises(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git_repo(root)
    rows = scan_checkout("DreamCo/demo", root)
    categories = {row["path"]: row["category"] for row in rows}
    assert categories["src/unfinished.py"] == "unfinished_production_implementation"
    assert categories["tests/test_demo.py"] == "test_fixture"
    assert categories["buddy/bootcamp/exercise.py"] == "learner_exercise"
    assert all(row["source_url"].startswith("https://github.com/DreamCo/demo/blob/main/") for row in rows)


def test_source_scan_does_not_echo_source_lines_or_secret_values(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git_repo(root)
    (root / "src" / "unfinished.py").write_text("raise NotImplementedError('do not leak this literal')\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    rows = scan_checkout("DreamCo/demo", root)
    assert "do not leak this literal" not in str(rows)
    assert rows[0]["excerpt_redacted"] is True


def test_source_scan_blocked_clone_marks_portfolio_incomplete(tmp_path):
    report = {"schema": "dreamco.buddy.portfolio_scan.v1", "generated_at": "2026-12-14T00:00:00Z",
              "coverage": {"complete": True}, "repositories": [{"repository": "DreamCo/private", "default_branch": "main"}]}
    with patch("tools.dreamco_portfolio_source_scan.subprocess.run", side_effect=subprocess.CalledProcessError(1, ["gh"], stderr="permission denied")):
        result = scan_portfolio(report, tmp_path)
    assert result["coverage_complete"] is False
    assert result["repositories_blocked"] == 1
    assert result["blocked_repositories"][0]["repository"] == "DreamCo/private"


def test_static_findings_become_source_linked_bootcamp_tasks_without_training_rights():
    queue = {"schema": "dreamco.buddy.portfolio_bootcamp_queue.v1", "tasks": []}
    scan = {"findings": [{
        "repository": "DreamCo/demo", "path": "src/unfinished.py", "line": 2,
        "marker": "explicit_not_implemented", "source_url": "https://github.com/DreamCo/demo/blob/main/src/unfinished.py#L2",
        "severity": "high"
    }]}
    result = merge_bootcamp_queue(queue, scan)
    assert len(result["tasks"]) == 1
    assert result["tasks"][0]["source_url"].endswith("#L2")
    assert result["tasks"][0]["training_eligible"] is False
    assert result["tasks"][0]["rights_status"] == "REVIEW_REQUIRED"


def test_source_scan_markdown_links_each_finding_and_states_limits():
    scan = {
        "repositories_scanned": 1, "repositories_discovered": 1, "coverage_complete": True,
        "file_scan_totals": {"tracked_files": 1, "eligible_text_files": 1, "files_scanned": 1,
                             "generated_files_excluded": 0, "oversized_files_skipped": 0,
                             "unreadable_files_skipped": 0},
        "summary": {"finding_count": 1, "high_unfinished_production_count": 1,
                    "demo_or_mock_count": 0, "informational_fixture_count": 0},
        "findings": [{"repository": "DreamCo/demo", "path": "src/app.py", "line": 3,
                      "source_url": "https://github.com/DreamCo/demo/blob/main/src/app.py#L3",
                      "category": "unfinished_production_implementation", "severity": "high",
                      "marker": "explicit_not_implemented"}],
        "blocked_repositories": [],
    }
    markdown = render_markdown(scan)
    assert "https://github.com/DreamCo/demo/blob/main/src/app.py#L3" in markdown
    assert "Static marker matches are candidates, not confirmed defects." in markdown


def test_metadata_inaccessible_repositories_remain_in_source_scan_blocker_denominator(tmp_path):
    report = {
        "schema": "dreamco.buddy.portfolio_scan.v1",
        "generated_at": "2026-12-14T00:00:00Z",
        "coverage": {
            "complete": False,
            "repositories_discovered": 2,
            "inaccessible": [{
                "repository": "DreamCo/private",
                "reason": "permission denied",
                "source": "https://github.com/DreamCo/private"
            }]
        },
        "repositories": [{
            "repository": "DreamCo/public",
            "default_branch": "main"
        }]
    }
    with patch("tools.dreamco_portfolio_source_scan.subprocess.run", side_effect=subprocess.CalledProcessError(1, ["gh"], stderr="clone denied")):
        result = scan_portfolio(report, tmp_path)
    assert result["repositories_discovered"] == 2
    assert result["repositories_attempted"] == 1
    assert result["repositories_scanned"] == 0
    assert result["repositories_blocked"] == 2
    assert result["coverage_complete"] is False


def test_source_scanner_does_not_report_its_own_detection_patterns(tmp_path):
    root = tmp_path / "repo"
    (root / "tools").mkdir(parents=True)
    source = Path(__file__).resolve().parents[1] / "tools" / "dreamco_portfolio_source_scan.py"
    shutil.copy2(source, root / "tools" / "dreamco_portfolio_source_scan.py")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "scanner fixture"], cwd=root, check=True)
    assert scan_checkout("DreamCo/scanner-fixture", root) == []
