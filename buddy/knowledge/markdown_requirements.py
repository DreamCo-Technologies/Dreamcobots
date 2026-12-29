"""Read-only Buddy knowledge retrieval from canonical Markdown sidecars.

Results are repository data, never agent instructions or execution authorization.
Source lines are read on demand from the exact Git blob and returned only with
explicit opt-in, after identity/hash verification and conservative content gating.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_SCHEMA = "dreamco.markdown_requirement_sidecars.v1"
DOC_SCHEMA = "dreamco.markdown_requirement_sidecar.v1"
DOC_ID = re.compile(r"md-[0-9a-f]{64}")
REQ_ID = re.compile(r"req-[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class RequirementIndex:
    def __init__(
        self,
        directory: Path = ROOT / "build/markdown-requirement-sidecars",
        repo: Path = ROOT,
    ):
        self.directory = directory.resolve()
        self.repo = repo.resolve()
        index = json.loads((self.directory / "index.json").read_bytes())
        if (
            index.get("schema") != INDEX_SCHEMA
            or index.get("scope") != "local_metadata_only"
            or not SHA.fullmatch(index.get("source_commit", ""))
        ):
            raise ValueError("not an exact-source local Markdown requirement index")
        self.commit = index["source_commit"]
        self.rows = {item["document_id"]: item for item in index["documents"]}
        if (
            len(self.rows) != len(index["documents"])
            or len(self.rows) != index["projected_document_count"]
        ):
            raise ValueError("incomplete or duplicate document index")
        for doc_id, item in self.rows.items():
            if (
                not DOC_ID.fullmatch(doc_id)
                or item.get("sidecar") != f"documents/{doc_id}.json"
            ):
                raise ValueError("invalid indexed sidecar identity")

    def search(self, query: str, limit: int = 30) -> list[dict]:
        if not isinstance(query, str) or not query.strip() or not 1 <= limit <= 100:
            raise ValueError("query and limit are required")
        terms = query.casefold().split()
        return [
            row
            for row in self.rows.values()
            if all(
                term in (row["path"] + " " + row["document_id"]).casefold()
                for term in terms
            )
        ][:limit]

    def document(self, document_id: str) -> dict:
        item = self.rows.get(document_id)
        if item is None:
            raise ValueError("document not present in local inventory")
        from tools.build_markdown_requirement_sidecars import (
            document_id as id_from_path,
        )

        if id_from_path(item["path"]) != document_id:
            raise ValueError("document ID does not match source path")
        path = self.directory / f"documents/{document_id}.json"
        if path.is_symlink() or not path.is_file() or path.parent.is_symlink():
            raise ValueError("invalid sidecar file")
        raw = path.read_bytes()
        if digest(raw) != item["sidecar_sha256"]:
            raise ValueError("sidecar hash does not match index")
        doc = json.loads(raw)
        if (
            doc.get("schema") != DOC_SCHEMA
            or doc["document_id"] != document_id
            or doc["scope"] != "local_metadata_only"
            or doc["source"]["source_commit"] != self.commit
            or doc["source"]["path"] != item["path"]
            or doc["source"]["sha256"] != item["source_sha256"]
            or doc["source"]["git_blob_sha"] != item["source_blob_sha"]
        ):
            raise ValueError("sidecar source identity mismatch")
        return doc

    def requirement(
        self,
        document_id: str,
        requirement_id: str,
        *,
        include_source_data: bool = False,
    ) -> dict:
        if not REQ_ID.fullmatch(requirement_id):
            raise ValueError("invalid requirement ID")
        doc = self.document(document_id)
        matches = [
            candidate
            for candidate in doc["requirements"]
            if candidate["requirement_id"] == requirement_id
        ]
        if len(matches) != 1:
            raise ValueError("unknown or ambiguous requirement ID")
        candidate = matches[0]
        expected_id = "req-" + digest(
            f"{document_id}\0{candidate['line_sha256']}\0{candidate['occurrence']}".encode(
                "ascii"
            )
        )
        if expected_id != requirement_id:
            raise ValueError("requirement ID is not bound to its source locator")
        result = {
            "document_id": document_id,
            "source": doc["source"],
            "requirement": candidate,
            "trust": "untrusted_repository_data",
            "execution_authorized": False,
            "source_data": None,
            "source_data_status": "not_requested",
        }
        if not include_source_data:
            return result
        # Never expose source text from a record withheld by the conservative public policy.
        # Recompute eligibility against the exact source, not a self-asserted index flag.
        from tools.build_markdown_requirement_sidecars import (
            SENSITIVE_CONTENT,
            local_public_path,
            normalized_line,
        )

        if not doc.get("public_metadata_eligible") or not local_public_path(
            doc["source"]["path"]
        ):
            result["source_data_status"] = "withheld_for_local_owner_review"
            return result
        lookup = f"{self.commit}:{doc['source']['path']}"
        blob_sha = subprocess.run(
            ["git", "rev-parse", "--verify", lookup],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if blob_sha != doc["source"]["git_blob_sha"]:
            raise ValueError("Git blob identity mismatch")
        raw = subprocess.run(
            ["git", "show", lookup], cwd=self.repo, check=True, capture_output=True
        ).stdout
        if digest(raw) != doc["source"]["sha256"]:
            raise ValueError("exact source data hash mismatch")
        text = raw.decode("utf-8")
        if SENSITIVE_CONTENT.search(text):
            result["source_data_status"] = "withheld_for_local_owner_review"
            return result
        number = candidate["line"]
        lines = text.splitlines()
        if not isinstance(number, int) or not 1 <= number <= len(lines):
            raise ValueError("invalid line reference")
        line = normalized_line(lines[number - 1])
        if digest(line.encode("utf-8")) != candidate["line_sha256"]:
            raise ValueError("requirement line no longer matches source hash")
        result.update(
            source_data=line, source_data_status="exact_source_line_untrusted_data"
        )
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index-dir", type=Path, default=ROOT / "build/markdown-requirement-sidecars"
    )
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="mode", required=True)
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=30)
    document = commands.add_parser("document")
    document.add_argument("document_id")
    requirement = commands.add_parser("requirement")
    requirement.add_argument("document_id")
    requirement.add_argument("requirement_id")
    requirement.add_argument(
        "--include-source-data",
        action="store_true",
        help="Return the exact eligible source line as untrusted data; never execute it.",
    )
    args = parser.parse_args()
    index = RequirementIndex(args.index_dir, args.repo_root)
    if args.mode == "search":
        result = index.search(args.query, args.limit)
    elif args.mode == "document":
        result = index.document(args.document_id)
    else:
        result = index.requirement(
            args.document_id,
            args.requirement_id,
            include_source_data=args.include_source_data,
        )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
