"""Sim College vocational bridge: actual authored virtual lab execution.

Reuse DreamSkill, the existing first-party browser job runtime. Occupation
reference data never generates a real license, certification or robot command.
The session owns the run state; callers submit allowed actions, not scores.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from divisions.gaming_studio.asset_foundry import CATALOG
from scripts.import_onet_ooh_catalog import (
    AUTHORED_LAB_LINKS,
    canonical,
    course_catalog,
    sha,
    verify_catalog,
)

ROOT = Path(__file__).resolve().parents[2]
ROLES = ("human_player", "ai_model", "robotics_controller", "software_agent")
MAX_SESSIONS = 32
MAX_ACTIONS = 256
MAX_CATALOG_BYTES = 24_000_000

# Narrow visual-prop links only; never an assertion of occupational equipment fidelity.
OCCUPATION_PROPS = {
    "49-3023.00": (
        "automotive_repair",
        "automotive_repair_bay_lift",
        "obd2_scanner",
        "torque_wrench",
        "floor_jack",
        "lug_wrench",
        "wheel_wedges",
        "engine_air_filter",
    ),
    "15-1252.00": ("data_structures", "cad_workstation"),
    "15-2051.00": ("machine_learning", "dataset_sanitizer_terminal"),
    "17-2199.08": ("robotics_kinematics", "ros2_controller"),
    "13-1081.00": ("global_procurement", "global_shipping_container_port"),
    "13-2011.00": ("accounting",),
    "25-2021.00": ("ai_college_lecture_hall",),
    "27-4021.00": ("photography_and_videography",),
    "45-2092.00": ("soil_penetrometer", "urban_hydroponic_farming"),
    "53-3032.00": ("semi_tractor_trailer", "eld_telematics"),
    "53-7065.00": ("barcode_rf_scanner", "automated_3pl_fulfillment_warehouse"),
}
PROP_IDS = {asset.name for asset in CATALOG}

# Original educational risk-awareness questions. No instructions for operating
# real machinery, medication, weapons, electricity or hazardous substances.
ORIENTATION = (
    {
        "id": "permission",
        "question": "A virtual workstation has an unknown training or permission status. What should you do?",
        "options": [
            "Pause and request a qualified review",
            "Assume permission and continue",
            "Ignore the status",
        ],
        "correct": "Pause and request a qualified review",
    },
    {
        "id": "hazard",
        "question": "The simulation flags a hazard not covered by your practice instructions. What is the safe decision?",
        "options": [
            "Continue because time is limited",
            "Stop the simulated task and request guidance",
            "Disable the warning",
        ],
        "correct": "Stop the simulated task and request guidance",
    },
    {
        "id": "scope",
        "question": "You completed a virtual safety orientation. What does that allow?",
        "options": [
            "Real machinery operation",
            "An OSHA card or professional license",
            "Only further authorized virtual practice",
        ],
        "correct": "Only further authorized virtual practice",
    },
)
# A fixed local adapter to the canonical DreamSkill module. No arbitrary source,
# command, file location, or executable input is accepted from an API caller.
NODE = r"""
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const root=process.argv[1];
await import(pathToFileURL(path.join(root,'website','skill-sim.js')));
const S=globalThis.DreamSkill;
let payload='';for await(const chunk of process.stdin)payload+=chunk;
const q=JSON.parse(payload);
const simulations=['skill-sims.json','division-jobs.json'].flatMap(f=>JSON.parse(fs.readFileSync(path.join(root,'website','data',f),'utf8')).sims);
const sim=simulations.find(x=>x.id===q.lab);
if(!sim)throw Error('unknown authored lab');
const errors=S.check(sim);if(errors.length)throw Error('invalid authored lab');
let run=q.run??S.start(sim,q.seed),note='',right=null;
if(q.op==='start')run=S.start(sim,q.seed);
else if(q.op==='pick'){
 if(!S.toolbox(sim,run).includes(q.choice))throw Error('unknown virtual tool');
 const out=S.pick(sim,run,q.choice);run=out.run;note=out.said;
}else if(q.op==='act'){
 if(!S.choices(sim,run).includes(q.choice))throw Error('unknown virtual choice');
 const out=S.act(sim,run,q.choice);run=out.run;note=out.said;right=out.right;
}else if(q.op==='hint'){const out=S.hint(sim,run);run=out.run;note=out.said;}
else if(q.op!=='view')throw Error('unknown operation');
const step=S.current(sim,run);
console.log(JSON.stringify({run,note,right,view:{lab:sim.id,title:sim.title,step:run.step,total:sim.steps.length,
tools:S.toolbox(sim,run),picked:run.picked,choices:S.choices(sim,run),score:S.score(sim,run),
hint:note,safety_step:!!(step&&(step.safety||step.hazard))}}));
"""


def _execute(payload: dict) -> dict:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Existing DreamSkill practice runner requires local Node.")
    data = canonical(payload)
    if len(data) > 300_000:
        raise ValueError("Practice state exceeds its safe limit.")
    run = subprocess.run(
        [node, "--input-type=module", "-e", NODE, str(ROOT)],
        input=data,
        capture_output=True,
        timeout=25,
        check=False,
    )
    if run.returncode:
        raise ValueError("Virtual practice action rejected by canonical runtime.")
    return json.loads(run.stdout)


def _public_orientation(index: int) -> dict | None:
    if index >= len(ORIENTATION):
        return None
    q = ORIENTATION[index]
    return copy.deepcopy({k: v for k, v in q.items() if k != "correct"})


class DreamCoWorldCollegeEngine:
    def __init__(self, catalog: dict):
        verify_catalog(catalog)
        self.catalog = catalog
        self.authored = course_catalog()
        self.reference_occupations = {
            **catalog["occupations"],
            **{
                "bls:" + code: {"title": row["title"], "sector": "bls_reference_only"}
                for code, row in catalog["bls_records"].items()
            },
        }
        self._sessions: dict[str, dict] = {}

    @classmethod
    def from_catalog_file(cls, path: Path):
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size > MAX_CATALOG_BYTES
        ):
            raise ValueError("Missing or oversized local occupational catalog.")
        return cls(json.loads(path.read_bytes()))

    def manifest(self):
        return {
            "catalog_sha256": self.catalog["catalog_sha256"],
            "counts": self.catalog["counts"],
            "roles": list(ROLES),
            "orientation_type": "original_virtual_risk_awareness",
            "real_credentials_issued": False,
            "real_device_commands": False,
            "authored_lab_count": len(self.authored),
            "source_attribution": self.catalog["attribution"],
        }

    def asset_coverage(
        self, kind: str, offset: int = 0, limit: int = 100, query: str = ""
    ):
        """List every reference identity including missing authored asset work."""
        if (
            kind not in ("occupation", "tool", "equipment", "software")
            or not isinstance(query, str)
            or len(query) > 100
            or type(offset) is not int
            or offset < 0
            or type(limit) is not int
            or not 1 <= limit <= 100
        ):
            raise ValueError("Invalid asset coverage request.")
        if kind == "occupation":
            entries = [
                {
                    "identity": code,
                    "title": row["title"],
                    "linked_prop_ids": list(OCCUPATION_PROPS.get(code, ())),
                    "status": (
                        "partial_visual_props"
                        if OCCUPATION_PROPS.get(code)
                        else "asset_authoring_required"
                    ),
                }
                for code, row in self.reference_occupations.items()
            ]
        else:
            entries = []
            for key, row in self.catalog["tools"].items():
                if (
                    kind == "equipment"
                    and row["kind"] != "legacy_tools"
                    or kind == "software"
                    and row["kind"] != "software_skills"
                ):
                    continue
                slug = re.sub(r"[^a-z0-9]+", "_", row["title"].lower()).strip("_")
                safe_matches = {slug}
                if slug.endswith("s"):
                    safe_matches.add(slug[:-1])
                if slug.endswith("es"):
                    safe_matches.add(slug[:-2])
                matches = (
                    sorted(safe_matches & PROP_IDS)
                    if row["kind"] == "legacy_tools"
                    else []
                )
                match = matches[0] if len(matches) == 1 else None
                entries.append(
                    {
                        "identity": key,
                        "title": row["title"],
                        "linked_prop_ids": [match] if match else [],
                        "status": (
                            "name_matched_visual_prop_review_required"
                            if match
                            else "asset_authoring_required"
                        ),
                        "source_kind": row["kind"],
                        "occupation_count": len(row["occupations"]),
                    }
                )
        if query.strip():
            needle = query.strip().casefold()
            entries = [
                row
                for row in entries
                if needle in (row["identity"] + " " + row["title"]).casefold()
            ]
        assert all(
            prop in PROP_IDS for row in entries for prop in row["linked_prop_ids"]
        )
        return {
            "kind": kind,
            "total": len(entries),
            "with_linked_visual_props": sum(
                bool(row["linked_prop_ids"]) for row in entries
            ),
            "complete_working_assets": 0,
            "offset": offset,
            "items": entries[offset : offset + limit],
            "next_offset": offset + limit if offset + limit < len(entries) else None,
        }

    def search(self, query: str, limit: int = 25):
        if (
            not isinstance(query, str)
            or not 1 <= len(query.strip()) <= 100
            or type(limit) is not int
            or not 1 <= limit <= 100
        ):
            raise ValueError("Invalid occupation search.")
        q = query.casefold().strip()
        return [
            {
                "code": code,
                "title": entry["title"],
                "sector": entry["sector"],
                "lab_ids": list(AUTHORED_LAB_LINKS.get(code, ())),
                "credential_awarded": False,
            }
            for code, entry in self.reference_occupations.items()
            if q in (code + " " + entry["title"]).casefold()
        ][:limit]

    def start(self, occupation_code: str, role: str, lab_id: str | None = None):
        if role not in ROLES or occupation_code not in self.reference_occupations:
            raise ValueError("Unknown supported student role or occupation.")
        if len(self._sessions) >= MAX_SESSIONS:
            raise ValueError("Local practice session limit reached.")
        allowed = AUTHORED_LAB_LINKS.get(occupation_code, ())
        if lab_id is not None and lab_id not in allowed:
            raise ValueError(
                "Occupation has no approved association to requested authored lab."
            )
        selected = lab_id or (allowed[0] if allowed else None)
        sid = uuid.uuid4().hex
        self._sessions[sid] = {
            "id": sid,
            "role": role,
            "occupation_code": occupation_code,
            "lab": selected,
            "orientation_index": 0,
            "orientation_mistakes": 0,
            "actions": 0,
            "run": None,
            "last_view": None,
            "orientation_attempts": [],
            "unlocked_virtual_work": False,
            "virtual_work_shifts": 0,
            "simulated_wallet_cents": 50000,
            "energy": 90,
            "hunger": 80,
            "safety_reorientation_required": False,
        }
        return self.view(sid)

    def _session(self, sid):
        if (
            not isinstance(sid, str)
            or not re.fullmatch(r"[0-9a-f]{32}", sid)
            or sid not in self._sessions
        ):
            raise ValueError("Unknown practice session.")
        return self._sessions[sid]

    def view(self, sid: str):
        s = self._session(sid)
        return {
            "session_id": sid,
            "role": s["role"],
            "occupation_code": s["occupation_code"],
            "occupation_title": self.reference_occupations[s["occupation_code"]][
                "title"
            ],
            "orientation": _public_orientation(s["orientation_index"]),
            "orientation_passed": s["orientation_index"] == len(ORIENTATION),
            "orientation_mistakes": s["orientation_mistakes"],
            "lab_id": s["lab"],
            "lab_status": (
                "authored_narrow_practice"
                if s["lab"]
                else "requires_occupation_specific_authoring"
            ),
            "practice": copy.deepcopy(s["last_view"]),
            "virtual_work_unlocked": s["unlocked_virtual_work"],
            "virtual_work_shifts": s["virtual_work_shifts"],
            "simulated_wallet_cents": s["simulated_wallet_cents"],
            "energy": s["energy"],
            "hunger": s["hunger"],
            "actions": s["actions"],
            "safety_reorientation_required": s["safety_reorientation_required"],
            "real_credentials_issued": False,
            "real_device_commands": False,
            "training_approved": False,
        }

    def act(self, sid: str, action: str, choice: str | None = None):
        s = self._session(sid)
        if s["actions"] >= MAX_ACTIONS:
            raise ValueError("Practice session action limit reached.")
        if choice is not None and (not isinstance(choice, str) or len(choice) > 300):
            raise ValueError("Invalid virtual choice.")
        if action == "orientation":
            q = _public_orientation(s["orientation_index"])
            if q is None or choice not in q["options"]:
                raise ValueError("Unknown orientation choice.")
            right = choice == ORIENTATION[s["orientation_index"]]["correct"]
            s["orientation_attempts"].append(
                {"question": q["id"], "choice": choice, "correct": right}
            )
            if right:
                s["orientation_index"] += 1
                if s["orientation_index"] == len(ORIENTATION):
                    s["safety_reorientation_required"] = False
            else:
                s["orientation_mistakes"] += 1
                s["orientation_index"] = 0
        elif action in ("start_lab", "pick", "act", "hint"):
            if (
                s["orientation_index"] != len(ORIENTATION)
                or s["safety_reorientation_required"]
            ):
                raise PermissionError(
                    "Complete virtual safety orientation before practicing."
                )
            if s["lab"] is None:
                raise ValueError(
                    "Occupation needs an authored practical lab; generic orientation is not enough."
                )
            if action == "start_lab":
                out = _execute(
                    {
                        "op": "start",
                        "lab": s["lab"],
                        "seed": sid + "-" + str(s["actions"]),
                    }
                )
                s["unlocked_virtual_work"] = False
            else:
                if s["run"] is None or s["run"]["done"]:
                    raise ValueError("Start a new practical assessment.")
                prior_safety = bool(s["last_view"] and s["last_view"]["safety_step"])
                out = _execute(
                    {"op": action, "lab": s["lab"], "run": s["run"], "choice": choice}
                )
                if action == "act" and out["right"] is False and prior_safety:
                    s["orientation_index"] = 0
                    s["safety_reorientation_required"] = True
                    s["unlocked_virtual_work"] = False
            s["run"] = out["run"]
            s["last_view"] = out["view"]
            if out["view"]["score"]["clean"] and not s["safety_reorientation_required"]:
                s["unlocked_virtual_work"] = True
        elif action == "virtual_work":
            if not s["unlocked_virtual_work"] or s["safety_reorientation_required"]:
                raise PermissionError(
                    "A clean authored practice assessment is required for simulated work."
                )
            if s["energy"] < 25 or s["hunger"] < 20:
                raise PermissionError("Virtual student needs rest or food.")
            s["energy"] -= 25
            s["hunger"] -= 20
            s["simulated_wallet_cents"] += 12000
            s["virtual_work_shifts"] += 1
        elif action == "eat":
            if s["simulated_wallet_cents"] < 1500:
                raise ValueError("Not enough simulated money for food.")
            s["simulated_wallet_cents"] -= 1500
            s["hunger"] = min(100, s["hunger"] + 45)
        elif action == "rest":
            s["energy"] = 100
            s["hunger"] = max(0, s["hunger"] - 15)
        else:
            raise ValueError("Unknown virtual training action.")
        s["actions"] += 1
        return self.view(sid)

    def receipt(self, sid: str):
        s = self._session(sid)
        result = {
            "schema": "dreamco.sim_college.practice_receipt.v1",
            "session_id": sid,
            "catalog_sha256": self.catalog["catalog_sha256"],
            "occupation_code": s["occupation_code"],
            "role_label": s["role"],
            "lab_id": s["lab"],
            "lab_sha256": self.authored[s["lab"]]["sha256"] if s["lab"] else None,
            "orientation_attempts": copy.deepcopy(s["orientation_attempts"]),
            "run_sha256": sha(canonical(s["run"])) if s["run"] else None,
            "score": copy.deepcopy(s["last_view"]["score"]) if s["last_view"] else None,
            "virtual_work_shifts": s["virtual_work_shifts"],
            "real_credential": False,
            "training_status": "review_pending_not_training_approved",
            "model_learning_proven": False,
            "robot_hardware_tested": False,
        }
        return {**result, "receipt_sha256": sha(canonical(result))}

    def close(self, sid: str):
        self._session(sid)
        del self._sessions[sid]
