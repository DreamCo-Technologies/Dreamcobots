import json, tempfile, unittest
from pathlib import Path
from tools.buddy_repo_learning import allowed, make_chunks, scrub, ingest, search, dataset, source_group_split, grouped_record_id, split_name
POLICY={"schema":"dreamco.buddy_repo_learning_policy.v1","training_enabled":True,"include_roots":["docs","tools"],"max_file_bytes":100000,"chunk_lines":3,"chunk_overlap":1,"minimum_training_records":1}
class BuddyRepoLearningTests(unittest.TestCase):
 def test_path_allowlist(self):
  self.assertTrue(allowed("docs/guide.md",POLICY)); self.assertFalse(allowed("../secrets.md",POLICY))
  self.assertFalse(allowed("docs/.env",POLICY)); self.assertFalse(allowed("node_modules/pkg/index.js",POLICY))
 def test_secret_scrub(self):
  text=scrub('token = "sk-abcdefghijklmnopqrstuvwxyz123456"')
  self.assertIn("[REDACTED",text); self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz123456",text)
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
 def test_ingest_retrieval_and_dataset(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); (root/"docs").mkdir(); (root/"docs"/"guide.md").write_text(("# Buddy routes tools and searches DreamCo architecture.\n")*12)
   pol=root/"policy.json"; pol.write_text(json.dumps(POLICY)); db=root/"index.sqlite"
   meta=ingest(root,db,"a"*40,pol); self.assertGreater(meta["chunks_indexed"],0)
   self.assertTrue(search(db,"What's the Buddy architecture API?")); out=root/"dataset.jsonl"
   result=dataset(db,out,"a"*40,pol); self.assertGreater(result["records"],0)
   self.assertEqual(json.loads(out.read_text().splitlines()[0])["rights_scope"],"DREAMCO_ORIGINAL_REPOSITORY")
if __name__=="__main__": unittest.main()
