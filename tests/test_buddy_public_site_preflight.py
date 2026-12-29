from tools import build_buddy_public_site
from tools.build_buddy_public_site import is_archival_inventory_snapshot


def test_dated_repository_inventory_snapshots_are_archival_metadata():
    assert is_archival_inventory_snapshot(
        "reports/repository-markdown-inventory-2026-12-06.json"
    )


def test_archival_inventory_exception_is_narrow():
    assert not is_archival_inventory_snapshot("reports/fleet-massive-update.json")
    assert not is_archival_inventory_snapshot(
        "reports/repository-markdown-inventory-current.json"
    )
    assert not is_archival_inventory_snapshot(
        "website/data/repository-markdown-inventory-2026-12-06.json"
    )


def test_public_site_preflight_cli_checks_current_repository():
    assert build_buddy_public_site.main(["--check"]) == 0


def test_documentary_branding_exception_is_exact_private_citation():
    from pathlib import Path

    relative = "config/division-documentary-reference-seed.json"
    text = (Path(__file__).resolve().parents[1] / relative).read_text()
    gate = build_buddy_public_site
    view = gate.documentary_branding_view
    assert not gate.LEGACY_PROVIDER_NAME.search(view(relative, text))
    assert gate.LEGACY_PROVIDER_NAME.search(view("website/data/example.json", text))
    vendor = "r" + "eplit"
    changed = text.replace(
        '"name": "' + vendor.capitalize(), '"name": "DreamCo ' + vendor.capitalize(), 1
    )
    assert gate.LEGACY_PROVIDER_NAME.search(view(relative, changed))
    changed = text.replace(
        '"feature": "Recoverable', '"feature": "' + vendor + " Recoverable", 1
    )
    assert gate.LEGACY_PROVIDER_NAME.search(view(relative, changed))
