#!/usr/bin/env python3
"""Build a deterministic, discovery-only resource-readiness map for all 65 MasterBots."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/"config/masterbot-65-registry.json"
TAXONOMY=ROOT/"config/generated/division-huggingface-taxonomy-map.json"
CROSSWALK=ROOT/"config/generated/masterbot-55-domain-crosswalk.json"
PACKS=ROOT/"config/hf-capability-download-map.json"
ROUTER=ROOT/"config/buddy-model-router.json"
DOMAIN_MODELS=ROOT/"config/domain-55-training-registry.json"
OUTPUT=ROOT/"config/generated/division-resource-readiness-map.json"
OWNER_REVIEW=ROOT/"config/review/masterbot-domain-crosswalk-owner-review.json"
CONVERSATION_APPROVAL=ROOT/"config/review/division-owner-conversation-approval.json"
RECONCILIATION=ROOT/"config/generated/division-reconciliation.json"

RESOURCE_CONTRACT=json.loads(r'''{"id":"dreamco.division.resource_bundle.v1","truth_status":"requirements_defined_not_provisioned","architecture":"Shared DreamCo infrastructure with isolated per-division namespaces, model identities, dataset lanes, authorization scopes, metrics, and rollback pointers.","model_strategy":"Each of the 65 canonical MasterBots has an independently trained 45,000,000-parameter full-weight model with a distinct model identity, complete trainable parameter set, training run, checkpoint lineage, benchmark suite, endpoint identity, and release record. No shared trainable weights or adapter-only substitutes count toward the 65. Shared infrastructure, data tooling, and teacher models may be reused only where rights and isolation policies permit. Training remains blocked until lane-specific rights, compute approval, isolated execution, and independent evaluation evidence exist.","baseline_requirements":["persistent operational database namespace and schema migrations","versioned dataset catalog, object storage, provenance and rights manifests","teacher and student model candidate catalog with pinned revisions and license review","domain-specific ML curriculum and reproducible sandbox labs","authorized reverse-engineering workflow and clean-room specification practice","rights-cleared teacher-student distillation pipeline","task, privacy, quality, cost and latency-aware model resource routing","domain benchmarks, protected holdouts, safety and regression evaluation","compute planning, resource metering, run observability and rollback"],"readiness_states":["requirements_defined_not_provisioned","configured","connected","validated","certified"],"promotion_rule":"A resource becomes connected or certified only after a real integration test and evidence artifact. A catalog candidate, config entry, or successful workflow alone is not proof of availability."}''')
ML_PRACTICES=json.loads(r'''["problem framing and measurable success criteria","data collection, provenance and consent","data validation, deduplication and quality profiling","label design, annotation agreement and inter-rater reliability","train-validation-test split design and leakage prevention","supervised learning and baseline selection","unsupervised learning and clustering","self-supervised and contrastive learning","feature engineering and representation learning","classification, regression and ranking","recommendation and retrieval","time-series forecasting and anomaly detection","calibration, uncertainty and out-of-distribution detection","neural network optimization and regularization","transformers, attention and sequence modeling","computer vision and OCR","speech recognition, audio understanding and synthesis","multimodal learning and fusion","reinforcement learning and simulation","RAG, embeddings, reranking and knowledge grounding","SFT and full-weight 45M training with rights-cleared data; LoRA/QLoRA are auxiliary experiments only and do not count as the 65 independent full-weight models","teacher-student response and preference distillation","quantization, pruning and inference optimization","cross-validation, ablations and statistical confidence","robustness, adversarial testing, fairness and subgroup analysis","MLOps, reproducibility, model registry and experiment tracking","drift monitoring, scheduled evaluation and retraining gates","privacy, tenant isolation and secure ML supply chain","model serving, autoscaling, latency and cost optimization","model cards, licensing, governance and incident response"]''')
DATABASE=json.loads(r'''{"logical_isolation":"One stable division namespace and authorization scope per MasterBot; shared physical infrastructure is permitted.","recommended_stack":["PostgreSQL for operational metadata and relational records","pgvector for embeddings where retrieval requires it","PostgreSQL full-text search or dedicated search index for lexical retrieval","SQLite for local sandbox and reproducible offline labs","S3-compatible object storage for immutable datasets, checkpoints and evaluation artifacts"],"required_entities":["division_registry","dataset_manifests","dataset_versions","dataset_rights_reviews","dataset_splits_and_hashes","model_registry","model_versions","teacher_student_lineage","training_jobs","benchmark_runs","resource_allocations","inference_endpoints","approval_events","audit_events"],"controls":["schema migrations","tenant and division row-level authorization","least-privilege service identities","backup and restore tests","encryption in transit and at rest","retention and deletion policy"],"status":"not_provisioned_evidence_required"}''')
DATASETS=json.loads(r'''{"source_types":["DreamCo-original and owner-authorized assets","Hugging Face datasets and model cards","GitHub repositories and releases","OpenML and UCI","government open-data portals","academic repositories and Zenodo","customer-contributed opt-in datasets in isolated tenant lanes","synthetic fixtures clearly labeled as synthetic"],"planes":["public_reference_and_retrieval","dreamco_owned_training","licensed_training","user_contributed_opt_in_training","evaluation_only_holdout"],"gates":["record source URI, author, revision, retrieval date and content hash","review exact dataset card, file-level license and intended-use terms","verify consent, privacy, personal-data and sensitive-data handling","profile quality, duplicates, schema, language and contamination","create immutable train/validation/test manifests and split hashes","keep benchmark answer keys and private holdouts out of training"],"status":"discovery_only_until_rights_quality_and_privacy_approved"}''')
TEACHER=json.loads(r'''{"orchestrator":{"id":"buddy_teacher_coordinator","role":"curriculum, task decomposition, teacher selection and evidence review","status":"orchestration_role_not_a_claim_of_model_weights"},"candidate_policy":"Candidates are catalog references only. Pin exact revision, tokenizer, license, hardware fit, safety profile and benchmark before use.","training_output_policy":"Teacher outputs may be used for training or distillation only when the specific model/provider terms and data rights permit it.","status":"candidate_catalog_not_connected_or_approved"}''')
REVERSE_ENGINEERING=json.loads(r'''{"scope":"Only systems, source code, binaries, APIs, UI sessions, workflows and data the operator owns or is explicitly authorized to assess.","workflow":["confirm authority, scope and allowed test environment","inventory components, dependencies, interfaces and data flows","observe documented behavior with non-sensitive test inputs","record request/response contracts and state transitions","infer schema and workflow behavior from authorized evidence","write a clean-room specification with citations and unknowns","implement an independently authored alternative in an isolated branch","compare behavior using reproducible tests and security review"],"prohibited":["bypassing authentication or access controls","credential extraction or secret harvesting","unauthorized exploitation or persistence","circumventing DRM or technical protection measures","copying protected code, private datasets, trade secrets or proprietary weights without rights"],"status":"practice_and_review_contract_only"}''')
DISTILLATION=json.loads(r'''{"methods":["response distillation","instruction and task demonstration distillation","preference distillation where rights permit","task-specific adapter training","teacher-generated synthetic data with provenance labels"],"required_lineage":["teacher model ID, exact revision and tokenizer","student base model ID, exact revision and tokenizer","teacher/provider terms and output-use permission","source dataset manifest, license and content hashes","filtering, deduplication and contamination report","train/validation/private-holdout split hashes","training code, config, seed, hardware and cost","student checkpoint hash and model card"],"evaluation":["compare student against its baseline and teacher on identical tasks","run domain holdouts, general capability, safety and regression tests","measure latency, throughput, memory and cost","reject if quality, privacy or safety regressions exceed approved thresholds"],"safeguards":["never copy teacher weights unless explicit rights permit","never distill from providers whose terms prohibit it","never use customer-private data across tenants","never train on private benchmark holdouts","paid compute and production promotion require separate approval"],"status":"pipeline_specified_not_running"}''')
MODEL_ROUTING=json.loads(r'''{"objective":"Choose the best eligible model/resource for each task, not simply the largest model.","decision_order":["division and task capability match","first-party certified model if it meets quality and safety floors","approved local/open-weight candidate with pinned revision","external provider only if configured, permitted, consented and approved","safe fallback or human review when no eligible route exists"],"signals":["benchmark quality and confidence","data classification and tenant boundary","license and output-use permissions","latency and availability","token, GPU and storage cost","context length and modality fit","reliability, safety and recent error rate"],"hard_rules":["no paid provider use without explicit per-request approval","no external routing of private customer data without explicit consent and policy approval","no training/distillation from model outputs without explicit rights","provider connectors marked contract_only are not considered live"],"status":"policy_defined_runtime_dispatch_not_asserted"}''')
COMPUTE=json.loads(r'''{"order":["free/local CPU evaluation and tiny baselines","available approved local GPU or self-hosted capacity","approved low-cost hosted compute for eligible experiments","larger paid training only after explicit budget approval"],"measurements":["GPU/CPU type and utilization","VRAM/RAM peak","training and inference duration","tokens per second and throughput","storage and network use","estimated and actual cost"],"controls":["per-division budget and concurrency quota","checkpoint resume and cancellation","job timeout and retry budget","no paid compute by default","sandbox isolation and artifact scanning"],"status":"capacity_and_credentials_require_verification"}''')
EVALUATION=json.loads(r'''{"suites":["division task benchmark","general capability benchmark","retrieval and grounding benchmark","tool-use and workflow benchmark","safety and privacy benchmark","robustness and adversarial benchmark","latency, throughput, memory and cost benchmark","regression and catastrophic-forgetting benchmark"],"evidence":["pinned benchmark version and commit","fixed train/validation/test split hashes","protected private holdout","baseline and candidate scores","repeat-run variance and confidence intervals","human review for high-impact releases"],"status":"suite_requirements_defined_results_not_asserted"}''')
OPERATIONS=json.loads(r'''{"required":["versioned experiment tracking","central model and dataset registry","queue state and dependency tracking","per-division dashboards and alerts","trace IDs across Buddy, model router, jobs and data","release manifest and signed artifact hashes","canary, rollback and incident playbook"],"status":"integration_evidence_required"}''')

def git_blob_sha(content:str)->str:
    raw=content.encode("utf-8")
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii")+raw).hexdigest()

def build(registry,taxonomy,crosswalk,packs,router,domain_models,source_blob_shas):
    bots=registry.get("divisions",[])
    tax_routes={row["masterbot_id"]:row for row in taxonomy.get("routes",[])}
    domains=crosswalk.get("domains",[])
    models=domain_models.get("domains",[])
    counts=crosswalk.get("counts",{})
    expected={"masterbots":65,"domain_divisions":55,"approved_primary_domain_mappings":45,
        "approved_collaborator_mappings":10,"approved_shared_platform_services":20,
        "unresolved_domain_divisions":0,"unresolved_masterbots":0}
    if crosswalk.get("status")!="owner_approved_github_identity_attested" or any(counts.get(k)!=v for k,v in expected.items()):
        raise ValueError("owner-approved 45/10/20 crosswalk with zero unresolved mappings required")
    if len(bots)!=65 or len(tax_routes)!=65 or set(tax_routes)!={row["id"] for row in bots}:
        raise ValueError("resource map must match all 65 canonical MasterBots and taxonomy routes")
    if len(domains)!=55 or len(models)!=55 or domain_models.get("canonical_count")!=55:
        raise ValueError("resource map requires 55 separate domain-model records")
    model_by_id={row["domain_id"]:row for row in models}
    if len(model_by_id)!=55 or len({row["model_id"] for row in models})!=55 or len({(row.get("artifacts") or {}).get("root") for row in models})!=55:
        raise ValueError("all 55 domain models must have unique identities and artifact roots")
    primary_by_masterbot={row["masterbot_id"]:row for row in domains if row.get("mapping_status")=="approved_exact_name_match"}
    if len(primary_by_masterbot)!=45:
        raise ValueError("45 primary domain links are required")
    templates={
        "database":DATABASE,"datasets":DATASETS,
        "teacher_models":{**TEACHER,"seed_models_by_capability_pack":packs.get("seed_models",{})},
        "reverse_engineering":REVERSE_ENGINEERING,"distillation":DISTILLATION,
        "model_routing":{**MODEL_ROUTING,"provider_connector_inventory":[{"id":x["id"],"mode":x["mode"],
            "implementation_status":x["implementation_status"],"availability":x["availability"]}
            for x in router.get("connectors",[])]},
        "compute":COMPUTE,"evaluation":EVALUATION,"operations":OPERATIONS
    }
    routes=[]
    for bot in bots:
        tax=tax_routes[bot["id"]]
        shared=46<=bot["id"]<=65
        mapping=primary_by_masterbot.get(bot["id"])
        routes.append({
            "masterbot_id":bot["id"],"masterbot_name":bot["name"],
            "resource_bundle_id":f"masterbot-resource-{bot['id']:03d}",
            "readiness_status":"requirements_defined_not_provisioned",
            "logical_database_namespace":f"dreamco_masterbot_{bot['id']:03d}",
            "dataset_discovery_lane_id":tax["lane_id"],
            "dataset_rights_status":"UNVERIFIED_DISCOVERY_ONLY",
            "dataset_training_approved":False,
            "capability_pack_ids":tax["capability_pack_ids"],
            "domain_mapping":{
                "mapping_status":"shared_platform_service_no_primary_domain" if shared else "approved_primary_domain_mapping",
                "domain_id":None if shared else mapping["domain_id"],
                "domain_name":None if shared else mapping["domain_name"],
                "owner_review_required":False,"owner_approval_status":"owner_approved_github_identity_attested",
                "unresolved":False,"shared_platform_service":shared
            }
        })
    domain_routes=[]
    for domain in domains:
        domain_id=domain["domain_id"]
        model=model_by_id[domain_id]
        status=domain.get("mapping_status")
        if status=="approved_exact_name_match":
            masterbot_id=domain.get("masterbot_id")
            collaborator_ids=[]
            route_type="independent_domain_model_with_primary_masterbot_link"
            capability_route=tax_routes[masterbot_id]
        elif status=="approved_collaborator_mapping":
            masterbot_id=None
            collaborator_ids=list(domain.get("collaborator_masterbot_ids") or [])
            if len(collaborator_ids)!=1 or collaborator_ids[0] not in tax_routes:
                raise ValueError(f"approved collaborator MasterBot route missing for {domain_id}")
            route_type="independent_domain_model_with_collaborator_masterbot_link"
            capability_route=tax_routes[collaborator_ids[0]]
        else:
            raise ValueError(f"unresolved domain mapping is forbidden: {domain_id}")
        artifacts=model.get("artifacts") or {}
        domain_routes.append({
            "domain_id":domain_id,"domain_name":domain["domain_name"],
            "model_route_type":"independent_full_weight_domain_model",
            "domain_model_id":model["model_id"],"domain_model_artifact_root":artifacts.get("root"),
            "domain_model_status":model.get("model_status"),
            "parameter_count_target":model.get("parameter_count_target"),
            "primary_masterbot_id":masterbot_id,
            "collaborator_masterbot_ids":collaborator_ids,
            "mapping_status":status,"route_type":route_type,
            "resource_bundle_id":f"domain-model-resource-{domain_id}",
            "readiness_status":"requirements_defined_not_provisioned",
            "logical_database_namespace":f"dreamco_domain_model_{domain_id}",
            "dataset_discovery_lane_id":f"domain-model-discovery-{domain_id}",
            "dataset_search_queries":[f"{domain['domain_name']} original training dataset",f"{domain['domain_name']} benchmark",f"{domain['domain_name']} domain evaluation"],
            "capability_pack_ids":list(capability_route["capability_pack_ids"]),
            "dataset_rights_status":"UNVERIFIED_DISCOVERY_ONLY",
            "dataset_training_approved":False,"owner_review_required":False,
            "domain_model_checkpoint_exists":False,"domain_model_inference_enabled":False,
            "domain_model_training_enabled":False,"shared_platform_masterbot_ids":list(range(46,66))
        })
    primary_rows=[row for row in domains if row["mapping_status"]=="approved_exact_name_match"]
    collaborator_rows=[row for row in domains if row["mapping_status"]=="approved_collaborator_mapping"]
    shared_platform_services=[{"masterbot_id":x["id"],"masterbot_name":x["name"],
        "primary_domain_id":None,"primary_domain_name":None,
        "decision":"SHARED_PLATFORM_SERVICE_NO_PRIMARY_DOMAIN",
        "availability":"all_55_domain_divisions","owner_approval_status":"owner_approved_github_identity_attested",
        "owner_approval":None,"resource_bundle_id":f"masterbot-resource-{x['id']:03d}"}
        for x in bots if 46<=x["id"]<=65]
    return {
        "schema":"dreamco.division_resource_readiness_map.v1",
        "status":"requirements_defined_not_provisioned",
        "source_of_truth":["config/generated/masterbot-55-domain-crosswalk.json","config/domain-55-training-registry.json","config/masterbot-65-registry.json"],
        "counts":{
            "masterbots":65,"masterbot_model_records":65,"domain_model_records":55,
            "independent_training_targets":120,"domain_divisions":55,
            "approved_primary_domain_mappings":45,"approved_collaborator_domain_mappings":10,
            "shared_platform_masterbots":20,"unresolved_masterbot_mappings":0,
            "unresolved_domain_profiles":0,"domain_resource_routes":55,
            "standalone_domain_resource_bundles":55
        },
        "source_blob_shas":source_blob_shas,"resource_contract":RESOURCE_CONTRACT,
        "machine_learning_practices":ML_PRACTICES,"resource_templates":templates,
        "routes":routes,"domain_routes":domain_routes,
        "owner_review":{
            "masterbot_domain_decisions":[],
            "approved_primary_domain_mappings":primary_rows,
            "approved_collaborator_domain_mappings":collaborator_rows,
            "shared_platform_services":shared_platform_services,
            "unassigned_domain_profiles":[],
            "approved_crosswalk":"config/generated/masterbot-55-domain-crosswalk.json"
        },
        "truth":"This map defines separate requirements and resource namespaces for 65 MasterBot models and 55 domain models. All 120 targets remain untrained and unprovisioned; dataset rights are unverified; no live integration, benchmark mastery, or production readiness is implied."
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    paths={"masterbot_registry":REGISTRY,"taxonomy_map":TAXONOMY,"domain_crosswalk":CROSSWALK,
        "hf_capability_packs":PACKS,"buddy_model_router":ROUTER}
    texts={k:p.read_text(encoding="utf-8") for k,p in paths.items()}
    docs={k:json.loads(v) for k,v in texts.items()}
    hashes={k:git_blob_sha(v) for k,v in texts.items()}
    payload=build(docs["masterbot_registry"],docs["taxonomy_map"],docs["domain_crosswalk"],
        docs["hf_capability_packs"],docs["buddy_model_router"],hashes)
    encoded=json.dumps(payload,ensure_ascii=False,separators=(",",":"))+"\n"
    reconciliation=json.loads(RECONCILIATION.read_text(encoding="utf-8"))
    reconciliation_counts=reconciliation["counts"]
    platform_ids=[row["id"] for row in reconciliation["shared_platform_masterbots"]]
    if platform_ids != list(range(46,66)):
        raise SystemExit("Shared platform MasterBot identities must remain exactly 46-65")
    review_payload={"schema":"dreamco.masterbot_domain_owner_review.v3",
        "status":"user_approved_proposals_pending_github_identity_attestation",
        "source_refs":[
            "config/generated/masterbot-45-domain-crosswalk.json",
            "config/generated/masterbot-55-domain-crosswalk.json",
            "config/generated/division-reconciliation.json",
            "config/division-reconciliation-policy.json",
            "config/review/division-owner-conversation-approval.json",
            "shared/division-production-contract.ts",
            "config/masterbot-65-registry.json"
        ],
        "counts":{"unresolved_masterbot_mappings":len(payload["owner_review"]["masterbot_domain_decisions"]),
            "proposed_exact_name_matches":len(payload["owner_review"]["proposed_exact_name_matches"]),
            "unassigned_domain_profiles":len(payload["owner_review"]["unassigned_domain_profiles"]),
            "original_core_domain_profiles":reconciliation_counts["original_core_divisions"],
            "promoted_supplemental_domain_profiles":reconciliation_counts["promoted_supplemental_divisions"],
            "total_domain_profiles":reconciliation_counts["total_domain_divisions"],
            "shared_platform_masterbots":len(payload["owner_review"]["shared_platform_services"])},
        "instructions":"The user explicitly approved the 45 exact-name proposals, ten supplemental collaborator proposals, and shared-platform classification in chat on 2026-11-24. This conversational approval is recorded, but GitHub identity has not been independently attested. Preserve the approval provenance and do not represent it as a signed GitHub review. Keep MasterBots 46-65 as shared platform services with no primary domain owner. Do not infer any other mapping. Resource bundles remain requirements-defined, not provisioned; no training, mastery, or production readiness is implied.",
        "domain_taxonomy":{"original_core_divisions":reconciliation_counts["original_core_divisions"],
            "promoted_supplemental_divisions":reconciliation_counts["promoted_supplemental_divisions"],
            "total_domain_divisions":reconciliation_counts["total_domain_divisions"],
            "shared_platform_masterbot_ids":{"first":min(platform_ids),"last":max(platform_ids),"count":len(platform_ids)},
            "policy":"The 20 shared-platform MasterBots are cross-domain services available to all 55 domain divisions; they are not additional domain divisions and receive no primary domain owner through this record."},
        **payload["owner_review"]}
    review_encoded=json.dumps(review_payload,indent=2,ensure_ascii=False)+"\n"
    if args.check:
        if not OUTPUT.exists():
            raise SystemExit("Division resource readiness map is missing; regenerate it")
        actual=OUTPUT.read_text(encoding="utf-8")
        if actual!=encoded:
            mismatch=next((i for i,(a,b) in enumerate(zip(actual,encoded)) if a!=b),min(len(actual),len(encoded)))
            left=max(0,mismatch-100);right=mismatch+180
            raise SystemExit("Division resource readiness map is stale at byte "
                f"{mismatch}; actual={actual[left:right]!r}; expected={encoded[left:right]!r}")
        if not OWNER_REVIEW.exists():
            raise SystemExit("MasterBot/domain owner-review queue is missing; regenerate it")
        actual_review=OWNER_REVIEW.read_text(encoding="utf-8")
        if actual_review!=review_encoded:
            mismatch=next((i for i,(a,b) in enumerate(zip(actual_review,review_encoded)) if a!=b),min(len(actual_review),len(review_encoded)))
            left=max(0,mismatch-100);right=mismatch+180
            raise SystemExit("MasterBot/domain owner-review queue is stale at byte "
                f"{mismatch}; actual={actual_review[left:right]!r}; expected={review_encoded[left:right]!r}")
    else:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        OWNER_REVIEW.parent.mkdir(parents=True,exist_ok=True)
        OUTPUT.write_text(encoded,encoding="utf-8")
        OWNER_REVIEW.write_text(review_encoded,encoding="utf-8")
    print(json.dumps({"ok":True,**payload["counts"],"readiness_status":payload["status"]},indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
