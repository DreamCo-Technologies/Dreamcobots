"""Ensure the public Buddy capabilities page mounts the shared website controls."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"


def test_buddy_capabilities_page_mounts_shared_navigation_and_desk_controls():
    page = (WEBSITE / "buddy-capabilities.html").read_text(encoding="utf-8")
    assert '<div id="nav-placeholder"></div>' in page
    assert '<div id="desk-header"></div>' in page
    assert '<script src="nav.js" defer></script>' in page
    assert '<script src="desk-chrome.js" defer></script>' in page
    assert (WEBSITE / "nav.js").is_file()
    chrome = (WEBSITE / "desk-chrome.js").read_text(encoding="utf-8")
    assert "repository-actions.js" in chrome
    assert "DOMContentLoaded" in chrome
    assert "document.querySelector" not in chrome or "document.scripts" in chrome
    assert '<script src="nav.js" defer></script>' in page
    assert '<script src="desk-chrome.js" defer></script>' in page
