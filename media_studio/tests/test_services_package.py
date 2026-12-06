from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_voice_studio_service_package_is_importable():
    import services
    from services.voice_studio import VoiceStudio

    assert services.__doc__
    assert callable(VoiceStudio)
