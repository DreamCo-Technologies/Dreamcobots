"""Local, deterministic NPC personality, needs and social relationships.

Players choose behavioral settings, not demographic attributes. NPCs make
scripted decisions from those settings and current simulation state. No model
training, legal enforcement, real-world actions or external services occur here.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field

TRAIT_CATALOG: dict[str, str] = {
    "openness": "Preference for unfamiliar activities and places.",
    "conscientiousness": "Preference for completing planned tasks.",
    "sociability": "Preference for conversations and companionship.",
    "cooperativeness": "Preference for helping and collaborating.",
    "resilience": "Recovery from frustrating social encounters.",
    "ambition": "Preference for work and task progress.",
    "curiosity": "Preference for studying and exploring.",
    "patience": "Preference for reflection and calm disagreement.",
}
DEFAULT_TRAITS = {name: 50 for name in TRAIT_CATALOG}

# In-game only. These aren't physical, clinical or psychological measurements.
NEED_KEYS = ("energy", "satiety", "social", "confidence")
ACTIONS = (
    "rest",
    "eat",
    "study",
    "work",
    "explore",
    "socialize",
    "help",
    "reflect",
    "wait",
)
CONTEXT_FLAGS = {
    "rest_available": True,
    "food_available": True,
    "study_available": True,
    "work_available": True,
    "explore_available": True,
    "social_available": True,
    "help_available": True,
}
SOCIAL_ACTIONS = ("greet", "chat", "help", "disagree", "apologize", "encourage")
MAX_NPCS = 128
MAX_MEMORY = 32
MAX_PROGRESS = 1_000_000
ID = re.compile(r"^[A-Za-z0-9_-]{1,48}$")


def trait_catalog() -> dict:
    """Return a fresh JSON-safe description of the supported player controls."""
    return {
        "traits": [
            {"id": key, "description": desc, "min": 0, "max": 100, "default": 50}
            for key, desc in TRAIT_CATALOG.items()
        ],
        "actions": list(ACTIONS),
        "social_actions": list(SOCIAL_ACTIONS),
        "context_flags": dict(CONTEXT_FLAGS),
        "scope": "scripted_local_simulation",
        "learning": False,
    }


def _bounded(value: int) -> int:
    return max(0, min(100, value))


def _valid_id(value: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError(
            "NPC ID must be 1–48 ASCII letters, digits, underscores or hyphens."
        )
    return value


def _valid_name(value: str) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 48
        or not value.strip()
        or any(unicodedata.category(c).startswith("C") for c in value)
    ):
        raise ValueError("NPC name must be 1–48 visible characters.")
    return value.strip()


def _validated_traits(
    partial: Mapping[str, int] | None, current: Mapping[str, int]
) -> dict[str, int]:
    if partial is None:
        return dict(current)
    if not isinstance(partial, Mapping) or any(
        key not in TRAIT_CATALOG or type(value) is not int or not 0 <= value <= 100
        for key, value in partial.items()
    ):
        raise ValueError("Traits must map supported IDs to integer scores 0–100.")
    return {**current, **partial}


@dataclass
class _NPC:
    npc_id: str
    name: str
    traits: dict[str, int]
    needs: dict[str, int] = field(
        default_factory=lambda: {
            "energy": 85,
            "satiety": 85,
            "social": 60,
            "confidence": 70,
        }
    )
    completed_tasks: int = 0
    practice_points: int = 0
    memory: list[dict] = field(default_factory=list)


class NPCSimulation:
    """Small in-memory world instance. Keep one instance per authorized game save.

    All mutations are explicit. Calls are deterministic and synchronous; a caller
    serving concurrent requests must serialize them. Context is an observation
    of the game world, not a trusted statement of law or physical safety.
    """

    def __init__(self, max_npcs: int = MAX_NPCS):
        if type(max_npcs) is not int or not 1 <= max_npcs <= MAX_NPCS:
            raise ValueError(f"NPC limit must be an integer from 1 to {MAX_NPCS}.")
        self._limit = max_npcs
        self._npcs: dict[str, _NPC] = {}
        self._trust: dict[tuple[str, str], int] = {}
        self._sequence = 0

    def _get(self, npc_id: str) -> _NPC:
        _valid_id(npc_id)
        if npc_id not in self._npcs:
            raise ValueError("NPC does not exist.")
        return self._npcs[npc_id]

    def create_npc(
        self, npc_id: str, name: str, traits: Mapping[str, int] | None = None
    ) -> dict:
        """Add a distinct NPC with explicitly user-chosen bounded trait scores."""
        _valid_id(npc_id)
        name = _valid_name(name)
        scores = _validated_traits(traits, DEFAULT_TRAITS)
        if npc_id in self._npcs:
            raise ValueError("NPC ID already exists.")
        if len(self._npcs) >= self._limit:
            raise ValueError("NPC world capacity reached.")
        self._npcs[npc_id] = _NPC(npc_id, name, scores)
        return self.snapshot(npc_id)

    def update_traits(self, npc_id: str, traits: Mapping[str, int]) -> dict:
        """Partial update; all earlier settings and game state are preserved."""
        npc = self._get(npc_id)
        if traits is None:
            raise ValueError("Trait settings are required.")
        revised = _validated_traits(traits, npc.traits)
        changed = sorted(key for key in revised if revised[key] != npc.traits[key])
        npc.traits = revised
        if changed:
            self._sequence += 1
            self._remember(npc, {"type": "traits_updated", "changed_traits": changed})
        return self.snapshot(npc_id)

    def _remember(self, npc: _NPC, entry: dict) -> None:
        npc.memory.append({"sequence": self._sequence, **entry})
        npc.memory[:] = npc.memory[-MAX_MEMORY:]

    def _adjust(self, npc: _NPC, **delta: int) -> None:
        for key, amount in delta.items():
            npc.needs[key] = _bounded(npc.needs[key] + amount)

    def _progress(self, npc: _NPC, task: int = 0, practice: int = 0) -> None:
        npc.completed_tasks = min(MAX_PROGRESS, npc.completed_tasks + task)
        npc.practice_points = min(MAX_PROGRESS, npc.practice_points + practice)

    def _relationship(self, actor: str, target: str) -> int:
        return self._trust.get((actor, target), 50)

    def _social(self, actor: _NPC, target: _NPC, action: str) -> dict:
        before = {
            "actor_toward_target": self._relationship(actor.npc_id, target.npc_id),
            "target_toward_actor": self._relationship(target.npc_id, actor.npc_id),
        }
        # The target's personality affects how the same event is experienced.
        at, tt = actor.traits, target.traits
        if action == "greet":
            actor_change = 2 + at["sociability"] // 34
            target_change = 2 + tt["sociability"] // 34
            self._adjust(actor, social=7)
            self._adjust(target, social=6)
        elif action == "chat":
            actor_change = 3 + at["sociability"] // 20
            target_change = 2 + tt["sociability"] // 20
            self._adjust(actor, social=17, energy=-4)
            self._adjust(target, social=13, energy=-2)
        elif action == "help":
            actor_change = 3 + at["cooperativeness"] // 20
            target_change = 5 + tt["cooperativeness"] // 20
            self._adjust(actor, social=8, confidence=5, energy=-7)
            self._adjust(target, confidence=8, social=6)
        elif action == "disagree":
            actor_change = -max(1, 8 - at["patience"] // 15)
            target_change = -max(1, 10 - tt["patience"] // 12)
            self._adjust(actor, confidence=-max(1, 6 - at["resilience"] // 20))
            self._adjust(target, confidence=-max(1, 8 - tt["resilience"] // 16))
        elif action == "apologize":
            actor_change = 2 + at["cooperativeness"] // 20
            target_change = 2 + tt["patience"] // 15
            self._adjust(actor, confidence=2)
            self._adjust(target, confidence=3)
        else:  # encourage
            actor_change = 2 + at["cooperativeness"] // 34
            target_change = 4 + tt["sociability"] // 25
            self._adjust(actor, social=4)
            self._adjust(target, confidence=8, social=5)

        after = {
            "actor_toward_target": _bounded(
                before["actor_toward_target"] + actor_change
            ),
            "target_toward_actor": _bounded(
                before["target_toward_actor"] + target_change
            ),
        }
        self._trust[(actor.npc_id, target.npc_id)] = after["actor_toward_target"]
        self._trust[(target.npc_id, actor.npc_id)] = after["target_toward_actor"]
        self._remember(
            actor,
            {
                "type": "interaction",
                "action": action,
                "peer_id": target.npc_id,
                "trust": after["actor_toward_target"],
            },
        )
        self._remember(
            target,
            {
                "type": "interaction",
                "action": action,
                "peer_id": actor.npc_id,
                "trust": after["target_toward_actor"],
            },
        )
        return {"action": action, "trust_before": before, "trust_after": after}

    def interact(self, source_id: str, target_id: str, action: str) -> dict:
        actor, target = self._get(source_id), self._get(target_id)
        if source_id == target_id or action not in SOCIAL_ACTIONS:
            raise ValueError("Choose a different NPC and a supported social action.")
        self._sequence += 1
        event = self._social(actor, target, action)
        return {
            "sequence": self._sequence,
            "source_id": source_id,
            "target_id": target_id,
            **event,
            "actor": self.snapshot(source_id),
            "target": self.snapshot(target_id),
        }

    def _context(
        self, npc_id: str, context: Mapping | None
    ) -> tuple[dict, _NPC | None, set[str]]:
        if context is None:
            context = {}
        if not isinstance(context, Mapping) or any(
            key not in CONTEXT_FLAGS and key not in ("peer_id", "allowed_actions")
            for key in context
        ):
            raise ValueError("Unknown game context setting.")
        flags = dict(CONTEXT_FLAGS)
        for flag in CONTEXT_FLAGS:
            if flag in context:
                if type(context[flag]) is not bool:
                    raise ValueError("Context availability flags must be booleans.")
                flags[flag] = context[flag]
        peer_id = context.get("peer_id")
        peer = None if peer_id is None else self._get(peer_id)
        if peer is not None and peer.npc_id == npc_id:
            raise ValueError("A social peer must be a different NPC.")
        available = context.get("allowed_actions", list(ACTIONS))
        if (
            not isinstance(available, (list, tuple))
            or len(available) > len(ACTIONS)
            or any(not isinstance(a, str) or a not in ACTIONS for a in available)
            or len(set(available)) != len(available)
        ):
            raise ValueError(
                "Allowed actions must be unique supported game action IDs."
            )
        return flags, peer, set(available) | {"wait"}

    def tick(self, npc_id: str, context: Mapping | None = None) -> dict:
        """Advance one virtual routine step and explain the chosen action.

        An integration may restrict allowed actions based on its own game rules.
        This class does not independently verify eligibility under real law.
        """
        npc = self._get(npc_id)
        flags, peer, allowed = self._context(npc_id, context)
        n, t = npc.needs, npc.traits
        before = dict(n)
        trust = self._relationship(npc_id, peer.npc_id) if peer else 50
        scores = {
            "rest": 2 * (100 - n["energy"]) - 28,
            "eat": 2 * (100 - n["satiety"]) - 28,
            "study": (t["conscientiousness"] + t["curiosity"] + t["ambition"]) // 3
            - 20,
            "work": (t["ambition"] * 2 + t["conscientiousness"]) // 3 - 20,
            "explore": (t["openness"] * 2 + t["curiosity"]) // 3 - 20,
            "socialize": (t["sociability"] * 2 + (100 - n["social"]) + trust) // 4 - 12,
            "help": (t["cooperativeness"] * 2 + t["patience"] + trust) // 4 - 12,
            "reflect": (t["patience"] * 2 + t["resilience"] + 100 - n["confidence"])
            // 4
            - 15,
            "wait": -50,
        }
        available = {
            "rest": flags["rest_available"],
            "eat": flags["food_available"],
            "study": flags["study_available"],
            "work": flags["work_available"],
            "explore": flags["explore_available"],
            "socialize": flags["social_available"] and peer is not None,
            "help": flags["help_available"] and peer is not None,
            "reflect": True,
            "wait": True,
        }
        # Exhaustion/hunger limit effort, but idle is always possible.
        if n["energy"] < 15 or n["satiety"] < 15:
            for action in ("study", "work", "explore", "socialize", "help"):
                available[action] = False
        candidates = {a: scores[a] for a in ACTIONS if available[a] and a in allowed}
        # Fixed action order is the documented tie-breaker, independent of hash/RNG.
        chosen = max(candidates, key=candidates.get)
        self._sequence += 1
        self._adjust(npc, energy=-2, satiety=-4, social=-2)
        social_event = None
        if chosen == "rest":
            self._adjust(npc, energy=32, confidence=3)
        elif chosen == "eat":
            self._adjust(npc, satiety=35)
        elif chosen == "study":
            self._adjust(npc, energy=-10, confidence=5)
            self._progress(npc, practice=1)
        elif chosen == "work":
            self._adjust(npc, energy=-15, confidence=6)
            self._progress(npc, task=1)
        elif chosen == "explore":
            self._adjust(npc, energy=-12, confidence=4)
            self._progress(npc, practice=1)
        elif chosen in ("socialize", "help"):
            assert peer is not None
            social_event = self._social(
                npc, peer, "chat" if chosen == "socialize" else "help"
            )
        elif chosen == "reflect":
            self._adjust(npc, confidence=12, energy=5)
        self._remember(
            npc, {"type": "routine", "action": chosen, "score": candidates[chosen]}
        )
        return {
            "sequence": self._sequence,
            "npc_id": npc_id,
            "selected_action": chosen,
            "candidate_scores": candidates,
            "needs_before": before,
            "needs_after": dict(npc.needs),
            "social_event": social_event,
            "npc": self.snapshot(npc_id),
            "scope": "scripted_local_simulation",
            "learning": False,
        }

    def snapshot(self, npc_id: str | None = None) -> dict:
        """Return fresh JSON-safe state; changing it cannot modify the simulation."""
        if npc_id is None:
            return {
                "sequence": self._sequence,
                "scope": "scripted_local_simulation",
                "learning": False,
                "npcs": [self.snapshot(key) for key in sorted(self._npcs)],
            }
        npc = self._get(npc_id)
        return {
            "npc_id": npc.npc_id,
            "name": npc.name,
            "traits": dict(npc.traits),
            "needs": dict(npc.needs),
            "completed_tasks": npc.completed_tasks,
            "practice_points": npc.practice_points,
            "relationships": [
                {"peer_id": peer, "trust": score}
                for (actor, peer), score in sorted(self._trust.items())
                if actor == npc_id
            ],
            "memory": [
                {
                    **entry,
                    **(
                        {"changed_traits": list(entry["changed_traits"])}
                        if "changed_traits" in entry
                        else {}
                    ),
                }
                for entry in npc.memory
            ],
        }
