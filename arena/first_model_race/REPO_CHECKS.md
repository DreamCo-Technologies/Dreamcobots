---
title: Language repos, do their own tests pass?
category: language-arena
summary: Each DreamCo language repo's own test suite, run on 2026-12-31, against what its README says.
---

# Language repos: claims vs reality

Each repo was cloned at the commit shown and its own test command was run on Linux
(x86-64) on 2026-12-31.

| Repo | Commit | Says | What happened |
|---|---|---|---|
| dreamco-rust-runtime | `30334e0` | `cargo test --all-targets` passes | **Pass**: 18 of 18 tests |
| dreamco-cpp-inference | `3f136ef` | `ctest` passes | **Pass**: 2 of 2 tests |
| dreamco-c-embedded | `c4aa3b6` | `ctest` passes | **Passes after a fix on this machine**: setup first failed because it needs the `json-c` library, which the README doesn't mention. After installing `libjson-c-dev`, 4 of 4 tests pass. The README should list `json-c` |
| dreamco-language-labs | `36c91c4` | tests pass | **Fails as documented**: plain `pytest` can't import the package. With `PYTHONPATH=src`, 16 of 16 pass. The README or `pyproject.toml` should set this up |
| dreamco-data-science | `5284c37` | tests pass | **Passes with setup**: needs `PYTHONPATH=src` and its optional `fastapi` install. Then 35 of 35 pass |
| dreamco-swift-platform | `a1dc527` | `swift test` passes on macOS | **Not run**: no Swift on this Linux machine. The race's Mac job covers the Swift model |

## What the repos say they don't do yet

All of them say so honestly in their READMEs:
- None of the language repos had a neural model before this race. Rust, C and Swift had an
  n-gram baseline. C++ had tensor functions (ReLU, softmax, matrix multiply) with no training.
- C++ says CUDA and GPU work are turned off.
- Swift says it doesn't run models yet.
