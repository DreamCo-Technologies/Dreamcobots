"""Generic bot executor: manifest -> capability engine -> router -> policy -> evidence."""

from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Any

from . import engines, evidence, permissions, router
from .contract import (
    expand,
    load_manifests,
    load_schema,
    validate,
    validate_bot_manifest,
)
from .customize import apply_customization, effective_customization, load_customizations
from .routing import resolve_route

try:  # Reuse Buddy's shared guardrails; tolerate absence in stripped builds.
    from buddy.safety.guardrails import review as _guardrail_review
except Exception:  # pragma: no cover  # noqa: BLE001
    _guardrail_review = None

TASK_SCHEMA = {
    "type": "object",
    "required": ["objective"],
    "properties": {
        "objective": {"type": "string", "minLength": 1},
        "input": {"type": "object"},
        "action_level": {"type": "string"},
        "learning_task": {"type": "boolean"},
        "allow_external_learning_fallback": {"type": "boolean"},
    },
}
LEARNING_ROUTE_SCHEMA = {
    "type": "object",
    "required": [
        "schema",
        "query",
        "route",
        "external_model_routing_performed",
        "mastery_awarded",
    ],
    "properties": {
        "schema": {"const": "dreamco.buddy_internal_first_learning_route.v1"},
        "query": {"type": "string"},
        "route": {
            "enum": [
                "internal_approved_guide",
                "internal_bootcamp_lesson",
                "internal_repository_source",
                "internal_knowledge_gap",
            ]
        },
        "external_model_routing_performed": {"type": "boolean"},
        "mastery_awarded": {"type": "boolean"},
    },
}


def guardrail(text: str) -> dict[str, Any]:
    if _guardrail_review is None:
        return {
            "allowed": True,
            "reasons": ["guardrails module unavailable"],
            "source": None,
        }
    verdict = _guardrail_review(text)
    return {
        "allowed": bool(verdict.get("allowed")),
        "reasons": verdict.get("reasons", []),
        "source": "buddy.safety.guardrails",
    }


def _strict_bool(value: Any, field: str, default: bool = False) -> bool:
    if value is None:
        if default:
            return default
        raise ValueError(f"{field} must be a JSON boolean")
    if type(value) is not bool:
        raise ValueError(f"{field} must be a JSON boolean")
    return value


def _nonnegative_number(value: Any, field: str, default: float = 0.0) -> float:
    if value is None:
        value = default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        message = f"{field} must be a finite non-negative number"
        raise ValueError(message)  # noqa: TRY004
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a finite non-negative number")
    return number


def _string_tuple(
    value: Any, field: str, default: tuple[str, ...] = ()
) -> tuple[str, ...]:
    if value is None:
        value = default
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError(f"{field} must be a list of non-empty strings")
    return tuple(value)


def _optional_string(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")  # noqa: TRY004
    return value


def _reverse_engineer(study: Any) -> dict[str, Any]:
    """Let a bot read one file with DreamCo's own reader. It never runs the file."""
    from reverse_engineer.service import study as read

    if not isinstance(study, dict) or not isinstance(study.get("target"), str):
        return {
            "status": "needs_input",
            "summary": "Give input.reverse_engineer a target, a question and a permission.",
        }
    try:
        return read(
            study["target"],
            str(study.get("question") or "what is it"),
            study.get("permission"),
        )
    except (PermissionError, ValueError, OSError) as error:
        return {"status": "needs_input", "summary": str(error)[:300]}


class FleetExecutor:
    """Run any bot manifest through the shared engines."""

    def __init__(
        self,
        manifests_path: Path | None = None,
        env: dict[str, str] | None = None,
        collection: dict[str, Any] | None = None,
        customizations: dict[str, Any] | None = None,
        allow_local_files: bool = False,
    ):
        # Off by default: a web request must never choose a file on this machine.
        self.allow_local_files = allow_local_files
        self.collection = collection or load_manifests(manifests_path)
        self.bots = {bot["slug"]: bot for bot in self.collection["bots"]}
        self.profiles = self.collection["profiles"]
        self.env = env
        self._schema = load_schema()

        self._expanded: dict[str, dict[str, Any]] = {}
        self.customizations = (
            load_customizations() if customizations is None else customizations
        )

    def manifest(self, slug: str) -> dict[str, Any]:
        """Return the expanded 16-piece manifest for ``slug``."""
        if slug not in self.bots:
            raise KeyError(f"unknown bot: {slug}")
        if slug not in self._expanded:
            base = expand(self.bots[slug], self.collection)
            self._expanded[slug] = apply_customization(
                base,
                effective_customization(self.customizations, slug, base["division"]),
            )
        return self._expanded[slug]

    def _finish(
        self,
        manifest,
        task,
        status,
        mode,
        permission,
        guards,
        result,
        error=None,
        stamp=False,
    ):
        routing = resolve_route(manifest)
        record = evidence.run_record(
            manifest=manifest,
            task=task,
            status=status,
            mode=mode,
            permission=permission,
            guardrails=guards,
            result=result,
            routing=routing,
            error=error,
            stamp=stamp,
        )
        out = {
            "status": status,
            "bot": manifest.get("slug"),
            "engine": manifest.get("engine"),
            "division": manifest.get("division"),
            "mode": mode,
            "result": result,
            "routing": routing,
            "live_external_action_taken": False,
            "evidence": record,
        }
        if error:
            out["error"] = error
        return out

    def run(
        self, slug: str, task: dict[str, Any], *, stamp: bool = False
    ) -> dict[str, Any]:
        task = copy.deepcopy(task or {})
        try:
            manifest = self.manifest(slug)
        except KeyError as exc:
            stub = {"slug": slug, "engine": None, "division": None}
            return self._finish(
                stub,
                task,
                "error",
                "none",
                {},
                {},
                None,
                {"type": "unknown_bot", "message": str(exc)},
                stamp,
            )
        none_perm: dict[str, Any] = {}
        try:
            problems = validate_bot_manifest(manifest, self._schema)
            if problems:
                return self._finish(
                    manifest,
                    task,
                    "error",
                    "none",
                    none_perm,
                    {},
                    None,
                    {"type": "invalid_manifest", "message": "; ".join(problems[:5])},
                    stamp,
                )
            engine_name = manifest["engine"]
            if engine_name not in engines.ENGINE_FUNCS:
                return self._finish(
                    manifest,
                    task,
                    "unmapped",
                    "none",
                    none_perm,
                    {},
                    None,
                    {
                        "type": "engine_unmapped",
                        "message": "No shared engine is mapped for this bot; it is spec-only.",
                    },
                    stamp,
                )
            if manifest.get("enabled") is False:
                return self._finish(
                    manifest,
                    task,
                    "disabled",
                    "none",
                    none_perm,
                    {},
                    None,
                    {
                        "type": "bot_disabled",
                        "message": "Disabled by an accepted customization.",
                    },
                    stamp,
                )
            task_errors = validate(task, TASK_SCHEMA)
            if task_errors:
                return self._finish(
                    manifest,
                    task,
                    "invalid_input",
                    "none",
                    none_perm,
                    {},
                    None,
                    {"type": "invalid_input", "message": "; ".join(task_errors)},
                    stamp,
                )
            learning_query = str(task.get("objective") or "")
            if manifest.get("prompt"):
                task["objective"] = (
                    f"{manifest['prompt']}\n\n{task.get('objective', '')}"
                )
            default_action_level = (
                "read_only" if task.get("learning_task") is True else "sandbox"
            )
            permission = permissions.decide(
                manifest["permissions"]["ceiling"],
                task.get("action_level", default_action_level),
            )
            if not permission["allowed"]:
                return self._finish(
                    manifest,
                    task,
                    "approval_required",
                    "none",
                    permission,
                    {},
                    None,
                    None,
                    stamp,
                )
            in_guard = guardrail(f"{task.get('objective', '')} {task.get('input', '')}")
            if not in_guard["allowed"]:
                return self._finish(
                    manifest,
                    task,
                    "guardrail_blocked",
                    "none",
                    permission,
                    {"input": in_guard},
                    None,
                    None,
                    stamp,
                )
            if task.get("learning_task") is True:
                from buddy.learning.buddy_knowledge_router import (
                    route_buddy_learning_query,
                )

                learning_route = route_buddy_learning_query(learning_query)
                route_errors = validate(learning_route, LEARNING_ROUTE_SCHEMA)
                if route_errors:
                    return self._finish(
                        manifest,
                        task,
                        "error",
                        "none",
                        permission,
                        {"input": in_guard},
                        None,
                        {
                            "type": "invalid_learning_route",
                            "message": "; ".join(route_errors[:5]),
                        },
                        stamp,
                    )
                route_kind = learning_route["route"]
                if route_kind == "internal_approved_guide":
                    status, mode, result = "ok", "internal_knowledge", learning_route
                elif route_kind == "internal_bootcamp_lesson":
                    status, mode, result = (
                        "ok",
                        "internal_bootcamp_study",
                        learning_route,
                    )
                else:
                    status, mode, result = (
                        "needs_input",
                        "offline_deterministic",
                        learning_route,
                    )
                    if task.get("allow_external_learning_fallback") is True:
                        learning_request = (task.get("input") or {}).get(
                            "learning_request"
                        )
                        if learning_request is not None:
                            if not isinstance(learning_request, dict):
                                return self._finish(
                                    manifest,
                                    task,
                                    "learning_blocked",
                                    "none",
                                    permission,
                                    {"input": in_guard},
                                    None,
                                    {
                                        "type": "invalid_learning_request",
                                        "message": "input.learning_request must be an object.",
                                    },
                                    stamp,
                                )
                            try:
                                from buddy.bootcamp.live_learning_bridge import (
                                    prepare_learning_execution,
                                )
                                from buddy.bootcamp.task_learning_router import (
                                    LearningResource,
                                    TaskRequest,
                                )

                                raw_resources = learning_request.get("resources", [])
                                if not isinstance(raw_resources, list):
                                    raise ValueError(  # noqa: TRY004
                                        "resources must be a list of resource objects"
                                    )
                                resources = []
                                for index, raw in enumerate(raw_resources):
                                    if not isinstance(raw, dict):
                                        raise ValueError(  # noqa: TRY004
                                            f"resources[{index}] must be an object"
                                        )
                                    item = dict(raw)
                                    item["skills"] = _string_tuple(
                                        item.get("skills", ()),
                                        f"resources[{index}].skills",
                                    )
                                    item["modes"] = _string_tuple(
                                        item.get("modes", ("read", "practice")),
                                        f"resources[{index}].modes",
                                    )
                                    for flag in (
                                        "requires_account",
                                        "supports_execution",
                                        "license_review_required",
                                    ):
                                        if flag in item:
                                            item[flag] = _strict_bool(
                                                item[flag], f"resources[{index}].{flag}"
                                            )
                                    for number_field in (
                                        "quality",
                                        "cost_per_hour_usd",
                                    ):
                                        if number_field in item:
                                            item[number_field] = _nonnegative_number(
                                                item[number_field],
                                                f"resources[{index}].{number_field}",
                                            )
                                    resources.append(LearningResource(**item))
                                request_text = learning_request.get(
                                    "request", learning_query
                                )
                                preferred_mode = learning_request.get(
                                    "preferred_mode", "practice"
                                )
                                if (
                                    not isinstance(request_text, str)
                                    or not request_text.strip()
                                ):
                                    raise ValueError(
                                        "request must be a non-empty string"
                                    )
                                if (
                                    not isinstance(preferred_mode, str)
                                    or not preferred_mode.strip()
                                ):
                                    raise ValueError(
                                        "preferred_mode must be a non-empty string"
                                    )
                                learning_task = TaskRequest(
                                    request=request_text,
                                    skills=_string_tuple(
                                        learning_request.get("skills", ()), "skills"
                                    ),
                                    preferred_mode=preferred_mode,
                                    max_cost_per_hour_usd=_nonnegative_number(
                                        learning_request.get(
                                            "max_cost_per_hour_usd", 0.0
                                        ),
                                        "max_cost_per_hour_usd",
                                    ),
                                    allow_paid=_strict_bool(
                                        learning_request.get("allow_paid", False),
                                        "allow_paid",
                                    ),
                                    allow_external_access=_strict_bool(
                                        learning_request.get(
                                            "allow_external_access", False
                                        ),
                                        "allow_external_access",
                                    ),
                                )
                                request_id = learning_request.get(
                                    "request_id",
                                    task.get("task_id", "learning-request"),
                                )
                                learning_task_id = learning_request.get(
                                    "task_id", task.get("task_id", "learning-task")
                                )
                                sandbox_profile = learning_request.get(
                                    "sandbox_profile", "fleet-runtime-sandbox"
                                )
                                for value, field in (
                                    (request_id, "request_id"),
                                    (learning_task_id, "task_id"),
                                    (sandbox_profile, "sandbox_profile"),
                                ):
                                    if not isinstance(value, str) or not value.strip():
                                        raise ValueError(
                                            f"{field} must be a non-empty string"
                                        )
                                learning_packet = prepare_learning_execution(
                                    learning_task,
                                    resources,
                                    request_id=request_id,
                                    task_id=learning_task_id,
                                    sandbox_profile=sandbox_profile,
                                    allowed_tools=_string_tuple(
                                        learning_request.get("allowed_tools", ()),
                                        "allowed_tools",
                                    ),
                                    source_rights_refs=_string_tuple(
                                        learning_request.get("source_rights_refs", ()),
                                        "source_rights_refs",
                                    ),
                                    original_lesson_id=_optional_string(
                                        learning_request.get("original_lesson_id"),
                                        "original_lesson_id",
                                    ),
                                    practice_task_ids=_string_tuple(
                                        learning_request.get("practice_task_ids", ()),
                                        "practice_task_ids",
                                    ),
                                    benchmark_ids=_string_tuple(
                                        learning_request.get("benchmark_ids", ()),
                                        "benchmark_ids",
                                    ),
                                    compute_budget_usd=_nonnegative_number(
                                        learning_request.get("compute_budget_usd", 0.0),
                                        "compute_budget_usd",
                                    ),
                                    time_budget_seconds=int(
                                        _nonnegative_number(
                                            learning_request.get(
                                                "time_budget_seconds", 300
                                            ),
                                            "time_budget_seconds",
                                        )
                                    ),
                                    approval_requirements=_string_tuple(
                                        learning_request.get(
                                            "approval_requirements", ()
                                        ),
                                        "approval_requirements",
                                    ),
                                )
                            except (TypeError, ValueError, KeyError) as exc:
                                return self._finish(
                                    manifest,
                                    task,
                                    "learning_blocked",
                                    "none",
                                    permission,
                                    {"input": in_guard},
                                    None,
                                    {
                                        "type": "invalid_learning_request",
                                        "class": type(exc).__name__,
                                    },
                                    stamp,
                                )
                            if learning_packet.get("status") == "blocked":
                                return self._finish(
                                    manifest,
                                    task,
                                    "learning_blocked",
                                    "none",
                                    permission,
                                    {"input": in_guard},
                                    learning_packet,
                                    None,
                                    stamp,
                                )
                            if (
                                learning_packet.get("status")
                                == "awaiting_user_approval"
                            ):
                                return self._finish(
                                    manifest,
                                    task,
                                    "approval_required",
                                    "none",
                                    permission,
                                    {"input": in_guard},
                                    learning_packet,
                                    None,
                                    stamp,
                                )
                            result = {
                                **learning_route,
                                "learning_execution": learning_packet,
                                "external_model_routing_performed": False,
                            }
                            mode = "learning_plan"
                            status = "needs_input"
                        else:
                            fallback_profile = dict(
                                self.profiles["model_router"][manifest["model_router"]]
                            )
                            fallback = router.complete(
                                learning_query,
                                fallback_profile,
                                lambda: (
                                    "No approved internal guide or matching Bootcamp lesson was found."
                                ),
                                env=self.env,
                            )
                            result = {
                                **learning_route,
                                "external_fallback": {
                                    "mode": fallback["mode"],
                                    "text": fallback["text"],
                                },
                                "external_model_routing_performed": fallback["mode"]
                                == "live_model",
                            }
                            mode = fallback["mode"]
                            if mode == "live_model":
                                status = "ok"
                out_guard = guardrail(str(result))
                guards = {"input": in_guard, "output": out_guard}
                if not out_guard["allowed"]:
                    return self._finish(
                        manifest,
                        task,
                        "guardrail_blocked",
                        mode,
                        permission,
                        guards,
                        {"withheld": True},
                        None,
                        stamp,
                    )
                return self._finish(
                    manifest,
                    task,
                    status,
                    mode,
                    permission,
                    guards,
                    result,
                    None,
                    stamp,
                )
            profile = dict(self.profiles["model_router"][manifest["model_router"]])
            if manifest.get("model_alias") and profile.get("mode") != "offline_only":
                profile["live_alias"] = manifest["model_alias"]
            func = engines.ENGINE_FUNCS[engine_name]
            study = (task.get("input") or {}).get("reverse_engineer")
            if study is not None:
                result = (
                    _reverse_engineer(study)
                    if self.allow_local_files
                    else {
                        "status": "needs_input",
                        "summary": "Studying a file only works from the command line on your own computer.",
                    }
                )
                mode = "local_tool"
            elif engine_name == "drafting":
                result = func(manifest, task, profile, env=self.env)
                mode = result.get("generated_by", "offline_deterministic")
            else:
                result = func(manifest, task, profile)
                mode = "offline_deterministic"
            out_guard = guardrail(str(result))
            guards = {"input": in_guard, "output": out_guard}
            if not out_guard["allowed"]:
                return self._finish(
                    manifest,
                    task,
                    "guardrail_blocked",
                    mode,
                    permission,
                    guards,
                    {"withheld": True},
                    None,
                    stamp,
                )
            io_profile = self.profiles["io_schema"][
                "engine:analysis" if study is not None else manifest["io_schema"]
            ]
            output_errors = validate(result, io_profile["output"])
            if output_errors:
                return self._finish(
                    manifest,
                    task,
                    "error",
                    mode,
                    permission,
                    guards,
                    result,
                    {"type": "invalid_output", "message": "; ".join(output_errors[:5])},
                    stamp,
                )
            status = (
                "ok" if result.get("status") == "ok" else result.get("status", "ok")
            )
            return self._finish(
                manifest, task, status, mode, permission, guards, result, None, stamp
            )
        # error_handling profile: structured, never raises
        except Exception as exc:  # noqa: BLE001
            return self._finish(
                manifest,
                task,
                "error",
                "none",
                none_perm,
                {},
                None,
                {
                    "type": "exception",
                    "class": type(exc).__name__,
                    "message": str(exc)[:300],
                },
                stamp,
            )


def run_bot(slug: str, task: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    return FleetExecutor(**kwargs).run(slug, task)
