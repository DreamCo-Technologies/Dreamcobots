"""Strict adapter from Buddy's authenticated identity service to rights checks."""
from __future__ import annotations

from typing import Protocol


class BuddyIdentityClient(Protocol):
    def fetch_user_identity(self, buddy_uid: str) -> dict | None: ...


class ProductionIdentityAdapter:
    """No cached or client-asserted identity is accepted for rights authorization."""

    def __init__(self, identity_client: BuddyIdentityClient):
        if identity_client is None:
            raise RuntimeError("FAIL-CLOSED: Buddy Identity client is required.")
        self.identity_client = identity_client

    def get_verified_account(self, buddy_uid: str) -> dict | None:
        if not buddy_uid:
            return None
        account = self.identity_client.fetch_user_identity(buddy_uid)
        if not isinstance(account, dict):
            return None
        if account.get("buddy_uid") != buddy_uid:
            return None
        return account

    def __call__(self, buddy_uid: str) -> bool:
        account = self.get_verified_account(buddy_uid)
        return bool(
            account
            and account.get("account_status") == "ACTIVE"
            and account.get("kyc_verified") is True
            and account.get("liveness_passed") is True
        )

    def require_commercial_account(self, buddy_uid: str) -> dict:
        account = self.get_verified_account(buddy_uid)
        if not account or not (
            account.get("account_status") == "ACTIVE"
            and account.get("kyc_verified") is True
            and account.get("liveness_passed") is True
        ):
            raise PermissionError("BLOCKED: Buddy identity, KYC, liveness, or account status is not verified.")
        if account.get("kyc_level") not in {"commercial", "enterprise", "star_verified"}:
            raise PermissionError("BLOCKED: commercial KYC clearance is required.")
        return account
