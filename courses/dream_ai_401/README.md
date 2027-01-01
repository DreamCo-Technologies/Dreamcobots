# DREAM-AI-401 — Frontier Teacher-to-Student Distillation & Evaluation Engineering

**Course ID:** `dream-ai-401`  
**Requested learning-division labels:** `19_dream_artificial_intelligence` and `12_dream_bootcamp`  
**Runtime mapping:** Pending reconciliation with the current canonical MasterBot registry; these labels are not assumed to be MasterBot IDs.  
**Current status:** Draft; rights, subject-matter, privacy, safety, and independent assessment review remain required.

## Learning path

1. **M1 — Teacher example design and rights gate:** create original synthetic examples, record trace-level provenance, and quarantine anything without reviewable commercial training permission.
2. **M2 — Rejection sampling and preference pairs:** run deterministic verifiers; form chosen/rejected pairs only from rights-cleared examples sharing the same normalized prompt.
3. **M3 — Logit distillation:** compute temperature-scaled KL divergence plus hard-target cross entropy, with PyTorch (`compute_distillation_loss`) or NumPy (`compute_distillation_loss_numpy`, which also returns the gradient; the tests check it against finite differences and against PyTorch when PyTorch is installed). The lab `tools/starter_model/distill_lab.py` uses it to distill the starter model into a smaller student.
4. **M4 — Holdout and teach-back:** require evaluator-only authorization, a minimum holdout size, exact prompt disjointness, and a pinned baseline. The helper reports a course exam result; it never awards DreamCo mastery or promotes weights.

## Run the lab

The lab trains two students of the same smaller shape for the same steps on the same batches: one learns from the next token alone, the other from the starter model through the M3 loss. It scores the teacher and both students on the starter's held-out text (M4) and writes `artifacts/distill_lab/report.json`. It never awards mastery or promotes weights.

```bash
python tools/starter_model/distill_lab.py --confirm-authorized-training
```

It refuses to train until the owner's approval is recorded in `data/training/source_registry.json` (checked by `tools/starter_model/rights.py`) and a starter model exists. Once both hold, `.github/workflows/starter-model-daily.yml` runs it every day after the starter model trains.

## Run the tests

The package uses pytest. The PyTorch tests run when PyTorch is installed and are skipped otherwise; `compute_distillation_loss` raises an error rather than substituting a fake loss when PyTorch is absent. The NumPy loss and a small teacher-to-student run are tested without PyTorch.

```bash
python -m pip install pytest torch
python -m pytest -q courses/dream_ai_401/test_course.py
```

## Governance boundary

The package validates the presence and shape of rights-review metadata; it does not authenticate signatures or provide legal advice. A synthetic fixture is not automatically a legally approved training asset. Before a real training job, use DreamCo's Dataset Hub, signed dataset manifest, independent holdout registration, compute approval, and existing training executor. The training worker must never receive the private holdout path.

Robot simulation, hardware-in-the-loop, emergency-stop, GGUF/ONNX, and edge-latency checks are curriculum objectives only until their respective approved adapters and evidence are present. No robot or hardware test is run by this package.

## Rights and routing status

The proprietary license is proposed, not yet established: owner assignment, contributor rights, and commercial-use evidence must be reviewed before publication or training. The requested learning-division labels remain unmapped to the current runtime MasterBot registry; no incorrect numeric routing is inferred. Module-level learner visibility, review status, and training eligibility are preserved by the shared course-track parser and remain blocked until the required reviews are recorded.

The holdout gate also requires a baseline model ID, immutable model SHA-256, evidence reference, baseline pass rate, and proof that the baseline was evaluated against the same holdout dataset hash. This validates receipt consistency; it does not cryptographically authenticate the referenced evaluator or baseline evidence.

## Sandbox execution boundary

The engine does not execute candidate code or create an OS/container sandbox. It calls the supplied `verifier_fn`; production use must supply a repository-approved isolated sandbox adapter with explicit CPU, memory, wall-time, filesystem, and network limits. The included tests use deterministic in-process fixtures only and do not prove sandbox isolation.
