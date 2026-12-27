"""Signed four-domain fail-closed production evidence gate."""
from __future__ import annotations
import hashlib, hmac, json, math, os, re, subprocess, tempfile, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

REQUIRED_DOMAINS = ("benchmarks_and_training", "specialist_runtime", "live_data_connections", "operational_receipts")
REQUIRED_ARTIFACTS = {
 "benchmarks_and_training": ("training_metrics.json","weights.safetensors","tokenizer.json","holdout_eval.json"),
 "specialist_runtime": ("sandbox_execution.json","memory_profile.json","unit_test_report.xml"),
 "live_data_connections": ("connector_health.json","auth_scope_audit.json","freshness_watermark.json"),
 "operational_receipts": ("deployment_manifest.json","rollback_drill.json","sbom.cyclonedx.json","grype.json"),
}
SHA = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")

class EvidenceGateError(RuntimeError):
    """Required proof is absent, stale, invalid, or cryptographically untrusted."""

def _canonical(obj: Any) -> bytes:
    def normalize(value: Any) -> Any:
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        if isinstance(value, dict):
            return {key: normalize(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [normalize(item) for item in value]
        return value
    return json.dumps(normalize(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()

def _json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.stat().st_size == 0:
        raise EvidenceGateError(f"Missing or empty proof artifact: {path}")
    try: data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise EvidenceGateError(f"Invalid JSON artifact {path}: {exc}") from exc
    if not isinstance(data, dict): raise EvidenceGateError(f"Expected JSON object: {path}")
    return data

def _num(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value):
        raise EvidenceGateError(f"Missing/invalid numeric metric: {name}")
    return float(value)

def _time(value: Any, name: str) -> datetime:
    if not isinstance(value,str): raise EvidenceGateError(f"Missing timestamp: {name}")
    try: result = datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc: raise EvidenceGateError(f"Invalid timestamp: {name}") from exc
    if result.tzinfo is None: raise EvidenceGateError(f"Timezone required: {name}")
    return result.astimezone(timezone.utc)

class FourDomainEvidenceGate:
    def __init__(self, ledger_dir: str | Path = "evidence/ledger", *, signing_key: str | bytes | None = None,
                 freshness_ttl_seconds: int = 3600, receipt_ttl_seconds: int = 86400,
                 artifacts_dir: str | Path = "evidence/artifacts", now: datetime | None = None):
        key = signing_key if signing_key is not None else os.getenv("BUDDY_EVIDENCE_SIGNING_KEY")
        if isinstance(key,str): key = key.encode()
        if not isinstance(key,bytes) or len(key)<32: raise EvidenceGateError("BUDDY_EVIDENCE_SIGNING_KEY must be at least 32 bytes")
        self.key=key; self.ledger_dir=Path(ledger_dir); self.manifest_path=self.ledger_dir.parent/"manifest.json"; self.artifacts_dir=Path(artifacts_dir)
        self.freshness_ttl_seconds=freshness_ttl_seconds; self.receipt_ttl_seconds=receipt_ttl_seconds
        self.now=now or datetime.now(timezone.utc); self.ledger_dir.mkdir(parents=True,exist_ok=True)

    @staticmethod
    def hash_file(path: Path) -> str:
        if not path.is_file() or path.stat().st_size==0: raise EvidenceGateError(f"Missing or empty proof artifact: {path}")
        h=hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
        return h.hexdigest()

    def _sign(self,payload: Mapping[str,Any])->str:
        return hmac.new(self.key,_canonical(payload),hashlib.sha256).hexdigest()

    @staticmethod
    def _atomic(path: Path,payload: Mapping[str,Any])->None:
        path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix="."+path.name+".",dir=path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(payload,f,sort_keys=True,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

    def _validate(self,domain: str,files: Mapping[str,Path],commit_sha: str)->dict[str,Any]:
        if set(files)!=set(REQUIRED_ARTIFACTS[domain]): raise EvidenceGateError(f"{domain}: exact required artifact set missing")
        if domain=="benchmarks_and_training":
            train=_json(files["training_metrics.json"]); hold=_json(files["holdout_eval.json"]); tokenizer=_json(files["tokenizer.json"])
            weight_hash=self.hash_file(files["weights.safetensors"])
            losses=train.get("loss_history")
            if not isinstance(losses,list) or len(losses)<2: raise EvidenceGateError("Training requires step-by-step loss history")
            vals=[_num(x,"loss_history") for x in losses]
            if vals[-1]>=vals[0]: raise EvidenceGateError("Training loss did not decrease")
            steps=train.get("steps_completed")
            if not isinstance(steps,int) or steps<len(losses) or steps<1: raise EvidenceGateError("Training step count is missing/inconsistent")
            if train.get("weights_provenance_sha256")!=weight_hash: raise EvidenceGateError("Weights provenance SHA-256 mismatch")
            a=train.get("train_prompt_sha256"); b=hold.get("holdout_prompt_sha256")
            if not isinstance(a,list) or not isinstance(b,list) or not b or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in a+b):
                raise EvidenceGateError("Hashed train and holdout prompt inventories are required")
            if set(a)&set(b) or hold.get("overlap_count")!=0: raise EvidenceGateError("Holdout contamination detected")
            score=_num(hold.get("pass_at_1"),"holdout pass_at_1")
            if not 0<=score<=1 or not tokenizer: raise EvidenceGateError("Invalid holdout score or tokenizer")
            return {"initial_loss":vals[0],"final_loss":vals[-1],"steps_completed":steps,"holdout_pass_at_1":score,"holdout_overlap_count":0,"weights_sha256":weight_hash}
        if domain=="specialist_runtime":
            run=_json(files["sandbox_execution.json"]); mem=_json(files["memory_profile.json"])
            if run.get("adapter_mode")!="local_checkpoint" or run.get("used_mock_adapter") is not False: raise EvidenceGateError("Runtime must use local checkpoint, never mock fallback")
            traces=run.get("traces_executed")
            if isinstance(traces,bool) or not isinstance(traces,int) or traces<1 or not isinstance(run.get("checkpoint_sha256"),str) or not SHA.fullmatch(run["checkpoint_sha256"]): raise EvidenceGateError("Live inference trace/checkpoint SHA missing")
            try: root=ET.parse(files["unit_test_report.xml"]).getroot()
            except (OSError,ET.ParseError) as exc: raise EvidenceGateError(f"Invalid JUnit XML: {exc}") from exc
            suites=[root] if root.tag=="testsuite" else list(root.findall(".//testsuite"))
            if not suites: raise EvidenceGateError("JUnit report contains no testsuite")
            total=sum(int(x.get("tests",0)) for x in suites); fail=sum(int(x.get("failures",0))+int(x.get("errors",0)) for x in suites); skip=sum(int(x.get("skipped",0)) for x in suites)
            ram=_num(mem.get("peak_ram_mb"),"peak_ram_mb"); budget=_num(mem.get("hardware_budget_mb"),"hardware_budget_mb")
            p50=_num(mem.get("p50_latency_ms"),"p50_latency_ms"); p95=_num(mem.get("p95_latency_ms"),"p95_latency_ms")
            if total<1 or fail or skip: raise EvidenceGateError("Runtime tests missing, failed, or skipped")
            if ram<=0 or budget<=0 or ram>budget or p50<=0 or p95<p50: raise EvidenceGateError("Runtime RAM budget or latency metrics invalid")
            return {"passed_tests":total,"failed_tests":fail,"skipped_tests":skip,"peak_ram_mb":ram,"hardware_budget_mb":budget,"p50_latency_ms":p50,"p95_latency_ms":p95}
        if domain=="live_data_connections":
            health=_json(files["connector_health.json"]); auth=_json(files["auth_scope_audit.json"]); mark=_json(files["freshness_watermark.json"])
            status=health.get("http_status")
            if isinstance(status,bool) or not isinstance(status,int): raise EvidenceGateError("Connector HTTP status must be a measured integer")
            if health.get("source_mode")!="live" or health.get("used_cached_fixture") is not False or not 200<=status<300: raise EvidenceGateError("Connector is not a successful live endpoint")
            if auth.get("auth_verified") is not True or auth.get("credential_valid") is not True: raise EvidenceGateError("Connector credentials are expired/unverified")
            required=auth.get("required_scopes"); granted=auth.get("granted_scopes")
            if not isinstance(required,list) or not required or not isinstance(granted,list) or any(not isinstance(x,str) or not x.strip() for x in required+granted) or not set(required)<=set(granted): raise EvidenceGateError("Required connector scopes missing")
            count=mark.get("records_ingested")
            if isinstance(count,bool) or not isinstance(count,int): raise EvidenceGateError("Connector record count must be a measured integer")
            age=(self.now-_time(mark.get("watermark_utc"),"watermark")).total_seconds()
            if count<1 or age < -60 or age>self.freshness_ttl_seconds: raise EvidenceGateError("Connector watermark is empty, future-dated, or stale")
            return {"http_status":status,"records_ingested":count,"auth_verified":True,"watermark_age_seconds":int(age)}
        deploy=_json(files["deployment_manifest.json"]); rollback=_json(files["rollback_drill.json"]); sbom=_json(files["sbom.cyclonedx.json"]); grype=_json(files["grype.json"])
        if deploy.get("commit_sha")!=commit_sha or not deploy.get("environment") or not deploy.get("owner"): raise EvidenceGateError("Deployment manifest commit/environment/owner mismatch")
        try: dirty=subprocess.check_output(["git","status","--porcelain"],text=True).strip()
        except (OSError,subprocess.CalledProcessError) as exc: raise EvidenceGateError(f"Cannot verify full git workspace: {exc}") from exc
        if dirty: raise EvidenceGateError("Git workspace is dirty, including untracked files")
        if rollback.get("restore_verified") is not True or not rollback.get("drill_id") or rollback.get("commit_sha")!=commit_sha: raise EvidenceGateError("Commit-bound rollback drill missing/unverified")
        if sbom.get("bomFormat")!="CycloneDX" or not isinstance(sbom.get("components"),list): raise EvidenceGateError("Valid CycloneDX SBOM required")
        if sbom.get("critical_vulnerabilities")!=0 or sbom.get("secret_scan_hits")!=0 or sbom.get("license_scan_passed") is not True: raise EvidenceGateError("SBOM, license, or secret scan failed")
        descriptor=grype.get("descriptor") or {}; source=grype.get("source") or {}; matches=grype.get("matches")
        if descriptor.get("name")!="grype" or not descriptor.get("version") or source.get("type")!="sbom" or not isinstance(matches,list): raise EvidenceGateError("Valid Grype SBOM scan report required")
        if any(not isinstance(item,dict) for item in matches): raise EvidenceGateError("Grype matches must be objects")
        high_count=sum(1 for item in matches if str(((item.get("vulnerability") or {}).get("severity",""))).strip().lower()=="high")
        critical_count=sum(1 for item in matches if str(((item.get("vulnerability") or {}).get("severity",""))).strip().lower()=="critical")
        if high_count or critical_count: raise EvidenceGateError("Grype high or critical vulnerabilities present")
        return {"git_dirty":False,"environment":deploy["environment"],"owner":deploy["owner"],"rollback_verified":True,"sbom_clean":True,"grype_clean":True,"grype_match_count":len(matches),"grype_high_count":0,"grype_critical_count":0,"component_count":len(sbom["components"])}

    def record_receipt(self,domain: str,commit_sha: str,artifacts: Mapping[str,str|Path])->dict[str,Any]:
        if domain not in REQUIRED_DOMAINS: raise EvidenceGateError(f"Unknown domain: {domain}")
        if not isinstance(commit_sha,str) or not COMMIT.fullmatch(commit_sha): raise EvidenceGateError("Full 40-character commit SHA required")
        files={k:Path(v) for k,v in artifacts.items()}; metrics=self._validate(domain,files,commit_sha)
        hashes={k:self.hash_file(v) for k,v in sorted(files.items())}
        payload={"schema":"dreamco.four_domain_receipt.v1","domain":domain,"commit_sha":commit_sha,
                 "timestamp_utc":self.now.isoformat(),"artifact_hashes":hashes,"metrics":metrics}
        receipt={**payload,"signed_payload":_canonical(payload).decode("utf-8"),
                 "signature":{"algorithm":"HMAC-SHA256","value":hmac.new(self.key,_canonical(payload),hashlib.sha256).hexdigest()}}
        path=self.ledger_dir/(domain+"_receipt.json"); self._atomic(path,receipt)
        manifest={"schema":"dreamco.four_domain_manifest.v1","commit_sha":commit_sha,"receipts":{}}
        if self.manifest_path.exists():
            old=json.loads(self.manifest_path.read_text())
            if old.get("commit_sha")==commit_sha: manifest=old
        manifest.pop("signature",None); manifest.pop("signed_payload",None); manifest["receipts"][domain]=self.hash_file(path)
        self._atomic(self.manifest_path,{**manifest,"signed_payload":_canonical(manifest).decode("utf-8"),
            "signature":{"algorithm":"HMAC-SHA256","value":self._sign(manifest)}})
        return receipt

    def assert_production_ready(self,expected_commit_sha: str)->dict[str,Any]:
        if not isinstance(expected_commit_sha,str) or not COMMIT.fullmatch(expected_commit_sha): raise EvidenceGateError("Expected full commit SHA required")
        if not self.manifest_path.is_file(): raise EvidenceGateError("BLOCKED: Missing signed evidence/manifest.json")
        try: manifest=json.loads(self.manifest_path.read_text())
        except (OSError,json.JSONDecodeError) as exc: raise EvidenceGateError(f"BLOCKED: Invalid manifest: {exc}") from exc
        payload={k:v for k,v in manifest.items() if k not in ("signature","signed_payload")}; sig=manifest.get("signature",{})
        signed_payload=manifest.get("signed_payload")
        if not isinstance(signed_payload,str) or signed_payload!=_canonical(payload).decode("utf-8"): raise EvidenceGateError("BLOCKED: Manifest canonical payload mismatch")
        if sig.get("algorithm")!="HMAC-SHA256" or not hmac.compare_digest(str(sig.get("value","")),hmac.new(self.key,signed_payload.encode("utf-8"),hashlib.sha256).hexdigest()): raise EvidenceGateError("BLOCKED: Manifest signature invalid")
        if manifest.get("schema")!="dreamco.four_domain_manifest.v1" or manifest.get("commit_sha")!=expected_commit_sha: raise EvidenceGateError("BLOCKED: Manifest stale/malformed")
        receipts=manifest.get("receipts",{}); summary={}
        for domain in REQUIRED_DOMAINS:
            path=self.ledger_dir/(domain+"_receipt.json")
            if not path.is_file(): raise EvidenceGateError(f"BLOCKED: Missing receipt for {domain}")
            if receipts.get(domain)!=self.hash_file(path): raise EvidenceGateError(f"BLOCKED: Manifest digest mismatch for {domain}")
            data=json.loads(path.read_text()); body={k:v for k,v in data.items() if k not in ("signature","signed_payload")}; signature=data.get("signature",{})
            signed_payload=data.get("signed_payload")
            if not isinstance(signed_payload,str) or signed_payload!=_canonical(body).decode("utf-8"): raise EvidenceGateError(f"BLOCKED: Receipt canonical payload mismatch for {domain}")
            expected_signature=hmac.new(self.key,signed_payload.encode("utf-8"),hashlib.sha256).hexdigest()
            if signature.get("algorithm")!="HMAC-SHA256" or not hmac.compare_digest(str(signature.get("value","")),expected_signature): raise EvidenceGateError(f"BLOCKED: Receipt signature invalid for {domain}")
            if data.get("schema")!="dreamco.four_domain_receipt.v1" or data.get("domain")!=domain or data.get("commit_sha")!=expected_commit_sha: raise EvidenceGateError(f"BLOCKED: Receipt identity/SHA mismatch for {domain}")
            age=(self.now-_time(data.get("timestamp_utc"),domain+" receipt")).total_seconds()
            if age < -60 or age>self.receipt_ttl_seconds: raise EvidenceGateError(f"BLOCKED: Expired receipt for {domain}")
            hashes=data.get("artifact_hashes",{})
            if set(hashes)!=set(REQUIRED_ARTIFACTS[domain]): raise EvidenceGateError(f"BLOCKED: Incomplete artifact inventory for {domain}")
            for name,digest in hashes.items():
                if not isinstance(digest,str) or not SHA.fullmatch(digest): raise EvidenceGateError(f"BLOCKED: Invalid artifact digest {domain}/{name}")
                target=self.artifacts_dir/name
                if not target.is_file() or self.hash_file(target)!=digest: raise EvidenceGateError(f"BLOCKED: Artifact changed/missing {domain}/{name}")
            summary[domain]={"verified":True,"timestamp_utc":data["timestamp_utc"],"artifact_count":len(hashes),"metrics":data["metrics"]}
        if set(receipts)!=set(REQUIRED_DOMAINS): raise EvidenceGateError("BLOCKED: Manifest must contain exactly four domains")
        return {"production_ready":True,"commit_sha":expected_commit_sha,"domains":summary}
