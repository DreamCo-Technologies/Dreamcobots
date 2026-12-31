"""Render local benchmark evidence into standalone HTML (no external scripts)."""

from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

SCHEMA = "dreamco.offline_repo_benchmark.v1"


def esc(value):
    return html.escape(str(value), quote=True)


def number(value, suffix=""):
    return (
        f"{value:.2f}{suffix}"
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        else "not measured"
    )


def sparkline(points):
    if not points:
        return "no comparable history"
    lo, hi = min(points), max(points)
    spans = [
        (8 + 204 * i / max(1, len(points) - 1), 42 - 32 * (value - lo) / (hi - lo or 1))
        for i, value in enumerate(points)
    ]
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in spans)
    return f'<svg viewBox="0 0 220 50" width="220" role="img" aria-label="Comparable median latency history"><polyline fill="none" stroke="#0a8799" stroke-width="2" points="{coords}"/></svg>'


def load_reports(directory):
    reports = []
    for path in sorted(directory.glob("run-*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("schema") != SCHEMA or not isinstance(report.get("repos"), list):
            raise ValueError("unsupported report schema")
        reports.append(report)
    return sorted(reports, key=lambda row: row["timestamp"])


def render(reports):
    head = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Buddy local repository benchmark</title><style>
body{font-family:system-ui;margin:1rem;line-height:1.5;background:#f4f8ff;color:#172139}
table{width:100%;border-collapse:collapse;background:white;margin-bottom:1.5rem}
td,th{text-align:left;padding:.6rem;border-bottom:1px solid #ccd0da}
.badge{font-weight:bold}.wrap{overflow:auto}.note{border-left:4px solid #b86b16;padding:.6rem}
</style><h1>Buddy local repository readiness and performance</h1>"""
    if not reports:
        return (
            head
            + "<p>No reports available. Run the offline benchmark harness first.</p></html>"
        )
    latest = reports[-1]
    checks, workloads = [], []
    for repo in latest["repos"]:
        for check in repo["checks"]:
            checks.append(
                "<tr>"
                + "".join(
                    f"<td>{esc(x)}</td>"
                    for x in (
                        repo["name"],
                        check["phase"],
                        check["step"],
                        check["status"],
                        number(check.get("wall_ms"), " ms"),
                    )
                )
                + "</tr>"
            )
        if not repo["checks"]:
            checks.append(
                f'<tr><td>{esc(repo["name"])}</td><td colspan="4">{esc(repo["status"])}</td></tr>'
            )
        for work in repo["workloads"]:
            points = [
                candidate["wall_median_ms"]
                for run in reports
                if run["environment"] == latest["environment"]
                for row in run["repos"]
                if row["name"] == repo["name"]
                for candidate in row["workloads"]
                if candidate["name"] == work["name"]
                and candidate["status"] == "PASS"
                and candidate.get("workload_identity") == work.get("workload_identity")
                and isinstance(candidate.get("wall_median_ms"), (int, float))
                and math.isfinite(candidate["wall_median_ms"])
            ]
            rss = work.get("peak_rss_bytes")
            values = (
                repo["name"],
                work["name"],
                work["status"],
                number(work.get("wall_median_ms"), " ms"),
                number(work.get("wall_p95_ms"), " ms"),
                number(work.get("cpu_median_ms"), " ms"),
                number(
                    rss / 1048576 if isinstance(rss, (int, float)) else None, " MiB"
                ),
                work.get("comparison", "not compared"),
                number(work.get("delta_pct"), "%"),
            )
            workloads.append(
                "<tr>"
                + "".join(f"<td>{esc(x)}</td>" for x in values)
                + f"<td>{sparkline(points)}</td></tr>"
            )
    env = latest["environment"]
    header = f'<p class="badge">{esc(latest["status"])} · {esc(latest["timestamp"])} · {esc(env.get("network_guard", "unknown"))}</p>'
    note = '<p class="note">Scoped local checks, not production certification. Comparisons require matching environment and workload evidence. Missing measurements are not zero.</p>'
    return (
        head
        + header
        + note
        + '<h2>Readiness checks</h2><div class="wrap"><table><tr><th>Target</th><th>Phase</th><th>Check</th><th>Status</th><th>Elapsed</th></tr>'
        + "".join(checks)
        + '</table></div><h2>Workloads and baseline</h2><div class="wrap"><table><tr><th>Target</th><th>Workload</th><th>Status</th><th>Median</th><th>p95</th><th>CPU</th><th>RSS</th><th>Comparison</th><th>Delta</th><th>History</th></tr>'
        + "".join(workloads)
        + "</table></div></html>"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reports-dir", type=Path, default=Path(__file__).with_name("reports")
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).with_name("reports") / "dashboard.html",
    )
    args = parser.parse_args()
    try:
        result = render(load_reports(args.reports_dir))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(result, encoding="utf-8")
        print(f"Dashboard generated: {args.out}")
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
