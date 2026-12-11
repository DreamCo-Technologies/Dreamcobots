"""Fail-closed candidate generation for arena tasks. Missing weights => no code."""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

EXT_MAP = {"python": "py", "c": "c", "rust": "rs", "swift": "swift"}

SYSTEM_PROMPTS = {
    "python": "You are Buddy-Python. Output ONLY valid Python 3 using stdlib. stdin/stdout. No markdown.",
    "c": "You are Buddy-C. Output ONLY valid C11. stdin/stdout. No markdown.",
    "rust": "You are Buddy-Rust. Output ONLY valid Rust using std. stdin/stdout. No markdown.",
    "swift": "You are Buddy-Swift. Output ONLY valid Swift using Foundation. stdin/stdout. No markdown.",
}


def strip_code_fences(raw_text: str) -> str:
    text = raw_text.strip()
    fence_match = re.search(r"```[a-zA-Z0-9_+-]*\n(.*?)```", text, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip() + "\n"
    return text + "\n"


def infer_via_local_endpoint(lang: str, prompt: str, endpoint_url: str, model_name: str) -> Optional[str]:
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPTS[lang]},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 1024,
    }
    req = urllib.request.Request(
        endpoint_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return strip_code_fences(body["choices"][0]["message"]["content"])
    except Exception as exc:  # noqa: BLE001
        print(f"[{lang.upper()}] Local endpoint unavailable ({exc})")
        return None


def infer_via_safetensors(lang: str, prompt: str, checkpoint_path: Path) -> Optional[str]:
    if not checkpoint_path.exists():
        return None
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_dir = checkpoint_path.parent
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(
            str(model_dir), torch_dtype=torch.float32, local_files_only=True
        )
        full_prompt = f"{SYSTEM_PROMPTS[lang]}\n\nTask:\n{prompt}\n\nCode:\n"
        inputs = tokenizer(full_prompt, return_tensors="pt")
        with torch.no_grad():
            outputs = model.generate(**inputs, max_new_tokens=512, do_sample=False)
        decoded = tokenizer.decode(
            outputs[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True
        )
        return strip_code_fences(decoded)
    except Exception as exc:  # noqa: BLE001
        print(f"[{lang.upper()}] Safetensors inference skipped ({exc})")
        return None


def generate_for_task(
    lang: str,
    task: Dict[str, Any],
    checkpoints_dir: Path,
    contenders_dir: Path,
    endpoint_url: Optional[str] = None,
) -> Optional[Path]:
    ext = EXT_MAP[lang]
    out_file = contenders_dir / f"{lang}_bot" / "submissions" / f"{task['task_id']}.{ext}"
    out_file.parent.mkdir(parents=True, exist_ok=True)

    if out_file.exists() and os.environ.get("BUDDY_ARENA_OVERWRITE", "0") != "1":
        return out_file

    code: Optional[str] = None
    ckpt_file = checkpoints_dir / f"buddy_{lang}_45m" / "model.safetensors"
    code = infer_via_safetensors(lang, task["prompt"], ckpt_file)
    if code is None and endpoint_url:
        code = infer_via_local_endpoint(lang, task["prompt"], endpoint_url, f"buddy-{lang}-45m")
    if code:
        out_file.write_text(code, encoding="utf-8")
        return out_file
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--langs", default="python,c,rust,swift")
    parser.add_argument("--checkpoints", default="checkpoints")
    parser.add_argument("--contenders", default="arena/contenders")
    parser.add_argument("--endpoint", default=os.environ.get("BUDDY_LOCAL_ENDPOINT", ""))
    args = parser.parse_args()

    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    tasks = [
        json.loads(line)
        for line in Path(args.tasks).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    generated = 0
    for task in tasks:
        for lang in langs:
            if generate_for_task(
                lang,
                task,
                Path(args.checkpoints),
                Path(args.contenders),
                args.endpoint or None,
            ):
                generated += 1
    print(f"Prepared {generated} candidate submissions across {len(tasks)} tasks.")


if __name__ == "__main__":
    main()
