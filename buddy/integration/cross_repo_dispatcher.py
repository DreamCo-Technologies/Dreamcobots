"""Opt-in GitHub repository_dispatch client for the DreamCo specialist fleet.

Remote dispatch is disabled unless a token is present and the caller explicitly
sets allow_remote=True. Only the reviewed allowlist below can receive missions.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


CAPABILITY_TO_SPECIALIST_REPO = {
    "runtime.rust.task_lifecycle": "DreamCo-Technologies/dreamco-rust-runtime",
    "inference.cpp.cpu_primitives": "DreamCo-Technologies/dreamco-cpp-inference",
    "embedded.c.ring_buffer": "DreamCo-Technologies/dreamco-c-embedded",
    "apple.swift.device_safety": "DreamCo-Technologies/dreamco-swift-platform",
    "android.kotlin.device_policy": "DreamCo-Technologies/dreamco-kotlin-android",
    "cloud.go.health_api": "DreamCo-Technologies/dreamco-go-cloud",
    "dreamco.data_science": "DreamCo-Technologies/dreamco-data-science",
    "robotics.python.kinematics_simulation": "DreamCo-Technologies/dreamco-robotics",
    "gpu.python.backend_selection": "DreamCo-Technologies/dreamco-gpu-compute",
    "devops.python.release_guardrails": "DreamCo-Technologies/dreamco-devops-infrastructure",
    "security.python.secret_redaction": "DreamCo-Technologies/dreamco-security-engineering",
    "industrial.python.plc_interlocks": "DreamCo-Technologies/dreamco-industrial-automation",
    "games.python.fixed_step_world": "DreamCo-Technologies/dreamco-game-simulation",
    "language.python.safe_expression_eval": "DreamCo-Technologies/dreamco-language-labs",
}
_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class CrossRepoMCPDispatcher:
    def __init__(self, github_token: str | None = None, *, allow_remote: bool = False) -> None:
        self.github_token = github_token or os.getenv("DREAMCO_DISPATCH_TOKEN")
        self.allow_remote = allow_remote

    def resolve_target_repo(self, capability_id: str) -> str | None:
        return CAPABILITY_TO_SPECIALIST_REPO.get(capability_id)

    def build_mission_payload(self, capability_id: str, task_id: str, objective: str,
                              context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not _TASK_ID.fullmatch(task_id):
            raise ValueError("task_id contains unsupported characters or exceeds 128 characters")
        if not objective.strip() or len(objective) > 8000:
            raise ValueError("objective must contain 1..8000 characters")
        target = self.resolve_target_repo(capability_id)
        if target is None:
            raise ValueError(f"capability has no approved specialist repository: {capability_id}")
        return {
            "capability_id": capability_id,
            "target_repository": target,
            "task_id": task_id,
            "objective": objective,
            "context": context or {},
        }

    def dispatch_workflow(self, capability_id: str, task_id: str, objective: str,
                          context: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = self.build_mission_payload(capability_id, task_id, objective, context)
        if capability_id == "dreamco.data_science":
            return {"dispatched": False, "mode": "adapter_host_integration_pending",
                    "target_repo": payload["target_repository"],
                    "error": "Data Science requires the signed specialist task adapter and authenticated host controls; generic missions are not dispatched."}
        if not self.allow_remote:
            return {"dispatched": False, "mode": "dry_run_not_authorized", "target_repo": payload["target_repository"], "payload": payload}
        if not self.github_token:
            return {"dispatched": False, "mode": "dry_run_no_token", "target_repo": payload["target_repository"], "payload": payload}
        owner, repo = payload["target_repository"].split("/", 1)
        url = f"https://api.github.com/repos/{owner}/{repo}/dispatches"
        body = json.dumps({"event_type": "buddy_division_mission", "client_payload": payload}).encode("utf-8")
        request = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {self.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "DreamCo-Buddy-OS",
        })
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return {"dispatched": response.status == 204, "mode": "github_repository_dispatch",
                        "http_status": response.status, "target_repo": payload["target_repository"]}
        except urllib.error.HTTPError as exc:
            # Do not return request headers, token, or response bodies that may contain secrets.
            return {"dispatched": False, "mode": "github_repository_dispatch",
                    "http_status": exc.code, "target_repo": payload["target_repository"],
                    "error": "GitHub rejected the dispatch request"}
        except (TimeoutError, urllib.error.URLError):
            return {"dispatched": False, "mode": "github_repository_dispatch",
                    "target_repo": payload["target_repository"], "error": "Dispatch transport failure"}
