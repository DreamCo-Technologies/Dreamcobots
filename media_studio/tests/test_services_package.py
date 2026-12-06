from __future__ import annotations


def test_voice_studio_service_package_is_importable():
    import services
    from services.voice_studio import VoiceStudio

    assert services.__doc__
    assert callable(VoiceStudio)
