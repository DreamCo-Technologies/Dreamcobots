"""Opt-in GitHub repository_dispatch client for DreamCo specialist repositories.

Remote dispatch remains disabled by default. A GitHub 204 response confirms only
that GitHub accepted the event; it does not prove that a specialist executed it.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from buddy_os.assets.specialist_repository_registry import SpecialistRepositoryRegistry

if TYPE_CHECKING:
    from buddy.integration.repository_task_selector import (
        EvidenceVerifier,
        TaskRequirements,
    )

CAPABILITY_TO_SPECIALIST_REPO = {
    "dreamco.game_simulation": "DreamCo-Technologies/dreamco-game-simulation",
    "dreamco.rust_runtime": "DreamCo-Technologies/dreamco-rust-runtime",
    "dreamco.cpp_inference": "DreamCo-Technologies/dreamco-cpp-inference",
    "dreamco.c_embedded": "DreamCo-Technologies/dreamco-c-embedded",
    "dreamco.swift_platform": "DreamCo-Technologies/dreamco-swift-platform",
    "dreamco.kotlin_android": "DreamCo-Technologies/dreamco-kotlin-android",
    "dreamco.go_cloud": "DreamCo-Technologies/dreamco-go-cloud",
    "dreamco.data_science": "DreamCo-Technologies/dreamco-data-science",
    "dreamco.robotics": "DreamCo-Technologies/dreamco-robotics",
    "dreamco.gpu_compute": "DreamCo-Technologies/dreamco-gpu-compute",
    "dreamco.devops_infrastructure": "DreamCo-Technologies/dreamco-devops-infrastructure",
    "dreamco.security_engineering": "DreamCo-Technologies/dreamco-security-engineering",
    "dreamco.industrial_automation": "DreamCo-Technologies/dreamco-industrial-automation",
    "dreamco.language_labs": "DreamCo-Technologies/dreamco-language-labs",
}
_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_MAX_CONTEXT_BYTES = 32 * 1024
_MAX_CONTEXT_DEPTH = 8
_COMMIT_SHA = re.compile(r"^[0-9a-f]{40}$")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _validate_context_value(value: Any, depth: int = 0) -> None:
    if depth > _MAX_CONTEXT_DEPTH:
        raise ValueError("context nesting exceeds the supported limit")
    if isinstance(value, dict):
        if len(value) > 128:
            raise ValueError("context object contains too many fields")
        for key, item in value.items():
            if not isinstance(key, str) or not key or len(key) > 128:
                raise ValueError(
                    "context keys must be non-empty strings of at most 128 characters"
                )
            _validate_context_value(item, depth + 1)
        return
    if isinstance(value, list):
        if len(value) > 256:
            raise ValueError("context list contains too many items")
        for item in value:
            _validate_context_value(item, depth + 1)
        return
    if isinstance(value, str):
        if len(value) > 8192:
            raise ValueError("context string exceeds the 8192-character limit")
        return
    if value is None or type(value) in (bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    raise ValueError("context must contain only finite JSON-compatible values")


def registry_dispatch_authorizer(registry: Any) -> Callable[[str, str], str | None]:
    """Return a fail-closed authorizer backed by the specialist lifecycle registry.

    The registry must have a trusted external evidence verifier configured. Only a
    production-verified asset with an immutable pinned commit can authorize dispatch.
    """
    specialist_registry = getattr(registry, "specialist_registry", registry)

    def authorize(capability_id: str, target_repository: str) -> str | None:
        try:
            if not isinstance(
                specialist_registry, SpecialistRepositoryRegistry
            ) or not callable(specialist_registry.evidence_verifier):
                return None
            matches = specialist_registry.discover_by_capability(
                capability_id,
                min_state="production-verified",
            )
            if len(matches) != 1:
                return None
            asset = matches[0]
            expected_repository = CAPABILITY_TO_SPECIALIST_REPO.get(capability_id)
            if not expected_repository or target_repository != expected_repository:
                return None
            _expected_owner, expected_slug = expected_repository.split("/", 1)
            if (
                getattr(asset, "capability_id", None) != capability_id
                or getattr(asset, "repository", None)
                not in {expected_slug, expected_repository}
                or getattr(asset, "current_state", None) != "production-verified"
                or getattr(asset, "runtime_verified", None) is not True
                or not isinstance(getattr(asset, "pinned_commit", None), str)
                or not _COMMIT_SHA.fullmatch(asset.pinned_commit)
            ):
                return None
            # Recheck all pinned gate evidence at use time rather than trusting
            # stale mutable lifecycle flags or a prior authorization.
            gates = specialist_registry._transition_gates(asset, "production-verified")
            specialist_registry._verify_gate_list(
                asset, list(dict.fromkeys(gates)), asset.pinned_commit
            )
            return asset.pinned_commit
        # Arbitrary trusted verifier failures deny dispatch.
        except Exception:  # noqa: BLE001
            return None

    return authorize


class CrossRepoMCPDispatcher:
    def __init__(
        self,
        github_token: str | None = None,
        *,
        allow_remote: bool = False,
        dispatch_authorizer: Callable[[str, str], str | None] | None = None,
    ) -> None:
        self.github_token = github_token or os.getenv("DREAMCO_DISPATCH_TOKEN")
        self.allow_remote = allow_remote
        self.dispatch_authorizer = dispatch_authorizer

    def resolve_target_repo(self, capability_id: str) -> str | None:
        if not isinstance(capability_id, str):
            return None
        return CAPABILITY_TO_SPECIALIST_REPO.get(capability_id)

    def recommend_repository(
        self,
        task: TaskRequirements,
        *,
        authorized_repositories: frozenset[str],
        current_revisions: Mapping[str, str],
        evidence_verifier: EvidenceVerifier | None = None,
    ) -> dict[str, Any]:
        """Recommend from verified task evidence without dispatch or credential use."""
        from buddy.integration.repository_task_selector import select_repository

        return select_repository(
            task,
            authorized_repositories=authorized_repositories,
            current_revisions=current_revisions,
            evidence_verifier=evidence_verifier,
        )

    def build_mission_payload(
        self,
        capability_id: str,
        task_id: str,
        objective: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            raise ValueError(
                "task_id contains unsupported characters or exceeds 128 characters"
            )
        if (
            not isinstance(objective, str)
            or not objective.strip()
            or len(objective) > 8000
        ):
            raise ValueError("objective must contain 1..8000 characters")
        target = self.resolve_target_repo(capability_id)
        if target is None:
            raise ValueError(
                f"capability has no approved specialist repository: {capability_id}"
            )
        if context is None:
            context = {}
        if not isinstance(context, dict):
            raise TypeError("context must be a JSON object")
        _validate_context_value(context)
        payload = {
            "schema": "dreamco.specialist_task.v1",
            "capability_id": capability_id,
            "target_repository": target,
            "task_id": task_id,
            "objective": objective,
            "context": context,
        }
        try:
            encoded = json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("mission payload must be finite JSON data") from exc
        if len(encoded) > _MAX_CONTEXT_BYTES:
            raise ValueError("mission payload exceeds the 32 KiB size limit")
        return payload

    def dispatch_workflow(
        self,
        capability_id: str,
        task_id: str,
        objective: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = self.build_mission_payload(capability_id, task_id, objective, context)
        if capability_id == "dreamco.data_science":
            return {
                "dispatched": False,
                "mode": "adapter_host_integration_pending",
                "execution_state": "NOT_EXECUTED",
                "target_repo": payload["target_repository"],
                "error": "Data Science requires the signed specialist task adapter and authenticated host controls; generic missions are not dispatched.",
            }
        if not self.allow_remote:
            return {
                "dispatched": False,
                "mode": "dry_run_not_authorized",
                "execution_state": "NOT_EXECUTED",
                "target_repo": payload["target_repository"],
                "payload": payload,
            }
        if not self.github_token:
            return {
                "dispatched": False,
                "mode": "dry_run_no_token",
                "execution_state": "NOT_EXECUTED",
                "target_repo": payload["target_repository"],
                "payload": payload,
            }
        if self.dispatch_authorizer is None:
            return {
                "dispatched": False,
                "mode": "blocked_unverified_target",
                "execution_state": "NOT_EXECUTED",
                "target_repo": payload["target_repository"],
                "payload": payload,
            }
        try:
            target_commit = self.dispatch_authorizer(
                capability_id, payload["target_repository"]
            )
        # Injected authorization failures must deny dispatch.
        except Exception:  # noqa: BLE001
            target_commit = None
        if not isinstance(target_commit, str) or not _COMMIT_SHA.fullmatch(
            target_commit
        ):
            return {
                "dispatched": False,
                "mode": "blocked_unverified_target",
                "execution_state": "NOT_EXECUTED",
                "target_repo": payload["target_repository"],
                "payload": payload,
            }
        payload["target_commit"] = target_commit
        owner, repo = payload["target_repository"].split("/", 1)
        url = f"https://api.github.com/repos/{owner}/{repo}/dispatches"
        body = json.dumps(
            {"event_type": "buddy_division_mission", "client_payload": payload},
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        if len(body) > _MAX_CONTEXT_BYTES:
            raise ValueError("dispatch envelope exceeds the 32 KiB size limit")
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.github_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": "DreamCo-Buddy-OS",
            },
        )
        try:
            with urllib.request.build_opener(_NoRedirectHandler()).open(
                request, timeout=15
            ) as response:
                accepted = response.status == 204
                return {
                    "dispatched": accepted,
                    "mode": "github_repository_dispatch",
                    "http_status": response.status,
                    "target_repo": payload["target_repository"],
                    "target_commit": target_commit,
                    "execution_state": "NOT_EXECUTED",
                    "note": (
                        "GitHub accepted the event; specialist execution and result verification are separate gates."
                        if accepted
                        else "GitHub did not confirm event acceptance."
                    ),
                }
        except urllib.error.HTTPError as exc:
            return {
                "dispatched": False,
                "mode": "github_repository_dispatch",
                "http_status": exc.code,
                "target_repo": payload["target_repository"],
                "execution_state": "NOT_EXECUTED",
                "error": "GitHub rejected the dispatch request",
            }
        except (TimeoutError, urllib.error.URLError):
            return {
                "dispatched": False,
                "mode": "github_repository_dispatch",
                "target_repo": payload["target_repository"],
                "execution_state": "NOT_EXECUTED",
                "error": "Dispatch transport failure",
            }
