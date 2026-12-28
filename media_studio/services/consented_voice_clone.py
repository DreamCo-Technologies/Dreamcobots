"""Strict local voice-clone entry point over the current canonical consent ledger."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore
from media_studio.services.voice_authorization import canonical, verify_voice_grant
from media_studio.services.voice_studio import (
    AudioQualityReport,
    GeneratedSpeech,
    VoiceStudio,
    VoiceStudioError,
    inspect_generated_wav,
)

DISCLOSURE = (
    "AI-generated synthetic voice; human speaker did not record this generated script."
)


@dataclass(frozen=True)
class LocalVoiceReceipt:
    speech: GeneratedSpeech
    grant_sha256: str
    reference_sha256: str
    disclosure_metadata: str
    neural_clone_verified: bool = False
    production_ready: bool = False


def label_synthetic_wav(payload: bytes, grant_sha256: str, attribution: str) -> bytes:
    """Append an inspectable RIFF INFO disclosure; not a robust forensic watermark."""
    if (
        payload[:4] != b"RIFF"
        or len(payload) < 12
        or int.from_bytes(payload[4:8], "little") != len(payload) - 8
    ):
        raise VoiceStudioError("generated RIFF length invalid")
    disclosure = (
        DISCLOSURE + "; grant-sha256=" + grant_sha256 + "; attribution=" + attribution
    ).encode("utf-8") + b"\x00"
    comment = b"ICMT" + len(disclosure).to_bytes(4, "little") + disclosure
    if len(disclosure) % 2:
        comment += b"\x00"
    info = b"INFO" + comment
    chunk = b"LIST" + len(info).to_bytes(4, "little") + info
    labelled = payload + chunk
    return labelled[:4] + (len(labelled) - 8).to_bytes(4, "little") + labelled[8:]


class ConsentedVoiceClone:
    """Only this stricter entry point requires an independently signed exact script/reference grant.

    Session identifiers must come from trusted authentication; private generation is
    not publication authorization. The grant signer is injected from trusted
    server configuration, never a caller-supplied key or a boolean request.
    """

    def __init__(
        self, consent_store: ConsentPolicyStore, engine, *, grant_key: Ed25519PublicKey
    ):
        if not isinstance(grant_key, Ed25519PublicKey):
            raise ConsentPolicyError("trusted voice grant key required")
        self.store = consent_store
        self.studio = VoiceStudio(consent_store, engine)
        self.grant_key = grant_key

    @staticmethod
    def _local_scope(consent: dict, asset_name: str, digest: str) -> None:
        if consent["modality"] != "voice":
            raise ConsentPolicyError("voice asset required")
        if (
            not consent.get("asset_sha256")
            or consent["asset_sha256"] != digest
            or consent.get("asset_name") != asset_name
        ):
            raise ConsentPolicyError(
                "sample hash and name must match the signed canonical consent"
            )
        if consent.get("expires_at") is None:
            raise ConsentPolicyError("finite canonical consent expiry required")
        if (
            json.loads(consent["allowed_channels"])
            or json.loads(consent["allowed_territories"])
            or json.loads(consent["allowed_transformations"])
        ):
            raise ConsentPolicyError(
                "restricted channel, territory or transformation requires a separate approved output adapter"
            )

    def enroll_reference(
        self,
        *,
        tenant_id: str,
        authenticated_owner_id: str,
        session_id: str,
        voice_asset_id: str,
        reference_audio: bytes,
        purpose: str,
        grant: dict,
        grant_signature: bytes,
        asset_name: str = "reference.wav",
    ) -> AudioQualityReport:
        if not isinstance(reference_audio, bytes) or len(reference_audio) > 12_000_000:
            raise VoiceStudioError("bounded WAV reference required")
        consent = self.store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_owner_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="enroll",
        )
        if consent["owner_id"] != authenticated_owner_id:
            raise ConsentPolicyError("enrollment requires authenticated voice owner")
        self._local_scope(
            consent, asset_name, hashlib.sha256(reference_audio).hexdigest()
        )
        verify_voice_grant(
            grant,
            grant_signature,
            key=self.grant_key,
            tenant_id=tenant_id,
            subject_id=consent["owner_id"],
            requester_id=authenticated_owner_id,
            session_id=session_id,
            asset_id=voice_asset_id,
            asset_name=asset_name,
            consent_id=consent["consent_id"],
            purpose=purpose,
            operation="enroll",
            reference_sha256=hashlib.sha256(reference_audio).hexdigest(),
            text=None,
            require_commercial=False,
        )
        return self.studio.enroll_reference(
            tenant_id=tenant_id,
            authenticated_owner_id=authenticated_owner_id,
            voice_asset_id=voice_asset_id,
            reference_audio=reference_audio,
            purpose=purpose,
            asset_name=asset_name,
        )

    def synthesize(
        self,
        *,
        tenant_id: str,
        authenticated_requester_id: str,
        session_id: str,
        voice_asset_id: str,
        text: str,
        purpose: str,
        grant: dict,
        grant_signature: bytes,
        require_commercial: bool = False,
        asset_name: str = "reference.wav",
    ) -> LocalVoiceReceipt:
        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > 12000
            or type(require_commercial) is not bool
        ):
            raise VoiceStudioError(
                "bounded approved script and explicit commercial flag required"
            )
        # Binding lookup never authorizes publication; the signed canonical consent
        # is independently checked before the private reference is decrypted.
        consent = self.store.authorize_for_binding(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="generate",
        )
        self._local_scope(consent, asset_name, consent.get("asset_sha256", ""))
        if require_commercial and not consent["commercial_permitted"]:
            raise ConsentPolicyError("commercial consent required")
        grant = json.loads(canonical(grant))

        def check_grant():
            return verify_voice_grant(
                grant,
                grant_signature,
                key=self.grant_key,
                tenant_id=tenant_id,
                subject_id=consent["owner_id"],
                requester_id=authenticated_requester_id,
                session_id=session_id,
                asset_id=voice_asset_id,
                asset_name=asset_name,
                consent_id=consent["consent_id"],
                purpose=purpose,
                operation="generate",
                reference_sha256=consent["asset_sha256"],
                text=text,
                require_commercial=require_commercial,
            )

        grant_sha = check_grant()
        reference = self.store.load_encrypted_asset(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            asset_name=asset_name,
            purpose=purpose,
            operation="generate",
            synthetic_disclosure_provided=True,
            attribution_included=True,
        )
        if hashlib.sha256(reference).hexdigest() != consent["asset_sha256"]:
            raise ConsentPolicyError("stored reference digest mismatch")
        attribution = grant["attribution"]
        output = self.studio.synthesize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            voice_asset_id=voice_asset_id,
            text=text,
            purpose=purpose,
            require_commercial=require_commercial,
            asset_name=asset_name,
            synthetic_disclosure_text=DISCLOSURE,
            attribution_text=attribution,
        )
        if len(output.audio) > 64_000_000:
            raise VoiceStudioError("generated audio exceeds local byte bound")
        check_grant()
        labeled = label_synthetic_wav(output.audio, grant_sha, attribution)
        inspect_generated_wav(labeled)
        self.store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="generate",
            require_commercial=require_commercial,
            asset_sha256=hashlib.sha256(reference).hexdigest(),
            asset_name=asset_name,
            synthetic_disclosure_provided=True,
            attribution_included=True,
        )
        return LocalVoiceReceipt(
            replace(output, audio=labeled, sha256=hashlib.sha256(labeled).hexdigest()),
            grant_sha,
            hashlib.sha256(reference).hexdigest(),
            "RIFF INFO ICMT metadata; not a forensic watermark",
        )
