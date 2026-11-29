import importlib.util,json,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/"stages/02_curriculum/ingest_college_and_med.py"
SPEC=importlib.util.spec_from_file_location("dreamco_science_ingestor",PATH)
ingest=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(ingest)
class IngestTests(unittest.TestCase):
 def test_candidate_defaults_to_unverified_and_non_training(self):
  row=ingest.record("openstax","https://openstax.org/subjects","course_metadata","Biology",None,{"subjects":["biology"]})
  self.assertEqual(row["rights_review"]["status"],"pending_item_level_review")
  self.assertFalse(row["rights_review"]["commercial_training_authorized"])
  self.assertFalse(row["rights_review"]["redistribution_authorized"])
  self.assertEqual(row["ingestion_scope"],"metadata_only_no_full_text_or_training_payload")
  self.assertEqual(len(row["metadata_sha256"]),64)
 def test_catalog_metadata_requires_https_and_title(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"catalog.json"; p.write_text(json.dumps([{"source_id":"x","source_url":"http://example.org","title":"X"}]))
   with self.assertRaises(ValueError): ingest.catalog_records(p)
 def test_onet_import_preserves_task_ids_without_claiming_training_rights(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"tasks.csv"; p.write_text('O*NET-SOC Code,Task ID,Task,Task Type\n15-1252.00,123,Develop software,Core\n')
   rows=ingest.onet_csv(p)
   self.assertEqual(len(rows),1); self.assertEqual(rows[0]["external_id"],"123")
   self.assertFalse(rows[0]["rights_review"]["commercial_training_authorized"])
if __name__=="__main__": unittest.main()
