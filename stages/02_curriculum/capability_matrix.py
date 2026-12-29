"""Validation and defaults for the mandatory Buddy capability/collaboration matrix."""
from __future__ import annotations
from typing import Any
LAYERS=("cognitive_analytical","physical_precision","judgment_empathy","joint_workflow")
# Each layer has exactly one accountable executor; robots or AI may never own human judgment.
LAYER_EXECUTORS={"cognitive_analytical":"ai_buddy","physical_precision":"robots","judgment_empathy":"humans","joint_workflow":"triad_team"}
def default_capability_matrix()->dict[str,Any]:
    return {"schema":"dreamco.capability_collaboration_matrix.v1","layers":[
      {"task_layer":"cognitive_analytical","primary_executor":"ai_buddy","core_strengths_responsibilities":["research synthesis","structured analysis","planning","uncertainty reporting"],"handoff_protocol":"Buddy provides evidence, confidence, limitations, and a structured human-review brief for consequential decisions."},
      {"task_layer":"physical_precision","primary_executor":"robots","core_strengths_responsibilities":["bounded repeatable manipulation","instrumented movement","telemetry and status reporting"],"handoff_protocol":"Robots act only within validated workcells and approved motion envelopes; stop on proximity, fault, or lost communication."},
      {"task_layer":"judgment_empathy","primary_executor":"humans","core_strengths_responsibilities":["ethical judgment","accountability","empathy","contextual exception handling","high-stakes approval"],"handoff_protocol":"A qualified and authorized person retains final approval for clinical, legal, safety-critical, and other consequential actions."},
      {"task_layer":"joint_workflow","primary_executor":"triad_team","core_strengths_responsibilities":["coordinated planning","verified handoffs","outcome review","auditable feedback"],"handoff_protocol":"Record task state, actor, permissions, evidence, overrides, and outcome; use feedback only under separate privacy and training authorization."}],
      "safety_constraints":["No autonomous diagnosis, prescribing, dispensing, surgery, or clinical actuation.","No physical robot actuation without hardware-specific safety validation and human authorization.","Human overrides are audit events, not automatically approved training examples."],"human_approval_required":True}
def validate_capability_matrix(value:Any)->list[str]:
    if not isinstance(value,dict): return ["capability_matrix_not_object"]
    errors=[]
    if value.get("schema")!="dreamco.capability_collaboration_matrix.v1": errors.append("invalid:capability_matrix.schema")
    layers=value.get("layers")
    if not isinstance(layers,list) or len(layers)!=4: return errors+["capability_matrix_requires_exactly_four_layers"]
    seen=set()
    for i,layer in enumerate(layers):
        p=f"capability_matrix.layers[{i}]"
        if not isinstance(layer,dict): errors.append(f"invalid:{p}"); continue
        key=layer.get("task_layer")
        if key not in LAYERS or key in seen: errors.append(f"invalid:{p}.task_layer")
        seen.add(key)
        if key not in LAYERS or layer.get("primary_executor")!=LAYER_EXECUTORS[key]: errors.append(f"invalid:{p}.primary_executor")
        items=layer.get("core_strengths_responsibilities")
        if not isinstance(items,list) or not items or any(not isinstance(x,str) or not x.strip() for x in items): errors.append(f"invalid:{p}.core_strengths_responsibilities")
        if not isinstance(layer.get("handoff_protocol"),str) or not layer["handoff_protocol"].strip(): errors.append(f"invalid:{p}.handoff_protocol")
    if seen!=set(LAYERS): errors.append("capability_matrix_missing_required_layer")
    constraints=value.get("safety_constraints")
    if not isinstance(constraints,list) or not constraints or any(not isinstance(x,str) or not x.strip() for x in constraints): errors.append("invalid:capability_matrix.safety_constraints")
    if value.get("human_approval_required") is not True: errors.append("capability_matrix_human_approval_must_be_required")
    return errors
