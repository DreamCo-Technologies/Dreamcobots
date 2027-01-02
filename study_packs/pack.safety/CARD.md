# pack.safety

Capability pack for Buddy study / future student training.

- capabilities: safety, refusals, permission-gates
- sources: huggingface-capability-packs.json, hf-capability-download-map.json
- train_allowed: false
- min_native_pass_rate: 0.9
- teacher: xai/grok-best-available
- automatic weight download: no
- git-lfs: not used
- hf_model_pipeline: text-classification
- hf_dataset_task: text-classification
- seed models: 1 / seed datasets: 1
- Day-1 pin status: unpinned

## License / revision pins

Every entry in `sources.json` starts with `revision: null`, `license: "TBD"`,
`pin_status: "unpinned"`. Pin exact Hugging Face `repo_id` + `revision` (commit sha)
and a verified license in sources.json before any eval or train job.

## Layout

- `sources.json` — HF ids + revisions + licenses
- `evals.json` — tasks and pass floors
- recipes/sft.yaml (planned — not in the repository yet) — stub, not run in default CI
- recipes/dpo.yaml (planned — not in the repository yet) — stub, only after SFT eval
- `evidence/` — before/after scores
