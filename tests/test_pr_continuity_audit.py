from tools.pr_continuity_audit import classify_preservation


def test_merged_pr_requires_merge_commit_in_main_history():
    assert classify_preservation("closed", True, True, False, False, True) == "MERGED_COMMIT_REACHABLE_IN_MAIN"
    assert classify_preservation("closed", True, True, False, False, False) == "MERGED_COMMIT_NOT_IN_MAIN"


def test_closed_unmerged_pr_work_is_not_silently_lost():
    assert classify_preservation("closed", False, True, True, False, False) == "CLOSED_BRANCH_RETAINED_NOT_MERGED"
    assert classify_preservation("closed", False, True, False, False, False) == "CLOSED_UNMERGED_WORK_NOT_FOUND"
    assert classify_preservation("closed", False, True, False, True, False) == "CLOSED_HEAD_REACHABLE_IN_MAIN"


def test_open_fork_pr_is_not_mislabeled_as_missing():
    assert classify_preservation("open", False, False, False, False, False) == "OPEN_WORK_RETAINED"


def test_open_same_repository_pr_requires_its_branch_to_exist():
    assert classify_preservation("open", False, True, True, False, False) == "OPEN_WORK_RETAINED"
    assert classify_preservation("open", False, True, False, False, False) == "OPEN_HEAD_BRANCH_MISSING"
