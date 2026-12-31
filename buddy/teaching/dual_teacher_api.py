"""Authenticated, tenant-scoped Dual Teacher API.

The host must inject its verified principal dependency and production media services.
No request body field can select a tenant, user, educator, or identity owner.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import sqlite3
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.teaching.dual_teacher_studio import DualTeacherEngine
from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore
from media_studio.services.voice_studio import VoiceStudio, VoiceStudioError


class LessonCreateRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=240)
    audience: str = Field(default="both", pattern="^(human|ai_model|both)$")
    human_script: str = Field(default="", max_length=30000)
    human_hints: list[str] = Field(default_factory=list, max_length=3)
    model_training_prompt: str = Field(default="", max_length=30000)
    model_target_completion: str = Field(default="", max_length=50000)
    verification_test_code: str = Field(default="", max_length=30000)
    assigned_student_ids: list[str] = Field(default_factory=list, max_length=500)
    dataset_split: str = Field(
        default="unassigned", pattern="^(unassigned|train|validation|holdout)$"
    )
    training_rights_confirmed: bool = False
    source_license: str | None = None
    source_provenance: str | None = None
    privacy_reviewed: bool = False
    attribution_notice: str | None = None


class AssessmentRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=20000)


class AssignmentRequest(BaseModel):
    student_ids: list[str] = Field(default_factory=list, max_length=500)


class VoiceEnrollmentRequest(BaseModel):
    asset_id: str = Field(min_length=1, max_length=256)
    asset_name: str = Field(default="reference.wav", min_length=1, max_length=128)
    reference_audio_base64: str = Field(min_length=1, max_length=20000000)
    consent_attestation: str = Field(min_length=1, max_length=12000)
    commercial_use: bool = False
    allowed_channels: list[str] = Field(default_factory=list, max_length=20)
    allowed_territories: list[str] = Field(default_factory=list, max_length=100)


class VoiceRequest(BaseModel):
    asset_id: str = Field(min_length=1, max_length=256)
    text: str = Field(min_length=1, max_length=12000)
    reference_text: str = Field(min_length=1, max_length=4000)
    purpose: str = Field(
        default="persona", pattern="^(persona|creator_video|social|commercials)$"
    )
    commercial_use: bool = False
    channel: str | None = Field(default=None, max_length=128)
    territory: str | None = Field(default=None, max_length=128)
    synthetic_disclosure_text: str = Field(min_length=1, max_length=1000)
    attribution_text: str = Field(min_length=1, max_length=1000)
    asset_name: str = Field(default="reference.wav", min_length=1, max_length=128)


def create_dual_teacher_router(
    *,
    principal_dependency: Callable,
    engine_dependency: Callable,
    consent_store_dependency: Callable,
    voice_studio_dependency: Callable,
    database_path: str | Path,
    educator_authorizer: Callable[[AuthenticatedPrincipal], bool],
    assessment_grader: Callable[[dict, str], dict] | None = None,
    student_membership_verifier: Callable[[str, str], bool] | None = None,
) -> APIRouter:
    """Build routes around host-verified auth and injected production services."""
    router = APIRouter(prefix="/api/dual-teacher", tags=["Dual Teacher"])
    db_path = Path(database_path)

    @contextmanager
    def connect():
        db_path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(db_path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    with connect() as db:
        db.executescript(
            """
        CREATE TABLE IF NOT EXISTS dual_teacher_lessons (
          tenant_id TEXT NOT NULL, lesson_id TEXT NOT NULL, educator_id TEXT NOT NULL,
          assigned_students_json TEXT NOT NULL, payload_json TEXT NOT NULL,
          payload_sha256 TEXT NOT NULL, created_at REAL NOT NULL,
          PRIMARY KEY(tenant_id, lesson_id)
        );
        CREATE TABLE IF NOT EXISTS dual_teacher_submissions (
          tenant_id TEXT NOT NULL, lesson_id TEXT NOT NULL, student_id TEXT NOT NULL,
          answer TEXT NOT NULL, grade_json TEXT NOT NULL, submitted_at REAL NOT NULL,
          PRIMARY KEY(tenant_id, lesson_id, student_id),
          FOREIGN KEY(tenant_id, lesson_id) REFERENCES dual_teacher_lessons(tenant_id, lesson_id)
        );
        """
        )

    os.chmod(db_path, 0o600)

    def require_educator(principal: AuthenticatedPrincipal):
        if educator_authorizer(principal) is not True:
            raise HTTPException(status_code=403, detail="Educator role is required.")
        return principal

    def student_lesson_view(payload: dict) -> dict:
        # Never disclose model targets, verification code, or training prompts to learners.
        visible = (
            "lesson_id",
            "topic",
            "audience",
            "teacher_id",
            "human_script",
            "human_hints",
            "audio_output_path",
            "avatar_video_path",
            "evidence_sha256",
        )
        return {key: payload.get(key) for key in visible if key in payload}

    @router.get("/session")
    def session(principal: AuthenticatedPrincipal = Depends(principal_dependency)):
        return {
            "tenant_id": principal.tenant_id,
            "user_id": principal.user_id,
            "role": "educator" if educator_authorizer(principal) is True else "student",
        }

    @router.post("/lessons", status_code=201)
    def create_lesson(
        req: LessonCreateRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        engine: DualTeacherEngine = Depends(engine_dependency),
    ):
        require_educator(principal)
        if req.audience in ("human", "both") and (
            not req.human_script.strip() or len(req.human_hints) != 3
        ):
            raise HTTPException(
                status_code=422,
                detail="Human lessons require a script and exactly three progressive hints.",
            )
        assigned = sorted(set(req.assigned_student_ids))
        if assigned and student_membership_verifier is None:
            raise HTTPException(
                status_code=503,
                detail="Tenant roster verification is not configured; student assignment is blocked.",
            )
        try:
            membership_results = [
                student_membership_verifier(principal.tenant_id, student_id)
                for student_id in assigned
            ]
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="Tenant roster verification failed; assignment is blocked.",
            ) from exc
        if any(result is not True for result in membership_results):
            raise HTTPException(
                status_code=422,
                detail="One or more assigned learners are not verified members of this tenant.",
            )
        try:
            artifact = engine.create_dual_lesson(
                topic=req.topic,
                requester_id=principal.user_id,
                teacher_owner_id=principal.user_id,
                human_script=req.human_script,
                human_hints=req.human_hints,
                model_training_prompt=req.model_training_prompt,
                model_target_completion=req.model_target_completion,
                verification_test_code=req.verification_test_code,
                audience=req.audience,
                use_voice=False,
                use_avatar=False,
                dataset_split=req.dataset_split,
                training_rights_confirmed=req.training_rights_confirmed,
                source_license=req.source_license,
                source_provenance=req.source_provenance,
                privacy_reviewed=req.privacy_reviewed,
                attribution_notice=req.attribution_notice,
            )
        except (ValueError, PermissionError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        payload = asdict(artifact)
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        with connect() as db:
            db.execute(
                "INSERT INTO dual_teacher_lessons VALUES (?,?,?,?,?,?,?)",
                (
                    principal.tenant_id,
                    artifact.lesson_id,
                    principal.user_id,
                    json.dumps(assigned),
                    json.dumps(payload, sort_keys=True),
                    digest,
                    time.time(),
                ),
            )
        return {
            "lesson": payload,
            "payload_sha256": digest,
            "assigned_students": len(assigned),
        }

    @router.get("/lessons")
    def list_lessons(principal: AuthenticatedPrincipal = Depends(principal_dependency)):
        with connect() as db:
            rows = db.execute(
                "SELECT lesson_id,educator_id,assigned_students_json,payload_json,payload_sha256,created_at "
                "FROM dual_teacher_lessons WHERE tenant_id=? ORDER BY created_at DESC",
                (principal.tenant_id,),
            ).fetchall()
        result = []
        for row in rows:
            assigned = json.loads(row["assigned_students_json"])
            if (
                row["educator_id"] != principal.user_id
                and principal.user_id not in assigned
            ):
                continue
            payload = json.loads(row["payload_json"])
            if (
                hashlib.sha256(
                    json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest()
                != row["payload_sha256"]
            ):
                raise HTTPException(
                    status_code=500, detail="Lesson integrity verification failed."
                )
            is_educator = row["educator_id"] == principal.user_id
            result.append(
                {
                    "lesson": payload if is_educator else student_lesson_view(payload),
                    "educator_id": row["educator_id"],
                    "created_at": row["created_at"],
                    "is_educator": is_educator,
                }
            )
        return {"lessons": result}

    @router.get("/lessons/{lesson_id}")
    def get_lesson(
        lesson_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        with connect() as db:
            row = db.execute(
                "SELECT * FROM dual_teacher_lessons WHERE tenant_id=? AND lesson_id=?",
                (principal.tenant_id, lesson_id),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Lesson not found.")
        assigned = json.loads(row["assigned_students_json"])
        if (
            row["educator_id"] != principal.user_id
            and principal.user_id not in assigned
        ):
            raise HTTPException(status_code=404, detail="Lesson not found.")
        payload = json.loads(row["payload_json"])
        actual = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if actual != row["payload_sha256"]:
            raise HTTPException(
                status_code=500, detail="Lesson integrity verification failed."
            )
        is_educator = row["educator_id"] == principal.user_id
        return {
            "lesson": payload if is_educator else student_lesson_view(payload),
            "is_educator": is_educator,
        }

    @router.put("/educator/lessons/{lesson_id}/assignments")
    def update_assignments(
        lesson_id: str,
        req: AssignmentRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        require_educator(principal)
        assigned = sorted(set(req.student_ids))
        if assigned and student_membership_verifier is None:
            raise HTTPException(
                status_code=503,
                detail="Tenant roster verification is not configured; student assignment is blocked.",
            )
        if any(
            not student_membership_verifier(principal.tenant_id, student_id)
            for student_id in assigned
        ):
            raise HTTPException(
                status_code=422,
                detail="One or more assigned learners are not verified members of this tenant.",
            )
        with connect() as db:
            row = db.execute(
                "SELECT educator_id FROM dual_teacher_lessons WHERE tenant_id=? AND lesson_id=?",
                (principal.tenant_id, lesson_id),
            ).fetchone()
            if row is None or row["educator_id"] != principal.user_id:
                raise HTTPException(status_code=404, detail="Lesson not found.")
            db.execute(
                "UPDATE dual_teacher_lessons SET assigned_students_json=? WHERE tenant_id=? AND lesson_id=?",
                (json.dumps(assigned), principal.tenant_id, lesson_id),
            )
        return {"lesson_id": lesson_id, "assigned_student_count": len(assigned)}

    @router.get("/educator/lessons/{lesson_id}/submissions")
    def educator_submissions(
        lesson_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        require_educator(principal)
        with connect() as db:
            row = db.execute(
                "SELECT educator_id FROM dual_teacher_lessons WHERE tenant_id=? AND lesson_id=?",
                (principal.tenant_id, lesson_id),
            ).fetchone()
            if row is None or row["educator_id"] != principal.user_id:
                raise HTTPException(status_code=404, detail="Lesson not found.")
            rows = db.execute(
                "SELECT student_id,answer,grade_json,submitted_at FROM dual_teacher_submissions "
                "WHERE tenant_id=? AND lesson_id=? ORDER BY submitted_at DESC",
                (principal.tenant_id, lesson_id),
            ).fetchall()
        return {
            "lesson_id": lesson_id,
            "submissions": [
                {
                    "student_id": row["student_id"],
                    "answer": row["answer"],
                    "grade": json.loads(row["grade_json"]),
                    "submitted_at": row["submitted_at"],
                }
                for row in rows
            ],
        }

    @router.get("/educator/overview")
    def educator_overview(
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        require_educator(principal)
        with connect() as db:
            lessons = db.execute(
                "SELECT lesson_id,assigned_students_json FROM dual_teacher_lessons "
                "WHERE tenant_id=? AND educator_id=?",
                (principal.tenant_id, principal.user_id),
            ).fetchall()
            submissions = db.execute(
                "SELECT grade_json FROM dual_teacher_submissions WHERE tenant_id=? "
                "AND lesson_id IN (SELECT lesson_id FROM dual_teacher_lessons WHERE tenant_id=? AND educator_id=?)",
                (principal.tenant_id, principal.tenant_id, principal.user_id),
            ).fetchall()
        grades = [
            json.loads(row["grade_json"]).get("status", "UNKNOWN")
            for row in submissions
        ]
        return {
            "lesson_count": len(lessons),
            "assigned_learner_count": len(
                {
                    student
                    for row in lessons
                    for student in json.loads(row["assigned_students_json"])
                }
            ),
            "submission_count": len(submissions),
            "graded_pass_count": grades.count("PASS"),
            "graded_fail_count": grades.count("FAIL"),
            "not_graded_count": grades.count("NOT_GRADED"),
        }

    @router.post("/lessons/{lesson_id}/submit")
    def submit_assessment(
        lesson_id: str,
        req: AssessmentRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        with connect() as db:
            row = db.execute(
                "SELECT educator_id,assigned_students_json,payload_json FROM dual_teacher_lessons "
                "WHERE tenant_id=? AND lesson_id=?",
                (principal.tenant_id, lesson_id),
            ).fetchone()
            if row is None or principal.user_id not in json.loads(
                row["assigned_students_json"]
            ):
                raise HTTPException(
                    status_code=404, detail="Assigned lesson not found."
                )
            lesson = json.loads(row["payload_json"])
            if assessment_grader is None:
                grade = {
                    "status": "NOT_GRADED",
                    "reason": "No verified assessment grader is configured.",
                }
            else:
                grade = assessment_grader(lesson, req.answer)
                if not isinstance(grade, dict) or grade.get("status") not in {
                    "PASS",
                    "FAIL",
                    "REVIEW",
                }:
                    raise HTTPException(
                        status_code=503,
                        detail="Assessment grader returned an invalid evidence result.",
                    )
            db.execute(
                "INSERT INTO dual_teacher_submissions VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(tenant_id,lesson_id,student_id) DO UPDATE SET "
                "answer=excluded.answer,grade_json=excluded.grade_json,submitted_at=excluded.submitted_at",
                (
                    principal.tenant_id,
                    lesson_id,
                    principal.user_id,
                    req.answer,
                    json.dumps(grade, sort_keys=True),
                    time.time(),
                ),
            )
        return {"lesson_id": lesson_id, "grade": grade}

    @router.get("/progress")
    def progress(principal: AuthenticatedPrincipal = Depends(principal_dependency)):
        with connect() as db:
            lessons = db.execute(
                "SELECT lesson_id,educator_id,assigned_students_json FROM dual_teacher_lessons WHERE tenant_id=?",
                (principal.tenant_id,),
            ).fetchall()
            submissions = db.execute(
                "SELECT lesson_id,grade_json,submitted_at FROM dual_teacher_submissions "
                "WHERE tenant_id=? AND student_id=?",
                (principal.tenant_id, principal.user_id),
            ).fetchall()
        assigned = [
            row["lesson_id"]
            for row in lessons
            if row["educator_id"] == principal.user_id
            or principal.user_id in json.loads(row["assigned_students_json"])
        ]
        by_id = {
            row["lesson_id"]: {
                "grade": json.loads(row["grade_json"]),
                "submitted_at": row["submitted_at"],
            }
            for row in submissions
        }
        return {
            "assigned_count": len(assigned),
            "submitted_count": len(set(assigned) & by_id.keys()),
            "submissions": [
                dict(lesson_id=k, **v) for k, v in by_id.items() if k in assigned
            ],
        }

    @router.post("/voice/enroll", status_code=201)
    def enroll_voice(
        req: VoiceEnrollmentRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        store: ConsentPolicyStore = Depends(consent_store_dependency),
        studio: VoiceStudio = Depends(voice_studio_dependency),
    ):
        try:
            reference_audio = base64.b64decode(
                req.reference_audio_base64, validate=True
            )
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(
                status_code=422, detail="Reference audio must be valid base64."
            ) from exc
        if not reference_audio or len(reference_audio) > 15_000_000:
            raise HTTPException(
                status_code=413,
                detail="Reference audio must be between 1 byte and 15 MB.",
            )
        if bool(req.allowed_channels) != bool(req.allowed_territories):
            raise HTTPException(
                status_code=422,
                detail="Commercial channels and territories must be supplied together.",
            )
        digest = hashlib.sha256(reference_audio).hexdigest()
        consent_id = None
        try:
            consent_id = store.create_self_consent(
                tenant_id=principal.tenant_id,
                authenticated_subject_id=principal.user_id,
                asset_id=req.asset_id,
                modality="voice",
                allowed_purposes=["persona", "creator_video", "social", "commercials"],
                allowed_operations=["enroll", "generate"],
                commercial_permitted=req.commercial_use,
                consent_attestation=req.consent_attestation,
                allowed_channels=req.allowed_channels,
                allowed_territories=req.allowed_territories,
                attribution_required=True,
                allow_sublicensing=False,
                synthetic_disclosure_required=True,
                asset_sha256=digest,
                asset_name=req.asset_name,
            )
            report = studio.enroll_reference(
                tenant_id=principal.tenant_id,
                authenticated_owner_id=principal.user_id,
                voice_asset_id=req.asset_id,
                reference_audio=reference_audio,
                purpose="persona",
                asset_name=req.asset_name,
            )
        except Exception as exc:
            if consent_id is not None:
                try:
                    store.revoke(
                        tenant_id=principal.tenant_id,
                        authenticated_actor_id=principal.user_id,
                        asset_id=req.asset_id,
                    )
                except Exception as revoke_exc:
                    raise HTTPException(
                        status_code=503,
                        detail="Voice enrollment failed and consent cleanup could not be verified; asset generation remains blocked.",
                    ) from revoke_exc
            raise HTTPException(
                status_code=422,
                detail=f"Voice enrollment was denied: {type(exc).__name__}",
            ) from exc
        return {
            "asset_id": req.asset_id,
            "consent_id": consent_id,
            "asset_sha256": digest,
            "status": "ENROLLED",
            "sample_rate": report.sample_rate,
            "duration_seconds": report.duration_seconds,
            "channels": report.channels,
            "commercial_permitted": req.commercial_use,
        }

    @router.get("/media/health")
    def media_health(
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        studio: VoiceStudio = Depends(voice_studio_dependency),
    ):
        engine = studio.engine
        load = getattr(engine, "load", None)
        if not callable(load):
            raise HTTPException(
                status_code=503,
                detail="Configured speech engine does not expose a load/health operation.",
            )
        try:
            load()
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Speech model failed its load check: {type(exc).__name__}",
            ) from exc
        return {
            "status": "MODEL_LOADED",
            "model_id": engine.model_id,
            "tenant_id": principal.tenant_id,
        }

    @router.post("/voice/synthesize")
    def synthesize_voice(
        req: VoiceRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        studio: VoiceStudio = Depends(voice_studio_dependency),
    ):
        if req.commercial_use and (not req.channel or not req.territory):
            raise HTTPException(
                status_code=422,
                detail="Commercial voice use requires an authorized channel and territory.",
            )
        try:
            generated = studio.synthesize(
                tenant_id=principal.tenant_id,
                authenticated_requester_id=principal.user_id,
                voice_asset_id=req.asset_id,
                text=req.text,
                purpose=req.purpose,
                require_commercial=req.commercial_use,
                asset_name=req.asset_name,
                reference_text=req.reference_text,
                channel=req.channel,
                territory=req.territory,
                synthetic_disclosure_text=req.synthetic_disclosure_text,
                attribution_text=req.attribution_text,
            )
        except ConsentPolicyError as exc:
            raise HTTPException(
                status_code=403,
                detail="Voice consent does not authorize this operation.",
            ) from exc
        except (VoiceStudioError, ValueError, RuntimeError) as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Voice backend unavailable or output invalid: {type(exc).__name__}",
            ) from exc
        return {
            "sha256": generated.sha256,
            "sample_rate": generated.sample_rate,
            "channels": generated.channels,
            "duration_seconds": generated.duration_seconds,
            "model_id": generated.model_id,
            "audio_base64": base64.b64encode(generated.audio).decode("ascii"),
            "synthetic_disclosure": req.synthetic_disclosure_text,
            "attribution": req.attribution_text,
        }

    @router.post("/consent/{asset_id}/revoke")
    def revoke_consent(
        asset_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        store: ConsentPolicyStore = Depends(consent_store_dependency),
    ):
        # ConsentPolicyStore derives ownership from its signed ledger and the
        # authenticated principal; no owner ID is accepted from the client.
        store.revoke(
            tenant_id=principal.tenant_id,
            authenticated_actor_id=principal.user_id,
            asset_id=asset_id,
        )
        return {"asset_id": asset_id, "status": "REVOKED"}

    return router
