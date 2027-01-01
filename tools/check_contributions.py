"""Friendly checker for "Help train Buddy" contributions.

Checks every file under contributions/ (or only the files you name) and explains each
problem in plain words with a fix. Uses only the Python standard library, plus the repo's
existing lesson validator, so it runs in seconds on any machine.

    python3 tools/check_contributions.py              # check everything
    python3 tools/check_contributions.py FILE ...     # check only these files
    python3 tools/check_contributions.py --include-examples   # also check the _example files
    python3 tools/check_contributions.py --divisions  # list division numbers and names

Exit code 0 = all good, 1 = something to fix.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "contributions"
sys.path.insert(0, str(ROOT / "tools"))
from validate_original_lesson import validate_lesson

MAX_BYTES = 512 * 1024
MEDIA = {
    ".wav",
    ".mp3",
    ".m4a",
    ".flac",
    ".ogg",
    ".aac",
    ".mp4",
    ".mov",
    ".webm",
    ".avi",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".heic",
    ".bmp",
    ".tif",
    ".tiff",
}
ALLOWED = {
    "lessons": {".json"},
    "rated-examples": {".jsonl"},
    "jobs": {".json"},
    "eval-sets": {".jsonl"},
    "arena": {
        ".json",
        ".py",
        ".js",
        ".ts",
        ".rs",
        ".c",
        ".cpp",
        ".h",
        ".hpp",
        ".go",
        ".swift",
        ".kt",
        ".java",
        ".txt",
        ".jsonl",
        ".md",
    },
}
LICENSES = {"own-work", "CC0-1.0", "CC-BY-4.0", "MIT", "Apache-2.0"}
LEAK_PATTERNS = [
    (re.compile(r"sk_(live|test)_[0-9A-Za-z]{10,}"), "a Stripe key"),
    (re.compile(r"(ghp|gho|ghs|github_pat)_[0-9A-Za-z_]{20,}"), "a GitHub token"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "an AWS key"),
    (re.compile(r"sk-[A-Za-z0-9_-]{20,}"), "an API key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}"), "a Slack token"),
]
# Simple personal-data patterns. Example domains (example.com) are allowed.
EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@(?!example\.(com|org)\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
PHONE = re.compile(r"(?<!\d)(\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")

LESSON_FIXES = {
    "missing required field": "Add that field. Copy contributions/lessons/_example.json to see every field.",
    "division_id": "Use a division number from 1 to 65 (run: python3 tools/check_contributions.py --divisions).",
    "learning objectives": "List at least 2 things the learner will be able to do.",
    "original explanation": "Write at least a few sentences in your own words.",
    "practice": "Add at least 2 practice tasks (guided, independent or stretch).",
    "assessment": "Add 3 questions and 3 answers.",
    "HTTPS source URL": "Put the https:// link of what inspired the lesson in provenance.source_url.",
    "source_material_copied": "Set rights.source_material_copied to false and write the lesson in your own words.",
    "training remains disabled": "Leave rights.training_allowed as false. A maintainer turns training on after review.",
    "third-party": "Remove copied material from other people and set third_party_material_included to false.",
}


class Report:
    def __init__(self) -> None:
        self.problems: list[tuple[str, str, str]] = []
        self.checked = 0

    def add(self, path: Path, problem: str, fix: str) -> None:
        self.problems.append((str(path.relative_to(ROOT)), problem, fix))


def need(
    report: Report, path: Path, where: str, item: dict, fields: dict[str, type]
) -> bool:
    ok = True
    for name, kind in fields.items():
        value = item.get(name)
        if value is None or (isinstance(value, str) and not value.strip()):
            report.add(
                path,
                f"{where}: '{name}' is missing or empty.",
                f"Add a '{name}' value.",
            )
            ok = False
        elif not isinstance(value, kind):
            report.add(
                path,
                f"{where}: '{name}' should be {kind.__name__}.",
                f"Change '{name}' to a {kind.__name__}.",
            )
            ok = False
    return ok


def check_rights(report: Report, path: Path, where: str, item: dict) -> None:
    rights = item.get("rights")
    if not isinstance(rights, dict):
        report.add(
            path,
            f"{where}: there is no 'rights' section.",
            'Add "rights": {"license": "own-work", "i_have_the_right_to_share": true}.',
        )
        return
    if rights.get("license") not in LICENSES:
        report.add(
            path,
            f"{where}: license '{rights.get('license')}' is not on the allowed list.",
            f"Use one of: {', '.join(sorted(LICENSES))}.",
        )
    if rights.get("i_have_the_right_to_share") is not True:
        report.add(
            path,
            f"{where}: you have not confirmed you may share this.",
            'Set "i_have_the_right_to_share": true only if it is your own work or openly licensed.',
        )
    if rights.get("contains_real_person_voice_or_image"):
        report.add(
            path,
            f"{where}: it says it contains a real person's voice or image.",
            "Remove it. Voices and faces can only come from the person's own Buddy account, with their approval.",
        )


def check_text(report: Report, path: Path, text: str) -> None:
    # Only the kind of leak is reported, never the matched text.
    for pattern, label in LEAK_PATTERNS:
        if pattern.search(text):
            report.add(
                path,
                f"This file looks like it contains {label}.",
                "Delete it from the file, and change that key wherever it is used, because it is now exposed.",
            )
    if EMAIL.search(text):
        report.add(
            path,
            "This file contains an email address.",
            "Remove personal contact details, or use name@example.com.",
        )
    if PHONE.search(text):
        report.add(
            path, "This file contains what looks like a phone number.", "Remove it."
        )


def read_jsonl(report: Report, path: Path, text: str) -> list[dict]:
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as err:
            report.add(
                path,
                f"Line {n} is not valid JSON ({err.msg}).",
                "Each line must be one complete JSON object. Check for a missing quote, comma or brace.",
            )
            continue
        if not isinstance(row, dict):
            report.add(path, f"Line {n} is not a JSON object.", "Wrap the line in { }.")
            continue
        rows.append(row)
    if not rows:
        report.add(path, "The file has no entries.", "Add at least one line.")
    return rows


def check_lesson(report, path, item):
    for err in validate_lesson(item):
        fix = next(
            (f for key, f in LESSON_FIXES.items() if key in err),
            "See contributions/lessons/_example.json.",
        )
        report.add(path, f"Lesson: {err}.", fix)


def check_rated(report, path, rows):
    for n, row in enumerate(rows, 1):
        where = f"Line {n}"
        need(report, path, where, row, {"prompt": str, "response": str, "why": str})
        rating = row.get("rating")
        if (
            not isinstance(rating, int)
            or isinstance(rating, bool)
            or not 1 <= rating <= 5
        ):
            report.add(
                path,
                f"{where}: 'rating' must be a whole number from 1 to 5.",
                "Use 5 for great, 1 for bad.",
            )
        check_rights(report, path, where, row)


def check_job(report, path, item):
    if need(
        report,
        path,
        "Job",
        item,
        {
            "job_id": str,
            "division_id": int,
            "goal": str,
            "steps": list,
            "done_when": list,
        },
    ):
        if not 1 <= item["division_id"] <= 65:
            report.add(
                path,
                "Job: 'division_id' must be from 1 to 65.",
                "Pick the division this job belongs to.",
            )
        if len(item["steps"]) < 2:
            report.add(
                path,
                "Job: it needs at least 2 steps.",
                "Break the job into small steps a learner can follow.",
            )
        if not item["done_when"]:
            report.add(
                path,
                "Job: 'done_when' is empty.",
                "Say how anyone can check the job was done right.",
            )
        if item.get("needs_approval_for") is None:
            report.add(
                path,
                "Job: 'needs_approval_for' is missing.",
                "List actions that need a human yes (spending, sending, posting), or use [].",
            )
    check_rights(report, path, "Job", item)


def check_eval(report, path, rows):
    seen = set()
    for n, row in enumerate(rows, 1):
        where = f"Line {n}"
        need(report, path, where, row, {"id": str, "prompt": str})
        if not (row.get("expected") or row.get("criteria")):
            report.add(
                path,
                f"{where}: it needs 'expected' (the right answer) or 'criteria' (how to judge).",
                "Add one of them.",
            )
        if row.get("id") in seen:
            report.add(
                path,
                f"{where}: id '{row.get('id')}' is used twice.",
                "Give each line its own id.",
            )
        seen.add(row.get("id"))
        check_rights(report, path, where, row)


def check_arena(report, path, item):
    need(
        report,
        path,
        "Arena submission",
        item,
        {"challenge_id": str, "language": str, "entrypoint": str},
    )
    entry = item.get("entrypoint")
    if isinstance(entry, str) and entry and not (path.parent / entry).exists():
        report.add(
            path,
            f"Arena submission: the entrypoint file '{entry}' is not in this folder.",
            "Add the file, or fix the name in submission.json.",
        )
    check_rights(report, path, "Arena submission", item)


def check_file(report: Report, path: Path, examples: bool = False) -> None:
    rel = path.relative_to(BASE)
    kind = rel.parts[0] if len(rel.parts) > 1 else ""
    name = path.name
    if name.lower() == "readme.md":
        return  # guides are not contributions
    if not examples and any(part.startswith("_") for part in rel.parts):
        return  # examples are checked by the tests, not counted as contributions
    report.checked += 1
    ext = path.suffix.lower()
    if ext in MEDIA:
        report.add(
            path,
            "Voice, image and video files can't be added here.",
            "Upload voices and faces in your own Buddy account, where the owner approves who may use them.",
        )
        return
    if kind not in ALLOWED:
        report.add(
            path,
            f"'{rel.parts[0]}' is not a contribution folder.",
            f"Put the file in one of: {', '.join(sorted(ALLOWED))}.",
        )
        return
    if ext not in ALLOWED[kind]:
        report.add(
            path,
            f"A '{ext or 'no extension'}' file doesn't belong in {kind}/.",
            f"Use: {', '.join(sorted(ALLOWED[kind]))}.",
        )
        return
    if path.stat().st_size > MAX_BYTES:
        report.add(
            path, "The file is bigger than 512 KB.", "Split it into smaller files."
        )
        return
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        report.add(path, "The file is not plain UTF-8 text.", "Save it as UTF-8 text.")
        return
    check_text(report, path, text)
    if kind == "arena" and name != "submission.json":
        return
    if ext == ".jsonl":
        rows = read_jsonl(report, path, text)
        (check_rated if kind == "rated-examples" else check_eval)(report, path, rows)
        return
    try:
        item = json.loads(text)
    except json.JSONDecodeError as err:
        report.add(
            path,
            f"This is not valid JSON (line {err.lineno}: {err.msg}).",
            "Paste it into a JSON checker, or compare with the _example file in the same folder.",
        )
        return
    if not isinstance(item, dict):
        report.add(path, "The file should hold one JSON object.", "Wrap it in { }.")
        return
    {"lessons": check_lesson, "jobs": check_job, "arena": check_arena}[kind](
        report, path, item
    )


def print_divisions() -> int:
    manifest = ROOT / "config/generated/division-model-manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    rows = (
        next(v for v in data.values() if isinstance(v, list))
        if isinstance(data, dict)
        else data
    )
    for row in sorted(rows, key=lambda r: r["division_id"]):
        print(f"{row['division_id']:>3}  {row['division_name']}")
    return 0


def main(argv: list[str]) -> int:
    if "--divisions" in argv:
        return print_divisions()
    examples = "--include-examples" in argv
    argv = [a for a in argv if a != "--include-examples"]
    if argv:
        paths = []
        for a in argv:
            p = (ROOT / a).resolve() if not Path(a).is_absolute() else Path(a)
            if p.is_file() and BASE in p.parents:
                paths.append(p)
    else:
        paths = sorted(p for p in BASE.rglob("*") if p.is_file())
    report = Report()
    for p in paths:
        check_file(report, p, examples)
    if report.problems:
        print(f"Found {len(report.problems)} thing(s) to fix:\n")
        for path, problem, fix in report.problems:
            print(f"  {path}\n    Problem: {problem}\n    Fix:     {fix}\n")
        print(
            "Push a new commit after fixing and this check runs again. Stuck? Comment on your pull request."
        )
        return 1
    print(
        f"All good: {report.checked} contribution file(s) checked. Thank you for helping train Buddy!"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
