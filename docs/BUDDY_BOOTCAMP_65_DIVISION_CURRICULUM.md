# Buddy Bootcamp: 55 canonical domains and 65 MasterBot learning lanes

This curriculum serves 55 canonical DreamCo domain divisions and 65 canonical MasterBot lanes. These are distinct registries: the 55-domain crosswalk owns division curriculum routing, while the 65 MasterBot lanes are specialist learning/model lanes. Every MasterBot receives a shared foundation across all 37 Hugging Face task families, then receives specialist packs only through reviewed ownership mappings.

## Coverage

- 55 canonical domain-division curriculum routes and 65 MasterBot learning lanes.
- 65 specialist model artifact namespaces; these are not a claim that there are 65 canonical domain divisions.
- All 37 task families from the repository's refreshable Hugging Face task taxonomy.
- All 10 capability packs from the HF capability download map.
- 12 dataset discovery dimensions and 9 model discovery dimensions.
- 13 shared engineering modules covering ML foundations, data governance, instruction, reasoning, retrieval, agents/tools, multimodal, multilingual, safety/privacy, authorized reverse engineering, SFT/LoRA/distillation, evaluation, and MLOps/runtime.

## Buddy as teacher coordinator

Buddy is specified as the teacher coordinator: it plans curricula, selects only approved teacher routes, evaluates teacher quality, coordinates student training, and tracks evidence. This does not claim Buddy is already a trained teacher model. The best teacher candidate must be established through pinned revisions, license review, quality benchmarks, safety/privacy checks, latency/cost evaluation and independent selection.

Teacher-generated examples are untrusted. Training them requires documented output-use rights, provenance, quality filtering, deduplication, privacy screening and explicit approval. Paid provider calls require per-request approval.

## Division-specific students

Each division receives its own model name/version and weights, checkpoint, tokenizer, database, dataset, benchmark and runtime paths. Shared foundation modules and base-model weights may be reused when licensed and pinned; trained division artifacts remain isolated.

## Evidence boundary

The generated artifact is a curriculum and discovery plan, not proof of training. The 55-domain/65-MasterBot identity crosswalk is owner-approved: 45 primary links, 10 collaborator links, 20 shared-platform MasterBots, and zero unresolved mappings. The 10 collaborator-linked domains remain separate training targets; the 20 shared-platform MasterBots remain distinct. Mapping approval does not authorize training, privileged routing, mastery, or production promotion. This curriculum does not download Hugging Face datasets/models, authorize licensing, run GPU jobs, certify models or deploy endpoints. Each target remains `SPECIFIED_NOT_TRAINED` until its own authorized training runner produces immutable weights/checkpoints/tokenizer hashes and independent benchmark evidence passes.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_buddy_division_masterbot_learning_paths.py](tools/validate_buddy_division_masterbot_learning_paths.py)
- [tools/build_buddy_bootcamp_curriculum.py](tools/build_buddy_bootcamp_curriculum.py)
- [tools/audit_bootcamp_division_masterbot_coverage.py](tools/audit_bootcamp_division_masterbot_coverage.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
