"""Approval-aware omnichannel notification delivery adapters."""
from __future__ import annotations

from typing import Any, Callable, Mapping, Protocol


class NotificationBlocked(PermissionError):
    pass


class NotificationAdapter(Protocol):
    def send(self, recipient: str, message: str, metadata: Mapping[str, Any]) -> Mapping[str, Any]: ...


class NotificationGateway:
    """Dispatches only through explicitly registered channels and policy-approved actions."""

    def __init__(self, adapters: Mapping[str, NotificationAdapter], *,
                 policy: Callable[[str, Mapping[str, Any]], str]) -> None:
        self.adapters = dict(adapters)
        self.policy = policy

    def deliver(self, channel: str, recipient: str, message: str, *,
                owner_approved: bool = False, metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if channel not in self.adapters:
            raise NotificationBlocked("notification_channel_not_connected")
        if not recipient.strip() or not message.strip() or len(message) > 10000:
            raise ValueError("recipient and message are required; message limit is 10000 characters")
        context = {"channel": channel, "recipient": recipient, "metadata": dict(metadata or {})}
        decision = self.policy("notification:" + channel, context)
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise NotificationBlocked("invalid_notification_policy")
        if decision == "BLOCK":
            raise NotificationBlocked("notification_blocked_by_policy")
        if decision == "REQUIRE_APPROVAL" and not owner_approved:
            return {"status": "awaiting_approval", "sent": False, "channel": channel}
        if not owner_approved and decision != "AUTO_ALLOW":
            raise NotificationBlocked("owner_approval_required")
        result = self.adapters[channel].send(recipient, message, context)
        if not isinstance(result, Mapping) or result.get("accepted") is not True:
            raise NotificationBlocked("notification_delivery_not_confirmed")
        return {"status": "accepted_by_channel", "sent": True, "channel": channel,
                "receipt": dict(result)}
