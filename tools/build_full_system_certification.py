#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PROGRAM=ROOT/'config/full-system-operational-certification.json'
OUT=ROOT/'config/generated/full-system-operational-certification.json'
REPORT=ROOT/'reports/FULL_SYSTEM_OPERATIONAL_CERTIFICATION.md'
SOURCES={
 'verification':ROOT/'tmp/dreamco-verification/latest.json','speed_accuracy':ROOT/'config/generated/system-speed-accuracy-benchmarks.json','runtime_smoke':ROOT/'config/generated/production-runtime-smoke.json','connections':ROOT/'config/generated/runtime-connection-readiness.json','repository_connections':ROOT/'config/generated/repository-system-connections.json','code_trust':ROOT/'config/generated/trusted-code-delivery-audit.json','bot_accounting':ROOT/'config/generated/bot-accounting-placement-audit.json','legacy_recovery':ROOT/'config/generated/legacy-bot-recovery-manifest.json','unified_bots':ROOT/'config/generated/unified-bot-system.json','maximum_sandbox':ROOT/'config/generated/maximum-sandbox-matrix.json','sandbox_runtime':ROOT/'config/generated/maximum-sandbox-runtime-audit.json','ontology':ROOT/'config/generated/dreamco-ontology-snapshot.json','work_benchmarks':ROOT/'config/generated/work-platform-benchmark-backlog.json','manufacturing':ROOT/'config/generated/manufacturing-productivity-benchmarks.json','universal_benchmark':ROOT/'config/generated/universal-capability-benchmark.json','business_benchmarks':ROOT/'config/generated/business-lifecycle-benchmarks.json','creative_benchmarks':ROOT/'config/generated/creative-studio-mastery-benchmarks.json','government_benchmarks':ROOT/'config/generated/government-public-sector-benchmarks.json','benchmark_gap_registry':ROOT/'config/generated/parallel-benchmark-gap-registry.json','value_discovery':ROOT/'config/generated/continuous-value-discovery-backlog.json','supply_chain_sbom':ROOT/'artifacts/ops-supply-chain/sbom-validation.json','supply_chain_grype':ROOT/'artifacts/ops-supply-chain/grype-summary.json'}
def load(path): return json.loads(path.read_text()) if path.exists() else {}


def runtime_connection_evidence_valid(document):
    """Validate typed, timestamped, internally consistent runtime probe evidence."""
    if not isinstance(document, dict):
        return False
    rows = document.get("connections")
    connection_count = document.get("connection_count")
    verified_count = document.get("runtime_verified_count")
    all_verified_claim = document.get("all_declared_runtime_connections_verified")
    if not isinstance(rows, list):
        return False
    if type(connection_count) is not int or connection_count != len(rows):
        return False
    if type(verified_count) is not int:
        return False
    if type(all_verified_claim) is not bool:
        return False

    allowed_states = {
        "declared",
        "adapter_ready",
        "credentials_required",
        "sandbox_verified",
        "runtime_verified",
        "blocked",
        "not_applicable",
    }
    ids = []
    verified_rows = []
    for row in rows:
        if not isinstance(row, dict):
            return False
        connection_id = row.get("connection_id")
        state = row.get("state")
        runtime_verified = row.get("runtime_verified")
        if not isinstance(connection_id, str) or not connection_id.strip():
            return False
        if not isinstance(state, str) or state not in allowed_states:
            return False
        if type(runtime_verified) is not bool:
            return False
        if runtime_verified is not (state == "runtime_verified"):
            return False
        ids.append(connection_id.strip())

        if state == "runtime_verified":
            evidence_reference = row.get("evidence_reference")
            tested_at = row.get("tested_at")
            if not isinstance(evidence_reference, str) or not evidence_reference.strip():
                return False
            if not isinstance(tested_at, str) or not tested_at.strip():
                return False
            try:
                parsed_at = datetime.fromisoformat(tested_at.strip().replace("Z", "+00:00"))
            except ValueError:
                return False
            if parsed_at.tzinfo is None or parsed_at.utcoffset() is None:
                return False
            verified_rows.append(row)

    if len(ids) != len(set(ids)):
        return False
    if verified_count != len(verified_rows):
        return False
    all_verified = bool(rows) and len(verified_rows) == len(rows)
    return all_verified_claim is all_verified


def production_runtime_smoke_ready(document):
    """Certify core runtime separately; accept only an explicitly explained Stripe-only readiness gap."""
    core_runtime_ready = (
        document.get("passed") is True
        and document.get("health_status") == 200
        and document.get("route_runtime_initialized") is True
        and document.get("database_configured") is True
        and document.get("database_healthy") is True
    )
    if not core_runtime_ready:
        return False

    readiness_status = document.get("readiness_status")
    external = document.get("external_configuration")
    if not isinstance(external, dict):
        return False
    if readiness_status == 200:
        return (
            document.get("application_ready") is True
            and external.get("stripe") is True
            and external.get("stripe_webhook") is True
        )
    if readiness_status != 503 or document.get("application_ready") is not False:
        return False

    # /api/ready intentionally remains 503 until both billing credentials are
    # configured. Never treat an unexplained 503 or an OpenAI-only gap as safe.
    return external.get("stripe") is False or external.get("stripe_webhook") is False


def work_platform_benchmarks_ready(document):
    """A missing work catalog or empty generated backlog is a certification failure."""
    cases = document.get("cases")
    count = document.get("benchmark_case_count")
    return (
        document.get("status") == "generated"
        and isinstance(cases, list)
        and isinstance(count, int)
        and count > 0
        and len(cases) == count
        and document.get("task_count", 0) > 0
    )



GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def supply_chain_sbom_valid(document, checkout_sha, pr_head_sha):
    validation = document.get("validation") if isinstance(document, dict) else None
    return (
        isinstance(document, dict)
        and document.get("schema") == "dreamco.ops_supply_chain_sbom_receipt.v1"
        and GIT_SHA.fullmatch(str(checkout_sha)) is not None
        and GIT_SHA.fullmatch(str(pr_head_sha)) is not None
        and document.get("tested_commit_sha") == checkout_sha
        and document.get("pr_head_sha") == pr_head_sha
        and isinstance(document.get("syft_version"), str)
        and bool(document.get("syft_version", "").strip())
        and SHA256.fullmatch(str(document.get("sbom_sha256", ""))) is not None
        and isinstance(validation, dict)
        and validation.get("status") == "passed"
        and validation.get("format") == "CycloneDX"
        and type(validation.get("component_count")) is int
        and validation.get("component_count", 0) > 0
        and validation.get("tested_commit_sha") == checkout_sha
    )


def grype_scan_valid(document, sbom_document, checkout_sha, pr_head_sha):
    if not isinstance(document, dict) or not supply_chain_sbom_valid(
        sbom_document, checkout_sha, pr_head_sha
    ):
        return False
    severities = document.get("severity_counts")
    if not isinstance(severities, dict):
        return False
    if any(type(count) is not int or count < 0 for count in severities.values()):
        return False
    match_count = document.get("match_count")
    return (
        document.get("schema") == "dreamco.ops_supply_chain_grype_receipt.v1"
        and document.get("tested_commit_sha") == checkout_sha
        and document.get("pr_head_sha") == pr_head_sha
        and document.get("sbom_sha256") == sbom_document.get("sbom_sha256")
        and isinstance(document.get("grype_version"), str)
        and bool(document.get("grype_version", "").strip())
        and document.get("scan_threshold") == "high"
        and document.get("grype_exit_code") == 0
        and document.get("result") == "passed"
        and type(match_count) is int
        and match_count >= 0
        and sum(severities.values()) == match_count
        and severities.get("HIGH", 0) == 0
        and severities.get("CRITICAL", 0) == 0
        and SHA256.fullmatch(str(document.get("grype_report_sha256", ""))) is not None
    )


def main()->int:
    program=json.loads(PROGRAM.read_text()); docs={n:load(p) for n,p in SOURCES.items()}; blockers=[f'missing evidence:{n}' for n,p in SOURCES.items() if not p.exists()]
    checkout_sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    pr_head_sha=os.environ.get("PR_HEAD_SHA") or checkout_sha
    d=docs
    checks={
      'production_verification':d['verification'].get('productionReady') is True,
      'speed_accuracy':d['speed_accuracy'].get('ok') is True,
      'production_runtime_smoke':production_runtime_smoke_ready(d['runtime_smoke']),
      'trusted_code_static_audit':not d['code_trust'].get('release_blockers',['missing']),
      'bot_accounting':d['bot_accounting'].get('accounting_complete') is True,
      'legacy_recovery_inventory':d['legacy_recovery'].get('file_count',0)>0,
      'unified_bot_system':d['unified_bots'].get('canonical_bot_count')==1051,
      'maximum_sandbox_matrix':d['maximum_sandbox'].get('worker_count',0)>=1051 and d['maximum_sandbox'].get('minimum_test_dimensions_per_applicable_case',0)>=40,
      'canonical_sandbox_runtime_evidence':d['sandbox_runtime'].get('all_canonical_workers_have_runtime_evidence') is True,
      'ontology_snapshot':d['ontology'].get('object_count',0)>0 and d['ontology'].get('link_count',0)>0,
      'runtime_connection_truth':runtime_connection_evidence_valid(d['connections']),
      'repository_connection_integrity':d['repository_connections'].get('ok') is True,
      'work_platform_benchmarks':work_platform_benchmarks_ready(d['work_benchmarks']),
      'manufacturing_productivity_benchmarks':d['manufacturing'].get('benchmark_case_count',0)>0,
      'universal_human_computer_ai_benchmark':d['universal_benchmark'].get('case_count',0)>0,
      'business_lifecycle_benchmarks':d['business_benchmarks'].get('case_count',0)>0,
      'creative_mastery_benchmarks':d['creative_benchmarks'].get('case_count',0)>0,
      'government_public_sector_benchmarks':d['government_benchmarks'].get('case_count',0)>0,
      'all_benchmarks_have_gap_workers':d['benchmark_gap_registry'].get('benchmark_case_count',0)>0,
      'continuous_value_discovery':d['value_discovery'].get('candidate_count',0)>0,
      'supply_chain_sbom':supply_chain_sbom_valid(d['supply_chain_sbom'],checkout_sha,pr_head_sha),
      'grype_vulnerability_scan':grype_scan_valid(d['supply_chain_grype'],d['supply_chain_sbom'],checkout_sha,pr_head_sha),
    }
    blockers += [name for name,passed in checks.items() if not passed]
    core=not blockers; connections=d['connections']; all_connections=connections.get('all_declared_runtime_connections_verified') is True
    status='certified' if core and all_connections else ('core_certified_external_connection_gaps' if core else 'blocked')
    payload={'schema':'dreamco.full_system_operational_certification.generated.v4','generated_at':datetime.now(timezone.utc).isoformat(),'status':status,'core_operational_certified':core,'all_declared_runtime_connections_verified':all_connections,'fully_operational_and_connected_claim_allowed':core and all_connections,'checks':checks,'release_blockers':sorted(set(blockers)),'connection_summary':{'declared':connections.get('connection_count',0),'runtime_verified':connections.get('runtime_verified_count',0),'internal_references':d['repository_connections'].get('reference_count',0),'internal_blockers':d['repository_connections'].get('release_blocker_count',0)},'speed_summary':{'passed':d['speed_accuracy'].get('speed_passed',0),'total':d['speed_accuracy'].get('speed_total',0)},'accuracy_summary':{'passed':d['speed_accuracy'].get('accuracy_passed',0),'total':d['speed_accuracy'].get('accuracy_total',0)},'runtime_summary':{'startup_seconds':d['runtime_smoke'].get('startup_seconds'),'health_latency_ms':d['runtime_smoke'].get('health_latency_ms')},'recovery_summary':{'legacy_files':d['legacy_recovery'].get('file_count',0),'recoverable_candidates':d['legacy_recovery'].get('recoverable_candidate_file_count',0),'canonical_bots':d['unified_bots'].get('canonical_bot_count',0)},'sandbox_summary':{'workers':d['maximum_sandbox'].get('worker_count',0),'overlays':d['maximum_sandbox'].get('minimum_test_dimensions_per_applicable_case',0),'canonical_runtime_coverage_percent':d['sandbox_runtime'].get('canonical_worker_runtime_coverage_percent',0),'noncanonical_workers_requiring_explicit_evidence':d['sandbox_runtime'].get('noncanonical_workers_requiring_explicit_evidence',0)},'ontology_summary':{'objects':d['ontology'].get('object_count',0),'links':d['ontology'].get('link_count',0)},'benchmark_summary':{'universal':d['universal_benchmark'].get('case_count',0),'business':d['business_benchmarks'].get('case_count',0),'creative':d['creative_benchmarks'].get('case_count',0),'government':d['government_benchmarks'].get('case_count',0),'manufacturing':d['manufacturing'].get('benchmark_case_count',0),'parallel_gap_workers':d['benchmark_gap_registry'].get('benchmark_case_count',0),'value_candidates':d['value_discovery'].get('candidate_count',0)},'verification_summary':d['verification'].get('totals',{}),'supply_chain_summary':{'tested_commit_sha':checkout_sha,'pr_head_sha':pr_head_sha,'sbom_sha256':d['supply_chain_sbom'].get('sbom_sha256'),'grype_report_sha256':d['supply_chain_grype'].get('grype_report_sha256'),'scan_threshold':d['supply_chain_grype'].get('scan_threshold'),'grype_result':d['supply_chain_grype'].get('result')},'truth_boundary':program['truth_rule']}
    OUT.parent.mkdir(parents=True,exist_ok=True); REPORT.parent.mkdir(parents=True,exist_ok=True); OUT.write_text(json.dumps(payload,indent=2)+'\n')
    lines=['# Full System Operational Certification','',f"Status: **{status}**",f"Core operationally certified: **{core}**",f"Fully operational + connected claim allowed: **{payload['fully_operational_and_connected_claim_allowed']}**",'','## Evidence','']+[f"- {n}: {'PASS' if p else 'FAIL'}" for n,p in checks.items()]
    lines += ['',f"- Sandbox overlays: {payload['sandbox_summary']['overlays']}",f"- Universal/business/creative/government/manufacturing cases: {payload['benchmark_summary']['universal']}/{payload['benchmark_summary']['business']}/{payload['benchmark_summary']['creative']}/{payload['benchmark_summary']['government']}/{payload['benchmark_summary']['manufacturing']}",f"- Parallel benchmark gap workers: {payload['benchmark_summary']['parallel_gap_workers']}",f"- Continuous value candidates: {payload['benchmark_summary']['value_candidates']}"]
    if blockers: lines += ['','## Blockers','']+[f'- {b}' for b in sorted(set(blockers))]
    lines += ['','> Certification is commit- and environment-specific. External integrations require authorized runtime evidence.']
    REPORT.write_text('\n'.join(lines)+'\n'); print(json.dumps({'status':status,'core_operational_certified':core,'blockers':sorted(set(blockers))},indent=2)); return 0 if core else 1
if __name__=='__main__': raise SystemExit(main())
