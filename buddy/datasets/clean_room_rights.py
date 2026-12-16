"""Fail-closed clean-room rights evaluation for model and dataset workflows.

This module is an engineering preflight, not a legal opinion or ownership certificate.
It evaluates permissions per immutable source record and never treats public access,
a license label, or a provenance tag as permission for every use.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_PERMISSIONS = (
    "access_collect",
    "retain_transform",
    "display_quote",
    "train_models",
    "commercial_use",
    "redistribute",
)
BLOCKED_LICENSE_TOKENS = (
    "cc-by-nc", "cc-by-sa", "gpl", "agpl", "non-commercial",
    "share-alike", "research-only", "unknown", "other",
)
ALLOWED_TRAINING_REPRESENTATIONS = {
    "factual_blueprint",
    "metadata_only",
    "dreamco_original",
    "licensed_content_with_explicit_training_rights",
}
ALLOWED_OWNERSHIP_CLASSES = {
    "dreamco_owned",
    "dreamco_commissioned_with_assignment",
    "licensed_for_use",
    "open_license_with_conditions",
    "public_domain_or_publicly_reusable",
    "synthetic_generated_by_dreamco",
    "user_contributed_with_permission",
    "third_party_reference_only",
    "unknown_do_not_publish",
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _https(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("https://")


def assess_clean_room_source(source: dict[str, Any], intended_uses: Iterable[str]) -> dict[str, Any]:
    """Evaluate one source; any missing or ambiguous permission fails closed."""
    uses = tuple(sorted(set(intended_uses)))
    unknown_uses = sorted(set(uses) - set(REQUIRED_PERMISSIONS))
    failures: list[str] = []
    warnings: list[str] = []

    if not isinstance(source, dict):
        return {"status": "BLOCKED", "eligible": False, "failures": ["source_record_not_object"], "warnings": []}

    for field in ("source_id", "title", "version", "license", "rights_evidence_id", "rights_review_id"):
        if not _nonempty(source.get(field)):
            failures.append(f"missing_{field}")
    if not _https(source.get("url")):
        failures.append("source_url_must_be_https")
    if not _https(source.get("license_url")):
        failures.append("license_url_must_be_https")
    if not isinstance(source.get("sha256"), str) or not SHA256_RE.fullmatch(source["sha256"]):
        failures.append("source_revision_sha256_missing_or_invalid")
    if source.get("ownership_class") not in ALLOWED_OWNERSHIP_CLASSES:
        failures.append("ownership_class_missing_or_unrecognized")
    if unknown_uses:
        failures.append("unknown_intended_use:" + ",".join(unknown_uses))

    permissions = source.get("permissions")
    if not isinstance(permissions, dict):
        permissions = {}
        failures.append("permissions_object_missing")
    for permission in REQUIRED_PERMISSIONS:
        value = permissions.get(permission)
        if not isinstance(value, bool):
            failures.append(f"permission_{permission}_must_be_explicit_boolean")
        elif permission in uses and value is not True:
            failures.append(f"permission_{permission}_not_granted")

    if not isinstance(source.get("attribution_required"), bool):
        failures.append("attribution_required_must_be_explicit_boolean")
    if not isinstance(source.get("share_alike_required"), bool):
        failures.append("share_alike_required_must_be_explicit_boolean")
    if source.get("share_alike_required") is True:
        failures.append("share_alike_obligation_not_approved_for_proprietary_pipeline")
    if "train_models" in uses and source.get("ownership_class") in {"third_party_reference_only", "unknown_do_not_publish"}:
        failures.append("ownership_class_not_eligible_for_model_training")
    if source.get("attribution_required") is True and not _nonempty(source.get("attribution_text")):
        failures.append("required_attribution_text_missing")

    license_id = str(source.get("license", "")).strip().lower()
    if any(token in license_id for token in BLOCKED_LICENSE_TOKENS):
        failures.append("license_requires_manual_or_prohibited_review")

    representation = source.get("training_representation")
    if "train_models" in uses and representation not in ALLOWED_TRAINING_REPRESENTATIONS:
        failures.append("training_representation_not_clean_room_approved")
    if representation == "verbatim_source":
        failures.append("verbatim_third_party_source_cannot_enter_clean_room_training_corpus")

    if source.get("privacy_review") != "PASSED":
        failures.append("privacy_review_not_passed")
    if source.get("consent_status") not in {"NOT_APPLICABLE", "VERIFIED"}:
        failures.append("consent_status_not_verified")
    if source.get("withdrawal_check") != "PASSED":
        failures.append("withdrawal_check_not_passed")

    reviewed_at = source.get("reviewed_at")
    if not _nonempty(reviewed_at):
        failures.append("rights_review_timestamp_missing")
    if source.get("rights_review_status") != "APPROVED":
        failures.append("human_rights_review_not_approved")

    eligible = not failures
    return {
        "source_id": source.get("source_id"),
        "status": "ELIGIBLE_FOR_SEPARATE_DOWNSTREAM_APPROVAL" if eligible else "BLOCKED",
        "eligible": eligible,
        "intended_uses": list(uses),
        "permissions": {key: permissions.get(key) for key in REQUIRED_PERMISSIONS},
        "failures": sorted(set(failures)),
        "warnings": warnings,
        "truth_boundary": (
            "This is a per-source engineering preflight only. It does not grant legal rights, "
            "establish exclusive ownership, approve a dataset package, authorize training, "
            "or replace the five-prerequisite training gate."
        ),
    }


def assess_clean_room_bundle(sources: list[dict[str, Any]], intended_uses: Iterable[str]) -> dict[str, Any]:
    """A bundle is eligible only when every immutable source record passes."""
    if not isinstance(sources, list) or not sources:
        return {
            "status": "BLOCKED",
            "eligible": False,
            "source_count": 0,
            "results": [],
            "failures": ["source_bundle_empty_or_invalid"],
        }
    results = [assess_clean_room_source(source, intended_uses) for source in sources]
    eligible = all(item["eligible"] for item in results)
    return {
        "status": "ELIGIBLE_FOR_SEPARATE_DOWNSTREAM_APPROVAL" if eligible else "BLOCKED",
        "eligible": eligible,
        "source_count": len(results),
        "results": results,
        "failures": [f"{item.get('source_id', 'unknown')}:{failure}"
                     for item in results for failure in item["failures"]],
        "truth_boundary": (
            "All source-level checks passing is not dataset approval or training authorization. "
            "The signed dataset manifest and all five training-readiness prerequisites remain mandatory."
        ),
    }



def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate clean-room rights for a versioned source manifest.")
    parser.add_argument("manifest", help="JSON object containing a sources array")
    parser.add_argument("--use", action="append", required=True, choices=REQUIRED_PERMISSIONS,
                        help="intended operation; repeat for each required permission")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("sources"), list):
            raise ValueError("manifest must be a JSON object with a sources array")
        result = assess_clean_room_bundle(payload["sources"], args.use)
        result["manifest_id"] = payload.get("manifest_id")
        result["manifest_version"] = payload.get("version")
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["eligible"] else 1
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "BLOCKED", "eligible": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
