"""Local-first inference adapters for Ollama and OpenAI-compatible local servers.

Remote inference is deliberately excluded. A caller must opt into a separate
approved provider route outside this module; this router never spends money.
"""
from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


class LocalModelUnavailable(RuntimeError):
    pass


def _is_loopback_host(host: str) -> bool:
    # Only IP literals are accepted. Resolving hostnames during validation
    # creates a DNS-rebinding time-of-check/time-of-use gap at request time.
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A loopback endpoint must never redirect model prompts to another host.
        return None


@dataclass(frozen=True)
class LocalModelEndpoint:
    provider: str
    base_url: str
    model: str
    timeout_seconds: float = 30.0
    enabled: bool = True

    def validate(self) -> None:
        if self.provider not in {"ollama", "openai-compatible"}:
            raise ValueError("provider must be ollama or openai-compatible")
        parsed = urllib.parse.urlparse(self.base_url)
        if parsed.scheme != "http" or not parsed.hostname or not _is_loopback_host(parsed.hostname):
            raise ValueError("local inference endpoints must use HTTP loopback addresses")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("endpoint URL must not contain credentials, query, or fragment")
        if not self.model.strip():
            raise ValueError("model is required")
        if isinstance(self.timeout_seconds, bool) or not isinstance(self.timeout_seconds, (int, float)) or not 1 <= self.timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be between 1 and 300")


class LocalModelRouter:
    def __init__(self, endpoints: Sequence[LocalModelEndpoint], *, max_response_bytes: int = 8_000_000):
        self.endpoints = tuple(endpoints)
        self.max_response_bytes = max_response_bytes
        if type(max_response_bytes) is not int or not 1024 <= max_response_bytes <= 32_000_000:
            raise ValueError("max_response_bytes outside safe bounds")
        for endpoint in self.endpoints:
            endpoint.validate()

    @staticmethod
    def _post(url: str, body: Mapping[str, Any], timeout: float, limit: int) -> dict[str, Any]:
        data = json.dumps(dict(body), ensure_ascii=False, allow_nan=False).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                         method="POST")
        try:
            opener = urllib.request.build_opener(_NoRedirect())
            with opener.open(request, timeout=timeout) as response:
                if response.status != 200:
                    raise LocalModelUnavailable(f"local_provider_http_{response.status}")
                raw = response.read(limit + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LocalModelUnavailable(type(exc).__name__) from exc
        if len(raw) > limit:
            raise LocalModelUnavailable("local_provider_response_too_large")
        try:
            result = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LocalModelUnavailable("local_provider_returned_invalid_json") from exc
        if not isinstance(result, dict):
            raise LocalModelUnavailable("local_provider_response_must_be_object")
        return result

    def generate(self, messages: Sequence[Mapping[str, str]], *,
                 temperature: float = 0.2, max_tokens: int = 2048) -> dict[str, Any]:
        if not messages:
            raise ValueError("at least one message is required")
        normalized = []
        for message in messages:
            if set(message) != {"role", "content"} or message["role"] not in {"system", "user", "assistant"}:
                raise ValueError("messages require role and content with supported roles")
            if not isinstance(message["content"], str):
                raise ValueError("message content must be text")
            normalized.append({"role": message["role"], "content": message["content"]})
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or type(max_tokens) is not int or not 0 <= temperature <= 2 or not 1 <= max_tokens <= 32768:
            raise ValueError("generation parameters outside supported bounds")

        failures = []
        for endpoint in self.endpoints:
            if not endpoint.enabled:
                continue
            base = endpoint.base_url.rstrip("/")
            try:
                if endpoint.provider == "ollama":
                    response = self._post(
                        base + "/api/chat",
                        {"model": endpoint.model, "messages": normalized, "stream": False,
                         "options": {"temperature": temperature, "num_predict": max_tokens}},
                        endpoint.timeout_seconds, self.max_response_bytes,
                    )
                    message = response.get("message")
                    text = message.get("content") if isinstance(message, dict) else None
                else:
                    response = self._post(
                        base + "/v1/chat/completions",
                        {"model": endpoint.model, "messages": normalized,
                         "temperature": temperature, "max_tokens": max_tokens, "stream": False},
                        endpoint.timeout_seconds, self.max_response_bytes,
                    )
                    choices = response.get("choices")
                    first = choices[0] if isinstance(choices, list) and choices else {}
                    message = first.get("message") if isinstance(first, dict) else None
                    text = message.get("content") if isinstance(message, dict) else None
                if not isinstance(text, str):
                    raise LocalModelUnavailable("local_provider_response_missing_text")
                return {
                    "status": "succeeded",
                    "provider": endpoint.provider,
                    "model": endpoint.model,
                    "content": text,
                    "cost_usd": 0.0,
                    "execution_scope": "local_loopback",
                }
            except LocalModelUnavailable as exc:
                failures.append({"provider": endpoint.provider, "model": endpoint.model,
                                 "error": str(exc)})
        raise LocalModelUnavailable(json.dumps({"all_local_endpoints_failed": failures}, sort_keys=True))
