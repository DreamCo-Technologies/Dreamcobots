"""TRIZ-inspired invention framing and prior-art query preparation.

This is a transparent heuristic prompt builder, not a complete TRIZ contradiction
matrix and not a patentability determination.
"""
from __future__ import annotations

from typing import Any


PRINCIPLES = {
    "segmentation": {"id": 1, "prompt": "Can the system or object be divided into independent modules?"},
    "taking_out": {"id": 2, "prompt": "Can the interfering part or property be isolated or removed?"},
    "local_quality": {"id": 3, "prompt": "Can different regions or components be optimized for different conditions?"},
    "merging": {"id": 5, "prompt": "Can related operations, components or functions be combined?"},
    "preliminary_action": {"id": 10, "prompt": "Can a required action be performed in advance?"},
    "dynamics": {"id": 15, "prompt": "Can a fixed system become adjustable or adaptive?"},
    "periodic_action": {"id": 19, "prompt": "Can continuous action become periodic or pulsed?"},
    "feedback": {"id": 23, "prompt": "Can feedback improve control or adaptation?"},
    "intermediary": {"id": 24, "prompt": "Can an intermediate carrier or process improve the interaction?"},
    "parameter_change": {"id": 35, "prompt": "Can a physical or operating parameter be changed?"},
}


class TRIZInventor:
    def frame(self, problem: str, *, improving: str, worsening: str,
              principles: list[str] | None = None) -> dict[str, Any]:
        for name, value in (("problem", problem), ("improving", improving), ("worsening", worsening)):
            if not isinstance(value, str) or not value.strip() or len(value) > 1000:
                raise ValueError(f"{name} must contain 1 to 1000 characters")
        selected = principles or list(PRINCIPLES)
        if not isinstance(selected, list) or not selected or any(key not in PRINCIPLES for key in selected):
            raise ValueError("principles must be a non-empty list of known heuristic keys")
        return {
            "status": "INVENTION_FRAMING_ONLY",
            "problem": problem,
            "improving_parameter": improving,
            "worsening_parameter": worsening,
            "principle_prompts": [{"key": key, **PRINCIPLES[key]} for key in selected],
            "prior_art_queries": [
                " ".join((problem, improving, worsening)),
                " ".join((problem, "mechanism", improving)),
                " ".join((problem, "tradeoff", worsening)),
            ],
            "novelty_established": False,
            "patentability_opinion": False,
            "next_steps": ["search relevant patent and non-patent literature",
                           "document closest prior art and claim limitations",
                           "create CAD or simulation test plan",
                           "obtain qualified patent counsel review before filing"],
        }
