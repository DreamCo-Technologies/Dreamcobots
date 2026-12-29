"""Render strictly reviewed public Markdown into the existing Pages artifact."""

import hashlib
import html
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = "https://dreamco-technologies.github.io/Dreamcobots"
ORG = "https://github.com/DreamCo-Technologies"
REPO = ORG + "/Dreamcobots"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
CATALOG = "public-showcase-catalog.html"
PUBLIC_DOCS = Path(__file__).resolve().parents[1] / "public_docs"
REQUIRED = {
    "dreamco-showcase.html",
    "buddy-os.html",
    "investors.html",
    "irean-jordan.html",
}


def markdown_body(source):
    """Small, safe Markdown subset; no raw HTML, URL destinations or scripts."""
    if any(x in source for x in ("<", ">", "](", "![", "`", "\x00")):
        raise ValueError("unsupported Markdown syntax in reviewed public document")
    if re.search(
        r"(?i)(?:\b(?:password|secret_key|api_key|access_token)\s*[:=]|"
        r"\b(?:sk-|ghp_|AKIA)[a-z0-9_]{12,}|\b\S+@\S+\.\S+\b|"
        r"\.agents/|/home/|/workspace/)",
        source,
    ):
        raise ValueError("potential sensitive content in reviewed public document")
    output = []
    in_list = False
    for line in source.splitlines():
        if in_list and not line.startswith("- "):
            output.append("</ul>")
            in_list = False
        if line.startswith("- "):
            if not in_list:
                output.append("<ul>")
                in_list = True
            output.append("<li>" + html.escape(line[2:]) + "</li>")
        elif line.startswith("# "):
            output.append("<h1>" + html.escape(line[2:]) + "</h1>")
        elif line.startswith("## "):
            output.append("<h2>" + html.escape(line[3:]) + "</h2>")
        elif line.strip():
            output.append("<p>" + html.escape(line) + "</p>")
    if in_list:
        output.append("</ul>")
    if sum(line.startswith("<h1>") for line in output) != 1:
        raise ValueError("public document requires one primary heading")
    return "\n".join(output)


def load_reviewed(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("public document directory must be a real directory")
    manifest = root / "approved.json"
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("public approval manifest missing")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if (
        set(data) != {"schema", "entries"}
        or data["schema"] != "dreamco.public_showcase.v1"
    ):
        raise ValueError("invalid public approval manifest")
    entries = data["entries"]
    if not isinstance(entries, list) or not entries or len(entries) > 100:
        raise ValueError("invalid public approval records")
    seen, sources, results = set(), set(), []
    for entry in entries:
        if set(entry) != {"source", "page", "title", "description", "sha256"}:
            raise ValueError("invalid public approval record")
        source, page = entry["source"], entry["page"]
        if (
            not isinstance(source, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}\.md", source)
            or not isinstance(page, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}\.html", page)
            or page in seen
            or source in sources
            or page == CATALOG
        ):
            raise ValueError("invalid or duplicate public source or page")
        for name in ("title", "description"):
            if not isinstance(entry[name], str) or not 1 <= len(entry[name]) <= 180:
                raise ValueError("invalid public description or title")
            # Metadata uses the same conservative text policy.
            markdown_body("# " + entry[name])
        path = root / source
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 32768:
            raise ValueError("missing or unsafe reviewed public source")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != entry["sha256"]:
            raise ValueError("public source digest mismatch; review before publication")
        results.append((entry, markdown_body(payload.decode("utf-8"))))
        seen.add(page)
        sources.add(source)
    if not REQUIRED.issubset(seen):
        raise ValueError("required public showcase page missing")
    return results


def render(page, title, description, body, nav):
    esc = html.escape
    canonical = f"{BASE}/{page}"
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": BASE + "/irean-jordan.html#person",
                "name": "Irean Jordan",
                "url": BASE + "/irean-jordan.html",
                "worksFor": {"@id": BASE + "/dreamco-showcase.html#organization"},
            },
            {
                "@type": "Organization",
                "@id": BASE + "/dreamco-showcase.html#organization",
                "name": "DreamCo Technologies",
                "url": BASE + "/dreamco-showcase.html",
                "sameAs": [ORG],
                "founder": {"@id": BASE + "/irean-jordan.html#person"},
            },
            {
                "@type": "SoftwareApplication",
                "@id": BASE + "/buddy-os.html#software",
                "name": "Buddy AI",
                "url": BASE + "/buddy-os.html",
                "applicationCategory": "DeveloperApplication",
                "creator": {"@id": BASE + "/dreamco-showcase.html#organization"},
            },
            {
                "@type": "WebPage",
                "name": title,
                "description": description,
                "url": canonical,
                "publisher": {"@id": BASE + "/dreamco-showcase.html#organization"},
            },
        ],
    }
    schema = (
        json.dumps(graph, ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    links = " ".join(f'<a href="{esc(p)}">{esc(t)}</a>' for p, t in nav)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | DreamCo Technologies</title><meta name="description" content="{esc(description)}">
<meta name="author" content="Irean Jordan"><meta name="robots" content="index,follow">
<link rel="canonical" href="{canonical}"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{canonical}">
<meta property="og:type" content="website"><meta property="og:site_name" content="DreamCo Technologies">
<link rel="stylesheet" href="styles.css"><script type="application/ld+json">{schema}</script></head>
<body><script src="repository-actions.js" data-repository-actions="true" defer></script><main class="container"><header><nav aria-label="Public showcase">{links}</nav></header>
<article class="card card-lg">{body}</article>
<footer><p>Official project references: <a href="{ORG}">DreamCo Technologies</a> · <a href="{REPO}">Dreamcobots repository</a>.</p></footer>
</main></body></html>
"""


def stage_showcase(target, root=PUBLIC_DOCS):
    reviewed = load_reviewed(root)
    nav = [(e["page"], e["title"]) for e, _ in reviewed] + [
        (CATALOG, "Public document catalog"),
        ("buddy.html", "Open Buddy"),
        ("buddy-command-center.html", "Command Center"),
        ("production-evidence.html", "Evidence overview"),
        ("public-documentation.html", "Public documentation"),
    ]
    if any((target / name).exists() for name, _ in nav[:-4]):
        raise ValueError("showcase page would overwrite existing artifact")
    for page, _ in nav[-4:]:
        if not (target / page).is_file():
            raise ValueError("required existing site link missing")
    catalog_body = "<h1>Reviewed public document catalog</h1><p>Only explicitly approved summaries are published. No indexing or production-readiness claim.</p><p><a href='data/public-showcase-catalog.json'>Machine-readable catalog</a></p><ul>"
    catalog_body += (
        "".join(
            f'<li><a href="{html.escape(e["page"])}">{html.escape(e["title"])}</a> — {html.escape(e["description"])}</li>'
            for e, _ in reviewed
        )
        + "</ul>"
    )
    for e, body in reviewed:
        (target / e["page"]).write_text(
            render(e["page"], e["title"], e["description"], body, nav), encoding="utf-8"
        )
    (target / CATALOG).write_text(
        render(
            CATALOG,
            "Reviewed public document catalog",
            "Explicitly approved DreamCo summaries.",
            catalog_body,
            nav,
        ),
        encoding="utf-8",
    )
    for name in ("public-documentation.html", "buddy.html"):
        path = target / name
        content = path.read_text(encoding="utf-8")
        if content.count("</main>") < 1 or CATALOG in content:
            raise ValueError("existing site showcase integration needs review")
        content = content.replace(
            "</main>",
            f'<p><a href="{CATALOG}">DreamCo founder, investor overview and public document catalog</a></p></main>',
            1,
        )
        path.write_text(content, encoding="utf-8")
    machine_catalog = target / "data/public-showcase-catalog.json"
    if machine_catalog.exists():
        raise ValueError("public showcase catalog would overwrite existing artifact")
    machine_catalog.write_text(
        json.dumps(
            {
                "schema": "dreamco.public_showcase_catalog.v1",
                "indexing_verified": False,
                "production_verified": False,
                "entries": [
                    {
                        "title": e["title"],
                        "description": e["description"],
                        "url": f"{BASE}/{e['page']}",
                    }
                    for e, _ in reviewed
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    sitemap = target / "sitemap.xml"
    tree = ET.parse(sitemap)
    urls = [node.text for node in tree.findall(f"{{{NS}}}url/{{{NS}}}loc")]
    for page in [e["page"] for e, _ in reviewed] + [CATALOG]:
        url = f"{BASE}/{page}"
        if url in urls:
            raise ValueError("duplicate showcase sitemap URL")
        ET.SubElement(
            ET.SubElement(tree.getroot(), f"{{{NS}}}url"), f"{{{NS}}}loc"
        ).text = url
    ET.register_namespace("", NS)
    tree.write(sitemap, encoding="utf-8", xml_declaration=True)
