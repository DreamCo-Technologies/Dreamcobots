"""Fail closed on cross-origin redirects when sending GitHub API credentials."""

from __future__ import annotations

from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class GitHubOriginError(ValueError):
    """Raised when an authenticated request would leave its expected HTTPS origin."""


class SameOriginRedirectHandler(HTTPRedirectHandler):
    def __init__(self, expected_origin: str):
        if not expected_origin:
            raise GitHubOriginError("an expected GitHub API origin is required")
        self.expected_origin = expected_origin.lower()
        super().__init__()

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        original = urlsplit(req.full_url)
        target = urlsplit(newurl)
        if (
            original.scheme != "https"
            or original.netloc.lower() != self.expected_origin
            or target.scheme != "https"
            or target.netloc.lower() != self.expected_origin
        ):
            raise GitHubOriginError(
                "refusing authenticated redirect outside the expected HTTPS GitHub origin"
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def same_origin_open(req: Request, expected_origin: str, timeout: int = 45):
    """Open a request while rejecting HTTPS downgrade and cross-origin redirects."""
    return build_opener(SameOriginRedirectHandler(expected_origin)).open(
        req, timeout=timeout
    )
