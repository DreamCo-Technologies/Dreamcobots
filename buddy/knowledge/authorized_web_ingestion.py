"""Import a bounded, explicitly authorized web export without any network access."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import tempfile
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "dreamco.authorized_web_review.v1"
MAX_BYTES = 1_048_576
MAX_SOURCE_WORDS = 50_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
PII = re.compile(
    r"(?i)(?:\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|"
    r"\b\d{3}[- .]\d{3}[- .]\d{4}\b|\b\d{3}-\d{2}-\d{4}\b|"
    r"\b(?:password|api[_ -]?key|access[_ -]?token)\s*[:=]|"
    r"https?://[^\s/@]+:[^\s/@]+@|\b(?:u/|@)[A-Za-z0-9_-]{2,})"
)
WORDS = re.compile(r"[^\W_]+", re.UNICODE)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value: dict) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _json(raw: bytes) -> dict:
    def reject(_):
        raise ValueError("nonfinite JSON value")

    value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=reject)
    if not isinstance(value, dict):
        raise TypeError("JSON root must be an object")
    return value


def _read(root: Path, name: str) -> bytes:
    if not isinstance(name, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name
    ):
        raise ValueError("input must be a single local filename")
    if root.resolve() != root.absolute() or not root.is_dir():
        raise ValueError("input directory must be real and local")
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    with os.fdopen(os.open(root / name, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError("input must be a bounded regular file")
        raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or len(raw) != info.st_size:
            raise ValueError("input exceeded bound or changed during read")
        return raw


def _keys(value: dict, expected: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError("missing or unknown record fields")


def _id(value: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("invalid bounded identifier")
    return value


def _text(value: str, limit: int) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value.encode("utf-8")) > limit
    ):
        raise ValueError("missing or oversized text")
    if PII.search(value) or any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise PermissionError(
            "possible personal or credential material requires private review"
        )
    return value


def _validate_rights(manifest: dict, now: datetime) -> dict:
    rights = manifest["rights"]
    _keys(
        rights,
        {
            "permission_ref",
            "reviewer_ref",
            "expires_at",
            "permitted_uses",
            "attribution",
            "license",
            "rights_reviewed",
            "training_consent",
            "provider_permission_ref",
            "commercial_clearance_ref",
            "sharealike_reviewed",
        },
    )
    for field in (
        "permission_ref",
        "reviewer_ref",
        "provider_permission_ref",
        "commercial_clearance_ref",
    ):
        _id(rights[field])
    if rights["rights_reviewed"] is not True or rights["training_consent"] is not True:
        raise PermissionError("explicit reviewed rights and training consent required")
    if rights["permitted_uses"] != ["local_review", "training_candidate"]:
        raise PermissionError(
            "only explicit local review and candidate scope supported"
        )
    expiry = datetime.fromisoformat(rights["expires_at"])
    if expiry.tzinfo is None or expiry <= now:
        raise PermissionError("rights expired or timezone missing")
    _text(rights["attribution"], 2048)
    _id(rights["license"])
    provider = manifest["provider"]
    if provider == "wikipedia":
        if rights["license"] not in {
            "CC-BY-SA-4.0",
            "CC-BY-SA-3.0",
            "CC-BY-4.0",
            "CC0-1.0",
            "FIRST-PARTY-SYNTHETIC",
        }:
            raise PermissionError("Wikipedia source license unsupported or unreviewed")
        if (
            rights["license"].startswith("CC-BY-SA")
            and rights["sharealike_reviewed"] is not True
        ):
            raise PermissionError("share-alike obligations must be reviewed")
    elif provider in {"reddit", "youtube"}:
        if rights["license"] not in {
            "RIGHTSHOLDER-EXPRESS-PERMISSION",
            "FIRST-PARTY-SYNTHETIC",
        }:
            raise PermissionError("express rightsholder training permission required")
        if (
            rights["provider_permission_ref"] == "not-applicable"
            or rights["commercial_clearance_ref"] == "not-applicable"
        ):
            raise PermissionError(
                "provider and commercial clearance must be explicitly documented"
            )
    else:
        raise ValueError("unsupported source provider")
    if type(rights["sharealike_reviewed"]) is not bool:
        raise ValueError("share-alike review attestation must be boolean")
    return rights


def _source_text(manifest: dict, raw: bytes) -> str:
    fmt = manifest["format"]
    provider = manifest["provider"]
    if provider == "wikipedia" and fmt == "xml":
        # No DTD or entity processing, even if a parser implementation changes.
        xml_text = raw.decode("utf-8")
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", xml_text, flags=re.IGNORECASE):
            raise PermissionError("DTD/entity input refused")
        root = ET.fromstring(xml_text)
        page = root.findall("./{*}page") if root.tag.endswith("mediawiki") else []
        if len(page) != 1:
            raise ValueError("expected exactly one page export")
        revisions = page[0].findall("./{*}revision")
        if (
            len(revisions) != 1
            or page[0].findtext("./{*}id") != manifest["source_id"]
            or revisions[0].findtext("./{*}id") != manifest["source_revision"]
        ):
            raise ValueError("page/revision mismatch")
        node = revisions[0].find("./{*}text")
        if node is None or len(node):
            raise ValueError("missing or ambiguous source text")
        return node.text or ""
    if provider in {"wikipedia", "reddit"} and fmt == "json":
        data = _json(raw)
        _keys(data, {"source_id", "source_revision", "text"})
        if (
            data["source_id"] != manifest["source_id"]
            or data["source_revision"] != manifest["source_revision"]
        ):
            raise ValueError("export identity mismatch")
        return data["text"]
    if provider == "youtube" and fmt in {"vtt", "srt"}:
        text = raw.decode("utf-8-sig").replace("\r\n", "\n")
        if fmt == "vtt":
            if not text.startswith("WEBVTT\n\n"):
                raise ValueError("expected plain WebVTT export")
            text = text[len("WEBVTT\n\n") :]
        sections = re.split(r"\n{2,}", text.strip())
        result = []
        last_start = -1
        separator = r"\." if fmt == "vtt" else ","
        timing = re.compile(r"(?:(\d{2}):)?(\d{2}):(\d{2})" + separator + r"(\d{3})")
        for section in sections:
            lines = section.splitlines()
            if fmt == "srt":
                if not lines or not lines[0].isdigit():
                    raise ValueError("expected numbered SRT cue")
                lines = lines[1:]
            if len(lines) < 2 or len(lines[0].split(" --> ")) != 2:
                raise ValueError("invalid caption cue")
            stamps = []
            for stamp in lines[0].split(" --> "):
                match = timing.fullmatch(stamp)
                if match is None:
                    raise ValueError("invalid cue timestamp")
                h, m, s, ms = (int(i or 0) for i in match.groups())
                if m >= 60 or s >= 60:
                    raise ValueError("invalid cue time")
                stamps.append((h * 3600 + m * 60 + s) * 1000 + ms)
            if stamps[0] < last_start or stamps[1] <= stamps[0]:
                raise ValueError("invalid cue ordering")
            last_start = stamps[0]
            cue = "\n".join(lines[1:])
            if "<" in cue or ">" in cue:
                raise ValueError("markup captions require separate review")
            result.append(cue)
        return "\n".join(result)
    raise ValueError("unsupported local source export format")


def _grams(text: str) -> set[tuple]:
    words = WORDS.findall(text.casefold())
    return set(zip(*(words[i:] for i in range(5))))


def review_export(
    root: Path, rights_file: str, review_file: str, *, now: datetime | None = None
) -> dict:
    now = now or datetime.now(UTC)
    rights_raw = _read(root, rights_file)
    manifest = _json(rights_raw)
    _keys(
        manifest,
        {
            "provider",
            "format",
            "source_file",
            "source_id",
            "source_revision",
            "source_sha256",
            "rights",
        },
    )
    for field in ("source_id", "source_revision"):
        _id(manifest[field])
    if not isinstance(manifest["source_sha256"], str) or not DIGEST.fullmatch(
        manifest["source_sha256"]
    ):
        raise ValueError("source SHA-256 required")
    rights = _validate_rights(manifest, now)
    source_raw = _read(root, manifest["source_file"])
    if digest(source_raw) != manifest["source_sha256"]:
        raise PermissionError("source content digest mismatch")
    source = _text(_source_text(manifest, source_raw), MAX_BYTES)
    if len(WORDS.findall(source)) > MAX_SOURCE_WORDS:
        raise ValueError("source word budget exceeded")
    review_raw = _read(root, review_file)
    review = _json(review_raw)
    _keys(
        review,
        {
            "source_sha256",
            "source_id",
            "source_revision",
            "reviewer_ref",
            "split",
            "facts",
            "steps",
            "rationale",
            "reviewed_independent_facts",
        },
    )
    for field in ("source_sha256", "source_id", "source_revision"):
        if review[field] != manifest[field]:
            raise PermissionError("review is not bound to source")
    if (
        review["reviewer_ref"] != rights["reviewer_ref"]
        or review["reviewed_independent_facts"] is not True
    ):
        raise PermissionError("independent reviewer attestation required")
    if review["split"] not in {"train", "holdout"}:
        raise ValueError("explicit train or holdout split required")
    texts = []
    for field in ("facts", "steps"):
        if not isinstance(review[field], list) or not 1 <= len(review[field]) <= 12:
            raise ValueError("bounded structured reviewer output required")
        texts.extend(_text(item, 1000) for item in review[field])
    texts.append(_text(review["rationale"], 500))
    if sum(len(x.encode("utf-8")) for x in texts) > 8192:
        raise ValueError("review output size bound exceeded")
    if any(len(WORDS.findall(item)) < 5 for item in texts):
        raise ValueError(
            "review rows too short for overlap screen; separate manual review required"
        )
    source_grams = _grams(source)
    if not source_grams:
        raise ValueError("source too short for overlap screen")
    review_grams = set().union(*(_grams(item) for item in texts))
    overlap = len(source_grams & review_grams)
    if overlap:
        raise PermissionError(
            "overlapping five-word phrase flagged; revise via independent reviewer"
        )
    report = {
        "schema": SCHEMA,
        "provider": manifest["provider"],
        "source_id": manifest["source_id"],
        "source_revision": manifest["source_revision"],
        "source_sha256": manifest["source_sha256"],
        "rights_manifest_sha256": digest(rights_raw),
        "review_sha256": digest(review_raw),
        "rights": rights,
        "split": review["split"],
        "facts": review["facts"],
        "steps": review["steps"],
        "rationale": review["rationale"],
        "overlap": {
            "shared_fivegrams": overlap,
            "review_fivegrams": len(review_grams),
            "ownership_proof": False,
        },
        "training_candidate_eligible": review["split"] == "train",
        "production_ready": False,
        "independently_verified": False,
        "raw_content_exported": False,
    }
    report["receipt_sha256"] = digest(canonical(report))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--rights-file", required=True)
    parser.add_argument("--review-file", required=True)
    parser.add_argument("--authorized", action="store_true", required=True)
    parser.add_argument(
        "--output-name",
        required=True,
        help="New local receipt filename, never public output",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json", args.output_name):
        parser.error("output must be a local JSON filename")
    try:
        report = review_export(args.root, args.rights_file, args.review_file)
        # Local private output, never overwrite an existing record.
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=args.root, delete=False
        ) as handle:
            temp = Path(handle.name)
            try:
                handle.write(canonical(report) + b"\n")
                handle.flush()
                os.fsync(handle.fileno())
                os.link(temp, args.root / args.output_name)
            finally:
                temp.unlink()
    except (
        OSError,
        ValueError,
        PermissionError,
        ET.ParseError,
        RecursionError,
        TypeError,
    ):
        print(json.dumps({"status": "BLOCKED", "receipt_issued": False}))
        return 2
    print(
        json.dumps(
            {
                "status": "LOCAL_REVIEW_RECEIPT",
                "receipt_sha256": report["receipt_sha256"],
                "training_candidate_eligible": report["training_candidate_eligible"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
