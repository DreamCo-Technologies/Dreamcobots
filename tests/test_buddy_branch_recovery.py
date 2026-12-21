from __future__ import annotations
import json
from tools.buddy_branch_recovery import build_report, classify_branch, render_markdown

def test_branch_states_distinguish_old_refs_from_unique_work():
    assert classify_branch(0,0)==("UP_TO_DATE","NO_ACTION")
    assert classify_branch(0,5001)==("ALREADY_INTEGRATED_OLD_REF","VERIFY_PR_AND_CONTENT_THEN_ARCHIVE_CANDIDATE")
    assert classify_branch(12,0)==("AHEAD_OF_MAIN","CHECK_LINKED_PR_AND_EXACT_HEAD_TESTS")
    assert classify_branch(12,5001)==("DIVERGED_WITH_UNIQUE_WORK","ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW")

def test_unrelated_and_incomplete_histories_fail_closed():
    assert classify_branch(None,None,False)==("UNRELATED_HISTORY","MANUAL_HISTORY_REVIEW")
    assert classify_branch(None,4)==("INSPECTION_INCOMPLETE","RETRY_INVENTORY")

def test_report_binds_exact_shas_and_prohibits_mutations():
    rows=[{"branch":"old","head_sha":"a"*40,"main_sha":"b"*40,"ahead_by":0,"behind_by":5001,
        "status":"ALREADY_INTEGRATED_OLD_REF","recommended_action":"VERIFY_PR_AND_CONTENT_THEN_ARCHIVE_CANDIDATE"},
        {"branch":"feature","head_sha":"c"*40,"main_sha":"b"*40,"ahead_by":7,"behind_by":900,
        "status":"DIVERGED_WITH_UNIQUE_WORK","recommended_action":"ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW"}]
    report=build_report("DreamCo-Technologies/Dreamcobots","main","b"*40,rows,"2026-12-21T00:00:00Z")
    assert report["branch_count"]==2
    assert report["status_counts"]["DIVERGED_WITH_UNIQUE_WORK"]==1
    assert report["mutation_policy"]["branches_deleted"] is False
    assert report["mutation_policy"]["merges_performed"] is False
    assert report["branches"][1]["head_sha"]=="c"*40
    assert "exact main SHA" in report["truth_boundary"]
    assert "DIVERGED_WITH_UNIQUE_WORK" in render_markdown(report)

def test_report_writer_persists_json_and_markdown_without_ref_changes(tmp_path):
    from tools.buddy_branch_recovery import write_report
    report=build_report("DreamCo-Technologies/Dreamcobots","main","b"*40,[])
    jp,mp=write_report(report,tmp_path)
    assert json.loads(jp.read_text())["mutation_policy"]["branches_updated"] is False
    assert "Branch Recovery Inventory" in mp.read_text()
