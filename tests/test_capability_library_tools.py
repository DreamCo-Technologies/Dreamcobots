"""Project stack selection tests for tool-category technologies."""
from __future__ import annotations

from pathlib import Path

from buddy.knowledge.capability_library import CapabilityLibrary, TechnologyProfile


def make_profile(tech_id: str, category: str, name: str, description: str, compatible_with: list[str]) -> TechnologyProfile:
    return TechnologyProfile(
        tech_id=tech_id,
        name=name,
        category=category,
        description=description,
        human_use_cases=["backend development", "automated testing"],
        buildable_software=["backend service", "test suite"],
        compatible_with=compatible_with,
        strengths=["reliable"],
        weaknesses=["requires configuration"],
        performance_notes="Measure on the target workload.",
        security_notes="Pin versions and review advisories.",
        dependencies=[],
        license_spdx="MIT",
        learning_difficulty="beginner",
        install_command="See official installation documentation.",
        hardware_requirements="Standard development machine.",
        cost_model="Free",
        alternatives=[],
        official_docs_url="https://example.org/docs",
        examples=["sample project"],
        offline_capable=True,
        tags=["python", "backend", "testing"],
        supported_platforms=["linux"],
        min_ram_gb=1.0,
    )


def test_project_stack_includes_compatible_tool_recommendations(tmp_path: Path) -> None:
    library = CapabilityLibrary(tmp_path / "capabilities.sqlite3", evidence_root=tmp_path)
    library.register_technology(make_profile(
        "lang-python", "language", "Python", "Python programming language for backend APIs", []
    ))
    library.register_technology(make_profile(
        "fw-fastapi", "framework", "FastAPI", "Python backend API framework", ["Python"]
    ))
    library.register_technology(make_profile(
        "db-sqlite", "database", "SQLite", "Local SQL database for Python applications", ["Python"]
    ))
    library.register_technology(make_profile(
        "tool-pytest", "tool", "pytest", "Python automated testing tool and test runner", ["Python"]
    ))

    result = library.match_project_stack(
        project_brief="Build a Python backend API with SQLite and pytest automated test runner"
    )

    assert result["recommended_stack"]["language"]["profile"]["tech_id"] == "lang-python"
    assert result["recommended_stack"]["framework"]["profile"]["tech_id"] == "fw-fastapi"
    assert result["recommended_stack"]["database"]["profile"]["tech_id"] == "db-sqlite"
    assert result["recommended_stack"]["tools"][0]["profile"]["tech_id"] == "tool-pytest"
    assert result["stack_complete"] is True
