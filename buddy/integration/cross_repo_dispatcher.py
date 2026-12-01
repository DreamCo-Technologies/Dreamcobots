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


DIVISION_TO_SPECIALIST_REPO = {
    "17_dream_software": "DreamCo-Technologies/dreamco-rust-runtime",
    "18_dream_robotics": "DreamCo-Technologies/dreamco-robotics",
    "19_dream_artificial_intelligence": "DreamCo-Technologies/dreamco-cpp-inference",
    "20_dream_data_science": "DreamCo-Technologies/dreamco-data-science",
    "21_dream_cybersecurity": "DreamCo-Technologies/dreamco-security-engineering",
    "28_dream_manufacturing": "DreamCo-Technologies/dreamco-industrial-automation",
    "34_dream_communication": "DreamCo-Technologies/dreamco-language-labs",
    "37_dream_gaming": "DreamCo-Technologies/dreamco-game-simulation",
    "15_dream_engineering": "DreamCo-Technologies/dreamco-c-embedded",
    "16_dream_technology": "DreamCo-Technologies/dreamco-go-cloud",
    "39_dream_design": "DreamCo-Technologies/dreamco-swift-platform",
    "06_dream_commerce": "DreamCo-Technologies/dreamco-kotlin-android",
    "58_dream_operations": "DreamCo-Technologies/dreamco-devops-infrastructure",
    "64_dream_resource": "DreamCo-Technologies/dreamco-gpu-compute",
}
_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class CrossRepoMCPDispatcher:
    def __init__(self, github_token: str | None = None, *, allow_remote: bool = False) -> None:
        self.github_token = github_token or os.getenv("DREAMCO_DISPATCH_TOKEN")
        self.allow_remote = allow_remote

    def resolve_target_repo(self, division_id: str) -> str | None:
        return DIVISION_TO_SPECIALIST_REPO.get(division_id)

    def build_mission_payload(self, division_id: str, task_id: str, objective: str,
                              context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not _TASK_ID.fullmatch(task_id):
            raise ValueError("task_id contains unsupported characters or exceeds 128 characters")
        if not objective.strip() or len(objective) > 8000:
            raise ValueError("objective must contain 1..8000 characters")
        target = self.resolve_target_repo(division_id)
        if target is None:
            raise ValueError(f"division has no approved specialist repository: {division_id}")
        return {
            "source_division": division_id,
            "target_repository": target,
            "task_id": task_id,
            "objective": objective,
            "context": context or {},
        }

    def dispatch_workflow(self, division_id: str, task_id: str, objective: str,
                          context: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = self.build_mission_payload(division_id, task_id, objective, context)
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
