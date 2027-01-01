#!/usr/bin/env python3
"""Carry every rule and message from the earlier colleges into the AI College.

  python3 tools/build_ai_college_carryover.py          # write the registry and the readable page
  python3 tools/build_ai_college_carryover.py --check  # fail if either is out of date

The earlier colleges live in these files on main, and they stay where they are:
  docs/BUDDY_AI_COLLEGE_TRAINING_STANDARD.md    the Buddy AI College standard (the last one before this college)
  config/buddy-college-curriculum.json          its college-level curriculum
  docs/AI_COLLEGE_FOUR_TIER_EXECUTION.md        who does each task: AI, robot, team or person
  config/ai-college-task-routing-policy.json    the rules behind those four tiers
  docs/DREAMCO_INSTITUTE_ACADEMIC_MODEL.md      five colleges, credits and credentials
  docs/TRAINING_STRATEGY_COLLEGE.md             seven colleges of training methods
  config/college_subject_gap_program.json       every field of study, mapped to Buddy

Each item says where it came from, what it says in plain words, whether the learn-by-doing
college already had it, and which file enforces it today. Lists copied from the old files are
read straight from them, so nothing can drift or be dropped: if an old file changes, --check fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "config/ai-college-carryover.json"
OUT_MD = ROOT / "docs/AI_COLLEGE_CARRYOVER.md"

BAC = "docs/BUDDY_AI_COLLEGE_TRAINING_STANDARD.md"
BCC = "config/buddy-college-curriculum.json"
FT = "docs/AI_COLLEGE_FOUR_TIER_EXECUTION.md"
FTP = "config/ai-college-task-routing-policy.json"
IAM = "docs/DREAMCO_INSTITUTE_ACADEMIC_MODEL.md"
TSC = "docs/TRAINING_STRATEGY_COLLEGE.md"
SGP = "config/college_subject_gap_program.json"
SOURCES = [BAC, BCC, FT, FTP, IAM, TSC, SGP]

GROUPS = {
    "mission": "Mission and honesty",
    "structure": "How study is organized",
    "teaching": "How a lesson is taught",
    "proof": "Proof, grades and graduation",
    "tiers": "Who does the work",
    "sources": "Sources and coverage",
    "rights": "Rights, ownership and private data",
    "training": "Model training",
    "methods": "Training methods (Training Strategy College)",
    "fleet": "The 120 models",
    "subjects": "Subjects and senses",
}

# (id, group, source, before, enforced_by, says)
# before: how much of this the learn-by-doing college already had:
#   present = it already said or did this; partial = it had a weaker or different version; missing = absent.
ITEMS = [
    # Mission and honesty
    (
        "C-001",
        "mission",
        BAC,
        "missing",
        None,
        "ChatGPT is the teacher, curriculum designer, explainer, question setter and reviewer. Buddy is the student and must prove it understands through its own work, labs, unseen tasks, delayed retests and teach-back.",
    ),
    (
        "C-002",
        "mission",
        BAC,
        "partial",
        None,
        "The program is benchmarked against strong open curricula, university open courseware, official vendor academies, professional standards and maintained repositories.",
    ),
    (
        "C-003",
        "mission",
        BAC,
        "present",
        None,
        "This is an internal learning program, not an accredited degree, professional license or third-party certification. Never claim to beat every training provider without an independent, measured comparison.",
    ),
    (
        "C-004",
        "mission",
        BCC,
        "missing",
        "config/buddy-coding-mastery-gate.json",
        "After coding mastery is shown, Buddy studies broad college-level knowledge through prerequisite graphs, active practice, assessment, retrieval, projects and teach-back.",
    ),
    (
        "C-005",
        "mission",
        BCC,
        "present",
        None,
        "A curriculum file defines the plan. It does not contain or license every textbook, lecture, paper or course; getting sources must follow their rights and terms.",
    ),
    (
        "C-006",
        "mission",
        FTP,
        "partial",
        "config/ai-college-task-routing-policy.json",
        "Shortcuts that are never allowed (listed in the values).",
    ),
    (
        "C-007",
        "mission",
        TSC,
        "present",
        None,
        "A registry entry is not an implementation. A compiled program is not a correct one. A passing unit test is not a finished benchmark. A benchmark winner is not approved training data.",
    ),
    (
        "C-008",
        "mission",
        BAC,
        "partial",
        None,
        "Publish a weekly coverage report by source family, artifact type, subject, division, task and rights state: resources found, guides finished, unclassified topics, training eligibility, study attempts, passes, failures, fixes, cost, speed and compute. Show the gaps; never hide them. The next curriculum version is a draft until it is independently checked.",
    ),
    # How study is organized
    (
        "C-010",
        "structure",
        BAC,
        "missing",
        None,
        "Every course stacks four levels: 100 Foundation (words, basics, guided practice), 200 Practitioner (routine independent work and tested projects), 300 Advanced (complex work, exceptions, integrations, professional standards), 400 Specialist and Research (own design, original research, advanced capstone, review and teach-back).",
    ),
    (
        "C-011",
        "structure",
        IAM,
        "partial",
        "tests/test_dreamco_institute_registrar.py",
        "The DreamCo Institute of Autonomous Systems has five colleges: Cognitive & Algorithmic Sciences (CS), Autonomous Robotics & Physical Systems (ROBO), Systems Security & Trust Governance (GOV), Human-Machine Interaction & Design (HMI) and Autonomous Enterprise & Operations (OPS). The 55 divisions are placed in them for navigation only; this changes no ownership and approves no MasterBot mapping.",
    ),
    (
        "C-012",
        "structure",
        BAC,
        "missing",
        None,
        "New subjects outside known lists go to an unclassified review queue. They are never thrown away.",
    ),
    (
        "C-013",
        "structure",
        BAC,
        "partial",
        None,
        "Links from the university map to the 55 divisions are suggestions until the owner reviews them.",
    ),
    (
        "C-014",
        "structure",
        BCC,
        "missing",
        None,
        "All 55 divisions may start diagnostics, foundations, source discovery and rights-cleared study paths at the same time.",
    ),
    (
        "C-015",
        "structure",
        BCC,
        "missing",
        "config/buddy-coding-mastery-gate.json",
        "The coding mastery gate controls advanced production software work and high-risk privileges only, not basic exposure or unrelated subjects.",
    ),
    (
        "C-016",
        "structure",
        BCC,
        "partial",
        None,
        "Regulated, licensed, financial, medical, legal, public-benefit and government actions need separate competence, credentials, authorization and human approval.",
    ),
    (
        "C-017",
        "structure",
        BAC,
        "missing",
        None,
        "Five lessons a day means five verified original lesson packages per division, not five records or placeholders. Each week, every source with evaluation permission is assessed at least once and gaps are retested. The schedule fits the available capacity and never rewards shallow completion.",
    ),
    (
        "C-018",
        "structure",
        BCC,
        "missing",
        None,
        "Pick the next lesson, exercise, resource and test from the prerequisite graph and the mistakes seen so far. Go back to weak prerequisites before moving on.",
    ),
    # How a lesson is taught
    (
        "C-020",
        "teaching",
        BAC,
        "partial",
        None,
        "The teacher-student loop: diagnostic, prerequisite check, original explanation, worked example, guided practice, independent practice, retrieval quiz, teach-back, unseen transfer, capstone, independent scoring, remediation, spaced review, versioned progress record.",
    ),
    (
        "C-021",
        "teaching",
        BCC,
        "partial",
        None,
        "The learning loop (values copied from the curriculum file).",
    ),
    (
        "C-022",
        "teaching",
        BCC,
        "partial",
        None,
        "The teaching sequence (values copied from the curriculum file).",
    ),
    (
        "C-023",
        "teaching",
        BCC,
        "missing",
        None,
        "Every course produces these materials (values copied from the curriculum file).",
    ),
    (
        "C-024",
        "teaching",
        BCC,
        "missing",
        None,
        "Kinds of assessment (values copied from the curriculum file).",
    ),
    (
        "C-025",
        "teaching",
        BCC,
        "missing",
        None,
        "Skills taught across every subject (values copied from the curriculum file).",
    ),
    (
        "C-026",
        "teaching",
        BAC,
        "missing",
        None,
        "Every occupation task guide explains 11 things: the real task and workflow; prerequisites, skills, credentials and safety; routine, specialist and high-end tools checked against official documentation; open-source, offline and cheaper options with checked prices; what an agent can do; integrations, permissions, secrets, approval points and recovery; quality, privacy, security, accessibility, records and legal limits; time, labor, materials, software, compute, insurance and overhead; buyers, demand, competitors, offer and pricing; honest sales, proposals, delivery and support; beginner to advanced exercises, a sandbox, a capstone, an answer key, an independent test and citations.",
    ),
    (
        "C-027",
        "teaching",
        BAC,
        "missing",
        None,
        "Don't attach every software product to every job. Each task picks tools by evidence, compares alternatives and records what really integrates. A written playbook is not proof of skill or permission to do licensed work.",
    ),
    (
        "C-028",
        "teaching",
        BAC,
        "missing",
        None,
        "The agent tool catalog has 10 families: research; software and platform engineering; AI and data; office and business operations; sales and customer success; marketing and commerce; design and media; automation and integration; security and governance; field and physical operations. For every named product, check official documentation, availability, license, price, API, data location and security. Never invent integrations or prices.",
    ),
    # Proof, grades and graduation
    (
        "C-030",
        "proof",
        BCC,
        "partial",
        None,
        "Mastery thresholds (values copied from the curriculum file): subject mastery at least 90%, core exam, retrieval and application at least 85%, and never mastered from reading alone.",
    ),
    (
        "C-031",
        "proof",
        BAC,
        "partial",
        None,
        "Keep these progress states apart: discovered, rights-reviewed, summary-authored, summary-approved, assigned, studied, practiced, assessed, trained, mastered. Store source revision, asset, division, lesson, attempt, model version, test, evidence hash, score, reviewer and next action.",
    ),
    (
        "C-032",
        "proof",
        BAC,
        "partial",
        "website/skill-sim.js",
        "Mastery needs an independent assessment, practical work, an unseen task and a delayed retest. Reading alone is never mastery.",
    ),
    (
        "C-033",
        "proof",
        IAM,
        "missing",
        "tests/test_dreamco_institute_registrar.py",
        "A course credit needs a recorded assessment ID, a passed lab practicum, a passed independent holdout and a grade of C or better. A college credential needs every required credit, a GPA of at least 3.0, an independently reviewed capstone thesis, a passed oral defense and a registrar review ID.",
    ),
    (
        "C-034",
        "proof",
        IAM,
        "missing",
        None,
        "The registrar issues an internal DreamCo credential only. A transcript checksum catches changes but is not a signature. Before a credential can be checked by outsiders, the registrar needs signed-in identity, role permissions, an append-only audit log, key-backed signatures and revocation.",
    ),
    (
        "C-035",
        "proof",
        FT,
        "missing",
        "tools/validate_ai_college_graduation_evidence.py",
        "Making a course is not graduating. Graduation evidence needs source-backed tasks, a decision for all four tiers, sandbox, unseen holdout and regression passes, a safety pass, qualified human approval, finished reverse-engineering, distillation and vibe-coding labs, a real authorized distillation run with a checkpoint hash, and a capstone shared with at least three other divisions. The checker only answers ELIGIBLE_FOR_FINAL_GRADUATION_REVIEW or BLOCKED; it never awards graduation or approves training.",
    ),
    (
        "C-036",
        "proof",
        FT,
        "missing",
        "buddy/learning/ai_college_course_router.py",
        "A queued course shell is 'queued_for_course_authoring'. It is not a lesson, a study attempt, a training run or mastery, and it never approves weight training or paid compute.",
    ),
    (
        "C-037",
        "proof",
        "memory",
        "partial",
        None,
        "Buddy gets no free rein on a job until it proves it can do that job at 90%.",
    ),
    # Who does the work
    (
        "C-040",
        "tiers",
        FT,
        "missing",
        "config/ai-college-task-routing-policy.json",
        "Four execution tiers, in order: 1 AI first (digital research, planning, drafting, coding, analysis, simulation, with bounded tools); 2 robot or physical automation (only with a real physical executor, hazard assessment, interlocks and emergency stop); 3 human + AI + robot team (named roles, handoffs, stop rules, escalation, rollback); 4 human-mandatory (regulated sign-off, bedside care, legal representation, accountable judgment). A task goes by who is really responsible for it, not by assuming everything can be automated.",
    ),
    (
        "C-041",
        "tiers",
        FTP,
        "missing",
        "config/ai-college-task-routing-policy.json",
        "Tier rules (values copied from the routing policy).",
    ),
    (
        "C-042",
        "tiers",
        FT,
        "missing",
        "tools/build_ai_college_task_routing.py",
        "The 65 MasterBot lanes are 45 domain lanes (IDs 1-45) and 20 shared platform lanes (IDs 46-65). Ten supplemental domain portfolios stay separate training targets and are never relabeled as MasterBots. Exact-name matches without owner approval stay proposals, and approval does not allow routing, training or promotion.",
    ),
    (
        "C-043",
        "tiers",
        FT,
        "missing",
        "tools/build_ai_college_task_routing.py",
        "Every assigned task names its source system, pinned version, record ID, occupation code, URL and rights-review state. O*NET is preferred. A task is never made up when no mapping exists. An empty tier means pending, not 'not needed'; 'not applicable' needs a written reason and a reviewer.",
    ),
    (
        "C-044",
        "tiers",
        FT,
        "missing",
        "tools/import_onet_task_statements.py",
        "O*NET 31.0 Task Statements (CC BY 4.0, with USDOL/ETA attribution) are imported with the version and a SHA-256 of the file. The index is complete only when all 18,838 rows arrive with none skipped. Imported tasks are course-writing backlog only, need owner review, and are not training data.",
    ),
    # Sources and coverage
    (
        "C-050",
        "sources",
        BAC,
        "missing",
        "config/buddy-university-curriculum.json",
        "The university curriculum file defines the knowledge domains and source families. Source families include Hugging Face; freeCodeCamp; O*NET; official language, framework, cloud, security, database, standards and vendor documentation; maintained open-source repositories; open academic research and textbooks; government laws, data and guidance; professional standards and competency frameworks; and community practice, labeled as practitioner evidence rather than fact.",
    ),
    (
        "C-051",
        "sources",
        BAC,
        "missing",
        None,
        "For Hugging Face, refresh tag lists from the official APIs, search models, datasets and Spaces, page through bounded inventories and record each item's ID, URL, type, pinned revision, tags, query, license and terms, data provenance and splits, model architecture and limits, Space flow and dependencies, and any paging errors or limits. A tag list is not every artifact or every subject. Public availability does not mean permission to train on it.",
    ),
    (
        "C-052",
        "sources",
        BAC,
        "missing",
        "config/freecodecamp-complete-learning-path.json",
        "For freeCodeCamp, cover current and legacy certifications separately, plus lessons, workshops, labs, quizzes, projects, official videos, tutorials, articles, community and contribution paths. Keep a record for every official video ID and report missing ones. A roadmap row is not a finished guide. Without transcript and source permission, a guide stays pending and is never guessed from a title. Queuing a source never counts as studying it.",
    ),
    (
        "C-053",
        "sources",
        BCC,
        "missing",
        None,
        "Source coverage rules (values copied from the curriculum file).",
    ),
    (
        "C-054",
        "sources",
        BCC,
        "present",
        None,
        "Track source provenance, lesson attempts, results, mistakes, fixes and mastery history. Never claim mastery without current evidence.",
    ),
    # Rights, ownership and private data
    (
        "C-060",
        "rights",
        BAC,
        "partial",
        None,
        "The owner owns DreamCo-written summaries, explanations, concept maps, exercises, tests, study paths and curriculum organization, subject to law, real authorship, contributor agreements and upstream licenses. Keep the author, date, revision, provenance and ownership record with every package. This gives no rights in third-party facts, code, data, documents, videos, transcripts, music, images or weights; keep their attribution and licenses and never copy them wholesale.",
    ),
    (
        "C-061",
        "rights",
        BAC,
        "missing",
        None,
        "A user's own data stays theirs, in a separate private registry, never in the public curriculum. Study, summaries, evaluation, keeping it and training on it each need separate explicit consent. An empty manifest means nothing personal is authorized. Never quietly pull personal data from connected services or private repositories.",
    ),
    (
        "C-062",
        "rights",
        FT,
        "partial",
        None,
        "Reverse engineering only on owned or explicitly authorized targets. Third-party sources need item-level license, attribution, privacy and training-rights review. Distillation needs its own authorized run ticket and rights to the teacher's outputs. Failure traces become preference training only after the fix is verified and rights are approved. A SHA-256 is an integrity check, not a signature.",
    ),
    (
        "C-063",
        "rights",
        TSC,
        "missing",
        "training_college/core.py",
        "Clean-room license rule: noncommercial and share-alike licenses are rejected for training sources.",
    ),
    # Model training
    (
        "C-070",
        "training",
        BAC,
        "present",
        "data/training/source_registry.json",
        "Permission to read and study is separate from permission to train weights. Fine-tuning, distillation or any weight update needs asset-level training rights, a manifest, data minimization and privacy checks, a baseline, validation and holdout sets, compute and budget approval, a versioned checkpoint, regression tests and rollback. Never say Buddy's weights changed until a training run and its evaluation are recorded.",
    ),
    (
        "C-071",
        "training",
        BAC,
        "partial",
        "tools/build_dreamco_bootcamp_tokenizer_manifest.py",
        "The owner authorized tokenizer training on the first-party DreamCo Bootcamp core seed corpus only (governance/training-authorizations/dreamco-bootcamp-core-v1-owner-attestation.json). The manifest builder checks the text is DreamCo-written with no unreviewed outside text, uses only the train split, rejects personal information and secrets, records a SHA-256 and the authorization, and forbids neural weight training and distillation. The smoke run is a pipeline check, not a production tokenizer or a trained Buddy.",
    ),
    (
        "C-072",
        "training",
        TSC,
        "partial",
        "training_college/core.py",
        "Every training method follows the same life cycle: validate the config, prepare data from an authorized training split only, take bounded training steps, evaluate on a separate split, export a hash-addressed checkpoint, load and verify it, and report its capabilities.",
    ),
    (
        "C-073",
        "training",
        TSC,
        "partial",
        "training_college/core.py",
        "Promotion states are kept apart: SPECIFIED, IMPLEMENTED, COMPILED, CORRECTNESS_TESTED, SANDBOX_TESTED, BENCHMARKED, INDEPENDENTLY_VERIFIED, TRAINING_APPROVED. A winner never changes model weights on its own.",
    ),
    (
        "C-074",
        "training",
        TSC,
        "partial",
        "training_college/core.py",
        "Every metric says whether lower or higher is better, its units, tolerance and how it is combined. Improvement is measured in the right direction. The Markov baseline compares only with tasks that score sequences the same way; it is not a pass mark for clustering, retrieval, RL or decoding. Speed never makes up for wrong answers.",
    ),
    (
        "C-075",
        "training",
        TSC,
        "partial",
        "scripts/language_arena_competition.py",
        "A fair contest shares the same challenge version, input and SHA-256, expected output, correctness check and tolerance, hardware and toolchain, warm-up and repeat rules, pinned commits and a clean environment. Keep CPU and each accelerator separate. Missing memory or energy numbers are null, never zero. Record build time, cold and warm speed, median and tail latency, throughput, peak memory, artifact size, energy if available, correctness, numeric error, versions, host, commit, input hash and raw output, with repeats and confidence intervals.",
    ),
    (
        "C-076",
        "training",
        TSC,
        "missing",
        None,
        "Python, C, Rust and Swift are equal environments. Each implements the same contract in its own idiomatic way. A wrapper that launches another language does not count as that language, and a central runner never fills a missing implementation with the Python reference.",
    ),
    # Training methods
    (
        "C-080",
        "methods",
        TSC,
        "partial",
        "training_college/catalog.py",
        "The seven colleges of training methods (values copied from the Training Strategy College).",
    ),
    (
        "C-081",
        "methods",
        TSC,
        "missing",
        "training_college/catalog.py",
        "The 100 classical and statistical methods for College 0 and friends (values copied from the Training Strategy College). These are a catalog to build and measure in stages, not claims that they exist.",
    ),
    (
        "C-082",
        "methods",
        TSC,
        "missing",
        "training_college/core.py",
        "Typed capability interfaces: PredictiveEstimator, SequenceModel, Retriever, Clusterer, StateEstimator, BanditPolicy, RLAgent, GenerativeTrainer. A method declares exactly which it implements; no empty stubs or fake outputs.",
    ),
    (
        "C-083",
        "methods",
        TSC,
        "missing",
        "training_college/college_2_supervised_peft/dora_aft.py",
        "DoRA must really split magnitude and direction and show real updates to both and to the low-rank factors. Assistant-only fine-tuning (AFT) masks labels in the real data loader, collator and loss: context, padding and tool output are not targets, and packed records can't see each other.",
    ),
    (
        "C-084",
        "methods",
        TSC,
        "missing",
        None,
        "College 5 agent learning runs untrusted code only in a separate, network-disabled, resource-limited sandbox. A temporary folder is not a security boundary.",
    ),
    (
        "C-085",
        "methods",
        TSC,
        "present",
        None,
        "The Markov chain is College 0's cheap reference baseline, not a universal quality gate.",
    ),
    # The 120 models
    (
        "C-090",
        "fleet",
        BAC,
        "present",
        "config/bot-training-courses.json",
        "Buddy AI College serves the 55 domain models and the 65 MasterBots. Each of the 120 is its own model with exactly 54,342,144 trainable parameters, its own tokenizer, rights-cleared data and splits, run ticket, optimizer and checkpoint history, private holdout and evaluation.",
    ),
    (
        "C-091",
        "fleet",
        BAC,
        "missing",
        None,
        "The 512/12/8/1376/32000 architecture must pass tensor-count and tokenizer round-trip tests before any canonical training run.",
    ),
    (
        "C-092",
        "fleet",
        TSC,
        "present",
        None,
        "Never merge targets or reuse another target's artifact path, optimizer state, checkpoint, data split or evidence. Every run records target, division, method and version, runtime and language, base model, data manifest and split, tokenizer, optimizer, seed, hardware, commit, checkpoint hash and evaluation receipt.",
    ),
    (
        "C-093",
        "fleet",
        BAC,
        "present",
        None,
        "A lesson, course, synthetic dataset or architecture blueprint is not training evidence.",
    ),
    # Subjects and senses
    (
        "C-100",
        "subjects",
        BCC,
        "missing",
        None,
        "College-level knowledge domains and their tracks (values copied from the curriculum file).",
    ),
    (
        "C-101",
        "subjects",
        SGP,
        "missing",
        None,
        "Buddy College Subject Gap Program: map Buddy to every college field of study in NCES CIP 2020, find missing competence and build evidence-backed specialist teams without claiming licensed authority. Coverage rules, benchmark dimensions and starting subject families are copied in the values.",
    ),
    (
        "C-102",
        "subjects",
        BAC,
        "missing",
        None,
        "Sensory plans cover vision, hearing, touch and haptics, proprioception, balance, interoception and spatial motion; taste and smell are left out on purpose. Animal-sound study is classification and bioacoustics, never translating animal language or guessing intent. Language study covers written and spoken language, many languages, speech, validated sign language, dialects, scripts, code-switching and low-resource languages. Every sense needs rights-cleared data, its own held-out test, written limits and human review for high-impact decisions. Real sensors and robots need hardware evidence.",
    ),
]


def read_json(path: str) -> dict:
    return json.loads((ROOT / path).read_text())


def read_text(path: str) -> str:
    return (ROOT / path).read_text()


def copied_values() -> dict[str, object]:
    """Lists read straight from the old files, so the carryover can never drop one."""
    bcc, ftp, sgp = read_json(BCC), read_json(FTP), read_json(SGP)
    tsc = read_text(TSC)
    colleges = re.findall(
        r"^\| (\d) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$",
        tsc,
        re.MULTILINE,
    )
    catalog = tsc.split("## 4.", 1)[1].split("## 5.", 1)[0]
    methods = re.findall(r"^(\d{1,3})\. (.+)$", catalog, re.MULTILINE)
    return {
        "C-006": ftp["prohibited_shortcuts"],
        "C-021": bcc["learning_loop"],
        "C-022": bcc["teaching_standard"]["sequence"],
        "C-023": bcc["teaching_standard"]["artifacts"],
        "C-024": bcc["assessment_types"],
        "C-025": bcc["cross_domain_capabilities"],
        "C-030": bcc["mastery_rules"],
        "C-041": {
            "tier_order": ftp["tier_order"],
            "tiers": ftp["tiers"],
            "course_rules": ftp["course_rules"],
        },
        "C-053": bcc["source_coverage"],
        "C-080": [
            {
                "college": int(n),
                "academy": a.strip(),
                "scope": s.strip(),
                "strategies": r.strip(),
                "graduation_evidence": g.strip(),
            }
            for n, a, s, r, g in colleges
        ],
        "C-081": [{"n": int(n), "method": m.strip()} for n, m in methods],
        "C-100": [
            {"id": d["id"], "name": d["name"], "tracks": d["tracks"]}
            for d in bcc["domains"]
        ],
        "C-101": {
            "taxonomy": sgp["taxonomy"],
            "coverage_rules": sgp["coverage_rules"],
            "benchmark_dimensions": sgp["benchmark_dimensions"],
            "initial_subject_families": sgp["initial_subject_families"],
        },
    }


# Where each group now lives in the AI College (after this merge).
HOME = {
    "mission": "docs/AI_COLLEGE_MASTER_PLAN.md#rules-this-plan-keeps",
    "structure": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
    "teaching": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
    "proof": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
    "tiers": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
    "sources": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
    "rights": "docs/AI_COLLEGE_MASTER_PLAN.md#rules-this-plan-keeps",
    "training": "docs/FLEET_TRAINING_ROADMAP.md",
    "methods": "docs/FLEET_TRAINING_ROADMAP.md",
    "fleet": "config/bot-training-courses.json",
    "subjects": "docs/AI_COLLEGE_MASTER_PLAN.md#how-the-earlier-colleges-fit",
}


def build() -> tuple[str, str]:
    values = copied_values()
    items = []
    for cid, group, source, before, enforced, says in ITEMS:
        item = {
            "id": cid,
            "group": group,
            "source": source,
            "says": says,
            "before_merge": before,
            "now_in": [f"docs/AI_COLLEGE_CARRYOVER.md#{cid.lower()}", HOME[group]],
            "enforced_by": enforced,
        }
        if cid in values:
            item["values"] = values[cid]
        items.append(item)
    counts = {
        k: sum(1 for i in items if i["before_merge"] == k)
        for k in ("present", "partial", "missing")
    }
    doc = {
        "schema": "dreamco.ai_college_carryover.v1",
        "generated_by": "tools/build_ai_college_carryover.py",
        "purpose": "Every rule and message from the earlier colleges, carried into the AI College so nothing is missing.",
        "sources": SOURCES,
        "counts": {
            "items": len(items),
            **{f"before_merge_{k}": v for k, v in counts.items()},
            "enforced_by_code_or_data": sum(1 for i in items if i["enforced_by"]),
            "written_rule_only": sum(1 for i in items if not i["enforced_by"]),
        },
        "truth_boundary": "Carrying a rule into the college is not the same as meeting it. 'enforced_by' names the file that checks or implements it today; items without one are written rules that still need code.",
        "items": items,
    }
    lines = [
        "# AI College: everything carried over from the earlier colleges",
        "",
        "Generated by `tools/build_ai_college_carryover.py`. Don't edit by hand; change the builder or the old files and run it again.",
        "",
        "The learn-by-doing college builds on the earlier colleges. It doesn't replace them. This page lists every rule and message from those colleges, where it came from, and how much of it the learn-by-doing college already had before this merge. Lists copied from the old files are read straight from them, so a new entry there shows up here, and the check fails until this page is rebuilt.",
        "",
        f"**{len(items)} items.** Before this merge the learn-by-doing college already had {counts['present']}, had a weaker or different version of {counts['partial']}, and was missing {counts['missing']}. {doc['counts']['enforced_by_code_or_data']} are enforced by a file today; {doc['counts']['written_rule_only']} are written rules that still need code.",
        "",
        "Sources: "
        + ", ".join(f"`{s}`" for s in SOURCES)
        + ". Item C-037 comes from the owner's own instruction.",
        "",
        "Carrying a rule here is not proof that it is met. Only tests and measured runs are.",
        "",
    ]
    for g, title in GROUPS.items():
        lines += [f"## {title}", ""]
        for i in items:
            if i["group"] != g:
                continue
            lines.append(f"### {i['id']}")
            lines.append("")
            lines.append(i["says"])
            if "values" in i:
                v = i["values"]
                if isinstance(v, list) and v and isinstance(v[0], str):
                    lines.append("")
                    lines.append("Values: " + "; ".join(v) + ".")
                elif i["id"] == "C-080":
                    lines += [
                        "",
                        "| College | Academy | Scope | Examples | Graduation evidence |",
                        "|---|---|---|---|---|",
                    ]
                    lines += [
                        f"| {c['college']} | {c['academy']} | {c['scope']} | {c['strategies']} | {c['graduation_evidence']} |"
                        for c in v
                    ]
                elif i["id"] == "C-081":
                    lines += ["", ", ".join(f"{m['n']}. {m['method']}" for m in v)]
                elif i["id"] == "C-100":
                    lines += ["", "| Domain | Tracks |", "|---|---|"]
                    lines += [
                        f"| {d['name']} | {', '.join(t.replace('_', ' ') for t in d['tracks'])} |"
                        for d in v
                    ]
                else:
                    lines += ["", "```json", json.dumps(v, indent=1), "```"]
            lines += [
                "",
                f"From `{i['source']}`. Before this merge: **{i['before_merge']}**. "
                + (
                    f"Enforced by `{i['enforced_by']}`."
                    if i["enforced_by"]
                    else "Written rule only; still needs code."
                ),
                "",
            ]
    return json.dumps(doc, indent=1) + "\n", "\n".join(lines)


def main() -> int:
    js, md = build()
    if "--check" in sys.argv:
        stale = [
            p.relative_to(ROOT).as_posix()
            for p, t in ((OUT_JSON, js), (OUT_MD, md))
            if not p.exists() or p.read_text() != t
        ]
        if stale:
            print(
                "out of date, run tools/build_ai_college_carryover.py: "
                + ", ".join(stale)
            )
            return 1
        print("AI College carryover is up to date")
        return 0
    OUT_JSON.write_text(js)
    OUT_MD.write_text(md)
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
