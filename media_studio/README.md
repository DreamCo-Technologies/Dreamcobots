# DreamCo Media Studio — local engine foundation

This package is a self-hosted PyTorch research and production foundation. It contains local model architectures and a consent ledger; it does **not** ship pretrained weights, licensed training corpora, production-grade face recognition, a complete TTS phonemizer, or a finished commercial media product.

## Scope in this change

- Stage 1 identity encoders and conditional acoustic model interfaces.
- Consent ledger with friend-side redemption, single-use hashed invites, revocation, HMAC verification, and embedding-file integrity checks.
- Stage 2 latent image DiT, factorized spatio-temporal video network, and audio-conditioned lip-sync network.
- Training entry point that refuses empty datasets and never substitutes random noise for real training data.
- Contract tests for shapes and consent behavior.

## Security and consent boundaries

- Friend consent must be submitted by the invited friend through the redemption flow. A requester cannot assert consent on another person's behalf.
- Consent is project-scoped and revocable. Revocation blocks subsequent embedding loads.
- Set `DREAMCO_VAULT_KEY` to a high-entropy secret (at least 32 bytes). There is no development fallback key.
- HMAC provides integrity/authenticity, **not encryption**. Protect the local disk and backups; production deployment must add OS-backed encryption/key management and access controls.
- The ledger is not legal proof of identity or a substitute for a valid consent process.
- Only use likeness/voice data from the person who supplied it with informed authorization. No impersonation or deceptive use.

## Honest model status

All networks initialize randomly. They are architecture prototypes until trained on rights-cleared data and evaluated. The code must not label untrained weights as trained or media output as production-ready. Synthetic identity vectors are conditioning placeholders, not renderable faces or voices by themselves.

## Install and test

From the repository root:

```bash
python -m pip install -e ./media_studio
python -m pytest media_studio/tests
```

The package declares PyTorch and torchaudio. CUDA is optional; CPU tests cover small tensor contracts. Full training requires curated, consented, rights-cleared datasets and substantial compute.

## Dataset layout for Stage 1

```text
data/train_audio/
  speaker_001/
    clip_001.wav
    clip_001.txt
    clip_002.wav
    clip_002.txt
```

Every WAV needs a matching transcript. Empty/malformed datasets fail closed. Dataset rights and speaker consent must be documented before training.

## Repository boundary

The canonical repository is currently `DreamCo-Technologies/Dreamcobots`. The dedicated `dreamco-media-studio` repository was not found in the connected GitHub account, and this GitHub connection does not expose repository creation. This package is therefore isolated under `media_studio/` so it can be extracted into the dedicated repository later without mixing it into Buddy's core runtime.
