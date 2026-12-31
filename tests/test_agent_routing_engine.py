from framework.agent_routing_engine import (
    AgentProfile,
    AgentRouter,
    CapabilityEvidence,
    TaskStep,
)


def ev(cap, score):
    return CapabilityEvidence(
        capability=cap,
        quality=score,
        speed=score,
        efficiency=score,
        reliability=score,
        safety=score,
        samples=10,
    )


def test_router_prefers_evidence_and_can_use_multiple_agents():
    router = AgentRouter(
        [
            AgentProfile("python", frozenset({"python"}), (ev("python", 0.95),)),
            AgentProfile("security", frozenset({"security"}), (ev("security", 0.90),)),
            AgentProfile("weak", frozenset({"python"}), (ev("python", 0.20),)),
        ]
    )
    plan = router.plan(
        [
            TaskStep(
                "build",
                frozenset({"python", "security"}),
                independent_verification=True,
            )
        ]
    )
    assert plan.assignments["build"] == ["python", "security"]
    assert not plan.unresolved


def test_router_reports_uncovered_capabilities():
    router = AgentRouter(
        [AgentProfile("python", frozenset({"python"}), (ev("python", 0.9),))]
    )
    plan = router.plan([TaskStep("x", frozenset({"python", "ios"}))])
    assert "ios" in plan.unresolved["x"]


def test_router_reports_what_the_agent_limit_left_uncovered():
    names = ("a", "b", "c", "d")
    router = AgentRouter(
        [AgentProfile(n, frozenset({n}), (ev(n, 0.9),)) for n in names]
    )
    plan = router.plan([TaskStep("x", frozenset(names))], max_agents_per_step=3)
    assert plan.assignments["x"] == ["a", "b", "c"]
    assert plan.unresolved["x"] == ["d"]


def test_router_does_not_add_an_agent_for_an_already_covered_capability():
    router = AgentRouter(
        [
            AgentProfile("A", frozenset({"x", "y"}), (ev("x", 0.9), ev("y", 0.9))),
            AgentProfile("B", frozenset({"y"}), (ev("y", 0.99),)),
        ]
    )
    plan = router.plan([TaskStep("s", frozenset({"x", "y"}))])
    assert plan.assignments["s"] == ["A"]
    assert not plan.unresolved


def test_verifier_must_declare_the_capability_without_a_limitation():
    router = AgentRouter(
        [
            AgentProfile("worker", frozenset({"x"}), (ev("x", 0.95),)),
            AgentProfile("undeclared", frozenset(), (ev("x", 0.95),)),
            AgentProfile(
                "limited", frozenset({"x"}), (ev("x", 0.95),), frozenset({"x"})
            ),
            AgentProfile("checker", frozenset({"x"}), (ev("x", 0.7),)),
        ]
    )
    plan = router.plan([TaskStep("s", frozenset({"x"}), independent_verification=True)])
    assert plan.assignments["s"] == ["worker", "checker"]
