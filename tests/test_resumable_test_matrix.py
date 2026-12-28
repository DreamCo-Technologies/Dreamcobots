import tempfile, unittest
from pathlib import Path
from tools.resumable_test_matrix import assign_shards, discover_tests, build_test_command

class ResumableTestMatrixTest(unittest.TestCase):
    def test_assignments_are_deterministic_and_cover_all_slots(self):
        tests = [{"path": f"tests/test_{i}.py", "sha256": str(i), "kind": "python"} for i in range(700)]
        first, second = assign_shards(tests), assign_shards(tests)
        self.assertEqual(first, second)
        self.assertEqual(set(first), set(range(256)))
        self.assertTrue(all(first[slot] for slot in range(256)))
        assigned = [item["path"] for rows in first.values() for item in rows]
        self.assertEqual(len(assigned), len(set(assigned)))
        self.assertEqual(set(assigned), {item["path"] for item in tests})

    def test_commands_are_argument_arrays_not_shell_strings(self):
        py = build_test_command({"path": "tests/test_example.py", "kind": "python"})
        node = build_test_command({"path": "tests/example.test.ts", "kind": "node"})
        self.assertIn("pytest", py)
        self.assertIn("--test", node)
        self.assertIsInstance(py, list)
        self.assertIsInstance(node, list)

    def test_discovery_uses_test_filename_conventions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests" / "test_alpha.py").write_text("pass\n")
            (root / "tests" / "beta.test.mjs").write_text("pass\n")
            (root / "tests" / "not_a_test.py").write_text("pass\n")
            rows = discover_tests(root)
            self.assertEqual({row["path"] for row in rows},
                             {"tests/test_alpha.py", "tests/beta.test.mjs"})

if __name__ == "__main__":
    unittest.main()
