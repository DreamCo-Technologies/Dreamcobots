#!/usr/bin/env python3
"""Deterministic knowledge indexing and a fail-closed lexical routing baseline.

This is not a 54M neural trainer. Only explicitly labelled, rights-eligible
train records fit the router; holdout records are evaluation-only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SOURCE_DIRS = (
    "books",
    "videos",
    "transcripts",
    "bootcamp",
    "curriculum",
    "data/curriculum",
    "data/ai_college",
    "data/ai_college_deep",
    "data/omni_learning",
    "config",
    "evidence",
    "resources",
    "resources/211",
    "data/resources",
    "data/resource_routes",
    "data/211",
)
TEXT_KEYS = (
    "prompt",
    "question",
    "task",
    "description",
    "content",
    "title",
    "summary",
    "lesson",
    "body",
    "completion",
    "text",
)
ROUTE_KEYS = (
    "target_route",
    "specialist_repo",
    "target_repos",
    "division",
    "college",
    "execution_mode",
    "route",
    "destination",
)
RESTRICTED = {"restricted", "prohibited", "denied", "not_permitted"}
APPROVED = {
    "approved",
    "owned",
    "public_domain",
    "permissive",
    "dreamco_generated_internal",
}
TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def tokens(value: str) -> list[str]:
    return TOKEN_RE.findall(value.casefold())


def rights_status(record: dict[str, Any]) -> str:
    value = record.get("rights_status", record.get("training_rights", "unknown"))
    return (
        value.strip().casefold().replace("-", "_").replace(" ", "_")
        if isinstance(value, str)
        else "unknown"
    )


def training_allowed(record: dict[str, Any]) -> bool:
    return (
        rights_status(record) in APPROVED
        or str(record.get("license", "")).strip().casefold()
        == "dreamco_generated_internal"
    )


def route_labels(record: dict[str, Any]) -> dict[str, str]:
    """Build independent targets for each routing dimension present in a record."""
    labels: dict[str, str] = {}
    for head, key in (
        ("execution_mode", "execution_mode"),
        ("division", "division"),
        ("college", "college"),
        ("specialist_repo", "specialist_repo"),
        ("primary_route", "target_route"),
        ("route", "route"),
        ("destination", "destination"),
    ):
        value = record.get(key)
        if isinstance(value, list):
            value = value[0] if value else None
        if isinstance(value, str) and value.strip():
            labels[head] = value.strip()
    if "specialist_repo" not in labels:
        repos = record.get("target_repos")
        if isinstance(repos, list) and repos and isinstance(repos[0], str):
            labels["specialist_repo"] = repos[0].strip()
    return labels


def record_text(record: dict[str, Any], label: str | None = None) -> str:
    parts = [
        record[key].strip()
        for key in TEXT_KEYS
        if isinstance(record.get(key), str) and record[key].strip()
    ]
    if not parts:
        parts = [
            value.strip()
            for key, value in record.items()
            if key not in ROUTE_KEYS
            and key
            not in {"id", "split", "license", "rights_status", "training_rights"}
            and isinstance(value, str)
            and value.strip()
        ]
    text = " ".join(parts)
    if label:
        value = label.split(":", 1)[-1]
        text = re.sub(re.escape(value), " ", text, flags=re.IGNORECASE)
        for token in tokens(value):
            text = re.sub(rf"\b{re.escape(token)}\b", " ", text, flags=re.IGNORECASE)
    return text


def content_identity(record: dict[str, Any]) -> str | None:
    """Hash model-visible input only, independent of labels, split, and provenance."""
    feature_text = " ".join(tokens(record_text(record)))
    if not feature_text:
        return None
    return hashlib.sha256(feature_text.encode("utf-8")).hexdigest()


def json_records(value: Any):
    if isinstance(value, dict):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from json_records(item)
    elif value is not None:
        yield {"content": str(value)}


class NaiveBayesRouter:
    """Explainable CPU baseline; explicitly not a neural model."""

    def __init__(self):
        self.class_docs = Counter()
        self.class_tokens = defaultdict(Counter)
        self.vocabulary = set()
        self.total_docs = 0

    def fit(self, rows):
        for text, label in rows:
            words = tokens(text)
            if not words:
                continue
            self.class_docs[label] += 1
            self.class_tokens[label].update(words)
            self.vocabulary.update(words)
            self.total_docs += 1

    def predict(self, text):
        if not self.class_docs:
            return None
        words = tokens(text)
        vocab_size = max(len(self.vocabulary), 1)
        best, best_score = None, float("-inf")
        for label, count in self.class_docs.items():
            counts = self.class_tokens[label]
            total = sum(counts.values())
            score = math.log(count / self.total_docs)
            for word in words:
                score += math.log((counts[word] + 1) / (total + vocab_size))
            if score > best_score:
                best, best_score = label, score
        return best

    def export(self):
        return {
            "algorithm": "multinomial_naive_bayes",
            "maturity": "baseline_not_neural",
            "training_documents": self.total_docs,
            "vocabulary_size": len(self.vocabulary),
            "classes": {
                label: {
                    "documents": self.class_docs[label],
                    "token_counts": dict(sorted(self.class_tokens[label].items())),
                }
                for label in sorted(self.class_docs)
            },
        }


class FastTrackMasteryEngine:
    def __init__(self, root: Path, source_dirs=SOURCE_DIRS):
        self.root = root.resolve()
        self.source_dirs = tuple(source_dirs)
        self.records = {}
        self.inverted = defaultdict(list)
        self.parse_errors = []
        self.train_rows = defaultdict(list)
        self.holdout_rows = defaultdict(list)
        self.routers = {}
        self.restricted_count = 0
        self.unknown_rights_count = 0
        self.content_splits = {}
        self.split_leakage = []

    def ingest(self):
        for relative_dir in self.source_dirs:
            folder = self.root / relative_dir
            if not folder.is_dir():
                continue
            for path in sorted(folder.rglob("*")):
                if not path.is_file() or path.suffix.casefold() not in {
                    ".json",
                    ".jsonl",
                    ".md",
                    ".txt",
                    ".vtt",
                    ".srt",
                }:
                    continue
                if "fast_track_brain" in path.parts:
                    continue
                relative = path.relative_to(self.root).as_posix()
                try:
                    if path.suffix.casefold() == ".jsonl":
                        rows = []
                        for line_no, line in enumerate(
                            path.read_text(encoding="utf-8").splitlines(), 1
                        ):
                            if line.strip():
                                try:
                                    rows.extend(json_records(json.loads(line)))
                                except json.JSONDecodeError as exc:
                                    raise ValueError(f"line {line_no}: {exc}") from exc
                    elif path.suffix.casefold() == ".json":
                        rows = list(
                            json_records(json.loads(path.read_text(encoding="utf-8")))
                        )
                    else:
                        content = path.read_text(encoding="utf-8").strip()
                        rows = (
                            [{"title": path.stem, "content": content}]
                            if content
                            else []
                        )
                    for row in rows:
                        self._add(row, relative)
                except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                    self.parse_errors.append({"source": relative, "error": str(exc)})
        return len(self.records)

    def _add(self, row, source):
        uid = hashlib.sha256(canonical(row).encode("utf-8")).hexdigest()
        if uid in self.records:
            if source not in self.records[uid]["source_files"]:
                self.records[uid]["source_files"].append(source)
            return
        rights = rights_status(row)
        if rights in RESTRICTED:
            self.restricted_count += 1
            return
        eligible = training_allowed(row)
        if not eligible:
            self.unknown_rights_count += 1
        labels = route_labels(row)
        text = record_text(row)
        split = str(row.get("split", "retrieval_only")).strip().casefold()
        if split not in {"train", "holdout"}:
            split = "retrieval_only"
        feature_hash = content_identity(row)
        if feature_hash and split in {"train", "holdout"}:
            prior = self.content_splits.get(feature_hash)
            if prior and prior["split"] != split:
                self.split_leakage.append(
                    {
                        "content_sha256": feature_hash,
                        "first_split": prior["split"],
                        "conflicting_split": split,
                        "first_source": prior["source"],
                        "conflicting_source": source,
                    }
                )
                return
            self.content_splits.setdefault(
                feature_hash, {"split": split, "source": source}
            )
        entry = {
            "uid": uid,
            "source_files": [source],
            "split": split,
            "rights_status": rights,
            "training_eligible": eligible,
            "target_routes": labels,
            "text": text,
            "payload": row,
        }
        self.records[uid] = entry
        for token in set(tokens(text)):
            self.inverted[token].append(uid)
        if eligible and split == "train":
            for head, label in labels.items():
                self.train_rows[head].append((text, label))
        elif eligible and split == "holdout":
            for head, label in labels.items():
                self.holdout_rows[head].append((text, label))

    def train(self):
        self.routers = {}
        for head, rows in self.train_rows.items():
            router = NaiveBayesRouter()
            router.fit(rows)
            self.routers[head] = router

    def retrieve(self, query, limit=5):
        terms = tokens(query)
        if not terms or not self.records or limit <= 0:
            return []
        n = len(self.records)
        lengths = {uid: len(tokens(row["text"])) for uid, row in self.records.items()}
        avg_len = sum(lengths.values()) / max(n, 1)
        scores = Counter()
        frequencies = {}
        k1, b = 1.5, 0.75
        for term in set(terms):
            ids = self.inverted.get(term, [])
            df = len(ids)
            if not df:
                continue
            inverse = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for uid in ids:
                tf_map = frequencies.setdefault(
                    uid, Counter(tokens(self.records[uid]["text"]))
                )
                tf = tf_map[term]
                norm = 1 - b + b * lengths[uid] / max(avg_len, 1)
                scores[uid] += inverse * (tf * (k1 + 1)) / (tf + k1 * norm)
        ranked = sorted(scores, key=lambda uid: (-scores[uid], uid))[:limit]
        return [
            {
                "uid": uid,
                "score": round(scores[uid], 6),
                "source_files": self.records[uid]["source_files"],
                "rights_status": self.records[uid]["rights_status"],
                "payload": self.records[uid]["payload"],
            }
            for uid in ranked
        ]

    def certify(self, threshold=1.0, minimum_holdout=20):
        failures = []
        per_head = {}
        for head in sorted(set(self.routers) | set(self.holdout_rows)):
            router = self.routers.get(head, NaiveBayesRouter())
            rows = self.holdout_rows.get(head, [])
            tested = len(rows)
            correct = sum(router.predict(text) == expected for text, expected in rows)
            accuracy = correct / tested if tested else None
            head_failures = []
            if tested < minimum_holdout:
                head_failures.append("insufficient_independent_holdout")
            if len(router.class_docs) < 2:
                head_failures.append("fewer_than_two_trained_routes")
            if accuracy is None or accuracy < threshold:
                head_failures.append("holdout_accuracy_below_threshold")
            per_head[head] = {
                "training_records": router.total_docs,
                "trained_routes": len(router.class_docs),
                "holdout_records": tested,
                "holdout_correct": correct,
                "holdout_accuracy": accuracy,
                "failure_reasons": head_failures,
            }
            failures.extend(f"{head}:{reason}" for reason in head_failures)
        if not per_head:
            failures.append("no_routing_dimensions_found")
        if self.parse_errors:
            failures.append("source_parse_errors")
        if self.split_leakage:
            failures.append("cross_split_content_overlap")
        return {
            "status": "PASS" if not failures else "NOT_CERTIFIED",
            "scope": "multi_head_lexical_router_holdout_only",
            "router_algorithm": "multinomial_naive_bayes_per_route_dimension",
            "router_maturity": "baseline_not_neural",
            "routing_dimensions": per_head,
            "training_records": sum(
                router.total_docs for router in self.routers.values()
            ),
            "trained_routes": sum(
                len(router.class_docs) for router in self.routers.values()
            ),
            "holdout_records": sum(len(rows) for rows in self.holdout_rows.values()),
            "required_accuracy": threshold,
            "minimum_holdout_records_per_dimension": minimum_holdout,
            "retrieval_index_records": len(self.records),
            "unique_vocabulary_tokens": len(self.inverted),
            "restricted_records_excluded": self.restricted_count,
            "unknown_rights_records_indexed_not_trained": self.unknown_rights_count,
            "parse_errors": self.parse_errors,
            "split_leakage": self.split_leakage,
            "failure_reasons": failures,
            "cost_usd": None,
            "cost_note": "Not measured; hosted runner usage may consume plan quotas.",
            "certified_at_unix": int(time.time()),
        }

    def write_outputs(self, output_dir, evidence_path, report):
        output_dir.mkdir(parents=True, exist_ok=True)
        with (output_dir / "knowledge_index.jsonl").open(
            "w", encoding="utf-8"
        ) as handle:
            for uid in sorted(self.records):
                row = self.records[uid]
                # Keep retrieval text in memory for this run. Persist content only
                # when the record carries an explicit training-eligible rights tag.
                safe_row = {
                    "uid": uid,
                    "content_sha256": uid,
                    "source_files": row["source_files"],
                    "split": row["split"],
                    "rights_status": row["rights_status"],
                    "training_eligible": row["training_eligible"],
                    "target_routes": row["target_routes"],
                }
                if row["training_eligible"]:
                    safe_row.update({"text": row["text"], "payload": row["payload"]})
                else:
                    safe_row["content_omitted"] = True
                handle.write(
                    json.dumps(safe_row, ensure_ascii=False, sort_keys=True) + "\n"
                )
        (output_dir / "buddy_router_model.json").write_text(
            json.dumps(
                {
                    "algorithm": "multi_head_naive_bayes",
                    "maturity": "baseline_not_neural",
                    "heads": {
                        head: router.export()
                        for head, router in sorted(self.routers.items())
                    },
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--output-dir", type=Path, default=Path("artifacts/fast_track_brain")
    )
    parser.add_argument(
        "--evidence", type=Path, default=Path("evidence/buddy_fast_track_mastery.json")
    )
    parser.add_argument("--pass-threshold", type=float, default=1.0)
    parser.add_argument("--minimum-holdout", type=int, default=20)
    args = parser.parse_args(argv)
    if not 0 < args.pass_threshold <= 1 or args.minimum_holdout < 1:
        parser.error("threshold must be in (0, 1] and minimum-holdout must be >= 1")
    root = args.root.resolve()
    try:
        engine = FastTrackMasteryEngine(root)
        engine.ingest()
        engine.train()
        report = engine.certify(args.pass_threshold, args.minimum_holdout)
        engine.write_outputs(root / args.output_dir, root / args.evidence, report)
    except Exception as exc:  # noqa: BLE001
        # Keep pipeline crashes distinct from an expected NOT_CERTIFIED result.
        failure = {
            "status": "PIPELINE_ERROR",
            "scope": "multi_head_lexical_router_holdout_only",
            "failure_reasons": ["pipeline_exception"],
            "error_type": type(exc).__name__,
            "certified_at_unix": int(time.time()),
        }
        evidence_path = root / args.evidence
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text(
            json.dumps(failure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(
            f"Fast-track pipeline error ({type(exc).__name__}): {exc}", file=sys.stderr
        )
        print(json.dumps(failure, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return (
        2
        if engine.parse_errors or engine.split_leakage
        else (0 if report["status"] == "PASS" else 1)
    )


if __name__ == "__main__":
    sys.exit(main())
