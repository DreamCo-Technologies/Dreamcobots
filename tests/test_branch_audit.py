import unittest
from unittest.mock import patch
from tools import branch_audit

class BranchAuditTests(unittest.TestCase):
    def test_batch_progress_and_statuses(self):
        state={"branch_names":["a","b"],"results":{}}
        responses=[
            ({"ahead_by":0,"behind_by":600,"head_commit":{"sha":"aaa"},"merge_base_commit":{"sha":"base"}},{}),
            ({"ahead_by":3,"behind_by":7,"head_commit":{"sha":"bbb"}},{}),
        ]
        with patch.object(branch_audit,"request",side_effect=responses):
            out=branch_audit.run_batch("x/y","token",state,2,api="https://api.test")
        self.assertTrue(out["completed_full_cycle"])
        self.assertEqual(out["results"]["a"]["status"],"BEHIND_ONLY_NO_UNIQUE_COMMITS")
        self.assertEqual(out["results"]["b"]["status"],"DIVERGED_WITH_UNIQUE_WORK")
        self.assertEqual(out["pending_count"],0)


    def test_rate_limit_pauses_batch_without_marking_unseen_branches_failed(self):
        state={"branch_names":["a","b","c"],"results":{}}
        error=branch_audit.GitHubRateLimitError("rate limited",retry_after="60",reset_at="12345")
        with patch.object(branch_audit,"request",side_effect=error):
            out=branch_audit.run_batch("x/y","token",state,3,api="https://api.test")
        self.assertFalse(out["completed_full_cycle"])
        self.assertEqual(out["pending_count"],3)
        self.assertEqual(out["processed_this_run"],1)
        self.assertEqual(out["rate_limit_pause"]["retry_after"],"60")
        self.assertEqual(out["results"],{})

    def test_errors_remain_pending_and_never_complete(self):
        state={"branch_names":["a"],"results":{}}
        with patch.object(branch_audit,"request",side_effect=RuntimeError("rate limited")):
            out=branch_audit.run_batch("x/y","token",state,1,api="https://api.test")
        self.assertFalse(out["completed_full_cycle"])
        self.assertEqual(out["pending_count"],1)
        self.assertEqual(out["results"]["a"]["status"],"RETRY_REQUIRED")

if __name__=="__main__": unittest.main()
