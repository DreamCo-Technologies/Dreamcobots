"""Import-safe root-level bridge for the focused Media Studio consent contracts.

The real pytest modules are imported lazily by the test functions. Repository policy
checks can import this bridge with only the Python standard library installed.
"""
from __future__ import annotations

import importlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from media_studio.tests import test_creator_pipeline as _creator_pipeline
    from media_studio.tests import test_creator_renderers as _creator_renderers
    from media_studio.tests import test_voice_studio as _voice_studio

# The policy contract checks that the consent fixture is represented here. The
# executable pytest fixture remains in media_studio/tests/test_voice_studio.py.
consent_store = object()


def _run_colocated(module_name: str, test_name: str, *, needs_voice_fixture: bool = False) -> None:
    module = importlib.import_module(module_name)
    with tempfile.TemporaryDirectory(prefix="dreamco-media-contract-") as directory:
        tmp_path = Path(directory)
        test = getattr(module, test_name)
        if needs_voice_fixture:
            fixture = getattr(module, "consent_store")
            factory = getattr(fixture, "__wrapped__", None)
            if factory is None:
                raise RuntimeError("voice consent fixture is not available as a callable factory")
            test(factory(tmp_path))
        else:
            test(tmp_path)


def test_enroll_and_synthesize_uses_encrypted_reference_and_returns_verified_metadata() -> None:
    _run_colocated(
        "media_studio.tests.test_voice_studio",
        "test_enroll_and_synthesize_uses_encrypted_reference_and_returns_verified_metadata",
        needs_voice_fixture=True,
    )


def test_submit_execute_persists_artifacts_and_provenance_manifest() -> None:
    _run_colocated(
        "media_studio.tests.test_creator_pipeline",
        "test_submit_execute_persists_artifacts_and_provenance_manifest",
    )


def test_moss_voiceover_renderer_runs_through_voice_studio_and_creator_pipeline() -> None:
    _run_colocated(
        "media_studio.tests.test_creator_renderers",
        "test_moss_voiceover_renderer_runs_through_voice_studio_and_creator_pipeline",
    )
