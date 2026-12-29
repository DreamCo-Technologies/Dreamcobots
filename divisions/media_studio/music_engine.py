"""Private, offline release paperwork and packaging of supplied, approved PCM files."""

import io
import json
import wave
import zipfile
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

from jsonschema import Draft202012Validator

from . import ExportUnavailable
from .consent_vault import ROOT, digest, encode, grants_for, require
from .formats import format_checker
from .music_capability_registry import OUTPUTS, build_music_capability_catalog

SCHEMA = json.loads((ROOT / "schemas/music_studio_manifest.schema.json").read_text())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=format_checker())
CAT = build_music_capability_catalog()


class SplitSheetError(ValueError):
    pass


def allocation(rows, pool, cents):
    """Largest remainders, breaking ties by stable account ID."""
    if type(cents) is not int or cents < 0:
        raise SplitSheetError("invalid pool")
    shares = {r["buddy_account_id"]: r[pool + "_bps"] for r in rows}
    if (
        len(shares) != len(rows)
        or any(type(v) is not int or v < 0 for v in shares.values())
        or sum(shares.values()) != 10000
    ):
        raise SplitSheetError("unique accounts and exactly 10000 bps per pool required")
    portions = {k: divmod(v * cents, 10000) for k, v in shares.items()}
    ranked = sorted(portions, key=lambda k: (-portions[k][1], k))
    extra = cents - sum(n for n, _ in portions.values())
    return {k: portions[k][0] + int(i < extra) for i, k in enumerate(ranked)}


def split_sheet(job):
    rows = job["split_sheet"]
    pools = {
        p: allocation(rows, p, job[p + "_cents"]) for p in ("master", "publishing")
    }
    return [
        {**r, **{p + "_cents": v[r["buddy_account_id"]] for p, v in pools.items()}}
        for r in rows
    ]


def validate_music(job):
    VALIDATOR.validate(job)
    split_sheet(job)
    gs = grants_for(job)
    if any(len({g[k] for g in gs}) != len(gs) for k in ["grant_id", "asset_sha256"]):
        raise ValueError("duplicate input")
    require(
        all(g["producer_account_id"] == job["producer_account_id"] for g in gs),
        "producer mismatch",
    )
    if type(job["capability_id"]) is not int or not all(
        s.strip()
        for s in (
            job["track_title"],
            job["primary_artist"],
            job["territory"],
            job["language"],
            *[p["party_name"] for p in job["split_sheet"]],
        )
    ):
        raise ValueError("invalid track data")
    i = job["capability_id"]
    if i in OUTPUTS and job["master_spec"]["format"] != OUTPUTS[i]:
        raise ValueError("wrong output format")
    if i in (23, 141, 145) and not job.get("isrc") and not job.get("iswc"):
        raise ValueError("supply a work or recording ID")


def check_clearance(job, g, rec, path):
    approval = rec.get("clearance", {})
    require(
        digest(encode(approval)) == g["clearance_sha256"]
        and approval.get("approved") is True
        and approval.get("asset_sha256") == g["asset_sha256"]
        and approval.get("no_uncleared_samples") is True
        and approval.get("territory") == job["territory"]
        and approval.get("purpose") == job["purpose"]
        and approval.get("release_id") == job["release_id"]
        and approval.get("language") == job["language"]
        and approval.get("producer_account_id") == job["producer_account_id"]
        and approval.get("capability_id") == job["capability_id"]
        and approval.get("rights_sha256") == digest(encode(rec["rights"]))
        and approval.get("sources")
        == sorted(x["asset_sha256"] for x in grants_for(job))
        and bool(approval.get("review_reference")),
        "missing or mismatched sample clearance",
    )
    if g["asset_type"].startswith("synthetic_"):
        require(
            approval.get("original_synthetic") is True,
            "original synthesis review required",
        )


def paperwork(job, proofs):
    i = job["capability_id"]
    people = split_sheet(job)
    credits = [{"name": r["party_name"], "role": r["role"]} for r in people]
    affiliations = [
        {
            k: v
            for k, v in r.items()
            if k in ("party_name", "pro_affiliation", "ipi_number", "publishing_bps")
        }
        for r in people
        if r["publishing_bps"]
    ]
    sources = [
        {
            k: g[k]
            for k in (
                "asset_sha256",
                "asset_type",
                "clearance_sha256",
                "talent_account_id",
            )
        }
        for g in proofs
    ]
    ids = {k: job[k] for k in ("isrc", "iswc") if k in job}
    windows = [
        {k: g[k] for k in ("grant_id", "starts_at", "expires_at_iso")} for g in proofs
    ]
    vocals = [
        x
        for x in sources
        if x["asset_type"]
        in ("singing_voice", "rap_voice", "adlib_pack", "synthetic_voice")
    ]
    payload = {
        1: people,
        2: people,
        3: sources,
        4: proofs,
        5: windows,
        6: {"proofs": proofs, "splits": people},
        21: affiliations,
        22: affiliations,
        23: ids,
        43: [s for s in sources if "instrument" in s["asset_type"]],
        61: vocals,
        62: {"language": job["language"], "voices": vocals},
        101: {"windows": windows, "rights": proofs},
        121: sources,
        141: ids,
        143: credits,
        144: affiliations,
        145: {"present": ids, "missing": sorted({"isrc", "iswc"} - ids.keys())},
        161: sources,
        162: credits,
        181: {"artist": job["primary_artist"], "credits": credits},
        182: [r for r in people if r["role"] == "label"],
    }
    if i in (61, 62) and not vocals:
        raise ValueError("vocal source required")
    if i == 101 and job["purpose"] != "sync":
        raise ValueError("sync approval required")
    return {
        "report": CAT[i].name,
        "title": job["track_title"],
        "artist": job["primary_artist"],
        "territory": job["territory"],
        "release_id": job["release_id"],
        "purpose": job["purpose"],
        "data": payload.get(i, []),
        "paid": False,
    }


def pcm(blob, spec):
    try:
        with wave.open(io.BytesIO(blob), "rb") as w:
            n = w.getnframes()
            rate = w.getframerate()
            channels = w.getnchannels()
            width = w.getsampwidth()
            if (
                not n
                or channels not in (1, 2)
                or rate != spec["sample_rate_hz"]
                or width * 8 != spec["bit_depth"]
                or len(w.readframes(n)) != n * width * channels
            ):
                raise ValueError("PCM mismatch or truncation")
            return {
                "frames": n,
                "channels": channels,
                "duration_seconds": str(Fraction(n, rate)),
                "sample_rate_hz": rate,
                "bit_depth": width * 8,
            }
    except (wave.Error, EOFError) as exc:
        raise ValueError("invalid WAV") from exc


def reviewed_ern(job, root, files):
    """Review a licensed partner's local test message with operator-supplied schema."""
    from lxml import etree

    folder = root / "ern"
    data = (folder / (job["ern_sha256"] + ".xml")).read_bytes()
    require(digest(data) == job["ern_sha256"] and len(data) <= 4194304, "ERN mismatch")
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    try:
        tree = etree.fromstring(data, parser)
        if (
            tree.getroottree().docinfo.doctype
            or tree.tag != "{http://ddex.net/xml/ern/43}NewReleaseMessage"
        ):
            raise ValueError("invalid message")
        schema = etree.XMLSchema(
            etree.parse(str(folder / "release-notification.xsd"), parser)
        )
        schema.assertValid(tree)
    except etree.LxmlError as exc:
        raise ValueError("invalid ERN schema or message") from exc

    def values(name):
        return [e.text for e in tree.iter("{*}" + name)]

    require(
        values("MessageControlType") == ["TestMessage"]
        and values("ISRC") == [job["isrc"].replace("-", "")]
        and job["track_title"] in values("TitleText")
        and job["primary_artist"] in values("DisplayArtistName")
        and values("FileName") == list(files),
        "test message metadata mismatch",
    )
    return data


def package(job, proofs, vault, report):
    i = job["capability_id"]
    if i not in OUTPUTS:
        raise ExportUnavailable("music", i, job["master_spec"]["format"])
    if OUTPUTS[i] == "JSON":
        return encode(report), "json"
    files = {}
    stats = []
    size = 0
    deliverables = proofs
    if i in (81, 142):
        # Keep supporting performers' source files out of master deliverables.
        deliverables = [g for g in proofs if g["asset_type"] == "stereo_master"]
        if len(deliverables) != 1:
            raise ValueError("one reviewed stereo master required")
    for idx, g in enumerate(deliverables, 1):
        path = Path(vault.assets[g["asset_sha256"]]["file"])
        size += path.stat().st_size
        if size > 67108864:
            raise ValueError("64 MiB local package limit")
        data = path.read_bytes()
        require(digest(data) == g["asset_sha256"], "source changed")
        stats.append(
            {**pcm(data, job["master_spec"]), "asset_sha256": g["asset_sha256"]}
        )
        files[f"asset-{idx:02}.wav"] = data
    if i in (41, 42, 83) and (len(stats) < 2 or len({s["frames"] for s in stats}) != 1):
        raise ValueError("aligned stems required")
    if i in (81, 142) and stats[0]["channels"] != 2:
        raise ValueError("one reviewed stereo master required")
    if i in (84, 85, 86, 87):
        from .music_quality import measure

        for stat, blob in zip(stats, files.values(), strict=True):
            stat.update(measure(blob, i, job["master_spec"]["target_lufs"]))
    report["data"] = stats
    if OUTPUTS[i] == "PCM_REPORT":
        return encode(report), "json"
    if i == 142:
        files["release.xml"] = reviewed_ern(job, Path(vault.db).parent, files)
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w") as z:
        for name, b in files.items():
            z.writestr(name, b)
        z.writestr("report.json", encode(report))
        z.writestr("splits.json", encode(split_sheet(job)))
    return target.getvalue(), "zip"


class BuddyMusicEngine:
    def __init__(self, vault):
        self.vault = vault

    def produce_master_release(self, manifest, *, producer):
        job = json.loads(encode(manifest))
        validate_music(job)
        require(job["producer_account_id"] == producer, "wrong producer")
        require(
            all(
                r["buddy_account_id"] in self.vault.accounts for r in job["split_sheet"]
            ),
            "inactive split account",
        )
        rid = job["release_id"]
        with self.vault.transaction() as con:
            proofs = self.vault.proofs(con, job)
            output, ext = package(job, proofs, self.vault, paperwork(job, proofs))
            require(self.vault.proofs(con, job) == proofs, "rights changed")
            core = {
                "release_id": rid,
                "capability_id": job["capability_id"],
                "producer": producer,
                "verified_consent_proofs": proofs,
                "manifest_sha256": digest(encode(job)),
                "output_sha256": digest(output),
                "format": ext,
                "sample_clearance_status": "DECLARED_INPUTS_REVIEWED",
                "paid": False,
                "distributed": False,
                "loudness_verified": False,
                "executed_at": datetime.now(UTC).isoformat(),
            }
            receipt = {**core, "chain_of_title_receipt_sha256": digest(encode(core))}
            con.execute(
                "INSERT INTO jobs VALUES(?,?,?)",
                ("music:" + rid, encode(receipt).decode(), output),
            )
            self.vault.ledger.save_sheet(
                con, job, split_sheet(job), receipt["chain_of_title_receipt_sha256"]
            )
        return receipt, output
