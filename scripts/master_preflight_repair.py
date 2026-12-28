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
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
IGNORED = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "dist",
    "build",
}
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
    re.compile(
        r"\b100%\s+(?:production[- ]ready|autonomous|verified|complete)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bzero\s+bugs?\b", re.IGNORECASE),
    re.compile(r"\bfully\s+trained\s+all\s+120\b", re.IGNORECASE),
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
    required_for_admission: bool = True
    evidence: dict[str, Any] = field(default_factory=dict)


def run(command: list[str], *, cwd: Path = ROOT, timeout: int = 180) -> tuple[int, str]:
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.returncode, (result.stdout + "\n" + result.stderr).strip()[-8000:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"{type(exc).__name__}: {exc}"


def tracked_files(root: Path = ROOT) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True
    )
    return sorted(
        (
            root / value.decode("utf-8")
            for value in result.stdout.split(b"\0")
            if value
            and not any(part in IGNORED for part in Path(value.decode("utf-8")).parts)
        ),
        key=lambda path: path.as_posix().casefold(),
    )


def git_bytes(*args: str, root: Path | None = None) -> bytes:
    result = subprocess.run(
        ["git", *args], cwd=root or ROOT, capture_output=True, check=False, timeout=60
    )
    if result.returncode:
        raise ValueError("Git input or change range is unavailable")
    return result.stdout


def commit_sha(value: str, *, root: Path | None = None) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("A full lowercase 40-character Git commit SHA is required")
    actual = git_bytes("rev-parse", "--verify", f"{value}^{{commit}}", root=root)
    if actual.decode("ascii").strip() != value:
        raise ValueError("Requested input does not resolve to the exact commit")
    return value


def changed_files(
    base: str | None, head: str | None, *, root: Path | None = None
) -> set[str]:
    if not base or not head:
        raise ValueError("Changed-only admission requires exact base and head commits")
    base = commit_sha(base, root=root)
    head = commit_sha(head, root=root)
    # The general command runner intentionally truncates diagnostic output. Never
    # use that truncation for an inventory: it silently omitted early paths.
    # --no-renames retains both old and new paths, including deleted obligations.
    raw = git_bytes(
        "diff", "--name-only", "-z", "--no-renames", base, head, "--", root=root
    )
    return {os.fsdecode(value) for value in raw.split(b"\0") if value}


def validate_input_revision(
    base: str | None,
    head: str | None,
    pr_head: str | None,
    *,
    changed_only: bool,
    check_mode: bool = True,
    root: Path | None = None,
) -> Check:
    result = Check("RC-0", "Exact revision and tracked-tree admission")
    try:
        actual_head = git_bytes("rev-parse", "HEAD", root=root).decode("ascii").strip()
        actual_tree = (
            git_bytes("rev-parse", "HEAD^{tree}", root=root).decode("ascii").strip()
        )
        result.evidence.update(
            {"checked_head_sha": actual_head, "tree_sha": actual_tree}
        )
        requested_head = commit_sha(head or actual_head, root=root)
        result.evidence["requested_head_sha"] = requested_head
        if requested_head != actual_head:
            raise ValueError("Checked-out HEAD does not match requested head")
        if changed_only and not base:
            raise ValueError("Changed-only admission requires an exact base SHA")
        if base:
            result.evidence["base_sha"] = commit_sha(base, root=root)
        if pr_head is not None:
            result.evidence["pr_head_sha"] = commit_sha(pr_head, root=root)
            parents = git_bytes(
                "rev-list", "--parents", "-n", "1", actual_head, root=root
            )
            parent_shas = parents.decode("ascii").split()[1:]
            if len(parent_shas) != 2 or parent_shas != [base, pr_head]:
                raise ValueError(
                    "PR merge-checkout parents do not match exact base and PR head"
                )
        dirty_tracked = bool(
            git_bytes(
                "status", "--porcelain=v1", "-z", "--untracked-files=no", root=root
            )
        )
        result.evidence["tracked_tree_clean"] = not dirty_tracked
        if check_mode and dirty_tracked:
            raise ValueError(
                "Tracked checkout has changes; it is not exact-head evidence"
            )
        result.details.append(
            "Exact Git head/tree and requested comparison inputs verified."
        )
    except (ValueError, OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        result.status = "BLOCKED"
        result.details.append(
            str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        )
    return result


def _candidate_paths(root: Path) -> list[Path]:
    return sorted(
        (
            path
            for path in root.rglob("*")
            if path.is_file()
            and not path.is_symlink()
            and not any(part in IGNORED for part in path.parts)
        ),
        key=lambda path: path.as_posix().casefold(),
    )


def _resolve_link_target(
    target: str, markdown_file: Path, root: Path, candidates: list[Path]
) -> Path | None:
    parsed = urlsplit(target)
    if (
        parsed.scheme.lower() in EXTERNAL_SCHEMES
        or target.startswith("//")
        or not parsed.path
    ):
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
            path
            for path in candidates
            if path.relative_to(root).as_posix().casefold()
            == direct.relative_to(root).as_posix().casefold()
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
        wanted_parent = [
            part.casefold()
            for part in Path(raw_path).parts[:-1]
            if part not in {".", "..", "/"}
        ]
        scored: list[tuple[float, Path]] = []
        for candidate in same_name:
            actual = [
                part.casefold() for part in candidate.relative_to(root).parts[:-1]
            ]
            common = 0
            for left, right in zip(reversed(wanted_parent), reversed(actual)):
                if left != right:
                    break
                common += 1
            score = common / max(1, len(wanted_parent))
            scored.append((score, candidate))
        scored.sort(key=lambda item: (-item[0], item[1].as_posix().casefold()))
        if (
            scored
            and scored[0][0] >= 0.75
            and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.25)
        ):
            return scored[0][1]
        return None

    close = difflib.get_close_matches(
        basename, [path.name.casefold() for path in candidates], n=2, cutoff=0.94
    )
    if len(close) == 1:
        matches = [path for path in candidates if path.name.casefold() == close[0]]
        if len(matches) == 1:
            return matches[0]
    return None


def _replacement_path(
    target: str, markdown_file: Path, resolved: Path, root: Path
) -> str:
    parsed = urlsplit(target)
    if parsed.path.startswith("/"):
        new_path = "/" + resolved.relative_to(root).as_posix()
    else:
        new_path = Path(os.path.relpath(resolved, markdown_file.parent)).as_posix()
    return urlunsplit(("", "", new_path, parsed.query, parsed.fragment))


def rewrite_markdown_links(
    text: str,
    markdown_file: Path,
    root: Path,
    *,
    apply: bool = False,
    candidates: list[Path] | None = None,
) -> tuple[str, list[str], list[str]]:
    if candidates is None:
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
            if (
                parsed.path
                and parsed.scheme.lower() not in EXTERNAL_SCHEMES
                and not target.startswith("//")
            ):
                direct = (
                    (root / unquote(parsed.path).lstrip("/"))
                    if parsed.path.startswith("/")
                    else (markdown_file.parent / unquote(parsed.path))
                )
                if not direct.exists():
                    unresolved.append(target)
            return target
        updated = _replacement_path(target, markdown_file, resolved, root)
        if updated != target:
            repaired.append(f"{target} -> {updated}")
            return updated if apply else target
        return target

    updated_text = INLINE_LINK.sub(
        lambda match: match.group(1) + replace_target(match.group(2)) + match.group(3),
        text,
    )

    def replace_reference(match: re.Match[str]) -> str:
        return match.group(1) + replace_target(match.group(2)) + match.group(3)

    updated_text = REFERENCE_LINK.sub(replace_reference, updated_text)
    return updated_text, repaired, unresolved


def check_trust(files: list[Path]) -> Check:
    result = Check("RC-1", "Trust, claim, syntax, and code-trust checks")
    parsed_python = 0
    scanned_text = 0
    for path in files:
        if path.suffix.lower() not in {
            ".py",
            ".md",
            ".json",
            ".yaml",
            ".yml",
            ".toml",
            ".sh",
            ".js",
            ".ts",
        }:
            continue
        try:
            if path.is_symlink():
                raise OSError("symlinked source is not read")
            source = path.read_text(encoding="utf-8")
            if path.suffix.lower() == ".py":
                ast.parse(source, filename=str(path))
                parsed_python += 1
            elif path.suffix.lower() == ".json":
                json.loads(source)
            elif path.suffix.lower() == ".toml":
                tomllib.loads(source)
        except (
            OSError,
            UnicodeDecodeError,
            SyntaxError,
            json.JSONDecodeError,
            tomllib.TOMLDecodeError,
        ) as exc:
            result.status = "BLOCKED"
            result.details.append(
                f"Source syntax/read failure: {path.relative_to(ROOT)} ({type(exc).__name__})"
            )
            continue
        scanned_text += 1
        if "tests" in path.parts:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(source):
                result.status = "BLOCKED"
                result.details.append(
                    f"Potential credential pattern in {path.relative_to(ROOT)}"
                )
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
                result.details.append(
                    f"Unverified production claim pattern in {path.relative_to(ROOT)}"
                )
                break
    result.details.append(
        f"Python files parsed: {parsed_python}; text files inspected: {scanned_text}; "
        "secret values are never included in this report."
    )
    return result


def check_training_contract() -> Check:
    result = Check("RC-2", "Training readiness and 120-target identity")
    try:
        fleet = json.loads(
            (ROOT / "config/model-fleet-120-registry.json").read_text(encoding="utf-8")
        )
        domains = json.loads(
            (ROOT / "config/domain-55-training-registry.json").read_text(
                encoding="utf-8"
            )
        )
        catalog = json.loads(
            (ROOT / "config/generated/canonical-120-division-catalog.json").read_text(
                encoding="utf-8"
            )
        )
        recipes = json.loads(
            (ROOT / "config/generated/training-recipes-120.json").read_text(
                encoding="utf-8"
            )
        )
        masterbots, fleet_domains, domain_rows = (
            fleet.get("masterbot_models", []),
            fleet.get("domain_models", []),
            domains.get("domains", []),
        )
        if len(masterbots) != 65 or len(fleet_domains) != 55 or len(domain_rows) != 55:
            raise ValueError(
                "registries must contain exactly 65 MasterBots and 55 separate domain models"
            )
        model_ids = [row.get("model_id") for row in masterbots + fleet_domains]
        if len(set(model_ids)) != 120 or any(
            not isinstance(value, str) or not value for value in model_ids
        ):
            raise ValueError("all 120 model IDs must be unique and non-empty")
        if (
            len(catalog.get("divisions", [])) != 120
            or catalog.get("canonical_division_count") != 120
        ):
            raise ValueError(
                "canonical division catalog must contain exactly 120 identities"
            )
        recipe_rows = (
            recipes.get("recipes") or recipes.get("index", {}).get("recipes") or []
        )
        if len(recipe_rows) != 120:
            raise ValueError(
                "generated training recipe bundle must contain exactly 120 recipes"
            )
        if not (ROOT / "buddy/training/training_gate.py").is_file():
            raise ValueError("five-prerequisite training gate module is missing")
        if any(
            row.get("model_status") != "SPECIFIED_NOT_TRAINED"
            for row in masterbots + fleet_domains
        ):
            raise ValueError(
                "model registries must not claim unverified training completion"
            )
        result.details.append(
            "Verified 65 MasterBots + 55 independent domain models, 120 catalog identities, 120 recipes, and the training gate."
        )
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result.status = "BLOCKED"
        result.details.append(str(exc))
    return result


def check_command_center() -> Check:
    result = Check("RC-3", "Command Center data contracts and generated snapshots")
    for relative in (
        "tools/generate_command_center_data.py",
        "tools/build_command_center_data_observability.py",
    ):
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
    candidates = _candidate_paths(ROOT) if markdown else []
    for path in markdown:
        try:
            if path.is_symlink():
                raise OSError("symlinked Markdown is not read")
            original = path.read_text(encoding="utf-8")
            updated, repairs, unresolved = rewrite_markdown_links(
                original, path, ROOT, apply=apply, candidates=candidates
            )
            if repairs:
                if apply:
                    temporary = path.with_suffix(path.suffix + ".tmp")
                    temporary.write_text(updated, encoding="utf-8")
                    os.replace(temporary, path)
                    result.repaired_files.append(path.relative_to(ROOT).as_posix())
                    result.details.append(
                        f"Rewrote {len(repairs)} unique, unambiguous link(s) in {path.relative_to(ROOT)}."
                    )
                else:
                    result.status = "BLOCKED"
                    result.details.append(
                        f"Safe link rewrites available in {path.relative_to(ROOT)}: {len(repairs)}"
                    )
            if unresolved:
                result.status = "BLOCKED"
                result.details.append(
                    f"Unresolved or ambiguous links in {path.relative_to(ROOT)}: {len(unresolved)}"
                )
        except (OSError, UnicodeDecodeError) as exc:
            result.status = "BLOCKED"
            result.details.append(
                f"Could not inspect {path.relative_to(ROOT)}: {type(exc).__name__}"
            )
    catalog = ROOT / "tools/build_documentation_catalog.py"
    if (
        catalog.is_file()
        and "--check" in catalog.read_text(encoding="utf-8", errors="ignore")
        and not apply
    ):
        rc, output = run([sys.executable, str(catalog), "--check"])
        if rc:
            result.status = "BLOCKED"
            result.details.append(f"Documentation catalog is stale: {output[-1200:]}")
    if not result.details:
        result.details.append(
            f"Inspected {len(markdown)} Markdown files; no broken or ambiguous local links found."
        )
    return result


def check_workflows() -> Check:
    result = Check("RC-5", "Workflow startup, trigger, and bounded-retry hygiene")
    workflows = sorted((ROOT / ".github/workflows").glob("*.yml")) + sorted(
        (ROOT / ".github/workflows").glob("*.yaml")
    )
    if not workflows:
        return Check(
            "RC-5",
            "Workflow startup, trigger, and bounded-retry hygiene",
            "BLOCKED",
            ["No GitHub Actions workflow files found."],
        )
    for path in workflows:
        if path.is_symlink():
            result.status = "BLOCKED"
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        missing = [
            label
            for label, pattern in (
                ("name", r"(?m)^name\s*:"),
                ("on trigger", r'(?m)^(?:"on"|on)\s*:'),
                ("jobs", r"(?m)^jobs\s*:"),
            )
            if not re.search(pattern, text)
        ]
        if missing:
            result.status = "BLOCKED"
            result.details.append(f"{path.name} missing {', '.join(missing)}.")
    try:
        import yaml
    except ImportError:
        if result.status == "PASS":
            result.status = "UNAVAILABLE"
        result.details.append(
            "PyYAML unavailable; structural YAML and privileged checkout analysis not completed."
        )
        return result
    unsafe = []
    for path in workflows:
        if path.is_symlink():
            result.status = "BLOCKED"
            result.details.append(f"{path.name}: symlinked workflow is not inspected")
            continue
        try:
            raw = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
            if not isinstance(raw, dict) or not isinstance(raw.get("jobs"), dict):
                raise TypeError("workflow root/jobs must be mappings")
            events = raw.get("on")
            event_names = {events} if isinstance(events, str) else set(events or ())
            if not event_names:
                raise ValueError("workflow has no parsed event")
        except (OSError, UnicodeError, TypeError, ValueError, yaml.YAMLError):
            result.status = "BLOCKED"
            result.details.append(f"{path.name}: workflow YAML cannot be parsed")
            continue
        if event_names.intersection({"pull_request_target", "workflow_run"}):
            for name, job in raw["jobs"].items():
                if not isinstance(job, dict):
                    continue
                condition = str(job.get("if", "")).replace("\n", " ")
                # Recognize narrow trusted-trigger guards, not an arbitrary
                # branch-name-only assertion. This remains static inspection,
                # not proof about external workflow execution.
                normalized_condition = re.sub(r"\s+", " ", condition).strip()
                if normalized_condition.startswith(
                    "${{"
                ) and normalized_condition.endswith("}}"):
                    normalized_condition = normalized_condition[3:-2].strip()
                disabled_on_workflow_run = (
                    "pull_request_target" not in event_names
                    and normalized_condition
                    in (
                        "github.event_name != 'workflow_run'",
                        "github.event_name != 'workflow_run' && ( github.event_name != 'pull_request' || github.event.pull_request.head.repo.full_name == github.repository )",
                    )
                )
                event_config = (
                    events.get("workflow_run", {}) if isinstance(events, dict) else {}
                )
                trusted_main_workflow_run = (
                    "pull_request_target" not in event_names
                    and isinstance(event_config, dict)
                    and event_config.get("branches") == ["main"]
                    and bool(
                        re.match(
                            r"^github\.repository == 'DreamCo-Technologies/Dreamcobots' && github\.ref == 'refs/heads/main' && "
                            r"\(github\.event_name == 'workflow_dispatch' \|\| github\.event_name == 'push' \|\| "
                            r"\(github\.event_name == 'workflow_run' && github\.event\.workflow_run\.conclusion == 'failure' && "
                            r"github\.event\.workflow_run\.head_branch == 'main' && github\.event\.workflow_run\.head_repository\.full_name == github\.repository && "
                            r"\(github\.event\.workflow_run\.event == 'push' \|\| github\.event\.workflow_run\.event == 'schedule' \|\| "
                            r"github\.event\.workflow_run\.event == 'workflow_dispatch'\) && github\.event\.workflow_run\.head_sha != ''\)\) && ",
                            condition,
                        )
                    )
                    and bool(job.get("steps"))
                    and isinstance(job["steps"][0], dict)
                    and job["steps"][0].get("name")
                    == "Verify trusted repair source before checkout"
                    and all(
                        marker in str(job["steps"][0].get("run", ""))
                        for marker in (
                            '"$SOURCE_REPO" == "$GITHUB_REPOSITORY"',
                            '"$SOURCE_BRANCH" == "main"',
                            "push|schedule|workflow_dispatch",
                            "^[0-9a-f]{40}$",
                        )
                    )
                )
                if disabled_on_workflow_run:
                    continue
                for step in job.get("steps", []):
                    if not isinstance(step, dict) or not str(
                        step.get("uses", "")
                    ).startswith("actions/checkout@"):
                        continue
                    inputs = step.get("with", {})
                    if not isinstance(inputs, dict):
                        continue
                    ref = str(inputs.get("ref", ""))
                    if any(
                        marker in ref
                        for marker in (
                            "github.event.pull_request.head",
                            "github.event.workflow_run.head_sha",
                            "github.event.workflow_run.head_branch",
                            "github.head_ref",
                        )
                    ):
                        if (
                            trusted_main_workflow_run
                            and ref.strip()
                            == "${{ github.event.workflow_run.head_sha || github.sha }}"
                        ):
                            continue
                        unsafe.append(f"{path.name}:{name}")
    if unsafe:
        result.status = "BLOCKED"
        result.details.extend(
            f"Privileged trigger checks out event-controlled code: {path}"
            for path in sorted(set(unsafe))
        )
    result.evidence["workflow_count"] = len(workflows)
    result.evidence["privileged_checkout_findings"] = sorted(set(unsafe))
    retry = ROOT / ".github/workflows/buddy-bounded-transient-actions-retry.yml"
    if retry.is_file():
        text = retry.read_text(encoding="utf-8")
        required = (
            "workflow_run:",
            "types: [completed]",
            "workflow_dispatch:",
            "run_attempt",
            "actions: write",
        )
        for marker in required:
            if marker not in text:
                result.status = "BLOCKED"
                result.details.append(
                    f"Bounded retry workflow missing required control: {marker}"
                )
    result.details.append(f"Workflow files inspected: {len(workflows)}.")
    return result


def test_environment() -> dict[str, str]:
    """Synthetic test commands inherit only setup/tool variables, never tokens.

    Offline flags are a cooperative policy, not an OS network sandbox.
    """
    allowed = {
        "PATH",
        "HOME",
        "USERPROFILE",
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "CI",
        "VIRTUAL_ENV",
    }
    env = {key: value for key, value in os.environ.items() if key in allowed}
    env.update(
        {
            "DREAMCO_NETWORK": "off",
            "DREAMCO_EXTERNAL_WRITES": "forbidden",
            "DREAMCO_TEST_MODE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PIP_NO_INDEX": "1",
            "npm_config_offline": "true",
            "npm_config_ignore_scripts": "true",
        }
    )
    return env


def execute_check(
    command: list[str], *, timeout: int = 180, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a fixed argv; never use a shell or expose arbitrary command output."""
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        check=False,
        env=env or test_environment(),
    )


def check_tools(files: list[Path]) -> Check:
    result = Check("RC-6", "Local tool availability (not execution evidence)")
    suffixes = {path.suffix.lower() for path in files}
    required = {"git", "bash"} if ".sh" in suffixes else {"git"}
    if suffixes.intersection({".js", ".mjs", ".cjs"}):
        required.add("node")
    tools = (
        "git",
        "node",
        "npm",
        "bash",
        "ruff",
        "black",
        "actionlint",
        "cargo",
        "rustc",
        "swift",
        "cmake",
        "cc",
        "c++",
    )
    rows = []
    for tool in tools:
        available = shutil.which(tool) is not None
        rows.append(
            {
                "tool": tool,
                "status": "AVAILABLE" if available else "UNAVAILABLE",
                "required_for_selected_static_checks": tool in required,
            }
        )
        if tool in required and not available:
            result.status = "UNAVAILABLE"
            result.details.append(
                f"Selected static checks require {tool}, which is unavailable."
            )
    result.evidence = {
        "tools": [
            {
                "tool": "python",
                "status": "AVAILABLE",
                "required_for_selected_static_checks": True,
            },
            *rows,
        ],
        "boundary": "Executable presence only; external services and tool workloads require separate tests.",
    }
    return result


def check_language_syntax(files: list[Path]) -> Check:
    result = Check("RC-7", "Offline JavaScript and shell syntax checks")
    commands = {
        ".js": ("node", ["--check"]),
        ".mjs": ("node", ["--check"]),
        ".cjs": ("node", ["--check"]),
        ".sh": ("bash", ["-n"]),
    }
    counts = {"passed": 0, "failed": 0, "unavailable": 0}
    checks = []
    for path in files:
        instruction = commands.get(path.suffix.lower())
        if instruction is None:
            continue
        tool, flags = instruction
        name = path.relative_to(ROOT).as_posix()
        if path.is_symlink():
            state = "FAIL"
        elif not shutil.which(tool):
            state = "UNAVAILABLE"
        else:
            try:
                completed = execute_check([tool, *flags, str(path)], timeout=20)
                state = "PASS" if completed.returncode == 0 else "FAIL"
            except (OSError, subprocess.TimeoutExpired):
                state = "UNAVAILABLE"
        counts[
            {"PASS": "passed", "FAIL": "failed", "UNAVAILABLE": "unavailable"}[state]
        ] += 1
        checks.append({"path": name, "tool": tool, "status": state})
        if state != "PASS":
            result.details.append(f"{name}: {tool} syntax {state}")
    result.evidence = {
        "counts": counts,
        "paths": checks,
        "deferred_typescript_typecheck": any(
            p.suffix.lower() in {".ts", ".tsx"} for p in files
        ),
    }
    if counts["failed"]:
        result.status = "BLOCKED"
    elif counts["unavailable"]:
        result.status = "UNAVAILABLE"
    return result


def dependency_manifest(path: Path) -> bool:
    name = path.name.lower()
    return (
        name
        in {
            "package.json",
            "package-lock.json",
            "npm-shrinkwrap.json",
            "yarn.lock",
            "pnpm-lock.yaml",
            "bun.lock",
            "bun.lockb",
            "uv.lock",
            "pyproject.toml",
            "poetry.lock",
            "pipfile",
            "pipfile.lock",
            "cargo.toml",
            "cargo.lock",
            "go.mod",
            "go.sum",
            "gemfile",
            "gemfile.lock",
            "composer.json",
            "composer.lock",
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "gradle.lockfile",
            "package.swift",
            "package.resolved",
            "cmakelists.txt",
            "dockerfile",
            "docker-compose.yml",
            "docker-compose.yaml",
        }
        or (name.startswith("requirements") and name.endswith(".txt"))
        or path.suffix.lower() in {".csproj", ".fsproj", ".vbproj", ".sln", ".nuspec"}
    )


def check_dependencies(files: list[Path]) -> Check:
    result = Check("RC-8", "Offline dependency manifests and repository import graph")
    manifests = []
    for path in files:
        if not dependency_manifest(path):
            continue
        name = path.relative_to(ROOT).as_posix()
        try:
            if path.is_symlink():
                raise OSError("symlinked manifest")
            data = path.read_bytes()
            if not data:
                raise ValueError("empty dependency manifest")
            manifests.append({"path": name, "sha256": hashlib.sha256(data).hexdigest()})
        except (OSError, ValueError):
            result.status = "BLOCKED"
            result.details.append(f"Dependency manifest cannot be safely read: {name}")
    result.evidence["manifests"] = manifests
    result.evidence["boundary"] = (
        "Local declarations/lock metadata and Python import inventory; not a vulnerability database."
    )
    try:
        checker = execute_check(
            [sys.executable, "tools/check_repository_dependencies.py"], timeout=120
        )
        payload = json.loads(checker.stdout)
        if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
            raise TypeError("invalid dependency checker evidence")
        result.evidence.update(
            {
                "direct_node_dependencies": payload.get("direct_node_dependencies"),
                "python_files_parsed": payload.get("python_files_parsed"),
                "checker_error_count": len(payload.get("errors", [])),
            }
        )
        if checker.returncode != 0 or not payload["ok"]:
            result.status = "BLOCKED"
            result.details.append(
                "Canonical repository dependency checker failed; run it locally for details."
            )
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        if result.status == "PASS":
            result.status = "UNAVAILABLE"
        result.details.append(
            "Canonical dependency checker did not produce valid evidence."
        )
    return result


def check_network_advisories(allowed: bool) -> Check:
    result = Check(
        "RC-9",
        "Optional online dependency advisory query",
        required_for_admission=allowed,
    )
    if not allowed:
        result.status = "SKIPPED"
        result.details.append(
            "Offline mode: online advisories are separately governed by Dependency Review and Core Health."
        )
        return result
    if not shutil.which("npm"):
        result.status = "UNAVAILABLE"
        return result
    env = test_environment()
    env["npm_config_offline"] = "false"
    try:
        checked = execute_check(
            [
                "npm",
                "audit",
                "--package-lock-only",
                "--ignore-scripts",
                "--audit-level=high",
                "--json",
            ],
            timeout=90,
            env=env,
        )
        metadata = json.loads(checked.stdout)["metadata"]["vulnerabilities"]
        high, critical = metadata["high"], metadata["critical"]
        if (
            type(high) is not int
            or type(critical) is not int
            or high < 0
            or critical < 0
        ):
            raise ValueError("invalid advisory counts")
        result.evidence.update({"high": high, "critical": critical})
        if high or critical:
            result.status = "BLOCKED"
            result.details.append("High or critical advisories reported.")
        elif checked.returncode:
            result.status = "UNAVAILABLE"
            result.details.append(
                "Registry advisory command did not complete successfully."
            )
    except (OSError, KeyError, TypeError, ValueError, subprocess.TimeoutExpired):
        result.status = "UNAVAILABLE"
        result.details.append(
            "Remote advisory evidence unavailable; no zero-vulnerability claim."
        )
    return result


BASELINE_REGRESSION_TESTS = (
    "tests/test_master_preflight_repair.py",
    "tests/test_documentation_catalog.py",
    "tests/test_actions_queue_concurrency.py",
)


def regression_plan(
    changed: set[str] | None, tracked: set[str]
) -> dict[str, list[str]]:
    """Use existing focused-test mappings and changed tests, never arbitrary argv."""
    selected = set(BASELINE_REGRESSION_TESTS)
    if changed is not None:
        selected.update(path for path in changed if path.startswith("tests/"))
        policy = json.loads(
            (ROOT / "config/change-impact-test-policy.json").read_text(encoding="utf-8")
        )
        for mapping in policy.get("focused_test_mappings", []):
            if changed.intersection(mapping.get("sources", [])):
                selected.update(mapping.get("tests", []))
    selected.intersection_update(tracked)
    return {
        "python": sorted(
            path
            for path in selected
            if Path(path).suffix == ".py" and Path(path).name.startswith("test_")
        ),
        "node": sorted(
            path
            for path in selected
            if path.endswith((".test.js", ".test.mjs", ".test.cjs"))
        ),
        "typescript": sorted(
            path for path in selected if path.endswith((".test.ts", ".test.tsx"))
        ),
    }


MATRIX_INTEGRATION_TEST = "tests/conversation-owner-isolation.integration.test.ts"


def verify_governed_matrix_integration() -> bool:
    """Only delegate the exact test to the already-existing isolated PostgreSQL gate."""
    import yaml

    matrix = yaml.load(
        (ROOT / ".github/workflows/repository-test-matrix.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    job = matrix["jobs"]["conversation-owner-isolation"]
    admin = urlsplit(job["env"]["DATABASE_ADMIN_URL"])
    app = urlsplit(job["env"]["BUDDY_APP_DATABASE_URL"])
    steps = job["steps"]
    checkout = next(
        step for step in steps if step.get("uses", "").startswith("actions/checkout@")
    )
    run = next(
        step["run"]
        for step in steps
        if step.get("name")
        == "Verify real PostgreSQL owner isolation and legacy quarantine"
    )
    return (
        job["needs"] == "detect-training-college-changes"
        and job["if"]
        == "needs.detect-training-college-changes.outputs.governed == 'true'"
        and job["services"]["postgres"]["image"] == "postgres:16"
        and admin.hostname == app.hostname == "localhost"
        and admin.path == app.path == "/dreamco_test"
        and admin.username == "dreamco"
        and app.username == "buddy_app"
        and checkout["with"]["ref"]
        == "${{ github.event.pull_request.head.sha || github.sha }}"
        and checkout["with"]["persist-credentials"] == "false"
        and f"node --import tsx --test --test-reporter=tap {MATRIX_INTEGRATION_TEST}"
        in run
        and "grep -Eq '^# skipped 0$'" in run
    )


def check_regressions(plan: dict[str, list[str]], execute: bool) -> list[Check]:
    results = []
    runners = {
        "python": [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        "node": ["node", "--test"],
        "typescript": ["node", "--import", "tsx", "--test"],
    }
    if MATRIX_INTEGRATION_TEST in plan.get("typescript", []):
        try:
            delegated = verify_governed_matrix_integration()
        except (OSError, ValueError, TypeError, KeyError, StopIteration, ImportError):
            delegated = False
        results.append(
            Check(
                "RC-10-matrix-integration",
                "Exact-head PostgreSQL integration evidence",
                status="REQUIRES_MATRIX" if delegated else "BLOCKED",
                required_for_admission=not delegated,
                evidence={
                    "paths": [MATRIX_INTEGRATION_TEST],
                    "required_for_release": True,
                    "execution_verified": False,
                    "required_workflow": "Repository Test Matrix",
                    "required_job": "conversation-owner-isolation",
                },
                details=[
                    (
                        "Requires successful exact-head isolated PostgreSQL matrix result; not executed or passed by preflight."
                        if delegated
                        else "No validated exact-head isolated PostgreSQL matrix lane exists."
                    )
                ],
            )
        )
        plan = {
            lane: [path for path in paths if path != MATRIX_INTEGRATION_TEST]
            for lane, paths in plan.items()
        }
    for lane, paths in plan.items():
        result = Check(
            f"RC-10-{lane}",
            f"Targeted {lane} regressions",
            required_for_admission=execute and bool(paths),
            evidence={"paths": paths, "selected_count": len(paths)},
        )
        if not execute or not paths:
            result.status = "SKIPPED"
            result.details.append(
                "Not requested"
                if not execute
                else "No selected test paths in this lane"
            )
        elif (
            (lane == "python" and importlib.util.find_spec("pytest") is None)
            or (lane != "python" and not shutil.which("node"))
            or (lane == "typescript" and not (ROOT / "node_modules/tsx").is_dir())
        ):
            result.status = "UNAVAILABLE"
            result.details.append(
                "Required local test runner is unavailable; install from approved dependencies."
            )
        else:
            try:
                completed = execute_check([*runners[lane], *paths], timeout=600)
                result.evidence["exit_code"] = completed.returncode
                output = completed.stdout + "\n" + completed.stderr
                skipped = sum(
                    int(group)
                    for pair in re.findall(
                        r"(?:# skipped (\d+)|\b(\d+) skipped\b)", output
                    )
                    for group in pair
                    if group
                )
                result.evidence["reported_skips"] = skipped
                if completed.returncode or skipped:
                    result.status = "BLOCKED"
                    result.details.append(
                        "Selected regression process failed or reported skipped tests; inspect the local suite."
                    )
                else:
                    result.details.append(
                        "Selected regression process exited successfully."
                    )
            except (OSError, subprocess.TimeoutExpired):
                result.status = "UNAVAILABLE"
                result.details.append(
                    "Selected regression execution could not complete."
                )
        results.append(result)
    return results


def check_changed_test_evidence(base: str | None, head: str, applicable: bool) -> Check:
    result = Check(
        "RC-11",
        "Existing changed-code test evidence gate",
        required_for_admission=applicable,
    )
    if not applicable or not base:
        result.status = "SKIPPED"
        result.details.append(
            "Full static scan: changed-code mapping is checked by PR admission and the repository matrix."
        )
        return result
    try:
        completed = execute_check(
            [
                sys.executable,
                "tools/audit_change_test_coverage.py",
                "--base",
                base,
                "--head",
                head,
            ],
            timeout=120,
        )
        payload = json.loads(completed.stdout)
        if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
            raise TypeError("invalid coverage evidence")
        result.evidence = {
            key: payload.get(key)
            for key in (
                "changed",
                "executable",
                "tests",
                "deleted_tests",
                "new_skip_markers",
            )
        }
        result.evidence["blocker_count"] = len(payload.get("blockers", []))
        if completed.returncode or not payload["ok"]:
            result.status = "BLOCKED"
            result.details.append(
                "Existing change-impact test evidence gate blocked admission."
            )
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        result.status = "UNAVAILABLE"
        result.details.append(
            "Existing change-impact gate unavailable; no coverage claim."
        )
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
            raise RuntimeError(
                f"safe generator failed ({command[1]}): {output[-1200:]}"
            )
        executed.append(command[1])
    return executed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fix",
        action="store_true",
        help="regenerate known deterministic catalogs and rewrite only unique local Markdown links",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="audit without modifying files (the default)",
    )
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help="limit source and Markdown scans to the supplied Git diff",
    )
    parser.add_argument("--base", help="base commit for --changed-only")
    parser.add_argument("--head", help="head commit for --changed-only")
    parser.add_argument(
        "--pr-head", help="exact PR head SHA when testing its GitHub merge commit"
    )
    parser.add_argument(
        "--run-regressions",
        action="store_true",
        help="execute selected local synthetic tests with no inherited token variables",
    )
    parser.add_argument(
        "--network-advisories",
        action="store_true",
        help="explicit opt-in to read-only npm registry advisory query",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=ROOT / "artifacts/telemetry/preflight_repair_receipt.json",
    )
    args = parser.parse_args(argv)
    if args.fix and args.check:
        parser.error("--fix and --check are mutually exclusive")

    identity = validate_input_revision(
        args.base,
        args.head,
        args.pr_head,
        changed_only=args.changed_only,
        check_mode=not args.fix,
    )
    checks = [identity]
    paths: list[Path] = []
    selected: list[Path] = []
    changed: set[str] | None = None
    generated: list[str] = []
    if identity.status == "PASS":
        try:
            paths = tracked_files()
            tracked_names = {path.relative_to(ROOT).as_posix() for path in paths}
            changed = changed_files(args.base, args.head) if args.changed_only else None
            selected = paths
            if changed is not None:
                selected = sorted(
                    {
                        path
                        for path in paths
                        if path.relative_to(ROOT).as_posix() in changed
                        or path.relative_to(ROOT)
                        .as_posix()
                        .startswith(
                            (
                                "config/model-fleet",
                                "config/domain-55",
                                ".github/workflows/",
                            )
                        )
                    },
                    key=lambda path: path.as_posix().casefold(),
                )
            if args.fix:
                generated = apply_safe_generators()
            check_specs = (
                ("RC-1", "Trust and syntax", lambda: check_trust(selected)),
                ("RC-2", "Training readiness", check_training_contract),
                ("RC-3", "Command Center data", check_command_center),
                (
                    "RC-4",
                    "Markdown links",
                    lambda: check_docs_and_links(selected, apply=args.fix),
                ),
                ("RC-5", "Workflow safety", check_workflows),
                ("RC-6", "Local tool availability", lambda: check_tools(selected)),
                (
                    "RC-7",
                    "JavaScript and shell syntax",
                    lambda: check_language_syntax(selected),
                ),
                ("RC-8", "Offline dependencies", lambda: check_dependencies(paths)),
                (
                    "RC-9",
                    "Online advisories",
                    lambda: check_network_advisories(args.network_advisories),
                ),
                (
                    "RC-11",
                    "Changed test evidence",
                    lambda: check_changed_test_evidence(
                        args.base,
                        identity.evidence["checked_head_sha"],
                        args.changed_only,
                    ),
                ),
            )
            for check_id, name, callback in check_specs:
                try:
                    checks.append(callback())
                except (
                    OSError,
                    ValueError,
                    TypeError,
                    RuntimeError,
                    KeyError,
                    AttributeError,
                    IndexError,
                    AssertionError,
                    subprocess.SubprocessError,
                ) as exc:
                    checks.append(
                        Check(check_id, name, "BLOCKED", [type(exc).__name__])
                    )
            plan = regression_plan(changed, tracked_names)
            checks.extend(check_regressions(plan, args.run_regressions))
            if generated:
                for item in checks:
                    if item.root_cause_id == "RC-4" and item.status == "PASS":
                        item.status = "FIXED"
                        item.details.insert(
                            0, "Ran deterministic generators: " + ", ".join(generated)
                        )
            if not args.fix:
                finished = validate_input_revision(
                    args.base, args.head, args.pr_head, changed_only=args.changed_only
                )
                if finished.status != "PASS":
                    finished.root_cause_id = "RC-12"
                    finished.name = "Tracked checkout integrity after checks"
                    checks.append(finished)
                else:
                    checks.append(
                        Check(
                            "RC-12",
                            "Tracked checkout integrity after checks",
                            evidence=finished.evidence,
                        )
                    )
        except (
            OSError,
            ValueError,
            TypeError,
            RuntimeError,
            KeyError,
            AttributeError,
            IndexError,
            AssertionError,
            subprocess.SubprocessError,
        ) as exc:
            checks.append(
                Check(
                    "RC-ERROR",
                    "Preflight execution could not complete",
                    "BLOCKED",
                    [type(exc).__name__],
                )
            )
    if identity.status != "PASS":
        checks.extend(
            Check(
                check_id,
                name,
                "SKIPPED",
                ["Exact input revision did not validate."],
                required_for_admission=False,
            )
            for check_id, name in (
                ("RC-1", "Trust and syntax"),
                ("RC-2", "Training readiness"),
                ("RC-3", "Command Center data"),
                ("RC-4", "Markdown links"),
                ("RC-5", "Workflow safety"),
                ("RC-6", "Local tools"),
                ("RC-7", "Language syntax"),
                ("RC-8", "Offline dependencies"),
                ("RC-9", "Online advisories"),
                ("RC-10-python", "Targeted Python regression"),
                ("RC-10-node", "Targeted Node regression"),
                ("RC-10-typescript", "Targeted TypeScript regression"),
                ("RC-11", "Changed test evidence"),
            )
        )
    blocked = [
        item
        for item in checks
        if item.status == "BLOCKED"
        or (item.required_for_admission and item.status not in {"PASS", "FIXED"})
    ]
    report: dict[str, Any] = {
        "schema": "dreamco.master_preflight_repair_receipt.v1",
        "repository": "DreamCo-Technologies/Dreamcobots",
        "commit_sha": identity.evidence.get("checked_head_sha", "UNVERIFIED_SHA"),
        "revision": identity.evidence,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "mode": "fix" if args.fix else "check",
        "scan_scope": (
            "changed_plus_global" if args.changed_only else "all_tracked_eligible_files"
        ),
        "coverage": {
            "tracked_eligible_count": len(paths),
            "changed_path_count": len(changed) if changed is not None else None,
            "selected_path_count": len(selected),
            "changed_paths": sorted(changed) if changed is not None else None,
            "full_dynamic_suite": "separate scheduled Repository Test Matrix; no inferred pass",
            "live_services": "not tested by local preflight",
        },
        "overall_status": (
            "BLOCKED" if blocked else "PREFLIGHT_PASSED_NOT_PRODUCTION_CERTIFIED"
        ),
        "summary": {
            "checks": len(checks),
            "passed": sum(item.status == "PASS" for item in checks),
            "fixed": sum(item.status == "FIXED" for item in checks),
            "blocked": len(blocked),
            "unavailable": sum(item.status == "UNAVAILABLE" for item in checks),
            "skipped": sum(item.status == "SKIPPED" for item in checks),
            "requires_matrix": sum(item.status == "REQUIRES_MATRIX" for item in checks),
        },
        "results": [asdict(item) for item in checks],
        "safety": {
            "retry_state_reset": False,
            "training_started": False,
            "model_statuses_changed": False,
            "telemetry_fabricated": False,
            "ambiguous_links_rewritten": False,
            "network_advisories_opted_in": args.network_advisories,
            "regressions_use_filtered_environment": args.run_regressions,
            "offline_test_flags_are_cooperative_not_network_sandbox": True,
        },
    }
    canonical = json.dumps(
        report, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    report["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    signing_key = os.environ.get("BUDDY_PREFLIGHT_HMAC_KEY", "").encode("utf-8")
    if len(signing_key) >= 32:
        report["receipt_hmac_sha256"] = hmac.new(
            signing_key, canonical, hashlib.sha256
        ).hexdigest()
        report["receipt_signature_status"] = "HMAC_SIGNED"
    else:
        report["receipt_signature_status"] = "SHA256_INTEGRITY_ONLY_NO_SIGNING_KEY"
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.receipt.with_suffix(args.receipt.suffix + ".tmp")
    temporary.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(temporary, args.receipt)
    for item in checks:
        print(f"[{item.status}] {item.root_cause_id}: {item.name}")
        for detail in item.details:
            print("  - " + detail)
    print(f"Receipt: {args.receipt}")
    print(f"Overall: {report['overall_status']}")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
