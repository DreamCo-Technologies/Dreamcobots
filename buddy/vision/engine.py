"""Consent-gated, local-first Buddy Vision orchestration."""
from __future__ import annotations
import hashlib, json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol
from .cache import VisionCache
from .contracts import VisualSession, require_session
from .detectors import Detection

class VisionProvider(Protocol):
    revision: str
    def analyze(self, image_bytes: bytes, prompt: str) -> dict[str, Any]: ...

@dataclass(frozen=True)
class VisionObservation:
    observation_id: str
    session_id: str
    tenant_id: str
    source_sha256: str
    observed_at: str
    model_revision: str
    summary: str
    uncertainty: str
    confidence: float
    provenance: str = "vision_provider"
    detections: tuple[dict[str, Any], ...] = ()

class BuddyVisionEngine:
    def __init__(self, *, provider: VisionProvider, cache: VisionCache, consent_verifier: Callable[[VisualSession], bool], detector: Any = None, max_image_bytes: int = 8_000_000, max_prompt_chars: int = 2000) -> None:
        if not getattr(provider,"revision",None): raise ValueError("vision provider must expose an immutable revision")
        if max_image_bytes<1 or max_prompt_chars<1: raise ValueError("input bounds must be positive")
        if detector is not None and not getattr(detector, "revision", None):
            raise ValueError("vision detector must expose an immutable revision")
        self.provider,self.cache,self.consent_verifier,self.detector=provider,cache,consent_verifier,detector
        self.max_image_bytes,self.max_prompt_chars=max_image_bytes,max_prompt_chars

    def analyze(self, image_bytes: bytes, *, session: VisualSession, prompt: str, modality: str = "still_image", policy_revision: str = "buddy-vision-policy-v1") -> VisionObservation:
        require_session(session,modality,self.consent_verifier)
        if not isinstance(image_bytes,bytes) or not image_bytes or len(image_bytes)>self.max_image_bytes: raise ValueError("image must be non-empty bytes within configured size limit")
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>self.max_prompt_chars: raise ValueError("prompt is empty or exceeds configured limit")
        source_hash=hashlib.sha256(image_bytes).hexdigest()
        scope={"tenant":session.tenant_id,"owner":session.owner_id,"session":session.session_id,"source":source_hash,"model":self.provider.revision,"detector":getattr(self.detector,"revision",None),"policy":policy_revision,"prompt":prompt.strip(),"modality":modality}
        key=hashlib.sha256(json.dumps(scope,sort_keys=True).encode()).hexdigest()
        cached=self.cache.get(key,tenant_id=session.tenant_id,session_id=session.session_id)
        if cached:
            cached["detections"] = tuple(cached.get("detections", ()))
            return VisionObservation(**cached)
        result=self.provider.analyze(image_bytes,prompt.strip())
        if not isinstance(result,dict): raise ValueError("vision provider returned invalid response")
        summary,uncertainty,confidence=result.get("summary"),result.get("uncertainty"),result.get("confidence")
        if not isinstance(summary,str) or not summary.strip() or len(summary)>4000: raise ValueError("provider summary missing or invalid")
        if not isinstance(uncertainty,str) or not uncertainty.strip() or len(uncertainty)>1000: raise ValueError("provider must state uncertainty")
        if isinstance(confidence,bool) or not isinstance(confidence,(int,float)) or not 0<=confidence<=1: raise ValueError("provider confidence must be between 0 and 1")
        detections=tuple(asdict(d) for d in self.detector.detect(image_bytes) if isinstance(d,Detection)) if self.detector else ()
        # Consent may be revoked or the session may expire while inference runs.
        # Re-check immediately before constructing and caching the observation.
        require_session(session,modality,self.consent_verifier)
        observation=VisionObservation(hashlib.sha256(f"{session.session_id}:{source_hash}:{self.provider.revision}".encode()).hexdigest(),session.session_id,session.tenant_id,source_hash,datetime.now(timezone.utc).isoformat(),self.provider.revision,summary.strip(),uncertainty.strip(),float(confidence),detections=detections)
        self.cache.put(key,asdict(observation),tenant_id=session.tenant_id,session_id=session.session_id)
        return observation
