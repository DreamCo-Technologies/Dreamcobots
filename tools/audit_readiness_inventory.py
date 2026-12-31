"""Read-only audit for production-readiness plan tasks 1.8 and 1.9.

Reports workflow trigger overlap (task 1.8) and Python dependency pins,
duplicates, and conflicts (task 1.9). It changes no files and installs nothing.

    python3 tools/audit_readiness_inventory.py            # Markdown report
    python3 tools/audit_readiness_inventory.py --json     # machine-readable
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQ_RE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*([^;]*?)\s*(?:;(.*))?$"
)
SPEC_RE = re.compile(r"^(===|==|~=|!=|>=|<=|>|<)\s*([A-Za-z0-9.*+!_-]+)$")
PIP_REQ_RE = re.compile(r"(?<![\w-])-r\s+[\"']?([A-Za-z0-9_][\w./-]*\.txt)")
INF = (float("inf"),)
PIN_KINDS = ("exact", "bounded", "minimum-only", "unpinned")


def manifests(root: Path) -> list[Path]:
    return sorted(root.glob("requirements*.txt")) + sorted(
        (root / "requirements").glob("*.txt")
    )


def workflow_files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in (root / ".github" / "workflows").glob("*")
        if p.suffix in (".yml", ".yaml")
    )


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def version(text: str) -> tuple:
    """Numeric release tuple without trailing zeros; local labels are dropped."""
    release = re.match(r"[\d.]*", text).group(0)
    nums = [int(n) for n in re.findall(r"\d+", release)]
    while nums and nums[-1] == 0:
        nums.pop()
    return tuple(nums)


def pin_kind(pairs) -> str:
    ops = {op for op, _ in pairs}
    if ops & {"==", "==="} and not any("*" in v for _, v in pairs):
        return "exact"
    if ops & {"<", "<=", "~="} or any(op == "==" and "*" in v for op, v in pairs):
        return "bounded"
    if ops & {">", ">="}:
        return "minimum-only"
    return "unpinned"


def parse_manifest(path: Path, root: Path) -> dict:
    out = {
        "path": path.relative_to(root).as_posix(),
        "requirements": [],
        "includes": [],
        "options": [],
        "unparsed": [],
    }
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = re.sub(r"(^|\s)#.*$", "", raw).strip()
        if not line:
            continue
        inc = re.match(r"^(?:-r|--requirement)[ =]+(\S+)$", line)
        if inc:
            target = (path.parent / inc.group(1)).resolve()
            out["includes"].append(target.relative_to(root.resolve()).as_posix())
            continue
        if line.startswith("-"):
            out["options"].append(line)
            continue
        m = REQ_RE.match(line)
        specs = [
            SPEC_RE.match(s.strip())
            for s in (m.group(3) if m else "").split(",")
            if s.strip()
        ]
        if not m or not all(specs):
            out["unparsed"].append(line)
            continue
        pairs = [(p.group(1), p.group(2)) for p in specs]
        out["requirements"].append(
            {
                "name": normalize(m.group(1)),
                "spec": ",".join(o + v for o, v in pairs),
                "specs": pairs,
                "marker": (m.group(4) or "").strip(),
                "pin": pin_kind(pairs),
            }
        )
    return out


def _next_prefix(prefix: list[int]) -> tuple:
    return version(".".join(map(str, prefix[:-1] + [prefix[-1] + 1])))


def interval(specs) -> tuple:
    """Return ((low, low_inclusive), (high, high_inclusive), excluded)."""
    low, high, excluded = ((), True), (INF, True), set()

    def raise_low(v, inc):
        nonlocal low
        if v > low[0] or (v == low[0] and not inc):
            low = (v, inc)

    def lower_high(v, inc):
        nonlocal high
        if v < high[0] or (v == high[0] and not inc):
            high = (v, inc)

    for op, v in specs:
        if v.endswith(".*"):
            prefix = [int(n) for n in re.findall(r"\d+", v)]
            if op == "==" and prefix:
                raise_low(version(v[:-2]), True)
                lower_high(_next_prefix(prefix), False)
            continue
        t = version(v)
        if op in ("==", "==="):
            raise_low(t, True)
            lower_high(t, True)
        elif op == "!=":
            excluded.add(t)
        elif op in (">=", ">"):
            raise_low(t, op == ">=")
        elif op in ("<=", "<"):
            lower_high(t, op == "<=")
        elif op == "~=":
            parts = [
                int(n) for n in re.findall(r"\d+", re.match(r"[\d.]*", v).group(0))
            ]
            raise_low(t, True)
            if len(parts) >= 2:
                lower_high(_next_prefix(parts[:-1]), False)
    return low, high, excluded


def compatible(a, b) -> bool:
    """True when at least one version can satisfy both specifier lists."""
    (lo, lo_inc), (hi, hi_inc), excluded = interval(list(a) + list(b))
    if lo < hi:
        return True
    return lo == hi and lo_inc and hi_inc and lo not in excluded


def audit_dependencies(root: Path = ROOT) -> dict:
    parsed = {m["path"]: m for m in (parse_manifest(p, root) for p in manifests(root))}

    def expand(group):
        seen, todo = set(), list(group)
        while todo:
            path = todo.pop()
            if path in parsed and path not in seen:
                seen.add(path)
                todo += parsed[path]["includes"]
        return sorted(seen)

    users, together, missing = defaultdict(set), defaultdict(set), defaultdict(set)
    for wf in workflow_files(root):
        text = wf.read_text(encoding="utf-8", errors="replace")
        for path in parsed:
            if re.search(r"(?<![\w/.-])" + re.escape(path), text):
                users[path].add(wf.name)
        for line in text.splitlines():
            refs = PIP_REQ_RE.findall(line)
            for pair in combinations(expand(refs), 2):
                together[pair].add(wf.name)
            for ref in refs:
                if (
                    "pip" in line
                    and not (root / ref).is_file()
                    and not re.search(r"-[fe]\s+[\"']?" + re.escape(ref), line)
                ):
                    missing[ref].add(wf.name)

    rows, by_name = [], defaultdict(list)
    for path, m in parsed.items():
        pins = Counter(r["pin"] for r in m["requirements"])
        names = Counter(r["name"] for r in m["requirements"])
        rows.append(
            {
                "path": path,
                "count": len(m["requirements"]),
                **{k: pins.get(k, 0) for k in PIN_KINDS},
                "includes": m["includes"],
                "options": m["options"],
                "unparsed": m["unparsed"],
                "repeated": sorted(n for n, c in names.items() if c > 1),
                "loose": [
                    r["name"] + r["spec"]
                    for r in m["requirements"]
                    if r["pin"] in ("minimum-only", "unpinned")
                ],
                "workflows": len(users[path]),
            }
        )
        for r in m["requirements"]:
            by_name[r["name"]].append((path, r))

    shared, conflicts = [], []
    for name in sorted(by_name):
        entries = by_name[name]
        paths = {p for p, _ in entries}
        if len(paths) > 1:
            shared.append(
                {
                    "name": name,
                    "manifests": len(paths),
                    "specs": sorted({r["spec"] or "(any)" for _, r in entries}),
                }
            )
        for (pa, a), (pb, b) in combinations(entries, 2):
            if a["marker"] and b["marker"] and a["marker"] != b["marker"]:
                continue
            if not compatible(a["specs"], b["specs"]):
                conflicts.append(
                    {
                        "name": name,
                        "a": pa,
                        "a_spec": a["spec"],
                        "b": pb,
                        "b_spec": b["spec"],
                        "installed_together_by": sorted(
                            together.get(tuple(sorted((pa, pb))), [])
                        ),
                    }
                )
    totals = {k: sum(r[k] for r in rows) for k in ("count", *PIN_KINDS)}
    return {
        "manifests": rows,
        "totals": totals,
        "packages": len(by_name),
        "shared": shared,
        "conflicts": conflicts,
        "missing_manifests": {k: sorted(v) for k, v in sorted(missing.items())},
    }


def audit_workflows(root: Path = ROOT) -> dict:
    triggers, crons, upstream = Counter(), defaultdict(list), Counter()
    unreadable, no_concurrency, every_pr, writes = [], [], [], []
    files = workflow_files(root)
    for wf in files:
        try:
            doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            doc = None
        if not isinstance(doc, dict):
            unreadable.append(wf.name)
            continue
        on = (
            doc.get("on", doc.get(True)) or {}
        )  # YAML 1.1 reads a bare `on` key as True
        if isinstance(on, str):
            on = {on: None}
        elif isinstance(on, list):
            on = {k: None for k in on}
        triggers.update(str(k) for k in on)
        jobs = doc.get("jobs") or {}
        if "concurrency" not in doc and not any(
            isinstance(j, dict) and "concurrency" in j for j in jobs.values()
        ):
            no_concurrency.append(wf.name)
        if "pull_request" in on:
            pr = on["pull_request"] or {}
            if not (isinstance(pr, dict) and ("paths" in pr or "paths-ignore" in pr)):
                every_pr.append(wf.name)
        for s in on.get("schedule") or []:
            if isinstance(s, dict) and s.get("cron"):
                crons[str(s["cron"])].append(wf.name)
        run = on.get("workflow_run")
        if isinstance(run, dict):
            upstream.update(str(w) for w in run.get("workflows") or [])
        perms = doc.get("permissions")
        if perms == "write-all" or (
            isinstance(perms, dict) and "write" in perms.values()
        ):
            writes.append(wf.name)
    return {
        "total": len(files),
        "triggers": dict(sorted(triggers.items(), key=lambda x: (-x[1], x[0]))),
        "unreadable": unreadable,
        "without_concurrency": no_concurrency,
        "pull_request_without_path_filter": every_pr,
        "shared_schedules": {c: w for c, w in sorted(crons.items()) if len(w) > 1},
        "most_watched_upstream": [
            [n, c] for n, c in sorted(upstream.items(), key=lambda x: (-x[1], x[0]))[:8]
        ],
        "top_level_write_permissions": writes,
    }


def _codes(items) -> str:
    return ", ".join(f"`{x}`" for x in items)


def render(deps: dict, wfs: dict) -> str:
    t = deps["totals"]
    out = [
        "### Python dependency manifests",
        "",
        (
            f"{len(deps['manifests'])} manifests declare {t['count']} requirements for {deps['packages']} packages: "
            f"{t['exact']} exact pins, {t['bounded']} bounded ranges, {t['minimum-only']} minimum-only, {t['unpinned']} unpinned."
        ),
        "",
        "| Manifest | Reqs | Exact | Bounded | Min only | Unpinned | Workflows naming it |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in deps["manifests"]:
        out.append(
            f"| `{r['path']}` | {r['count']} | {r['exact']} | {r['bounded']} | {r['minimum-only']} | {r['unpinned']} | {r['workflows']} |"
        )
    notes = [
        f"- `{r['path']}` {label}: {_codes(r[key])}"
        for r in deps["manifests"]
        for key, label in (
            ("includes", "includes"),
            ("options", "pip option"),
            ("repeated", "lists twice"),
            ("loose", "has no upper bound for"),
            ("unparsed", "has lines not parsed"),
        )
        if r[key]
    ]
    if notes:
        out += ["", *notes]

    out += ["", "### Incompatible version ranges", ""]
    grouped = defaultdict(list)
    for c in deps["conflicts"]:
        grouped[(c["name"], c["b"], c["b_spec"])].append(c)
    if grouped:
        out += [
            "| Package | One side | Incompatible with | Installed together in one command by |",
            "|---|---|---|---|",
        ]
        for (name, b, spec), rows in grouped.items():
            others = ", ".join(f"`{c['a']}` (`{c['a_spec']}`)" for c in rows)
            both = sorted({w for c in rows for w in c["installed_together_by"]})
            out.append(
                f"| {name} | `{b}` (`{spec}`) | {others} | {_codes(both) or 'none found'} |"
            )
    else:
        out.append("None found.")

    out += ["", "### Unguarded installs of manifests that do not exist", ""]
    out += [f"- `{k}`: {_codes(v)}" for k, v in deps["missing_manifests"].items()] or [
        "None found."
    ]

    out += [
        "",
        f"### Packages declared in more than one manifest ({len(deps['shared'])})",
        "",
        "| Package | Manifests | Declared ranges |",
        "|---|---|---|",
    ]
    for s in sorted(deps["shared"], key=lambda s: (-s["manifests"], s["name"])):
        out.append(f"| {s['name']} | {s['manifests']} | {_codes(s['specs'])} |")

    out += [
        "",
        "### Workflow triggers",
        "",
        f"{wfs['total']} workflow files.",
        "",
        "| Trigger | Workflows |",
        "|---|---|",
    ]
    out += [f"| `{k}` | {v} |" for k, v in wfs["triggers"].items()]
    out += [
        "",
        f"- No `concurrency` setting: {len(wfs['without_concurrency'])}",
        f"- Run on pull requests with no path filter: {len(wfs['pull_request_without_path_filter'])}",
        f"- Top-level write permission: {len(wfs['top_level_write_permissions'])}",
        f"- Unreadable workflow files: {len(wfs['unreadable'])}",
        f"- Schedules shared by several workflows: {len(wfs['shared_schedules'])}",
    ]
    for c, w in sorted(
        wfs["shared_schedules"].items(), key=lambda x: (-len(x[1]), x[0])
    )[:5]:
        out.append(f"  - `{c}`: {len(w)} workflows")
    if wfs["most_watched_upstream"]:
        out.append("- Upstream workflows that start the most `workflow_run` followers:")
        out += [f"  - {n}: {c}" for n, c in wfs["most_watched_upstream"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    deps, wfs = audit_dependencies(args.root), audit_workflows(args.root)
    if args.json:
        print(json.dumps({"dependencies": deps, "workflows": wfs}, indent=2))
    else:
        print(render(deps, wfs), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
