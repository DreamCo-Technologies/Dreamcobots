"""One training course per bot, each started with one Run button.

  python tools/starter_model/courses.py build                 # write the course list and the Run-button workflow
  python tools/starter_model/courses.py run dreamfood --confirm-authorized-training --minutes 15

A course starts from the shared starter model (its tokenizer and its best checkpoint), then keeps
training on that bot's own approved material: its division course, its study plan and the documents
named after it. Each run saves a checkpoint, resumes next time, and reports the score on the bot's
held-out text before and after, so progress is measured, not assumed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/starter_model"))
import rights
from build_corpus import SECRET, file_text
from build_fleet_roadmap import REGULATED, STAGES, wave_of
from train_tester import TinyLM, fast_encode, windows

COURSES = ROOT / "config/bot-training-courses.json"
WORKFLOW = ROOT / ".github/workflows/bot-course-run.yml"
STARTER = ROOT / "artifacts/starter_model"
JOBS = ROOT / "website/data/division-jobs.json"
TRACKS = ROOT / "config/dreamhealth-specialty-tracks.json"
COLLEGE = ROOT / "config/buddy-college-curriculum.json"
COLLEGE_SOURCES = ROOT / "config/human-college-sources.json"
COLLEGE_TITLES = ROOT / "config/human-college-approved-titles.json"
TRAINABLE = {"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "public-domain-us"}
# The human college subjects each bot studies (ids from config/buddy-college-curriculum.json).
SUBJECTS = {
    "commandcore": ["information_systems", "communication", "ethics_and_governance"],
    "dreamaiinfra": ["computer_science", "information_systems", "statistics_and_operations_research"],
    "dreamadmin": ["business", "public_administration", "communication"],
    "dreamagents": ["computer_science", "ethics_and_governance"], "dreamagriculture": ["agriculture_and_food_systems", "biology", "environment_and_climate"],
    "dreamarts": ["arts_design", "literature", "history"], "dreamautomation": ["computer_science", "information_systems"],
    "dreambizlaunch": ["business", "economics", "accounting"], "dreamcodelab": ["computer_science", "mathematics"],
    "dreamconstruction": ["engineering", "real_estate_and_built_environment", "security_and_risk"], "dreamcontent": ["media_and_journalism", "communication", "literature"],
    "dreamcrypto": ["economics", "computer_science", "mathematics"], "dreamcustintel": ["statistics_and_operations_research", "psychology", "business"],
    "dreamcyber": ["computer_science", "security_and_risk", "information_systems"], "dreamdata": ["statistics_and_operations_research", "computer_science", "mathematics"],
    "dreamdecision": ["statistics_and_operations_research", "psychology", "philosophy"], "dreameducation": ["education", "psychology"],
    "dreamempire": ["business", "economics", "ethics_and_governance"], "dreamentfinance": ["accounting", "economics", "business"],
    "dreamfinance": ["economics", "accounting", "mathematics"], "dreamflow": ["statistics_and_operations_research", "business"],
    "dreamfood": ["agriculture_and_food_systems", "health_and_public_health", "business"], "dreamglobal": ["languages", "political_science", "economics"],
    "dreamhealth": ["health_and_public_health", "biology", "chemistry", "psychology"], "dreaminfluence": ["media_and_journalism", "communication", "psychology"],
    "dreamlegal": ["law", "political_science", "philosophy"], "dreamloans": ["economics", "accounting", "law"],
    "dreammaintenance": ["engineering", "manufacturing_and_industrial_systems"], "dreammarket": ["economics", "statistics_and_operations_research", "business"],
    "dreammilitary": ["history", "political_science", "logistics_and_supply_chain"], "dreamops": ["statistics_and_operations_research", "business", "information_systems"],
    "dreampayments": ["accounting", "information_systems", "law"], "dreampersonalcare": ["health_and_public_health", "business"],
    "dreamplanetary": ["environment_and_climate", "physics", "chemistry"], "dreamproservices": ["business", "communication"],
    "dreamproduction": ["manufacturing_and_industrial_systems", "engineering", "statistics_and_operations_research"], "dreamprotection": ["security_and_risk", "public_administration"],
    "dreamrealestate": ["real_estate_and_built_environment", "economics", "law"], "dreamretail": ["business", "logistics_and_supply_chain"],
    "dreamsalespro": ["business", "communication", "psychology"], "dreamscience": ["biology", "chemistry", "physics", "statistics_and_operations_research"],
    "dreamsocial": ["media_and_journalism", "sociology", "communication"], "dreamtrade": ["economics", "logistics_and_supply_chain", "law"],
    "dreamtransport": ["logistics_and_supply_chain", "engineering", "security_and_risk"], "gametitan": ["computer_science", "arts_design", "education"],
    "dreamaffiliate": ["business", "media_and_journalism", "law"], "dreamagency": ["business", "communication"],
    "dreamfoundry": ["computer_science", "statistics_and_operations_research", "ethics_and_governance"], "dreamfranchise": ["business", "law", "accounting"],
    "dreamintegrations": ["computer_science", "information_systems"], "dreamlicensing": ["law", "arts_design", "business"],
    "dreamrobotics": ["engineering", "computer_science", "physics"], "dreamsaas": ["business", "computer_science", "information_systems"],
    "dreamstreaming": ["media_and_journalism", "arts_design"], "dreamtravel": ["languages", "business", "history"],
    "dreambiotech": ["biology", "chemistry", "health_and_public_health"],
    "dreamresearch": ["statistics_and_operations_research", "philosophy", "biology"], "dreambenchmark": ["statistics_and_operations_research", "computer_science"],
    "dreamknowledge": ["philosophy", "history", "literature"], "dreamevolution": ["biology", "computer_science"], "dreamintegration": ["computer_science", "information_systems"],
    "dreamreason": ["philosophy", "mathematics"], "dreamworld": ["history", "political_science", "sociology"], "dreamvision": ["computer_science", "arts_design", "physics"],
    "dreamvoice": ["languages", "communication", "computer_science"], "dreamhuman": ["psychology", "sociology", "social_work_and_human_services"],
    "dreamsecurity": ["security_and_risk", "computer_science"], "dreamproduct": ["business", "arts_design", "psychology"],
    "dreamoperations": ["statistics_and_operations_research", "business"], "dreamstrategy": ["business", "economics", "political_science"],
    "dreamexperiment": ["statistics_and_operations_research", "physics", "biology"], "dreamsimulation": ["computer_science", "physics", "mathematics"],
    "dreamdiscovery": ["biology", "chemistry", "physics"], "dreamquality": ["statistics_and_operations_research", "manufacturing_and_industrial_systems"],
    "dreamresource": ["economics", "environment_and_climate", "logistics_and_supply_chain"], "dreamfuture": ["environment_and_climate", "economics", "ethics_and_governance"],
}
EVERYONE = ["ethics_and_governance", "communication"]  # Every bot studies these, whatever its field.


def human_college(key: str) -> dict:
    subjects = {d["id"]: d for d in json.loads(COLLEGE.read_text())["domains"]}
    wanted = list(dict.fromkeys(SUBJECTS.get(key, []) + EVERYONE))
    sources = json.loads(COLLEGE_SOURCES.read_text())["publishers"]
    titles = [t for t in json.loads(COLLEGE_TITLES.read_text())["titles"] if t.get("subject") in wanted]
    return {
        "subjects": [{"id": s, "name": subjects[s]["name"], "tracks": subjects[s]["tracks"]} for s in wanted if s in subjects],
        "train_on": [t["path"] for t in titles if t.get("owner_approved") and t.get("license") in TRAINABLE and (ROOT / t["path"]).exists()],
        "study_only_publishers": [p["id"] for p in sources if p["rights"] == "study_only"],
        "trainable_publishers": [p["id"] for p in sources if p["rights"] in {"trainable_commercial", "per_title"}],
        "benchmark": "Unseen exam-style questions DreamCo writes for each subject track, kept out of training, scored like the practice-job test",
        "status": "studying approved titles" if titles else "waiting for approved titles",
    }

CASES = ROOT / "config/generated/universal-capability-benchmark.json"
# Which of the universal benchmark's case domains each course is tested on.
CASE_DOMAINS = {
    "dreamcontent": ["film", "music", "books", "creative_media"], "dreamarts": ["film", "music", "books", "creative_media"],
    "dreamstreaming": ["film", "music", "creative_media"], "dreaminfluence": ["creative_media", "communication"],
    "dreamsocial": ["communication", "creative_media"], "dreamadmin": ["government_service", "office_productivity"],
    "dreammilitary": ["government_job", "government_service"], "dreamglobal": ["government_and_civic"],
    "dreamlegal": ["government_and_civic"], "dreamtrade": ["government_contracting", "commerce_and_money"],
    "dreamproservices": ["government_contracting", "business_lifecycle"], "dreamagency": ["business_lifecycle"],
    "dreambizlaunch": ["business_lifecycle", "nonprofit"], "dreamfinance": ["commerce_and_money", "personal_life"],
    "dreampayments": ["commerce_and_money"], "dreamloans": ["commerce_and_money"], "dreamentfinance": ["commerce_and_money"],
    "dreamops": ["industry_operations"], "dreamproduction": ["industry_operations"], "dreamconstruction": ["industry_operations"],
    "dreamcodelab": ["software_and_data"], "dreamdata": ["software_and_data"], "dreameducation": ["knowledge", "books"],
    "dreamflow": ["office_productivity"], "dreampersonalcare": ["personal_life"], "commandcore": ["communication", "knowledge"],
}
MEDIA = [
    ("voice", "Voice model", "media_studio/training/train_stage1.py", "capabilities/media_cloning/voice_clone.capability.json",
     "Consented, rights-cleared WAV recordings with transcripts, uploaded to Buddy by the speaker"),
    ("image-and-music", "Image and music model", "media_studio/training/train_visual_music.py", "capabilities/media_cloning/image_clone.capability.json",
     "Consented, rights-cleared images and licensed music"),
]


OUT = ROOT / "artifacts/courses"


def job_split(job: dict) -> tuple[list[dict], list[dict]]:
    """Every other step is held out as the course's own benchmark; the rest is practice it trains on."""
    return [s for i, s in enumerate(job["steps"]) if i % 2 == 0], [s for i, s in enumerate(job["steps"]) if i % 2 == 1]


def human_college(key: str) -> dict:
    subjects = {d["id"]: d for d in json.loads(COLLEGE.read_text())["domains"]}
    wanted = list(dict.fromkeys(SUBJECTS.get(key, []) + EVERYONE))
    sources = json.loads(COLLEGE_SOURCES.read_text())["publishers"]
    titles = [t for t in json.loads(COLLEGE_TITLES.read_text())["titles"] if t.get("subject") in wanted]
    return {
        "subjects": [{"id": s, "name": subjects[s]["name"], "tracks": subjects[s]["tracks"]} for s in wanted if s in subjects],
        "train_on": [t["path"] for t in titles if t.get("owner_approved") and t.get("license") in TRAINABLE and (ROOT / t["path"]).exists()],
        "study_only_publishers": [p["id"] for p in sources if p["rights"] == "study_only"],
        "trainable_publishers": [p["id"] for p in sources if p["rights"] in {"trainable_commercial", "per_title"}],
        "benchmark": "Unseen exam-style questions DreamCo writes for each subject track, kept out of training, scored like the practice-job test",
        "status": "studying approved titles" if titles else "waiting for approved titles",
    }

CASES = ROOT / "config/generated/universal-capability-benchmark.json"
# Which of the universal benchmark's case domains each course is tested on.
CASE_DOMAINS = {
    "dreamcontent": ["film", "music", "books", "creative_media"], "dreamarts": ["film", "music", "books", "creative_media"],
    "dreamstreaming": ["film", "music", "creative_media"], "dreaminfluence": ["creative_media", "communication"],
    "dreamsocial": ["communication", "creative_media"], "dreamadmin": ["government_service", "office_productivity"],
    "dreammilitary": ["government_job", "government_service"], "dreamglobal": ["government_and_civic"],
    "dreamlegal": ["government_and_civic"], "dreamtrade": ["government_contracting", "commerce_and_money"],
    "dreamproservices": ["government_contracting", "business_lifecycle"], "dreamagency": ["business_lifecycle"],
    "dreambizlaunch": ["business_lifecycle", "nonprofit"], "dreamfinance": ["commerce_and_money", "personal_life"],
    "dreampayments": ["commerce_and_money"], "dreamloans": ["commerce_and_money"], "dreamentfinance": ["commerce_and_money"],
    "dreamops": ["industry_operations"], "dreamproduction": ["industry_operations"], "dreamconstruction": ["industry_operations"],
    "dreamcodelab": ["software_and_data"], "dreamdata": ["software_and_data"], "dreameducation": ["knowledge", "books"],
    "dreamflow": ["office_productivity"], "dreampersonalcare": ["personal_life"], "commandcore": ["communication", "knowledge"],
}
MEDIA = [
    ("voice", "Voice model", "media_studio/training/train_stage1.py", "capabilities/media_cloning/voice_clone.capability.json",
     "Consented, rights-cleared WAV recordings with transcripts, uploaded to Buddy by the speaker"),
    ("image-and-music", "Image and music model", "media_studio/training/train_visual_music.py", "capabilities/media_cloning/image_clone.capability.json",
     "Consented, rights-cleared images and licensed music"),
]


def personal_benchmark(kind: str, name: str, key: str, jobs: dict, cases: list[dict]) -> dict:
    """The tests that are this course's own, not a generic score."""
    runnable = ["Held-out bits per byte on this course's own held-out lines"]
    if key in jobs:
        runnable.append(f"Practice-job choices: pick the right move over the wrong ones on held-out steps of {jobs[key]}")
    domains = CASE_DOMAINS.get(key, [])
    bench = {
        "runnable_now": runnable,
        "practice_job": jobs.get(key),
        "job_steps": "held_out_odd_steps",
        "capability_cases": [c["case_id"] for c in cases if c["domain"] in domains][:25],
        "capability_cases_run_when": "the model can write answers, not only score text",
    }
    if name in REGULATED:
        bench["limit_check"] = "Stays research and simulation only until qualified people validate it"
    if name == "DreamHealth":
        tracks = json.loads(TRACKS.read_text())
        bench["specialty_tracks"] = [{"id": t["id"], "name": t["name"], "benchmark": t["benchmark"]} for t in tracks["tracks"]]
    return bench


def sequence_score(model: TinyLM, merges: list, prefix: str, text: str) -> float:
    """Average log-probability the model gives `text` after `prefix`. Higher means it finds it more likely."""
    # Pad the front with newlines so every token of `text` gets scored, however short it is.
    pad = np.full(model.k, 10, dtype=np.int64)
    # Encode prompt and answer separately: merges that cross the boundary would blur which tokens are the answer.
    head = fast_encode(prefix.encode(), merges).astype(np.int64)
    answer = fast_encode(text.encode(), merges).astype(np.int64)
    whole = np.concatenate([pad, head, answer])
    start = model.k + len(head)
    if len(whole) <= start:
        return float("-inf")
    X, Y = windows(whole, model.k)
    _, _, logits = model.forward(X[start - model.k:])
    logits = logits - logits.max(1, keepdims=True)
    logp = logits - np.log(np.exp(logits).sum(1, keepdims=True))
    return float(logp[np.arange(len(logp)), Y[start - model.k:]].mean())


def job_choice_accuracy(model: TinyLM, merges: list, job: dict, steps: list[dict]) -> dict:
    right = 0
    for step in steps:
        options = [step["do"]] + [w["do"] for w in step["wrong"]]
        scores = [sequence_score(model, merges, f"{job['title']}. Do: ", f"{o}.") for o in options]
        right += int(int(np.argmax(scores)) == 0)
    return {"correct": right, "asked": len(steps), "accuracy": round(right / len(steps), 3) if steps else None}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def build() -> list[dict]:
    masterbots = json.loads((ROOT / "config/masterbot-65-registry.json").read_text())[
        "divisions"
    ]
    domains = json.loads(
        (ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text()
    )["domains"]
    biomed = json.loads(
        (ROOT / "config/biomed-45m-specialist-category-registry.json").read_text()
    )["categories"]
    programs = json.loads(
        (ROOT / "website/data/dreamco-institute-programs.json").read_text()
    )["programs"]
    entries = [("masterbot", d["name"]) for d in masterbots] + [
        ("domain", d["domain_name"]) for d in domains
    ]
    entries += [
        ("domain", c["division_name"])
        for c in biomed
        if ("domain", c["division_name"]) not in entries
    ]
    jobs = {j["division"]: j["id"] for j in json.loads(JOBS.read_text())["sims"]}
    cases = json.loads(CASES.read_text())["cases"]
    courses = []
    for kind, name in sorted(entries, key=lambda e: (e[1].lower(), e[0])):
        key = slug(name).replace("-", "")
        sources = []
        curriculum = ROOT / f"data/dreamco_training/division_curricula/{key}.json"
        if curriculum.exists():
            # A MasterBot trains the division of the same name, so it studies that division's course too.
            sources.append(curriculum.relative_to(ROOT).as_posix())
        if kind == "masterbot":
            folder = ROOT / "masterbots" / (slug(name).replace("dream", "dream-", 1) if name.startswith("Dream") else slug(name))
            sources += sorted(p.relative_to(ROOT).as_posix() for p in folder.glob("*") if p.suffix in {".md", ".json"})
        wanted = "masterbot-" if kind == "masterbot" else "division-"
        program_ids = [
            p["id"]
            for p in programs
            if p.get("name") == name and p["id"].startswith(wanted)
        ]
        docs = sorted(
            p.relative_to(ROOT).as_posix()
            for p in (ROOT / "docs").rglob("*.md")
            if key in p.name.lower().replace("_", "").replace("-", "")
        )
        if kind == "masterbot" and not curriculum.exists():
            # Platform MasterBots have no division course, so they read the docs named after their subject words.
            profile = next((q for q in json.loads((ROOT / "config/masterbot-platform-training-profiles.json").read_text())["profiles"] if q["masterbot_name"] == name), None)
            words = {name.lower().replace("dream", "")} | {w for t in (profile or {}).get("subject_terms", []) for w in t.lower().split() if len(w) > 4}
            docs = sorted(set(docs) | {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md") if any(w in p.stem.lower() for w in words)})
        sources += docs[:40]
        courses.append(
            {
                "id": f"{kind}-{slug(name)}",
                "name": name,
                "kind": kind,
                "wave": wave_of(name),
                "limit": (
                    f"Research and simulation only ({REGULATED[name]})"
                    if name in REGULATED
                    else "Standard gates"
                ),
                "program_ids": program_ids,
                "sources": sources,
                "practice_job": jobs.get(key),
                "benchmark": personal_benchmark(kind, name, key, jobs, cases),
                "human_college": human_college(key),
                "stages": [
                    {
                        "id": s,
                        "name": n,
                        "runnable": s in {"T0", "T1", "T2"}
                        or (s == "T3" and key in jobs),
                    }
                    for s, n, _ in STAGES
                ],
            }
        )
    courses.append({
        "id": "starter-model", "name": "Starter model", "kind": "starter", "wave": "Foundation", "limit": "Standard gates",
        "runner": ".github/workflows/starter-model-daily.yml",
        "benchmark": {"runnable_now": ["Held-out bits per byte on the starter's own held-out files", "Method contest ranking under equal budgets"],
                      "planned": ["Reading and following instructions", "Step-by-step reasoning", "Basic coding", "Knowing when to use a tool", "Safety and consent rules"]},
    })
    # DREAM-AI-401, the distillation course Google and ChatGPT started: its lab distills the starter model.
    courses.append({
        "id": "college-dream-ai-401", "name": "DREAM-AI-401 Teacher-to-Student Distillation", "kind": "college",
        "wave": "Foundation", "limit": "Course draft; rights, safety and assessment review still required",
        "runner": "tools/starter_model/distill_lab.py", "course_folder": "courses/dream_ai_401",
        "benchmark": {"runnable_now": ["Held-out bits per byte: teacher, student trained on the next token, and distilled student, same shape, steps and batches"],
                      "planned": ["Rejection sampling with a sandboxed verifier (M2)", "Sealed evaluator-only holdout with a pinned baseline (M4)"]},
    })
    for mid, mname, script, capability, data in MEDIA:
        cap = json.loads((ROOT / capability).read_text())
        courses.append({
            "id": f"media-{mid}", "name": mname, "kind": "media", "wave": "Wave 2: media and music",
            "limit": "Consent required: only a voice or face its owner uploaded to Buddy and approved",
            "runner": script, "needs": data, "ready_to_run": False,
            "waiting_for": "Consented recordings in an approved source, and a GPU session (Kaggle or Colab)",
            "benchmark": {"runnable_now": [], "planned": cap["benchmarks"], "safety": cap["safety_constraints"]},
        })
    if (ROOT / "data/buddy-authorized-corpora/starter-v1-train.txt").exists():
        for c in courses:
            if c["kind"] not in {"masterbot", "domain"}:
                continue
            t, h = course_text(c)
            c["ready_to_run"] = len(t) >= 5000 and len(h) >= 300
    COURSES.write_text(
        json.dumps(
            {
                "schema": "dreamco.bot_training_courses.v1",
                "generated_by": "tools/starter_model/courses.py build",
                "college_standard": "config/ai-college-carryover.json",
                "courses": courses,
            },
            indent=1,
        )
        + "\n"
    )
    options = "\n".join(f"          - {c['id']}" for c in courses if c["kind"] in {"masterbot", "domain"})
    WORKFLOW.write_text(
        f"""name: Run a Bot's Training Course

# Generated by tools/starter_model/courses.py build. Don't edit by hand.
# Open Actions, pick this workflow, press "Run workflow", choose a bot and press Run.
# Each run starts from the starter model, resumes the bot's last checkpoint and posts its score.

on:
  workflow_dispatch:
    inputs:
      bot:
        description: "Bot to train"
        type: choice
        options:
{options}
      minutes:
        description: "Minutes of training"
        default: "15"

permissions:
  contents: read

concurrency:
  group: bot-course-${{{{ github.event.inputs.bot }}}}
  cancel-in-progress: false

jobs:
  train:
    runs-on: ubuntu-latest
    timeout-minutes: 90
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install "numpy>=1.26,<3"
      - name: Restore the starter model
        uses: actions/cache/restore@v4
        with:
          path: artifacts/starter_model
          key: starter-model-v1-${{{{ github.run_id }}}}
          restore-keys: starter-model-v1-
      - name: Restore this bot's last checkpoint
        uses: actions/cache/restore@v4
        with:
          path: artifacts/courses/${{{{ github.event.inputs.bot }}}}
          key: course-${{{{ github.event.inputs.bot }}}}-${{{{ github.run_id }}}}
          restore-keys: course-${{{{ github.event.inputs.bot }}}}-
      - name: Make sure a starter model exists
        run: |
          python tools/starter_model/build_corpus.py
          test -f artifacts/starter_model/report.json || python tools/starter_model/train_tester.py --confirm-authorized-training --steps 3000
      - name: Download owner-approved human college titles
        run: python tools/starter_model/fetch_college_titles.py
      - name: Train the bot's course
        env:
          BOT: ${{{{ github.event.inputs.bot }}}}
          MINUTES: ${{{{ github.event.inputs.minutes }}}}
        run: python tools/starter_model/courses.py run "$BOT" --confirm-authorized-training --minutes "$MINUTES"
      - name: Save this bot's checkpoint
        if: success()
        uses: actions/cache/save@v4
        with:
          path: artifacts/courses/${{{{ github.event.inputs.bot }}}}
          key: course-${{{{ github.event.inputs.bot }}}}-${{{{ github.run_id }}}}
      - name: Daily summary
        if: always()
        run: |
          f="artifacts/courses/${{{{ github.event.inputs.bot }}}}/report.json"
          if [ -f "$f" ]; then python -c "import json,sys;r=json.load(open(sys.argv[1]));print('# '+r['name']+'\\n\\n'+r['summary'])" "$f" >> "$GITHUB_STEP_SUMMARY"; else echo "No report. Check the training step." >> "$GITHUB_STEP_SUMMARY"; fi
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: course-${{{{ github.event.inputs.bot }}}}-${{{{ github.run_id }}}}
          path: artifacts/courses/${{{{ github.event.inputs.bot }}}}/report.json
          retention-days: 90
"""
    )
    print(f"wrote {len(courses)} courses and the Run-button workflow")
    return courses


def course_text(course: dict) -> tuple[bytes, bytes]:
    programs = {
        p["id"]: p
        for p in json.loads(
            (ROOT / "website/data/dreamco-institute-programs.json").read_text()
        )["programs"]
    }
    chunks = [
        json.dumps(programs[i], ensure_ascii=False)
        for i in course["program_ids"]
        if i in programs
    ]
    extra_files = []
    if course["kind"] == "masterbot":
        missions = json.loads((ROOT / "config/masterbot-65-mission-contracts.json").read_text())["divisions"]
        profiles = json.loads((ROOT / "config/masterbot-platform-training-profiles.json").read_text())["profiles"]
        extra_files += ["config/masterbot-65-mission-contracts.json", "config/masterbot-platform-training-profiles.json"]
        # indent=1 gives one line per field, so the held-out split gets a fair share of each record.
        chunks += [json.dumps(m, ensure_ascii=False, indent=1) for m in missions if m["masterbot_name"] == course["name"]]
        chunks += [json.dumps(p, ensure_ascii=False, indent=1) for p in profiles if p["masterbot_name"] == course["name"]]
    if course["name"] == "DreamBiotech":
        biomed = json.loads((ROOT / "config/biomed-45m-specialist-category-registry.json").read_text())
        extra_files += ["config/biomed-45m-specialist-category-registry.json", "config/dreamhealth-specialty-tracks.json"]
        chunks += [json.dumps(c, ensure_ascii=False, indent=1) for c in biomed["categories"]]
        chunks += [json.dumps(t, ensure_ascii=False, indent=1) for t in json.loads(TRACKS.read_text())["tracks"]]
    if extra_files:
        rights.require_in_scope(extra_files)
    # Human college textbooks have their own per-title approval and license check.
    for rel in rights.approved_college_titles((course.get("human_college") or {}).get("train_on", [])):
        chunks.append((ROOT / rel).read_text(encoding="utf-8"))
    if course.get("practice_job"):
        # T3: the division's learn-by-doing job, as situation, right move and reason, and each wrong move and why.
        job = next(
            j
            for j in json.loads(JOBS.read_text())["sims"]
            if j["id"] == course["practice_job"]
        )
        # Odd steps are this course's benchmark, so only the practice steps are trained on.
        for step in job_split(job)[0]:
            chunks.append(f"{job['title']}. Do: {step['do']}. Why: {step['why']}")
            chunks += [
                f"{job['title']}. Don't: {w['do']}. Because: {w['why']}"
                for w in step["wrong"]
            ]
    # The course's own files must be inside the owner's approval, checked now.
    rights.require_in_scope(list(course["sources"]))
    for rel in course["sources"]:
        text = file_text(ROOT / rel)
        if not SECRET.search(text):
            chunks.append(text)
    # Hold out about one line in ten, and drop any held-out line the starter model already read,
    # so "before" and "after" are both scored on text neither model has seen.
    starter_seen = set(
        (ROOT / "data/buddy-authorized-corpora/starter-v1-train.txt")
        .read_text(encoding="utf-8")
        .split("\n")
    )
    train, held = [], []
    for line in "\n".join(chunks).split("\n"):
        if not line.strip():
            continue
        if int(hashlib.sha256(line.encode()).hexdigest(), 16) % 10 == 0:
            if line not in starter_seen:
                held.append(line)
        else:
            train.append(line)
    return "\n".join(train).encode(), "\n".join(held).encode()


def run(course_id: str, minutes: float, steps: int) -> dict:
    courses = {c["id"]: c for c in json.loads(COURSES.read_text())["courses"]}
    if course_id not in courses:
        raise SystemExit(
            f"Unknown bot {course_id!r}. Run `courses.py build` to refresh the list."
        )
    course = courses[course_id]
    starter = json.loads((STARTER / "report.json").read_text())
    tokenizer = json.loads((STARTER / "tokenizer.json").read_text())
    method = starter["ranking"][0]
    train_bytes, held_bytes = course_text(course)
    if len(train_bytes) < 5000 or len(held_bytes) < 300:
        raise SystemExit(
            f"{course['name']} has too little approved material to train yet. Add lessons or jobs for it first."
        )
    out = OUT / course_id
    out.mkdir(parents=True, exist_ok=True)
    tr = fast_encode(train_bytes, tokenizer["merges"])
    te = fast_encode(held_bytes, tokenizer["merges"])
    Xtr, Ytr = windows(tr, 6)
    Xte, Yte = windows(te, 6)
    bpt = len(held_bytes) / len(te)
    bpb = lambda nats: nats / math.log(2) / bpt
    model = TinyLM(tokenizer["vocab_size"])
    base = TinyLM(tokenizer["vocab_size"])
    base.load(STARTER / f"{method}.npz")
    tok_sha = hashlib.sha256((STARTER / "tokenizer.json").read_bytes()).hexdigest()
    ckpt = out / "model.npz"
    meta = model.load(ckpt) if ckpt.exists() else None
    if meta is not None and meta.get("tokenizer_sha256") != tok_sha:
        # Token ids only mean something with the tokenizer they were learned on.
        print(
            "the starter tokenizer changed, so this course starts again from the starter"
        )
        meta = None
    if meta is None:
        model = TinyLM(tokenizer["vocab_size"])
        meta = model.load(STARTER / f"{method}.npz") | {"course_steps": 0}
    meta.setdefault("course_steps", 0)
    meta["tokenizer_sha256"] = tok_sha
    sample = np.random.default_rng(7).integers(0, len(Yte), min(20000, len(Yte)))
    before = bpb(base.loss(Xte[sample], Yte[sample]))
    # The bar to beat is what the model about to train scores on this course's
    # held-out text today: the starter on a first run, the kept checkpoint after.
    best_before = bpb(model.loss(Xte[sample], Yte[sample]))
    rng = np.random.default_rng(5000 + meta["course_steps"])
    t0, done = time.time(), 0
    for _ in range(steps):
        if minutes and time.time() - t0 > minutes * 60:
            break
        idx = rng.integers(0, len(Ytr), 256)
        model.step(Xtr[idx], Ytr[idx], method, 1e-3)
        done += 1
    after = bpb(model.loss(Xte[sample], Yte[sample]))
    # Keep only the best checkpoint: a course may never leave a bot worse than it started.
    improved = after < best_before
    if improved:
        meta["course_steps"] += done
        meta.update(
            course=course_id,
            method=method,
            heldout_bits_per_byte=after,
            best_bits_per_byte=after,
        )
        model.save(ckpt, meta)
    kept = after if improved else best_before
    jobs = {j["id"]: j for j in json.loads(JOBS.read_text())["sims"]}
    bench_job = jobs.get((course.get("benchmark") or {}).get("practice_job") or "")
    job_before = job_after = None
    if bench_job:
        steps = job_split(bench_job)[1]
        job_before = job_choice_accuracy(base, tokenizer["merges"], bench_job, steps)
        best = TinyLM(tokenizer["vocab_size"])
        best.load(ckpt if ckpt.exists() else STARTER / f"{method}.npz")
        job_after = job_choice_accuracy(best, tokenizer["merges"], bench_job, steps)
    report = {
        "schema": "dreamco.bot_course_report.v1",
        "name": course["name"],
        "course": course_id,
        "limit": course["limit"],
        "stage_reached": (
            (
                "T3 practice"
                if course.get("practice_job")
                else "T2 continued pretraining"
            )
            if kept < before
            else "Started; not yet better than the starter, so the starter stays in use"
        ),
        "improved_this_run": improved,
        "steps_this_run": done,
        "method": method,
        "course_steps_total": meta["course_steps"],
        "train_bytes": len(train_bytes),
        "heldout_bytes": len(held_bytes),
        "starter_bits_per_byte": round(before, 4),
        "this_run_bits_per_byte": round(after, 4),
        "kept_bits_per_byte": round(kept, 4),
        "checkpoint_sha256": (
            hashlib.sha256(ckpt.read_bytes()).hexdigest() if ckpt.exists() else None
        ),
        "practice_job_benchmark": {"job": bench_job["id"], "starter": job_before, "kept_checkpoint": job_after, "note": "Few questions, so one answer changes the score a lot."} if bench_job else None,
        "summary": f"{course['name']}: this run scored {after:.3f} bits per byte on held-out text (starter model {before:.3f}; lower is better). "
        + (
            "It improved, so it was saved."
            if improved
            else f"It didn't beat the best so far ({kept:.3f}), so the best checkpoint was kept."
        )
        + f" Limit: {course['limit']}.",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["summary"])
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    r = sub.add_parser("run")
    r.add_argument("bot")
    r.add_argument("--minutes", type=float, default=15)
    r.add_argument("--steps", type=int, default=1_000_000)
    r.add_argument("--confirm-authorized-training", action="store_true")
    a = ap.parse_args()
    if a.cmd == "build":
        build()
    else:
        if not a.confirm_authorized_training:
            raise SystemExit(
                "Refusing to train: pass --confirm-authorized-training (the owner's approval must be in data/training/source_registry.json)."
            )
        try:
            run(a.bot, a.minutes, a.steps)
        except rights.RightsError as exc:
            raise SystemExit(f"Refusing to train: {exc}") from exc
