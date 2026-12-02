"""Atomic branch-only publisher for generated business app bundles."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/github", tags=["Business App Publisher"])

SENSITIVE_PATH_PARTS = {
    ".env", ".aws", ".ssh", ".docker", ".kube", ".azure", ".gcloud", ".terraform",
    ".npmrc", ".pypirc", ".netrc", ".pgpass", ".my.cnf", ".vault-token",
    "id_rsa", "id_ecdsa", "id_ed25519", "id_ed25519_sk",
    "terraform.tfstate", "terraform.tfstate.backup",
}
SENSITIVE_SUFFIXES = (".pem", ".key", ".p8", ".p12", ".pfx", ".crt", ".cer", ".der", ".jks", ".keystore", ".kdbx")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\\b"),
    re.compile(r"\\bgithub_pat_[A-Za-z0-9_]{20,}\\b"),
    re.compile(r"\\bAKIA[0-9A-Z]{16}\\b"),
    re.compile(r"\\bxox[baprs]-[A-Za-z0-9-]{10,}\\b"),
    re.compile(r"\\bsk-[A-Za-z0-9]{20,}\\b"),
    re.compile(r"\\bAIza[0-9A-Za-z_-]{35}\\b"),
)


def _is_sensitive_path(relative_path: str) -> bool:
    parts = Path(relative_path).parts
    for part in parts:
        lowered = part.lower()
        if lowered in SENSITIVE_PATH_PARTS or lowered.startswith(".env"):
            return True
        if lowered.endswith(SENSITIVE_SUFFIXES) or "credential" in lowered or "secret" in lowered:
            return True
    return False


def _contains_secret_material(content: bytes) -> bool:
    text = content.decode("utf-8", errors="ignore")
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)



SENSITIVE_PATH_PARTS = {
    ".env", ".aws", ".ssh", ".docker", ".kube", ".azure", ".gcloud", ".terraform",
    ".npmrc", ".pypirc", ".netrc", ".pgpass", ".my.cnf", ".vault-token",
    "id_rsa", "id_ecdsa", "id_ed25519", "id_ed25519_sk",
    "terraform.tfstate", "terraform.tfstate.backup",
}
SENSITIVE_SUFFIXES = (".pem", ".key", ".p8", ".p12", ".pfx", ".crt", ".cer", ".der", ".jks", ".keystore", ".kdbx")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\\b"),
    re.compile(r"\\bgithub_pat_[A-Za-z0-9_]{20,}\\b"),
    re.compile(r"\\bAKIA[0-9A-Z]{16}\\b"),
    re.compile(r"\\bxox[baprs]-[A-Za-z0-9-]{10,}\\b"),
    re.compile(r"\\bsk-[A-Za-z0-9]{20,}\\b"),
    re.compile(r"\\bAIza[0-9A-Za-z_-]{35}\\b"),
)


def _is_sensitive_path(relative_path: str) -> bool:
    parts = Path(relative_path).parts
    for part in parts:
        lowered = part.lower()
        if lowered in SENSITIVE_PATH_PARTS or lowered.startswith(".env"):
            return True
        if lowered.endswith(SENSITIVE_SUFFIXES) or "credential" in lowered or "secret" in lowered:
            return True
    return False


def _contains_secret_material(content: bytes) -> bool:
    text = content.decode("utf-8", errors="ignore")
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)



class PublishRequest(BaseModel):
    business_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    build_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    open_pull_request: bool = True

def _api(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request("https://api.github.com" + path, data=body, method=method,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DreamCo-Business-App-Factory"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"GitHub API rejected publish request ({exc.code})") from exc

@router.post("/publish-business-build")
def publish_business_build(req: PublishRequest, approval_token: str = Header(alias="X-DreamCo-Publish-Approval")):
    expected_approval = os.getenv("DREAMCO_PUBLISH_APPROVAL_TOKEN")
    if not expected_approval or not hmac.compare_digest(approval_token, expected_approval):
        raise HTTPException(status_code=403, detail="Explicit publisher approval is required")
    root = Path(os.getenv("DREAMCO_GENERATED_BUSINESSES", "generated_businesses")).resolve()
    folder = (root / req.business_id).resolve()
    if root not in folder.parents or not folder.is_dir():
        raise HTTPException(status_code=404, detail="Generated business bundle not found")
    receipt_path = folder / "build_receipt.json"
    if receipt_path.is_symlink() or not receipt_path.is_file():
        raise HTTPException(status_code=400, detail="Missing or unsafe build receipt")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("status") != "SCAFFOLD_GENERATED_REQUIRES_REVIEW" or receipt.get("execution_enabled") is not False:
        raise HTTPException(status_code=409, detail="Bundle is not an eligible review-only scaffold")
    if receipt.get("business_id") != req.business_id or receipt.get("build_hash") != req.build_hash:
        raise HTTPException(status_code=409, detail="Build identity mismatch")
    signing_key = os.getenv("DREAMCO_BUILD_SIGNING_KEY")
    if not signing_key:
        raise HTTPException(status_code=503, detail="Build signing is not configured; publishing is disabled")
    manifest = receipt.get("files")
    if not isinstance(manifest, dict) or not manifest or len(manifest) > 500:
        raise HTTPException(status_code=400, detail="Missing or oversized file manifest")
    files = []
    total_bytes = 0
    for relative, expected_hash in sorted(manifest.items()):
        rel = Path(relative)
        if rel.is_absolute() or ".." in rel.parts or not re.fullmatch(r"[A-Za-z0-9._/-]+", relative):
            raise HTTPException(status_code=400, detail="Unsafe manifest path")
        if _is_sensitive_path(relative):
            raise HTTPException(status_code=400, detail="Business bundle contains a sensitive path; remove it before publishing")
        if _is_sensitive_path(relative):
            raise HTTPException(status_code=400, detail="Business bundle contains a sensitive path; remove it before publishing")
        candidate = folder / rel
        if candidate.is_symlink():
            raise HTTPException(status_code=400, detail="Symlinked manifest files are not publishable")
        path = candidate.resolve()
        if folder not in path.parents or not path.is_file():
            raise HTTPException(status_code=400, detail="Manifest file is missing or unsafe")
        content = path.read_bytes()
        if _contains_secret_material(content):
            raise HTTPException(status_code=400, detail=f"Secret-like material detected in {relative}; remove it before publishing")
        total_bytes += len(content)
        if total_bytes > 50 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Business bundle exceeds 50 MiB publishing limit")
        if hashlib.sha256(content).hexdigest() != expected_hash:
            raise HTTPException(status_code=409, detail=f"File hash mismatch: {relative}")
        files.append((relative, content))
    files.append(("build_receipt.json", receipt_path.read_bytes()))
    actual_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if actual_hash != req.build_hash:
        raise HTTPException(status_code=409, detail="Manifest hash mismatch")
    signature_payload = {key: receipt[key] for key in (
        "status", "business_id", "generated_apps", "vibe_jobs_queued", "vibe_projects",
        "files", "build_hash", "execution_enabled"
    ) if key in receipt}
    signature_body = json.dumps(signature_payload, sort_keys=True, separators=(",", ":")).encode()
    expected_signature = hmac.new(signing_key.encode(), signature_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(str(receipt.get("build_signature") or ""), expected_signature):
        raise HTTPException(status_code=409, detail="Build signature is missing or invalid")
    token = os.getenv("DREAMCO_GITHUB_TOKEN")
    if not token:
        raise HTTPException(status_code=503, detail="GitHub publisher is not configured")
    repo = os.getenv("DREAMCO_GITHUB_REPOSITORY")
    if not repo:
        raise HTTPException(status_code=503, detail="A private GitHub target repository must be configured")
    base = os.getenv("DREAMCO_GITHUB_BASE_BRANCH", "main")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise HTTPException(status_code=500, detail="Invalid configured GitHub repository")
    owner, name = repo.split("/", 1)
    repo_info = _api("GET", f"/repos/{owner}/{name}", token)
    if repo_info.get("private") is not True:
        raise HTTPException(status_code=403, detail="Business-specific artifacts may only be published to a private repository")
    ref = _api("GET", f"/repos/{owner}/{name}/git/ref/heads/{base}", token)
    parent_sha = ref["object"]["sha"]
    commit = _api("GET", f"/repos/{owner}/{name}/git/commits/{parent_sha}", token)
    tree_entries = []
    for relative, content in files:
        blob = _api("POST", f"/repos/{owner}/{name}/git/blobs", token,
                    {"content": base64.b64encode(content).decode(), "encoding": "base64"})
        tree_entries.append({"path": f"generated_businesses/{req.business_id}/{relative}",
                             "mode": "100644", "type": "blob", "sha": blob["sha"]})
    tree = _api("POST", f"/repos/{owner}/{name}/git/trees", token,
                {"base_tree": commit["tree"]["sha"], "tree": tree_entries})
    new_commit = _api("POST", f"/repos/{owner}/{name}/git/commits", token,
                      {"message": f"feat(business-factory): publish review scaffold {req.business_id}",
                       "tree": tree["sha"], "parents": [parent_sha]})
    branch = f"vibe-factory/{req.business_id}-{req.build_hash[:12]}"
    _api("POST", f"/repos/{owner}/{name}/git/refs", token,
         {"ref": f"refs/heads/{branch}", "sha": new_commit["sha"]})
    pr_url = None
    if req.open_pull_request:
        pr = _api("POST", f"/repos/{owner}/{name}/pulls", token, {
            "title": f"[Business App Factory] Review scaffold {req.business_id}",
            "head": branch, "base": base,
            "body": f"Review-only generated scaffold.\n\n- Business ID: {req.business_id}\n- Build hash: {req.build_hash}\n- Files: {len(files)}\n- Runtime execution: disabled by default.\n\nPlease review provenance, generated code, secrets, and policy gates before merging."
        })
        pr_url = pr.get("html_url")
    return {"status": "PULL_REQUEST_OPENED" if pr_url else "BRANCH_PUBLISHED",
            "branch": branch, "pull_request_url": pr_url, "files_committed": len(files)}
