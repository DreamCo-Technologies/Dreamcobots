# Buddy Hollywood Studio

This local prototype extends Buddy Media Foundry with ten studio work groups. Their 200 IDs are scoped to this catalog and do not change the fleet taxonomy. Use Python 3.12 from repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r divisions/media_studio/requirements.txt
python -m pytest -q tests/test_hollywood_studio.py
python scripts/build_seo_site.py --check
```

The portal integration test runs the complete offer, acceptance, WebVTT export and revocation cycle with temporary fixture identities. See the sample fixture for exact JSON. The package works without external services once dependencies are installed. For an offline machine, use pip download on a connected machine with matching Python and platform, then install with --no-index --find-links pointing at that wheel directory.

## Operator setup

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
3. Map the reviewed SHA-256 in reviewed.json to an object with file (absolute private path), talent (verified account ID), type (manifest asset_type) and rights (the approved buddy.media.sellability_gate record with provenance_hash equal to the file digest). This deployment requires two distinct parties even for synthetic originals. No account self-registration, automatic identity proof or biometric recognition is provided.
4. Prepare job.json against schemas/hollywood_studio_manifest.schema.json. Enter integer start-inclusive, end-exclusive frame indices and supplied text and speaker labels. For viewer retention, use decimal viewer counts in text. For a graphic use a single cue. Every change requires new signatures and new grant IDs. Use a fresh job ID for every output. The signed manifest includes all participants, file digests, royalty basis points, release terms and output. Never sign without reviewing the exact job.
5. Sign each action offline with `python -m divisions.media_studio.portal job.json grant1 offer signing.pem`. The talent submits offer, then the producer signs and submits accept using their own key. Enter job JSON, grant ID and signature in the portal. Repeat for every grant. The producer selects execute to obtain the private file and receipt. Talent can sign revoke on the original job to block subsequent use of that grant. Revocation does not delete prior receipts or recall delivered files.
6. REST clients send the same bearer token to POST /upload (raw bytes, max 16 MiB) or POST /studio/{action} (JSON containing job, grant_id and signature, max 1 MiB). Execute needs only job. Keep a trusted external copy of the receipt hash for BuddyHollywoodEngine.verify. SQLite stores sensitive plaintext job data, signatures and outputs. Restrict access, back up securely and manage retention. Local database administrators can modify or roll back storage. The digest alone does not establish immutable history.

## Export boundaries

FORMATS in hollywood_engine.py enumerates private document outputs. Frame and sample calculations use rational rates. Captioning needs supplied cues. Royalty estimates round down to cents and leave the balance unallocated. A grant share does not establish composer ownership. SVG guides are illustrative. Several IDs share one manifest snapshot. No seed replay, legal opinion, rights registration, live payouts, model training, rendering, broadcast certification or automatic publishing occurs. C2PA requests and unavailable adapters fail closed.

Regenerate public_docs/hollywood-studio.md and the static Pages file with `python scripts/build_seo_site.py`. The generator reads the curated catalog and output map and updates shared navigation and the sitemap. Keep all private assets and contracts out of catalog.txt. The showcase is independent of the private portal.
