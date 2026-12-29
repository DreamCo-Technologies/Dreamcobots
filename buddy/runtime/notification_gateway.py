"""Approval-aware omnichannel notifications using Buddy's signed one-use ApprovalGate."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from typing import Any, Protocol


class NotificationBlocked(PermissionError):
    pass


class NotificationAdapter(Protocol):
    def send(
        self, recipient: str, message: str, metadata: Mapping[str, Any]
    ) -> Mapping[str, Any]: ...


def _sha256_json(value: Any) -> str:
    canonical = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class NotificationGateway:
    """Dispatches through registered adapters only after signed one-use approval."""

    def __init__(
        self,
        adapters: Mapping[str, NotificationAdapter],
        *,
        policy: Callable[[str, Mapping[str, Any]], str],
        approval_gate: Any,
        principal_id: str,
        commit_sha: str,
    ) -> None:
        self.adapters = dict(adapters)
        self.policy = policy
        self.approval_gate = approval_gate
        self.principal_id = principal_id
        self.commit_sha = commit_sha
        if not callable(getattr(approval_gate, "verify_and_consume", None)):
            raise TypeError("canonical signed ApprovalGate is required")
        if (
            not isinstance(principal_id, str)
            or not principal_id.strip()
            or not isinstance(commit_sha, str)
            or not re.fullmatch(r"[0-9a-f]{40}", commit_sha)
        ):
            raise ValueError(
                "authenticated principal and full lowercase commit SHA are required"
            )

    def deliver(
        self,
        channel: str,
        recipient: str,
        message: str,
        *,
        approval_record: Mapping[str, Any] | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        adapter = self.adapters.get(channel)
        if adapter is None or not callable(getattr(adapter, "send", None)):
            raise NotificationBlocked("notification_channel_not_connected")
        if (
            not isinstance(recipient, str)
            or not recipient.strip()
            or not isinstance(message, str)
            or not message.strip()
            or len(message) > 10000
        ):
            raise ValueError(
                "recipient and message are required; message limit is 10000 characters"
            )
        safe_metadata = dict(metadata or {})
        inputs = {
            "channel": channel,
            "recipient": recipient,
            "message": message,
            "metadata": safe_metadata,
        }
        decision = self.policy(
            "notification:" + channel,
            {
                "channel": channel,
                "recipient": recipient,
                "metadata": safe_metadata,
            },
        )
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise NotificationBlocked("invalid_notification_policy")
        if decision == "BLOCK":
            raise NotificationBlocked("notification_blocked_by_policy")
        # A notification is an external effect: even AUTO_ALLOW must be bound to
        # an authenticated, scoped, expiring, one-use signed approval record.
        if approval_record is None:
            return {"status": "awaiting_approval", "sent": False, "channel": channel}
        inputs_hash = _sha256_json({"objective": "notification_send", "inputs": inputs})
        try:
            self.approval_gate.verify_and_consume(
                approval_record,
                principal_id=self.principal_id,
                capability_id="dreamco.notification_send",
                inputs_hash=inputs_hash,
                commit_sha=self.commit_sha,
                required_scope="external:notification_send",
            )
        except PermissionError as exc:
            # Preserve the gateway's public blocked-action contract, never call
            # a channel adapter when approval verification or consumption fails.
            raise NotificationBlocked("notification_approval_rejected") from exc
        result = adapter.send(recipient, message, safe_metadata)
        if not isinstance(result, Mapping) or result.get("accepted") is not True:
            raise NotificationBlocked("notification_delivery_not_confirmed")
        return {
            "status": "accepted_by_channel",
            "sent": True,
            "channel": channel,
            "delivery_receipt": dict(result),
            "approval_consumed": True,
        }
