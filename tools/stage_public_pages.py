"""Stage the public website without exporting the repository documentation inventory."""

import argparse
import json
import re
import shutil
from pathlib import Path

if __package__:
    from .build_public_showcase import stage_showcase
else:
    from build_public_showcase import stage_showcase

BASE = "https://dreamco-technologies.github.io/Dreamcobots"
PUBLIC_MARKDOWN = "README.md"
EXTENSIONS = {
    ".html",
    ".js",
    ".json",
    ".css",
    ".png",
    ".svg",
    ".txt",
    ".xml",
    ".webmanifest",
}
SPECIAL = {".nojekyll", "_headers", "_redirects"}
SCOPE = (
    "Public projection only; complete inventory requires authorized repository access."
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def public_record(path, approved_assets):
    return path == PUBLIC_MARKDOWN or path in approved_assets


def restricted_page(title, relative, detail):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | DreamCo</title><link rel="canonical" href="{BASE}/{relative}"><link rel="stylesheet" href="styles.css"></head>
<body><header><nav aria-label="Public documentation"><a href="index.html">Home</a> · <a href="buddy.html">Open Buddy</a> · <a href="public-documentation.html">Documentation</a></nav></header><script src="repository-actions.js" data-repository-actions="true" defer></script><main><h1>{title}</h1>
<p>{SCOPE} Full document paths, source excerpts, checklists and per-file evidence are not included in this public artifact.
Use the authorized checkout for the full audit.</p>{detail}<p><a href="public-documentation.html">Browse public documentation</a></p>
<p><a href="data/public-documentation-discovery.json">Public machine-readable catalog</a></p></main></body></html>
"""


def validate_public_scan_catalog(target):
    catalog = read_json(target / "data/engineering-scan-catalog.json")
    if set(catalog) != {
        "schema",
        "catalog_sha256",
        "status",
        "counts",
        "entries",
        "scope",
    }:
        raise ValueError("engineering catalog is not the public projection")
    if (
        catalog["schema"] != "dreamco.engineering_scan_catalog_public.v1"
        or not re.fullmatch(r"[a-f0-9]{64}", catalog["catalog_sha256"])
        or catalog["scope"]
        != "Public wiring inventory only. No execution or production readiness claim."
        or catalog["status"]
        not in {"valid", "valid_with_external_dependencies", "invalid"}
    ):
        raise ValueError("invalid public engineering catalog")
    keys = {
        "scan_count",
        "wired_count",
        "daily_count",
        "scheduled_count",
        "external_dependency_count",
        "invalid_count",
    }
    counts = catalog["counts"]
    if set(counts) != keys or any(
        type(value) is not int or value < 0 for value in counts.values()
    ):
        raise ValueError("invalid public engineering counts")
    entries = catalog["entries"]
    if not isinstance(entries, list) or len(entries) != counts["scan_count"]:
        raise ValueError("invalid public engineering entry count")
    for entry in entries:
        if (
            set(entry)
            != {
                "id",
                "domain",
                "status",
                "wired_to_run_everything",
                "included_in_daily_mode",
                "scheduled",
            }
            or not all(
                isinstance(entry[key], str)
                and re.fullmatch(r"[a-z][a-z0-9_]{2,79}", entry[key])
                for key in ("id", "domain")
            )
            or entry["status"]
            not in {"wired", "scheduled", "external_dependency", "not_wired", "invalid"}
            or any(
                type(entry[key]) is not bool
                for key in (
                    "wired_to_run_everything",
                    "included_in_daily_mode",
                    "scheduled",
                )
            )
        ):
            raise ValueError("invalid public engineering entry")


def project_documentation(target, approved_assets):
    library = """<ul><li><a href="https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/README.md">Repository README</a></li>
<li><a href="repository-guide.html">Repository guide</a></li>
<li><a href="buddy-capabilities.html">Buddy capabilities</a></li>
<li><a href="production-evidence.html">Production evidence</a></li></ul>"""
    (target / "documentation-library.html").write_text(
        restricted_page("Documentation Library", "documentation-library.html", library),
        encoding="utf-8",
    )

    # The full source indexes remain unchanged in the authorized source checkout.
    specs = (
        (
            "markdown-audit.html",
            "Markdown Requirements Audit",
            "data/markdown-requirements-audit.json",
            "items",
            ("markdown_files", "completed", "in_progress", "not_started", "blocked"),
        ),
        (
            "markdown-gap-audit.html",
            "Markdown Implementation Gap Audit",
            "data/markdown-implementation-gap-audit.json",
            "documents",
            (
                "document_count",
                "actionable_claim_lines",
                "documents_with_missing_paths",
                "documents_without_implementation_references",
                "documents_without_test_references",
            ),
        ),
    )
    for page, title, path, rows, keys in specs:
        source = read_json(target / path)
        source_counts = source["counts"] if rows == "items" else source
        aggregate = {key: source_counts[key] for key in keys}
        if any(type(value) is not int or value < 0 for value in aggregate.values()):
            raise ValueError("invalid aggregate documentation count")
        detail = "<h2>Repository snapshot totals</h2><p>Historical generated audit counts, not runtime or production verification.</p><dl>"
        detail += "".join(
            f"<dt>{key.replace('_', ' ')}</dt><dd>{value:,}</dd>"
            for key, value in aggregate.items()
        )
        detail += f'</dl><p><a href="{path}">Machine-readable aggregate</a></p>'
        (target / page).write_text(
            restricted_page(title, page, detail), encoding="utf-8"
        )
        write_json(
            target / path,
            {
                "schema": source["schema"],
                "scope": SCOPE,
                "public_projection": True,
                "inventory_available": False,
                "source_snapshot_counts": aggregate,
                rows: [],
            },
        )

    data = read_json(target / "data/public-documentation-discovery.json")
    entries = [
        entry
        for entry in data["entries"]
        if entry["url"]
        == "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/README.md"
    ]
    if len(entries) != 1:
        raise ValueError("allowlisted README discovery must exist exactly once")
    compact = {
        "schema_version": 1,
        "schema": "dreamco.markdown_search_index.v1",
        "summary": {"documents": 1},
        "documents": [
            {
                "i": "document:README.md",
                "t": "Repository README",
                "s": SCOPE,
                "u": entries[0]["url"],
                "k": ["README", "public documentation"],
                "c": "Public documentation",
                "d": "",
                "x": "documentation_source_not_implementation_evidence",
                "l": "repository_documentation",
                "e": PUBLIC_MARKDOWN,
                "y": "document",
            }
        ],
    }
    (target / "data/markdown-documentation-search.js").write_text(
        "window.DREAMCO_MARKDOWN_DOCUMENTATION_DATA=" + json.dumps(compact) + ";\n",
        encoding="utf-8",
    )

    # Retain non-path aggregate documentation metrics; do not publish per-file proof/items.
    path = target / "data/command-center/documentation-status.json"
    data = read_json(path)
    data["items"] = []
    data["repository_areas"] = []
    data["scope"] = SCOPE
    data["public_projection"] = True
    write_json(path, data)

    path = target / "data/pages-connection-index.json"
    data = read_json(path)
    data["files"] = [
        row for row in data["files"] if public_record(row["path"], approved_assets)
    ]
    data["scope"] = SCOPE
    data["counts"] = {
        "tracked_files": len(data["files"]),
        "pages": sum(bool(row.get("page")) for row in data["files"]),
    }
    write_json(path, data)

    # Generic repository browsers should not re-export the complete path inventory.
    path = target / "data/command-center/repository-browser.json"
    data = read_json(path)
    data["items"] = [
        row for row in data["items"] if public_record(row["path"], approved_assets)
    ]
    data["areas"] = [row for row in data["areas"] if row.get("id") == "website"]
    data["scope"] = SCOPE
    data["public_projection"] = True
    data["summary"]["repository_total_files"] = data["summary"]["files"]
    data["summary"]["files"] = len(data["items"])
    data["summary"]["protected_paths"] = sum(
        bool(row.get("protected")) for row in data["items"]
    )
    write_json(path, data)

    path = target / "data/repository-connections.json"
    data = read_json(path)
    for repo in data["repositories"]:
        repo["files"] = [
            row
            for row in repo["files"]
            if repo["name"] == "DreamCo-Technologies/Dreamcobots"
            and public_record(row["path"], approved_assets)
        ]
    data["scope"] = SCOPE
    write_json(path, data)

    path = target / "data/master-directive-status.json"
    data = read_json(path)
    data["unified_plan"]["sources"] = []
    data["unified_plan"]["source_scope"] = SCOPE
    write_json(path, data)

    path = target / "repository-guide.html"
    html = path.read_text(encoding="utf-8")
    html, replacements = re.subn(
        r'<section id="areas">.*?</section>',
        '<section id="areas"><h2>Source folders</h2><p>'
        + SCOPE
        + '</p><a href="public-documentation.html">Public documentation</a></section>',
        html,
        flags=re.DOTALL,
    )
    if replacements != 1:
        raise ValueError("repository guide source area changed; review projection")
    path.write_text(html, encoding="utf-8")

    # The public build must not describe a withheld inventory as a complete library.
    path = target / "buddy.html"
    html = path.read_text(encoding="utf-8")
    html = html.replace(
        "All Markdown files · searchable categories",
        "Public documentation entry points",
    )
    html = html.replace(
        "Complete Markdown category index", "Authorized GitHub category index"
    )
    html = html.replace(
        "Browse all 2,008 tracked Markdown documents, organized into repository categories. Search by filename or folder. Original files remain in place.",
        SCOPE,
    ).replace("Open the complete categorized library", "Open public documentation")
    path.write_text(html, encoding="utf-8")

    for page in (
        "master-build.html",
        "repositories.html",
        "search.html",
        "repository-workbench.html",
    ):
        path = target / page
        if path.exists():
            html = path.read_text(encoding="utf-8")
            html, count = re.subn(
                r"<body(?:\s[^>]*)?>",
                lambda match: match[0] + '<p role="note">' + SCOPE + "</p>",
                html,
                count=1,
            )
            if count != 1:
                raise ValueError(f"missing body in {page}")
            path.write_text(html, encoding="utf-8")


def stage(source, target):
    if target.exists() or target.is_symlink():
        raise ValueError("public artifact target must be fresh")
    if (
        not source.is_dir()
        or source.is_symlink()
        or source.resolve() in target.resolve().parents
    ):
        raise ValueError("source and artifact must be separate directories")
    target.mkdir()
    approved_assets = set()
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if path.is_symlink():
            raise ValueError("symbolic link in public website")
        if path.is_dir():
            continue
        if not path.is_file() or (
            path.suffix not in EXTENSIONS and relative.as_posix() not in SPECIAL
        ):
            raise ValueError("non-public file type in website")
        if (
            any(part.startswith(".") for part in relative.parts)
            and relative.as_posix() not in SPECIAL
        ):
            raise ValueError("hidden file in public website")
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        approved_assets.add("website/" + relative.as_posix())
    validate_public_scan_catalog(target)
    project_documentation(target, approved_assets)
    stage_showcase(target)
    # Rotate the deployed service-worker caches so old full indexes are not reused.
    worker = target / "service-worker.js"
    worker_source, cache_count = re.subn(
        r"('buddy-(?:shell|runtime)-v[0-9]+)'",
        r"\1-public-docs-v1'",
        worker.read_text(encoding="utf-8"),
    )
    if cache_count != 2:
        raise ValueError(
            "service worker cache naming changed; review privacy cache rotation"
        )
    worker.write_text(worker_source, encoding="utf-8")
    for path in target.rglob("*"):
        if (
            path.is_file()
            and path.suffix in {".html", ".js", ".json", ".txt", ".xml"}
            and ".agents/" in path.read_text(encoding="utf-8")
        ):
            raise ValueError(
                f"unreviewed internal agent path in staged {path.relative_to(target)}"
            )
    print(
        f"Staged {len(approved_assets)} website assets with public documentation projection"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("website"))
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()
    stage(args.source, args.target)


if __name__ == "__main__":
    main()
