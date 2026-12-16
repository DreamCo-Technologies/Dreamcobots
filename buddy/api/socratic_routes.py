"""Authenticated route factory for the Socratic tutor.

The host must inject a trusted principal, role checker, engine and grader. No
student ID, tenant ID, correctness flag, or answer key is accepted from clients.
"""
from __future__ import annotations

from typing import Callable
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from buddy.teaching.socratic_tutor_engine import Grade, SocraticTutorEngine


class StartSessionRequest(BaseModel):
    course_id: str = Field(min_length=1, max_length=128)
    topic_name: str = Field(min_length=1, max_length=256)
    diagnostic_question: str = Field(min_length=1, max_length=4000)
    expected_answer_key: str = Field(min_length=1, max_length=4000)
    progressive_hints: list[str] = Field(min_length=1, max_length=3)
    followup_question: str = Field(min_length=1, max_length=4000)
    followup_answer_key: str = Field(min_length=1, max_length=4000)


class AttemptRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=96)
    student_answer: str = Field(min_length=1, max_length=12000)


class EvaluateRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=96)
    confidence_rating: int = Field(ge=1, le=5)
    self_verification_note: str = Field(min_length=1, max_length=4000)


class IngestNoteRequest(BaseModel):
    course_id: str = Field(min_length=1, max_length=128)
    topic_name: str = Field(min_length=1, max_length=256)
    content: str = Field(min_length=1, max_length=2_000_000)
    source_ref: str = Field(min_length=1, max_length=1024)


def create_socratic_tutor_router(*, principal_dependency: Callable,
                                 engine_dependency: Callable,
                                 grader_dependency: Callable,
                                 educator_authorizer: Callable) -> APIRouter:
    router = APIRouter(prefix="/api/v1/tutor", tags=["Socratic Tutor"])

    @router.post("/student/session/start")
    def start(req: StartSessionRequest, principal=Depends(principal_dependency),
              engine: SocraticTutorEngine = Depends(engine_dependency)):
        return engine.start_session(tenant_id=principal.tenant_id, student_id=principal.user_id,
            **req.model_dump())

    @router.post("/student/session/attempt")
    def attempt(req: AttemptRequest, principal=Depends(principal_dependency),
                engine: SocraticTutorEngine = Depends(engine_dependency)):
        try:
            return engine.submit_attempt(tenant_id=principal.tenant_id, student_id=principal.user_id,
                session_id=req.session_id, answer=req.student_answer)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Session not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/student/session/evaluate")
    def evaluate(req: EvaluateRequest, principal=Depends(principal_dependency),
                 engine: SocraticTutorEngine = Depends(engine_dependency),
                 grader: Callable[[str, str, str], Grade] = Depends(grader_dependency)):
        try:
            return engine.evaluate(tenant_id=principal.tenant_id, student_id=principal.user_id,
                session_id=req.session_id, confidence=req.confidence_rating,
                self_verification=req.self_verification_note, grader=grader)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Session not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/educator/notes")
    def ingest(req: IngestNoteRequest, principal=Depends(principal_dependency),
               engine: SocraticTutorEngine = Depends(engine_dependency),
               _: None = Depends(educator_authorizer)):
        try:
            skill_id = engine.ingest_course_note(tenant_id=principal.tenant_id,
                student_id=principal.user_id, **req.model_dump())
            return {"status": "INGESTED", "skill_id": skill_id}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/educator/review-queue/{course_id}")
    def review_queue(course_id: str, limit: int = 3, principal=Depends(principal_dependency),
                     engine: SocraticTutorEngine = Depends(engine_dependency),
                     _: None = Depends(educator_authorizer)):
        try:
            return {"course_id": course_id, "review_topics": engine.review_queue(
                tenant_id=principal.tenant_id, student_id=principal.user_id,
                course_id=course_id, limit=limit)}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router
