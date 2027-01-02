# Buddy Persona ↔ Media Studio Consent Integration

## Integration boundary

media_studio/integrations/buddy_persona_bridge.py connects a CustomBuddyPersona to the existing Media Studio ConsentVault. It accepts only an identity reference issued by that vault, requires an authenticated caller-provided consent-grant allowlist, checks the persona's separate voice-use or likeness-use approval, and delegates embedding retrieval to the vault's existing project-scope, revocation, HMAC, and file-integrity checks.

The allowlist must be produced by the authenticated application after verifying the current user's consent grant. Do not populate it from an arbitrary browser request, profile JSON, or untrusted client field. A project id alone is not authorization.

## Voice

The bridge can resolve a consented speaker embedding when the Stage 1 checkpoint is verified and loaded. It does not claim that this creates playable speech. The current MediaStudioModelRuntime reports voice_mel_generation based on Stage 1 weights, but voice_waveform_generation is false because the vocoder is not trained and no complete waveform path is certified. synthesize_voice therefore fails closed until the runtime advertises a verified waveform capability and an actual adapter is supplied.

## Avatar and likeness

Ordinary custom avatar appearance is represented by user-authored visual settings and the local geometric Pages preview; it does not require biometric enrollment. Real-person likeness conditioning is a separate path that requires explicit likeness-use consent and a verified face embedding. The current runtime reports face_identity_conditioning=false because the face identity encoder is not trained. The bridge therefore refuses identity-preserving generation.

## Consent and revocation

Consent is purpose-specific: voice_use_approved does not imply likeness_use_approved, and vice versa. The bridge calls the vault on every embedding resolution, so revoked or invalidated records are rejected by the vault. The authenticated consent-grant allowlist must also be refreshed when a grant is revoked.

## No false readiness

- No raw biometric media is stored in Buddy persona JSON.
- No voice clone is authorized by selecting a voice preset or regional pronunciation note.
- No generated audio or portrait is claimed when the runtime capability is unavailable.
- HMAC integrity is not encryption; vault database, embeddings, keys, and backups still need OS-level controls and encryption.
- Production release requires a trained waveform vocoder, trained identity model, independent evaluation, authenticated account authorization, audit trails, retention/deletion handling, and real-device end-to-end tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_local_media_catalog.py](tools/generate_buddy_local_media_catalog.py)
- [tools/generate_buddy_media_quality_lab.py](tools/generate_buddy_media_quality_lab.py)
- [tools/generate_buddy_multimodal_studio.py](tools/generate_buddy_multimodal_studio.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
