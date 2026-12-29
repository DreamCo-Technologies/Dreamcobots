"""Materialize the canonical Markdown audit into exact-source JSON sidecars.

No Markdown text, notes, arbitrary URLs or evidence payloads are copied.
Candidate line IDs point back to the original Git blob for local retrieval.
A sidecar or candidate is never proof of implementation, execution or mastery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path, PurePosixPath
from urllib.parse import quote

if __package__:
    from .audit_markdown_implementation_gaps import candidate_paths, classify_reference
else:
    from audit_markdown_implementation_gaps import candidate_paths, classify_reference

ROOT = Path(__file__).resolve().parents[1]
AUDIT = "config/markdown-requirements-audit.json"
POLICY = "config/buddy/markdown-implementation-gap-policy.json"
REPO = "DreamCo-Technologies/Dreamcobots"
INDEX_SCHEMA = "dreamco.markdown_requirement_sidecars.v1"
DOC_SCHEMA = "dreamco.markdown_requirement_sidecar.v1"
CHECKS = (
    "read_studied",
    "requirements_extracted",
    "implementation_traced",
    "tests_verified",
    "pages_verified",
    "links_verified",
    "conflicts_resolved",
    "owner_reviewed",
)
CHECK_STATES = {"pending", "in_progress", "complete", "blocked"}
AUDIT_STATES = {"not_started", "in_progress", "completed", "blocked"}
DOC_ID = re.compile(r"md-[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# Same candidate vocabulary as the owning implementation-gap audit.
ACTION = re.compile(
    r"\b(must|should|shall|required|needs to|implement|build|create|support|enable|provide|automate|verify|test|deploy)\b",
    re.IGNORECASE,
)
FENCE = re.compile(r"^\s{0,3}(\x60{3,}|~{3,})(.*)$")
CHECKBOX = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+\[[ xX]\]\s+")
SENSITIVE_PATH = re.compile(
    r"(?:^|[./_-])(?:private|secret[s]?|credentials?|token[s]?|chat[s]?|conversations?|"
    r"email[s]?|gmail|memory|holdouts?|vault|customer[s]?|personal|identity|transcript[s]?)(?:$|[./_-])",
    re.IGNORECASE,
)
# Defense in depth; raw content is never part of either projection.
SENSITIVE_CONTENT = re.compile(
    r"github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|"
    r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"chatgpt\.com/(?:c|share)/[A-Za-z0-9_-]{10,}|"
    r"(?:Authorization\s*:\s*Bearer)\s+[A-Za-z0-9._-]{16,}",
    re.IGNORECASE,
)
PUBLIC_PREFIX = ("docs/", "bots/", "buddy/", "study_packs/", "website/")
PUBLIC_ROOT_FILES = {
    "README.md",
    "START_HERE.md",
    "BUDDY_ENGINEERING_INDEX.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(payload: dict) -> bytes:
    return (
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode()


def git(root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=root, input=stdin, check=True, capture_output=True
    ).stdout


def tracked_tree(root: Path, commit: str) -> dict[str, tuple[str, str, int]]:
    result = {}
    for entry in git(root, "ls-tree", "-r", "-l", "-z", commit).split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, sha, raw_size = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", "surrogateescape")
        if kind == "blob":
            if path in result:
                raise ValueError("duplicate Git tree path")
            result[path] = (mode, sha, int(raw_size))
    return result


def blob_batch(root: Path, object_ids: list[str]) -> dict[str, bytes]:
    ids = sorted(set(object_ids))
    if not ids:
        return {}
    output = git(
        root, "cat-file", "--batch", stdin=("\n".join(ids) + "\n").encode("ascii")
    )
    offset = 0
    result = {}
    for expected in ids:
        end = output.index(b"\n", offset)
        oid, kind, size = output[offset:end].decode("ascii").split()
        if oid != expected or kind != "blob":
            raise ValueError("Git returned unexpected blob")
        start = end + 1
        offset = start + int(size)
        if output[offset : offset + 1] != b"\n":
            raise ValueError("invalid Git blob stream")
        result[oid] = output[start:offset]
        offset += 1
    if offset != len(output):
        raise ValueError("unexpected trailing Git blob stream")
    return result


def local_public_path(path: str) -> bool:
    """Conservative metadata allowlist; never grants access to source content."""
    pieces = PurePosixPath(path).parts
    return bool(
        (path in PUBLIC_ROOT_FILES or path.startswith(PUBLIC_PREFIX))
        and all(not piece.startswith(".") for piece in pieces)
        and re.fullmatch(r"[A-Za-z0-9_./-]+", path)
        and not SENSITIVE_PATH.search(path)
        and not re.search(r"r[e]plit|\bi[b]m\b|w[a]tson", path, re.IGNORECASE)
    )


def document_id(path: str) -> str:
    return "md-" + digest(("document:v1\0" + path).encode("utf-8", "surrogateescape"))


def normalized_line(line: str) -> str:
    return " ".join(line.split())


def references(
    line: str, source_path: str, paths: set[str], policy: dict
) -> tuple[list[dict], int]:
    tracked = set()
    unresolved = 0
    for token in sorted(candidate_paths(line)):
        candidates = [
            token,
            posixpath.normpath(posixpath.join(posixpath.dirname(source_path), token)),
        ]
        resolved = next((path for path in candidates if path in paths), None)
        if resolved is None or resolved.startswith("../"):
            unresolved += 1
        else:
            tracked.add(resolved)
    return [
        {"path": path, "kind": classify_reference(path, policy)}
        for path in sorted(tracked)
    ], unresolved


def extract_candidates(
    path: str, text: str, paths: set[str], policy: dict
) -> list[dict]:
    doc_id = document_id(path)
    occurrences: Counter = Counter()
    requirements = []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if match:
            marker, suffix = match.groups()
            if fence is None:
                fence = (marker[0], len(marker))
            elif (
                marker[0] == fence[0] and len(marker) >= fence[1] and not suffix.strip()
            ):
                fence = None
            continue
        if fence or not line.strip() or line.lstrip().startswith((">", "<!--")):
            continue
        checkbox = bool(CHECKBOX.match(line))
        if not checkbox and not ACTION.search(line):
            continue
        normal = normalized_line(line)
        line_sha = digest(normal.encode("utf-8"))
        occurrences[line_sha] += 1
        req_id = "req-" + digest(
            f"{doc_id}\0{line_sha}\0{occurrences[line_sha]}".encode("ascii")
        )
        refs, unresolved = references(line, path, paths, policy)
        requirements.append(
            {
                "requirement_id": req_id,
                "line": number,
                "line_sha256": line_sha,
                "occurrence": occurrences[line_sha],
                "candidate_kind": "checklist_item" if checkbox else "actionable_line",
                "review_status": "candidate_review_required",
                "execution_verified": False,
                "tracked_references": refs,
                "unresolved_reference_count": unresolved,
            }
        )
    return requirements


def audit_status(item: dict | None, blob_sha: str) -> dict:
    if item is None or item.get("blob_sha") != blob_sha:
        return {
            "audit_state": "stale_or_missing",
            "exact_source_match": False,
            "checklist": {key: "pending" for key in CHECKS},
            "exact_source_evidence_count": 0,
        }
    checklist = item.get("checklist", {})
    state = item.get("audit_state")
    if (
        set(checklist) != set(CHECKS)
        or any(v not in CHECK_STATES for v in checklist.values())
        or state not in AUDIT_STATES
    ):
        raise ValueError("invalid canonical audit state or checklist")
    # A source-review receipt is not runtime proof; never copy arbitrary evidence text.
    evidence_count = sum(
        isinstance(row, dict) and row.get("blob_sha") == blob_sha
        for row in item.get("evidence", [])
    )
    if state == "completed" and (
        not all(v == "complete" for v in checklist.values()) or not evidence_count
    ):
        raise ValueError("completed audit lacks matching-source review evidence")
    return {
        "audit_state": state,
        "exact_source_match": True,
        "checklist": checklist,
        "exact_source_evidence_count": evidence_count,
    }


def build(root: Path, ref: str = "HEAD") -> tuple[dict[str, dict], dict[str, dict]]:
    commit = (
        git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").decode("ascii").strip()
    )
    if not SHA.fullmatch(commit):
        raise ValueError("invalid Git commit identity")
    tree = tracked_tree(root, commit)
    audit = json.loads(git(root, "show", f"{commit}:{AUDIT}"))
    policy = json.loads(git(root, "show", f"{commit}:{POLICY}"))
    if audit.get("schema") != "dreamco.markdown_requirements_audit.v1":
        raise ValueError("unexpected canonical audit schema")
    old = {row["path"]: row for row in audit["items"]}
    if len(old) != len(audit["items"]):
        raise ValueError("duplicate audit paths")
    paths = {
        path for path, (mode, _, _) in tree.items() if mode in ("100644", "100755")
    }
    documents = sorted(path for path in tree if path.lower().endswith((".md", ".mdx")))
    if not documents:
        raise ValueError("empty tracked Markdown inventory")
    blobs = blob_batch(root, [tree[path][1] for path in documents])
    local = {}
    public = {}
    for path in documents:
        mode, oid, size = tree[path]
        raw = blobs[oid]
        if len(raw) != size:
            raise ValueError("Git tree/blob size mismatch")
        scan_state = "indexed"
        text = ""
        if mode not in ("100644", "100755"):
            scan_state = "blocked_nonregular_blob"
        else:
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                scan_state = "blocked_non_utf8"
        candidates = (
            extract_candidates(path, text, paths, policy)
            if scan_state == "indexed"
            else []
        )
        doc_id = document_id(path)
        safe = (
            scan_state == "indexed"
            and local_public_path(path)
            and not SENSITIVE_CONTENT.search(text)
        )
        source = {
            "path": path,
            "git_blob_sha": oid,
            "sha256": digest(raw),
            "size_bytes": size,
            "source_commit": commit,
            "kind": "git_tracked_markdown",
            "source_url": f"https://github.com/{REPO}/blob/{commit}/{quote(path, safe='/', errors='surrogatepass')}",
        }
        review = audit_status(old.get(path), oid)
        doc = {
            "schema": DOC_SCHEMA,
            "document_id": doc_id,
            "source": source,
            "scope": "local_metadata_only",
            "public_metadata_eligible": safe,
            "scan_state": scan_state,
            "source_review": review,
            "requirement_count": len(candidates),
            "requirements": candidates,
            "execution_verified": False,
            "trust": "untrusted_repository_data",
        }
        local[f"documents/{doc_id}.json"] = doc
        if safe:
            # Only structured IDs/line locators; no raw text, line hashes or arbitrary references.
            public_doc = {
                "schema": DOC_SCHEMA,
                "document_id": doc_id,
                "source": source,
                "scope": "public_safe_metadata_only",
                "scan_state": scan_state,
                "source_review": review,
                "requirement_count": len(candidates),
                "execution_verified": False,
                "requirements": [
                    {
                        key: row[key]
                        for key in (
                            "requirement_id",
                            "line",
                            "candidate_kind",
                            "review_status",
                            "execution_verified",
                        )
                    }
                    for row in candidates
                ],
            }
            public[f"documents/{doc_id}.json"] = public_doc

    def index(projection: dict[str, dict], scope: str) -> dict:
        rows = [
            {
                "document_id": doc["document_id"],
                "path": doc["source"]["path"],
                "source_blob_sha": doc["source"]["git_blob_sha"],
                "source_sha256": doc["source"]["sha256"],
                "sidecar": name,
                "sidecar_sha256": digest(canonical(doc)),
                "audit_state": doc["source_review"]["audit_state"],
                "scan_state": doc["scan_state"],
                "requirement_count": doc["requirement_count"],
            }
            for name, doc in sorted(
                projection.items(), key=lambda pair: pair[1]["source"]["path"]
            )
        ]
        return {
            "schema": INDEX_SCHEMA,
            "source_commit": commit,
            "scope": scope,
            "tracked_markdown_count": len(documents),
            "projected_document_count": len(rows),
            "withheld_document_count": len(documents) - len(rows),
            "candidate_requirement_count": sum(
                row["requirement_count"] for row in rows
            ),
            "audit_state_counts": dict(
                sorted(Counter(row["audit_state"] for row in rows).items())
            ),
            "blocked_scan_count": sum(row["scan_state"] != "indexed" for row in rows),
            "execution_verified_count": 0,
            "documents": rows,
            "truth_boundary": "Coverage means source sidecars exist; candidate extraction and source review do not prove executable requirements.",
        }

    local["index.json"] = index(local, "local_metadata_only")
    public["index.json"] = index(public, "public_safe_metadata_only")
    return local, public


def actual_files(output: Path) -> set[str]:
    if not output.exists():
        return set()
    if output.is_symlink() or not output.is_dir():
        raise ValueError("invalid projection output directory")
    names = set()
    for path in output.rglob("*"):
        if path.is_symlink():
            raise ValueError("refusing symlink within generated outputs")
        relative = path.relative_to(output).as_posix()
        if path.is_dir():
            if relative != "documents":
                raise ValueError("unknown directory in projection output")
        elif path.is_file():
            if relative != "index.json" and not re.fullmatch(
                r"documents/md-[0-9a-f]{64}\.json", relative
            ):
                raise ValueError("unknown file in projection output")
            names.add(relative)
        else:
            raise ValueError("nonregular projection output")
    return names


def materialize(output: Path, projection: dict[str, dict], *, check: bool) -> bool:
    for parent in (output, *output.parents):
        if parent.is_symlink():
            raise ValueError("refusing symlinked projection output path")
    old = actual_files(output)
    expected = {name: canonical(payload) for name, payload in projection.items()}
    if check:
        return old == set(expected) and all(
            (output / name).read_bytes() == value for name, value in expected.items()
        )
    # All files are deterministic and limited to this explicitly named generated directory.
    # Index is written last; a interrupted run is detected by --check and digest validation.
    for name in sorted(expected, key=lambda name: name == "index.json"):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temporary = Path(temp.name)
            temp.write(expected[name])
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    for name in old - set(expected):
        (output / name).unlink()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--local-output", type=Path)
    parser.add_argument("--public-output", type=Path)
    parser.add_argument("--public-only", action="store_true")
    args = parser.parse_args()
    root = args.repo_root.resolve()
    local, public = build(root, args.ref)
    local_out = args.local_output or root / "build/markdown-requirement-sidecars"
    public_out = (
        args.public_output or root / "website/data/markdown-requirement-sidecars"
    )
    if local_out.resolve() == public_out.resolve():
        raise ValueError("local and public projection outputs must differ")
    ok = materialize(public_out, public, check=args.check)
    if not args.public_only:
        ok = materialize(local_out, local, check=args.check) and ok
    print(
        json.dumps(
            {
                "ok": ok,
                "source_commit": local["index.json"]["source_commit"],
                "local_documents": local["index.json"]["tracked_markdown_count"],
                "public_documents": public["index.json"]["projected_document_count"],
                "candidate_requirements": local["index.json"][
                    "candidate_requirement_count"
                ],
                "blocked_scans": local["index.json"]["blocked_scan_count"],
                "audit_state_counts": local["index.json"]["audit_state_counts"],
            }
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
