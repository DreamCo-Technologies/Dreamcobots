# DreamCo Buddy Bootcamp — Hydraulic Power System Visual Lesson

**Entry:** DBC-VIS-2026-12-04-02  
**Topic:** How a basic hydraulic power system moves energy through fluid  
**School:** Engineering and Skilled Trades (`engineering_and_skilled_trades`)  
**Candidate divisions:** DreamMaintenance (34) primary; DreamTrade (12) collaborator — owner mapping approval pending.  
**Novelty:** Repository search found no dedicated hydraulic power circuit visual lesson. This is a search-based check, not proof of zero overlap.

## Learning objectives
Learners can identify the reservoir, pump, directional control valve, actuator, return path, and pressure-relief function; trace flow; explain the introductory distinction between flow and pressure; describe energy conversion; and distinguish a conceptual schematic from an engineered design.

## Plain-language explanation
A hydraulic system transmits energy using liquid. The reservoir stores fluid. A pump driven by an external prime mover moves fluid. A directional control valve routes flow. The actuator (shown as a cylinder) converts fluid power into linear movement. Fluid returns to the reservoir. A pressure-relief device provides a protective path when pressure reaches its set limit. Actual behavior depends on circuit design, component ratings, fluid properties, load, and operating conditions.

## Visual elements and relationships
- Reservoir: stores and supplies working fluid.
- Pump: creates flow; it does not independently guarantee a particular pressure. Pressure develops in response to resistance/load and circuit conditions.
- Directional control valve: changes where flow is routed.
- Cylinder actuator: converts hydraulic power into linear force and motion.
- Return line: completes circulation.
- Pressure-relief branch: limits excessive pressure by diverting flow according to its design and setting.
- Arrows: show simplified intended flow direction.

## Key takeaways
Follow the arrows; distinguish flow from pressure; understand that load and resistance influence pressure; recognize valve and relief functions. Real hydraulic equipment can store dangerous energy. Never build, modify, loosen, or service a pressurized system as a classroom exercise.

## Hands-on exercise — safe and unpressurized
Using paper cards or a whiteboard, arrange six component labels into the flow path. Draw supply and return arrows and add a relief branch. Explain what changes when the directional valve routes flow to the opposite cylinder port. Do not use powered or pressurized equipment.

## Teach-back questions
1. What does the pump supply?
2. What determines the pressure that develops?
3. How does the directional valve change actuator movement?
4. Why is a return path necessary?
5. What is the role of the relief valve?
6. Why is this image insufficient to build or service a real machine?

## Accessibility alt text
Original schematic on a pale background. A blue line shows fluid leaving a reservoir, passing through a pump and directional control valve, and entering a cylinder actuator. A blue return line runs back to the reservoir. An orange branch rises from the pressure line, passes visibly through a labeled pressure-relief valve symbol, and returns to the reservoir. A footer summarizes energy transfer from prime mover to pump, fluid, actuator, and useful motion. The drawing is marked conceptual, not a construction or service drawing.

## Assessment rubric (0–3 each; 12 total)
- Component identification: 0 mostly incorrect; 1 some correct; 2 all major components; 3 all components and functions.
- Flow tracing: 0 cannot trace; 1 supply only; 2 supply and return; 3 supply, return, and relief branch.
- Conceptual reasoning: 0 confuses pressure/flow; 1 partial distinction; 2 explains pump/pressure relationship; 3 explains relationship and limitations.
- Safety and transfer: 0 unsafe proposal; 1 recognizes some hazards; 2 rejects pressurized practice; 3 explains stored-energy hazard and need for qualified procedures.

Proposed review threshold: 9/12, with no safety-critical misconception. This is a proposed rubric, not an assessment result.

## Provenance and rights
- Original DreamCo SVG and lesson text; no third-party image or expressive text used.
- Source URL: none; creator: DreamCo original; creation date: 2026-12-04.
- Third-party license: not applicable. Attribution if published: “DreamCo original educational schematic.”
- Display/adaptation: eligible for owner review; adaptation subject to owner approval.
- Model-weight training: **not approved**; separate explicit authorization and dataset/experiment review required.
- Introductory factual content requires subject-matter review before instructional release.

## Evidence boundaries
Locally authored: yes. Hashes recorded: yes. Repository integration: merged via PR #19106. Repository CI: selected workflows succeeded; other unrelated workflows were cancelled. Lab executed: no. Automated learner assessment: no. Engineering SME review: pending. Learner accessibility review: pending. Model training: not performed. Mastery: not established.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_buddy_bootcamp_coverage.py](tools/audit_buddy_bootcamp_coverage.py)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_source_bootcamp_planner.py](tools/buddy_source_bootcamp_planner.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
