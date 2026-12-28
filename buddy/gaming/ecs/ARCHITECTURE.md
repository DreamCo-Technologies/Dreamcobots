# GameTitan ECS architecture investigation

**Decision status:** recommended architecture; adoption requires workload benchmarks. This document does not claim a production ECS runtime has been implemented.

## ECS responsibilities

- **Entity:** stable, world-scoped identity only.
- **Component:** plain data with a narrow responsibility (Position, Velocity, Health, Team, NavigationTarget, RenderHandle, NetworkOwner, SpatialMembership).
- **System:** deterministic transformation over entities matching a component query.

Avoid deep inheritance trees and behavior-bearing entity objects. Keep rendering, physics, networking, persistence, and model inference behind explicit adapters.

## Storage patterns evaluated

| Pattern | Strengths | Costs / risks | GameTitan fit |
|---|---|---|---|
| Archetype / table ECS | Dense component columns, cache locality, predictable iteration, good for many similar actors | Component changes migrate rows; tag proliferation creates archetype explosion | Best candidate for large NPC, projectile, crowd, and simulation populations |
| Sparse-set ECS | Cheap component add/remove, simple composition, useful for dynamic optional state | Multi-component queries touch several sparse arrays; iteration locality varies | Good for editor tools, transient effects, irregular gameplay state, low-count entities |
| Hybrid ECS | Archetype storage for hot stable data plus sparse-set/event sidecars for rare or volatile state | More implementation complexity and two query paths | Adopt only if profiling proves both workload shapes matter |
| Object-oriented scene graph | Familiar authoring, easy engine/editor integration | Pointer-heavy iteration and inheritance coupling at high entity counts | Keep at authoring/presentation boundaries, not as simulation data core |

## Recommended GameTitan shape

1. Start with an engine-neutral simulation contract and small component vocabulary. Keep Unity, Unreal, Godot, Bevy, and browser adapters independent.
2. Benchmark archetype storage first for hot loops: movement, steering, perception candidate generation, cooldowns, health, and simple combat state.
3. Keep high-churn or infrequent metadata in sparse-set components or external stores; do not turn every boolean into an archetype tag.
4. Defer structural changes (spawn/despawn/component add/remove) through per-system command buffers, applied at deterministic stage boundaries.
5. Run a fixed timestep. Sort externally visible commands and replay inputs by stable IDs; seed procedural randomness per world/tick/system.
6. Declare read/write component access per system. Build a dependency graph and parallelize only systems with disjoint writes and explicit ordering constraints.
7. Keep the quadtree as a separate broad-phase spatial service. ECS systems update/query it through a synchronization stage; it does not replace collision detection or engine physics.
8. Keep authoritative gameplay state server-side for multiplayer. Replicate versioned state deltas, not arbitrary local component memory. Add rollback only after deterministic replay tests pass.
9. Keep model inference asynchronous and budgeted. Systems consume versioned intent/results; never block a fixed simulation tick on remote inference.
10. Persist stable entity IDs and versioned component schemas. Runtime entity handles are ephemeral; rebuild spatial indexes after load.

## Suggested stage schedule

`InputCapture -> ApplyCommands -> AIIntentApply -> Navigation/Movement -> SpatialIndexSync -> BroadPhase -> Physics/Combat -> GameplayRules -> Replication -> Snapshot/Telemetry`

This is a starting dependency graph, not a universal order. Target-engine physics and animation phases take precedence in adapters.

## Benchmark gate before adoption

Compare the existing harness/engine adapter, a sparse-set prototype, and an archetype prototype using identical deterministic scenarios. Record p50/p95/p99 tick time, worst-frame time, allocations, resident memory, cache misses where available, query throughput, structural-change cost, replay determinism, and network replication bytes. Include 1k, 10k, and 100k entity tiers where feasible. Require correctness and replay parity before performance comparisons; do not select storage from synthetic throughput alone.

## References

- Bevy ECS: https://bevy.org/learn/quick-start/getting-started/ecs/
- Unity ECS / DOTS: https://unity.com/ecs and https://unity.com/dots
- Unity ECS workflow: https://docs.unity.cn/Packages/com.unity.entities%401.0/manual/ecs-workflow-intro.html
- Flecs: https://www.flecs.dev/flecs/
- Game Programming Patterns: https://gameprogrammingpatterns.com/component.html

## Adoption recommendation

Use a hybrid boundary, but do not build a new general-purpose ECS framework immediately. First add an engine-neutral component/query contract and benchmark one representative GameTitan simulation. If hot-loop populations dominate, use archetype tables for those components; preserve sparse-set sidecars for volatile state. Keep engine-native ECS implementations where they provide better tooling and integration.
