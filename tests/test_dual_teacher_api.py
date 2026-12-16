from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from buddy.teaching.dual_teacher_api import create_dual_teacher_router
from buddy.teaching.dual_teacher_runtime import DualTeacherPrincipal
from buddy.teaching.dual_teacher_studio import DualTeacherEngine


def test_dual_teacher_api_scopes_lessons_to_tenant_and_assignment(tmp_path):
    current = {"principal": DualTeacherPrincipal("tenant-a", "educator-1", ("educator",))}
    def principal_dependency():
        return current["principal"]
    engine = DualTeacherEngine(db_path=tmp_path / "engine.db", output_dir=tmp_path / "media")

    def engine_dependency():
        return engine

    def unavailable_dependency():
        raise RuntimeError("not used in this test")

    app = FastAPI()
    app.include_router(create_dual_teacher_router(
        principal_dependency=principal_dependency,
        engine_dependency=engine_dependency,
        consent_store_dependency=unavailable_dependency,
        voice_studio_dependency=unavailable_dependency,
        database_path=tmp_path / "api.db",
        educator_authorizer=lambda principal: "educator" in principal.roles,
        student_membership_verifier=lambda tenant_id, student_id: tenant_id == "tenant-a" and student_id == "student-1",
    ))
    app.dependency_overrides[principal_dependency] = principal_dependency
    client = TestClient(app)

    created = client.post("/api/dual-teacher/lessons", json={
        "topic": "HTTP request lifecycle",
        "audience": "human",
        "human_script": "A request is received, routed, handled, and returned.",
        "human_hints": ["Inspect the URL.", "Inspect the method.", "Trace the handler."],
        "assigned_student_ids": ["student-1"],
    })
    assert created.status_code == 201
    lesson_id = created.json()["lesson"]["lesson_id"]

    current["principal"] = DualTeacherPrincipal("tenant-a", "student-1", ("student",))
    visible = client.get("/api/dual-teacher/lessons")
    assert visible.status_code == 200
    assert [row["lesson"]["lesson_id"] for row in visible.json()["lessons"]] == [lesson_id]
    student_payload = visible.json()["lessons"][0]["lesson"]
    assert "model_training_prompt" not in student_payload
    assert "model_target_completion" not in student_payload
    assert "verification_test_code" not in student_payload

    submitted = client.post(
        f"/api/dual-teacher/lessons/{lesson_id}/submit",
        json={"answer": "The router sends the request to its handler."},
    )
    assert submitted.status_code == 200
    assert submitted.json()["grade"]["status"] == "NOT_GRADED"

    current["principal"] = DualTeacherPrincipal("tenant-b", "student-2", ("student",))
    hidden = client.get(f"/api/dual-teacher/lessons/{lesson_id}")
    assert hidden.status_code == 404


def test_dual_teacher_api_rejects_non_educator_lesson_creation(tmp_path):
    principal = DualTeacherPrincipal("tenant-a", "student-1", ("student",))
    def principal_dependency():
        return principal
    engine = DualTeacherEngine(db_path=tmp_path / "engine.db", output_dir=tmp_path / "media")
    app = FastAPI()
    app.include_router(create_dual_teacher_router(
        principal_dependency=principal_dependency,
        engine_dependency=lambda: engine,
        consent_store_dependency=lambda: None,
        voice_studio_dependency=lambda: None,
        database_path=tmp_path / "api.db",
        educator_authorizer=lambda value: "educator" in value.roles,
    ))
    response = TestClient(app).post("/api/dual-teacher/lessons", json={
        "topic": "Access control",
        "audience": "human",
        "human_script": "Role-based access control.",
        "human_hints": ["One", "Two", "Three"],
    })
    assert response.status_code == 403
