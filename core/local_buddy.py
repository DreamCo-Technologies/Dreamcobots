"""Local-only Buddy helper with an optional loopback Ollama daemon."""
from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
from typing import Any, Callable
from urllib import request as urlrequest
from urllib.error import URLError
from urllib.parse import urlsplit


class LocalBuddy:
    def __init__(self, ollama_url: str | None = None, model: str | None = None,
                 workspace_dir: str | Path = ".") -> None:
        self.ollama_url = (ollama_url or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model = model or os.getenv("LOCAL_LLM_MODEL", "llama3.2:3b")
        self.workspace_dir = Path(workspace_dir).resolve()
        self.offline_mode = os.getenv("OFFLINE_MODE", "0").strip().lower() in {"1", "true", "yes", "on"}
        self._validate_local_endpoint()

    def _validate_local_endpoint(self) -> None:
        parsed = urlsplit(self.ollama_url)
        if parsed.scheme != "http" or parsed.hostname is None:
            raise ValueError("Ollama must use an HTTP loopback address")
        host = parsed.hostname.lower()
        if host != "localhost":
            try:
                if not ipaddress.ip_address(host).is_loopback:
                    raise ValueError("Ollama endpoint must resolve to a loopback IP")
            except ValueError as exc:
                if "does not appear to be an IPv4 or IPv6 address" not in str(exc):
                    raise
                raise ValueError("Ollama hostname must be localhost or a loopback IP") from exc
        if parsed.username or parsed.password:
            raise ValueError("Credentials are not allowed in the local Ollama URL")

    def is_ollama_available(self, timeout: float = 0.5) -> bool:
        if self.offline_mode:
            # OFFLINE_MODE allows localhost Ollama only when explicitly opted in.
            if os.getenv("OFFLINE_ALLOW_OLLAMA", "0").strip().lower() not in {"1", "true", "yes", "on"}:
                return False
        try:
            req = urlrequest.Request(f"{self.ollama_url}/api/tags", headers={"Accept": "application/json"})
            with urlrequest.urlopen(req, timeout=timeout) as response:
                return 200 <= response.status < 300
        except (URLError, OSError, TimeoutError):
            return False

    def ask_local_llm(self, prompt: str, fallback: Callable[[str], str] | None = None,
                      timeout: float = 30.0) -> str:
        if self.is_ollama_available():
            payload = json.dumps({"model": self.model, "prompt": prompt, "stream": False}).encode()
            req = urlrequest.Request(f"{self.ollama_url}/api/generate", data=payload,
                                     headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urlrequest.urlopen(req, timeout=timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    return str(data.get("response", "")).strip()
            except (URLError, OSError, TimeoutError, json.JSONDecodeError):
                pass
        if fallback is not None:
            return fallback(prompt)
        return f"[OFFLINE-LOCAL] No local model available; prompt retained for local processing ({len(prompt)} chars)."

    def _resolve(self, relative_path: str | Path) -> Path:
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise ValueError("Only workspace-relative paths are allowed")
        target = (self.workspace_dir / candidate).resolve()
        if target != self.workspace_dir and self.workspace_dir not in target.parents:
            raise ValueError(f"Path escapes workspace: {relative_path}")
        return target

    def read_local_json(self, relative_path: str | Path) -> Any:
        return json.loads(self._resolve(relative_path).read_text(encoding="utf-8"))

    def write_local_json(self, relative_path: str | Path, payload: Any) -> Path:
        target = self._resolve(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(target)
        return target
