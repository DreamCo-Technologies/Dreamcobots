#!/usr/bin/env python3
"""Turn the repository's Markdown into linked web pages that search engines can read.

This runs while the public site is assembled, so the pages are never committed. Originals stay where
they are. Every page links to its source file, its category, related documents, and the documents
that link to it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_buddy_public_site import SECRET_VALUE_PATTERNS
from tools.build_markdown_requirement_sidecars import SENSITIVE_CONTENT, SENSITIVE_PATH
from tools.check_public_privacy import volume_sources

BASE = "https://dreamco-technologies.github.io/Dreamcobots"
SOURCE = "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main"
CATALOG = ROOT / "docs" / "knowledge-base" / "catalog.json"
# The categorized library: bound volumes of full text plus an index of every document.
LIBRARY_INDEX = ROOT / "docs" / "library" / "index.json"
VOLUME_PREFIX = "docs/library/"
# Written by tools/check_public_privacy.py; held-back documents are not published.
EXCLUSIONS = ROOT / "config" / "public-library-exclusions.json"
# Document categories whose pages are learning material rather than technical articles.
LEARNING_CATEGORIES = {"training-education"}
PROGRAMS = ROOT / "website" / "data" / "dreamco-institute-programs.json"
# Working notes for coding agents and repository settings are not reader documentation.
EXCLUDED = (".agents/", ".github/")
# Internal indexes that summarize working notes. Readers use the filtered
# subject pages and library/index.json instead.
NEVER_PUBLISH = frozenset({"docs/LIBRARY_INDEX.md"})
WORKING_NOTES = {"agents.md", "claude.md", "buddy_next_chat_handoff.md"}
# The only raw HTML kept: the contents anchors that build_md_library.py writes.
VOLUME_ANCHOR = re.compile(r'^<a id="(src-[a-z0-9-]{1,120})"></a>$', re.MULTILINE)
ANCHOR_MARK = "DREAMCOVOLUMEANCHOR"
RELATED_LIMIT = 6
CSS = """:root{color-scheme:light dark;--bg:#fff;--fg:#1c2430;--soft:#5b6675;--line:#d9dee6;--link:#0b57d0;--card:#f5f7fa}
@media(prefers-color-scheme:dark){:root{--bg:#10141a;--fg:#e8ecf2;--soft:#a3aebd;--line:#2c3541;--link:#8ab4f8;--card:#191f28}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.65 system-ui,sans-serif}
main,header{max-width:820px;margin:auto;padding:20px;overflow-wrap:anywhere}a{color:var(--link)}nav,.meta{color:var(--soft);font-size:15px}
h1,h2,h3{line-height:1.25}pre{overflow-x:auto;background:var(--card);padding:14px;border-radius:8px}
pre code{overflow-wrap:normal}table{display:block;overflow-x:auto;border-collapse:collapse}
td,th{overflow-wrap:normal;border:1px solid var(--line);padding:8px;text-align:left}img{max-width:100%;height:auto}
aside{border-top:1px solid var(--line);margin-top:40px}li{margin:6px 0}
input{width:100%;font:inherit;padding:12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg)}
"""


def exclusions() -> tuple[set[str], set[str]]:
    if not EXCLUSIONS.is_file():
        return set(), set()
    data = json.loads(EXCLUSIONS.read_text(encoding="utf-8"))
    return set(data.get("documents", [])), set(data.get("volumes", []))


def is_volume(path: str) -> bool:
    return path.startswith(VOLUME_PREFIX) and Path(path).name.startswith("volume-")


def front_matter(text: str) -> dict[str, str]:
    head = re.match(r"\A\ufeff?---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
    if not head:
        return {}
    return {
        k.casefold(): v.strip().strip('"')
        for k, v in re.findall(r"^(\w+):\s*(.+)$", head[1], re.MULTILINE)
    }


def tracked_markdown() -> list[str]:
    output = subprocess.run(
        ["git", "ls-files", "-z", "*.md"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    names = {name for name in output.split("\0") if name}
    # Library volumes are build output (not committed), so list them from disk.
    lib = ROOT / "docs" / "library"
    names |= {p.relative_to(ROOT).as_posix() for p in lib.glob("*/volume-*.md")}
    return sorted(
        name
        for name in names
        if not name.startswith(EXCLUDED)
        and name not in NEVER_PUBLISH
        and (ROOT / name).is_file()
    )


def page_for(path: str) -> str:
    return f"library/{path.removesuffix('.md')}.html"


def slug(text: str) -> str:
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def plain(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", re.sub(r"[*_`#>|]", " ", text)).strip()


def strip_front_matter(text: str) -> str:
    return re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", text, count=1, flags=re.DOTALL)


def public_index_eligible(path: str, text: str) -> bool:
    """Never amplify explicitly private, credential-like, or agent working material."""
    meta = front_matter(text)

    def value(key: str) -> str:
        return meta.get(key, "").split(" #", 1)[0].strip().strip("\"'").lower()

    # noindex on a source is an explicit opt-out; generated noindex volumes are
    # checked separately and already have noindex on their rendered pages.
    private = (
        value("public") == "false"
        or value("proprietary") == "true"
        or value("private") == "true"
        or "noindex" in re.split(r"[\s,]+", value("robots"))
    )
    return not (
        Path(path).name.casefold() in WORKING_NOTES
        or path.startswith(EXCLUDED)
        or path in NEVER_PUBLISH
        or SENSITIVE_PATH.search(path)
        or SENSITIVE_CONTENT.search(text)
        or private
    )


def disambiguate_titles(
    titles: dict[str, str], category_titles: set[str]
) -> dict[str, str]:
    """Give distinct source documents distinct search-result titles."""
    counts = Counter(title.casefold() for title in titles.values())
    categories = {title.casefold() for title in category_titles}
    result = {}
    used = set(categories)
    for path, title in sorted(titles.items()):
        candidate = title
        if counts[title.casefold()] > 1 or title.casefold() in categories:
            candidate = f"{title} ({path.removesuffix('.md')})"
        if candidate.casefold() in used:
            candidate += f" [{hashlib.sha256(path.encode()).hexdigest()[:12]}]"
        used.add(candidate.casefold())
        result[path] = candidate
    return result


def title_of(path: str, text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    name = plain(match[1]) if match else ""
    return name or Path(path).stem.replace("-", " ").replace("_", " ").title()


def summary_of(title: str, text: str) -> str:
    for block in re.split(r"\n\s*\n", re.sub(r"```.*?```", "", text, flags=re.DOTALL)):
        first = block.strip()
        if not first or first.startswith(("#", "|", "- ", "* ", ">", "<", "!", "---")):
            continue
        words = plain(first)
        if len(words) > 40:
            return words if len(words) <= 158 else words[:155].rsplit(" ", 1)[0] + "..."
    return f"{title}: documentation from the DreamCo and Buddy project."


def rewrite(
    href: str,
    path: str,
    pages: set[str],
    targets: set[str],
    held: set[str] | None = None,
) -> str:
    """Point a repository link at its web page, or at the source file when it has no page."""
    parts = urlsplit(href)
    if parts.scheme or parts.netloc or not parts.path:
        if (
            held
            and href.startswith(SOURCE + "/")
            and unquote(urlsplit(href.removeprefix(SOURCE + "/")).path) in held
        ):
            return "#withheld-document"
        return href
    raw = unquote(parts.path)
    target = posixpath.normpath(
        raw.lstrip("/")
        if raw.startswith("/")
        else posixpath.join(posixpath.dirname(path), raw)
    )
    if (
        target in (held or set())
        or target.startswith(EXCLUDED)
        or SENSITIVE_PATH.search(target)
    ):
        return "#withheld-document"
    anchor = f"#{parts.fragment}" if parts.fragment else ""
    if target in pages:
        targets.add(target)
        return f"{BASE}/{quote(page_for(target))}{anchor}"
    if (
        target.startswith("website/")
        and target.endswith(".html")
        and (ROOT / target).is_file()
    ):
        return f"{BASE}/{quote(target.removeprefix('website/'))}{anchor}"
    if target.startswith(".."):
        return href
    return f"{SOURCE}/{quote(target)}{anchor}"


def render(
    path: str, text: str, pages: set[str], held: set[str] | None = None
) -> tuple[str, set[str]]:
    # Raw HTML is shown as text, so a document cannot add a script to the public site.
    engine = MarkdownIt("commonmark", {"html": False}).enable(
        ["table", "strikethrough"]
    )
    # Volume contents anchors are kept as real anchors; their ids are checked
    # against VOLUME_ANCHOR, so nothing else a document writes becomes HTML.
    text = VOLUME_ANCHOR.sub(lambda m: f"{ANCHOR_MARK}:{m.group(1)}", text)
    tokens, targets = engine.parse(text), set()
    seen: dict[str, int] = defaultdict(int)
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            anchor = slug(plain(tokens[index + 1].content))
            count = seen[anchor]
            seen[anchor] += 1
            token.attrSet("id", f"{anchor}-{count}" if count else anchor)
        for child in token.children or []:
            for name in ("href", "src"):
                value = child.attrGet(name)
                if value:
                    link = rewrite(str(value), path, pages, targets, held)
                    if name == "src":
                        link = link.replace(
                            f"{SOURCE}/", f"{SOURCE.replace('/blob/', '/raw/')}/"
                        )
                    child.attrSet(name, link)
    html = engine.renderer.render(tokens, engine.options, {})
    html = re.sub(
        rf"<p>{ANCHOR_MARK}:(src-[a-z0-9-]{{1,120}})</p>",
        lambda m: f'<a id="{m.group(1)}"></a>',
        html,
    )
    return html, targets - {path}


ORGANIZATION = {
    "@type": "Organization",
    "name": "DreamCo Technologies",
    "url": f"{BASE}/",
    "sameAs": ["https://github.com/DreamCo-Technologies"],
    "founder": {"@type": "Person", "name": "Irean Jordan"},
}


def shell(
    url: str,
    title: str,
    summary: str,
    body: str,
    kind: str = "TechArticle",
    robots: str = "index,follow",
    extra_data: list[dict] | None = None,
    *,
    canonical: str | None = None,
) -> str:
    canonical_url = f"{BASE}/{quote(canonical or url)}"
    record = {
        "@context": "https://schema.org",
        "@type": kind,
        "name": title,
        "headline": title[:110],
        "description": summary,
        "url": canonical_url,
        "publisher": ORGANIZATION,
    }
    if kind == "LearningResource":
        record["provider"] = ORGANIZATION
        record["isAccessibleForFree"] = True
    graph = [record, *(extra_data or [])]
    data = json.dumps(
        (
            graph[0]
            if len(graph) == 1
            else {"@context": "https://schema.org", "@graph": graph}
        ),
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | DreamCo Library</title>
<meta name="description" content="{escape(summary)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{escape(canonical_url)}">
<meta property="og:title" content="{escape(title)} | DreamCo Library">
<meta property="og:description" content="{escape(summary)}">
<meta property="og:url" content="{escape(canonical_url)}">
<link rel="stylesheet" href="{BASE}/library/library.css">
<script type="application/ld+json">{data}</script></head>
<body><header><nav aria-label="Site"><a href="{BASE}/buddy.html">Ask Buddy</a> · <a href="{BASE}/library/">Library</a> · <a href="{BASE}/library/collections/index.html">Subjects</a> · <a href="{BASE}/dreamco-institute.html">Institute</a></nav></header>
<main>{body}</main></body></html>
"""


def links(rows: list[tuple[str, str]]) -> str:
    return (
        "<ul>"
        + "".join(
            f'<li><a href="{BASE}/{quote(url)}">{escape(name)}</a></li>'
            for url, name in rows
        )
        + "</ul>"
    )


def related(
    path: str, tags: dict[str, set[str]], groups: dict[str, list[str]]
) -> list[str]:
    """Documents that share the most uncommon tags with this one."""
    score: dict[str, float] = defaultdict(float)
    for tag in tags[path]:
        members = groups[tag]
        if 1 < len(members) <= 200:
            for other in members:
                score[other] += 1 / len(members)
    score.pop(path, None)
    return sorted(score, key=lambda name: (-score[name], name))[:RELATED_LIMIT]


def programs_for(text: str, programs: list[dict]) -> list[dict]:
    return [
        row for row in programs if re.search(rf"\b{re.escape(row['name'])}\b", text)
    ][:4]


def write(site: Path, url: str, content: str) -> None:
    target = site / url
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def sitemap(urls: list[str]) -> str:
    rows = "\n".join(
        f"  <url><loc>{escape(f'{BASE}/{quote(url)}')}</loc></url>" for url in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}\n</urlset>\n'
    )


def site_pages(site: Path) -> list[str]:
    """Finished website pages the main sitemap leaves out."""
    main = (site / "sitemap.xml").read_text(encoding="utf-8")
    listed = {
        loc.removeprefix(f"{BASE}/") for loc in re.findall(r"<loc>(.*?)</loc>", main)
    }
    found = []
    for path in sorted((ROOT / "website").glob("*.html")):
        text = path.read_text(encoding="utf-8")
        hidden = re.search(
            r'name="robots"[^>]*noindex|http-equiv="refresh"', text, re.IGNORECASE
        )
        canonical = re.search(r'rel="canonical" href="([^"]+)"', text)
        elsewhere = canonical and canonical[1] != f"{BASE}/{path.name}"
        if (
            path.name in listed
            or hidden
            or elsewhere
            or path.name in ("404.html", "index.html")
        ):
            continue
        found.append(path.name)
    return found


def select_public() -> tuple[dict[str, str], set[str]]:
    """One selection for the HTML mirror, volume copies, and Jekyll staging."""
    held_docs, held_volumes = exclusions()
    held = held_docs | held_volumes | set(NEVER_PUBLISH)
    selected = {}
    names = tracked_markdown()
    for name in names:
        if name in held:
            continue
        path = ROOT / name
        if path.is_symlink() or path.resolve() != path.absolute():
            held.add(name)
            continue
        # A known explicit hold is skipped, but a new secret in a candidate
        # still stops the entire build, rather than being silently ignored.
        text = path.read_text(encoding="utf-8")
        for label, pattern in SECRET_VALUE_PATTERNS.items():
            if pattern.search(text):
                raise SystemExit(
                    f"Refusing to publish {name}: it looks like it holds a {label}"
                )
        if not public_index_eligible(name, text):
            held.add(name)
            continue
        selected[name] = text
    # A volume embeds full source text. A newly withheld or unknown source
    # must keep the entire volume off the site, not just out of the sitemap.
    for name in sorted(selected):
        if not is_volume(name):
            continue
        sources = volume_sources(selected[name])
        if not sources or any(
            source not in selected or is_volume(source) for source in sources
        ):
            held.add(name)
            del selected[name]
    docs = ROOT / "docs"
    for path in docs.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".mdx", ".markdown"}:
            relative = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or path.resolve() != path.absolute():
                held.add(relative)
                continue
            text = path.read_text(encoding="utf-8")
            for label, pattern in SECRET_VALUE_PATTERNS.items():
                if pattern.search(text):
                    raise SystemExit(
                        f"Refusing to publish {relative}: it looks like it holds a {label}"
                    )
            if not public_index_eligible(relative, text):
                held.add(relative)
    if not selected:
        raise SystemExit("No eligible public library documents")
    return selected, held


def stage_docs(destination: Path) -> set[str]:
    """Build from an isolated docs copy, without deleting repository originals."""
    if destination.exists() or destination.is_symlink():
        raise SystemExit("Jekyll staging destination must be new")
    _, held = select_public()
    docs = ROOT / "docs"
    if destination.resolve().is_relative_to(docs.resolve()):
        raise SystemExit("Jekyll staging must be outside the source docs tree")

    def ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set()
        for name in names:
            path = Path(directory) / name
            relative = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or relative in held or relative == "docs/library":
                ignored.add(name)
            elif (
                path.is_file()
                and path.suffix.lower() in {".md", ".mdx", ".markdown"}
                and not public_index_eligible(
                    relative, path.read_text(encoding="utf-8")
                )
            ):
                ignored.add(name)
                held.add(relative)
        return ignored

    shutil.copytree(docs, destination, ignore=ignore)
    return held


def verify_held_artifact(site: Path, held: set[str] | None = None) -> None:
    """Retain final artifact checks for Jekyll and all library representations."""
    if held is None:
        _, held = select_public()
    for path in held:
        candidates = [site / page_for(path)]
        if is_volume(path):
            candidates.append(
                site / "library/volumes" / path.removeprefix(VOLUME_PREFIX)
            )
        if path.startswith("docs/"):
            relative = Path(path.removeprefix("docs/"))
            candidates.extend(
                (
                    site / relative,
                    site / relative.with_suffix(".html"),
                    site / relative.with_suffix("") / "index.html",
                )
            )
        if any(target.exists() or target.is_symlink() for target in candidates):
            raise SystemExit(f"Held-back document was published: {path}")


def build(site: Path) -> dict[str, int]:
    raw_texts, held = select_public()
    # Existing stale restricted pages must never be left behind by a rebuild.
    verify_held_artifact(site, held)
    names = sorted(raw_texts)
    pages = set(names)
    volumes = {name for name in names if is_volume(name)}
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    programs = json.loads(PROGRAMS.read_text(encoding="utf-8"))["programs"]
    library = (
        json.loads(LIBRARY_INDEX.read_text(encoding="utf-8"))
        if LIBRARY_INDEX.is_file()
        else {"categories": [], "documents": []}
    )
    subject_of = {row["path"]: row["category"] for row in library["documents"]}
    records = {row["path"]: row for row in catalog["documents"]}
    categories = {row["key"]: row for row in catalog["categories"]}
    meta = {name: front_matter(text) for name, text in raw_texts.items()}
    texts = {name: strip_front_matter(text) for name, text in raw_texts.items()}
    titles = disambiguate_titles(
        {
            name: meta[name].get("title") or title_of(name, text)
            for name, text in texts.items()
        },
        {row["name"] for row in categories.values()}
        | {row["title"] for row in library["categories"]}
        | {"DreamCo Library", "DreamCo Library by subject"},
    )
    by_digest: dict[str, list[str]] = defaultdict(list)
    for name, text in raw_texts.items():
        if name not in volumes:
            by_digest[hashlib.sha256(text.encode()).hexdigest()].append(name)
    canonical_by_path = {}
    for same in by_digest.values():
        if len(same) > 1:
            canonical = min(same, key=lambda name: ("/_sources/" in name, name))
            canonical_by_path.update({name: canonical for name in same})
    tags = {name: set(records.get(name, {}).get("tags", [])) for name in names}
    groups: dict[str, list[str]] = defaultdict(list)
    for name in names:
        if name in volumes:
            continue
        for tag in tags[name]:
            groups[tag].append(name)
    rendered = {name: render(name, text, pages, held) for name, text in texts.items()}
    inbound: dict[str, list[str]] = defaultdict(list)
    for name in names:
        if name in volumes:
            continue
        for target in rendered[name][1]:
            inbound[target].append(name)

    members: dict[str, list[str]] = defaultdict(list)
    for name in names:
        url = page_for(name)
        if name in volumes:
            # A volume repeats documents that have their own pages, so search engines are told
            # to follow its links but not list it. People and Buddy can still read or download it.
            subject = meta[name].get("category", "")
            raw = f"library/volumes/{name.removeprefix(VOLUME_PREFIX)}"
            write(
                site, raw, (ROOT / name).read_text(encoding="utf-8", errors="replace")
            )
            body = (
                f'<nav aria-label="Subject"><a href="{BASE}/library/collections/{quote(subject)}.html">'
                f"{escape(subject.replace('-', ' ').capitalize())}</a></nav>{rendered[name][0]}"
                f'<aside><p class="meta">This volume gathers the full text of several documents in one place. '
                f'Each document also has its own page. <a href="{BASE}/{quote(raw)}">Download this volume as Markdown</a> · '
                f'<a href="{SOURCE}/{quote(name)}">View the source</a></p></aside>'
            )
            write(
                site,
                url,
                shell(
                    url,
                    titles[name],
                    meta[name].get("summary") or summary_of(titles[name], texts[name]),
                    body,
                    "CreativeWork",
                    robots="noindex,follow",
                ),
            )
            continue
        key = records.get(name, {}).get("category", "other-review")
        members[key].append(name)
        category = categories[key]
        extra = ""
        matches = programs_for(texts[name], programs)
        if matches:
            rows = [
                (
                    f"dreamco-institute.html?program={row['id']}",
                    f"{row['name']}: {row['track']}",
                )
                for row in matches
            ]
            items = "".join(
                f'<li><a href="{BASE}/{escape(url)}#programs">{escape(label)}</a></li>'
                for url, label in rows
            )
            extra += f"<h2>Study this</h2><ul>{items}</ul>"
        near = related(name, tags, groups)
        if near:
            extra += "<h2>Related</h2>" + links(
                [(page_for(row), titles[row]) for row in near]
            )
        if inbound[name]:
            rows = [(page_for(row), titles[row]) for row in sorted(inbound[name])[:20]]
            extra += "<h2>Mentioned in</h2>" + links(rows)
        subject = subject_of.get(name)
        subject_link = (
            f' · <a href="{BASE}/library/collections/{quote(subject)}.html">'
            f"{escape(subject.replace('-', ' ').capitalize())}</a>"
            if subject
            else ""
        )
        heading = (
            "" if "<h1" in rendered[name][0] else f"<h1>{escape(titles[name])}</h1>"
        )
        body = (
            f'<nav aria-label="Category"><a href="{BASE}/library/category-{category["key"]}.html">'
            f"{escape(category['name'])}</a>{subject_link}</nav>{heading}{rendered[name][0]}"
            f'<aside>{extra}<p class="meta">A document describes a plan or a design. It does not prove '
            f'the feature is running. <a href="{SOURCE}/{quote(name)}">View or edit the source</a></p></aside>'
        )
        learning = key in LEARNING_CATEGORIES or subject == "courses-and-learning"
        write(
            site,
            url,
            shell(
                url,
                titles[name],
                meta[name].get("summary") or summary_of(titles[name], texts[name]),
                body,
                "LearningResource" if learning else "TechArticle",
                canonical=page_for(canonical_by_path.get(name, name)),
            ),
        )

    urls = [
        page_for(name)
        for name in names
        if name not in volumes and canonical_by_path.get(name, name) == name
    ]
    for key, rows in sorted(members.items()):
        category, url = categories[key], f"library/category-{key}.html"
        listing = links(
            [
                (page_for(row), titles[row])
                for row in sorted(rows, key=lambda r: titles[r])
            ]
        )
        body = f"<h1>{escape(category['name'])}</h1><p>{escape(category['description'])}</p>{listing}"
        write(
            site,
            url,
            shell(
                url, category["name"], category["description"], body, "CollectionPage"
            ),
        )
        urls.append(url)
    urls += build_collections(site, library, pages, titles)
    cards = "".join(
        f'<li><a href="{BASE}/library/category-{key}.html">{escape(categories[key]["name"])}</a> '
        f"({len(rows)})<br>{escape(categories[key]['description'])}</li>"
        for key, rows in sorted(
            members.items(), key=lambda item: categories[item[0]]["name"]
        )
    )
    subjects = "".join(
        f'<li><a href="{BASE}/library/collections/{quote(row["id"])}.html">{escape(row["title"])}</a>'
        f"<br>{escape(row['description'])}</li>"
        for row in library["categories"]
    )
    documents = len(names) - len(volumes)
    summary = f"Browse {documents} DreamCo Technologies and Buddy AI documents by subject or by category."
    website = {
        "@type": "WebSite",
        "name": "DreamCo Technologies",
        "url": f"{BASE}/",
        "publisher": ORGANIZATION,
    }
    write(
        site,
        "library/index.html",
        shell(
            "library/index.html",
            "DreamCo Library",
            summary,
            f"<h1>DreamCo Technologies and Buddy AI documentation</h1><p>{summary}</p>"
            f'<p>Founded by <a href="{BASE}/irean-jordan.html">Irean Jordan</a>. These documents describe the project; they are not production certification.</p>'
            f"<p>{len(held)} documents or volumes are withheld or excluded from this public mirror; the repository originals remain in place.</p>"
            + (f"<h2>By subject</h2><ul>{subjects}</ul>" if subjects else "")
            + f"<h2>By category</h2><ul>{cards}</ul>",
            "CollectionPage",
            extra_data=[ORGANIZATION, website],
            canonical="library/",
        ),
    )
    write(site, "library/library.css", CSS)
    add_to_llms(site, library, volumes)
    # A data copy of the index for Buddy and model training, with unpublished documents removed.
    write(
        site,
        "library/index.json",
        json.dumps(
            {
                **{
                    k: v
                    for k, v in library.items()
                    if k not in ("documents", "categories")
                },
                "documents_total": documents,
                "categories": [
                    {
                        **row,
                        "volumes": [v for v in row.get("volumes", []) if v in volumes],
                        "documents": sum(
                            r["category"] == row["id"] and r["path"] in pages
                            for r in library["documents"]
                        ),
                    }
                    for row in library["categories"]
                ],
                "documents": [
                    {
                        **row,
                        "page": f"{BASE}/{quote(page_for(row['path']))}",
                        "volume": (
                            row.get("volume") if row.get("volume") in volumes else None
                        ),
                    }
                    for row in library["documents"]
                    if row["path"] in pages
                ],
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
    )
    extra_pages = site_pages(site)
    urls = ["library/", *extra_pages, *sorted(urls)]
    if len(urls) != len(set(urls)):
        raise SystemExit("The library sitemap has duplicate addresses")
    missing = [
        url
        for url in urls
        if not (site / (url + "index.html" if url.endswith("/") else url)).is_file()
    ]
    if missing:
        raise SystemExit(f"The library sitemap lists missing pages: {missing[:5]}")
    write(site, "library-sitemap.xml", sitemap(urls))
    return {
        "documents": documents,
        "categories": len(members),
        "subjects": len(library["categories"]),
        "volumes": len(volumes),
        "held_back": len(held),
        "withheld": len(held & set(tracked_markdown())),
        "duplicate_aliases": sum(
            name != target for name, target in canonical_by_path.items()
        ),
        "website_pages": len(extra_pages),
    }


def build_collections(
    site: Path, library: dict, pages: set[str], titles: dict[str, str]
) -> list[str]:
    """One page per library subject, listing every document with its one-line summary."""
    by_subject: dict[str, list[dict]] = defaultdict(list)
    for row in library["documents"]:
        by_subject[row["category"]].append(row)
    urls = []
    cards = []
    for subject in library["categories"]:
        key, url = subject["id"], f"library/collections/{subject['id']}.html"
        items = []
        for row in sorted(by_subject[key], key=lambda r: r["title"].lower()):
            path = row["path"]
            if path not in pages:
                continue  # working notes and held-back documents stay off the site
            note = f" — {escape(row['summary'])}" if row.get("summary") else ""
            items.append(
                f'<li><a href="{BASE}/{quote(page_for(path))}">{escape(titles.get(path, row["title"]))}</a>{note}</li>'
            )
        shelf = [
            f'<li><a href="{BASE}/{quote(page_for(v))}">{escape(titles.get(v, Path(v).stem))}</a> · '
            f'<a href="{BASE}/library/volumes/{quote(v.removeprefix(VOLUME_PREFIX))}">Markdown</a></li>'
            for v in subject.get("volumes", [])
            if v in pages
        ]
        body = (
            f"<h1>{escape(subject['title'])}</h1><p>{escape(subject['description'])}</p>"
            f"<p>{len(items)} documents.</p><ul>{''.join(items)}</ul>"
            + (
                "<h2>Full-text volumes</h2><p>Every document in this subject in one place, for "
                f"reading start to finish or training a model.</p><ul>{''.join(shelf)}</ul>"
                if shelf
                else ""
            )
        )
        write(
            site,
            url,
            shell(
                url, subject["title"], subject["description"], body, "CollectionPage"
            ),
        )
        urls.append(url)
        cards.append(
            f'<li><a href="{BASE}/{quote(url)}">{escape(subject["title"])}</a> ({len(items)})'
            f"<br>{escape(subject['description'])}</li>"
        )
    if cards:
        url = "library/collections/index.html"
        summary = "Every DreamCo and Buddy document, sorted into subjects."
        write(
            site,
            url,
            shell(
                url,
                "DreamCo Library by subject",
                summary,
                f"<h1>DreamCo Library by subject</h1><p>{summary}</p><ul>{''.join(cards)}</ul>",
                "CollectionPage",
            ),
        )
        urls.append(url)
    return urls


def add_to_llms(site: Path, library: dict, volumes: set[str]) -> None:
    """List the library in llms.txt so AI crawlers can find the subjects and full-text volumes."""
    target = site / "llms.txt"
    if not target.is_file() or not library["categories"]:
        return
    lines = [
        "",
        "## Documentation library",
        f"- Library home: {BASE}/library/",
        f"- Library by subject: {BASE}/library/collections/index.html",
    ]
    for subject in library["categories"]:
        lines.append(
            f"- {subject['title']}: {BASE}/library/collections/{quote(subject['id'])}.html"
        )
        for volume in subject.get("volumes", []):
            if volume in volumes:
                lines.append(
                    f"  - Full text (Markdown): {BASE}/library/volumes/{quote(volume.removeprefix(VOLUME_PREFIX))}"
                )
    text = target.read_text(encoding="utf-8").rstrip("\n")
    if "## Documentation library" not in text:
        target.write_text(text + "\n" + "\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--site", type=Path, help="Assembled public site folder")
    action.add_argument(
        "--stage-docs", type=Path, help="Create a filtered Jekyll source copy"
    )
    action.add_argument(
        "--verify-privacy",
        type=Path,
        help="Check the final artifact for held-back paths",
    )
    args = parser.parse_args()
    if args.stage_docs:
        held = stage_docs(args.stage_docs)
        print(json.dumps({"held_back": len(held)}))
        return 0
    if args.verify_privacy:
        verify_held_artifact(args.verify_privacy)
        print("Held-back artifact paths absent")
        return 0
    result = build(args.site)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
