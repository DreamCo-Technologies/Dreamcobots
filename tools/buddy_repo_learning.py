"""DreamCo repository ingestion, cited retrieval, signed datasets and experimental CPU training."""
from __future__ import annotations
import argparse, base64, hashlib, json, re, sqlite3, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; POLICY=ROOT/"config/buddy-repo-learning-policy.json"
EXTS={".md",".rst",".txt",".py",".ts",".tsx",".js",".jsx",".json",".yaml",".yml",".toml",".html",".css",".sql"}
DENY={".git",".venv","venv","node_modules","__pycache__","dist","build",".next","coverage",".cache"}
SECRET=[re.compile(r'(?i)(api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*[\'"][^\'"]{8,}'),re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")]
PII=[re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I),re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),re.compile(r"(?<!\d)(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?!\d)")]
def digest(b): return hashlib.sha256(b).hexdigest()
def sha_file(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for block in iter(lambda:f.read(1048576),b""): h.update(block)
 return h.hexdigest()
def policy_load(path=POLICY):
 p=json.loads(path.read_text())
 if p.get("schema")!="dreamco.buddy_repo_learning_policy.v1" or p.get("training_enabled") is not True: raise PermissionError("repository learning policy does not authorize training")
 return p
def allowed(rel,p):
 q=Path(rel)
 return (not q.is_absolute() and ".." not in q.parts and q.name.lower() not in {".env",".env.local",".env.production","secrets.json","credentials"} and not any(x.lower() in DENY|{"private","customer_exports","user_uploads"} for x in q.parts) and bool(q.parts) and (len(q.parts)==1 or q.parts[0] in p["include_roots"]) and q.suffix.lower() in EXTS)
def scrub(text):
 return "\n".join("[REDACTED: potential credential or personal identifier]" if any(x.search(line) for x in SECRET+PII) else line for line in text.splitlines()).strip()
def make_chunks(text,size,overlap):
 lines=text.splitlines(); start=0
 while start<len(lines):
  end=min(len(lines),start+size); body="\n".join(lines[start:end]).strip()
  if body: yield start+1,end,body
  if end==len(lines): break
  start=end-overlap
def ingest(repo,db,commit,policy_path=POLICY):
 p=policy_load(policy_path); db.parent.mkdir(parents=True,exist_ok=True)
 if db.exists(): db.unlink()
 c=sqlite3.connect(db); c.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
 c.execute("CREATE VIRTUAL TABLE chunks USING fts5(path UNINDEXED,start_line UNINDEXED,end_line UNINDEXED,content_hash UNINDEXED,commit_sha UNINDEXED,body,tokenize='unicode61')")
 nf=nc=0
 for f in sorted(repo.rglob("*")):
  if f.is_symlink() or not f.is_file(): continue
  try:
   f.resolve().relative_to(repo.resolve())
  except ValueError:
   continue
  rel=f.relative_to(repo).as_posix()
  if not allowed(rel,p) or f.stat().st_size>p["max_file_bytes"]: continue
  text=scrub(f.read_text(encoding="utf-8",errors="replace"))
  if not text: continue
  nf+=1
  for first,last,body in make_chunks(text,p["chunk_lines"],p["chunk_overlap"]):
   c.execute("INSERT INTO chunks VALUES(?,?,?,?,?,?)",(rel,first,last,digest(body.encode()),commit,body)); nc+=1
 meta={"schema":"dreamco.buddy_repo_index.v1","commit_sha":commit,"files_indexed":nf,"chunks_indexed":nc,"policy_sha256":sha_file(policy_path)}
 c.executemany("INSERT INTO metadata VALUES(?,?)",[(k,json.dumps(v)) for k,v in meta.items()]); c.commit(); c.close(); return meta
def search(db,query,limit=8):
 tokens=re.findall(r"[^\W_]+",str(query),flags=re.UNICODE)
 if not tokens or limit < 1: return []
 fts_query=" OR ".join('"' + term.replace('"','""') + '"' for term in tokens[:32])
 c=sqlite3.connect(db); c.row_factory=sqlite3.Row
 try:
  rows=c.execute("SELECT path,start_line,end_line,content_hash,commit_sha,snippet(chunks,5,'[',']',' … ',18) excerpt,bm25(chunks) score FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT ?",(fts_query,limit)).fetchall()
 finally:
  c.close()
 return [{"citation":f"{r['path']}#L{r['start_line']}-L{r['end_line']}","commit":r["commit_sha"],"excerpt":r["excerpt"],"sha256":r["content_hash"]} for r in rows]
def split_name(record_id):
 bucket=int(hashlib.sha256(record_id.encode("utf-8")).hexdigest()[:8],16)%100
 return "train" if bucket<90 else "validation" if bucket<95 else "holdout"
def source_group_split(source_path):
 bucket=int(hashlib.sha256(source_path.encode("utf-8")).hexdigest()[:8],16)%100
 return "train" if bucket<90 else "validation" if bucket<95 else "holdout"
def grouped_record_id(commit,source_path,first_line,chunk_hash,target_split):
 nonce=0
 while True:
  candidate=digest(f"{commit}:{source_path}:{first_line}:{chunk_hash}:{nonce}".encode())
  if split_name(candidate)==target_split: return candidate
  nonce+=1
def dataset(db,out,commit,policy_path=POLICY):
 p=policy_load(policy_path); c=sqlite3.connect(db); rows=c.execute("SELECT path,start_line,end_line,content_hash,body FROM chunks ORDER BY path,start_line").fetchall(); c.close()
 out.parent.mkdir(parents=True,exist_ok=True); n=0
 with out.open("w",encoding="utf-8") as w:
  for rel,first,last,h,body in rows:
   if not allowed(rel,p): continue
   group_split=source_group_split(rel)
   task=grouped_record_id(commit,rel,first,h,group_split)
   citation=f"{rel}#L{first}-L{last}"
   record={"task_id":task,"title":f"DreamCo source: {rel}","text":body,"content":body,
    "messages":[
     {"role":"system","content":"You are Buddy studying first-party DreamCo source material. Preserve technical meaning, do not invent details, and cite the provided source path and line range when answering."},
     {"role":"user","content":f"Study this authorized DreamCo repository excerpt from {citation}. Retain its exact technical facts and implementation context."},
     {"role":"assistant","content":body}],
    "source_path":rel,"source_citation":citation,"start_line":first,"end_line":last,
    "source_commit":commit,"source_sha256":h,"source_group_split":group_split,
    "rights_scope":"DREAMCO_ORIGINAL_REPOSITORY"}
   w.write(json.dumps(record,ensure_ascii=False)+"\n"); n+=1
 if n<p["minimum_training_records"]: raise ValueError(f"not enough approved repository chunks: {n}")
 return {"records":n,"sha256":sha_file(out)}
def canonical(v): return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def authorize(data,manifest,sig,private,public,commit,run_id,initiated_by):
 from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
 from cryptography.hazmat.primitives.serialization import Encoding,PrivateFormat,PublicFormat,NoEncryption
 key=Ed25519PrivateKey.generate(); private.parent.mkdir(parents=True,exist_ok=True)
 private.write_bytes(key.private_bytes(Encoding.PEM,PrivateFormat.PKCS8,NoEncryption()))
 public.write_bytes(key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
 approval_reference=f"github-environment:buddy-training-approval:workflow-run-{run_id}"
 approval_gate="GitHub protected environment reviewer gate (reviewer identity not exposed to runner)"
 obj={"schema":"dreamco.foundry.authorization.v1","created_at":int(time.time()),"source":"DreamCo-Technologies/Dreamcobots","source_commit":commit,"authorization_mechanism":"github_protected_environment","approval_reference":approval_reference,"initiated_by":initiated_by,"datasets":[{"dataset_id":"dreamco-repository-study-guides","category":"study_guides","path":data.name,"sha256":sha_file(data),"license_tier":"DREAMCO_ORIGINAL","commercial_use":True,"policy_decision_id":f"workflow-run-{run_id}","approved_by":approval_gate,"initiated_by":initiated_by}],"models":[]}
 manifest.write_text(json.dumps(obj,indent=2)+"\n"); sig.write_text(base64.b64encode(key.sign(canonical(obj))).decode()+"\n")
 ledger=ROOT/"config/buddy-teacher-permissions.json"; ticket=manifest.with_name("run-ticket.json"); tsig=manifest.with_name("run-ticket.sig")
 payload={"schema":"dreamco.foundry.run_ticket.v1","issued_at":int(time.time()),"expires_at":int(time.time())+43200,"git_commit_sha":commit,"manifest_sha256":sha_file(manifest),"teacher_policy_sha256":sha_file(ledger),"target_model_id":"buddy-repo-lm-char-gru-64","division_id":"buddy-core","backbone_id":"dreamco-cpu-gru-v1","backbone_revision":commit,"run_mode":"repository_pretraining","max_token_budget":2000000,"approved_teacher_ids":[],"authorization_mechanism":"github_protected_environment","initiated_by":initiated_by,"approval_reference":approval_reference}
 ticket.write_text(json.dumps(payload,indent=2)+"\n"); tsig.write_text(base64.b64encode(key.sign(canonical(payload))).decode()+"\n")
 return {"manifest_sha256":sha_file(manifest),"ticket_sha256":sha_file(ticket),"signature":"Ed25519"}
def verify(manifest,sig,pub):
 from cryptography.hazmat.primitives.serialization import load_pem_public_key
 sys.path.insert(0,str(ROOT/"stages"/"05_model_foundry")); import guardrails
 m=guardrails.verify_signed_manifest(manifest,sig,pub,verify_dataset_hashes=True)
 ticket=manifest.with_name("run-ticket.json"); tsig=manifest.with_name("run-ticket.sig")
 key=load_pem_public_key(pub.read_bytes()); payload=json.loads(ticket.read_text())
 key.verify(base64.b64decode(tsig.read_text().strip(),validate=True),canonical(payload))
 ledger=ROOT/"config/buddy-teacher-permissions.json"
 teacher_policy=json.loads(ledger.read_text())
 if teacher_policy.get("schema")!="dreamco.buddy_teacher_permissions.v1" or teacher_policy.get("default")!="DENY" or teacher_policy.get("approved_teachers")!=[]: raise PermissionError("repository-only training requires a default-deny teacher ledger with no teacher grants")
 if payload.get("schema")!="dreamco.foundry.run_ticket.v1" or payload.get("git_commit_sha")!=m.get("source_commit") or payload.get("manifest_sha256")!=sha_file(manifest) or payload.get("teacher_policy_sha256")!=sha_file(ledger): raise PermissionError("run ticket binding mismatch")
 issued=payload.get("issued_at",0); expires=payload.get("expires_at",0)
 if not isinstance(issued,int) or not isinstance(expires,int) or expires<=int(time.time()) or issued>int(time.time())+60 or expires-issued>43200: raise PermissionError("run ticket expired, malformed or outside maximum TTL")
 if payload.get("target_model_id")!="buddy-repo-lm-char-gru-64" or payload.get("division_id")!="buddy-core" or payload.get("backbone_id")!="dreamco-cpu-gru-v1" or payload.get("backbone_revision")!=m.get("source_commit") or payload.get("run_mode")!="repository_pretraining": raise PermissionError("run ticket target binding mismatch")
 if payload.get("approved_teacher_ids")!=[] or not isinstance(payload.get("max_token_budget"),int) or not 0<payload["max_token_budget"]<=2000000: raise PermissionError("run ticket teacher scope or token budget invalid")
 if payload.get("approval_reference")!=m.get("approval_reference"): raise PermissionError("run ticket approval reference mismatch")
 approval_gate="GitHub protected environment reviewer gate (reviewer identity not exposed to runner)"
 expected_prefix="github-environment:buddy-training-approval:workflow-run-"
 if m.get("authorization_mechanism")!="github_protected_environment" or payload.get("authorization_mechanism")!="github_protected_environment": raise PermissionError("training authorization must originate from the protected GitHub environment")
 if not str(m.get("approval_reference","")).startswith(expected_prefix) or not m.get("initiated_by") or payload.get("initiated_by")!=m.get("initiated_by"): raise PermissionError("protected environment approval provenance is incomplete")
 if not m.get("datasets") or any(row.get("approved_by")!=approval_gate or row.get("initiated_by")!=m.get("initiated_by") for row in m["datasets"]): raise PermissionError("dataset approval metadata does not match the protected environment gate")
 return {"verified":True,"manifest_sha256":m["_source_manifest_sha256"],"ticket_sha256":sha_file(ticket),"dataset_count":len(m["datasets"]),"target_model_id":payload["target_model_id"]}
def build_character_vocabulary(train_text):
 vocab=sorted(set(train_text))
 return vocab,{ch:i+1 for i,ch in enumerate(vocab)}
def encode_characters(text,token_ids):
 # ID 0 is reserved for characters never observed in the training split.
 return [token_ids.get(ch,0) for ch in text]
def select_records_within_budget(records, max_characters):
 """Select whole, source-grouped records deterministically within a character-token budget.

 The trainer uses a character vocabulary, so one Unicode code point is one model token.
 Records are never truncated or moved between train/holdout splits.
 """
 if not isinstance(max_characters, int) or max_characters < 0:
  raise ValueError("character budget must be a non-negative integer")
 selected=[]; used=0
 ordered=sorted(records,key=lambda row:(str(row.get("task_id","")),str(row.get("source_sha256",""))))
 for row in ordered:
  body=row.get("text")
  if not isinstance(body,str) or not body:
   continue
  cost=len(body)+(2 if selected else 0)  # account for the paragraph separator used by the trainer
  if used+cost<=max_characters:
   selected.append(row); used+=cost
 return selected,used
def train(manifest,sig,pub,artifacts,epochs=3):
 import torch
 from torch import nn
 verify(manifest,sig,pub)
 sys.path.insert(0,str(ROOT/"stages"/"05_model_foundry")); import guardrails
 m=guardrails.verify_signed_manifest(manifest,sig,pub,verify_dataset_hashes=True)
 tr_all=list(guardrails.iter_authorized_records(m,categories={"study_guides"},splits={"train"})); ho_all=list(guardrails.iter_authorized_records(m,categories={"study_guides"},splits={"holdout"}))
 ticket=json.loads(manifest.with_name("run-ticket.json").read_text())
 budget=ticket.get("max_token_budget")
 if not isinstance(budget,int) or budget<=0: raise PermissionError("signed run-ticket character-token budget is invalid")
 # Reserve 20% for the independent holdout. Sampling is deterministic and keeps
 # whole records in their original source-group split; no record is truncated.
 tr,train_chars=select_records_within_budget(tr_all,int(budget*0.8))
 ho,holdout_chars=select_records_within_budget(ho_all,budget-int(budget*0.8))
 if len(tr)<5 or len(ho)<2: raise ValueError(f"insufficient budgeted split train={len(tr)} holdout={len(ho)}; budget={budget}, train_chars={train_chars}, holdout_chars={holdout_chars}")
 a="\n\n".join(r["text"] for r in tr); b="\n\n".join(r["text"] for r in ho); vocab,ids=build_character_vocabulary(a)
 if len(vocab)<8 or len(vocab)>500: raise ValueError(f"vocabulary size out of bounds: {len(vocab)}")
 vocab_size=len(vocab)+1  # Reserve ID 0 for holdout-only / unseen characters.
 xtr=torch.tensor(encode_characters(a,ids),dtype=torch.long); xho=torch.tensor(encode_characters(b,ids),dtype=torch.long); seq=96
 if len(xtr)+len(xho)>budget: raise PermissionError("deterministic record selection exceeded signed run-ticket token budget")
 if len(xtr)<=seq+1 or len(xho)<=seq+1: raise ValueError("insufficient characters in train or holdout split")
 torch.manual_seed(20261129); torch.set_num_threads(2); torch.use_deterministic_algorithms(True)
 class Net(nn.Module):
  def __init__(self):
   super().__init__(); self.emb=nn.Embedding(vocab_size,48); self.rnn=nn.GRU(48,64,batch_first=True); self.out=nn.Linear(64,vocab_size)
  def forward(self,x): return self.out(self.rnn(self.emb(x))[0])
 model=Net(); opt=torch.optim.AdamW(model.parameters(),lr=.003); lossfn=nn.CrossEntropyLoss()
 def evaluate():
  model.eval(); vals=[]
  with torch.no_grad():
   for i in range(0,len(xho)-seq-1,seq):
    xx=xho[i:i+seq].unsqueeze(0); yy=xho[i+1:i+seq+1].unsqueeze(0); vals.append(float(lossfn(model(xx).reshape(-1,vocab_size),yy.reshape(-1))))
  model.train(); return sum(vals)/len(vals)
 before=evaluate(); steps=0; max_steps=2000
 for _ in range(max(1,min(int(epochs),5))):
  for i in range(0,len(xtr)-seq-1,seq):
   if steps>=max_steps: break
   xx=xtr[i:i+seq].unsqueeze(0); yy=xtr[i+1:i+seq+1].unsqueeze(0)
   opt.zero_grad(set_to_none=True); loss=lossfn(model(xx).reshape(-1,vocab_size),yy.reshape(-1)); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step(); steps+=1
  if steps>=max_steps: break
 after=evaluate(); artifacts.mkdir(parents=True,exist_ok=True); ck=artifacts/"buddy-dreamco-repository-baseline.pt"
 torch.save({"schema":"dreamco.buddy_repo_lm_checkpoint.v1","model_state_dict":model.state_dict(),"vocabulary":vocab,"unknown_token_id":0,"source_commit":m["source_commit"],"manifest_sha256":m["_source_manifest_sha256"],"training_records":len(tr),"holdout_records":len(ho),"available_training_records":len(tr_all),"available_holdout_records":len(ho_all),"training_character_tokens":len(xtr),"holdout_character_tokens":len(xho),"signed_character_token_budget":budget,"max_optimizer_steps":max_steps,"holdout_unknown_character_count":sum(ch not in ids for ch in b),"optimizer_steps":steps},ck)
 metrics={"schema":"dreamco.buddy_repo_benchmark.v1","model":"BuddyRepoLM-char-GRU-64","source_commit":m["source_commit"],"manifest_sha256":m["_source_manifest_sha256"],"train_records":len(tr),"holdout_records":len(ho),"optimizer_steps":steps,"holdout_cross_entropy_before":before,"holdout_cross_entropy_after":after,"improved":after<before,"promotion_eligible":after<before,"checkpoint":ck.name,"checkpoint_sha256":sha_file(ck),"scope":"held-out next-character prediction on DreamCo repository text; not general capability certification"}
 (artifacts/"benchmark.json").write_text(json.dumps(metrics,indent=2)+"\n")
 return metrics
def main():
 p=argparse.ArgumentParser(); s=p.add_subparsers(dest="cmd",required=True)
 q=s.add_parser("ingest"); q.add_argument("--repo",type=Path,default=ROOT); q.add_argument("--db",type=Path,required=True); q.add_argument("--commit",required=True)
 q=s.add_parser("search"); q.add_argument("--db",type=Path,required=True); q.add_argument("--query",required=True); q.add_argument("--limit",type=int,default=8)
 q=s.add_parser("dataset"); q.add_argument("--db",type=Path,required=True); q.add_argument("--out",type=Path,required=True); q.add_argument("--commit",required=True)
 q=s.add_parser("authorize"); q.add_argument("--dataset",type=Path,required=True); q.add_argument("--manifest",type=Path,required=True); q.add_argument("--signature",type=Path,required=True); q.add_argument("--private-key",type=Path,required=True); q.add_argument("--public-key",type=Path,required=True); q.add_argument("--commit",required=True); q.add_argument("--run-id",required=True); q.add_argument("--initiated-by",required=True)
 q=s.add_parser("verify"); q.add_argument("--manifest",type=Path,required=True); q.add_argument("--signature",type=Path,required=True); q.add_argument("--public-key",type=Path,required=True)
 q=s.add_parser("train"); q.add_argument("--manifest",type=Path,required=True); q.add_argument("--signature",type=Path,required=True); q.add_argument("--public-key",type=Path,required=True); q.add_argument("--artifacts",type=Path,required=True); q.add_argument("--epochs",type=int,default=3)
 a=p.parse_args()
 if a.cmd=="ingest": r=ingest(a.repo,a.db,a.commit)
 elif a.cmd=="search": r=search(a.db,a.query,a.limit)
 elif a.cmd=="dataset": r=dataset(a.db,a.out,a.commit)
 elif a.cmd=="authorize": r=authorize(a.dataset,a.manifest,a.signature,a.private_key,a.public_key,a.commit,a.run_id,a.initiated_by)
 elif a.cmd=="verify": r=verify(a.manifest,a.signature,a.public_key)
 else: r=train(a.manifest,a.signature,a.public_key,a.artifacts,a.epochs)
 print(json.dumps(r,indent=2,ensure_ascii=False))
if __name__=="__main__": main()
