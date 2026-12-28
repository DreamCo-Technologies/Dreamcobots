"""Money OS-backed escrow coordinator; this module owns no payment ledger.

All durable transaction state, webhook idempotency, and payout receipts are
delegated to the canonical Money OS ledger. A real payment gateway is mandatory;
there are no simulated capture, refund, or payout identifiers.
"""
from __future__ import annotations

import os
from typing import Protocol


class PaymentGatewayProtocol(Protocol):
    def capture_payment(self, payer_uid: str, amount_cents: int, idempotency_key: str) -> str: ...
    def refund_payment(self, processor_tx_id: str, amount_cents: int, idempotency_key: str) -> str: ...
    def transfer_payout(self, recipient_uid: str, amount_cents: int, idempotency_key: str) -> str: ...


class MoneyOSEscrowLedgerProtocol(Protocol):
    def reserve_escrow_transaction(self, payload: dict, idempotency_key: str) -> dict: ...
    def mark_escrow_captured(self, tx_id: str, processor_tx_id: str) -> dict: ...
    def mark_payment_failed(self, tx_id: str, reason: str) -> None: ...
    def mark_reconciliation_required(self, tx_id: str, reason: str) -> None: ...
    def get_transaction(self, tx_id: str) -> dict | None: ...
    def freeze_transaction(self, tx_id: str, status: str, event_id: str) -> dict: ...
    def mark_refunded(self, tx_id: str, processor_refund_id: str, event_id: str) -> None: ...
    def webhook_event_processed(self, event_id: str) -> bool: ...
    def mark_webhook_event_processed(self, event_id: str, event_type: str) -> None: ...
    def find_transaction_by_processor_id(self, processor_tx_id: str) -> dict | None: ...
    def list_matured_pending_payouts(self, current_time: float) -> list[dict]: ...
    def mark_payout_paid(self, payout_id: str, processor_payout_id: str) -> None: ...
    def mark_transaction_released(self, tx_id: str) -> None: ...


class PaymentWebhookVerifier(Protocol):
    def verify_and_parse(self, raw_body: bytes, signature: str) -> dict: ...


class CommercialEscrowCoordinator:
    """Orchestrates capture/escrow/refund/payout with Money OS as system of record."""

    def __init__(self, ledger: MoneyOSEscrowLedgerProtocol,
                 gateway: PaymentGatewayProtocol,
                 webhook_verifier: PaymentWebhookVerifier | None = None,
                 license_status_updater=None):
        if ledger is None or gateway is None:
            raise RuntimeError("FAIL-CLOSED: canonical Money OS ledger and live payment gateway are required.")
        self.ledger = ledger
        self.gateway = gateway
        self.webhook_verifier = webhook_verifier
        self.license_status_updater = license_status_updater

    @staticmethod
    def _require_commercial_enabled() -> None:
        if os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise PermissionError("BLOCKED: COMMERCIAL_LICENSING_ENABLED is false.")

    def record_transaction(self, *, tx_type: str, payer_uid: str, creator_uid: str,
                           rights_owner_uid: str, gross_cents: int, royalty_bps: int,
                           idempotency_key: str, platform_fee_bps: int = 1000,
                           escrow_hold_seconds: int = 604800,
                           license_id: str | None = None) -> dict:
        self._require_commercial_enabled()
        if not all((tx_type, payer_uid, creator_uid, rights_owner_uid, idempotency_key)):
            raise ValueError("Transaction type, parties, and idempotency key are required.")
        if gross_cents <= 0 or escrow_hold_seconds < 0:
            raise ValueError("Gross amount must be positive and escrow hold cannot be negative.")
        if not 0 <= platform_fee_bps <= 10000 or not 0 <= royalty_bps <= 10000:
            raise ValueError("Fee and royalty rates must be between 0 and 10,000 basis points.")
        if platform_fee_bps + royalty_bps > 10000:
            raise ValueError("Platform fee plus rights-owner royalty cannot exceed gross revenue.")
        platform_fee = gross_cents * platform_fee_bps // 10000
        distributable = gross_cents - platform_fee
        royalty = distributable * royalty_bps // 10000
        creator_net = distributable - royalty
        payload = {
            "tx_type": tx_type, "payer_uid": payer_uid, "creator_uid": creator_uid,
            "rights_owner_uid": rights_owner_uid, "gross_cents": gross_cents,
            "platform_fee_cents": platform_fee, "royalty_cents": royalty,
            "creator_net_cents": creator_net, "license_id": license_id,
            "escrow_hold_seconds": escrow_hold_seconds, "status": "PAYMENT_PENDING",
        }
        reserved = self.ledger.reserve_escrow_transaction(payload, idempotency_key)
        tx_id = reserved.get("tx_id")
        if not tx_id:
            raise RuntimeError("Money OS did not return a durable transaction ID.")
        if reserved.get("status") in {"ESCROW_HELD", "RELEASED"}:
            return reserved
        processor_tx_id = self.gateway.capture_payment(payer_uid, gross_cents, idempotency_key)
        if not processor_tx_id:
            self.ledger.mark_reconciliation_required(
                tx_id, "payment capture response did not include a processor transaction ID; settlement state is unknown"
            )
            raise RuntimeError("PAYMENT_RECONCILIATION_REQUIRED: capture result has no processor transaction ID.")
        try:
            return self.ledger.mark_escrow_captured(tx_id, processor_tx_id)
        except Exception as exc:
            try:
                self.gateway.refund_payment(processor_tx_id, gross_cents, idempotency_key + ":capture-reconcile")
            except Exception as refund_exc:
                self.ledger.mark_reconciliation_required(
                    tx_id, f"capture succeeded but escrow commit and compensating refund failed: {type(refund_exc).__name__}"
                )
                raise RuntimeError("PAYMENT_RECONCILIATION_REQUIRED: funds captured; escrow/refund reconciliation failed.") from exc
            self.ledger.mark_payment_failed(tx_id, "escrow commit failed; captured payment was refunded")
            raise RuntimeError("Escrow commit failed; captured payment was refunded.") from exc

    def handle_webhook(self, raw_body: bytes, signature: str) -> dict:
        if self.webhook_verifier is None:
            raise RuntimeError("FAIL-CLOSED: verified payment webhook adapter is not configured.")
        event = self.webhook_verifier.verify_and_parse(raw_body, signature)
        event_id = str(event.get("id", ""))
        event_type = str(event.get("type", ""))
        if not event_id or event_type not in {"charge.refunded", "charge.dispute.created"}:
            raise ValueError("Unsupported or incomplete payment webhook event.")
        processor_tx_id = str((event.get("data") or {}).get("processor_tx_id", ""))
        tx = self.ledger.find_transaction_by_processor_id(processor_tx_id)
        if not tx:
            raise KeyError("Verified webhook references an unknown processor transaction.")
        if self.ledger.webhook_event_processed(event_id):
            return {"status": "DUPLICATE_IGNORED", "event_id": event_id}
        tx_id = tx["tx_id"]
        refund = event_type == "charge.refunded"
        status = "REFUNDED" if refund else "FROZEN_DISPUTE"
        license_id = tx.get("license_id")
        if license_id and self.license_status_updater is None:
            raise RuntimeError("FAIL-CLOSED: license revocation/freeze adapter is required for licensed transactions.")
        self.ledger.freeze_transaction(tx_id, status, event_id)
        if refund:
            # A charge.refunded event reports a refund already executed by the processor.
            # Never issue a second refund from its webhook handler.
            refund_id = str((event.get("data") or {}).get("processor_refund_id", ""))
            if not refund_id:
                raise ValueError("Verified refund webhook is missing its processor refund ID.")
            self.ledger.mark_refunded(tx_id, refund_id, event_id)
        if license_id:
            self.license_status_updater(license_id, "REVOKED" if refund else "FROZEN_DISPUTE")
        self.ledger.mark_webhook_event_processed(event_id, event_type)
        return {"tx_id": tx_id, "status": status, "event_id": event_id}

    def release_matured_payouts(self, current_time: float) -> list[dict]:
        released = []
        for payout in self.ledger.list_matured_pending_payouts(current_time):
            payout_id = str(payout["payout_id"])
            processor_id = self.gateway.transfer_payout(
                str(payout["recipient_uid"]), int(payout["amount_cents"]), payout_id
            )
            if not processor_id:
                raise RuntimeError("Payment gateway returned no payout receipt; payout remains pending.")
            self.ledger.mark_payout_paid(payout_id, processor_id)
            released.append({"payout_id": payout_id, "processor_payout_id": processor_id})
        for tx_id in sorted({str(item["tx_id"]) for item in released}):
            self.ledger.mark_transaction_released(tx_id)
        return released
