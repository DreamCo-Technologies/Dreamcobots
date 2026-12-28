#!/usr/bin/env python3
"""Screen DreamCo-authored lessons for exact n-gram overlap; not legal clearance."""
from __future__ import annotations
import argparse, json, re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable
TEXT_EXTENSIONS = {".md", ".txt", ".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".yaml", ".yml"}
SKIP_PARTS = {".git", "node_modules", "vendor", "dist", "build", "__pycache__", "artifacts"}
def tokens(text: str) -> list[str]:
    return [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}|[0-9]{2,}", text)]
def shingles(text: str, size: int = 8) -> set[str]:
    words = tokens(text)
    return {" ".join(words[i:i+size]) for i in range(len(words)-size+1)} if len(words) >= size else set()
def iter_text_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if not path.is_file() or path.is_symlink() or any(p in SKIP_PARTS for p in path.parts): continue
        if path.suffix.lower() not in TEXT_EXTENSIONS: continue
        try:
            if path.stat().st_size > 1_000_000: continue
        except OSError: continue
        yield path
def scan(authored_root: Path, reference_root: Path, *, ngram_size: int = 8,
         threshold: float = 0.08, minimum_shared: int = 16) -> dict:
    if not authored_root.is_dir() or not reference_root.is_dir():
        raise ValueError("both authored-root and reference-root must be existing directories")
    inverted: dict[str, set[str]] = defaultdict(set); reference_files = 0
    for path in iter_text_files(reference_root):
        try: content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError): continue
        grams = shingles(content, ngram_size)
        if not grams: continue
        reference_files += 1; relative = str(path.relative_to(reference_root))
        for gram in grams: inverted[gram].add(relative)
    findings = []; authored_files = 0
    for path in iter_text_files(authored_root):
        try: content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError): continue
        grams = shingles(content, ngram_size)
        if not grams: continue
        authored_files += 1; counts: Counter[str] = Counter()
        for gram in grams:
            for source_path in inverted.get(gram, ()): counts[source_path] += 1
        for source_path, shared in counts.items():
            ratio = shared / max(1, len(grams))
            if shared >= minimum_shared and ratio >= threshold:
                findings.append({"authored_file": str(path.relative_to(authored_root)),
                    "reference_file": source_path, "shared_ngrams": shared,
                    "authored_ngram_count": len(grams), "authored_overlap_ratio": round(ratio, 6),
                    "review_required": True})
    findings.sort(key=lambda x: (-x["authored_overlap_ratio"], -x["shared_ngrams"], x["authored_file"], x["reference_file"]))
    return {"schema": "dreamco.cleanroom_overlap_report.v1", "authored_root": str(authored_root),
        "reference_root": str(reference_root), "ngram_size": ngram_size, "threshold": threshold,
        "minimum_shared_ngrams": minimum_shared, "authored_files_scanned": authored_files,
        "reference_files_scanned": reference_files, "finding_count": len(findings),
        "screening_passed": not findings, "ownership_or_legal_clearance": False,
        "findings": findings, "interpretation": "Exact n-gram overlap is a review signal. A pass is not proof of clean-room authorship or legal clearance."}
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authored-root", type=Path, required=True)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path("artifacts/cleanroom-overlap/report.json"))
    parser.add_argument("--ngram-size", type=int, default=8)
    parser.add_argument("--threshold", type=float, default=0.08)
    parser.add_argument("--minimum-shared-ngrams", type=int, default=16)
    args = parser.parse_args()
    if args.ngram_size < 3 or not 0 < args.threshold <= 1 or args.minimum_shared_ngrams < 1:
        parser.error("invalid n-gram or overlap threshold settings")
    result = scan(args.authored_root, args.reference_root, ngram_size=args.ngram_size,
                  threshold=args.threshold, minimum_shared=args.minimum_shared_ngrams)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("authored_files_scanned", "reference_files_scanned",
        "finding_count", "screening_passed", "ownership_or_legal_clearance")}, indent=2))
    return 1 if result["finding_count"] else 0
if __name__ == "__main__": raise SystemExit(main())
