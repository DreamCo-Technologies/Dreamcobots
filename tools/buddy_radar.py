"""Run daily with Python 3.11+. Offline by default. --refresh queries public GitHub metadata."""
import argparse
import json
import re
from datetime import UTC, datetime, timedelta
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import urlencode

WATCH = (
    "ggml-org/llama.cpp", "ml-explore/mlx", "ml-explore/mlx-lm",
    "ml-explore/mlx-vlm", "ollama/ollama", "microsoft/onnxruntime",
    "ggml-org/whisper.cpp", "vllm-project/vllm-metal", "youssofal/MTPLX",
    "dynalm-project/dynalm", "huggingface/transformers", "QwenLM/Qwen3",
)


def github(path):
    conn = HTTPSConnection("api.github.com", timeout=25)
    try:
        conn.request("GET", path, headers={"User-Agent": "DreamCo-Buddy-Radar"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"GitHub HTTP {response.status} for {path}")
        return json.loads(response.read(16_000_000))
    finally:
        conn.close()


def ranking(start, get):
    end = start + timedelta(days=6)
    query = urlencode(dict(q=f"created:{start}..{end} is:public fork:false",
                           sort="stars", order="desc", per_page=100))
    data = get("/search/repositories?" + query)
    items = data["items"]
    if (data["incomplete_results"] or not items
            or len(items) != min(100, data["total_count"])
            or len({r["id"] for r in items}) != len(items)):
        raise ValueError("Empty, incomplete or duplicate ranking")
    rows = []
    for item in items:
        name = item["full_name"]
        created = datetime.fromisoformat(item["created_at"]).date()
        if (item["private"] or item["fork"] or not start <= created <= end
                or not re.fullmatch(r"[\w.-]+/[\w.-]+", name)):
            raise ValueError("Unexpected search result")
        rows.append(dict(repo=name, stars=int(item["stargazers_count"]),
                         url="https://github.com/" + name))
    return sorted(rows, key=lambda r: (-r["stars"], r["repo"]))


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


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
            save(path, dict(week=start.isoformat(), observed=stamp, final=final,
                            metric="total stars at observation, created this UTC week",
                            top=ranking(start, get)))
        except (ValueError, KeyError, RuntimeError, OSError, TypeError) as exc:
            errors.append(str(exc))
    path = root / "releases.json"
    history = json.loads(path.read_text()) if path.exists() else {}
    for repo in watch:
        try:
            releases = get(f"/repos/{repo}/releases?per_page=20")
            for r in releases:
                if r["draft"] or r["prerelease"]:
                    continue
                key = f'{repo}/{r["id"]}'
                if key not in history:
                    history[key] = dict(repo=repo, tag=r["tag_name"], first_seen=stamp,
                                        published=r["published_at"], url=r["html_url"],
                                        status="candidate only, requires evidence review")
        except (ValueError, KeyError, RuntimeError, OSError, TypeError) as exc:
            errors.append(f"{repo} {exc}")
    save(path, history)
    save(root / "health.json", dict(attempt=stamp, failures=errors))
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--output", type=Path, default=Path.home() / ".buddy" / "radar")
    args = parser.parse_args()
    if args.refresh:
        refresh(args.output, datetime.now(UTC))
    files = sorted(args.output.glob("*.json"))
    if not files:
        parser.error("No cached observations. Run --refresh while connected.")
    for file in files:
        print(file.name, file.read_text(encoding="utf-8"))
