"""Stable Buddy ids, personality traits, context tone, and free asset presets."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass
from typing import Any


class BuddyCustomizationError(ValueError):
    """Raised when a Buddy customization is unsafe or ambiguous."""


TRAITS = {
    "warmth",
    "directness",
    "curiosity",
    "humor",
    "patience",
    "energy",
    "formality",
    "creativity",
    "initiative",
    "autonomy",
    "challenge",
    "reassurance",
    "structure",
    "flexibility",
    "detail",
    "brevity",
    "transparency",
    "uncertainty_disclosure",
    "evidence_focus",
    "alternative_generation",
    "reflection",
    "decisiveness",
    "teaching",
    "verification",
    "turn_taking",
    "active_listening",
    "misunderstanding_repair",
    "conflict_deescalation",
    "respect",
    "accessibility",
    "cultural_humility",
    "boundary_clarity",
}
SELF_REPORT_DIMENSIONS = {
    "openness",
    "conscientiousness",
    "extraversion",
    "agreeableness",
    "emotional_stability",
}
PROFESSIONAL_CONTEXTS = {
    "business_deal",
    "sales_call",
    "legal",
    "medical",
    "financial",
    "emergency",
    "government_filing",
}
MEDIA_SOURCE_TYPES = {"adult_owner", "licensed_adult_performer", "company_brand_asset"}
PROFESSIONAL_TRAIT_FLOORS = {
    "formality": 0.82,
    "directness": 0.78,
    "uncertainty_disclosure": 0.94,
    "evidence_focus": 0.85,
    "verification": 0.9,
    "boundary_clarity": 0.95,
}


@dataclass(frozen=True)
class PersonalityProfile:
    traits: dict[str, float]
    self_report_dimensions: dict[str, float] | None = None
    adapt_slang: bool = True
    professional_context_override: bool = True

    def validate(self) -> None:
        if set(self.traits) - TRAITS or not self.traits:
            raise BuddyCustomizationError("Use only supported personality traits.")
        if any(
            not isinstance(value, (int, float)) or value < 0 or value > 1
            for value in self.traits.values()
        ):
            raise BuddyCustomizationError(
                "Personality trait values must be between 0 and 1."
            )
        self_report = self.self_report_dimensions or {}
        if set(self_report) - SELF_REPORT_DIMENSIONS:
            raise BuddyCustomizationError(
                "Use only supported self-report psychology dimensions."
            )
        if any(
            not isinstance(value, (int, float)) or value < 0 or value > 1
            for value in self_report.values()
        ):
            raise BuddyCustomizationError("Self-report values must be between 0 and 1.")

    def tone_for(self, context: str) -> dict[str, Any]:
        self.validate()
        professional = (
            self.professional_context_override and context in PROFESSIONAL_CONTEXTS
        )
        traits = dict(self.traits)
        if professional:
            for trait, floor in PROFESSIONAL_TRAIT_FLOORS.items():
                traits[trait] = max(traits.get(trait, 0), floor)
        return {
            "context": context,
            "traits": traits,
            "self_report_dimensions": self.self_report_dimensions or {},
            "self_report_only": True,
            "slang_allowed": self.adapt_slang and not professional,
            "professional_override": professional,
            "hidden_psychological_inference": False,
            "clinical_diagnosis": False,
            "disclosure": "Buddy remains an AI assistant and does not impersonate the user.",
        }


@dataclass(frozen=True)
class CustomMediaIdentity:
    source_type: str
    subject_reference: str
    source_reference_sha256: str
    consent_receipt_reference: str
    rights_receipt_reference: str = ""
    adult_confirmed: bool = False
    voice_use_approved: bool = False
    likeness_use_approved: bool = False
    commercial_use_approved: bool = False
    commercial_scope: str = ""
    synthetic_media_label_required: bool = True
    revoked: bool = False

    def validate(self) -> None:
        if self.source_type not in MEDIA_SOURCE_TYPES:
            raise BuddyCustomizationError("Use an approved custom media source type.")
        if not re.fullmatch(r"[A-Fa-f0-9]{64}", self.source_reference_sha256):
            raise BuddyCustomizationError(
                "Store a SHA-256 media reference, not raw media, in the Buddy profile."
            )
        if (
            len(self.subject_reference.strip()) < 2
            or len(self.consent_receipt_reference.strip()) < 3
        ):
            raise BuddyCustomizationError(
                "A subject reference and consent receipt are required."
            )
        if self.revoked:
            raise BuddyCustomizationError(
                "Revoked media cannot be attached to a Buddy profile."
            )
        if not self.synthetic_media_label_required:
            raise BuddyCustomizationError(
                "The synthetic-media label cannot be disabled."
            )
        if self.commercial_use_approved and len(self.commercial_scope.strip()) < 3:
            raise BuddyCustomizationError(
                "Commercial media needs a written usage scope."
            )
        if self.source_type == "company_brand_asset":
            if self.voice_use_approved or not self.rights_receipt_reference:
                raise BuddyCustomizationError(
                    "Company assets require rights evidence and cannot authorize a human voice."
                )
            return
        if not self.adult_confirmed:
            raise BuddyCustomizationError(
                "Custom real-person media is not available for minors."
            )
        if (
            self.source_type == "licensed_adult_performer"
            and not self.rights_receipt_reference
        ):
            raise BuddyCustomizationError(
                "Licensed performer media requires written rights evidence."
            )

    def to_public_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "source_type": self.source_type,
            "subject_reference": self.subject_reference,
            "source_reference_sha256": self.source_reference_sha256,
            "consent_receipt_reference": self.consent_receipt_reference,
            "rights_receipt_reference": self.rights_receipt_reference or None,
            "adult_confirmed": self.adult_confirmed,
            "voice_use_approved": self.voice_use_approved,
            "likeness_use_approved": self.likeness_use_approved,
            "commercial_use_approved": self.commercial_use_approved,
            "commercial_scope": self.commercial_scope or None,
            "synthetic_media_label_required": True,
            "raw_media_stored_in_profile": False,
        }


@dataclass(frozen=True)
class CulturalContext:
    """Optional, user-authored culture, identity, language, and worldview preferences."""

    self_described_race_ethnicity: tuple[str, ...] = ()
    cultural_affiliations: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    locale: str = ""
    religion_or_worldview: str = ""
    religious_practice_preferences: tuple[str, ...] = ()
    representation_preferences: tuple[str, ...] = ()
    avatar_appearance_preferences: tuple[str, ...] = ()
    comparative_religion_interest: bool = False
    avoid_assumptions: bool = True

    def validate(self) -> None:
        collections = (
            self.self_described_race_ethnicity,
            self.cultural_affiliations,
            self.languages,
            self.religious_practice_preferences,
            self.representation_preferences,
            self.avatar_appearance_preferences,
        )
        if any(
            not isinstance(items, tuple)
            or any(not isinstance(v, str) or len(v.strip()) > 120 for v in items)
            for items in collections
        ):
            raise BuddyCustomizationError(
                "Cultural preferences must be short, user-authored text values."
            )
        if not isinstance(self.locale, str) or len(self.locale) > 80:
            raise BuddyCustomizationError("Locale must be at most 80 characters.")
        if (
            not isinstance(self.religion_or_worldview, str)
            or len(self.religion_or_worldview) > 160
        ):
            raise BuddyCustomizationError(
                "Religion or worldview must be at most 160 characters."
            )
        if self.avoid_assumptions is not True:
            raise BuddyCustomizationError(
                "Buddy must not infer identity, religion, or beliefs."
            )

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "self_described_race_ethnicity": list(self.self_described_race_ethnicity),
            "cultural_affiliations": list(self.cultural_affiliations),
            "languages": list(self.languages),
            "locale": self.locale,
            "religion_or_worldview": self.religion_or_worldview,
            "religious_practice_preferences": list(self.religious_practice_preferences),
            "representation_preferences": list(self.representation_preferences),
            "avatar_appearance_preferences": list(self.avatar_appearance_preferences),
            "comparative_religion_interest": self.comparative_religion_interest,
            "avoid_assumptions": True,
            "user_authored": True,
            "identity_inference": False,
        }


@dataclass(frozen=True)
class BuddyProfile:
    owner_user_id: str
    label: str
    personality: PersonalityProfile
    voice_preset_id: str = "voice-neutral-guide"
    avatar_preset_id: str = "avatar-signal-cobalt"
    custom_media_identity: CustomMediaIdentity | None = None
    cultural_context: CulturalContext | None = None

    def validate(self) -> None:
        if (
            not re.fullmatch(r"[A-Za-z0-9_.:-]{2,80}", self.owner_user_id)
            or len(self.label.strip()) < 2
        ):
            raise BuddyCustomizationError("Owner id and Buddy label are required.")
        self.personality.validate()
        catalog = build_asset_catalog()
        if self.voice_preset_id not in {item["id"] for item in catalog["voices"]}:
            raise BuddyCustomizationError("Unknown voice preset.")
        if self.avatar_preset_id not in {item["id"] for item in catalog["avatars"]}:
            raise BuddyCustomizationError("Unknown avatar preset.")
        if self.custom_media_identity:
            self.custom_media_identity.validate()
        if self.cultural_context:
            self.cultural_context.validate()

    def to_public_dict(self) -> dict[str, Any]:
        self.validate()
        instance_uuid = uuid.uuid5(
            uuid.NAMESPACE_URL, f"dreamco:buddy:{self.owner_user_id}:{self.label}"
        )
        return {
            "schema": "dreamco.user_buddy_profile.v1",
            "buddy_instance_id": f"buddy-{instance_uuid}",
            "label": self.label,
            "personality": asdict(self.personality),
            "voice_preset_id": self.voice_preset_id,
            "avatar_preset_id": self.avatar_preset_id,
            "custom_media_identity": (
                self.custom_media_identity.to_public_dict()
                if self.custom_media_identity
                else None
            ),
            "cultural_context": (
                self.cultural_context.to_dict() if self.cultural_context else None
            ),
            "owner_user_id": self.owner_user_id,
            "traceable": True,
            "transferable_ownership": False,
        }


def build_asset_catalog() -> dict[str, Any]:
    voice_styles = [
        ("neutral-guide", "Neutral Guide", 1.0, 1.0),
        ("calm-coach", "Calm Coach", 0.90, 0.94),
        ("bright-builder", "Bright Builder", 1.08, 1.06),
        ("deep-narrator", "Deep Narrator", 0.86, 0.82),
        ("clear-teacher", "Clear Teacher", 0.94, 1.02),
        ("focused-operator", "Focused Operator", 1.02, 0.92),
        ("gentle-companion", "Gentle Companion", 0.88, 1.04),
        ("stage-presenter", "Stage Presenter", 1.04, 0.98),
        ("story-reader", "Story Reader", 0.92, 1.08),
        ("studio-director", "Studio Director", 0.98, 0.88),
        ("patient-tutor", "Patient Tutor", 0.84, 1.02),
        ("quick-assistant", "Quick Assistant", 1.14, 1.04),
    ]
    palettes = [
        ("signal-cobalt", "#2057d4", "#f7f9ff"),
        ("mint-charcoal", "#1b8f73", "#17211f"),
        ("coral-ink", "#e45f51", "#1c2028"),
        ("gold-graphite", "#c99728", "#24262b"),
        ("orchid-forest", "#9a5cb4", "#19382d"),
        ("sky-crimson", "#3c8fd4", "#b92f4a"),
        ("lime-navy", "#93bd32", "#152a47"),
        ("rose-steel", "#c45e7d", "#364250"),
        ("aqua-plum", "#2ca5a5", "#5e345d"),
        ("amber-indigo", "#d18b24", "#343b83"),
        ("jade-wine", "#2f8b61", "#7b2f49"),
        ("ice-onyx", "#8ccfe0", "#1c1f23"),
    ]
    return {
        "schema": "dreamco.buddy_free_asset_presets.v1",
        "voices": [
            {
                "id": f"voice-{slug}",
                "name": name,
                "rate": rate,
                "pitch": pitch,
                "kind": "synthetic_parameter_preset",
                "real_person_reference": False,
                "audio_included": False,
            }
            for slug, name, rate, pitch in voice_styles
        ],
        "avatars": [
            {
                "id": f"avatar-{slug}",
                "name": slug.replace("-", " ").title(),
                "primary": primary,
                "accent": accent,
                "kind": "original_geometric_avatar_preset",
                "real_person_reference": False,
            }
            for slug, primary, accent in palettes
        ],
        "license": "DreamCo original parameter presets; local rendering engine required",
        "custom_media_policy": {
            "paid_provider_required": False,
            "raw_media_in_profile": False,
            "adult_owner_or_licensed_performer_consent_required": True,
            "company_assets_need_rights_receipt": True,
            "minor_replication": False,
        },
    }
