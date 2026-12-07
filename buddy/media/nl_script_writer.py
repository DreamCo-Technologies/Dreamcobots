"""Buddy-facing natural-language facade over the canonical Creator Studio storyboard planner.

This module converts a short creative brief into a validated storyboard plan.
It does not render media, select a person's identity from prose, or grant consent.
Asset IDs must be supplied separately by trusted authenticated application context;
the CreatorPipeline must re-check consent and rights before any render.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
import hashlib
import json
from datetime import datetime, timezone
from collections.abc import Callable
from typing import Any

from buddy.models.provider_runtime import chat_completion
from media_studio.services.storyboard_planner import (
    Storyboard,
    StoryboardPlanner,
)
from media_studio.services.creator_pipeline import PRODUCTION_TYPES


class NaturalLanguageBriefError(ValueError):
    """The user's natural-language media brief is invalid."""


@dataclass(frozen=True)
class NaturalLanguageMediaPlan:
    production_type: str
    target_platform: str
    duration_seconds: int
    visual_style: str
    music_genre: str
    storyboard: Storyboard
    trusted_asset_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "planned_not_rendered",
            "production_type": self.production_type,
            "target_platform": self.target_platform,
            "duration_seconds": self.duration_seconds,
            "visual_style": self.visual_style,
            "music_genre": self.music_genre,
            "storyboard": self.storyboard.to_dict(),
            "cast_bindings": [
                {"asset_id": asset_id, "authorization": "must_be_reverified_before_render"}
                for asset_id in self.trusted_asset_ids
            ],
        }


class NaturalLanguageScriptWriter:
    """Translate one user sentence into the existing typed storyboard contract."""

    DEFAULT_DURATION_SECONDS = 30
    MAX_BRIEF_LENGTH = 12000
    # Keep classification aligned with the canonical job contract.
    # Planning support does not imply a renderer is installed.
    ALLOWED_TYPES = PRODUCTION_TYPES
    GENRES = (
        "country", "pop", "rock", "hip-hop", "r&b", "jazz", "blues",
        "folk", "electronic", "classical", "ambient", "gospel",
    )

    def __init__(self, planner: StoryboardPlanner) -> None:
        if not isinstance(planner, StoryboardPlanner):
            raise TypeError("planner must be the canonical StoryboardPlanner")
        self.planner = planner

    @classmethod
    def _duration(cls, brief: str, override: int | None) -> int:
        if override is not None:
            duration = override
        else:
            match = re.search(r"\b(\d{1,4})[ \t]{0,8}(?:-[ \t]{0,8})?(?:seconds?|secs?)\b", brief, re.I)
            duration = int(match.group(1)) if match else cls.DEFAULT_DURATION_SECONDS
        if type(duration) is not int or not 1 <= duration <= 7200:
            raise NaturalLanguageBriefError("duration must be an integer from 1 to 7200 seconds")
        return duration

    @classmethod
    def _production_type(cls, brief: str, override: str | None) -> str:
        if override is not None:
            if override not in cls.ALLOWED_TYPES:
                raise NaturalLanguageBriefError("unsupported production type")
            return override
        text = brief.casefold()
        # Specific ad formats take precedence over generic ads.
        if any(phrase in text for phrase in ("radio spot", "radio ad", "radio advertisement")):
            return "radio_spot"
        if any(phrase in text for phrase in ("social ad", "social advertisement")):
            return "social_ad"
        if re.search(r'\bad\b', text):
            return "commercial"
        rules = (
            (("music video",), "music_video"),
            (("movie trailer", "film trailer", "trailer"), "trailer"),
            (("feature film", "feature-length film", "feature movie"), "feature_film"),
            (("short film",), "short_film"),
            (("jingle",), "jingle"),
            (("audiobook", "audio book"), "audiobook"),
            (("voiceover", "voice over", "narration"), "voiceover"),
            (("podcast",), "podcast"),
            (("sound effect", "sound effects", "foley"), "sound_effect"),
            (("livestream", "live stream", "live-stream"), "livestream"),
            (("animation", "animated", "cartoon"), "animation"),
            (("commercial", "advertisement", "advertising"), "commercial"),
            (("tutorial",), "tutorial"),
            (("explainer",), "explainer"),
            (("song", "music track", "instrumental", "beat", "album"), "music"),
            (("youtube",), "youtube_video"),
            (("tiktok", "reel", "short video"), "short_video"),
            (("movie",), "feature_film"),
            (("film",), "short_film"),
        )
        for phrases, production_type in rules:
            if any(phrase in text for phrase in phrases):
                return production_type
        return "short_video"

    @classmethod
    def _genre(cls, brief: str, selected: str) -> str:
        if selected:
            return selected.strip()[:64]
        text = brief.casefold()
        known = next((genre for genre in cls.GENRES if genre in text), None)
        if known:
            return known
        match = re.search(r'\b([a-z][a-z0-9-]{1,31})\s+(?:song|track|jingle)\b', text)
        if match and match.group(1) not in {"original", "custom", "new", "upbeat", "slow"}:
            return match.group(1)
        return ""

    def plan(
        self,
        sentence: str,
        *,
        duration_seconds: int | None = None,
        production_type: str | None = None,
        target_platform: str = "youtube",
        visual_style: str = "",
        music_genre: str = "",
        trusted_asset_ids: tuple[str, ...] = (),
        provider_context: dict[str, str] | None = None,
    ) -> NaturalLanguageMediaPlan:
        if not isinstance(sentence, str) or not sentence.strip():
            raise NaturalLanguageBriefError("brief must be non-empty text")
        brief = sentence.strip()
        if len(brief) > self.MAX_BRIEF_LENGTH:
            raise NaturalLanguageBriefError("brief exceeds 12000 characters")
        if not isinstance(target_platform, str) or not target_platform.strip() or len(target_platform) > 32:
            raise NaturalLanguageBriefError("target_platform must contain 1 to 32 characters")
        if not isinstance(visual_style, str) or len(visual_style) > 128:
            raise NaturalLanguageBriefError("visual_style must be at most 128 characters")
        if not isinstance(music_genre, str) or len(music_genre) > 64:
            raise NaturalLanguageBriefError("music_genre must be at most 64 characters")
        if not isinstance(trusted_asset_ids, tuple) or len(trusted_asset_ids) > 32:
            raise NaturalLanguageBriefError("trusted_asset_ids must be a tuple of at most 32 IDs")
        if any(not isinstance(item, str) or not item.strip() or len(item) > 256 for item in trusted_asset_ids):
            raise NaturalLanguageBriefError("trusted_asset_ids contains an invalid ID")

        duration = self._duration(brief, duration_seconds)
        media_type = self._production_type(brief, production_type)
        genre = self._genre(brief, music_genre)
        title = brief.splitlines()[0][:160].strip()
        storyboard = self.planner.plan(
            title=title,
            brief=brief,
            production_type=media_type,
            target_platform=target_platform.strip(),
            duration_seconds=duration,
            visual_style=visual_style.strip(),
            music_genre=genre,
            approved_asset_ids=trusted_asset_ids,
            provider_context=provider_context,
        )
        return NaturalLanguageMediaPlan(
            production_type=media_type,
            target_platform=target_platform.strip(),
            duration_seconds=duration,
            visual_style=visual_style.strip(),
            music_genre=genre,
            storyboard=storyboard,
            trusted_asset_ids=trusted_asset_ids,
        )



class BuddyStoryboardProvider:
    """Governed structured-output adapter; no classification or spend downgrade is allowed.

    The injected classification verifier must approve the complete prompt as public.
    The paid-approval verifier must validate caller/provider/model scope, revocation,
    expiry and budget, and atomically reserve a request budget. The usage recorder
    settles that reservation after success or failure.
    """

    def __init__(
        self,
        *,
        provider_id: str,
        model: str,
        paid_approval_id: str,
        classification_verifier: Callable[..., dict[str, Any]] | None = None,
        approval_verifier: Callable[..., dict[str, Any]] | None = None,
        approval_usage_recorder: Callable[..., None] | None = None,
        completion: Callable[..., dict[str, Any]] = chat_completion,
        max_tokens: int = 4096,
    ) -> None:
        if provider_id not in {"openai", "openrouter"}:
            raise ValueError("provider_id must be an allowlisted Buddy provider")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("an explicitly allowlisted model ID is required")
        if not isinstance(paid_approval_id, str) or not paid_approval_id.strip():
            raise PermissionError("paid provider use requires an explicit approval ID")
        if not callable(classification_verifier):
            raise PermissionError("a trusted data-classification verifier is required")
        if not callable(approval_verifier):
            raise PermissionError("a scoped paid-approval verifier is required")
        if not callable(approval_usage_recorder):
            raise PermissionError("a paid-approval usage recorder is required")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError("max_tokens must be between 1 and 8192")
        self.provider_id = provider_id
        self.model = model
        self.paid_approval_id = paid_approval_id.strip()
        self.classification_verifier = classification_verifier
        self.approval_verifier = approval_verifier
        self.approval_usage_recorder = approval_usage_recorder
        self.completion = completion
        self.max_tokens = max_tokens

    @staticmethod
    def _context(provider_context: dict[str, str] | None) -> tuple[str, str]:
        if (
            not isinstance(provider_context, dict)
            or set(provider_context) != {"tenant_id", "authenticated_owner_id"}
        ):
            raise PermissionError("trusted authenticated provider context is required")
        tenant_id = provider_context.get("tenant_id")
        owner_id = provider_context.get("authenticated_owner_id")
        if any(not isinstance(value, str) or not value.strip() or len(value) > 256 for value in (tenant_id, owner_id)):
            raise PermissionError("trusted provider context is invalid")
        return tenant_id, owner_id

    def _verify_public_classification(self, prompt: str, tenant_id: str, owner_id: str) -> str:
        try:
            evidence = self.classification_verifier(
                prompt=prompt, tenant_id=tenant_id, authenticated_owner_id=owner_id
            )
        except Exception as exc:
            raise PermissionError("trusted data classification could not be verified") from exc
        prompt_sha256 = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if (
            not isinstance(evidence, dict)
            or evidence.get("decision") != "approved"
            or evidence.get("classification") != "public"
            or evidence.get("tenant_id") != tenant_id
            or evidence.get("authenticated_owner_id") != owner_id
            or evidence.get("prompt_sha256") != prompt_sha256
            or not isinstance(evidence.get("evidence_id"), str)
            or not evidence["evidence_id"].strip()
        ):
            raise PermissionError("external storyboard provider accepts verified public data only")
        return "public"

    def _reserve_paid_approval(self, tenant_id: str, owner_id: str, prompt: str) -> str:
        try:
            approval = self.approval_verifier(
                approval_id=self.paid_approval_id,
                provider_id=self.provider_id,
                model=self.model,
                tenant_id=tenant_id,
                authenticated_owner_id=owner_id,
                prompt_sha256=hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                max_tokens=self.max_tokens,
            )
        except Exception as exc:
            raise PermissionError("paid provider approval could not be verified") from exc
        if not isinstance(approval, dict) or approval.get("decision") != "approved":
            raise PermissionError("paid provider approval is not approved")
        exact_scope = {
            "approval_id": self.paid_approval_id,
            "provider_id": self.provider_id,
            "model": self.model,
            "tenant_id": tenant_id,
            "authenticated_owner_id": owner_id,
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        }
        if any(approval.get(key) != value for key, value in exact_scope.items()):
            raise PermissionError("paid provider approval scope does not match this request")
        approved_tokens = approval.get("max_tokens")
        reserved_budget = approval.get("reserved_budget_usd")
        reservation_id = approval.get("reservation_id")
        if type(approved_tokens) is not int or approved_tokens < self.max_tokens:
            raise PermissionError("paid provider approval token limit is insufficient")
        if isinstance(reserved_budget, bool) or not isinstance(reserved_budget, (int, float)) or reserved_budget <= 0:
            raise PermissionError("paid provider approval has no reserved budget")
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            raise PermissionError("paid provider approval did not reserve a budget")
        if approval.get("revoked") is not False:
            raise PermissionError("paid provider approval is revoked or has unknown revocation state")
        expires_at = approval.get("expires_at")
        if not isinstance(expires_at, str) or not expires_at.strip():
            raise PermissionError("paid provider approval expiry is missing")
        try:
            expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise PermissionError("paid provider approval expiry is invalid") from exc
        if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
            raise PermissionError("paid provider approval is expired or has no timezone")
        return reservation_id

    def _record_usage(self, reservation_id: str, tenant_id: str, owner_id: str, result: dict[str, Any] | None, outcome: str) -> None:
        usage = result.get("usage", {}) if isinstance(result, dict) else {}
        try:
            self.approval_usage_recorder(
                reservation_id=reservation_id,
                approval_id=self.paid_approval_id,
                tenant_id=tenant_id,
                authenticated_owner_id=owner_id,
                usage=usage if isinstance(usage, dict) else {},
                outcome=outcome,
            )
        except Exception as exc:
            raise PermissionError("paid provider usage could not be reconciled") from exc

    def create_storyboard(
        self, *, prompt: str, schema_version: str,
        provider_context: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        if schema_version != "dreamco.storyboard.v1":
            raise ValueError("unsupported storyboard schema version")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 100000:
            raise ValueError("storyboard prompt must contain 1 to 100000 characters")
        tenant_id, owner_id = self._context(provider_context)
        classification = self._verify_public_classification(prompt, tenant_id, owner_id)
        reservation_id = self._reserve_paid_approval(tenant_id, owner_id, prompt)
        result = None
        try:
            result = self.completion(
                self.provider_id,
                self.model,
                [
                    {
                        "role": "system",
                        "content": (
                            "Return only one valid JSON object matching the requested "
                            "DreamCo storyboard schema. Do not use Markdown fences."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                paid_approval_id=self.paid_approval_id,
                max_tokens=self.max_tokens,
                data_classification=classification,
            )
            response_text = result.get("response_text") if isinstance(result, dict) else None
            if not isinstance(response_text, str) or not response_text.strip():
                raise ValueError("Buddy model provider returned no storyboard text")
            decoded = json.loads(response_text)
            if not isinstance(decoded, dict):
                raise ValueError("Buddy model provider response must be a JSON object")
        except Exception:
            self._record_usage(reservation_id, tenant_id, owner_id, result, "FAILED")
            raise
        self._record_usage(reservation_id, tenant_id, owner_id, result, "COMPLETED")
        return decoded
