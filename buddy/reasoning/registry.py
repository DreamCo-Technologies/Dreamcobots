from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class StrategySpec:
    strategy_id: str
    name: str
    category: str
    token_tier: str
    risk_level: str
    required_tools: tuple[str, ...]
    directive: str
    implemented: bool = False


_GROUPS = {
    "logical_analytical": [
        "Deductive Reasoning",
        "Inductive Reasoning",
        "Abductive Reasoning",
        "Syllogistic Reasoning",
        "Propositional & First-Order Logic",
        "Contrapositive Reasoning",
        "Proof by Contradiction",
        "Analogical Reasoning",
        "Case-Based Reasoning",
        "First-Principles Decomposition",
    ],
    "causal_temporal": [
        "Causal Chain Tracing",
        "Counterfactual Reasoning",
        "Root-Cause Isolation (5 Whys)",
        "Temporal Sequencing",
        "Dependency Graph Resolution",
        "Confounding Variable Detection",
        "Intervention Modeling",
        "Historical Trend Extrapolation",
        "Graceful Degradation Planning",
        "Pre-Mortem Analysis",
    ],
    "quantitative_probabilistic": [
        "Bayesian Updating",
        "Probabilistic Risk Assessment",
        "Constraint Satisfaction",
        "Linear & Integer Optimization",
        "Game-Theoretic Reasoning",
        "Order-of-Magnitude Estimation",
        "Dimensional & Unit Analysis",
        "Statistical Hypothesis Testing",
        "Combinatorial & Graph Search",
        "Sensitivity Analysis",
    ],
    "creative_breakthrough": [
        "Lateral Thinking",
        "Divergent Expansion",
        "Working Backwards",
        "SCAMPER Transformation",
        "Morphological Analysis",
        "Cross-Domain Synthesis",
        "Constraint Inversion",
        "Bisociative Thinking",
        "Zero-Base Redesign",
        "Heuristic Leap & Verification",
    ],
    "strategic_execution": [
        "HTN Decomposition",
        "Means-Ends Analysis",
        "Critical Path Method",
        "Dynamic Replanning (OODA)",
        "Blocked-Task Bypass & Resume",
        "Triage & Priority Scoring",
        "Resource & Quota Budgeting",
        "Rollback & Checkpoint Planning",
        "Pareto Leverage Filtering",
        "Horizon Scanning",
    ],
    "multi_agent": [
        "Competitive Agent Racing",
        "Adversarial Red-Teaming",
        "Debate & Consensus Synthesis",
        "Swarm Divide-and-Conquer",
        "Specialist Delegation & Routing",
        "Peer Cross-Verification",
        "Theory of Mind Modeling",
        "Negotiation & Conflict Resolution",
        "Ensemble Self-Consistency",
        "Hierarchical Escalation",
    ],
    "metacognitive": [
        "Completeness Checking",
        "Epistemic Uncertainty Estimation",
        "Assumption Surfacing",
        "Contradiction Detection",
        "Self-Critique & Refinement",
        "Loop & Stagnation Detection",
        "Knowledge Boundary Recognition",
        "Post-Execution Reflection",
        "Adaptive Abstraction Shifting",
        "Curriculum & Mastery Pacing",
    ],
    "spatial_multimodal": [
        "2D/3D Spatial Topology",
        "Visual-Structural Parsing",
        "Physical-vs-Digital Discrimination",
        "Kinematics & Motion Planning",
        "Sensor Fusion & Grounding",
        "Affordance Reasoning",
        "Temporal Media Event Tracking",
        "Occlusion & Partial-View Inference",
        "Gesture & Cue Interpretation",
        "Safety Envelope Enforcement",
    ],
    "scientific_empirical": [
        "Hypothesis Formulation",
        "Controlled Experiment Design",
        "Source Provenance Weighting",
        "Evidence Triangulation",
        "Repo & Literature Gap Analysis",
        "Data Contamination Detection",
        "Replication & Determinism Check",
        "Anomaly & Outlier Investigation",
        "Taxonomic Classification",
        "Clean-Room Abstraction",
    ],
    "security_governance": [
        "Threat Modeling (STRIDE)",
        "Least-Privilege Scoping",
        "Prompt-Injection Isolation",
        "IP & License Compliance",
        "Privacy & PII Redaction",
        "Blast-Radius Containment",
        "Execution Receipt Auditing",
        "Regulatory & Policy Compliance",
        "Human-in-the-Loop Gatekeeping",
        "Fail-Closed Default Reasoning",
    ],
}
_HIGH = {
    "RS-010",
    "RS-017",
    "RS-020",
    "RS-024",
    "RS-025",
    "RS-032",
    "RS-035",
    "RS-036",
    "RS-038",
    "RS-039",
    "RS-051",
    "RS-053",
    "RS-054",
    "RS-059",
    "RS-074",
}
_GATES = {
    "RS-015",
    "RS-022",
    "RS-023",
    "RS-027",
    "RS-047",
    "RS-048",
    "RS-052",
    "RS-056",
    "RS-060",
    "RS-061",
    "RS-064",
    "RS-066",
    "RS-073",
    "RS-074",
    "RS-080",
    "RS-086",
    "RS-087",
    "RS-090",
    "RS-091",
    "RS-092",
    "RS-093",
    "RS-094",
    "RS-095",
    "RS-096",
    "RS-097",
    "RS-098",
    "RS-099",
    "RS-100",
}
_TOOLS = {
    "multi_agent": ("agent_runtime",),
    "spatial_multimodal": ("vision_or_sensor_adapter",),
    "scientific_empirical": ("evidence_store",),
    "security_governance": ("policy_engine",),
    "causal_temporal": ("event_store",),
    "quantitative_probabilistic": ("solver_or_metrics",),
}
# Strategies with an exact offline solver in local_executor.py. Nothing else is implemented.
LOCALLY_IMPLEMENTED = frozenset(
    f"RS-{number:03d}"
    for number in (
        5,
        14,
        15,
        21,
        22,
        23,
        24,
        27,
        29,
        43,
        46,
        47,
        49,
        61,
        64,
        66,
        80,
        86,
        87,
        88,
        92,
    )
)
_STRATEGIES: list[StrategySpec] = []
for _category, _names in _GROUPS.items():
    for _name in _names:
        _idx = len(_STRATEGIES) + 1
        _sid = f"RS-{_idx:03d}"
        _tier = (
            "high"
            if _sid in _HIGH
            else (
                "medium"
                if _category
                in {
                    "causal_temporal",
                    "quantitative_probabilistic",
                    "creative_breakthrough",
                    "multi_agent",
                    "scientific_empirical",
                }
                else "low"
            )
        )
        _risk = (
            "critical"
            if _sid
            in {
                "RS-080",
                "RS-091",
                "RS-092",
                "RS-093",
                "RS-094",
                "RS-095",
                "RS-096",
                "RS-097",
                "RS-098",
                "RS-099",
                "RS-100",
            }
            else ("high" if _sid in _GATES else "normal")
        )
        _directive = f"Apply {_name.lower()} to the supplied objective and evidence. State assumptions, cite inputs, and distinguish verified results from hypotheses."
        _STRATEGIES.append(
            StrategySpec(
                _sid,
                _name,
                _category,
                _tier,
                _risk,
                _TOOLS.get(_category, ()),
                _directive,
                _sid in LOCALLY_IMPLEMENTED,
            )
        )

REASONING_STRATEGIES = {s.strategy_id: s for s in _STRATEGIES}
PIPELINE_PRESETS = {
    "bug_fix": ["RS-003", "RS-011", "RS-013", "RS-048", "RS-061", "RS-097", "RS-100"],
    "architecture_design": [
        "RS-010",
        "RS-032",
        "RS-053",
        "RS-020",
        "RS-091",
        "RS-061",
        "RS-100",
    ],
    "security_audit": [
        "RS-093",
        "RS-091",
        "RS-092",
        "RS-094",
        "RS-095",
        "RS-096",
        "RS-100",
    ],
    "model_training_eval": [
        "RS-081",
        "RS-086",
        "RS-082",
        "RS-028",
        "RS-087",
        "RS-068",
        "RS-100",
    ],
    "autonomous_execution": [
        "RS-041",
        "RS-015",
        "RS-047",
        "RS-048",
        "RS-044",
        "RS-097",
        "RS-100",
    ],
    "multi_language_race": [
        "RS-055",
        "RS-051",
        "RS-052",
        "RS-056",
        "RS-024",
        "RS-097",
        "RS-100",
    ],
    "research_synthesis": [
        "RS-067",
        "RS-083",
        "RS-084",
        "RS-090",
        "RS-064",
        "RS-062",
        "RS-100",
    ],
    "robotics_ui_control": [
        "RS-073",
        "RS-071",
        "RS-076",
        "RS-074",
        "RS-080",
        "RS-099",
        "RS-100",
    ],
    "general": ["RS-010", "RS-041", "RS-063", "RS-061", "RS-097", "RS-100"],
}


def get_strategy(strategy_id: str) -> StrategySpec:
    key = strategy_id.strip().upper()
    try:
        return REASONING_STRATEGIES[key]
    except KeyError as exc:
        raise KeyError(f"Unknown reasoning strategy: {strategy_id}") from exc


def list_strategies_by_category(category: str | None = None) -> list[StrategySpec]:
    return [
        s
        for s in _STRATEGIES
        if category is None or s.category == category.strip().lower()
    ]


def export_registry_json(output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "schema_version": "1.0.0",
        "total_strategies": len(_STRATEGIES),
        "pipeline_presets": PIPELINE_PRESETS,
        "strategies": [
            {**asdict(s), "required_tools": list(s.required_tools)} for s in _STRATEGIES
        ],
    }
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


assert len(_STRATEGIES) == 100
