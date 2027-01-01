"""Build the starter model's first-party training corpus.

Only DreamCo-written sources are read: study plans, learn-by-doing jobs and repository
documents. Each bot's own division course is kept out, so its course can be scored on text
the starter model never read. Each file is scanned for secret-like text and skipped if any is found.
About one file in ten is held out by a stable hash, so no held-out text is ever trained on.

Needs the owner's approval in data/training/source_registry.json; without it this refuses to run.
Every file must be inside that approval's listed paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rights

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "dreamco-learn-by-doing-jobs": [
        "website/data/skill-sims.json",
        "website/data/division-jobs.json",
    ],
    "dreamco-institute-programs": ["website/data/dreamco-institute-programs.json"],
    "dreamco-repository-docs": ["docs/**/*.md"],
}
EXCLUDE = re.compile(r"(THIRD_PARTY|NOTICE|LICENSE|CHANGELOG)", re.IGNORECASE)
SECRET = re.compile(
    r"(sk_live_|sk_test_|rk_live_|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|github_pat_|xox[bpa]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{20,}\.eyJ)"
)
HOLDOUT_EVERY = 10


def strings(value):
    if isinstance(value, str):
        if len(value) > 2 and not re.fullmatch(r"[\w./:#-]+", value):
            yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def file_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="strict")
    if path.suffix == ".json":
        return "\n".join(strings(json.loads(raw)))
    return raw


def is_holdout(relative: str) -> bool:
    return int(hashlib.sha256(relative.encode()).hexdigest(), 16) % HOLDOUT_EVERY == 0


def build(max_train_bytes: int, out_dir: Path | None = None, root: Path = ROOT) -> dict:
    # Fail closed before reading anything: no current approval, no corpus.
    entry = rights.approval(rights.APPROVAL_KEY, rights.registry_path(root))
    allowed = rights.approved_files(entry, root)
    out_dir = out_dir or root / "data/buddy-authorized-corpora"
    train, holdout, skipped, used = [], [], [], {}
    source_files = {"train": [], "holdout": []}
    total = 0
    for source_id, patterns in SOURCES.items():
        files = sorted(
            {p for pattern in patterns for p in root.glob(pattern) if p.is_file()}
        )
        used[source_id] = 0
        for path in files:
            relative = path.relative_to(root).as_posix()
            if EXCLUDE.search(relative):
                continue
            if relative not in allowed:
                skipped.append({"path": relative, "reason": "outside_owner_approval"})
                continue
            try:
                text = file_text(path)
            except (UnicodeDecodeError, json.JSONDecodeError):
                skipped.append({"path": relative, "reason": "unreadable"})
                continue
            if SECRET.search(text):
                skipped.append({"path": relative, "reason": "secret_like_text"})
                continue
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            if not text:
                continue
            if is_holdout(relative):
                holdout.append(text)
                source_files["holdout"].append(relative)
            elif total < max_train_bytes:
                train.append(text)
                source_files["train"].append(relative)
                total += len(text.encode())
                used[source_id] += 1
    # Check the exact files used against the registry as it is now (it may have
    # changed while reading). The manifest's flags come only from this check.
    record = rights.authorize_sources(
        source_files["train"] + source_files["holdout"], rights.APPROVAL_KEY, root
    )
    corpus = {
        "train": "\n\n".join(train)[:max_train_bytes],
        "holdout": "\n\n".join(holdout)[: max(64_000, max_train_bytes // 10)],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for split, text in corpus.items():
        path = out_dir / f"starter-v1-{split}.txt"
        path.write_text(text, encoding="utf-8")
        entries.append(
            {
                "source_id": f"starter-v1-{split}",
                "path": path.relative_to(root).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "source_type": "first_party",
                # Every included file passed the SECRET scan above.
                **rights.corpus_flags(record, split=split, secret_scanned=True),
                "sensitive": False,
                "license_evidence_ref": f"data/training/source_registry.json#{rights.APPROVAL_KEY}",
                "bytes": path.stat().st_size,
            }
        )
    manifest = {
        "schema": "dreamco.authorized_tokenizer_corpus_manifest.v1",
        "corpora": [e for e in entries if not e["holdout"]],
        "holdout": [e for e in entries if e["holdout"]],
        "files_used": used,
        "source_files": source_files,
        "files_skipped": skipped,
    }
    (out_dir / "starter-v1-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-train-bytes", type=int, default=1_500_000)
    args = parser.parse_args()
    try:
        result = build(args.max_train_bytes)
    except rights.RightsError as exc:
        raise SystemExit(f"Refusing to build the training corpus: {exc}") from exc
    print(
        json.dumps(
            {k: result[k] for k in ("files_used",)}
            | {
                "skipped": len(result["files_skipped"]),
                "bytes": {
                    e["source_id"]: e["bytes"]
                    for e in result["corpora"] + result["holdout"]
                },
            },
            indent=2,
        )
    )
