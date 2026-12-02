import json
import tempfile
import unittest
from pathlib import Path
from tools.markdown_capability_compiler import CompileError, compile_repository, extract_specs, load_registry, validate_spec

def sample(**overrides):
    value = {
        "capabilityId": "dreamdata.csv.normalizer",
        "ownerDivision": "DreamData",
        "version": "1.0.0",
        "contract": {"inputs": [{"name": "rows"}], "outputs": [{"name": "normalized"}]},
        "permissions": ["filesystem.read_candidate"],
        "evidence": [],
        "implementation": {"files": {
            "src/normalizer.py": "def normalize(rows):\n    return rows\n",
            "tests/test_normalizer.py": "def test_normalize():\n    assert True\n"
        }}
    }
    value.update(overrides)
    return value

class CompilerTests(unittest.TestCase):
    def test_registry_has_65_unique_lanes(self):
        registry = load_registry()
        self.assertEqual(len(registry["divisions"]), 65)
        self.assertEqual(len({x["name"] for x in registry["divisions"]}), 65)

    def test_extracts_only_explicit_fence(self):
        text = "notes\n```dreamco-capability-json\n" + json.dumps(sample()) + "\n```"
        self.assertEqual(len(extract_specs(text)), 1)
        self.assertEqual(extract_specs("```python\nprint(1)\n```"), [])

    def test_extracts_tilde_fences_and_preserves_example_marker(self):
        body = json.dumps(sample())
        text = "~~~dreamco-capability-json\n" + body + "\n~~~"
        self.assertEqual(extract_specs(text)[0]["capabilityId"], "dreamdata.csv.normalizer")
        example = {"example": True, "capabilityId": "example.not.compiled"}
        self.assertEqual(extract_specs("~~~dreamco-capability-json\n" + json.dumps(example) + "\n~~~"), [example])

    def test_valid_candidate_never_claims_mastery(self):
        names = {x["name"] for x in load_registry()["divisions"]}
        result = validate_spec(sample(), names, "bots/example.md")
        self.assertEqual(result["compiler_status"], "candidate_ready_for_isolated_execution")
        self.assertFalse(result["mastery_claimed"])
        self.assertFalse(result["production_ready"])

    def test_unknown_lane_rejected(self):
        names = {x["name"] for x in load_registry()["divisions"]}
        with self.assertRaises(CompileError):
            validate_spec(sample(ownerDivision="NotALane"), names, "x.md")

    def test_path_traversal_rejected(self):
        names = {x["name"] for x in load_registry()["divisions"]}
        unsafe = sample(implementation={"files": {"src/../../escape.py": "pass"}})
        with self.assertRaises(CompileError):
            validate_spec(unsafe, names, "x.md")

    def test_source_without_tests_is_not_execution_ready(self):
        names = {x["name"] for x in load_registry()["divisions"]}
        item = sample(implementation={"files": {"src/main.py": "VALUE = 1"}})
        self.assertEqual(validate_spec(item, names, "x.md")["compiler_status"], "specification_only")

    def test_scans_git_tracked_markdown_and_validates_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "docs").mkdir()
            registry = {"canonical_count": 65, "divisions": [{"id":i, "name":f"Lane{i}"} for i in range(1,66)]}
            (root / "config/masterbot-65-registry.json").write_text(json.dumps(registry), encoding="utf-8")
            (root / "docs/spec.md").write_text("```dreamco-capability-json\n" + json.dumps(sample(ownerDivision="Lane1")) + "\n```", encoding="utf-8")
            (root / "docs/example.md").write_text("```dreamco-capability-json\n" + json.dumps({"example": True, "capabilityId": "example.not.compiled"}) + "\n```", encoding="utf-8")
            import subprocess
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            result = compile_repository(root)
            self.assertEqual(result["valid_specifications"], 1)
            self.assertEqual(result["candidate_ready"], 1)
            self.assertEqual(result["example_blocks_ignored"], 1)
            self.assertFalse(result["execution_performed"])

if __name__ == "__main__":
    unittest.main()
