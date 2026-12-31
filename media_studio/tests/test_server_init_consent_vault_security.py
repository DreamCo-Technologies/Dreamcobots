from __future__ import annotations

import importlib


def test_media_studio_server_package_exports_the_api_module():
    module = importlib.import_module("media_studio.server.app")
    assert callable(module.create_app)
    assert module.app.title == "DreamCo Media Studio Consent API"
