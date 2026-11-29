"""Build a local, source-cited SQLite FTS5 index of approved repository files."""
from __future__ import annotations
import argparse,fnmatch,hashlib,json,re,sqlite3,subprocess
from pathlib import Path
from typing import Any

def git(root:Path,*args:str)->str:
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
def sha256(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def chunk_text(text:str,chunk_lines:int,overlap:int):
    lines=text.splitlines()
    if chunk_lines<1 or not 0<=overlap<chunk_lines: raise ValueError("invalid chunk geometry")
    start=0
    while start<len(lines):
        end=min(len(lines),start+chunk_lines)
        body="\n".join(lines[start:end]).strip()
        if body: yield start+1,end,body
        if end==len(lines): break
        start=end-overlap
def eligible(path:str,policy:dict)->bool:
    p=path.replace("\\","/")
    if not any(p==root or p.startswith(root) for root in policy["include_roots"]): return False
    if Path(p).suffix.lower() not in policy["allowed_extensions"]: return False
    if Path(p).name in policy["exclude_names"]: return False
    if any(fragment in "/"+p for fragment in policy["exclude_path_fragments"]): return False
    return True
def build_index(root:Path,policy_path:Path,out_dir:Path,approval_ticket:str,signing_key_path:Path)->dict[str,Any]:
    policy=json.loads(policy_path.read_text(encoding="utf-8"))
    if policy.get("schema")!="dreamco.authorized_repo_index_policy.v1" or policy.get("approval_status")!="OWNER_APPROVED_FOR_INTERNAL_RETRIEVAL":
        raise PermissionError("repository retrieval policy is not owner-approved")
    if not approval_ticket.strip() or approval_ticket!=policy.get("approval_basis"):
        raise PermissionError("repository indexing approval ticket does not match policy")
    if not signing_key_path.is_file(): raise PermissionError("Ed25519 index signing key is required")
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key=load_pem_private_key(signing_key_path.read_bytes(),password=None)
    if not isinstance(key,Ed25519PrivateKey): raise ValueError("repository index signer must be an Ed25519 private key")
    commit=git(root,"rev-parse","HEAD")
    tracked=git(root,"ls-files","-z").split("\0")
    out_dir.mkdir(parents=True,exist_ok=True)
    db_path=out_dir/"buddy-repo-index.sqlite3"
    if db_path.exists(): db_path.unlink()
    db=sqlite3.connect(db_path)
    db.execute("CREATE VIRTUAL TABLE chunks USING fts5(path UNINDEXED,line_start UNINDEXED,line_end UNINDEXED,commit_sha UNINDEXED,content_sha256 UNINDEXED,body, tokenize='unicode61')")
    records=[]; skipped={"policy":0,"size":0,"binary":0,"secret":0,"decode":0}
    patterns=[re.compile(x) for x in policy["secret_scan_patterns"]]
    for rel in tracked:
        if not rel or not eligible(rel,policy): skipped["policy"]+=1; continue
        path=root/rel
        if not path.is_file() or path.is_symlink(): skipped["policy"]+=1; continue
        raw=path.read_bytes()
        if len(raw)>int(policy["max_file_bytes"]): skipped["size"]+=1; continue
        if b"\0" in raw: skipped["binary"]+=1; continue
        try: content=raw.decode("utf-8")
        except UnicodeDecodeError: skipped["decode"]+=1; continue
        if any(pattern.search(content) for pattern in patterns): skipped["secret"]+=1; continue
        file_hash=sha256(raw)
        for start,end,body in chunk_text(content,int(policy["chunk_lines"]),int(policy["overlap_lines"])):
            body_hash=sha256(body.encode())
            source_ref=f"{rel}#L{start}-L{end}@{commit}"
            db.execute("INSERT INTO chunks(path,line_start,line_end,commit_sha,content_sha256,body) VALUES(?,?,?,?,?,?)",(rel,start,end,commit,body_hash,body))
            records.append({"source_ref":source_ref,"path":rel,"line_start":start,"line_end":end,"commit_sha":commit,"file_sha256":file_hash,"chunk_sha256":body_hash,"text":body})
    db.commit(); db.execute("PRAGMA optimize"); db.close()
    payload={"schema":"dreamco.buddy_repo_index_manifest.v1","repository":policy["repository"],"commit_sha":commit,
             "policy_sha256":sha256(policy_path.read_bytes()),"chunk_count":len(records),"database_file":db_path.name,
             "database_sha256":sha256(db_path.read_bytes()),"skipped_counts":skipped,
             "training_permission":"NOT_GRANTED_BY_RETRIEVAL_INDEX","source_citations":"path and exact line range pinned to commit"}
    manifest=out_dir/"index-manifest.json"; manifest.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    signature=key.sign(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
    import base64
    (out_dir/"index-manifest.sig").write_text(base64.b64encode(signature).decode()+"\n",encoding="ascii")
    with (out_dir/"chunks.jsonl").open("w",encoding="utf-8") as f:
        for row in records:f.write(json.dumps(row,ensure_ascii=False)+"\n")
    return payload
def main():
    p=argparse.ArgumentParser();p.add_argument("--repo-root",type=Path,default=Path("."));p.add_argument("--policy",type=Path,default=Path("config/authorized-repo-index-policy.json"));p.add_argument("--approval-ticket",required=True);p.add_argument("--signing-key",type=Path,required=True);p.add_argument("--out",type=Path,default=Path("artifacts/buddy-repo-index"))
    a=p.parse_args();result=build_index(a.repo_root.resolve(),a.policy,a.out,a.approval_ticket,a.signing_key);print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
