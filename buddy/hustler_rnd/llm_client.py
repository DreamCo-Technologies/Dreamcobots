"""JSON-mode facade over DreamCo's governed model adapters.

Paid provider calls reuse existing allowlists and require per-request approval IDs.
Ollama is restricted to loopback and an explicit model allowlist.
"""
from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class LLMClientError(RuntimeError):
    pass


def complete_json(provider: str, model: str, messages: list[dict[str, str]], *,
                  paid_approval_id: str = "", max_tokens: int = 1200,
                  timeout_seconds: int = 30, data_classification: str = "public") -> dict[str, Any]:
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or not 1 <= max_tokens <= 8192:
        raise LLMClientError("max_tokens_out_of_range")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 120:
        raise LLMClientError("timeout_out_of_range")
    if not isinstance(messages, list) or not messages or len(messages) > 100:
        raise LLMClientError("messages_must_contain_1_to_100_items")
    if any(not isinstance(item, dict) or item.get("role") not in {"system", "user", "assistant"}
           or not isinstance(item.get("content"), str) or not item["content"].strip()
           for item in messages):
        raise LLMClientError("invalid_message_shape")
    if data_classification != "public":
        raise LLMClientError("only_public_data_allowed_by_hustler_rnd_facade")
    if provider not in {"openai", "anthropic", "ollama"}:
        raise LLMClientError("provider_not_supported_by_hustler_rnd_facade")
    # Research synthesis is public-source-only until a host supplies an explicit data-classification contract.
    if any(len(item["content"]) > 100000 for item in messages):
        raise LLMClientError("message_content_too_large")
    if provider == "openai":
        from buddy.models.provider_runtime import chat_completion
        result = chat_completion(provider, model, messages, paid_approval_id=paid_approval_id,
                                 max_tokens=max_tokens, timeout_seconds=timeout_seconds,
                                 data_classification="public")
        text = result["response_text"]
    elif provider == "anthropic":
        from buddy.models.native_provider_runtime import anthropic_messages
        allowed = [x.strip() for x in os.environ.get("DREAMCO_ANTHROPIC_ALLOWED_MODELS", "").split(",") if x.strip()]
        system_text = "\\n".join(item["content"] for item in messages if item["role"] == "system")
        anthropic_messages_list = [item for item in messages if item["role"] != "system"]
        if not anthropic_messages_list:
            raise LLMClientError("anthropic_requires_at_least_one_user_or_assistant_message")
        result = anthropic_messages(model, anthropic_messages_list, allowed_models=allowed,
                                    paid_approval_id=paid_approval_id, max_tokens=max_tokens,
                                    timeout_seconds=timeout_seconds, system=system_text)
        text = result["response_text"]
    elif provider == "ollama":
        allowed = [x.strip() for x in os.environ.get("BUDDY_OLLAMA_ALLOWED_MODELS", "").split(",") if x.strip()]
        if not allowed or model not in allowed:
            raise LLMClientError("ollama_model_not_owner_allowlisted")
        if not isinstance(model, str) or len(model) > 180:
            raise LLMClientError("invalid_model_id")
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise LLMClientError("ollama_redirect_rejected")
        endpoint = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        parsed_endpoint = urlparse(endpoint)
        if parsed_endpoint.scheme != "http" or parsed_endpoint.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed_endpoint.username or parsed_endpoint.password:
            raise LLMClientError("ollama_endpoint_must_be_loopback")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 120:
            raise LLMClientError("timeout_out_of_range")
        if not isinstance(messages, list) or not messages or len(messages) > 100:
            raise LLMClientError("messages_must_contain_1_to_100_items")
        if any(not isinstance(m, dict) or m.get("role") not in {"system", "user", "assistant"} or not isinstance(m.get("content"), str) or not m["content"].strip() for m in messages):
            raise LLMClientError("invalid_message_shape")
        body = json.dumps({"model": model, "messages": messages, "stream": False, "format": "json"}).encode()
        request = Request(endpoint + "/api/chat", data=body, method="POST",
                          headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with build_opener(NoRedirect()).open(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
            text = payload["message"]["content"]
        except Exception as exc:
            raise LLMClientError("ollama_request_failed:" + type(exc).__name__) from None
        result = {"status": "COMPLETED", "provider_id": "ollama", "model": model,
                  "credentials_emitted": False, "paid_approval_id": None}
    else:
        raise LLMClientError("provider_not_supported_by_hustler_rnd_facade")
    try:
        parsed = json.loads(text)
    except (TypeError, json.JSONDecodeError):
        raise LLMClientError("provider_output_not_valid_json") from None
    if not isinstance(parsed, dict):
        raise LLMClientError("provider_json_must_be_an_object")
    return {"result": parsed, "provider": result.get("provider_id", provider),
            "model": result.get("model", model), "status": result.get("status", "UNKNOWN"),
            "credentials_emitted": False, "raw_response_persisted": False}
