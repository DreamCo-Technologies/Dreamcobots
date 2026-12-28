#!/usr/bin/env python3
"""Git-only, pinned-commit freeCodeCamp challenge candidate ingester."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, tempfile
from pathlib import Path
from typing import Any
REPOSITORY = "https://github.com/freeCodeCamp/freeCodeCamp.git"
ALLOWED_PREFIX = "curriculum/challenges/english/"
BLOCKED_PARTS = {"assets", "images", "videos", "video", "media", "third-party", "third_party", "vendor", "node_modules"}
BSD_MARKER = "BSD 3-Clause License"
class IngestError(RuntimeError): pass
def sha256_bytes(value: bytes) -> str: return hashlib.sha256(value).hexdigest()
def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout
def parse_front_matter(markdown: str) -> dict[str, Any]:
    import yaml
    match = re.match(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", markdown, re.S)
    if not match: return {}
    value = yaml.safe_load(match.group(1)) or {}
    if not isinstance(value, dict): raise IngestError("YAML front matter must be a mapping")
    return value
def split_sections(markdown: str) -> dict[str, str]:
    matches = list(re.finditer(r"(?m)^#{1,6}\s+--([a-z0-9_-]+)--\s*$", markdown))
    return {m.group(1): markdown[m.end():(matches[i+1].start() if i+1 < len(matches) else len(markdown))].strip()
            for i, m in enumerate(matches)}
def strip_external_media_and_links(value: str) -> str:
    value = re.sub(r"(?is)<(img|video|audio|iframe)\b[^>]*>.*?</\1\s*>", "", value)
    value = re.sub(r"(?is)<(img|video|audio|iframe)\b[^>]*/?>", "", value)
    value = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"\[([^\]]+)\]\((?:https?://|//)[^)]*\)", r"\1", value)
    return re.sub(r"https?://\S+", "", value).strip()
def is_allowed_path(path: str) -> bool:
    parts = Path(path).parts
    lower_parts = [p.lower() for p in parts]
    known_third_party = any(
        part.startswith("top-") or part in {"the-odin-project", "project-euler"}
        for part in lower_parts
    )
    return (path.startswith(ALLOWED_PREFIX) and Path(path).suffix.lower() == ".md"
            and not known_third_party
            and not any(p in BLOCKED_PARTS for p in lower_parts)
            and not Path(path).name.lower().endswith(("-video.md", "_video.md")))
def challenge_record(path: str, raw: str, commit: str, license_sha: str) -> dict[str, Any] | None:
    # Exclude known third-party curriculum content licensed separately from the
    # repository root, even if its markdown file is stored under the BSD repo.
    if re.search(r"the\s+odin\s+project|odin-project|project\s+euler", raw, re.I):
        return None
    metadata, sections = parse_front_matter(raw), split_sections(raw)
    description = strip_external_media_and_links(sections.get("description", ""))
    assignment = strip_external_media_and_links(sections.get("assignment", ""))
    question = strip_external_media_and_links(sections.get("text", ""))
    instruction = "\n\n".join(p for p in (description, assignment, question) if p)
    if not instruction: return None
    seed = metadata.get("challengeSeed") or sections.get("seed") or sections.get("before-user-code")
    tests = metadata.get("challengeTests")
    test_sections = {k: strip_external_media_and_links(v) for k, v in sections.items()
                     if "test" in k or k in {"hints", "questions", "answers"}}
    return {
        "schema": "dreamco.bootcamp.source_candidate.v1",
        "source": {"repository": "freeCodeCamp/freeCodeCamp", "path": path, "commit_sha": commit,
                   "license_id": "BSD-3-Clause", "license_notice_path": "BSD-3-Clause-LICENSE.txt",
                   "license_text_sha256": license_sha},
        "source_content_sha256": sha256_bytes(raw.encode("utf-8")),
        "challenge_id": str(metadata.get("id") or Path(path).stem),
        "title": str(metadata.get("title") or Path(path).stem),
        "challenge_type": metadata.get("challengeType"), "instruction": instruction,
        "starter_code": seed if seed is not None else None,
        "tests": tests if tests is not None else test_sections or None,
        "target_solution": None, "solution_status": "not_present_or_not_independently_verified",
        "division_tag": None, "subject_tags": [p for p in Path(path).parts[3:-1] if p],
        "rights_status": "candidate_requires_file_level_rights_review", "training_approved": False,
        "attribution_required": True, "trademark_endorsement_permitted": False,
        "excluded_media_and_external_destinations": True}
def collect_candidates(repo: Path, commit: str):
    actual = git(repo, "rev-parse", "HEAD").strip()
    if actual != commit: raise IngestError(f"checked out commit {actual} does not match requested {commit}")
    license_text = git(repo, "show", f"{commit}:LICENSE.md")
    if not license_text.startswith(BSD_MARKER): raise IngestError("root LICENSE.md is not recognized as BSD 3-Clause")
    license_sha = sha256_bytes(license_text.encode("utf-8"))
    paths = git(repo, "ls-tree", "-r", "--name-only", commit, "--", ALLOWED_PREFIX).splitlines()
    nested = [p for p in paths if Path(p).name.lower().startswith("license")]
    excluded = []
    for license_path in nested:
        nested_text = git(repo, "show", f"{commit}:{license_path}")
        if not nested_text.startswith(BSD_MARKER): excluded.append(str(Path(license_path).parent).rstrip(".") + "/")
    candidates = []
    for path in paths:
        if not is_allowed_path(path) or any(path.startswith(prefix) for prefix in excluded): continue
        raw = git(repo, "show", f"{commit}:{path}")
        if len(raw.encode("utf-8")) > 1_000_000: continue
        record = challenge_record(path, raw, commit, license_sha)
        if record: candidates.append(record)
    return candidates, license_text, actual
def write_candidates(output: Path, candidates, license_text: str, commit: str):
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        for record in candidates: handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    license_path = output.parent / "BSD-3-Clause-LICENSE.txt"
    license_path.write_text(license_text, encoding="utf-8")
    manifest = {"schema": "dreamco.bootcamp.ingest_manifest.v1",
        "source_repository": "freeCodeCamp/freeCodeCamp", "source_commit_sha": commit,
        "license_id": "BSD-3-Clause", "license_notice_file": license_path.name,
        "license_notice_sha256": sha256_bytes(license_text.encode("utf-8")),
        "candidate_count": len(candidates), "training_approved": False,
        "rights_review": "required_per_file_and_intended_use",
        "solution_policy": "missing_or_unverified_solutions_are_null_not_generated",
        "website_scraping_used": False,
        "excluded_upstream_license_sources": [{"path": "curriculum/licenses/the-odin-project.txt",
            "license_id": "CC-BY-NC-SA-4.0", "included": False,
            "reason": "separate noncommercial/share-alike license"}]}
    (output.parent / "ingest-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, help="Exact 40-character freeCodeCamp Git commit SHA")
    parser.add_argument("--output", type=Path, default=Path("artifacts/freecodecamp-candidates/challenges.jsonl"))
    parser.add_argument("--export-candidates", action="store_true", help="Write review candidates and license/provenance sidecars; never approves training")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit): parser.error("--commit must be an exact 40-character lowercase Git SHA")
    with tempfile.TemporaryDirectory(prefix="dreamco-fcc-") as temporary:
        repo = Path(temporary) / "freeCodeCamp"
        subprocess.run(["git", "clone", "--filter=blob:none", "--no-checkout", REPOSITORY, str(repo)], check=True, capture_output=True, text=True)
        subprocess.run(["git", "-C", str(repo), "fetch", "--depth=1", "origin", args.commit], check=True, capture_output=True, text=True)
        subprocess.run(["git", "-C", str(repo), "checkout", "--detach", "FETCH_HEAD"], check=True, capture_output=True, text=True)
        candidates, license_text, actual = collect_candidates(repo, args.commit)
    if args.export_candidates: write_candidates(args.output, candidates, license_text, actual)
    print(json.dumps({"source_repository": "freeCodeCamp/freeCodeCamp", "commit_sha": actual,
        "candidate_count": len(candidates), "exported": bool(args.export_candidates),
        "training_approved": False, "website_scraping_used": False,
        "note": "Candidate extraction is not legal approval, solution verification, or model-training authorization."}, indent=2))
    return 0
if __name__ == "__main__": raise SystemExit(main())
