# Model Forge: GRPO and inference acceleration

## Scope

This document records the configuration contract for the Coding Agent Specialist and CUDA inference profile. It does not claim that Distilabel is integrated, that TRL GRPO is connected to the Foundry runner, that a GPU worker is available, or that any model has improved.

## GRPO design decisions

1. Establish an SFT checkpoint and an untouched holdout baseline first. GRPO is optional and should only be enabled when the reward functions are reliable and a signed run ticket authorizes the exact checkpoint, data manifest, code revision, and compute ceiling.
2. Use verifiable task rewards. For coding, the primary reward comes from tests executed in a network-disabled sandbox. Hidden tests, static security checks, and patch-scope checks can be secondary reward components. An LLM judge must not be the sole or primary correctness oracle.
3. Keep group size, effective batch size, completion length, and memory limits consistent. TRL requires the effective batch size to be evenly divisible by num_generations.
4. Start with the documented beta=0.0 baseline. Compare a small non-zero KL coefficient such as 0.001 only as an ablation. Do not hard-code beta=0.5-1.0 as a universal setting.
5. Evaluate length-bias-aware loss variants. TRL documents dr_grpo as using a global normalization constant and dapo as normalizing by active tokens across the global accumulated batch. Record the chosen loss and completion cap in every run.
6. When multiple reward functions are used, record their exact order and weights. Compare aggregation modes; do not tune weights against private holdout results. Keep all reward inputs on the training split; never query or expose private customer holdout labels to the reward function.
7. Monitor reward mean/std, zero-variance prompt groups, clipping ratios, KL when enabled, entropy, completion length, test-pass rate, and training/inference log-probability mismatch.
8. Keep checkpoint promotion manual. A higher training reward is not sufficient evidence of better coding ability. The effective training batch must be divisible by num_generations; for the starter config, 1 device batch × 4 accumulation steps = 4 rollouts per prompt group. Compare dr_grpo, dapo, and sapo, and compare token- versus sequence-level importance sampling before selecting a production recipe.

## TRL DistillationTrainer versus GRPO

Use TRL DistillationTrainer for dense teacher feedback on student-generated completions; use GRPO when the task has a trustworthy reward signal and policy optimization is justified. They are complementary stages, not interchangeable trainers. The repository's native on-policy distillation module remains a mutually exclusive research alternative; do not run it as a second consecutive distillation stage. The current TRL main documentation says DistillationTrainer requires installation from source, so pin an exact TRL source commit and run compatibility tests before enabling it in a production runner.

DistillationConfig beta is the generalized Jensen–Shannon divergence interpolation: 0.0 is forward KL, 0.5 is standard JSD, and 1.0 is reverse KL. It is not the GRPO beta parameter. GRPO beta is the coefficient on a reference-policy KL penalty and is 0.0 by default in current TRL docs. Keep their config keys and tuning sweeps separate.

DistillationTrainer expects a prompt-only dataset and matching student/teacher vocabularies. Its environment get_reward callback is logged for monitoring but is not used in the distillation loss; do not mistake it for GRPO reward optimization. For coding, use DistillationTrainer to provide dense teacher feedback and GRPO's verified execution reward functions for optional policy optimization.

## vLLM for GRPO generation

TRL supports vLLM generation for GRPO. Its current integration documentation describes colocate and server modes. Server mode uses a separate inference process/GPU pool; avoid placing the vLLM server on the same CUDA devices as the trainer when following the documented separate-server topology. TRL also enables sequence-level masked importance-sampling correction by default to address sampling/training mismatch. Preserve and log this correction unless a controlled experiment justifies changing it.

The documented TRL/vLLM compatibility range is vLLM 0.23.0 through 0.34.x. Pin exact compatible versions in a lockfile before execution; a broad compatibility range is not a reproducible environment.

## Serving acceleration experiments

- Prefix caching is valuable when repeated system prompts, tool schemas, or shared context prefixes occur. Measure hit rate; it does not accelerate unique prompts.
- Chunked prefill balances long prompt prefill with active decode work. Sweep max_num_batched_tokens: smaller values can improve inter-token latency; larger values can improve time-to-first-token and throughput depending on workload.
- Continuous batching and KV-cache capacity should be measured under realistic concurrency. Watch KV-cache preemptions and recomputation.
- Speculative decoding is opt-in. Use it only when a compatible draft model yields a measured acceptance rate and end-to-end speedup without output-quality regressions.
- Quantization is a quality/memory/throughput trade-off, not an unconditional optimization. Benchmark FP8/INT8/INT4 candidates against the exact baseline.
- Tensor parallelism is not automatically faster for small models. Use it when model fit or throughput justifies synchronization overhead.
- Keep CUDA/vLLM settings separate from Apple MPS and CPU inference paths.

## Apple Silicon local inference

Use a separate MLX-LM profile for Apple Silicon unified-memory machines; do not apply the NVIDIA CUDA/vLLM profile to this hardware. Benchmark quantization levels and group sizes against the same model revision, reuse prompt/KV cache for repeated multi-turn contexts where supported, and record memory headroom, thermal throttling, TTFT, inter-token latency, and tokens/sec. Keep llama.cpp with a Metal-enabled build as an alternate GGUF serving path; its server documents continuous batching and speculative decoding, but those features still require local measurement. This profile is inference-only and does not authorize local training or fine-tuning.

## Required benchmark report

Record model and tokenizer revisions, adapter/checkpoint hashes, vLLM and TRL versions, CUDA/driver versions, GPU model/count, server/trainer device placement, workload and prompt hashes, warmup and measured runs, TTFT, inter-token latency, tokens/sec, requests/sec, p50/p95 latency, peak VRAM, KV-cache preemptions, cost per 1,000 tokens, and task-quality/safety parity.

No inference speedup, model improvement, or production readiness claim is valid without a comparable baseline and retained raw measurements.

## Official references

- TRL GRPO Trainer: https://huggingface.co/docs/trl/grpo_trainer
- TRL vLLM integration: https://huggingface.co/docs/trl/vllm_integration
- vLLM optimization and tuning: https://docs.vllm.ai/en/stable/configuration/optimization/
- Distilabel Magpie task: https://distilabel.argilla.io/latest/components-gallery/tasks/
- Apple MLX / Apple Silicon performance and quantization: https://developer.apple.com/videos/play/wwdc2025/315/
- Apple MLX-LM KV cache and quantization: https://developer.apple.com/videos/play/wwdc2025/298/
- llama.cpp server features and Metal build: https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md and https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md
