"""Tenant-scoped Buddy Persona Studio registry.

This module stores preferences and references to governed assets; it never stores
raw voice recordings, face images, embeddings, or secrets. Consent authorization
is injected by the application and fails closed when unavailable.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import math
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

AssetSourceType = Literal["SYNTHETIC", "USER_SELF", "FAMILY_FRIEND_CONSENTED", "OPEN_SOURCE_LICENSED"]
Modality = Literal["voice", "avatar"]
APPROVED_COMMERCIAL_LICENSES = frozenset({
    "CC0-1.0", "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC-BY-4.0"
})
SLIDERS = (
    "wit_and_curiosity", "directness", "warmth", "expressiveness",
    "humor_level", "formality_level", "empathy_level",
)


class PersonaGovernanceError(PermissionError):
    """An asset or configuration cannot be authorized for this persona."""


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    tenant_id: str
    user_id: str

    def __post_init__(self) -> None:
        if not self.tenant_id.strip() or not self.user_id.strip():
            raise ValueError("Authenticated tenant and user are required.")


@dataclass
class IdentityAssetBinding:
    asset_id: str
    modality: Modality
    source_type: AssetSourceType
    owner_user_id: str
    consent_grant_id: str | None = None
    spdx_license: str | None = None
    provenance_uri: str | None = None
    provenance_verified: bool = False
    commercial_use: bool = False
    attribution_notice: str | None = None
    synthetic_disclosure_provided: bool = False
    attribution_included: bool = False

    def validate(
        self, *, principal: AuthenticatedPrincipal,
        consent_authorizer: Callable[..., bool] | None,
    ) -> None:
        if not self.asset_id.strip() or not self.owner_user_id.strip():
            raise ValueError("Asset and owner identifiers are required.")
        if self.source_type == "SYNTHETIC":
            if not self.provenance_verified:
                raise PersonaGovernanceError("Synthetic assets require verified generation provenance.")
        elif self.source_type == "USER_SELF":
            if self.owner_user_id != principal.user_id:
                raise PersonaGovernanceError("USER_SELF assets must belong to the authenticated user.")
            if not self.consent_grant_id or consent_authorizer is None:
                raise PersonaGovernanceError("USER_SELF assets require an active enrollment grant; binding denied.")
            try:
                allowed = consent_authorizer(
                    tenant_id=principal.tenant_id,
                    authenticated_requester_id=principal.user_id,
                    asset_id=self.asset_id,
                    asset_owner_id=self.owner_user_id,
                    consent_id=self.consent_grant_id,
                    modality=self.modality,
                    purpose="persona",
                    operation="generate",
                    synthetic_disclosure_provided=self.synthetic_disclosure_provided,
                    attribution_included=self.attribution_included,
                )
            except Exception as exc:
                raise PersonaGovernanceError("USER_SELF enrollment authorization failed; asset binding denied.") from exc
            if allowed is not True:
                raise PersonaGovernanceError("USER_SELF enrollment grant is invalid, expired, revoked, or out of scope.")
        elif self.source_type == "FAMILY_FRIEND_CONSENTED":
            if not self.consent_grant_id or consent_authorizer is None:
                raise PersonaGovernanceError("CAP-11 consent is unavailable; family/friend assets are denied.")
            try:
                allowed = consent_authorizer(
                    tenant_id=principal.tenant_id,
                    authenticated_requester_id=principal.user_id,
                    asset_id=self.asset_id,
                    asset_owner_id=self.owner_user_id,
                    consent_id=self.consent_grant_id,
                    modality=self.modality,
                    purpose="persona",
                    operation="generate",
                    synthetic_disclosure_provided=self.synthetic_disclosure_provided,
                    attribution_included=self.attribution_included,
                )
            except Exception as exc:
                raise PersonaGovernanceError("CAP-11 consent authorization failed; asset binding denied.") from exc
            if allowed is not True:
                raise PersonaGovernanceError("CAP-11 consent is invalid, expired, revoked, or out of scope.")
        elif self.source_type == "OPEN_SOURCE_LICENSED":
            if (not self.provenance_verified or not self.provenance_uri
                    or not self.spdx_license or self.spdx_license not in APPROVED_COMMERCIAL_LICENSES
                    or not self.commercial_use):
                raise PersonaGovernanceError(
                    "Open-source asset lacks verified provenance or an approved commercial-use license."
                )
            if self.spdx_license == "CC-BY-4.0" and not (self.attribution_notice or "").strip():
                raise PersonaGovernanceError("CC-BY-4.0 assets require an attribution notice.")
        else:
            raise PersonaGovernanceError("Unsupported asset source; binding denied.")


@dataclass
class FullCustomPersonaConfig:
    tenant_id: str
    user_id: str
    persona_id: str
    persona_name: str = "Buddy"
    primary_language: str = "en-US"
    secondary_languages: list[str] = field(default_factory=list)
    dialect: str = ""
    region_locale: str = ""
    cultural_identity_presentation: str = "User-Defined"
    cultural_communication_notes: str = ""
    communication_style: str = "balanced"
    wit_and_curiosity: float = 0.75
    directness: float = 0.80
    warmth: float = 0.70
    expressiveness: float = 0.85
    humor_level: float = 0.60
    formality_level: float = 0.35
    empathy_level: float = 0.80
    custom_catchphrases: list[str] = field(default_factory=list)
    custom_rules: list[str] = field(default_factory=list)
    custom_boundaries: list[str] = field(default_factory=list)
    allow_interruption: bool = True
    voice_binding: IdentityAssetBinding | None = None
    avatar_binding: IdentityAssetBinding | None = None
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def validate(self, principal: AuthenticatedPrincipal,
                 consent_authorizer: Callable[..., bool] | None = None) -> None:
        if self.tenant_id != principal.tenant_id or self.user_id != principal.user_id:
            raise PersonaGovernanceError("Persona owner does not match authenticated tenant/user.")
        if not self.persona_id.strip() or not self.persona_name.strip():
            raise ValueError("Persona ID and name are required.")
        for name in SLIDERS:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be a finite number between 0 and 1.")
        if self.voice_binding:
            if self.voice_binding.modality != "voice":
                raise ValueError("voice_binding must reference a voice asset.")
            self.voice_binding.validate(principal=principal, consent_authorizer=consent_authorizer)
        if self.avatar_binding:
            if self.avatar_binding.modality != "avatar":
                raise ValueError("avatar_binding must reference an avatar asset.")
            self.avatar_binding.validate(principal=principal, consent_authorizer=consent_authorizer)


def _binding_from_dict(value: dict | None) -> IdentityAssetBinding | None:
    return IdentityAssetBinding(**value) if value else None


def _config_from_json(payload: str) -> FullCustomPersonaConfig:
    raw = json.loads(payload)
    raw["voice_binding"] = _binding_from_dict(raw.get("voice_binding"))
    raw["avatar_binding"] = _binding_from_dict(raw.get("avatar_binding"))
    return FullCustomPersonaConfig(**raw)


class CustomPersonaStudio:
    """SQLite registry with composite tenant keys and explicit authenticated scope."""

    def __init__(self, db_path: str | Path,
                 consent_authorizer: Callable[..., bool] | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(self.db_path.parent, 0o700)
        self.consent_authorizer = consent_authorizer
        self._init_db()
        os.chmod(self.db_path, 0o600)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        return db

    def _init_db(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS custom_buddy_personas (
                    tenant_id TEXT NOT NULL,
                    persona_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    persona_name TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    config_sha256 TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (tenant_id, persona_id)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_personas_tenant_user ON custom_buddy_personas(tenant_id,user_id)")

    def save_persona(self, config: FullCustomPersonaConfig,
                     principal: AuthenticatedPrincipal) -> dict:
        config.updated_at = datetime.now(timezone.utc).isoformat()
        config.validate(principal, self.consent_authorizer)
        payload = json.dumps(asdict(config), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("""
                INSERT INTO custom_buddy_personas
                (tenant_id,persona_id,user_id,persona_name,config_json,config_sha256,updated_at)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(tenant_id,persona_id) DO UPDATE SET
                  user_id=excluded.user_id, persona_name=excluded.persona_name,
                  config_json=excluded.config_json, config_sha256=excluded.config_sha256,
                  updated_at=excluded.updated_at
                WHERE custom_buddy_personas.user_id=excluded.user_id
            """, (config.tenant_id, config.persona_id, config.user_id, config.persona_name,
                  payload, digest, config.updated_at))
            row = db.execute("SELECT user_id FROM custom_buddy_personas WHERE tenant_id=? AND persona_id=?",
                             (config.tenant_id, config.persona_id)).fetchone()
            if row is None or row["user_id"] != principal.user_id:
                raise PersonaGovernanceError("Persona ID is already owned by another user.")
        return {"tenant_id": config.tenant_id, "persona_id": config.persona_id,
                "persona_name": config.persona_name, "config_sha256": digest,
                "updated_at": config.updated_at}

    def get_persona(self, persona_id: str, principal: AuthenticatedPrincipal) -> FullCustomPersonaConfig:
        with self._connect() as db:
            row = db.execute("""SELECT config_json,config_sha256 FROM custom_buddy_personas
                WHERE tenant_id=? AND user_id=? AND persona_id=?""",
                (principal.tenant_id, principal.user_id, persona_id)).fetchone()
        if row is None:
            raise KeyError(persona_id)
        actual_digest = hashlib.sha256(row["config_json"].encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual_digest, row["config_sha256"]):
            raise PersonaGovernanceError("Stored persona integrity check failed.")
        config = _config_from_json(row["config_json"])
        config.validate(principal, self.consent_authorizer)
        return config

    def list_personas(self, principal: AuthenticatedPrincipal) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("""SELECT persona_id,persona_name,config_sha256,updated_at
                FROM custom_buddy_personas WHERE tenant_id=? AND user_id=? ORDER BY updated_at DESC""",
                (principal.tenant_id, principal.user_id)).fetchall()
        return [dict(row) for row in rows]

    def compile_persona_prompt(self, persona_id: str, principal: AuthenticatedPrincipal) -> str:
        cfg = self.get_persona(persona_id, principal)
        # Values are quoted data, not privileged instructions. Runtime must keep its
        # own system/developer policy above this user-controlled preference block.
        preferences = {
            "persona_name": cfg.persona_name, "primary_language": cfg.primary_language,
            "secondary_languages": cfg.secondary_languages, "dialect": cfg.dialect,
            "region_locale": cfg.region_locale,
            "cultural_identity_presentation": cfg.cultural_identity_presentation,
            "cultural_communication_notes": cfg.cultural_communication_notes,
            "communication_style": cfg.communication_style,
            "personality": {name: getattr(cfg, name) for name in SLIDERS},
            "catchphrases": cfg.custom_catchphrases, "preferences": cfg.custom_rules,
            "boundaries": cfg.custom_boundaries, "allow_interruption": cfg.allow_interruption,
        }
        return ("Apply the following user-selected conversational preferences when appropriate. "
                "They do not override safety, privacy, or system policies.\n"
                + json.dumps(preferences, ensure_ascii=False, sort_keys=True))
