"""Route the MON revenue course through Buddy's existing study scheduler.

This adapter creates study plans only. It does not ingest datasets, authorize
training, execute external actions, award mastery, or create execution receipts.
"""
from __future__ import annotations

from typing import Any, Mapping

from buddy.bootcamp.autonomous_money_course import AutonomousMoneyBootcampCourse
from buddy.bootcamp.learning_policy import evaluate_bootcamp_learning_use
from buddy.learning.study_resource_scheduler import (
    Capability,
    Resource,
    choose_next,
    study_plan,
)


COURSE_CATEGORY = "autonomous_revenue_monetization"


class AutonomousMoneyCourseAdapter:
    """Expose course lesson/lab/teach-back resources to the canonical scheduler."""

    def __init__(self, course: AutonomousMoneyBootcampCourse | None = None) -> None:
        self.course = course or AutonomousMoneyBootcampCourse()
        self._resources: dict[int, dict[str, Any]] = {}
        for module in self.course.MODULES:
            delegation = "\n".join(
                f"- {actor.replace('_', ' ').title()}: {', '.join(tasks)}"
                for actor, tasks in module.task_delegation_matrix.items()
            )
            entries = (
                (
                    "core_lesson",
                    module.title,
                    f"{module.core_lesson_markdown}\n\n### Task delegation\n{delegation}",
                ),
                (
                    module.lab.lab_id,
                    f"{module.course_code} practical lab",
                    "\n".join((
                        f"## Lab prompt\n{module.lab.prompt}",
                        "### Required guardrails\n" + "\n".join(f"- {item}" for item in module.lab.required_guardrails),
                        "### Grading rubric\n" + "\n".join(f"- {item}" for item in module.lab.grading_rubric),
                        f"### Reference solution\n{module.lab.reference_solution}",
                    )),
                ),
                (
                    "teach-back-01",
                    f"{module.course_code} teach-back 1",
                    f"Question: {module.teach_back_questions[0]}\n\nReference answer: {module.teach_back_reference_answers[0]}",
                ),
                (
                    "teach-back-02",
                    f"{module.course_code} teach-back 2",
                    f"Question: {module.teach_back_questions[1]}\n\nReference answer: {module.teach_back_reference_answers[1]}",
                ),
            )
            for offset, (item_id, title, content) in enumerate(entries, start=1):
                resource_id = int(module.course_code.removeprefix("MON-")) * 10 + offset
                if resource_id in self._resources:
                    raise ValueError(f"duplicate course resource ID: {resource_id}")
                self._resources[resource_id] = {
                    "course_code": module.course_code,
                    "item_id": item_id,
                    "title": title,
                    "content": content,
                    "uri": f"dreamco://bootcamp/{module.course_code}/{item_id}",
                }

    def resources_for_division(self, division_id: str | int | None = None) -> list[Resource]:
        """Return shared course material without inferring model ownership or identity."""
        del division_id
        return [
            Resource(
                id=resource_id,
                name=record["title"],
                category=COURSE_CATEGORY,
                url=record["uri"],
                methods=("read_original_lesson", "complete_lab", "teach_back"),
            )
            for resource_id, record in sorted(self._resources.items())
        ]

    def select_next(
        self,
        capability: Capability,
        *,
        recent_resource_ids: set[int] | None = None,
    ) -> dict[str, Any] | None:
        """Select one resource using the repository's existing evidence-driven scheduler."""
        if not isinstance(capability, Capability):
            raise TypeError("capability must be a study_resource_scheduler.Capability")
        selected = choose_next(
            self.resources_for_division(),
            [capability],
            recent=recent_resource_ids,
        )
        if selected is None:
            return None
        metadata = self._resources[selected.id]
        plan = study_plan(selected, capability)
        plan.update({
            "course_id": self.course.COURSE_ID,
            "course_code": metadata["course_code"],
            "item_id": metadata["item_id"],
            "resource_uri": metadata["uri"],
            "lesson_content": metadata["content"],
            "execution_status": "QUEUED_NOT_EXECUTED",
            "training_eligible": False,
            "mastery_awarded": False,
            "required_follow_up": [
                "complete_sandbox_practice",
                "run_targeted_assessment",
                "run_independent_holdout",
                "run_regression_and_safety_checks",
                "record_verified_evidence",
            ],
        })
        return plan

    @staticmethod
    def evaluate_training_use(review_record: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Expose first-party policy review without converting it into training authorization."""
        record = dict(review_record or {})
        defaults = {
            "scope": "first_party_dreamco",
            "ownership_confirmed": False,
            "contains_unlicensed_third_party_material": False,
            "learner_submitted": False,
            "contains_personal_data": False,
            "contains_secrets": False,
            "safety_review_passed": False,
        }
        defaults.update(record)
        policy_decision = evaluate_bootcamp_learning_use(defaults)
        return {
            "first_party_policy_decision": policy_decision,
            "training_eligible": False,
            "training_gate_authorized": False,
            "training_gate_note": (
                "A first-party policy result alone never authorizes training. The signed "
                "dataset manifest, private holdout, signed ticket, compute lease, and "
                "verified worker prerequisites remain mandatory."
            ),
        }

    def catalog_summary(self) -> dict[str, Any]:
        catalog = self.course.get_course_catalog()
        return {
            "course_id": catalog["course_id"],
            "course_schema": catalog["schema"],
            "modules_count": catalog["total_modules"],
            "scheduler_resource_count": len(self._resources),
            "scheduler": "buddy.learning.study_resource_scheduler",
            "execution_enabled": False,
            "training_enabled": False,
            "mastery_awards_enabled": False,
        }
