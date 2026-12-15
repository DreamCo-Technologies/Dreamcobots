import os

import pytest

from media_studio.commerce.commercial_ledger import CommercialEscrowCoordinator


class FakeLedger:
    def __init__(self):
        self.tx = {}
        self.webhooks = set()
        self.payouts = []

    def reserve_escrow_transaction(self, payload, idempotency_key):
        tx_id = "tx-1"
        self.tx[tx_id] = {**payload, "tx_id": tx_id, "idempotency_key": idempotency_key}
        return self.tx[tx_id]

    def mark_escrow_captured(self, tx_id, processor_tx_id):
        self.tx[tx_id].update(status="ESCROW_HELD", processor_tx_id=processor_tx_id)
        return self.tx[tx_id]

    def mark_payment_failed(self, tx_id, reason):
        self.tx[tx_id].update(status="PAYMENT_FAILED", reason=reason)

    def mark_reconciliation_required(self, tx_id, reason):
        self.tx[tx_id].update(status="RECONCILIATION_REQUIRED", reason=reason)

    def get_transaction(self, tx_id):
        return self.tx.get(tx_id)

    def freeze_transaction(self, tx_id, status, event_id):
        self.tx[tx_id].update(status=status, event_id=event_id)
        return self.tx[tx_id]

    def mark_refunded(self, tx_id, processor_refund_id, event_id):
        self.tx[tx_id].update(status="REFUNDED", processor_refund_id=processor_refund_id)

    def webhook_event_processed(self, event_id):
        return event_id in self.webhooks

    def mark_webhook_event_processed(self, event_id, event_type):
        self.webhooks.add(event_id)

    def find_transaction_by_processor_id(self, processor_tx_id):
        return next((tx for tx in self.tx.values() if tx.get("processor_tx_id") == processor_tx_id), None)

    def list_matured_pending_payouts(self, current_time):
        return self.payouts

    def mark_payout_paid(self, payout_id, processor_payout_id):
        for item in self.payouts:
            if item["payout_id"] == payout_id:
                item["status"] = "PAID"

    def mark_transaction_released(self, tx_id):
        self.tx[tx_id]["status"] = "RELEASED"


class FakeGateway:
    def capture_payment(self, payer_uid, amount_cents, idempotency_key):
        return "processor-tx-1"

    def refund_payment(self, processor_tx_id, amount_cents, idempotency_key):
        return "processor-refund-1"

    def transfer_payout(self, recipient_uid, amount_cents, idempotency_key):
        return "processor-payout-1"


class FakeWebhookVerifier:
    def verify_and_parse(self, raw_body, signature):
        assert signature == "verified-signature"
        return {"id": "evt-1", "type": "charge.refunded",
                "data": {"processor_tx_id": "processor-tx-1", "processor_refund_id": "processor-refund-1"}}


def test_commercial_escrow_requires_flag_and_live_adapters(monkeypatch):
    ledger = FakeLedger()
    gateway = FakeGateway()
    coordinator = CommercialEscrowCoordinator(ledger, gateway)
    monkeypatch.delenv("COMMERCIAL_LICENSING_ENABLED", raising=False)
    with pytest.raises(PermissionError):
        coordinator.record_transaction(
            tx_type="LICENSE_PURCHASE", payer_uid="buyer", creator_uid="creator",
            rights_owner_uid="owner", gross_cents=10000, royalty_bps=1500,
            idempotency_key="idem-1",
        )
    with pytest.raises(RuntimeError):
        CommercialEscrowCoordinator(ledger, None)


def test_commercial_escrow_captures_and_records_exact_basis_point_split(monkeypatch):
    monkeypatch.setenv("COMMERCIAL_LICENSING_ENABLED", "true")
    ledger = FakeLedger()
    coordinator = CommercialEscrowCoordinator(ledger, FakeGateway())
    result = coordinator.record_transaction(
        tx_type="LICENSE_PURCHASE", payer_uid="buyer", creator_uid="creator",
        rights_owner_uid="owner", gross_cents=10000, royalty_bps=1500,
        platform_fee_bps=1000, idempotency_key="idem-1",
    )
    assert result["status"] == "ESCROW_HELD"
    assert result["platform_fee_cents"] == 1000
    assert result["royalty_cents"] == 1350
    assert result["creator_net_cents"] == 7650


def test_refund_webhook_freezes_and_revokes_license(monkeypatch):
    monkeypatch.setenv("COMMERCIAL_LICENSING_ENABLED", "true")
    ledger = FakeLedger()
    statuses = []
    coordinator = CommercialEscrowCoordinator(
        ledger, FakeGateway(), FakeWebhookVerifier(),
        license_status_updater=lambda license_id, status: statuses.append((license_id, status)),
    )
    coordinator.record_transaction(
        tx_type="LICENSE_PURCHASE", payer_uid="buyer", creator_uid="creator",
        rights_owner_uid="owner", gross_cents=10000, royalty_bps=0,
        idempotency_key="idem-1", license_id="lic-1",
    )
    result = coordinator.handle_webhook(b"{}", "verified-signature")
    assert result["status"] == "REFUNDED"
    assert statuses == [("lic-1", "REVOKED")]
    assert coordinator.handle_webhook(b"{}", "verified-signature")["status"] == "DUPLICATE_IGNORED"
