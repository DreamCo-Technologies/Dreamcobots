"""Approval-aware omnichannel notification delivery adapters."""
from __future__ import annotations

from typing import Any, Callable, Mapping, Protocol


class NotificationBlocked(PermissionError):
    pass


class NotificationAdapter(Protocol):
    def send(self, recipient: str, message: str, metadata: Mapping[str, Any]) -> Mapping[str, Any]: ...


ApprovalVerifier = Callable[[Mapping[str, Any], Mapping[str, Any]], bool]


class NotificationGateway:
    """Dispatch through registered channels with cryptographically verified approval.

    The verifier is an integration boundary to the canonical signed-approval
    service. It must validate signature, owner, action, recipient, expiry and
    one-use consumption. A caller-supplied boolean is never an approval.
    """

    def __init__(self, adapters: Mapping[str, NotificationAdapter], *,
                 policy: Callable[[str, Mapping[str, Any]], str],
                 approval_verifier: ApprovalVerifier | None = None) -> None:
        self.adapters = dict(adapters)
        self.policy = policy
        self.approval_verifier = approval_verifier

    def deliver(self, channel: str, recipient: str, message: str, *,
                approval_record: Mapping[str, Any] | None = None,
                metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if channel not in self.adapters:
            raise NotificationBlocked("notification_channel_not_connected")
        if not isinstance(recipient, str) or not recipient.strip() or not isinstance(message, str) or not message.strip() or len(message) > 10000:
            raise ValueError("recipient and message are required; message limit is 10000 characters")
        context = {"channel": channel, "recipient": recipient, "metadata": dict(metadata or {})}
        decision = self.policy("notification:" + channel, context)
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise NotificationBlocked("invalid_notification_policy")
        if decision == "BLOCK":
            raise NotificationBlocked("notification_blocked_by_policy")
        if decision == "REQUIRE_APPROVAL":
            if approval_record is None:
                return {"status": "awaiting_approval", "sent": False, "channel": channel}
            if self.approval_verifier is None:
                raise NotificationBlocked("signed_approval_verifier_not_configured")
            try:
                verified = self.approval_verifier(approval_record, {
                    "action": "notification:" + channel,
                    **context,
                })
            except Exception as exc:
                raise NotificationBlocked("approval_verification_failed") from exc
            if verified is not True:
                raise NotificationBlocked("signed_approval_invalid_or_replayed")
        elif approval_record is not None:
            raise NotificationBlocked("unexpected_approval_record_for_auto_allow")
        result = self.adapters[channel].send(recipient, message, context)
        if not isinstance(result, Mapping) or result.get("accepted") is not True:
            raise NotificationBlocked("notification_delivery_not_confirmed")
        return {"status": "accepted_by_channel", "sent": True, "channel": channel,
                "receipt": dict(result)}
