import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from buddy.comms.gmail_productivity_engine import GmailCapabilities, GmailTriageResult
from buddy.comms.gmail_productivity_workflows import GmailProductivityWorkflows

class FakeGmail:
 def __init__(self):
  old=int((datetime.now(timezone.utc)-timedelta(days=5)).timestamp()*1000)
  self.pages={"in:sent older_than:3d -in:trash -in:drafts":{"threads":[{"id":"t1"},{"id":"t2"}]},
   "category:promotions newer_than:30d -in:trash":{"threads":[{"id":"p1"},{"id":"p2"}]}}
  self.data={
   "t1":[{"id":"m1","internalDate":str(old),"payload":{"headers":[{"name":"From","value":"Owner <owner@example.test>"},{"name":"To","value":"a@example.test"},{"name":"Subject","value":"Proposal"},{"name":"Message-ID","value":"<m1>" }]}}],
   "t2":[{"id":"m2","internalDate":str(old),"payload":{"headers":[{"name":"From","value":"Client <client@example.test>"},{"name":"To","value":"owner@example.test"},{"name":"Subject","value":"Reply"},{"name":"Message-ID","value":"<m2>"}]}}],
   "p1":[{"id":"p1m","payload":{"headers":[{"name":"From","value":"Promo <offers@example.test>"}]}}],
   "p2":[{"id":"p2m","payload":{"headers":[{"name":"From","value":"Promo <offers@example.test>"}]}}],
  }
  self.modified=[]
 def list_threads(self,*,query,page_token=None,page_size=100):
  if page_token: return {"threads":[]}
  return self.pages.get(query,{"threads":[]})
 def get_thread(self,tid,*,metadata_only=False): return {"messages":self.data[tid]}
 def modify_thread(self,tid,*,add_labels,remove_labels): self.modified.append((tid,remove_labels))
 def ensure_label(self,name): return "label"
 def create_draft(self,**kwargs): return "draft"
class Engine:
 def stage_followup(self,**kwargs): return "draft"
class WorkflowTests(unittest.TestCase):
    def test_gmail_productivity_workflow_uses_supported_python_setup_options(self):
        workflow_path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "buddy-gmail-productivity.yml"
        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn('python-version: "3.12"', workflow)
        self.assertNotIn("cache: false", workflow)

 def setup(self,archive=False,auth=None):
  g=FakeGmail(); c=GmailCapabilities(archive=archive)
  w=GmailProductivityWorkflows(g,Engine(),c,auth or (lambda *a:True),"owner@example.test")
  return w,g
 def test_followup_only_surfaces_unanswered_owner_sent_thread(self):
  w,_=self.setup(); found=w.find_unanswered_sent(days=3)
  self.assertEqual(len(found),1); self.assertEqual(found[0].thread_id,"t1")
  self.assertEqual(found[0].recipient,"a@example.test")
 def test_followup_staging_is_draft_only(self):
  w,_=self.setup(); found=w.find_unanswered_sent()
  self.assertEqual(w.stage_followup(found[0],approval_reference="signed-approval"),"draft")
 def test_cleanup_only_plans_and_groups_senders(self):
  w,g=self.setup(); plan=w.plan_promotional_cleanup()
  self.assertEqual(plan.thread_ids,("p1","p2"))
  self.assertEqual(plan.sender_counts,(("offers@example.test",2),))
  self.assertEqual(g.modified,[])
 def test_archive_requires_explicit_capability_and_approval(self):
  w,g=self.setup(archive=False)
  with self.assertRaises(PermissionError): w.archive_approved(["p1"],approval_reference="a")
  w,g=self.setup(archive=True,auth=lambda *a:False)
  with self.assertRaises(PermissionError): w.archive_approved(["p1"],approval_reference="a")
  self.assertEqual(g.modified,[])
 def test_archive_only_removes_inbox_label_never_deletes(self):
  w,g=self.setup(archive=True)
  self.assertEqual(w.archive_approved(["p1"],approval_reference="signed"),["p1"])
  self.assertEqual(g.modified,[("p1",["INBOX"])])
 def test_archive_batch_bounds_and_duplicates(self):
  w,_=self.setup(archive=True)
  with self.assertRaises(ValueError): w.archive_approved(["x","x"],approval_reference="a")
if __name__=="__main__": unittest.main()
