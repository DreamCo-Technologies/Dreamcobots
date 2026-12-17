"""Approval-aware omnichannel notification delivery through Buddy's governed engine."""
from __future__ import annotations

from typing import Any, Callable, Mapping


class NotificationBlocked(PermissionError):
    pass


class NotificationGateway:
    """Never sends directly; every notification dispatch uses MasterFrontierEngine."""

    def __init__(self, connected_channels: set[str] | frozenset[str], *,
                 policy: Callable[[str, Mapping[str, Any]], str],
                 governed_engine: Any) -> None:
        self.connected_channels = frozenset(connected_channels)
        self.policy = policy
        self.governed_engine = governed_engine
        if not callable(getattr(governed_engine, "run", None)):
            raise ValueError("canonical governed execution engine is required")

    def deliver(self, channel: str, recipient: str, message: str, *,
                approval_record: Mapping[str, Any] | None = None,
                metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if channel not in self.connected_channels:
            raise NotificationBlocked("notification_channel_not_connected")
        if not isinstance(recipient, str) or not recipient.strip() or not isinstance(message, str) or not message.strip() or len(message) > 10000:
            raise ValueError("recipient and message are required; message limit is 10000 characters")
        context = {"channel": channel, "recipient": recipient, "metadata": dict(metadata or {})}
        decision = self.policy("notification:" + channel, context)
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise NotificationBlocked("invalid_notification_policy")
        if decision == "BLOCK":
            raise NotificationBlocked("notification_blocked_by_policy")
        # Notifications are external side effects. Even AUTO_ALLOW must be bound
        # to the canonical engine's signed, scoped, one-use approval contract.
        if approval_record is None:
            return {"status": "awaiting_approval", "sent": False, "channel": channel}
        receipt = self.governed_engine.run(
            "notification:" + channel,
            {"recipient": recipient, "message": message, "metadata": dict(metadata or {})},
            approval_record=approval_record,
        )
        if not isinstance(receipt, Mapping) or receipt.get("status") != "VERIFIED":
            raise NotificationBlocked("governed_notification_execution_not_verified")
        outputs = receipt.get("outputs")
        if not isinstance(outputs, Mapping) or outputs.get("accepted") is not True:
            raise NotificationBlocked("notification_delivery_not_confirmed")
        return {"status": "accepted_by_channel", "sent": True, "channel": channel,
                "receipt_sha256": receipt.get("receipt_sha256"),
                "delivery_receipt": dict(outputs)}
