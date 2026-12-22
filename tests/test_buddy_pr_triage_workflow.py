from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-pr-read-only-triage.yml"

EXPECTED_WORKFLOWS = (
    "Repository Test Matrix",
    "CodeQL Security Scan",
    "Code Trust Gate",
    "DreamCo PR Quality Gate",
    "DreamCo Core Health",

