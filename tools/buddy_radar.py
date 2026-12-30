"""Run daily with Python 3.11+. Offline by default. --refresh queries public GitHub metadata."""

import argparse
import json
import re
from datetime import UTC, datetime, timedelta
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import urlencode, urlsplit

MAX_HISTORY = 5000
MAX_EVIDENCE_BYTES = 2_000_000
OPEN_LICENSES = frozenset(
    {
        "Apache-2.0",
        "MIT",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "MPL-2.0",
        "GPL-2.0-only",
        "GPL-3.0-only",
        "AGPL-3.0-only",
        "CC0-1.0",
    }
)

WATCH = (
    "ggml-org/llama.cpp",
    "ml-explore/mlx",
    "ml-explore/mlx-lm",
    "Neywa-Labs/mlx-vlm",
    "ollama/ollama",
    "microsoft/onnxruntime",
    "ggml-org/whisper.cpp",
    "vllm-project/vllm-metal",
    "youssofal/MTPLX",
    "dynalm-project/dynalm",
    "huggingface/transformers",
    "QwenLM/Qwen3",
)


def github(path):
    conn = HTTPSConnection("api.github.com", timeout=25)
    try:
        conn.request("GET", path, headers={"User-Agent": "DreamCo-Buddy-Radar"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"GitHub HTTP {response.status} for {path}")
        body = response.read(16_000_001)
        if len(body) > 16_000_000:
            raise ValueError("GitHub metadata exceeds response limit")
        return json.loads(body)
    finally:
        conn.close()


def ranking(start, get):
    end = start + timedelta(days=6)
    query = urlencode(
        {
            "q": f"created:{start}..{end} is:public fork:false",
            "sort": "stars",
            "order": "desc",
            "per_page": 100,
        }
    )
    data = get("/search/repositories?" + query)
    items = data["items"]
    if (
        data["incomplete_results"]
        or not items
        or len(items) != min(100, data["total_count"])
        or len({r["id"] for r in items}) != len(items)
    ):
        raise ValueError("Empty, incomplete or duplicate ranking")
    rows = []
    for item in items:
        name = item["full_name"]
        created = datetime.fromisoformat(item["created_at"]).date()
        if (
            item["private"]
            or item["fork"]
            or type(item["stargazers_count"]) is not int
            or item["stargazers_count"] < 0
            or not start <= created <= end
            or not re.fullmatch(r"[\w.-]+/[\w.-]+", name)
        ):
            raise ValueError("Unexpected search result")
        rows.append(
            {
                "repo": name,
                "stars": int(item["stargazers_count"]),
                "url": "https://github.com/" + name,
            }
        )
    return sorted(rows, key=lambda r: (-r["stars"], r["repo"]))


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _official_url(url, repo):
    if not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    parts = parsed.path.strip("/").split("/")
    return (
        parsed.scheme == "https"
        and parsed.netloc.lower() == "github.com"
        and len(parts) >= 3
        and "/".join(parts[:2]).lower() == repo.lower()
        and not parsed.query
        and not parsed.fragment
        and not any(p in {".", ".."} for p in parts)
    )


def _nonempty(x):
    return isinstance(x, str) and 0 < len(x.strip()) <= 1000


def _licensed(x):
    return isinstance(x, str) and x in OPEN_LICENSES


def _positive(x):
    return type(x) in {int, float} and 0 < x < 1_000_000_000_000


def evidence_report(history, reviews):
    """Validate explicit local source reviews; these are not Buddy benchmark runs."""
    if not isinstance(reviews, list) or len(reviews) > MAX_HISTORY:
        raise ValueError("Invalid evidence list")
    accepted, rejected, seen = [], [], set()
    for row in reviews:
        key = row.get("release_key") if isinstance(row, dict) else None
        reasons = []
        if not isinstance(key, str) or key not in history or key in seen:
            rejected.append(
                {
                    "release_key": key if isinstance(key, str) else None,
                    "reasons": ["unknown or duplicate release identity"],
                }
            )
            continue
        seen.add(key)
        release = history[key]
        repo = release["repo"]
        if row.get("release_url") != release.get("url") or not _official_url(
            row.get("release_url"), repo
        ):
            reasons.append("release source mismatch")
        kind = row.get("kind")
        if (
            kind not in ("runtime", "model")
            or not _licensed(row.get("code_license"))
            or (kind == "model" and not _licensed(row.get("weight_license")))
            or (kind == "runtime" and row.get("weight_license") != "not-applicable")
            or not _official_url(row.get("license_url"), repo)
            or (
                kind == "model"
                and not _official_url(row.get("weight_license_url"), repo)
            )
        ):
            reasons.append("open source code/weight licensing not established")
        if (
            row.get("offline_inference") is not True
            or row.get("runtime_network_required") is not False
        ):
            reasons.append("offline runtime not established")
        for field in (
            "tested_hardware",
            "minimum_hardware",
            "setup_dependencies",
            "runtime_dependencies",
            "offline_limitations",
            "redistribution_conditions",
            "reviewed_by",
            "implementation_opportunity",
            "offline_validation_test",
        ):
            if not _nonempty(row.get(field)):
                reasons.append("missing " + field)
        for field in ("tested_ram_gib", "minimum_ram_gib", "disk_gib"):
            if not _positive(row.get(field)):
                reasons.append("missing or invalid " + field)
        benchmark = row.get("benchmark")
        if not isinstance(benchmark, dict):
            benchmark = {}
        if (
            not _official_url(benchmark.get("url"), repo)
            or not all(
                _nonempty(benchmark.get(f))
                for f in (
                    "workload",
                    "configuration",
                    "unit",
                    "runner",
                    "baseline_revision",
                )
            )
            or not _positive(benchmark.get("result"))
            or not _positive(benchmark.get("baseline"))
            or benchmark.get("direction") not in ("higher", "lower")
        ):
            reasons.append("comparable measured benchmark missing")
        elif not (
            (
                benchmark["direction"] == "higher"
                and benchmark["result"] > benchmark["baseline"]
            )
            or (
                benchmark["direction"] == "lower"
                and benchmark["result"] < benchmark["baseline"]
            )
        ):
            reasons.append("no measured improvement")
        if reasons:
            rejected.append({"release_key": key, "reasons": reasons})
        else:
            fields = (
                "kind",
                "release_url",
                "code_license",
                "weight_license",
                "license_url",
                "weight_license_url",
                "tested_hardware",
                "minimum_hardware",
                "tested_ram_gib",
                "minimum_ram_gib",
                "disk_gib",
                "setup_dependencies",
                "runtime_dependencies",
                "offline_limitations",
                "redistribution_conditions",
                "reviewed_by",
                "implementation_opportunity",
                "offline_validation_test",
            )
            clean = {f: row[f] for f in fields if f in row}
            clean["benchmark"] = {
                f: benchmark[f]
                for f in (
                    "url",
                    "workload",
                    "configuration",
                    "unit",
                    "runner",
                    "baseline_revision",
                    "result",
                    "baseline",
                    "direction",
                )
            }
            accepted.append(
                {
                    "release_key": key,
                    **clean,
                    "status": "local review supplied; independent verification pending",
                    "buddy_benchmark_run": False,
                    "training_authorized": False,
                }
            )
    return {
        "schema": 1,
        "review_candidates": accepted,
        "rejected": rejected,
        "unreviewed": len(set(history) - seen),
        "verified_improvements": 0,
    }


def review(root, source):
    path = root / "releases.json"
    if source.stat().st_size > MAX_EVIDENCE_BYTES or path.stat().st_size > 16_000_000:
        raise ValueError("Evidence input exceeds local bound")
    report = evidence_report(
        json.loads(path.read_text(encoding="utf-8")),
        json.loads(source.read_text(encoding="utf-8")),
    )
    save(root / "evidence-review.json", report)
    return report


def refresh(root, now, get=github, watch=WATCH):
    root.mkdir(parents=True, exist_ok=True)
    monday = now.date() - timedelta(days=now.weekday())
    stamp = now.isoformat()
    errors = []
    for start in (monday, monday - timedelta(days=7)):
        path = root / f"week-{start}.json"
        final = start < monday
        if final and path.exists() and json.loads(path.read_text())["final"]:
            continue
        try:
            save(
                path,
                {
                    "week": start.isoformat(),
                    "observed": stamp,
                    "final": final,
                    "metric": "total stars at observation, created this UTC week",
                    "top": ranking(start, get),
                },
            )
        except (ValueError, KeyError, RuntimeError, OSError, TypeError) as exc:
            errors.append(str(exc))
    path = root / "releases.json"
    history = json.loads(path.read_text()) if path.exists() else {}
    for repo in watch:
        try:
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
                raise ValueError("Invalid watched repository")
            releases = get(f"/repos/{repo}/releases?per_page=20")
            for r in releases:
                if r["draft"] or r["prerelease"]:
                    continue
                release_id = r["id"]
                key = f"{repo}/{release_id}"
                if type(r["id"]) is not int or r["id"] < 0:
                    raise ValueError("Invalid release id")
                if not _official_url(r["html_url"], repo):
                    raise ValueError("Unexpected release URL")
                if not _nonempty(r["tag_name"]) or not _nonempty(r["published_at"]):
                    raise ValueError("Invalid release metadata")
                if key not in history:
                    if len(history) >= MAX_HISTORY:
                        raise ValueError(
                            "History capacity reached; archive old review data explicitly"
                        )
                    history[key] = {
                        "repo": repo,
                        "tag": r["tag_name"],
                        "first_seen": stamp,
                        "published": r["published_at"],
                        "url": r["html_url"],
                        "status": "candidate only, requires evidence review",
                    }
        except (ValueError, KeyError, RuntimeError, OSError, TypeError) as exc:
            errors.append(f"{repo} {exc}")
    save(path, history)
    save(root / "health.json", {"attempt": stamp, "failures": errors})
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument(
        "--evidence", type=Path, help="Review explicitly supplied local evidence JSON"
    )
    parser.add_argument("--output", type=Path, default=Path.home() / ".buddy" / "radar")
    args = parser.parse_args()
    if args.refresh:
        refresh(args.output, datetime.now(UTC))
    if args.evidence:
        review(args.output, args.evidence)
    files = sorted(args.output.glob("*.json"))
    if not files:
        parser.error("No cached observations. Run --refresh while connected.")
    for file in files:
        print(file.name, file.read_text(encoding="utf-8"))
