"""Local-only runtime and hardware probes; never contacts remote model providers."""
from __future__ import annotations

import importlib.util
import ipaddress
import platform
import socket
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def _loopback_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("backend probe endpoint must be local HTTP without credentials")
    if parsed.hostname.lower() != "localhost":
        try:
            if not ipaddress.ip_address(parsed.hostname).is_loopback:
                raise ValueError("backend probe endpoint must be loopback-only")
        except ValueError as exc:
            if "loopback-only" in str(exc):
                raise
            raise ValueError("backend probe endpoint must use localhost or a loopback IP") from exc
    return value.rstrip("/")


def _http_probe(endpoint: str, path: str = "/health", timeout_seconds: int = 2) -> dict[str, Any]:
    url = _loopback_url(endpoint) + path
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            payload = response.read(65537)
            if len(payload) > 65536:
                return {"status": "unhealthy", "reason": "probe_response_too_large"}
            return {"status": "ready", "http_status": response.status}
    except HTTPError as exc:
        return {"status": "unhealthy", "http_status": exc.code}
    except (URLError, TimeoutError, OSError) as exc:
        return {"status": "unavailable", "error_type": type(exc).__name__}


def probe_ollama(endpoint: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    try:
        from buddy.learning.ollama_runtime import OllamaLocalRuntime
        result = OllamaLocalRuntime(endpoint, timeout_seconds=3).list_models()
        models = result.get("models", []) if isinstance(result, dict) else []
        return {"backend": "ollama", "status": "ready", "models_reported": len(models),
                "endpoint_scope": "loopback", "remote_fallback": False}
    except Exception as exc:
        return {"backend": "ollama", "status": "unavailable", "error_type": type(exc).__name__,
                "endpoint_scope": "loopback", "remote_fallback": False}


def probe_llama_cpp(endpoint: str = "http://127.0.0.1:8080") -> dict[str, Any]:
    try:
        return {"backend": "llama_cpp", **_http_probe(endpoint, "/health")}
    except ValueError as exc:
        return {"backend": "llama_cpp", "status": "blocked", "reason": str(exc)}


def probe_mlx() -> dict[str, Any]:
    supported_host = platform.system() == "Darwin" and platform.machine().lower() in {"arm64", "aarch64"}
    installed = importlib.util.find_spec("mlx") is not None
    return {"backend": "mlx", "status": "ready" if supported_host and installed else "unavailable",
            "supported_host": supported_host, "package_installed": installed,
            "serving_verified": False}


def probe_accelerators() -> dict[str, Any]:
    result: dict[str, Any] = {"cpu": {"status": "available", "architecture": platform.machine()}}
    try:
        import torch
        available = bool(torch.cuda.is_available())
        result["cuda"] = {"status": "available" if available else "unavailable",
                          "device_count": torch.cuda.device_count() if available else 0}
        result["rocm"] = {"status": "available" if available and getattr(torch.version, "hip", None) else "unavailable",
                          "hip_version": getattr(torch.version, "hip", None)}
    except Exception as exc:
        result["cuda"] = {"status": "unavailable", "error_type": type(exc).__name__}
        result["rocm"] = {"status": "unavailable", "error_type": type(exc).__name__}
    return result


def probe_local_backends(*, ollama_endpoint: str = "http://127.0.0.1:11434",
                         llama_cpp_endpoint: str = "http://127.0.0.1:8080") -> dict[str, Any]:
    """Return honest local backend and accelerator state; no model is downloaded or activated."""
    return {
        "schema": "dreamco.local_backend_probe.v1",
        "backends": {
            "ollama": probe_ollama(ollama_endpoint),
            "llama_cpp": probe_llama_cpp(llama_cpp_endpoint),
            "mlx": probe_mlx(),
            **probe_accelerators(),
        },
        "network_policy": {"remote_endpoints_probed": False, "silent_remote_fallback": False},
    }
