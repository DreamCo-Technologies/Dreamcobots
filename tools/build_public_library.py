#!/usr/bin/env python3
"""Turn the repository's Markdown into linked web pages that search engines can read.

This runs while the public site is assembled, so the pages are never committed. Originals stay where
they are. Every page links to its source file, its category, related documents, and the documents
that link to it.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_buddy_public_site import SECRET_VALUE_PATTERNS

BASE = "https://dreamco-technologies.github.io/Dreamcobots"
SOURCE = "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main"
CATALOG = ROOT / "docs" / "knowledge-base" / "catalog.json"
PROGRAMS = ROOT / "website" / "data" / "dreamco-institute-programs.json"
# Working notes for coding agents and repository settings are not reader documentation.
EXCLUDED = (".agents/", ".github/")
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


def tracked_markdown() -> list[str]:
    output = subprocess.run(
        ["git", "ls-files", "-z", "*.md"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return sorted(
        name for name in output.split("\0") if name and not name.startswith(EXCLUDED)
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


def rewrite(href: str, path: str, pages: set[str], targets: set[str]) -> str:
    """Point a repository link at its web page, or at the source file when it has no page."""
    parts = urlsplit(href)
    if parts.scheme or parts.netloc or not parts.path:
        return href
    raw = unquote(parts.path)
    target = posixpath.normpath(
        raw.lstrip("/")
        if raw.startswith("/")
        else posixpath.join(posixpath.dirname(path), raw)
    )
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


def render(path: str, text: str, pages: set[str]) -> tuple[str, set[str]]:
    # Raw HTML is shown as text, so a document cannot add a script to the public site.
    engine = MarkdownIt("commonmark", {"html": False}).enable(
        ["table", "strikethrough"]
    )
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
                    link = rewrite(str(value), path, pages, targets)
                    if name == "src":
                        link = link.replace(
                            f"{SOURCE}/", f"{SOURCE.replace('/blob/', '/raw/')}/"
                        )
                    child.attrSet(name, link)
    return engine.renderer.render(tokens, engine.options, {}), targets - {path}


def shell(
    url: str, title: str, summary: str, body: str, kind: str = "TechArticle"
) -> str:
    data = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": kind,
            "name": title,
            "headline": title[:110],
            "description": summary,
            "url": f"{BASE}/{url}",
            "publisher": {"@type": "Organization", "name": "DreamCo Technologies"},
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | DreamCo Library</title>
<meta name="description" content="{escape(summary)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{BASE}/{escape(url)}">
<link rel="stylesheet" href="{BASE}/library/library.css">
<script type="application/ld+json">{data}</script></head>
<body><header><nav aria-label="Site"><a href="{BASE}/buddy.html">Ask Buddy</a> · <a href="{BASE}/library/index.html">Library</a> · <a href="{BASE}/dreamco-institute.html">Institute</a></nav></header>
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


def build(site: Path) -> dict[str, int]:
    names = tracked_markdown()
    pages = set(names)
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    programs = json.loads(PROGRAMS.read_text(encoding="utf-8"))["programs"]
    records = {row["path"]: row for row in catalog["documents"]}
    categories = {row["key"]: row for row in catalog["categories"]}
    texts = {}
    for name in names:
        text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        for label, pattern in SECRET_VALUE_PATTERNS.items():
            if pattern.search(text):
                raise SystemExit(
                    f"Refusing to publish {name}: it looks like it holds a {label}"
                )
        texts[name] = strip_front_matter(text)
    titles = {name: title_of(name, text) for name, text in texts.items()}
    tags = {name: set(records.get(name, {}).get("tags", [])) for name in names}
    groups: dict[str, list[str]] = defaultdict(list)
    for name in names:
        for tag in tags[name]:
            groups[tag].append(name)
    rendered = {name: render(name, text, pages) for name, text in texts.items()}
    inbound: dict[str, list[str]] = defaultdict(list)
    for name in names:
        for target in rendered[name][1]:
            inbound[target].append(name)

    members: dict[str, list[str]] = defaultdict(list)
    for name in names:
        members[records.get(name, {}).get("category", "other-review")].append(name)
        category = categories[records.get(name, {}).get("category", "other-review")]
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
        url = page_for(name)
        heading = (
            "" if "<h1" in rendered[name][0] else f"<h1>{escape(titles[name])}</h1>"
        )
        body = (
            f'<nav aria-label="Category"><a href="{BASE}/library/category-{category["key"]}.html">'
            f"{escape(category['name'])}</a></nav>{heading}{rendered[name][0]}"
            f'<aside>{extra}<p class="meta">A document describes a plan or a design. It does not prove '
            f'the feature is running. <a href="{SOURCE}/{quote(name)}">View or edit the source</a></p></aside>'
        )
        write(
            site,
            url,
            shell(url, titles[name], summary_of(titles[name], texts[name]), body),
        )

    urls = [page_for(name) for name in names]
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
    cards = "".join(
        f'<li><a href="{BASE}/library/category-{key}.html">{escape(categories[key]["name"])}</a> '
        f"({len(rows)})<br>{escape(categories[key]['description'])}</li>"
        for key, rows in sorted(
            members.items(), key=lambda item: categories[item[0]]["name"]
        )
    )
    summary = f"Browse {len(names)} DreamCo and Buddy documents by category."
    write(
        site,
        "library/index.html",
        shell(
            "library/index.html",
            "DreamCo Library",
            summary,
            f"<h1>DreamCo Library</h1><p>{summary}</p><ul>{cards}</ul>",
            "CollectionPage",
        ),
    )
    write(site, "library/library.css", CSS)
    extra_pages = site_pages(site)
    urls = ["library/index.html", *extra_pages, *sorted(urls)]
    if len(urls) != len(set(urls)):
        raise SystemExit("The library sitemap has duplicate addresses")
    missing = [url for url in urls if not (site / url).is_file()]
    if missing:
        raise SystemExit(f"The library sitemap lists missing pages: {missing[:5]}")
    write(site, "library-sitemap.xml", sitemap(urls))
    return {
        "documents": len(names),
        "categories": len(members),
        "website_pages": len(extra_pages),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--site", type=Path, required=True, help="Assembled public site folder"
    )
    result = build(parser.parse_args().site)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
