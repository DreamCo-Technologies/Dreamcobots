# CAP-11 model and checkpoint licensing gate

**Policy:** a repository's source-code license is not proof that its pretrained weights, training data, dependencies, or generated outputs are commercially cleared. Every deployed artifact must be pinned to an immutable revision and accompanied by a checkpoint-specific license record. Unknown or conflicting terms fail closed.

This is an initial research snapshot for architecture planning, not legal advice or a blanket clearance. Re-check the exact model card, license file, checkpoint revision, notices, and any separate terms at the time of download and release.

| Candidate | Current source evidence | CAP-11 commercial default |
|---|---|---|
| Resemble AI Chatterbox | Official code repository and model card state MIT. | Candidate for a controlled evaluation; still verify the exact downloaded checkpoint, third-party components, and training-data/output terms before release. |
| Fish Speech 1.5 | Official model card identifies CC-BY-NC-SA-4.0; current repository notice describes a separate Fish Audio Community License for associated weights. | **Blocked for commercial generation** until a separate written commercial license is obtained and attached to the checkpoint manifest. |
| InsightFace | Library code is MIT, but the official project states public pretrained models are for non-commercial research; some models require separate commercial licensing. | **Blocked for commercial likeness workflows** unless using independently licensed weights or an approved replacement detector/recognizer. |
| FLUX.1-dev | Official model card identifies the FLUX.1-dev Non-Commercial License. | **Blocked for commercial production** unless DreamCo/customer obtains an applicable commercial license. Do not infer that generated output wording grants the platform a commercial right to run the model. |
| ACE-Step 1.5 | Official GitHub repository currently displays MIT. A separate Hugging Face Space copy has a materially different custom license with anti-hosted-service restrictions and output commercialization conditions. | **Hold until exact checkpoint provenance and applicable weight license are reconciled.** Pin the official repository/revision and weight artifact; never mix license records from mirrors. |
| YuE original release | Official project materials for the original YuE release state Apache-2.0 for the model and weights. | Candidate after exact checkpoint/version verification. Do not substitute YuE2 terms or weights. |
| YuE2 | Current official project says code is Apache-2.0 but YuE2 checkpoint weights are CC-BY-NC-4.0; company commercial use requires a separate commercial license. | **Blocked for commercial company generation** absent a written commercial model-weight license. |
| Wan 2.2 | Official Wan-Video repository states model weights are Apache-2.0. | Candidate after exact checkpoint revision, bundled third-party models, and runtime dependency review. |
| SkyReels-V2 | Uses the Skywork Community License rather than a generic Apache/MIT grant; commercial use is described as permitted subject to that license's terms. | Manual legal review required; no automatic "Apache" or "MIT" classification. |
| LivePortrait | Repository code is MIT but its own license notice warns InsightFace detection models are non-commercial and must be replaced for commercial use. | Code may be evaluated; replace restricted detection weights and independently verify all remaining weights. |
| LatentSync | Repository code license is Apache-2.0; public issue discussions ask for clarification of commercial terms for specific pretrained weights. | **Hold commercial deployment** until the exact checkpoint's license is confirmed in writing or by an authoritative weight license. |

## Required checkpoint manifest

Each installed model must have a machine-readable record containing at least:

- `model_id`, `model_version`, immutable source revision, exact checkpoint filenames and SHA-256 hashes;
- separate source-code, checkpoint-weight, tokenizer, VAE, detector, adapter, dataset, and dependency licenses;
- canonical license text or immutable URL and the date it was reviewed;
- commercial-use, hosted-service, redistribution, fine-tuning, and output-use permissions as separate booleans/conditions;
- restrictions, attribution obligations, required notices, and any written commercial-license evidence reference;
- reviewer identity, review timestamp, SBOM digest, and approval state.

No wildcard such as `MIT` or `Apache-2.0` is accepted as a blanket platform clearance. Each component in a pipeline must pass. A model with an unknown or non-commercial component is unavailable for commercial jobs; a separate personal/non-commercial profile may be enabled only if the relevant terms permit it and the UI clearly labels the restriction.

## Evidence references

- Chatterbox: https://github.com/resemble-ai/chatterbox and https://huggingface.co/ResembleAI/chatterbox
- Fish Speech 1.5: https://huggingface.co/fishaudio/fish-speech-1.5 and https://github.com/fishaudio/fish-speech
- InsightFace: https://github.com/deepinsight/insightface and https://github.com/deepinsight/insightface/blob/master/python-package/docs/model_zoo.md
- FLUX.1-dev: https://huggingface.co/black-forest-labs/FLUX.1-dev
- ACE-Step 1.5: https://github.com/ACE-Music/ACE-Step-1.5 and https://huggingface.co/spaces/ACE-Music/Ace-Step-v1.5
- YuE: https://github.com/multimodal-art-projection/YuE
- Wan 2.2: https://github.com/Wan-Video/Wan2.2
- SkyReels-V2: https://github.com/SkyworkAI/SkyReels-V2/blob/main/LICENSE.txt
- LivePortrait: https://github.com/KlingAIResearch/LivePortrait/blob/main/LICENSE
- LatentSync: https://github.com/bytedance/LatentSync/blob/main/LICENSE and https://github.com/bytedance/LatentSync/issues/369

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/media/model_license_gate.py](buddy/media/model_license_gate.py)
- [server/buddy-model-route-gate.ts](server/buddy-model-route-gate.ts)
- [tools/license_provenance_gate.py](tools/license_provenance_gate.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-model-route-gate.test.ts](tests/buddy-model-route-gate.test.ts)
- [tests/test_license_provenance_gate.py](tests/test_license_provenance_gate.py)
- [tests/test_media_model_license_gate.py](tests/test_media_model_license_gate.py)
