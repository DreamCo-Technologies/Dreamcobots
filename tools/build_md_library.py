#!/usr/bin/env python3
"""Build the DreamCo Markdown Library: every tracked Markdown file, sorted into
categories and gathered into a few large, searchable volumes.

The original files stay where they are, because scripts, tests, workflows and
the website link to them by path. The library is generated from them, so it
never drifts: edit the original, then run this again.

    python3 tools/build_md_library.py          # rebuild docs/library/ (volumes are not committed)
    python3 tools/check_md_library.py          # prove nothing was lost

Outputs:
    docs/library/<category>/volume-NN.md   full text, one section per source file
    docs/LIBRARY_INDEX.md                   every document, by category, with a summary
    docs/library/index.json                 the same for Buddy and model training
"""

import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB = ROOT / "docs" / "library"
VOLUME_BYTES = 450_000
REPO_URL = "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/"

CATEGORIES = [
    (
        "agents-and-instructions",
        "Agent instructions and handoffs",
        "Instructions for AI helpers (Claude, Gemini, Copilot, Codex), handoff notes and GitHub templates.",
    ),
    (
        "buddy-models-and-training",
        "Buddy, models and training",
        "How Buddy works, the models it uses and trains, tokenizers, training methods and model benchmarks.",
    ),
    (
        "courses-and-learning",
        "Courses, bootcamps and study packs",
        "Buddy Bootcamp, courses, study guides, study packs, curricula and learning libraries.",
    ),
    (
        "bot-fleet",
        "Bot fleet",
        "One card per bot, the original bots, MasterBots and SuperBots.",
    ),
    (
        "divisions-and-business",
        "Divisions, industries and revenue",
        "Business divisions, industry playbooks, revenue, payments, pricing and go-to-market.",
    ),
    (
        "engines-and-creative",
        "Engines and creative studio",
        "Game, music, video, voice and image engines, vibe coding, reverse engineering and simulation.",
    ),
    (
        "language-arena",
        "Language arena",
        "Programming languages, the cross-language arena and language repositories.",
    ),
    (
        "architecture-and-contracts",
        "Architecture and contracts",
        "System design, decisions, capability contracts, schemas, APIs and integrations.",
    ),
    (
        "operations-and-runbooks",
        "Operations, repository and runbooks",
        "Running the repository: CI, workflows, deployment, scans, readiness, remediation and runbooks.",
    ),
    (
        "security-and-governance",
        "Security, privacy and governance",
        "Security policy, privacy, licenses, compliance, governance and safety rules.",
    ),
    (
        "reports-and-evidence",
        "Reports and evidence",
        "Generated reports, audits, scan results, benchmark results and test evidence.",
    ),
    (
        "reference-and-knowledge",
        "Reference and knowledge",
        "General reference, research notes, knowledge-base articles and everything else.",
    ),
]
CAT_IDS = [c[0] for c in CATEGORIES]

# First match wins. Path rules are checked before content rules.
PATH_RULES = [
    (r"^docs/(architecture|adr)/", "architecture-and-contracts"),
    (
        r"^(AGENTS|CLAUDE|GEMINI|COPILOT)\.md$|^\.agents/|^\.github/|HANDOFF|/AGENTS\.md$",
        "agents-and-instructions",
    ),
    (
        r"^(reports|evidence|eval|evals|benchmarks)/|^docs/(audits|completion|benchmarks)/|\d{4}-\d{2}-\d{2}",
        "reports-and-evidence",
    ),
    (
        r"^(bots|original-bots|masterbots)/|SUPERBOT|MASTERBOT|BOT_FLEET|FLEET",
        "bot-fleet",
    ),
    (
        r"^(study_packs|study_plans|courses|stages)/|^docs/(bootcamp|institute|books|volumes|training-methodology)/|BOOTCAMP|COURSE|STUDY|CURRICUL|FREECODECAMP|LESSON|ONET|INSTITUTE",
        "courses-and-learning",
    ),
    (
        r"^(media_studio)/|MEDIA|VIDEO|MUSIC|GAME|VOICE|IMAGE|VIBE|REVERSE|SIMULATION|STUDIO|ENGINE|CREATIVE|ANIMATION",
        "engines-and-creative",
    ),
    (r"ARENA|LANGUAGE|POLYGLOT", "language-arena"),
    (
        r"^(money_os|money|DreamPayments)/|^docs/(industries|finance|advisory|product)/|REVENUE|PRICING|PAYMENT|DIVISION|INDUSTR|BUSINESS|STARTUP|MONEY|COMMERC|MARKET|SALES|REAL_ESTATE",
        "divisions-and-business",
    ),
    (
        r"SECURITY|PRIVACY|LICENSE|NOTICE|GOVERNANCE|COMPLIANCE|SAFETY|ATTRIBUTION|^licenses/|^docs/(security|governance)/",
        "security-and-governance",
    ),
    (
        r"^docs/(architecture|adr|capabilities|system)/|ARCHITECTURE|CONTRACT|SCHEMA|PROTOCOL|CAPABILIT|INTEGRATION|_API|ADR|DESIGN",
        "architecture-and-contracts",
    ),
    (
        r"^\.?(scripts|tools|config)/|^docs/(engineering|actions|production)/|RUNBOOK|OPERATION|WORKFLOW|ACTIONS|DEPLOY|PRODUCTION|GITHUB|REPOSITORY|SCAN|READINESS|REMEDIATION|RECOVERY|CI_|_CI|PR_|CONTRIBUT|CONSOLIDAT|EASY_UPDATE|START_HERE|README",
        "operations-and-runbooks",
    ),
    (
        r"BUDDY|MODEL|TRAIN|TOKENIZER|LLM|HUGGINGFACE|BENCHMARK|^buddy|^models/|AGI|FRONTIER|LEARNING|BRAIN|MEMORY",
        "buddy-models-and-training",
    ),
]
CONTENT_WORDS = {
    "buddy-models-and-training": [
        "buddy",
        "model",
        "training",
        "tokenizer",
        "llm",
        "fine-tun",
        "dataset",
        "benchmark",
    ],
    "courses-and-learning": [
        "course",
        "lesson",
        "bootcamp",
        "student",
        "study",
        "curriculum",
        "teacher",
    ],
    "divisions-and-business": [
        "revenue",
        "customer",
        "pricing",
        "division",
        "industry",
        "business",
        "payment",
    ],
    "engines-and-creative": [
        "video",
        "music",
        "game",
        "voice",
        "image",
        "render",
        "simulation",
    ],
    "language-arena": ["rust", "swift", "arena", "language", "compiler"],
    "architecture-and-contracts": [
        "architecture",
        "contract",
        "schema",
        "interface",
        "api",
        "component",
    ],
    "operations-and-runbooks": [
        "workflow",
        "deploy",
        "ci",
        "pull request",
        "repository",
        "runbook",
        "scan",
    ],
    "security-and-governance": [
        "security",
        "secret",
        "privacy",
        "license",
        "governance",
        "approval",
    ],
}

GENERATED_HINT = re.compile(
    r"generated (by|from|navigation|file)|auto-?generated|do not edit|this file is generated",
    re.IGNORECASE,
)
LINK = re.compile(r"(\]\()([^)\s]+)((?:\s+\"[^\"]*\")?\))")


def tracked_markdown():
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "*.md"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\n")
    return sorted(
        f
        for f in out
        if f and not f.startswith("docs/library/") and f != "docs/LIBRARY_INDEX.md"
    )


def title_of(path, text):
    m = re.search(r"^#\s+(.+?)\s*#*\s*$", text, re.MULTILINE)
    if m:
        return re.sub(r"[*_`]", "", m.group(1)).strip()
    return pathlib.Path(path).stem.replace("_", " ").replace("-", " ")


def summary_of(text):
    body = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.DOTALL)
    body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    for para in re.split(r"\n\s*\n", body):
        p = " ".join(para.split())
        if len(p) < 40 or p.startswith(
            ("#", "|", "<", "![", "[!", ">", "---", "- [", "```")
        ):
            continue
        if re.match(r"(\*\*)?[\w][\w /()-]{0,30}(\*\*)?:(\*\*)?\s", p) and len(p) < 160:
            continue
        p = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", p)
        p = re.sub(r"[*_`]", "", p)
        cut = re.split(r"(?<=[.!?])\s", p)[0]
        return cut if len(cut) <= 200 else cut[:197].rsplit(" ", 1)[0] + "..."
    return ""


def category_of(path, title, text):
    key = f"{path} {title}".upper().replace(" ", "_").replace("-", "_")
    for pattern, cat in PATH_RULES:
        if re.search(pattern, path) or re.search(pattern, key):
            return cat
    low = text[:20000].lower()
    scores = {c: sum(low.count(w) for w in ws) for c, ws in CONTENT_WORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 5 else "reference-and-knowledge"


def is_generated(path, text):
    return bool(re.match(r"(reports|evidence|data)/", path)) or bool(
        GENERATED_HINT.search(text[:800])
    )


def rewrite_links(text, src, volume_dir):
    """Point relative links at the original location, seen from the volume."""
    src_dir = (ROOT / src).parent

    def fix(m):
        target = m.group(2)
        if re.match(r"[a-z][a-z0-9+.-]*:|#|/", target, re.IGNORECASE):
            return m.group(0)
        path, _, anchor = target.partition("#")
        if not path:
            return m.group(0)
        new = pathlib.Path(
            __import__("os").path.relpath((src_dir / path).resolve(), volume_dir)
        ).as_posix()
        if path.endswith("/"):
            new += "/"
        return f"{m.group(1)}{new}{'#' + anchor if anchor else ''}{m.group(3)}"

    out, fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        out.append(
            line if fence or line.lstrip().startswith("```") else LINK.sub(fix, line)
        )
    return "\n".join(out)


def anchor_of(path):
    return "src-" + re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")


def front_matter(fields):
    lines = ["---"]
    for k, v in fields.items():
        if isinstance(v, list):
            lines.append(f"{k}:")
            lines += [f"  - {json.dumps(x)}" for x in v]
        else:
            lines.append(f"{k}: {json.dumps(v)}")
    return "\n".join(lines + ["---", ""])


def build():
    docs = []
    for path in tracked_markdown():
        text = (ROOT / path).read_text(encoding="utf-8", errors="replace")
        t = title_of(path, text)
        docs.append(
            {
                "path": path,
                "title": t,
                "summary": summary_of(text),
                "category": category_of(path, t, text),
                "generated": is_generated(path, text),
                "words": len(text.split()),
                "text": text,
            }
        )

    if LIB.exists():
        for f in LIB.rglob("*.md"):
            f.unlink()
    index_entries = []
    meta = {c[0]: c for c in CATEGORIES}
    volumes_by_cat = {}
    for cat in CAT_IDS:
        members = [d for d in docs if d["category"] == cat]
        # Hand-written documents first, then generated ones; each group by path.
        members.sort(key=lambda d: (d["generated"], d["path"]))
        vols, cur, size = [], [], 0
        for d in members:
            b = len(d["text"].encode())
            if cur and size + b > VOLUME_BYTES:
                vols.append(cur)
                cur, size = [], 0
            cur.append(d)
            size += b
        if cur:
            vols.append(cur)
        volumes_by_cat[cat] = []
        for n, vol in enumerate(vols, 1):
            vdir = LIB / cat
            vdir.mkdir(parents=True, exist_ok=True)
            vname = f"volume-{n:02d}.md"
            _, title, desc = meta[cat]
            head = front_matter(
                {
                    "title": f"{title}, volume {n} of {len(vols)}",
                    "category": cat,
                    "summary": desc,
                    "generated": True,
                    "generator": "tools/build_md_library.py",
                    "documents": len(vol),
                    "sources": [d["path"] for d in vol],
                }
            )
            parts = [
                head,
                f"# {title}: volume {n} of {len(vols)}",
                "",
                (
                    f"{desc} This volume gathers the full text of {len(vol)} documents so they can be read, "
                    "searched and used for training in one place. Do not edit it: change the original "
                    "file and rebuild with `python3 tools/build_md_library.py`."
                ),
                "",
                "## In this volume",
                "",
            ]
            parts += [
                f"- [{d['title']}](#{anchor_of(d['path'])}) (`{d['path']}`)"
                + (" *(generated)*" if d["generated"] else "")
                for d in vol
            ]
            for d in vol:
                body = rewrite_links(d["text"], d["path"], vdir).rstrip("\n")
                if sum(1 for l in body.split("\n") if l.lstrip().startswith("```")) % 2:
                    body += "\n```"
                orig = pathlib.Path(
                    __import__("os").path.relpath(ROOT / d["path"], vdir)
                ).as_posix()
                parts += [
                    "",
                    "---",
                    "",
                    f'<a id="{anchor_of(d["path"])}"></a>',
                    "",
                    f"> **Source:** [`{d['path']}`]({orig}) · category: {cat}"
                    + (" · generated" if d["generated"] else ""),
                    "",
                    body,
                ]
            (vdir / vname).write_text("\n".join(parts) + "\n", encoding="utf-8")
            rel = f"docs/library/{cat}/{vname}"
            volumes_by_cat[cat].append(rel)
            for d in vol:
                index_entries.append(
                    {
                        "path": d["path"],
                        "title": d["title"],
                        "summary": d["summary"],
                        "category": cat,
                        "generated": d["generated"],
                        "words": d["words"],
                        "volume": rel,
                        "anchor": anchor_of(d["path"]),
                        "github_url": REPO_URL + d["path"],
                    }
                )

    index = {
        "schema": "dreamco.markdown_library.v1",
        "documents_total": len(index_entries),
        "categories": [
            {
                "id": c,
                "title": t,
                "description": d,
                "documents": sum(1 for e in index_entries if e["category"] == c),
                "volumes": volumes_by_cat[c],
            }
            for c, t, d in CATEGORIES
        ],
        "documents": sorted(index_entries, key=lambda e: e["path"]),
    }
    (LIB / "index.json").write_text(
        json.dumps(index, separators=(",", ":")) + "\n", encoding="utf-8"
    )

    L = [
        front_matter(
            {
                "title": "DreamCo Markdown Library Index",
                "summary": "Every Markdown document in the DreamCo Dreamcobots repository, by category, with a one-line summary.",
                "generated": True,
                "generator": "tools/build_md_library.py",
            }
        ),
        "# DreamCo Markdown Library Index",
        "",
        (
            f"All {len(index_entries)} Markdown documents in this repository, sorted into {len(CATEGORIES)} categories. "
            "Each entry links to the original file. Each category also has volumes that hold the full text of "
            "its documents in a few large files, for reading, search and model training. "
            "Machine-readable version: [library/index.json](library/index.json)."
        ),
        "",
        "| Category | Documents | Volumes |",
        "|---|---|---|",
    ]
    for c in index["categories"]:
        # Volumes are build output, not committed, so name them without linking.
        vols = ", ".join(f"`{v}`" for v in c["volumes"])
        L.append(f"| [{c['title']}](#{c['id']}) | {c['documents']} | {vols} |")
    for c in index["categories"]:
        L += [
            "",
            f'<a id="{c["id"]}"></a>',
            "",
            f"## {c['title']}",
            "",
            c["description"],
            "",
        ]
        entries = sorted(
            (e for e in index_entries if e["category"] == c["id"]),
            key=lambda e: (e["generated"], e["path"]),
        )
        for e in entries:
            rel = pathlib.Path(
                __import__("os").path.relpath(ROOT / e["path"], ROOT / "docs")
            ).as_posix()
            s = f" — {e['summary']}" if e["summary"] else ""
            g = " *(generated)*" if e["generated"] else ""
            L.append(f"- [{e['title']}]({rel}){g}{s}")
    (ROOT / "docs" / "LIBRARY_INDEX.md").write_text(
        "\n".join(L) + "\n", encoding="utf-8"
    )
    return index


if __name__ == "__main__":
    idx = build()
    for c in idx["categories"]:
        print(f"{c['documents']:>5}  {len(c['volumes']):>2} vol  {c['id']}")
    print(f"{idx['documents_total']} documents")
