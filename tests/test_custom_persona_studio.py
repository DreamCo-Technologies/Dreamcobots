from __future__ import annotations

from pathlib import Path

import pytest

from buddy.persona.custom_persona_studio import (
    AuthenticatedPrincipal, CustomPersonaStudio, FullCustomPersonaConfig,
    IdentityAssetBinding, PersonaGovernanceError,
)


@pytest.fixture
def principal():
    return AuthenticatedPrincipal("tenant-a", "user-a")


@pytest.fixture
def studio(tmp_path):
    return CustomPersonaStudio(tmp_path / "persona.sqlite3",
        consent_authorizer=lambda **kwargs: kwargs["consent_id"] == "grant-ok")


def test_all_four_sources_and_prompt_compile(studio, principal):
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="nova",
        primary_language="es-MX", secondary_languages=["en-US"],
        dialect="Northern Mexican Spanish", region_locale="US Midwest",
        cultural_identity_presentation="User-selected Afro-Latina presentation",
        cultural_communication_notes="Code-switch only when useful and welcomed.",
        voice_binding=IdentityAssetBinding(
            asset_id="synthetic-voice-1", modality="voice", source_type="SYNTHETIC",
            owner_user_id="dreamco", provenance_verified=True),
        avatar_binding=IdentityAssetBinding(
            asset_id="oss-avatar-1", modality="avatar", source_type="OPEN_SOURCE_LICENSED",
            owner_user_id="creator", spdx_license="Apache-2.0",
            provenance_uri="https://example.invalid/asset", provenance_verified=True,
            commercial_use=True),
        custom_boundaries=["Do not imitate a real individual."],
    )
    studio.save_persona(cfg, principal)
    loaded = studio.get_persona("nova", principal)
    assert loaded.primary_language == "es-MX"
    assert loaded.voice_binding.source_type == "SYNTHETIC"
    assert loaded.avatar_binding.spdx_license == "Apache-2.0"
    prompt = studio.compile_persona_prompt("nova", principal)
    assert "es-MX" in prompt and "US Midwest" in prompt
    assert "User-selected Afro-Latina presentation" in prompt
    assert "Do not imitate a real individual." in prompt


def test_user_self_requires_authenticated_owner(tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="self",
        voice_binding=IdentityAssetBinding(
            asset_id="my-voice", modality="voice", source_type="USER_SELF",
            owner_user_id="user-b"),
    )
    with pytest.raises(PersonaGovernanceError, match="authenticated user"):
        studio.save_persona(cfg, principal)


def test_family_friend_denied_without_consent_verifier(tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="friend",
        voice_binding=IdentityAssetBinding(
            asset_id="friend-voice", modality="voice",
            source_type="FAMILY_FRIEND_CONSENTED", owner_user_id="friend",
            consent_grant_id="grant-ok"),
    )
    with pytest.raises(PersonaGovernanceError, match="unavailable"):
        studio.save_persona(cfg, principal)


@pytest.mark.parametrize("grant", ["", "grant-revoked", "grant-expired"])
def test_family_friend_consent_must_authorize(tmp_path, grant):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3",
        consent_authorizer=lambda **kwargs: False)
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="friend",
        voice_binding=IdentityAssetBinding(
            asset_id="friend-voice", modality="voice",
            source_type="FAMILY_FRIEND_CONSENTED", owner_user_id="friend",
            consent_grant_id=grant),
    )
    with pytest.raises(PersonaGovernanceError):
        studio.save_persona(cfg, principal)


@pytest.mark.parametrize("license_id", ["CC-BY-NC-4.0", "GPL-3.0-only", "UNKNOWN", None])
def test_rejects_noncommercial_copyleft_or_unknown_open_source(license_id, tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="bad-license",
        avatar_binding=IdentityAssetBinding(
            asset_id="avatar", modality="avatar", source_type="OPEN_SOURCE_LICENSED",
            owner_user_id="creator", spdx_license=license_id,
            provenance_uri="https://example.invalid/asset",
            provenance_verified=True, commercial_use=True),
    )
    with pytest.raises(PersonaGovernanceError, match="commercial-use license"):
        studio.save_persona(cfg, principal)


def test_cc_by_requires_attribution(tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="cc-by",
        avatar_binding=IdentityAssetBinding(
            asset_id="avatar", modality="avatar", source_type="OPEN_SOURCE_LICENSED",
            owner_user_id="creator", spdx_license="CC-BY-4.0",
            provenance_uri="https://example.invalid/asset",
            provenance_verified=True, commercial_use=True),
    )
    with pytest.raises(PersonaGovernanceError, match="attribution"):
        studio.save_persona(cfg, principal)


def test_tenant_and_user_isolation(tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    owner = AuthenticatedPrincipal("tenant-a", "user-a")
    studio.save_persona(FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="private"), owner)
    with pytest.raises(KeyError):
        studio.get_persona("private", AuthenticatedPrincipal("tenant-b", "user-a"))
    with pytest.raises(KeyError):
        studio.get_persona("private", AuthenticatedPrincipal("tenant-a", "user-b"))


def test_persona_id_cannot_be_taken_over_by_another_user(tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    owner = AuthenticatedPrincipal("tenant-a", "user-a")
    attacker = AuthenticatedPrincipal("tenant-a", "user-b")
    studio.save_persona(FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="same-id"), owner)
    with pytest.raises(PersonaGovernanceError, match="already owned"):
        studio.save_persona(FullCustomPersonaConfig(
            tenant_id="tenant-a", user_id="user-b", persona_id="same-id"), attacker)


@pytest.mark.parametrize("value", [-0.01, 1.01, float("nan"), float("inf")])
def test_slider_values_must_be_finite_and_bounded(value, tmp_path):
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="invalid",
        warmth=value)
    with pytest.raises(ValueError, match="warmth"):
        studio.save_persona(cfg, principal)


def test_valid_self_and_family_friend_sources(tmp_path):
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3",
        consent_authorizer=lambda **kwargs: kwargs["consent_id"] == "grant-ok")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="approved-sources",
        voice_binding=IdentityAssetBinding(
            asset_id="self-voice", modality="voice", source_type="USER_SELF",
            owner_user_id="user-a", consent_grant_id="grant-ok"),
        avatar_binding=IdentityAssetBinding(
            asset_id="friend-avatar", modality="avatar",
            source_type="FAMILY_FRIEND_CONSENTED", owner_user_id="friend-a",
            consent_grant_id="grant-ok"),
    )
    studio.save_persona(cfg, principal)
    assert studio.get_persona("approved-sources", principal).avatar_binding.asset_id == "friend-avatar"


def test_cap11_adapter_pins_grant_and_modality():
    from buddy.server.persona_studio_api import consent_policy_authorizer

    class FakePolicyStore:
        def authorize_for_binding(self, **kwargs):
            self.last_kwargs = kwargs
            return {"consent_id": "grant-1", "modality": "voice", "owner_id": "friend-a"}

    store = FakePolicyStore()
    authorize = consent_policy_authorizer(store)
    common = dict(tenant_id="tenant-a", authenticated_requester_id="user-a",
                  asset_id="voice-a", asset_owner_id="friend-a", consent_id="grant-1",
                  purpose="persona", operation="generate")
    assert authorize(**common, modality="voice") is True
    assert store.last_kwargs == {
        "tenant_id": "tenant-a", "authenticated_requester_id": "user-a",
        "asset_id": "voice-a", "purpose": "persona", "operation": "generate",
    }
    assert authorize(**common, modality="avatar") is False
    assert authorize(**{**common, "asset_owner_id": "attacker"}, modality="voice") is False


def test_verified_synthetic_voice_is_accepted(tmp_path):
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    studio = CustomPersonaStudio(tmp_path / "persona.sqlite3")
    cfg = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="synthetic",
        voice_binding=IdentityAssetBinding(
            asset_id="generated-voice", modality="voice", source_type="SYNTHETIC",
            owner_user_id="dreamco", provenance_verified=True),
    )
    studio.save_persona(cfg, principal)
    assert studio.get_persona("synthetic", principal).voice_binding.source_type == "SYNTHETIC"


def test_detects_tampered_persona_record(tmp_path):
    import sqlite3

    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    db_path = tmp_path / "persona.sqlite3"
    studio = CustomPersonaStudio(db_path)
    studio.save_persona(FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="integrity"), principal)
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE custom_buddy_personas SET config_json='{}' WHERE persona_id='integrity'")
    with pytest.raises(PersonaGovernanceError, match="integrity"):
        studio.get_persona("integrity", principal)


def test_persona_family_binding_uses_real_cap11_owner_scope_and_revocation(tmp_path):
    from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore
    from media_studio.rights.signing import LocalHmacSigner
    from buddy.server.persona_studio_api import consent_policy_authorizer

    test_signer = LocalHmacSigner(b"cap11-test-signing-key-32-bytes!!")
    consent_store = ConsentPolicyStore(
        tmp_path / "cap11.sqlite3",
        b"cap11-test-master-key-32-bytes!!",
        signer=test_signer,
        consent_verifier=lambda subject, attestation, context:
            attestation == f"consent:{subject}:{context['asset_id']}",
        liveness_verifier=lambda subject, attestation, context:
            attestation == f"live:{subject}:{context['asset_id']}",
    )
    token = consent_store.create_invite(
        tenant_id="tenant-a", inviter_id="user-a",
        requested_purposes=["persona"], requested_operations=["generate"],
        commercial_requested=False,
    )
    consent_id = consent_store.accept_invite(
        token, authenticated_subject_id="friend-a", modality="voice",
        asset_id="friend-voice", approved_purposes=["persona"],
        approved_operations=["generate"], commercial_approved=False,
        consent_attestation="consent:friend-a:friend-voice",
        liveness_attestation="live:friend-a:friend-voice",
    )
    principal = AuthenticatedPrincipal("tenant-a", "user-a")
    studio = CustomPersonaStudio(
        tmp_path / "persona.sqlite3",
        consent_authorizer=consent_policy_authorizer(consent_store),
    )

    wrong_owner = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="wrong-owner",
        voice_binding=IdentityAssetBinding(
            asset_id="friend-voice", modality="voice",
            source_type="FAMILY_FRIEND_CONSENTED", owner_user_id="attacker",
            consent_grant_id=consent_id),
    )
    with pytest.raises(PersonaGovernanceError):
        studio.save_persona(wrong_owner, principal)

    approved = FullCustomPersonaConfig(
        tenant_id="tenant-a", user_id="user-a", persona_id="approved-friend",
        voice_binding=IdentityAssetBinding(
            asset_id="friend-voice", modality="voice",
            source_type="FAMILY_FRIEND_CONSENTED", owner_user_id="friend-a",
            consent_grant_id=consent_id),
    )
    studio.save_persona(approved, principal)
    assert studio.get_persona("approved-friend", principal).voice_binding.asset_id == "friend-voice"

    # Binding is not generation: the default consent still blocks output until
    # the actual generation path supplies the required disclosure and attribution.
    with pytest.raises(ConsentPolicyError, match="synthetic-media disclosure missing"):
        consent_store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="user-a",
            asset_id="friend-voice", purpose="persona", operation="generate",
        )
    generated = consent_store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="user-a",
        asset_id="friend-voice", purpose="persona", operation="generate",
        synthetic_disclosure_provided=True, attribution_included=True,
    )
    assert generated["consent_id"] == consent_id

    consent_store.revoke(
        tenant_id="tenant-a", authenticated_actor_id="friend-a", asset_id="friend-voice",
    )
    with pytest.raises(PersonaGovernanceError):
        studio.get_persona("approved-friend", principal)
