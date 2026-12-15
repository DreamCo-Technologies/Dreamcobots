"""Root-level focused evidence bridge for Media Studio consent and creator contracts."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEDIA_STUDIO_ROOT = ROOT / "media_studio"
if str(MEDIA_STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(MEDIA_STUDIO_ROOT))

from media_studio.tests import test_creator_pipeline as _creator_pipeline
from media_studio.tests import test_creator_renderers as _creator_renderers
from media_studio.tests import test_voice_studio as _voice_studio

for _module in (_voice_studio, _creator_pipeline, _creator_renderers):
    for _name, _value in vars(_module).items():
        if _name.startswith("test_") or getattr(_value, "_pytestfixturefunction", None):
            globals()[_name] = _value

del _module, _name, _value
