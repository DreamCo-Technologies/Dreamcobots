"""Private, single-studio approval log. Public keys and rights come from trusted operators."""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from jsonschema import Draft202012Validator, FormatChecker

from buddy.media.consent import ConsentRegistry, sha256_file
from buddy.media.sellability_gate import decide

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads(
    (ROOT / "schemas/hollywood_studio_manifest.schema.json").read_text()
)
Draft202012Validator.check_schema(SCHEMA)
VALIDATE = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


class ConsentViolationError(PermissionError):
    pass


def require(check, reason):
    if not check:
        raise ConsentViolationError(reason)


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def instant(value):
    return datetime.fromisoformat(value)


def grants_for(job):
    if "release_id" in job:
        return job["vocal_and_instrument_grants"]
    return job["consent_grants"]


def validate(job):
    if "release_id" in job:
        from .music_engine import validate_music

        return validate_music(job)
    VALIDATE.validate(job)
    grants = job["consent_grants"]
    require(len({g["grant_id"] for g in grants}) == len(grants), "duplicate grant")
    require(sum(g["royalty_bps"] for g in grants) <= 10000, "excess royalties")
    require(
        all(
            type(n) is int
            for n in [
                job["capability_id"],
                job["gross_cents"],
                *[g["royalty_bps"] for g in grants],
                *[c[k] for c in job["cues"] for k in ("start", "end")],
            ]
        ),
        "integer fields required",
    )
    for c in job["cues"]:
        require(
            c["start"] < c["end"] and c["text"].strip() and c["speaker"].strip(),
            "invalid cue",
        )


def challenge(job, grant_id, action):
    return encode(["buddy-studio-v1", action, grant_id, job])


class BuddyConsentVault:
    """Supply current verified account keys and reviewed asset metadata outside the job."""

    def __init__(self, db, accounts, assets, registry):
        self.db = db
        self.accounts = accounts
        self.assets = assets
        self.registry = ConsentRegistry(registry)
        with self.transaction() as con:
            ddl = """
            CREATE TABLE IF NOT EXISTS events(
              grant_id TEXT, action TEXT, contract TEXT, signature TEXT, recorded TEXT,
              PRIMARY KEY(grant_id,action));
            CREATE TABLE IF NOT EXISTS jobs(job_id TEXT PRIMARY KEY, receipt TEXT, artifact BLOB);
            """
            con.executescript(ddl)

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            yield con

    def _verify(self, job, g, action, sig):
        talent = g["talent_account_id"]
        producer = job["producer_account_id"]
        actor = producer if action == "accept" else talent
        require(actor in self.accounts, "inactive account")
        if action != "revoke":
            require(
                producer in self.accounts
                and talent in self.accounts
                and self.accounts[producer] != self.accounts[talent],
                "two distinct verified accounts required",
            )
        try:
            key = Ed25519PublicKey.from_public_bytes(self.accounts[actor])
            key.verify(bytes.fromhex(sig), challenge(job, g["grant_id"], action))
        except (InvalidSignature, TypeError, ValueError) as err:
            raise ConsentViolationError("invalid signature") from err

    def record(self, job, grant_id, action, signature):
        job = json.loads(encode(job))
        validate(job)
        require(action in ("offer", "accept", "revoke"), "invalid action")
        g = next((g for g in grants_for(job) if g["grant_id"] == grant_id), None)
        require(g, "unknown grant")
        with self.transaction() as con:
            self._verify(job, g, action, signature)
            contract = encode(job).decode()
            events = dict(
                con.execute(
                    "SELECT action,contract FROM events WHERE grant_id=?", (grant_id,)
                )
            )
            require(
                action not in events and "revoke" not in events, "duplicate or revoked"
            )
            if action != "offer":
                require(events.get("offer") == contract, "missing or mismatched offer")
            con.execute(
                "INSERT INTO events VALUES(?,?,?,?,?)",
                (
                    grant_id,
                    action,
                    contract,
                    signature,
                    datetime.now(UTC).isoformat(),
                ),
            )
        return digest(contract.encode())

    def proofs(self, con, job):
        validate(job)
        proofs = []
        for g in grants_for(job):
            gid = g["grant_id"]
            events = {
                a: (c, s, t)
                for a, c, s, t in con.execute(
                    "SELECT action,contract,signature,recorded FROM events WHERE grant_id=?",
                    (gid,),
                )
            }
            require("revoke" not in events, "revoked")
            for action in ("offer", "accept"):
                require(
                    action in events and events[action][0] == encode(job).decode(),
                    "missing approval or outside approved scope",
                )
                self._verify(job, g, action, events[action][1])
            sha = g["asset_sha256"]
            rec = self.assets.get(sha)
            require(
                rec
                and rec["talent"] == g["talent_account_id"]
                and rec["type"] == g["asset_type"],
                "asset mismatch",
            )
            rights = rec["rights"]
            require(
                rights.get("provenance_hash") == sha
                and rights.get("commercial_redistribution_allowed") is True
                and decide(rights)["decision"] == "sellable",
                "rights blocked",
            )
            path = Path(rec["file"])
            require(path.is_file() and sha256_file(path) == sha, "file mismatch")
            if "release_id" in job:
                from .music_engine import check_clearance

                check_clearance(job, g, rec, path)
            if g["asset_type"] in {
                "voice",
                "likeness_image",
                "full_performance_avatar",
                "singing_voice",
                "rap_voice",
                "adlib_pack",
            }:
                kinds = {
                    "voice": ["voice"],
                    "singing_voice": ["voice"],
                    "rap_voice": ["voice"],
                    "adlib_pack": ["voice"],
                    "likeness_image": ["image"],
                    "full_performance_avatar": ["voice", "image"],
                }
                for kind in kinds[g["asset_type"]]:
                    consent = self.registry.require(path, kind, job["purpose"])
                    require(
                        consent.granted_by == rec["talent"]
                        and consent.reference_sha256 == sha,
                        "talent mismatch",
                    )
            require(
                instant(g["starts_at"])
                <= datetime.now(UTC)
                < instant(g["expires_at_iso"]),
                "inactive or expired",
            )
            proofs.append(
                {
                    **g,
                    "contract_sha256": digest(encode(job)),
                    "rights_sha256": digest(encode(rights)),
                    "approval_times": {k: v[2] for k, v in events.items()},
                }
            )
        return proofs
