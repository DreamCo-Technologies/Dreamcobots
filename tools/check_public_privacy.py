#!/usr/bin/env python3
"""Check every Markdown document the public library would publish for private information.

Writes reports/PRIVACY_CHECK.md (for people) and config/public-library-exclusions.json (read by
tools/build_public_library.py). Anything flagged as "exclude" is left off the public site until a
person reviews it and removes it from the exclusions file.

  python3 tools/check_public_privacy.py          # scan and write both files
  python3 tools/check_public_privacy.py --check  # fail if the exclusions file is out of date
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUSIONS = ROOT / "config" / "public-library-exclusions.json"
APPROVALS = ROOT / "config" / "public-library-approvals.json"
REPORT = ROOT / "reports" / "PRIVACY_CHECK.md"
VOLUMES = "docs/library/"
# Working notes for coding agents and repository settings are never published.
NOT_PUBLISHED = (".agents/", ".github/")

SECRETS = {
    "GitHub token": r"\b(?:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{36,})",
    "Stripe secret or restricted key": r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}",
    "Stripe webhook secret": r"\bwhsec_[A-Za-z0-9]{24,}",
    "AWS access key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "Google API key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "OpenAI or Anthropic key": r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,}",
    "Hugging Face token": r"\bhf_[A-Za-z0-9]{30,}\b",
    "Private key": r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY",
    "Signed token (JWT)": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    "Password in plain text": r"(?i)\bpassword\s*[:=]\s*[\"']?(?!\*|<|\$\{|your|example|changeme|\.\.\.|xxx|placeholder|redacted|none|null)[^\s\"'`]{8,}",
}
PERSONAL = {
    "Email address": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    "Phone number": r"(?<![\w.])(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\w.])",
    "Street address": r"\b\d{2,5}\s+(?:[NSEW]\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Court|Ct)\.?(?=[\s,])",
}
PRIVATE_MARKERS = r"(?i)\b(?:confidential|internal only|do not (?:share|publish|distribute)|not for (?:public|distribution)|private and privileged|nda\b)"
INTERNAL = {
    "Local or private network address": r"\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)(?::\d+)?",
    "Personal computer path": r"(?:/Users/[A-Za-z][\w.-]+/|C:\\Users\\[A-Za-z][\w.-]+\\|/home/(?!runner\b)[a-z][\w.-]+/)",
}
# Addresses that are safe to show: examples, no-reply senders and public project addresses.
SAFE_EMAIL = re.compile(
    r"@(?:example\.(?:com|org|net)|users\.noreply\.github\.com|noreply\.github\.com|test\.(?:com|local)|localhost)$"
    r"|^(?:noreply|no-reply|you|user|name|someone|test|admin|support|security|hello|info|team|buddy|bot)@"
    r"|^git@github\.com$",
    re.IGNORECASE,
)
FAKE_PHONE = re.compile(r"555[ .-]?\d{4}|(\d)\1{2}[ .-]?\1{3}[ .-]?\1{4}")


def tracked_markdown() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.md"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    names = {n for n in out.split("\0") if n}
    # Library volumes are build output (not committed), so list them from disk.
    lib = ROOT / "docs" / "library"
    names |= {p.relative_to(ROOT).as_posix() for p in lib.glob("*/volume-*.md")}
    return sorted(names)


def volume_sources(text: str) -> list[str]:
    head = re.match(r"\A---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    return re.findall(r'^\s*-\s*"([^"]+)"', head[1], re.MULTILINE) if head else []


def mask(value: str) -> str:
    return value if len(value) <= 8 else value[:4] + "…" + value[-2:]


def scan(name: str, text: str) -> list[dict]:
    found = []
    lines = text.splitlines()

    def add(level, kind, match, start):
        line = text.count("\n", 0, start) + 1
        found.append(
            {"level": level, "kind": kind, "line": line, "sample": mask(match)}
        )

    for kind, pattern in SECRETS.items():
        for m in re.finditer(pattern, text):
            add("exclude", kind, m.group(0), m.start())
    for m in re.finditer(PERSONAL["Email address"], text):
        if not SAFE_EMAIL.search(m.group(0)):
            add("exclude", "Email address", m.group(0), m.start())
    for m in re.finditer(PERSONAL["Phone number"], text):
        if not FAKE_PHONE.search(m.group(0)):
            add("exclude", "Phone number", m.group(0), m.start())
    for m in re.finditer(PERSONAL["Street address"], text):
        add("exclude", "Street address", m.group(0), m.start())
    if (
        name.startswith(("reports/", "docs/reports", "governance/", "evidence/"))
        or "/reports/" in name
    ):
        for m in re.finditer(PRIVATE_MARKERS, text):
            add("exclude", "Marked private in a report", m.group(0), m.start())
    for kind, pattern in INTERNAL.items():
        for m in re.finditer(pattern, text):
            add("note", kind, m.group(0), m.start())
    del lines
    return found


def approvals() -> dict[str, dict]:
    """Documents a person reviewed and approved for the public site, even though
    the scanner flags them. An approval needs who approved it and why."""
    if not APPROVALS.is_file():
        return {}
    data = json.loads(APPROVALS.read_text(encoding="utf-8"))
    out = {}
    for row in data.get("approved", []):
        path = row.get("path")
        if (
            isinstance(path, str)
            and str(row.get("approved_by", "")).strip()
            and str(row.get("reason", "")).strip()
        ):
            out[path] = row
    return out


def run() -> tuple[dict, str]:
    names = tracked_markdown()
    approved = approvals()
    results = {}
    for name in names:
        if name.startswith(NOT_PUBLISHED) or name.startswith(VOLUMES):
            continue
        text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        hits = scan(name, text)
        if hits:
            results[name] = hits
    excluded = sorted(
        n
        for n, hits in results.items()
        if any(h["level"] == "exclude" for h in hits) and n not in approved
    )
    excluded_set = set(excluded)
    # A volume is a bound copy of its sources, so it is held back if any source is.
    volumes = {}
    for name in names:
        if name.startswith(VOLUMES) and name.endswith(".md"):
            srcs = volume_sources(
                (ROOT / name).read_text(encoding="utf-8", errors="replace")
            )
            if srcs:
                held = sorted(
                    {
                        s
                        for s in srcs
                        if s in excluded_set or s.startswith(NOT_PUBLISHED)
                    }
                )
                volumes[name] = held
    held_volumes = {v: why for v, why in volumes.items() if why}
    data = {
        "schema": "dreamco.public_library_exclusions.v1",
        "generator": "tools/check_public_privacy.py",
        "note": "Documents left off the public site until a person reviews them. Remove a path only after fixing or approving it.",
        "documents": excluded,
        "volumes": sorted(held_volumes),
        "approved": sorted(n for n in approved if n in results),
    }
    kinds = defaultdict(int)
    for hits in results.values():
        for h in hits:
            kinds[(h["level"], h["kind"])] += 1
    lines = [
        "# Privacy check for the public documentation library",
        "",
        (
            f"Scanned {sum(1 for n in names if not n.startswith(NOT_PUBLISHED) and not n.startswith(VOLUMES))} documents "
            f"and {len(volumes)} library volumes that the public site would publish. "
            f"`.agents/` and `.github/` working notes are never published."
        ),
        "",
        f"- **Held back from the site:** {len(excluded)} documents and {len(held_volumes)} volumes.",
        (
            f"- **Notes only (still published):** {sum(1 for n, h in results.items() if n not in excluded_set)} documents "
            "mention local addresses or computer paths, which are normal in setup instructions."
        ),
        "",
        "Samples are shortened so this report does not repeat a secret.",
        "",
        "## What was found",
        "",
        "| Level | Kind | Matches |",
        "|---|---|---|",
    ]
    lines += [f"| {lvl} | {kind} | {n} |" for (lvl, kind), n in sorted(kinds.items())]
    lines += [
        "",
        "## Held-back documents",
        "",
        "| Document | Reasons | First lines |",
        "|---|---|---|",
    ]
    for name in excluded:
        hits = [h for h in results[name] if h["level"] == "exclude"]
        reasons = ", ".join(sorted({h["kind"] for h in hits}))
        where = ", ".join(f"{h['line']} (`{h['sample']}`)" for h in hits[:3])
        lines.append(f"| `{name}` | {reasons} | {where} |")
    lines += [
        "",
        "## Held-back volumes",
        "",
        "A volume is held back when it bundles a held-back document or a working note.",
        "",
        "| Volume | Held-back sources |",
        "|---|---|",
    ]
    for v, why in sorted(held_volumes.items()):
        shown = ", ".join(f"`{s}`" for s in why[:4]) + (
            f" and {len(why) - 4} more" if len(why) > 4 else ""
        )
        lines.append(f"| `{v}` | {shown} |")
    lines += [
        "",
        "## How to release a document",
        "",
        "1. Open it and remove or replace the private detail (or confirm it is meant to be public).",
        "2. Run `python3 tools/check_public_privacy.py` again. It drops the document from the list once it is clean.",
        (
            "3. To publish something the scanner still flags, a person adds it to "
            "`config/public-library-approvals.json` with `approved_by` and `reason`, then runs this tool again."
        ),
        "",
    ]
    return data, "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data, report = run()
    if a.check:
        current = json.loads(EXCLUSIONS.read_text()) if EXCLUSIONS.exists() else {}
        missing = sorted(
            set(data["documents"]) - set(current.get("documents", []))
        ) + sorted(set(data["volumes"]) - set(current.get("volumes", [])))
        stale = sorted(
            set(current.get("documents", [])) - set(data["documents"])
        ) + sorted(set(current.get("volumes", [])) - set(data["volumes"]))
        if stale:
            print(
                "Held back but no longer flagged (run the tool to refresh):",
                *stale[:20],
                sep="\n  ",
            )
            return 1
        if missing:
            print(
                "Not yet held back, but flagged as private:", *missing[:20], sep="\n  "
            )
            return 1
        print(
            f"Privacy check up to date: {len(data['documents'])} documents and {len(data['volumes'])} volumes held back."
        )
        return 0
    EXCLUSIONS.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    EXCLUSIONS.write_text(json.dumps(data, indent=2) + "\n")
    REPORT.write_text(report)
    print(
        json.dumps(
            {
                "documents_held_back": len(data["documents"]),
                "volumes_held_back": len(data["volumes"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
