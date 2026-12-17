import pytest

from buddy.api.advisory_router import create_advisory_router
from buddy.api.funding_router import create_funding_router


def _principal():
    return None


def test_factories_require_injected_identity_dependency():
    with pytest.raises(ValueError):
        create_advisory_router(principal_dependency=None)
    with pytest.raises(ValueError):
        create_funding_router(principal_dependency=None)


def test_factories_create_only_authenticated_routes():
    advisory_router = create_advisory_router(
        principal_dependency=_principal,
    )
    funding_router = create_funding_router(
        principal_dependency=_principal,
    )
    assert {route.path for route in advisory_router.routes} == {
        "/api/buddy/advisory/domains",
        "/api/buddy/advisory/domains/{domain}",
        "/api/buddy/advisory/execute",
        "/api/buddy/advisory/documents/build",
        "/api/buddy/advisory/documents/docx",
    }
    assert {route.path for route in funding_router.routes} == {
        "/api/buddy/funding/catalog",
        "/api/buddy/funding/match",
        "/api/buddy/funding/calculate-cost",
        "/api/buddy/funding/calculate-factor-cost",
        "/api/buddy/funding/calculate-equity-dilution",
        "/api/buddy/funding/resources/search",
        "/api/buddy/funding/proposals/draft",
    }
    assert all(
        route.dependant.dependencies
        for route in advisory_router.routes + funding_router.routes
    )
