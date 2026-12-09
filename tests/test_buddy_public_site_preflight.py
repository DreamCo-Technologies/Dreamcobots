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
