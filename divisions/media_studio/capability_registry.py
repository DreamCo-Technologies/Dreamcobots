from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HollywoodCapability:
    capability_id: int
    division: str
    section: str
    name: str
    goal: str
    requires_consent_check: bool = True


def build_capability_catalog():
    result = {}
    for row in (
        Path(__file__).with_name("catalog.txt").read_text(encoding="utf8").splitlines()
    ):
        left, right = row.split(" | ")
        if left.startswith("# "):
            division, section = left[2:], right
        else:
            i = len(result) + 1
            result[i] = HollywoodCapability(i, division, section, left, right)
    if len(result) != 200 or len({item.name for item in result.values()}) != 200:
        raise ValueError("Invalid studio catalog")
    return result
