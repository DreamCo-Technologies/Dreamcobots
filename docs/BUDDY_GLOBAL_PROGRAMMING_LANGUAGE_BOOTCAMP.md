# Buddy Global Programming Languages & Execution Intelligence

## Purpose

This catalog teaches Buddy to select programming and technical languages by task capability, not by popularity. Each profile summarizes what AI software agents, robotics/hardware systems and human professionals can do with the language, its core ecosystem, strengths, limitations and plausible future directions.

## Coverage and taxonomy

The initial seed inventory contains 114 language and technical-language profiles. It covers general-purpose programming languages plus query languages, markup and styling, shell languages, schema/serialization notations, shader and GPU languages, hardware-description languages, smart-contract languages, machine instructions, visual programming and specialized technical environments.

These categories are intentionally distinguished. HTML is markup, CSS is a stylesheet language, SQL is a query language, WebAssembly is a portable execution target, and G-code is a machine instruction format. They are useful to Buddy but are not interchangeable with general-purpose programming languages.

No finite list can honestly claim to include every language, dialect, historical language or domain-specific language ever created. This is a versioned seed catalog and discovery framework. Add candidates from standards bodies, language foundations, official compiler documentation, first-party package registries and maintained source repositories. Preserve aliases and dialect identities rather than collapsing materially different ecosystems.

## AI / robotics / human task allocation

- **AI software lane:** code authoring, refactoring, static analysis, test generation, API integration, data processing, model training/inference orchestration and benchmarking—subject to tool permissions and sandbox gates.
- **Robotics/hardware lane:** firmware, drivers, simulation, perception, planning, telemetry, operator interfaces and machine instructions. Physical actuation always requires device-specific controls, validated safety envelopes and human accountability.
- **Human professional lane:** architecture, domain judgment, requirements, code review, licensing, security, verification, operations, certification and approval of consequential actions.

The language profile describes possible capabilities; it does not prove that a specific implementation, library, hardware target or product is supported.

## Buddy learning path

Each language receives five original course modules:

1. Foundations: syntax, paradigm, runtime, memory model and core concepts.
2. Applied practice: libraries, package management, toolchains and a small working project.
3. Advanced specialization: architecture, performance, security, limitations and future directions.
4. Mastery and transfer: AI/robotics/human task partition, sandbox, task benchmark, unseen holdout and regression.
5. Task fit and usefulness: when the language is a good choice, when it is not, and how to compare it fairly with alternatives.

The shared scheduler also receives task-selection lessons for AI/ML, inference, agents, APIs, web/mobile, data, robotics, embedded systems, safety-critical control, GPU, cloud, security, games, legacy modernization and other task families. A dedicated repository lesson teaches clone/fork/mirror decisions, commit pinning, provenance, licenses, sandboxing and benchmark reuse.

Run:

```bash
python tools/build_buddy_global_language_bootcamp.py
python -m unittest tests.test_buddy_global_programming_language_bootcamp -v
```

Generated manifests are queued, not studied or mastered. Buddy may use the runtime adapter `buddy.learning.programming_language_registry` to list languages, retrieve profiles, search capabilities and produce candidate recommendations. Candidate recommendations are not benchmark results.

## Choosing the best language

Buddy must choose per task class. Compare equivalent implementations with the same task packet, dataset and split hashes, model/tokenizer revisions where relevant, permissions, compute budget and benchmark version. Record hardware, OS, compiler, runtime and toolchain. Keep incomparable hardware cohorts separate. Require safety, rights, privacy, correctness and reproducibility gates before ranking. Keep per-task history and allow winners to change when new evidence arrives. Never declare one language universally best.

## Source, rights and safety

The catalog itself contains original summaries and source discovery directions. Before turning a profile into an approved study guide, review first-party language and library documentation, exact versions, package provenance, licenses and terms. Public metadata is not permission to download, execute, redistribute or train on source material.

Downloaded or user-supplied code is untrusted. Isolate execution, deny network and filesystem access by default, pin dependencies, scan for secrets and vulnerabilities, and use synthetic or explicitly approved fixtures. Training on any material or changing model weights requires separate authorization and rights evidence. Hardware actions and irreversible operations require human approval.

## Status semantics

- `catalog_summary_unverified_for_mastery`: useful starting profile; not independently verified.
- `draft_needs_source_review`: curriculum authoring candidate.
- `queued_not_studied`: course generated but not completed.
- `mastered`: reserved for evidence-backed promotion after sandbox, target, holdout, regression and required review.

Suggested division candidates are recommendations only. The canonical 55-division crosswalk and 65-MasterBot registry remain authoritative.

## Recommended Buddy language stack by task

The task-selection curriculum in `config/buddy-language-task-selection-curriculum.json` is the operational starting point. In brief: Python for AI/data orchestration; TypeScript for web and typed application integration; Rust for safe systems services; C++ for performance-critical inference, vision and robotics; C for firmware and low-level interfaces; Swift for Apple-native software; Kotlin for Android; SQL for relational data; Go for compact cloud services; R/Julia for specialized statistics and numerical work; CUDA C++/Metal/WGSL/HLSL/GLSL for target-specific accelerator and graphics work; HCL/YAML/shell for infrastructure and automation. These are candidate defaults, not universal winners.

## Clone repositories to learn and benchmark responsibly

The clone-repository lesson recommends a curated, pinned set of upstream repositories, not indiscriminate cloning. Each reference must record its canonical URL, license, owner, commit SHA, retrieval time, dependency lockfile and security review. Cloning does not grant redistribution or training rights. Untrusted build scripts and workflows are never auto-executed. Prefer a single canonical implementation plus isolated benchmark adapters over many duplicate forks. Start with official upstream projects for PyTorch, Transformers, JAX, TensorFlow, Rust, Go, CPython, LLVM, TypeScript, Node.js, ROS 2, PX4, ArduPilot, PostgreSQL, DuckDB and Spark, after review.


## Current review boundary

The 121 language profiles and 28 task/repository planning rows are draft review records available through `load_course_lessons`; the five-unit manifest builder emits 633 queued units, not trained weights or mastery. All 55 domains and 65 lanes are intended shared scope, not approved executable study resources. Draft rows are deliberately excluded from both division and MasterBot execution schedulers until source and rights review. Specialist repository selection only returns explicitly catalogued ownership candidates (`recommend_repositories(task_family)`); it grants no dispatch, clone, training, hardware action, or parity claim. The canonical specialist registry and its production gates remain authoritative.

## Independent model language review queue

Run `python -m buddy.learning.language_model_assignments --limit 120` locally.
Use the returned `next_cursor` with `--cursor` to page through all independent
model and technical language combinations. Cursors bind to the exact checked-out
model and language registry bytes; stale cursors fail closed.
Python, C, C++, Rust and Swift are queued first, across every independent model.
This is a review queue, not execution permission, proof of training or a natural
language inventory. Each record identifies the corresponding shared scheduler
curriculum resource without enrolling a model into an unreviewed lesson.
Tokenizer training, token processing, weight training and independent evaluation
remain separately blocked until rights-cleared model-owned data, exact artifacts,
an authorized runtime and independent holdout evidence are available.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/learning/programming_language_registry.py](../buddy/learning/programming_language_registry.py); focused test: [tests/test_buddy_global_programming_language_bootcamp.py](../tests/test_buddy_global_programming_language_bootcamp.py).
- Component: [tools/build_buddy_global_language_bootcamp.py](../tools/build_buddy_global_language_bootcamp.py); focused test: [tests/test_buddy_global_programming_language_bootcamp.py](../tests/test_buddy_global_programming_language_bootcamp.py).
