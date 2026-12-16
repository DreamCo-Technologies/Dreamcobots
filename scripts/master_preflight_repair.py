#!/usr/bin/env python3
"""DreamCo's safe, evidence-based preflight and bounded repair runner.

--fix performs only deterministic catalog generation and unique Markdown-link
rewrites. It never resets retry counters, invents telemetry, creates empty
training evidence, or declares a model trained. The receipt is SHA-256
integrity evidence; an HMAC is added only when a protected key is configured.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
IGNORED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", "dist", "build"}
SECRET_PATTERNS = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----\s*\r?\n"
        r"(?:[A-Za-z0-9+/]{32,}={0,2}\r?\n)+"
        r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    ),
    re.compile(r"\bsk-[A-Za-z0-9]{24,}\b"),
)
CLAIM_PATTERNS = (
    re.compile(r"\b100%\s+(?:production[- ]ready|autonomous|verified|complete)\b", re.I),
    re.compile(r"\bzero\s+bugs?\b", re.I),
    re.compile(r"\bfully\s+trained\s+all\s+120\b", re.I),
)
INLINE_LINK = re.compile(r"(!?\[[^\]]*\]\()([^\s)]+)([^)]*\))")
REFERENCE_LINK = re.compile(r"(?m)^(\s*\[[^\]]+\]:\s*)(\S+)(.*)$")
EXTERNAL_SCHEMES = {"http", "https", "mailto", "data", "tel", "ftp"}


@dataclass
class Check:
    root_cause_id: str
    name: str
    status: str = "PASS"
    details: list[str] = field(default_factory=list)
    repaired_files: list[str] = field(default_factory=list)


def run(command: list[str], *, cwd: Path = ROOT, timeout: int = 180) -> tuple[int, str]:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                                timeout=timeout, check=False)
        return result.returncode, (result.stdout + "\n" + result.stderr).strip()[-8000:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"{type(exc).__name__}: {exc}"


def tracked_files(root: Path = ROOT) -> list[Path]:
    result = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
    return sorted(
        (root / value.decode("utf-8") for value in result.stdout.split(b"\0")
         if value and not any(part in IGNORED for part in Path(value.decode("utf-8")).parts)),
        key=lambda path: path.as_posix().casefold(),
    )


def changed_files(base: str | None, head: str | None) -> set[str] | None:
    if not base or not head:
        return None
    rc, output = run(["git", "diff", "--name-only", f"{base}...{head}"])
    if rc:
        raise RuntimeError(f"could not compute changed-file range: {output}")
    return {line.strip() for line in output.splitlines() if line.strip()}


def _candidate_paths(root: Path) -> list[Path]:
    return sorted(
        (path for path in root.rglob("*")
         if path.is_file() and not path.is_symlink()
         and not any(part in IGNORED for part in path.parts)),
        key=lambda path: path.as_posix().casefold(),
    )


def _resolve_link_target(target: str, markdown_file: Path, root: Path,
                         candidates: list[Path]) -> Path | None:
    parsed = urlsplit(target)
    if parsed.scheme.lower() in EXTERNAL_SCHEMES or target.startswith("//") or not parsed.path:
        return None
    raw_path = unquote(parsed.path).replace("\\", "/")
    if raw_path.startswith("/"):
        direct = (root / raw_path.lstrip("/")).resolve()
    else:
        direct = (markdown_file.parent / raw_path).resolve()
    if direct == root or root in direct.parents:
        if direct.is_file():
            return direct
        case_matches = [
            path for path in candidates
            if path.relative_to(root).as_posix().casefold() == direct.relative_to(root).as_posix().casefold()
        ]
        if len(case_matches) == 1:
            return case_matches[0]

    basename = Path(raw_path).name.casefold()
    if not basename:
        return None
    same_name = [path for path in candidates if path.name.casefold() == basename]
    if len(same_name) == 1:
        return same_name[0]
    if len(same_name) > 1:
        wanted_parent = [part.casefold() for part in Path(raw_path).parts[:-1] if part not in {".", "..", "/"}]
        scored: list[tuple[float, Path]] = []
        for candidate in same_name:
            actual = [part.casefold() for part in candidate.relative_to(root).parts[:-1]]
            common = 0
            for left, right in zip(reversed(wanted_parent), reversed(actual)):
                if left != right:
                    break
                common += 1
            score = common / max(1, len(wanted_parent))
            scored.append((score, candidate))
        scored.sort(key=lambda item: (-item[0], item[1].as_posix().casefold()))
        if scored and scored[0][0] >= 0.75 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.25):
            return scored[0][1]
        return None

    close = difflib.get_close_matches(basename, [path.name.casefold() for path in candidates],
                                      n=2, cutoff=0.94)
    if len(close) == 1:
        matches = [path for path in candidates if path.name.casefold() == close[0]]
        if len(matches) == 1:
            return matches[0]
    return None


def _replacement_path(target: str, markdown_file: Path, resolved: Path, root: Path) -> str:
    parsed = urlsplit(target)
    if parsed.path.startswith("/"):
        new_path = "/" + resolved.relative_to(root).as_posix()
    else:
        new_path = Path(os.path.relpath(resolved, markdown_file.parent)).as_posix()
    return urlunsplit(("", "", new_path, parsed.query, parsed.fragment))


def rewrite_markdown_links(text: str, markdown_file: Path, root: Path,
                           *, apply: bool = False) -> tuple[str, list[str], list[str]]:
    candidates = _candidate_paths(root)
    repaired: list[str] = []
    unresolved: list[str] = []

    def replace_target(target: str) -> str:
        if target.startswith("<") and target.endswith(">"):
            inner = target[1:-1]
            resolved = _resolve_link_target(inner, markdown_file, root, candidates)
            if resolved is None:
                parsed = urlsplit(inner)
                if parsed.path and parsed.scheme.lower() not in EXTERNAL_SCHEMES:
                    unresolved.append(inner)
                return target
            updated = _replacement_path(inner, markdown_file, resolved, root)
            if updated != inner:
                repaired.append(f"{inner} -> {updated}")
                return f"<{updated}>" if apply else target
            return target
        resolved = _resolve_link_target(target, markdown_file, root, candidates)
        if resolved is None:
            parsed = urlsplit(target)
            if parsed.path and parsed.scheme.lower() not in EXTERNAL_SCHEMES and not target.startswith("//"):
                direct = (root / unquote(parsed.path).lstrip("/")) if parsed.path.startswith("/") else (markdown_file.parent / unquote(parsed.path))
                if not direct.exists():
                    unresolved.append(target)
            return target
        updated = _replacement_path(target, markdown_file, resolved, root)
        if updated != target:
            repaired.append(f"{target} -> {updated}")
            return updated if apply else target
        return target

    updated_text = INLINE_LINK.sub(lambda match: match.group(1) + replace_target(match.group(2)) + match.group(3), text)

    def replace_reference(match: re.Match[str]) -> str:
        return match.group(1) + replace_target(match.group(2)) + match.group(3)

    updated_text = REFERENCE_LINK.sub(replace_reference, updated_text)
    return updated_text, repaired, unresolved


def check_trust(files: list[Path]) -> Check:
    result = Check("RC-1", "Trust, claim, syntax, and code-trust checks")
    parsed_python = 0
    scanned_text = 0
    for path in files:
        if path.suffix.lower() not in {".py", ".md", ".json", ".yaml", ".yml", ".toml", ".sh", ".js", ".ts"}:
            continue
        try:
            source = path.read_text(encoding="utf-8")
            if path.suffix.lower() == ".py":
                ast.parse(source, filename=str(path))
                parsed_python += 1
        except (OSError, UnicodeDecodeError, SyntaxError) as exc:
            result.status = "BLOCKED"
            result.details.append(f"Source syntax/read failure: {path.relative_to(ROOT)} ({type(exc).__name__})")
            continue
        scanned_text += 1
        if "tests" in path.parts:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(source):
                result.status = "BLOCKED"
                result.details.append(f"Potential credential pattern in {path.relative_to(ROOT)}")
                break
        # This exact sentence is a truthful disclaimer, not a positive zero-bug claim.
        claim_source = re.sub(
            r"No software process can guarantee zero bugs",
            "",
            source,
            flags=re.IGNORECASE,
        )
        for pattern in CLAIM_PATTERNS:
            if pattern.search(claim_source):
                result.status = "BLOCKED"
                result.details.append(f"Unverified production claim pattern in {path.relative_to(ROOT)}")
                break
    result.details.append(
        f"Python files parsed: {parsed_python}; text files inspected: {scanned_text}; "
        "secret values are never included in this report."
    )
    return result


def check_training_contract() -> Check:
    result = Check("RC-2", "Training readiness and 120-target identity")
    try:
        fleet = json.loads((ROOT / "config/model-fleet-120-registry.json").read_text(encoding="utf-8"))
        domains = json.loads((ROOT / "config/domain-55-training-registry.json").read_text(encoding="utf-8"))
        catalog = json.loads((ROOT / "config/generated/canonical-120-division-catalog.json").read_text(encoding="utf-8"))
        recipes = json.loads((ROOT / "config/generated/training-recipes-120.json").read_text(encoding="utf-8"))
        masterbots, fleet_domains, domain_rows = (
            fleet.get("masterbot_models", []), fleet.get("domain_models", []), domains.get("domains", [])
        )
        if len(masterbots) != 65 or len(fleet_domains) != 55 or len(domain_rows) != 55:
            raise ValueError("registries must contain exactly 65 MasterBots and 55 separate domain models")
        model_ids = [row.get("model_id") for row in masterbots + fleet_domains]
        if len(set(model_ids)) != 120 or any(not isinstance(value, str) or not value for value in model_ids):
            raise ValueError("all 120 model IDs must be unique and non-empty")
        if len(catalog.get("divisions", [])) != 120 or catalog.get("canonical_division_count") != 120:
            raise ValueError("canonical division catalog must contain exactly 120 identities")
        recipe_rows = (recipes.get("recipes") or recipes.get("index", {}).get("recipes") or [])
        if len(recipe_rows) != 120:
            raise ValueError("generated training recipe bundle must contain exactly 120 recipes")
        if not (ROOT / "buddy/training/training_gate.py").is_file():
            raise ValueError("five-prerequisite training gate module is missing")
        if any(row.get("model_status") != "SPECIFIED_NOT_TRAINED" for row in masterbots + fleet_domains):
            raise ValueError("model registries must not claim unverified training completion")
        result.details.append("Verified 65 MasterBots + 55 independent domain models, 120 catalog identities, 120 recipes, and the training gate.")
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result.status = "BLOCKED"
        result.details.append(str(exc))
    return result


def check_command_center() -> Check:
    result = Check("RC-3", "Command Center data contracts and generated snapshots")
    for relative in ("tools/generate_command_center_data.py", "tools/build_command_center_data_observability.py"):
        path = ROOT / relative
        if not path.is_file():
            result.status = "BLOCKED"
            result.details.append(f"Required generator missing: {relative}")
            continue
        if "--check" in path.read_text(encoding="utf-8", errors="ignore"):
            rc, output = run([sys.executable, relative, "--check"])
            if rc:
                result.status = "BLOCKED"
                result.details.append(f"{relative} --check failed: {output[-1200:]}")
            else:
                result.details.append(f"{relative} --check passed.")
    return result


def check_docs_and_links(files: list[Path], *, apply: bool) -> Check:
    result = Check("RC-4", "Documentation catalog, manifests, and safe Markdown links")
    markdown = [path for path in files if path.suffix.lower() == ".md"]
    for path in markdown:
        try:
            original = path.read_text(encoding="utf-8")
            updated, repairs, unresolved = rewrite_markdown_links(original, path, ROOT, apply=apply)
            if repairs:
                if apply:
                    temporary = path.with_suffix(path.suffix + ".tmp")
                    temporary.write_text(updated, encoding="utf-8")
                    os.replace(temporary, path)
                    result.repaired_files.append(path.relative_to(ROOT).as_posix())
                    result.details.append(f"Rewrote {len(repairs)} unique, unambiguous link(s) in {path.relative_to(ROOT)}.")
                else:
                    result.status = "BLOCKED"
                    result.details.append(f"Safe link rewrites available in {path.relative_to(ROOT)}: {repairs[:5]}")
            if unresolved:
                result.status = "BLOCKED"
                result.details.append(f"Unresolved or ambiguous links in {path.relative_to(ROOT)}: {unresolved[:5]}")
        except (OSError, UnicodeDecodeError) as exc:
            result.status = "BLOCKED"
            result.details.append(f"Could not inspect {path.relative_to(ROOT)}: {type(exc).__name__}")
    catalog = ROOT / "tools/build_documentation_catalog.py"
    if catalog.is_file() and "--check" in catalog.read_text(encoding="utf-8", errors="ignore") and not apply:
        rc, output = run([sys.executable, str(catalog), "--check"])
        if rc:
            result.status = "BLOCKED"
            result.details.append(f"Documentation catalog is stale: {output[-1200:]}")
    if not result.details:
        result.details.append(f"Inspected {len(markdown)} Markdown files; no broken or ambiguous local links found.")
    return result


def check_workflows() -> Check:
    result = Check("RC-5", "Workflow startup, trigger, and bounded-retry hygiene")
    workflows = sorted((ROOT / ".github/workflows").glob("*.yml")) + sorted((ROOT / ".github/workflows").glob("*.yaml"))
    if not workflows:
        return Check("RC-5", "Workflow startup, trigger, and bounded-retry hygiene", "BLOCKED",
                     ["No GitHub Actions workflow files found."])
    for path in workflows:
        text = path.read_text(encoding="utf-8", errors="ignore")
        missing = [label for label, pattern in (
            ("name", r"(?m)^name\s*:"),
            ("on trigger", r'(?m)^(?:"on"|on)\s*:'),
            ("jobs", r"(?m)^jobs\s*:"),
        ) if not re.search(pattern, text)]
        if missing:
            result.status = "BLOCKED"
            result.details.append(f"{path.name} missing {', '.join(missing)}.")
    retry = ROOT / ".github/workflows/buddy-bounded-transient-actions-retry.yml"
    if retry.is_file():
        text = retry.read_text(encoding="utf-8")
        required = ("workflow_run:", "types: [completed]", "workflow_dispatch:", "run_attempt", "actions: write")
        for marker in required:
            if marker not in text:
                result.status = "BLOCKED"
                result.details.append(f"Bounded retry workflow missing required control: {marker}")
    result.details.append(f"Workflow files inspected: {len(workflows)}.")
    return result


def apply_safe_generators() -> list[str]:
    commands = [
        [sys.executable, "tools/build_canonical_120_division_catalog.py"],
        [sys.executable, "tools/generate_120_target_training_recipes.py", "--write"],
        [sys.executable, "tools/generate_command_center_data.py"],
        [sys.executable, "tools/build_command_center_data_observability.py"],
        [sys.executable, "tools/build_documentation_catalog.py"],
    ]
    executed = []
    for command in commands:
        if not (ROOT / command[1]).is_file():
            continue
        rc, output = run(command)
        if rc:
            raise RuntimeError(f"safe generator failed ({command[1]}): {output[-1200:]}")
        executed.append(command[1])
    return executed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fix", action="store_true", help="regenerate known deterministic catalogs and rewrite only unique local Markdown links")
    parser.add_argument("--check", action="store_true", help="audit without modifying files (the default)")
    parser.add_argument("--changed-only", action="store_true", help="limit source and Markdown scans to the supplied Git diff")
    parser.add_argument("--base", help="base commit for --changed-only")
    parser.add_argument("--head", help="head commit for --changed-only")
    parser.add_argument("--receipt", type=Path, default=ROOT / "artifacts/telemetry/preflight_repair_receipt.json")
    args = parser.parse_args(argv)
    if args.fix and args.check:
        parser.error("--fix and --check are mutually exclusive")

    generated = []
    if args.fix:
        try:
            generated = apply_safe_generators()
        except Exception as exc:
            print(f"Safe generator repair blocked: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    paths = tracked_files()
    changed = changed_files(args.base, args.head) if args.changed_only else None
    if changed is not None:
        selected = [path for path in paths if path.relative_to(ROOT).as_posix() in changed]
        # The model/curriculum registries and workflow contracts are global invariants.
        selected.extend(path for path in paths if path.relative_to(ROOT).as_posix().startswith(("config/model-fleet", "config/domain-55", ".github/workflows/")))
        paths = sorted(set(selected), key=lambda path: path.as_posix().casefold())

    checks = [
        check_trust(paths),
        check_training_contract(),
        check_command_center(),
        check_docs_and_links(paths, apply=args.fix),
        check_workflows(),
    ]
    if generated:
        checks[3].status = "FIXED" if checks[3].status == "PASS" else checks[3].status
        checks[3].details.insert(0, "Ran deterministic generators: " + ", ".join(generated))
    blocked = [item for item in checks if item.status == "BLOCKED"]
    report: dict[str, Any] = {
        "schema": "dreamco.master_preflight_repair_receipt.v1",
        "repository": "DreamCo-Technologies/Dreamcobots",
        "commit_sha": (run(["git", "rev-parse", "HEAD"])[1] or "UNVERIFIED_SHA").splitlines()[0],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "fix" if args.fix else "check",
        "overall_status": "BLOCKED" if blocked else "PREFLIGHT_PASSED_NOT_PRODUCTION_CERTIFIED",
        "summary": {
            "checks": len(checks),
            "passed": sum(item.status == "PASS" for item in checks),
            "fixed": sum(item.status == "FIXED" for item in checks),
            "blocked": len(blocked),
        },
        "results": [asdict(item) for item in checks],
        "safety": {
            "retry_state_reset": False,
            "training_started": False,
            "model_statuses_changed": False,
            "telemetry_fabricated": False,
            "ambiguous_links_rewritten": False,
        },
    }
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    report["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    signing_key = os.environ.get("BUDDY_PREFLIGHT_HMAC_KEY", "").encode("utf-8")
    if len(signing_key) >= 32:
        report["receipt_hmac_sha256"] = hmac.new(signing_key, canonical, hashlib.sha256).hexdigest()
        report["receipt_signature_status"] = "HMAC_SIGNED"
    else:
        report["receipt_signature_status"] = "SHA256_INTEGRITY_ONLY_NO_SIGNING_KEY"
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.receipt.with_suffix(args.receipt.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, args.receipt)
    for item in checks:
        print(f"[{item.status}] {item.root_cause_id}: {item.name}")
        for detail in item.details:
            print("  - " + detail)
    print(f"Receipt: {args.receipt.resolve().relative_to(ROOT.resolve())}")
    print(f"Overall: {report['overall_status']}")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
