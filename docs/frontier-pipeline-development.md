# DreamCo Frontier Pipeline (development)

This branch adds deterministic curriculum generation, JSON Schema contracts, a 14-repository discovery registry, a fail-closed repository contract scanner, tests, and an optional experimental PyTorch model trainer.

## Quick validation

```bash
python -m pip install jsonschema pytest
python scripts/build_universal_curriculum.py
python tools/scan_frontier_readiness.py
pytest -q
```

A scanner PASS means only that the local curriculum and repository contracts pass. It does **not** certify model quality, specialist repository health, security, or production readiness.

## Experimental model training (optional; resource intensive)

```bash
python -m pip install torch safetensors
python scripts/train_and_export_45m.py --epochs 1
```

This initializes and trains a real 45M-class byte-level decoder and writes a valid Safetensors checkpoint plus SHA-256 manifest. The generated curriculum is synthetic and is not sufficient evidence of useful general-purpose intelligence. This trainer does not produce an INT8/INT4 quantized model and does not grant production certification.

## Specialist repository status

The registry contains 14 organization repositories discovered through GitHub. Their capability manifests were not found at `.dreamco/capability.json` during the initial check, so each is marked `manifest_missing`. No repository is marked production-verified without a manifest, passing tests, and independent evidence.

## Next gates

1. Add a truthful capability manifest and CI contract to each specialist repository.
2. Replace synthetic task templates with rights-reviewed, high-quality domain data.
3. Add independent task benchmarks, leakage checks, and model safety evaluations.
4. Add a separately tested quantization/export pipeline and target-hardware inference tests.
5. Promote maturity states only from signed, reproducible evidence.
