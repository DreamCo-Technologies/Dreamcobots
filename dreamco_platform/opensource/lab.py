"""Safely inspect local repository trees before any code is executed."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


class OpenSourceError(ValueError):
    """Raised when a repository or upgrade violates lab limits."""


PERMISSIVE_LICENSES = {"MIT", "APACHE-2.0", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "ISC", "0BSD"}
REVIEW_LICENSES = {"MPL-2.0", "LGPL-2.1", "LGPL-3.0", "GPL-2.0", "GPL-3.0", "AGPL-3.0"}
EXTENSION_LANGUAGE = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".cpp": "C++",
    ".c": "C",
    ".cs": "C#",
    ".html": "HTML",
    ".css": "CSS",
}
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__"}
SECRET_FILENAMES = {".env", "id_rsa", "id_ed25519", "credentials.json", "service-account.json"}


@dataclass(frozen=True)
class UpgradeRequest:
    owner_user_id: str
    buddy_instance_id: str
    capability: str
    repository_path: str
    license_id: str
    allow_sandbox_execution: bool = False
    source_revision: str = ""
    allow_network_during_build: bool = False
    trust_remote_code: bool = False
    timeout_seconds: int = 900
    memory_mb: int = 4096


class BuddyOpenSourceLab:
    """Create repository evidence and a sandboxed upgrade plan."""

    def investigation_plan(
        self,
        profile_id: str,
        target: str,
        *,
        owner_authorized: bool = False,
        written_scope: str = "",
        customizations: list[str] | None = None,
        differentiator: str = "",
        revision: str | None = None,
        execution_requested: bool = False,
        allow_network: bool = False,
        max_cost_usd: float = 0.0,
    ) -> dict[str, Any]:
        """Create a bounded, evidence-first investigation plan without executing a target."""
        if not owner_authorized:
            raise OpenSourceError("Owner authorization is required before planning an investigation.")
        scope = str(written_scope).strip()
        if len(scope) < 20:
            raise OpenSourceError("A written, bounded investigation scope is required.")
        reference = str(target).strip()
        if not reference:
            raise OpenSourceError("A target reference is required.")
        selected = [str(item).strip() for item in (customizations or []) if str(item).strip()]
        if len(set(selected)) < 2:
            raise OpenSourceError("At least two supported user-selected customizations are required.")
        differentiator = str(differentiator).strip()
        if len(differentiator) < 15:
            raise OpenSourceError("An original differentiator is required.")
        if isinstance(max_cost_usd, bool) or not isinstance(max_cost_usd, (int, float)):
            raise OpenSourceError("Budget must be a finite non-negative number.")
        if not math.isfinite(float(max_cost_usd)) or float(max_cost_usd) < 0:
            raise OpenSourceError("Budget must be a finite non-negative number.")
        if float(max_cost_usd) > 10_000:
            raise OpenSourceError("Budget exceeds the investigation planning ceiling.")

        policy_path = Path(__file__).resolve().parents[2] / "config" / "dreamco-investigation-profiles.json"
        try:
            policy = json.loads(policy_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise OpenSourceError("The investigation profile policy is unavailable or invalid.") from exc
        if policy.get("schema") != "dreamco.investigation_profiles.v1":
            raise OpenSourceError("The investigation profile policy schema is not supported.")
        profile = policy.get("profiles", {}).get(profile_id)
        if not isinstance(profile, dict):
            raise OpenSourceError("The requested investigation profile is not supported.")

        parsed = urlsplit(reference)
        is_remote = bool(parsed.scheme or parsed.netloc)
        if is_remote:
            if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise OpenSourceError("Remote targets must be credential-free HTTPS URLs.")
        elif profile_id not in {"game", "film_or_media", "mobile_app"} or not reference.startswith(("./", "../")):
            raise OpenSourceError("This investigation profile requires a credential-free HTTPS target.")

        immutable_revision_required = profile_id in {"code_repository", "open_weights_model"}
        if immutable_revision_required and (
            not isinstance(revision, str) or not re.fullmatch(r"[0-9a-fA-F]{7,64}", revision)
        ):
            raise OpenSourceError("An immutable revision is required for repository and model investigations.")
        if revision is not None and not re.fullmatch(r"[0-9a-fA-F]{7,64}", str(revision)):
            raise OpenSourceError("The supplied revision must be an immutable commit identifier.")

        evidence = [str(item) for item in profile.get("evidence", [])]
        tests = [str(item) for item in profile.get("tests", [])]
        if not evidence or not tests:
            raise OpenSourceError("The selected profile has no complete evidence and test plan.")
        return {
            "schema": "dreamco.investigation_plan.v1",
            "status": "plan_only",
            "profile": {"id": profile_id, "label": str(profile.get("label", profile_id))},
            "target": {
                "reference": reference,
                "revision": revision,
                "revision_pinned": bool(revision and re.fullmatch(r"[0-9a-fA-F]{7,64}", str(revision))),
                "immutable_revision_required": immutable_revision_required,
            },
            "authorization": {
                "owner_authorized": True,
                "written_scope": scope,
                "external_actions_authorized": False,
            },
            "customization": {
                "user_selected": sorted(set(selected)),
                "differentiator": differentiator,
            },
            "evidence_to_collect": evidence,
            "test_plan": tests,
            "execution_controls": {
                "execution_requested": bool(execution_requested),
                "execution_started": False,
                "execution_authorized": False,
                "host_secrets_available": False,
                "network_enabled": False,
                "network_approval_requested": bool(allow_network),
                "credential_values_in_plan": False,
                "max_cost_usd": float(max_cost_usd),
                "budget_enforced": True,
                "adapter_required": True,
                "human_approval_required": True,
            },
            "execution_profile": str(profile.get("execution", "")),
            "universal_gates": list(policy.get("universal_gates", [])),
            "never_automate": list(policy.get("never_automate", [])),
            "limitations": [
                "This is a planning artifact only; it does not fetch, install, execute, or contact the target.",
                "A separate isolated adapter and explicit per-run authorization are required before any execution.",
                "Provider credentials, host secrets, production sessions, and write access are never included in this plan.",
                "Generated outputs remain quarantined until tests, rights review, and owner approval are complete.",
            ],
        }

    def inspect(self, root: Path, *, max_files: int = 20_000, max_bytes: int = 250_000_000) -> dict[str, Any]:
        root = root.expanduser().resolve()
        if not root.is_dir():
            raise OpenSourceError("Repository path must be a readable local directory.")
        files = 0
        total_bytes = 0
        languages: Counter[str] = Counter()
        secret_risks: list[str] = []
        manifests: list[str] = []
        license_files: list[str] = []
        fingerprint = hashlib.sha256()

        for directory, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
            for filename in filenames:
                path = Path(directory) / filename
                if path.is_symlink() or not path.is_file():
                    continue
                relative = path.relative_to(root).as_posix()
                size = path.stat().st_size
                files += 1
                total_bytes += size
                if files > max_files or total_bytes > max_bytes:
                    raise OpenSourceError("Repository exceeds the configured inspection limit.")
                fingerprint.update(f"{relative}:{size}\n".encode("utf-8"))
                language = EXTENSION_LANGUAGE.get(path.suffix.lower())
                if language:
                    languages[language] += 1
                if filename.lower() in SECRET_FILENAMES or path.suffix.lower() in {".pem", ".key", ".p12"}:
                    secret_risks.append(relative)
                if filename in {"package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod", "pom.xml"}:
                    manifests.append(relative)
                if filename.lower().startswith(("license", "copying")):
                    license_files.append(relative)

        return {
            "schema": "dreamco.open_source_repository_inspection.v1",
            "repository_id": f"repo-{fingerprint.hexdigest()[:20]}",
            "root_name": root.name,
            "files": files,
            "bytes": total_bytes,
            "languages": dict(languages.most_common()),
            "manifests": sorted(manifests),
            "license_files": sorted(license_files),
            "potential_secret_files": sorted(secret_risks),
            "source_executed": False,
            "network_used": False,
        }

    def upgrade_plan(self, request: UpgradeRequest, inspection: dict[str, Any]) -> dict[str, Any]:
        license_id = request.license_id.strip().upper()
        if len(request.capability.strip()) < 5:
            raise OpenSourceError("Describe the capability to evaluate.")
        if inspection.get("schema") != "dreamco.open_source_repository_inspection.v1":
            raise OpenSourceError("A valid read-only repository inspection is required.")
        if not inspection.get("license_files"):
            raise OpenSourceError("A repository license must be identified before reuse.")
        if license_id not in PERMISSIVE_LICENSES | REVIEW_LICENSES:
            raise OpenSourceError("The license is unknown or not approved for this evaluation.")
        if inspection.get("potential_secret_files"):
            raise OpenSourceError("Potential secret files must be removed from the sandbox package.")
        if request.trust_remote_code:
            raise OpenSourceError("Remote model or repository code is disabled in Buddy sandboxes.")
        if request.timeout_seconds < 30 or request.timeout_seconds > 7_200:
            raise OpenSourceError("Sandbox timeout must be between 30 and 7,200 seconds.")
        if request.memory_mb < 512 or request.memory_mb > 131_072:
            raise OpenSourceError("Sandbox memory must be between 512 and 131,072 MB.")
        return {
            "schema": "dreamco.buddy_open_source_upgrade.v2",
            "status": "sandbox_plan_ready" if request.allow_sandbox_execution else "execution_permission_required",
            "buddy_instance_id": request.buddy_instance_id,
            "repository_id": inspection["repository_id"],
            "capability": request.capability,
            "license": {
                "spdx": license_id,
                "review": "standard" if license_id in PERMISSIVE_LICENSES else "copyleft_and_distribution_review_required",
                "attribution_required": True,
            },
            "sandbox": {
                "adapter_required": True,
                "live_execution_performed": False,
                "network_default": "one_run_approval_required" if request.allow_network_during_build else "off",
                "source_mount": "read_only",
                "filesystem": "ephemeral_work_directory",
                "run_as": "non_root",
                "host_sockets": "none",
                "secrets": "none",
                "resource_limits": {
                    "timeout_seconds": request.timeout_seconds,
                    "memory_mb": request.memory_mb,
                    "cpu": "capped_by_adapter",
                    "disk": "capped_by_adapter",
                    "processes": "capped_by_adapter",
                },
                "trust_remote_code": False,
                "source_execution_approved": request.allow_sandbox_execution,
                "outputs": "quarantined_until_tests_and_owner_review",
            },
            "stages": [
                "pin and verify the exact source revision",
                "lock dependencies and verify checksums",
                "scan licenses, secrets, unsafe serialization, vulnerabilities, and generated files",
                "generate an SBOM and open-source security scorecard evidence",
                "build in an isolated disposable sandbox",
                "run upstream tests",
                "run Buddy compatibility, mutation, security, and adversarial tests",
                "record failures, resource use, logs, and artifact hashes",
                "show visual or behavioral diff",
                "generate attribution and source-obligation report",
                "owner approves a reversible upgrade checkpoint",
            ],
            "automatic_merge": False,
            "automatic_publish": False,
        }
