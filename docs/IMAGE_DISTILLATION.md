# Buddy Image Distillation

## Scope

Image distillation is a governed data and model-learning workflow. It is distinct from
Buddy's existing image generation, image cloning, image editing, embedding/indexing,
and media-quality evaluation features. Those capabilities may share consent, provenance,
and model-license infrastructure, but none of them alone proves vision-model training.

The policy contract is config/buddy-image-distillation-policy.json. The first runtime
slice is buddy/datasets/image_distillation.py; it performs item-level rights checks,
safe image decoding, canonicalization, metadata stripping, hashing, duplicate
fingerprinting, and deterministic group split assignment.

## Lifecycle

1. **Discover** an authorized source or user-provided asset. Public visibility is not
   permission to train.
2. **Verify rights** for the exact item: owner, license, evidence reference, explicit
   AI-training permission, model-training purpose, privacy review, attribution, and
   consent scope when applicable.
3. **Decode safely** using content sniffing, format/frame limits, byte/pixel/aspect
   bounds, decoder verification, and corruption rejection.
4. **Canonicalize** by applying EXIF orientation, converting to RGB, stripping
   embedded metadata, and writing a deterministic PNG derivative.
5. **Fingerprint** source bytes, canonical bytes, decoded pixels, and an average hash.
   Exact matches are duplicates; perceptual matches are candidates for human review.
   Nothing is automatically deleted.
6. **Annotate** with versioned captions/labels and annotator/model provenance. Machine
   captions are not ground truth; low-confidence and evaluation labels require review.
7. **Split** by source, subject/event, duplicate cluster, and derivative lineage.
   The locked holdout remains outside training and augmentation.
8. **Train** only after a compatible authorized vision/multimodal base checkpoint,
   processor, target registry membership, dataset approval, compute ticket, and
   independent evidence signing are verified.
9. **Evaluate** against immutable task-specific baselines and a locked holdout.
10. **Certify** only after exact-commit verification and independently verified signed
    receipts. SHA-256 hashes provide integrity, not signatures.

## Task families

- Classification, detection, segmentation, OCR/document understanding
- Visual question answering, image-text retrieval, captioning, grounding
- Image generation/editing and multimodal reasoning (separate capability contracts)

## Target architecture

The canonical architecture remains 120 independent targets: 65 MasterBots and 55
separate domain models. Image capability must be attached only to targets whose
approved mission and model architecture support it. This workflow must not silently
turn a text-only target into a vision model or merge model identities.

## Privacy and rights

Private user images remain private to that user's Buddy by default. They are not
contributed to shared datasets or shared-model training without explicit, scoped,
lawful authorization. Do not publish asset URLs, faces, OCR text, raw labels, private
annotations, or personal metadata. Consent, takedown, attribution, and rights lineage
must propagate to crops, resized variants, captions, embeddings, caches, and checkpoints
where applicable.

## Current implementation boundary

The initial ingestion primitive returns DATASET_REVIEW_REQUIRED, never
TRAINING_APPROVED. It does not yet provide a durable duplicate index, annotation
service, dataset-signing workflow, vision trainer, independent evaluator, or production
deployment. Those require separate implementation and evidence. The tests use tiny
synthetic fixtures only; no private or copyrighted training corpus is committed.


## DreamCo vision-training vertical slice

The current repository adds a bounded supervised image-classification worker:

- `buddy/training/vision_training.py` invokes the canonical `TrainingReadinessGate` inside the worker using externally pinned public-key fingerprints, exact source commit, signed dataset/ticket/compute/worker artifacts, and the canonical private holdout. It binds the gate-verified train and holdout hashes to the dataset manifest; callers cannot pass a boolean or caller-constructed gate result to authorize execution. The current worker is CPU-only. Accelerator execution remains blocked until the canonical signed worker policy exposes and verifies an explicit device allowlist.
- `buddy/evaluation/vision_evaluator.py` performs a no-gradient private-holdout evaluation.
- `scripts/build_image_training_corpus.py` builds a metadata index only after a separate signed dataset approval, item-level rights, commercial-use permission, privacy review, and group-preserving split validation.
- `scripts/evaluate_image_distillation.py` verifies the actual checkpoint hash and evaluation receipt.

This is not yet an implemented detector, segmentation model, OCR system, video model, audio model, or general multimodal model. Those remain separate task-specific training and evaluation projects. The new worker has not been run on a real approved image dataset, so no vision weights, metrics, or trained status are claimed. All generated checkpoints remain unreleased until the independent model-release gate approves them.


## Cryptographic provenance enforcement

The image corpus builder verifies an Ed25519 signature over the canonical dataset manifest. The public-key SHA-256 fingerprint must be provisioned outside the repository in `BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256`; a manifest's self-reported `signature_status: VERIFIED` or a non-empty receipt string is not proof. The verifier reports the signed payload digest and pinned key fingerprint.

Each asset row in the signed dataset manifest must also bind the SHA-256 digest of its asset-manifest file. This prevents an unsigned change to per-image privacy, training permission, commercial-use permission, or license metadata from being accepted after the dataset manifest was signed. Asset manifests must include an allowlisted license and rights-evidence reference. The corpus index remains `training_authorized: false`; the canonical five-prerequisite training gate is still required before any training run.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/training/vision_training.py](../buddy/training/vision_training.py); focused test: [tests/test_vision_training.py](../tests/test_vision_training.py).
