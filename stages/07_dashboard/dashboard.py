"""Truth dashboard assembled from persisted evidence, never hand-entered success counters."""
from __future__ import annotations
import json, sqlite3
from pathlib import Path

def build_dashboard(registry_path:str|Path,progress_db:str|Path,output_path:str|Path)->dict:
    registry=json.loads(Path(registry_path).read_text())
    rows=registry.get("divisions",[])
    if registry.get("schema")=="dreamco.canonical_120_division_catalog.v1":
        if registry.get("canonical_division_count")!=120 or len(rows)!=120:
            raise ValueError("canonical division catalog must contain exactly 120 divisions")
        scope="all_120_divisions"
        masterbot_count=sum(row.get("division_type")=="masterbot" for row in rows)
        domain_count=sum(row.get("division_type")=="domain" for row in rows)
        if masterbot_count!=65 or domain_count!=55:
            raise ValueError("canonical division catalog must preserve the 65/55 split")
    else:
        scope="masterbot_only_partial_inventory"
        masterbot_count=len(rows)
        domain_count=0
    con=sqlite3.connect(str(progress_db))
    try:
        progress=con.execute("SELECT state,COUNT(*) FROM learner_progress GROUP BY state").fetchall()
    except sqlite3.OperationalError: progress=[]
    finally: con.close()
    counts={state:0 for state in ("NOT_STARTED","IN_PROGRESS","LAB_PASSED","TEACH_BACK_VERIFIED")}
    counts.update(dict(progress))
    result={"schema":"dreamco.bootcamp_truth_dashboard.v2","canonical_divisions":len(rows),
      "inventory_scope":scope,"masterbot_divisions":masterbot_count,"domain_divisions":domain_count,
      "learner_progress_by_state":counts,"verified_masteries":counts["TEACH_BACK_VERIFIED"],
      "generated_from":str(registry_path)+" + learner_progress SQLite evidence",
      "training_checkpoint_count":0,"trained_model_claim":False,
      "truth_boundary":"Division identity and learner progress are separate from model training. No checkpoint or benchmark is claimed unless a separately verified artifact is supplied."}
    Path(output_path).parent.mkdir(parents=True,exist_ok=True)
    Path(output_path).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result
