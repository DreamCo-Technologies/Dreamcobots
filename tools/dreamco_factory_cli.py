"""One-step business app scaffold generator; requires explicit role/task input JSON."""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import itertools
import json
import os
import stat
import zipfile
from pathlib import Path
from typing import Any

from businesses.core.productivity_router import BusinessProductivityRouter
from businesses.core.role_app_synthesizer import RoleAppSynthesizer
from core.reverse_business_bridge import ReverseBusinessBridge

def inspect_drop_target(source_path: str | None, description: str | None) -> dict[str, Any]:
    bridge = ReverseBusinessBridge()
    if source_path:
        target = Path(source_path).resolve()
        if not target.exists():
            raise FileNotFoundError(target)
        if target.is_file() and target.suffix.lower() == ".csv":
            if target.stat().st_size > 50 * 1024 * 1024:
                raise ValueError("CSV exceeds the 50 MiB local inspection limit")
            with target.open("r", encoding="utf-8-sig", newline="") as stream:
                rows = list(itertools.islice(csv.DictReader(stream), 25))
            return bridge.reverse_engineer_legacy_workflow(target.name, rows, ["CSV header and field types inferred; owner review required"])
        if target.is_file() and target.suffix.lower() == ".zip":
            if target.stat().st_size > 50 * 1024 * 1024:
                raise ValueError("ZIP archive exceeds the 50 MiB compressed inspection limit")
            try:
                archive = zipfile.ZipFile(target)
            except zipfile.BadZipFile as exc:
                raise ValueError("Invalid ZIP archive") from exc
            with archive:
                members = archive.infolist()
                if len(members) > 500:
                    raise ValueError("ZIP archive exceeds the 500-entry inspection limit")
                if sum(member.file_size for member in members) > 50 * 1024 * 1024:
                    raise ValueError("ZIP archive exceeds the 50 MiB uncompressed inspection limit")
                names = []
                for member in members:
                    name = member.filename
                    parts = Path(name).parts
                    if name.startswith("/") or chr(92) in name or ":" in (parts[0] if parts else "") or ".." in parts or chr(0) in name:
                        raise ValueError("ZIP contains an unsafe path")
                    if stat.S_ISLNK(member.external_attr >> 16):
                        raise ValueError("ZIP contains a symlink; inspection refused")
                    if name and not member.is_dir():
                        names.append(name)
                if len(names) != len(set(names)):
                    raise ValueError("ZIP contains duplicate file paths")
            return bridge.reverse_engineer_legacy_workflow(target.name, [{"archive_files": sorted(names)}], ["ZIP file inventory only; archive contents were not extracted or executed"])
        if target.is_dir():
            names = sorted(p.relative_to(target).as_posix() for p in itertools.islice(target.rglob("*"), 200) if p.is_file())
            return bridge.reverse_engineer_legacy_workflow(target.name, [{"repository_files": names}], ["File inventory only; source code was not executed or treated as clean-room verified"])
        raise ValueError("Only CSV files, ZIP archives, and directories are supported")
    return bridge.reverse_engineer_legacy_workflow("business_description", [{"business_summary": description or ""}], ["Business description supplied by owner; task mapping requires review"])

def run_one_step_factory(*, company_name: str, industry: str, roles_json: list[dict[str, Any]],
                         source_path: str | None = None, description: str | None = None,
                         business_context: dict[str, Any] | None = None,
                         output_dir: str = "generated_businesses") -> dict[str, Any]:
    if not isinstance(roles_json, list) or not roles_json or not all(isinstance(role, dict) for role in roles_json):
        raise ValueError("Provide a non-empty JSON array of explicit role/task objects; fabricated defaults are disabled")
    reverse = inspect_drop_target(source_path, description)
    blueprint = BusinessProductivityRouter().organize_business(company_name, industry, roles_json, business_context=business_context)
    blueprint["reverse_engineered_schema"] = reverse["inferred_schema"]
    blueprint["source_review_status"] = reverse["review_status"]
    generated = RoleAppSynthesizer(Path(output_dir)).build_apps_for_business(blueprint)
    jobs = ReverseBusinessBridge().compile_vibe_coding_spec(blueprint, reverse)
    folder = Path(output_dir).resolve() / blueprint["business_id"]
    (folder / "vibe_coding_queue.json").write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    file_manifest = {}
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "build_receipt.json"):
        file_manifest[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    build_hash = hashlib.sha256(json.dumps(file_manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    receipt = {
        "status": "SCAFFOLD_GENERATED_REQUIRES_REVIEW",
        "business_id": blueprint["business_id"],
        "generated_apps": [Path(path).resolve().relative_to(folder).as_posix() for path in generated],
        "vibe_jobs_queued": len(jobs),
        "vibe_projects": [],
        "files": file_manifest,
        "build_hash": build_hash,
        "execution_enabled": False
    }
    signature_payload = {key: receipt[key] for key in (
        "status", "business_id", "generated_apps", "vibe_jobs_queued",
        "vibe_projects", "files", "build_hash", "execution_enabled"
    )}
    signature_body = json.dumps(signature_payload, sort_keys=True, separators=(",", ":")).encode()
    receipt["build_signature"] = (
        hmac.new(os.environ["DREAMCO_BUILD_SIGNING_KEY"].encode(), signature_body, hashlib.sha256).hexdigest()
        if os.getenv("DREAMCO_BUILD_SIGNING_KEY") else None
    )
    (folder / "build_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt

def main() -> None:
    parser = argparse.ArgumentParser(description="DreamCo Business App Factory")
    parser.add_argument("--company", required=True)
    parser.add_argument("--industry", default="General Business")
    parser.add_argument("--roles-json", required=True, help="JSON file containing explicitly supplied roles and tasks")
    parser.add_argument("--business-context-json", help="Optional JSON object with departments, approved tools, SOPs, bottlenecks, and workflow edges")
    parser.add_argument("--drop", help="CSV or directory to inspect")
    parser.add_argument("--desc", help="Owner-provided workflow description")
    parser.add_argument("--out", default="generated_businesses")
    args = parser.parse_args()
    roles = json.loads(Path(args.roles_json).read_text(encoding="utf-8"))
    business_context = json.loads(Path(args.business_context_json).read_text(encoding="utf-8")) if args.business_context_json else None
    print(json.dumps(run_one_step_factory(company_name=args.company, industry=args.industry,
        roles_json=roles, source_path=args.drop, description=args.desc, business_context=business_context, output_dir=args.out), indent=2))

if __name__ == "__main__":
    main()
