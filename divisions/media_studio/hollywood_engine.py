"""Private sidecar and production paperwork exports. No implicit renderer fallback."""

import json
from datetime import UTC, datetime
from fractions import Fraction
from html import escape

from . import ExportUnavailable
from .capability_registry import build_capability_catalog
from .consent_vault import digest, encode, require, validate

FORMATS = {
    7: ["JSON"],
    11: ["JSON"],
    19: ["JSON"],
    41: ["JSON"],
    61: ["JSON"],
    103: ["JSON"],
    119: ["JSON"],
    133: ["JSON"],
    144: ["SRT", "VTT"],
    150: ["SVG"],
    165: ["JSON"],
    180: ["SVG"],
    194: ["JSON"],
    200: ["JSON"],
}


def clock(ms, vtt):
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}" + ("." if vtt else ",") + f"{ms:03}"


def paperwork(job, proofs):
    cap = job["capability_id"]
    spec = job["output_spec"]
    fmt = spec["format"]
    if fmt not in FORMATS.get(cap, []) or spec["embed_c2pa"]:
        raise ExportUnavailable("hollywood", cap, fmt)
    rate = spec["frame_rate"]
    fps = {23.976: Fraction(24000, 1001), 29.97: Fraction(30000, 1001)}.get(
        rate, Fraction(rate)
    )
    cues = job["cues"]
    if cap in (11, 19, 194, 200):
        return encode(
            {
                "job": job,
                "proofs": proofs,
                "scope": "private manifest and evidence only",
            }
        )
    if cap == 7:
        splits = [
            {
                "grant": g["grant_id"],
                "cents": job["gross_cents"] * g["royalty_bps"] // 10000,
            }
            for g in proofs
        ]
        return encode(
            {
                "estimates": splits,
                "unallocated_cents": job["gross_cents"]
                - sum(s["cents"] for s in splits),
                "paid": False,
            }
        )
    require(
        cues and cues == sorted(cues, key=lambda c: c["start"]), "ordered cues required"
    )
    if cap == 144:
        vtt = fmt == "VTT"
        lines = ["WEBVTT", ""] if vtt else []
        for i, c in enumerate(cues, 1):
            start, end = [
                clock(round(c[k] * 1000 / fps), vtt) for k in ("start", "end")
            ]
            lines.extend(
                [
                    str(i),
                    f"{start} --> {end}",
                    escape(c["speaker"] + ": " + c["text"], quote=False),
                    "",
                ]
            )
        return ("\n".join(lines) + "\n").encode()
    if cap in (150, 180):
        require(len(cues) == 1, "one graphic at a time")
        w, h = (1080, 1920) if cap == 180 else (1920, 1080)
        x, y = (110, 1480) if cap == 180 else (120, 890)
        label = escape(cues[0]["text"])
        require(len(label) <= 120, "graphic too long")
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
            f'<rect x="{x - 20}" y="{y - 64}" width="800" height="100" fill="#112039"/>'
            f'<text x="{x}" y="{y}" fill="white" font-size="44">{label}</text>'
            + (
                '<rect x="80" y="220" width="840" height="1360" stroke="#44e3bc" fill="none"/>'
                if cap == 180
                else ""
            )
            + "</svg>"
        ).encode()
    if cap == 61:
        return encode(
            [
                {
                    "drawing": c["text"],
                    "first_frame": c["start"],
                    "hold_frames": c["end"] - c["start"],
                }
                for c in cues
            ]
        )
    if cap == 165:
        counts = [int(c["text"]) for c in cues]
        require(all(n >= 0 for n in counts) and counts[0] > 0, "invalid viewer counts")
        return encode(
            [
                {
                    "frame": c["start"],
                    "viewers": n,
                    "relative_percent": round(100 * n / counts[0], 2),
                }
                for c, n in zip(cues, counts)
            ]
        )
    data = [
        {
            **c,
            "start_seconds": str(c["start"] / fps),
            "duration_seconds": str((c["end"] - c["start"]) / fps),
            "sample_96000": round(96000 * c["start"] / fps),
        }
        for c in cues
    ]
    if cap == 133:
        return encode(
            [
                {
                    "timestamp": clock(round(c["start"] * 1000 / fps), True),
                    "chapter": c["text"],
                }
                for c in cues
            ]
        )
    return encode(
        {
            "fps": str(fps),
            "cues": data,
            "splits_bps": {g["grant_id"]: g["royalty_bps"] for g in proofs},
        }
    )


class BuddyHollywoodEngine:
    def __init__(self, vault):
        self.vault = vault
        self.catalog = build_capability_catalog()

    def execute_studio_job(self, manifest, *, producer):
        job = json.loads(encode(manifest))
        require("release_id" not in job, "expected Hollywood job")
        validate(job)
        require(job["producer_account_id"] == producer, "wrong producer")
        with self.vault.transaction() as con:
            proofs = self.vault.proofs(con, job)
            data = paperwork(job, proofs)
            require(self.vault.proofs(con, job) == proofs, "rights changed")
            core = {
                "status": "private_sidecar",
                "job_id": job["job_id"],
                "capability_id": job["capability_id"],
                "producer": producer,
                "verified_consent_proofs": proofs,
                "manifest_sha256": digest(encode(job)),
                "output_sha256": digest(data),
                "format": job["output_spec"]["format"],
                "c2pa_provenance_embedded": False,
                "executed_at": datetime.now(UTC).isoformat(),
            }
            receipt = {**core, "chain_of_title_receipt_sha256": digest(encode(core))}
            con.execute(
                "INSERT INTO jobs VALUES(?,?,?)",
                (job["job_id"], encode(receipt).decode(), data),
            )
        return receipt, data

    def verify(self, job_id, expected_hash):
        with self.vault.transaction() as con:
            row = con.execute(
                "SELECT receipt,artifact FROM jobs WHERE job_id=?", (job_id,)
            ).fetchone()
            if not row:
                return False
            core = json.loads(row[0])
            return (
                core.pop("chain_of_title_receipt_sha256")
                == expected_hash
                == digest(encode(core))
                and digest(row[1]) == core["output_sha256"]
            )
