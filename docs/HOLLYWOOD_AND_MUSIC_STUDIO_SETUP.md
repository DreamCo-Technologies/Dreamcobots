# Buddy Hollywood & Music Studio

## Run the private demo

From the repository root with Python 3.12, use a virtual environment.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r divisions/media_studio/requirements.txt
python -m divisions.media_studio.music_demo
```

Open http://127.0.0.1:8080 and select Music entry 1. Open the temporary manifest printed by the command. Use grant ID `demo-grant-0`. Switch the action first and paste the corresponding temporary token and signature from the terminal. Submit offer as artist and acceptance as label. Preview the splits, export as label and download the JSON and receipt. Revoke as artist. A subsequent export is denied. Ctrl+C stops the server. Both temporary identities are controlled by the same person for testing. Never use those identities, fixture data or automatically created test clearances for real releases.

## Run the combined service

After the operator setup below, launch `python -m uvicorn divisions.media_studio.api_server:app --host 127.0.0.1 --port 8080`. The original portal factory also serves this UI. Keep BUDDY_STUDIO_HOME outside the repository. It defaults to ~/.buddy-studio for api_server.

- GET /health counts catalog entries. GET /api/v1/capabilities/music or /api/v1/capabilities/hollywood lists the catalog with optional division filter. Empty formats mean planned. Several entries share a report or packaging operation.
- POST /api/v1/accounts/register queues account_id and public_key for independent identity review in the ledger applications table. Verify the owner and exact key independently. Registration confers no access.
- POST /api/v1/consent/grants takes job, grant_id, action (offer or accept) and signature. POST /api/v1/consent/grants/{id}/revoke takes the same job and talent's revoke signature. Every action signs the complete original manifest via the portal CLI described below. A Hollywood offer cannot authorize a music job. Grant IDs are unique across the studio.
- POST /api/v1/music/preview returns unsigned, unpaid estimates to the specified producer. POST /api/v1/music/produce and /api/v1/hollywood/execute accept raw signed-job manifests. Results contain a receipt plus output text or zip_base64. See the integration tests for actual requests. For music receipts use the key music: followed by release_id in the shared jobs table. A job ID is single use. SQLite data survives normal restarts.
- Music entries 1 and 2 allocate master_cents and publishing_cents separately. Use integer cents in the same currency. Largest remainder rounding resolves ties by account ID. A party appears once and each rights pool must sum to 10,000 basis points. All payees need active accounts. A split sheet is an estimate, without payment execution or separate payee signatures.

## Review music sources

Use schemas/music_studio_manifest.schema.json and the example in music_demo.py. Complete every source approval before requesting signatures. The approval record must be prepared by a trusted reviewer independently of the uploader.

For each file digest in reviewed.json add a clearance object. Include approved and no_uncleared_samples set to true only after manual review, a review_reference, asset_sha256, rights_sha256, the sorted list of all release input digests as sources, and the exact release_id, producer_account_id, language, purpose, territory and capability_id. Synthetic voices and instruments also need original_synthetic approval. Compute each JSON digest with digest(encode(value)) from consent_vault.py. Put the clearance object's digest in the grant as clearance_sha256. File approval requires the canonical rights gate as well. Singing, rap and ad-lib files also require an exact voice record. Declare supporting inputs even when exporting an already mixed master. A reviewer must identify every performer and source. The system cannot discover concealed samples or verify that the supplied file contains only the declared performers.

Use a fresh reviewed manifest for each export. Entry 41 packages all approved inputs as aligned PCM stems. Only include stems intended for that private archive. Entries 81 and 142 package one supplied stereo master and omit supporting audio. PCM inspection checks frame count, sample rate, channel count and depth. Entries 84–87 measure integrated loudness relative to target, estimate peak level at 4× oversampling, compute stereo correlation and check mono cancellation. These are diagnostic reports. No mastering, automatic gain adjustment or broadcast certification occurs. Packages contain private splits and are for internal review only. Input files for audio packaging total at most 64 MiB.

Entry 142 is an offline test adapter. Obtain the applicable DDEX implementation licence and a trusted local ERN 4.3 schema bundle before use. Install the XSD as ern/release-notification.xsd under the private operator directory with its dependencies. Place a partner-supplied TestMessage at ern/{ern_sha256}.xml. Bind its digest into the signed job. The supported subset expects one ISRC, matching title and display artist, and one FileName of asset-01.wav. The adapter checks the XML against the supplied XSD and selected metadata. CI uses a small fixture schema. Real partner conformance, deal validation, assignment of ISRC/ISWC identifiers and DSP delivery remain unverified. See https://ern.ddex.net/electronic-release-notification-message-suite-part-1-definitions-of-messages/1-introduction/.

## Operator-managed ledger

Choose one private home per studio. For new installations use a directory with mode 0700 and an empty reviewed.json file. Leave verified.json absent to use the ledger account directory. Existing installations with verified.json continue to use the file directory described below. Do not switch authentication modes during a running session. Existing SQLite jobs and events are preserved. Old enrollment.db applications require resubmission, and earlier exports do not acquire retroactive royalty sheets.

SQLite is the default. To select PostgreSQL for the unified server, install requirements-local.txt and provide BUDDY_STUDIO_DSN to the server and operator commands through your private environment. Use a dedicated empty database per studio with a restricted role and trusted connection. Changing backends does not migrate records. Test restores before switching. Store the encrypted backups of the database, source files, reviews and account records under restricted access. The local file review and exact-reference registry stay under BUDDY_STUDIO_HOME for either backend. No automatic failover occurs.

In ledger mode the operator verifies applicant identity and the exact public key independently, then runs these commands from a private terminal with BUDDY_STUDIO_HOME set. Activation prints the only copy of the access token. Deliver it privately. Disable removes access on subsequent requests.

```sh
python -m divisions.media_studio.ledger_store activate "$ACCOUNT_ID" --verified-key "$PUBLIC_KEY_HEX"
python -m divisions.media_studio.ledger_store disable "$ACCOUNT_ID"
```

A release export and its split sheet commit together. Portal section 05 or POST /api/v1/music/escrow/{release_id}/{action} with bearer authorization and an empty JSON object operates a simulation. Start with status. The producer selects hold. Each payee selects approve under their own account, including a producer who has a share. Only the producer can release after everyone approves. Dispute freezes the simulation. Cancel ends a held or disputed case. Release rechecks rights, consent and active parties before inserting credits. Participants see their own credits and the producer sees the whole statement. The simulation has no bank integration, real balance, payment authority or funds in custody.

To try this in the disposable demo, use demo01 in section 05 after exporting and before revoking. Switch between artist and label tokens. Restart persistence tests use durable private directories. The demo itself deletes its temporary storage on exit.

## Optional local model analysis

Install divisions/media_studio/requirements-local.txt for ONNX Runtime CPU and PostgreSQL support. Supply only independently reviewed, licensed, self-contained ONNX models. No checkpoints ship with Buddy. A trusted operator places models/{model_sha256}.onnx and models/approved.json in the private studio home. The JSON maps the exact model digest to an object with approved set to true, modality, license_reference and, for WAV, sample_rate_hz. Run untrusted material outside this service in an isolated review environment. The inference runner is in-process and is not a model sandbox.

Before both parties sign, add model_analysis with modality, source_sha256 and model_sha256 to the job. The source must be among the signed grants. POST the complete job as the producer to /api/v1/models/dry-run for an approval and file check or /api/v1/models/analyze for real execution. The dry run never loads weights. Missing dependencies or models block inference. Results are cached by signed manifest, with permissions and weights checked before reuse. The server returns at most 128 finite floating-point scores. No training, voice generation or cloud fallback occurs.

Audio and voice use 16/24/32-bit signed WAV with shape [1, channels, samples], mono or stereo, up to two million frames. Image uses RGB [1, 3, height, width]. Video uses an animated GIF, PNG or WebP as RGB [1, frames, 3, height, width] with up to 64 frames. Image values are divided by 255. Visual inputs are limited to four million total pixels. All inputs are float32. Local tests build a small arithmetic graph to verify transport and computation. They do not evaluate a trained model.

## Verification and publication

```sh
python -m pip install -r divisions/media_studio/requirements-ci.txt
python -m pytest -q tests/test_hollywood_studio.py tests/test_hollywood_consent_vault.py tests/test_hollywood_seo_nav.py tests/test_music_studio.py tests/test_media_studio_api.py tests/test_studio_ledger_escrow.py tests/test_studio_model_adapters.py
python scripts/build_seo_site.py --check
```

Run the builder without --check to regenerate both Markdown pages, HTML, navigation and sitemap. Only approved catalog text belongs on Pages. The existing Deploy Buddy Website workflow calls media-studio-and-seo.yml before building. Its manual main-branch release gate remains in force. The private API stays local.

## Operator setup for file-based accounts

Use an isolated local OS account. Keep all files below outside Git and Pages on a protected volume. Create a new home for each studio. Only the operator can provision accounts, approve assets or administer storage.

```sh
set -C
umask 077
export BUDDY_STUDIO_HOME="$HOME/.buddy-studio"
mkdir -m 700 "$BUDDY_STUDIO_HOME"
printf '{}\n' > "$BUDDY_STUDIO_HOME/reviewed.json"
printf '{}\n' > "$BUDDY_STUDIO_HOME/verified.json"
python -m uvicorn divisions.media_studio.portal:create_app --factory --host 127.0.0.1 --port 8765
```

Run setup once. Restart with the export and uvicorn commands only. Open http://127.0.0.1:8765 on that machine. Keep this service on loopback. Do not expose it as a public marketplace.

1. Independently verify each Buddy account and key ownership. Each party creates their own Ed25519 private PEM with `openssl genpkey -algorithm ED25519 -out signing.pem` in their private directory under umask 077. Export only the raw public key as hex with `openssl pkey -in signing.pem -pubout -outform DER | tail -c 32 | xxd -p -c 32`. The operator creates distinct random bearer tokens with `openssl rand -hex 32` and securely delivers them to their owners. Store only the SHA-256 of the ASCII token without its newline. In verified.json map each account ID to an object with public_key and token_sha256 hex strings. Remove inactive accounts. Replace config files atomically between requests.
2. Upload with the talent token. The portal writes under quarantine by account digest and content digest. Review files in isolation, verify ownership, scan for hazards and match performer identity manually. Reject unknown subjects and unverified originals. For real people, use buddy.media.consent.ConsentRegistry on consent.json to register the exact file, kind (voice or image), verified account ID as granted_by, attestation and purpose. An avatar requires both kinds. Never infer consent from an upload.
3. Map the reviewed SHA-256 in reviewed.json to an object with file (absolute private path), talent (verified account ID), type (manifest asset_type) and rights (the approved buddy.media.sellability_gate record with provenance_hash equal to the file digest). This deployment requires two distinct parties even for synthetic originals. No account self-verification, automatic identity proof or biometric recognition is provided.
4. Prepare job.json against schemas/hollywood_studio_manifest.schema.json. Enter integer start-inclusive, end-exclusive frame indices and supplied text and speaker labels. For viewer retention, use decimal viewer counts in text. For a graphic use a single cue. Every change requires new signatures and new grant IDs. Use a fresh job ID for every output. The signed manifest includes all participants, file digests, royalty basis points, release terms and output. Never sign without reviewing the exact job.
5. Sign each action offline with `python -m divisions.media_studio.portal job.json grant1 offer signing.pem`. The talent submits offer, then the producer signs and submits accept using their own key. Enter job JSON, grant ID and signature in the portal. Repeat for every grant. The producer selects execute to obtain the private file and receipt. Talent can sign revoke on the original job to block subsequent use of that grant. Revocation does not delete prior receipts or recall delivered files.
6. REST clients send the same bearer token to POST /upload (raw bytes, max 16 MiB) or POST /studio/{action} (JSON containing job, grant_id and signature, max 1 MiB). Execute needs only job. Keep a trusted external copy of the receipt hash for BuddyHollywoodEngine.verify. SQLite stores sensitive plaintext job data, signatures and outputs. Restrict access, back up securely and manage retention. Local database administrators can modify or roll back storage. The digest alone does not establish immutable history.

## Hollywood export boundaries

FORMATS in hollywood_engine.py enumerates private document outputs. Frame and sample calculations use rational rates. Captioning needs supplied cues. Royalty estimates round down to cents and leave the balance unallocated. A grant share does not establish composer ownership. SVG guides are illustrative. Several IDs share one manifest snapshot. No seed replay, legal opinion, rights registration, live payouts, model training, rendering, broadcast certification or automatic publishing occurs. C2PA requests and unavailable adapters fail closed.

Regenerate public_docs/hollywood-studio.md and the static Pages file with `python scripts/build_seo_site.py`. The generator reads the curated catalog and output map and updates shared navigation and the sitemap. Keep all private assets and contracts out of catalog.txt. The showcase is independent of the private portal.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_multimodal_studio.py](tools/generate_buddy_multimodal_studio.py)
- [tools/validate_buddy_connection_setup_guides.py](tools/validate_buddy_connection_setup_guides.py)
- [website/buddy-interface-studio.html](website/buddy-interface-studio.html)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-interface-studio.test.mjs](tests/buddy-interface-studio.test.mjs)
