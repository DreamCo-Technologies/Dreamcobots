import json, tempfile, unittest
from pathlib import Path
from tools.buddy_repo_learning import allowed, make_chunks, scrub, ingest, search, dataset
POLICY={"schema":"dreamco.buddy_repo_learning_policy.v1","training_enabled":True,"include_roots":["docs","tools"],"max_file_bytes":100000,"chunk_lines":3,"chunk_overlap":1,"minimum_training_records":1}
class BuddyRepoLearningTests(unittest.TestCase):
 def test_path_allowlist(self):
  self.assertTrue(allowed("docs/guide.md",POLICY)); self.assertFalse(allowed("../secrets.md",POLICY))
  self.assertFalse(allowed("docs/.env",POLICY)); self.assertFalse(allowed("node_modules/pkg/index.js",POLICY))
 def test_secret_scrub(self):
  text=scrub('token = "sk-abcdefghijklmnopqrstuvwxyz123456"')
  self.assertIn("[REDACTED",text); self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz123456",text)
 def test_chunk_overlap(self):
  chunks=list(make_chunks("a\nb\nc\nd\ne",3,1)); self.assertEqual(chunks[0][0],1); self.assertEqual(chunks[1][0],3)
 def test_ingest_retrieval_and_dataset(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); (root/"docs").mkdir(); (root/"docs"/"guide.md").write_text(("# Buddy routes tools and searches DreamCo architecture.\n")*12)
   pol=root/"policy.json"; pol.write_text(json.dumps(POLICY)); db=root/"index.sqlite"
   meta=ingest(root,db,"a"*40,pol); self.assertGreater(meta["chunks_indexed"],0)
   self.assertTrue(search(db,"Buddy architecture")); out=root/"dataset.jsonl"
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

if __name__=="__main__": unittest.main()
