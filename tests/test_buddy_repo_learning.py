import base64, json, tempfile, unittest
from pathlib import Path
from tools.buddy_repo_learning import allowed, make_chunks, scrub, ingest, search, dataset, source_group_split, grouped_record_id, split_name, authorize, verify, canonical, build_character_vocabulary, encode_characters, select_records_within_budget
POLICY={"schema":"dreamco.buddy_repo_learning_policy.v1","training_enabled":True,"include_roots":["docs","tools"],"max_file_bytes":100000,"chunk_lines":3,"chunk_overlap":1,"minimum_training_records":1}
class BuddyRepoLearningTests(unittest.TestCase):
 def test_training_projection_includes_reserved_unknown_class(self):
  source=(Path(__file__).resolve().parents[1]/"tools"/"buddy_repo_learning.py").read_text(encoding="utf-8")
  self.assertIn("vocab_size=len(vocab)+1",source)
  self.assertNotIn("reshape(-1,len(vocab))",source)
 def test_holdout_only_characters_use_reserved_unknown_token(self):
  vocabulary, token_ids = build_character_vocabulary("Buddy learns from approved source text.")
  encoded = encode_characters("Buddy 📅", token_ids)
  self.assertNotIn("📅", vocabulary)
  self.assertEqual(encoded[-1], 0)
  self.assertGreater(encoded[0], 0)
 def test_budgeted_selection_is_deterministic_and_never_truncates_records(self):
  rows=[
   {"task_id":"c","text":"holdout-text","source_sha256":"3"},
   {"task_id":"a","text":"train-record-one","source_sha256":"1"},
   {"task_id":"b","text":"train-record-two","source_sha256":"2"},
  ]
  selected,used=select_records_within_budget(rows,34)
  self.assertEqual([row["task_id"] for row in selected],["a","b"])
  self.assertEqual(used,len("train-record-one")+2+len("train-record-two"))
  again,again_used=select_records_within_budget(list(reversed(rows)),34)
  self.assertEqual([row["task_id"] for row in again],[row["task_id"] for row in selected])
  self.assertEqual(again_used,used)
  self.assertTrue(all(row in rows for row in selected))
 def test_budgeted_selection_rejects_invalid_budget_and_skips_oversized_records(self):
  with self.assertRaises(ValueError):
   select_records_within_budget([], -1)
  selected,used=select_records_within_budget([{"task_id":"a","text":"too long"}],3)
  self.assertEqual(selected,[])
  self.assertEqual(used,0)
 def test_path_allowlist(self):
  self.assertTrue(allowed("docs/guide.md",POLICY)); self.assertFalse(allowed("../secrets.md",POLICY))
  self.assertFalse(allowed("docs/.env",POLICY)); self.assertFalse(allowed("node_modules/pkg/index.js",POLICY))
 def test_secret_scrub(self):
  fake_secret = "sk-" + "abcdefghijklmnopqrstuvwxyz123456"
  text=scrub(f'token = "{fake_secret}"')
  self.assertIn("[REDACTED",text); self.assertNotIn(fake_secret,text)
  email=scrub("Contact person@example.com or call 608-555-1212")
  self.assertNotIn("person@example.com",email); self.assertNotIn("608-555-1212",email)
 def test_chunk_overlap(self):
  chunks=list(make_chunks("a\nb\nc\nd\ne",3,1)); self.assertEqual(chunks[0][0],1); self.assertEqual(chunks[1][0],3)
 def test_overlapping_chunks_from_one_file_never_cross_splits(self):
  group=source_group_split("docs/architecture.md")
  first=grouped_record_id("a"*40,"docs/architecture.md",1,"b"*64,group)
  second=grouped_record_id("a"*40,"docs/architecture.md",40,"c"*64,group)
  self.assertEqual(split_name(first),group)
  self.assertEqual(split_name(second),group)
  self.assertNotEqual(first,second)
 def test_signed_manifest_and_run_ticket_verify_and_expiry_fails_closed(self):
  from cryptography.hazmat.primitives.serialization import load_pem_private_key
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); data=root/"dreamco-repository.jsonl"
   data.write_text(json.dumps({"task_id":"a"*64,"text":"DreamCo repository lesson"})+"\n")
   manifest=root/"manifest.json"; sig=root/"manifest.sig"; private=root/"private.pem"; public=root/"public.pem"
   authorize(data,manifest,sig,private,public,"a"*40,"run-123","ireanjordan24")
   authorization=json.loads(manifest.read_text())
   self.assertEqual(authorization["authorization_mechanism"],"github_protected_environment")
   self.assertEqual(authorization["initiated_by"],"ireanjordan24")
   self.assertTrue(authorization["approval_reference"].startswith("github-environment:buddy-training-approval:workflow-run-"))
   self.assertEqual(authorization["datasets"][0]["approved_by"],"GitHub protected environment reviewer gate (reviewer identity not exposed to runner)")
   self.assertTrue(verify(manifest,sig,public)["verified"])
   ticket=root/"run-ticket.json"; ticket_sig=root/"run-ticket.sig"
   payload=json.loads(ticket.read_text()); payload["expires_at"]=1
   ticket.write_text(json.dumps(payload))
   key=load_pem_private_key(private.read_bytes(),password=None)
   ticket_sig.write_text(base64.b64encode(key.sign(canonical(payload))).decode()+"\n")
   with self.assertRaises(PermissionError):
    verify(manifest,sig,public)
 def test_ingest_retrieval_and_dataset(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); (root/"docs").mkdir(); (root/"docs"/"guide.md").write_text(("# Buddy routes tools and searches DreamCo architecture.\n")*12)
   pol=root/"policy.json"; pol.write_text(json.dumps(POLICY)); db=root/"index.sqlite"
   meta=ingest(root,db,"a"*40,pol); self.assertGreater(meta["chunks_indexed"],0)
   self.assertTrue(search(db,"What's the Buddy architecture API?")); out=root/"dataset.jsonl"
   result=dataset(db,out,"a"*40,pol); self.assertGreater(result["records"],0)
   self.assertEqual(json.loads(out.read_text().splitlines()[0])["rights_scope"],"DREAMCO_ORIGINAL_REPOSITORY")

 def test_search_quotes_user_terms_instead_of_parsing_fts_operators(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); (root/"docs").mkdir()
   (root/"docs"/"guide.md").write_text("Aware OR syntax is treated as literal text.\\n")
   pol=root/"policy.json"; pol.write_text(json.dumps(POLICY)); db=root/"index.sqlite"
   ingest(root,db,"b"*40,pol)
   matches=search(db,"aware OR")
   self.assertTrue(matches)
   self.assertIn("guide.md",matches[0]["citation"])

 def test_repository_training_workflow_never_trains_on_push_or_schedule(self):
  workflow=(Path(__file__).resolve().parents[1]/".github"/"workflows"/"buddy-dreamco-learning.yml").read_text(encoding="utf-8")
  train=workflow.split("\n  train:",1)[1]
  self.assertIn("if: github.event_name == 'workflow_dispatch'",train)
  self.assertIn("environment: buddy-training-approval",train)
  self.assertNotIn("owner-approved-dreamco-repository-training",workflow)

if __name__=="__main__": unittest.main()
