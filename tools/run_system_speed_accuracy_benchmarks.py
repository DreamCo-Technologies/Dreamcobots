from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "config" / "system-speed-accuracy-benchmarks.json"
OUT = ROOT / "config" / "generated" / "system-speed-accuracy-benchmarks.json"
REPORT = ROOT / "reports" / "SYSTEM_SPEED_ACCURACY_BENCHMARKS.md"


def summarize_failures(stdout: str, stderr: str, *, limit: int = 40) -> list[str]:
    """Return bounded test identifiers only; never copy arbitrary failure output into artifacts."""
    import re

    patterns = (
        re.compile(r"^\s*not ok\s+\d+\s+-\s+(.+?)\s*$"),
        re.compile(r"^\s*(?:FAIL|ERROR):\s+(.+?)\s*$"),
        re.compile(r"^\s*FAILED\s+([^ ]+)(?:\s+-.*)?$"),
    )
    found: list[str] = []
    for line in f"{stdout}\n{stderr}".splitlines():
        for pattern in patterns:
            match = pattern.match(line)
            if match:
                identifier = match.group(1).strip()
                credential_patterns = (
                    r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{8,}\b",
                    r"\bgh[pousr]_[A-Za-z0-9]{8,}\b",
                    r"\bAIza[0-9A-Za-z_-]{20,}\b",
                    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
                    r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b",
                    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
                    r"(?i)\b(?:api[_-]?key|password|token|secret)\s*[:=]\s*[^,\s]+",
                )
                for credential_pattern in credential_patterns:
                    identifier = re.sub(
                        credential_pattern, "[REDACTED_CREDENTIAL]", identifier
                    )
                if identifier and identifier not in found:
                    found.append(identifier[:240])
                break
        if len(found) >= limit:
            break
    return found


def summarize_failure_diagnostics(
    stdout: str, stderr: str, *, limit: int = 40
) -> list[str]:
    """Persist allowlisted failure metadata outside multiline payload blocks only."""
    import re

    patterns = (
        (
            "failureType",
            re.compile(r"^\s*failureType:\s*([A-Za-z0-9_]+)", re.IGNORECASE),
        ),
        ("code", re.compile(r"^\s*code:\s*([A-Za-z0-9_]+)", re.IGNORECASE)),
        ("location", re.compile(r"^\s*location:\s*([A-Za-z0-9_./:-]+)", re.IGNORECASE)),
        (
            "exception",
            re.compile(
                r"^\s*(AssertionError|TypeError|SyntaxError|ReferenceError|RangeError)\b"
            ),
        ),
    )
    credential_patterns = (
        r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{8,}\b",
        r"\bgh[pousr]_[A-Za-z0-9]{8,}\b",
        r"\bgithub_pat_[A-Za-z0-9_]{12,}\b",
        r"\bAIza[0-9A-Za-z_-]{20,}\b",
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
        r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b",
        r"(?i)\b(?:api[_-]?key|password|token|secret)\s*[:=]\s*[^,\s]+",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    )
    found: list[str] = []
    payload_indent: int | None = None
    payload_start = re.compile(
        r"^\s*(?:actual|expected|error|stack|stdout|stderr|response|diff):\s*[|>][+-]?\s*$",
        re.IGNORECASE,
    )
    for line in f"{stdout}\n{stderr}".splitlines():
        indent = len(line) - len(line.lstrip())
        if payload_indent is not None:
            if not line.strip() or indent > payload_indent:
                continue
            payload_indent = None
        if payload_start.match(line):
            payload_indent = indent
            continue
        for label, pattern in patterns:
            match = pattern.match(line)
            if not match:
                continue
            value = match.group(1).strip()
            for credential_pattern in credential_patterns:
                value = re.sub(credential_pattern, "[REDACTED_CREDENTIAL]", value)
            if not value or len(value) > 240:
                continue
            item = f"{label}: {value}"
            if item not in found:
                found.append(item)
            break
        if len(found) >= limit:
            break
    return found


def artifact_diagnostics(result: dict) -> dict:
    """Persist only allowlisted, redacted failure identifiers—not command output."""
    return {
        "failure_summary": list(result.get("failure_summary") or [])[:40],
        "failure_diagnostics": list(result.get("failure_diagnostics") or [])[:40],
    }


def run(command: list[str], timeout: int) -> dict:
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            command,
            check=False,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        elapsed = time.perf_counter() - started
        return {
            "command": command,
            "exit_code": proc.returncode,
            "duration_seconds": round(elapsed, 3),
            "stdout_tail": proc.stdout[-3000:],
            "stderr_tail": proc.stderr[-3000:],
            "failure_summary": summarize_failures(proc.stdout, proc.stderr),
            "failure_diagnostics": summarize_failure_diagnostics(
                proc.stdout, proc.stderr
            ),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        elapsed = time.perf_counter() - started
        return {
            "command": command,
            "exit_code": None,
            "duration_seconds": round(elapsed, 3),
            "stdout_tail": (
                (exc.stdout or "")[-3000:] if isinstance(exc.stdout, str) else ""
            ),
            "stderr_tail": (
                (exc.stderr or "")[-3000:] if isinstance(exc.stderr, str) else ""
            ),
            "failure_summary": summarize_failures(
                exc.stdout if isinstance(exc.stdout, str) else "",
                exc.stderr if isinstance(exc.stderr, str) else "",
            ),
            "failure_diagnostics": summarize_failure_diagnostics(
                exc.stdout if isinstance(exc.stdout, str) else "",
                exc.stderr if isinstance(exc.stderr, str) else "",
            ),
            "timed_out": True,
        }


def main() -> int:
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    speed_rows = []
    accuracy_rows = []
    blockers = []

    for bench in cfg["speed_benchmarks"]:
        budget = int(bench["hard_budget_seconds"])
        result = run(list(bench["command"]), budget + 30)
        passed = (
            result["exit_code"] == 0
            and not result["timed_out"]
            and result["duration_seconds"] <= budget
        )
        row = {
            "id": bench["id"],
            "budget_seconds": budget,
            "duration_seconds": result["duration_seconds"],
            "exit_code": result["exit_code"],
            "timed_out": result["timed_out"],
            "passed": passed,
            **artifact_diagnostics(result),
        }
        speed_rows.append(row)
        if not passed:
            blockers.append(f"speed:{bench['id']}")

    for bench in cfg["accuracy_benchmarks"]:
        result = run(list(bench["command"]), 1800)
        score = 1.0 if result["exit_code"] == 0 and not result["timed_out"] else 0.0
        minimum = float(bench["minimum"])
        passed = score >= minimum
        row = {
            "id": bench["id"],
            "metric": bench["metric"],
            "minimum": minimum,
            "score": score,
            "duration_seconds": result["duration_seconds"],
            "exit_code": result["exit_code"],
            "passed": passed,
            **artifact_diagnostics(result),
        }
        accuracy_rows.append(row)
        if not passed:
            blockers.append(f"accuracy:{bench['id']}")

    payload = {
        "schema": "dreamco.system_speed_accuracy_benchmarks.generated.v1",
        "speed": speed_rows,
        "accuracy": accuracy_rows,
        "speed_passed": sum(1 for r in speed_rows if r["passed"]),
        "speed_total": len(speed_rows),
        "accuracy_passed": sum(1 for r in accuracy_rows if r["passed"]),
        "accuracy_total": len(accuracy_rows),
        "release_blockers": blockers,
        "ok": not blockers,
        "truth_boundary": cfg["truth_rule"],
        "correctness_gate_semantics": (
            "Binary pass/fail of deterministic repository commands; "
            "not a model or task accuracy measurement."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# System Speed & Correctness Gate Benchmarks",
        "",
        f"- Speed passed: **{payload['speed_passed']}/{payload['speed_total']}**",
        f"- Correctness gates passed: **{payload['accuracy_passed']}/{payload['accuracy_total']}**",
        f"- Release blockers: **{len(blockers)}**",
        "",
        "## Speed",
        "",
        "| Check | Seconds | Budget | Result |",
        "| --- | ---: | ---: | --- |",
    ]
    for row in speed_rows:
        lines.append(
            f"| {row['id']} | {row['duration_seconds']} | {row['budget_seconds']} | "
            f"{'PASS' if row['passed'] else 'FAIL'} |"
        )
    lines += [
        "",
        "## Correctness gates",
        "",
        "| Gate | Metric | Minimum | Result | Duration (s) |",
        "| --- | --- | ---: | --- | ---: |",
    ]
    for row in accuracy_rows:
        lines.append(
            f"| {row['id']} | {row['metric']} | {row['minimum']:.3f} | "
            f"{'PASS' if row['passed'] else 'FAIL'} | {row['duration_seconds']} |"
        )
    lines += [
        "",
        (
            "**Interpretation:** These are deterministic repository-command pass/fail gates, "
            "not model accuracy measurements."
        ),
        "",
        f"**Boundary:** {cfg['truth_rule']}",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": not blockers,
                "speed": f"{payload['speed_passed']}/{payload['speed_total']}",
                "accuracy": f"{payload['accuracy_passed']}/{payload['accuracy_total']}",
                "blockers": blockers,
            },
            indent=2,
        )
    )
    return 0 if not blockers else 1


if __name__ == "__main__":
    raise SystemExit(main())
