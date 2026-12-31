#!/usr/bin/env python3
"""Keep GitHub Pages discovery files aligned with the live branch-root layout.

The deploy workflow still publishes ``website/`` at the site root, so
``website/sitemap.xml`` and page canonicals keep site-root URLs such as
``/buddy.html``. The live site currently serves the repository root, where
those pages live under ``/website/``. This generator writes the root
redirect stubs, root sitemap/robots copies, and a library fallback so the
canonical URLs resolve on the live layout without changing the deploy
artifact contract.

PR #21168 owns a small set of nav/sitemap entries. Those pages still get
root stubs here so their short paths work, but they are not added to the
sitemap by this generator.
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
SITEMAP = WEBSITE / "sitemap.xml"
ROBOTS = WEBSITE / "robots.txt"
BASE = "https://dreamco-technologies.github.io/Dreamcobots"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

# Owned by open PR #21168. Do not add these sitemap entries here.
RESERVED_SITEMAP = {
    "buddy-live-demos.html",
    "bot-scores.html",
    "three-categories.html",
    "go-live.html",
    "production-checklist.html",
    "fail-closed-routes.html",
    "division-status.html",
    "buddy-bootcamp.html",
}
SITEMAP_SKIP = {"404.html", "index.html"} | RESERVED_SITEMAP

STUB = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta http-equiv="refresh" content="0; url=website/{name}"><title>Open {name}</title></head>
<body><p><a href="website/{name}">Open {name}</a></p></body></html>
"""

LIBRARY_INDEX = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta http-equiv="refresh" content="0; url=../website/documentation-library.html"><title>Documentation library</title></head>
<body><p>The rendered Markdown library is published by the Pages deploy workflow. Until that deploy runs, this path opens the <a href="../website/documentation-library.html">Documentation Library</a>.</p></body></html>
"""

LIBRARY_SITEMAP = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="{NS}">
  <url><loc>{BASE}/library/</loc></url>
  <url><loc>{BASE}/website/documentation-library.html</loc></url>
</urlset>
"""

ROOT_ROBOTS = f"""User-agent: *
Allow: /

Sitemap: {BASE}/sitemap.xml
Sitemap: {BASE}/library-sitemap.xml
"""


def website_pages() -> list[str]:
    return sorted(p.name for p in WEBSITE.glob("*.html"))


def sitemap_urls(existing: list[str] | None = None) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()

    def add(url: str) -> None:
        if url not in seen:
            urls.append(url)
            seen.add(url)

    add(f"{BASE}/")
    for url in existing or []:
        add(url)
    for name in website_pages():
        if name in SITEMAP_SKIP:
            continue
        add(f"{BASE}/{name}")
    return urls


def render_sitemap(urls: list[str]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{NS}">',
    ]
    for url in urls:
        lines.append(f"  <url><loc>{url}</loc></url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def current_sitemap_urls() -> list[str]:
    if not SITEMAP.is_file():
        return []
    root = ET.parse(SITEMAP).getroot()
    return [node.text.strip() for node in root.findall(f"{{{NS}}}url/{{{NS}}}loc") if node.text]


def planned_files() -> dict[Path, str]:
    files: dict[Path, str] = {}
    sitemap = render_sitemap(sitemap_urls(current_sitemap_urls()))
    files[SITEMAP] = sitemap
    files[ROOT / "sitemap.xml"] = sitemap
    files[ROOT / "robots.txt"] = ROOT_ROBOTS
    files[ROOT / "library" / "index.html"] = LIBRARY_INDEX
    files[ROOT / "library-sitemap.xml"] = LIBRARY_SITEMAP
    for name in website_pages():
        if name == "index.html":
            continue
        stub = ROOT / name
        if stub.exists() and stub.read_text(encoding="utf-8", errors="replace").find(f"website/{name}") == -1:
            # Keep richer existing stubs (models.html and similar).
            continue
        if not stub.exists() or "http-equiv=\"refresh\"" in stub.read_text(encoding="utf-8", errors="replace"):
            if not stub.exists():
                files[stub] = STUB.format(name=name)
    return files


def write_all(check: bool = False) -> int:
    planned = planned_files()
    stale: list[str] = []
    for path, content in planned.items():
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if current != content:
            stale.append(str(path.relative_to(ROOT)))
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
    if check and stale:
        print("Stale Pages discovery files:", file=sys.stderr)
        for item in stale:
            print(f"  {item}", file=sys.stderr)
        print("Run: python3 tools/sync_pages_discovery.py", file=sys.stderr)
        return 1
    print(f"{'Checked' if check else 'Wrote'} {len(planned)} Pages discovery files.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not ROBOTS.is_file():
        print("website/robots.txt is missing", file=sys.stderr)
        return 1
    robots = ROBOTS.read_text(encoding="utf-8")
    if f"Sitemap: {BASE}/sitemap.xml" not in robots:
        print("website/robots.txt must keep the deploy-layout sitemap URL", file=sys.stderr)
        return 1
    return write_all(check=args.check)


if __name__ == "__main__":
    sys.exit(main())
