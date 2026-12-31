#!/usr/bin/env python3
"""Fail when Pages sitemap URLs, canonicals, or buttons would break on the live site.

The live GitHub Pages site currently serves the repository root. Canonical
and sitemap URLs still use the deploy-artifact short paths (``/page.html``).
Those short paths must resolve, either as a real file or as a redirect stub
to ``website/page.html``. The same sitemap entries must also match a file
under ``website/`` so the manual deploy workflow stays valid.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
BASE = "https://dreamco-technologies.github.io/Dreamcobots"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
BUTTON_PAGES = ("settings.html", "ecosystem.html", "debug.html")
RESERVED_NAV: set[str] = set()
RESERVED_SITEMAP: set[str] = set()


class ButtonParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.buttons: list[dict[str, str]] = []
        self.scripts: list[str] = []
        self.inline: list[str] = []
        self._in_script = False
        self._current: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "script":
            self._in_script = True
            if a.get("src"):
                self.scripts.append(a["src"])
        if tag == "button":
            self._current = {
                "id": a.get("id", ""),
                "type": a.get("type", ""),
                "disabled": (
                    "disabled"
                    if "disabled" in a or a.get("disabled") == ""
                    else a.get("disabled", "")
                ),
                "onclick": a.get("onclick", ""),
                "label": "",
                "handlers": " ".join(v for k, v in a.items() if k.startswith("on")),
            }

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False
        if tag == "button" and self._current is not None:
            self.buttons.append(self._current)
            self._current = None

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self.inline.append(data)
        elif self._current is not None and data.strip() and not self._current["label"]:
            self._current["label"] = data.strip()


def sitemap_locs(path: Path) -> list[str]:
    root = ET.parse(path).getroot()
    return [
        node.text.strip() for node in root.findall("sm:url/sm:loc", NS) if node.text
    ]


def live_target(url: str) -> Path | None:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        return None
    prefix = urlsplit(BASE).path.rstrip("/")
    path = parts.path
    path = path.removeprefix(prefix)
    rel = path.lstrip("/")
    if rel in {"", "/"}:
        return ROOT / "index.html"
    target = ROOT / rel
    if rel.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


def deploy_target(url: str) -> Path | None:
    parts = urlsplit(url)
    prefix = urlsplit(BASE).path.rstrip("/")
    path = parts.path
    path = path.removeprefix(prefix)
    rel = path.lstrip("/") or "index.html"
    if rel.endswith("/"):
        rel = rel + "index.html"
    return WEBSITE / rel


def canonical_href(html: str) -> str | None:
    match = re.search(
        r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',
        html,
        re.IGNORECASE,
    )
    if match:
        return match.group(1)
    match = re.search(
        r'<link\s+href=["\']([^"\']+)["\']\s+rel=["\']canonical["\']',
        html,
        re.IGNORECASE,
    )
    return match.group(1) if match else None


def page_scripts(page: Path, parser: ButtonParser) -> str:
    chunks = list(parser.inline)
    for src in parser.scripts:
        if "://" in src or src.startswith("//"):
            continue
        target = (page.parent / src.split("?")[0]).resolve()
        if target.is_file():
            chunks.append(target.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks)


def button_handled(button: dict[str, str], js: str) -> bool:
    if button.get("disabled"):
        return True
    if button.get("handlers") or button.get("onclick"):
        return True
    if button.get("type") == "submit":
        return True
    ident = button.get("id") or ""
    if ident and re.search(
        rf"""(['"`#]){re.escape(ident)}(['"`\s.\[:,)])|\b{re.escape(ident)}\b""", js
    ):
        return True
    label = button.get("label") or ""
    return bool(label and label in js)


def check() -> dict:
    errors: list[str] = []
    sitemap_path = WEBSITE / "sitemap.xml"
    root_sitemap = ROOT / "sitemap.xml"
    if not sitemap_path.is_file():
        errors.append("website/sitemap.xml is missing")
        urls: list[str] = []
    else:
        urls = sitemap_locs(sitemap_path)
    if not root_sitemap.is_file():
        errors.append("root sitemap.xml is missing; live /sitemap.xml would 404")
    elif sitemap_path.is_file() and root_sitemap.read_text(
        encoding="utf-8"
    ) != sitemap_path.read_text(encoding="utf-8"):
        errors.append("root sitemap.xml does not match website/sitemap.xml")

    robots_root = ROOT / "robots.txt"
    robots_web = WEBSITE / "robots.txt"
    if not robots_root.is_file():
        errors.append("root robots.txt is missing; live /robots.txt would 404")
    else:
        robots = robots_root.read_text(encoding="utf-8")
        for needed in (f"{BASE}/sitemap.xml", f"{BASE}/library-sitemap.xml"):
            if needed not in robots:
                errors.append(f"root robots.txt does not list {needed}")
    if robots_web.is_file():
        robots = robots_web.read_text(encoding="utf-8")
        if f"Sitemap: {BASE}/sitemap.xml" not in robots:
            errors.append("website/robots.txt lost the deploy-layout sitemap URL")

    for required in (ROOT / "library" / "index.html", ROOT / "library-sitemap.xml"):
        if not required.is_file():
            errors.append(
                f"{required.relative_to(ROOT)} is missing; live library discovery would 404"
            )

    sitemap_404 = []
    for url in urls:
        live = live_target(url)
        deployed = deploy_target(url)
        if live is None or not live.is_file():
            sitemap_404.append(url)
            errors.append(f"sitemap URL 404 on live layout: {url}")
        if deployed is None or not deployed.is_file():
            errors.append(f"sitemap URL has no website file for deploy layout: {url}")
        # Sitemap entries must stay at the Pages site root so the deploy artifact
        # layout remains valid.
        depth = urlsplit(url).path.rstrip("/").count("/")
        root_depth = urlsplit(BASE).path.rstrip("/").count("/")
        if depth > root_depth and "/website/" in urlsplit(url).path:
            errors.append(
                f"sitemap URL uses /website/ and would break the deploy layout: {url}"
            )

    canonical_misses = []
    for page in sorted(WEBSITE.glob("*.html")):
        href = canonical_href(page.read_text(encoding="utf-8", errors="replace"))
        if not href:
            continue
        if href.startswith("/"):
            url = BASE + href
        elif href.startswith("http"):
            url = href
        else:
            # Relative canonicals resolve against the page URL. On the live
            # site that is /website/, which is already a 200.
            continue
        live = live_target(url)
        if live is None or not live.is_file():
            canonical_misses.append({"page": page.name, "canonical": href})
            errors.append(f"canonical 404 on live layout: {page.name} -> {href}")

    unhandled = []
    for name in BUTTON_PAGES:
        page = WEBSITE / name
        parser = ButtonParser()
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        js = page_scripts(page, parser)
        for button in parser.buttons:
            if not button_handled(button, js):
                unhandled.append(
                    {"page": name, "label": button.get("label"), "id": button.get("id")}
                )
                errors.append(
                    f"unhandled button on {name}: {button.get('label') or button.get('id') or '(no label)'}"
                )

    nav = (WEBSITE / "nav.js").read_text(encoding="utf-8")
    sitemap_names = {
        Path(urlsplit(url).path).name
        for url in urls
        if urlsplit(url).path.endswith(".html")
    }
    missing_sitemap = []
    missing_nav = []
    missing_nav_js = []
    # Industry pack pages are reached from the industry-packs.html index, which is in the menu.
    pack_index = WEBSITE / "industry-packs.html"
    pack_links = pack_index.read_text(encoding="utf-8") if pack_index.is_file() else ""
    for page in sorted(WEBSITE.glob("*.html")):
        name = page.name
        html = page.read_text(encoding="utf-8", errors="replace")
        if (
            name not in {"404.html", "index.html"}
            and name not in RESERVED_SITEMAP
            and name not in sitemap_names
        ):
            missing_sitemap.append(name)
            errors.append(f"website page missing from sitemap: {name}")
        in_menu = f"href: '{name}'" in nav or (
            name.startswith("industry-") and f'href="{name}"' in pack_links
        )
        if (
            name not in {"404.html", "index.html"}
            and name not in RESERVED_NAV
            and not in_menu
        ):
            missing_nav.append(name)
            errors.append(f"website page missing from nav.js: {name}")
        # A page that declares itself private and blocks every network request cannot run
        # the shared menu's search. It must still offer its own navigation links.
        private_page = (
            "data-private-local-report" in html
            and "connect-src 'none'" in html
            and "repository-actions.js" in html
        )
        if name != "404.html" and "nav.js" not in html and not private_page:
            missing_nav_js.append(name)
            errors.append(f"website page does not load nav.js: {name}")

    library = WEBSITE / "documentation-library.html"
    if library.is_file() and "PULL_REQUEST_TEMPLATE.md" in library.read_text(
        encoding="utf-8"
    ):
        errors.append(
            "documentation-library.html still links the wrong-case PR template"
        )
    bootcamp = WEBSITE / "hf-bootcamp.html"
    if bootcamp.is_file() and "ParagEkbote/hf-model-inspector" in bootcamp.read_text(
        encoding="utf-8"
    ):
        errors.append(
            "hf-bootcamp.html still links the missing hf-model-inspector repository"
        )

    return {
        "ok": not errors,
        "sitemap_urls": len(urls),
        "sitemap_404": sitemap_404,
        "canonical_misses": canonical_misses,
        "unhandled_buttons": unhandled,
        "missing_sitemap": missing_sitemap,
        "missing_nav": missing_nav,
        "missing_nav_js": missing_nav_js,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = check()
    if args.json:
        print(json.dumps(result, indent=2))
    elif result["ok"]:
        print(
            f"Pages discovery check passed: {result['sitemap_urls']} sitemap URLs, "
            "0 live 404s, 0 canonical misses, 0 unhandled buttons."
        )
    else:
        print("Pages discovery check failed:", file=sys.stderr)
        for error in result["errors"]:
            print(f"  {error}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
