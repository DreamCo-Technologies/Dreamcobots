"""Language + tier meta-router driven by arena policy JSON (hot-reload)."""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from arena.contenders.model_runner import infer_via_local_endpoint, infer_via_safetensors

DEFAULT_POLICY: Dict[str, Any] = {
    "default_by_category": {
        "vibe_coding": "python",
        "reverse_engineering": "c",
        "systems_concurrency": "rust",
        "apple_native": "swift",
    },
    "tier_by_category": {
        "vibe_coding": "45M_specialist",
        "reverse_engineering": "45M_specialist",
        "systems_concurrency": "250M_hybrid",
        "apple_native": "45M_specialist",
    },
    "keyword_affinities": {
        "binary": {"c": 5, "rust": 3},
        "hex": {"c": 5, "python": 2},
        "packet": {"c": 4, "rust": 4},
        "disassemble": {"c": 6},
        "elf": {"c": 6},
        "mach-o": {"swift": 6, "c": 3},
        "swiftui": {"swift": 8},
        "metal": {"swift": 8},
        "ios": {"swift": 7},
        "macos": {"swift": 7},
        "async": {"rust": 5, "python": 3},
        "wasm": {"rust": 7},
        "memory": {"c": 5, "rust": 5},
        "api": {"python": 5, "rust": 3},
        "script": {"python": 6},
        "scrape": {"python": 6},
        "cli": {"rust": 4, "python": 4, "c": 3},
    },
}


class BuddyLanguageDispatcher:
    def __init__(
        self,
        policy_path: str = "checkpoints/buddy_router_policy.json",
        checkpoints_dir: str = "checkpoints",
        local_endpoint: Optional[str] = None,
    ) -> None:
        self.policy_path = Path(policy_path)
        self.checkpoints_dir = Path(checkpoints_dir)
        self.local_endpoint = local_endpoint or os.environ.get("BUDDY_LOCAL_ENDPOINT", "")
        self._cached_mtime: float = -1.0
        self._policy: Dict[str, Any] = DEFAULT_POLICY

    def _load_policy(self) -> Dict[str, Any]:
        if not self.policy_path.exists():
            return self._policy
        mtime = self.policy_path.stat().st_mtime
        if mtime != self._cached_mtime:
            try:
                loaded = json.loads(self.policy_path.read_text(encoding="utf-8"))
                self._policy = {
                    "default_by_category": {
                        **DEFAULT_POLICY["default_by_category"],
                        **loaded.get("default_by_category", {}),
                    },
                    "tier_by_category": {
                        **DEFAULT_POLICY["tier_by_category"],
                        **loaded.get("tier_by_category", {}),
                    },
                    "keyword_affinities": {
                        **DEFAULT_POLICY["keyword_affinities"],
                        **loaded.get("keyword_affinities", {}),
                    },
                }
                self._cached_mtime = mtime
            except Exception:
                pass
        return self._policy

    def detect_category(self, prompt: str) -> str:
        text = prompt.lower()
        rev_terms = (
            "reverse engineer",
            "hex",
            "binary",
            "packet",
            "checksum",
            "elf",
            "mach-o",
            "disassemble",
            "opcode",
        )
        apple_terms = ("swiftui", "ios", "macos", "metal shader", "coreml", "xcode")
        sys_terms = ("multi-thread", "zero-copy", "wasm", "webassembly", "high-throughput", "lock-free")
        if any(t in text for t in rev_terms):
            return "reverse_engineering"
        if any(t in text for t in apple_terms):
            return "apple_native"
        if any(t in text for t in sys_terms):
            return "systems_concurrency"
        return "vibe_coding"

    def select_tier(self, prompt: str, category: str, policy: Dict[str, Any]) -> str:
        text = prompt.lower()
        words = len(text.split())
        if any(k in text for k in ("full repository", "entire repo", "refactor architecture", "multi-service")):
            return "1B_flagship"
        if words > 80 or any(k in text for k in ("multi-file", "ffi", "bindings", "shared library", "docker")):
            return "250M_hybrid"
        return policy["tier_by_category"].get(category, "45M_specialist")

    def route(self, prompt: str, preferred_lang: Optional[str] = None) -> Dict[str, Any]:
        policy = self._load_policy()
        category = self.detect_category(prompt)
        tier = self.select_tier(prompt, category, policy)

        if preferred_lang and preferred_lang.lower() in {"python", "c", "rust", "swift"}:
            chosen_lang = preferred_lang.lower()
            reason = "explicit_user_override"
        else:
            scores: Counter = Counter()
            default_lang = policy["default_by_category"].get(category, "python")
            scores[default_lang] += 4
            tokens = set(re.findall(r"[a-z0-9_-]+", prompt.lower()))
            for kw, lang_weights in policy["keyword_affinities"].items():
                if kw in tokens or kw in prompt.lower():
                    for lang, weight in lang_weights.items():
                        scores[lang] += int(weight)
            chosen_lang = scores.most_common(1)[0][0]
            reason = f"arena_policy_{category}"

        return {
            "language": chosen_lang,
            "model_tier": tier,
            "category": category,
            "routing_reason": reason,
            "checkpoint_target": f"buddy_{chosen_lang}_{tier.split('_')[0].lower()}",
        }

    def dispatch(self, prompt: str, preferred_lang: Optional[str] = None) -> Dict[str, Any]:
        decision = self.route(prompt, preferred_lang=preferred_lang)
        lang = decision["language"]
        ckpt_path = self.checkpoints_dir / f"buddy_{lang}_45m" / "model.safetensors"
        generated_code = infer_via_safetensors(lang, prompt, ckpt_path)
        backend_used = "local_safetensors"
        if generated_code is None and self.local_endpoint:
            generated_code = infer_via_local_endpoint(
                lang=lang,
                prompt=prompt,
                endpoint_url=self.local_endpoint,
                model_name=decision["checkpoint_target"],
            )
            backend_used = "local_inference_server"
        if generated_code is None:
            backend_used = "uninitialized_checkpoint"
        return {**decision, "backend": backend_used, "code": generated_code}
