import tempfile,unittest
from pathlib import Path
from tools.index_authorized_repository import chunk_text,eligible
from tools.query_repo_index import search
class RepoIndexTests(unittest.TestCase):
 def test_chunking_has_overlapping_line_ranges(self):
  chunks=list(chunk_text("\n".join(str(i) for i in range(1,11)),5,2))
  self.assertEqual([(x[0],x[1]) for x in chunks],[(1,5),(4,8),(7,10)])
 def test_policy_excludes_secrets_and_unapproved_roots(self):
  policy={"include_roots":["tools/","docs/"],"allowed_extensions":[".py",".md"],"exclude_names":[".env"],"exclude_path_fragments":["/vendor/"]}
  self.assertTrue(eligible("tools/index.py",policy));self.assertFalse(eligible("private/key.py",policy));self.assertFalse(eligible("tools/.env",policy));self.assertFalse(eligible("tools/vendor/pkg.py",policy))
if __name__=="__main__":unittest.main()
