# Science, Medicine, College, and Human–AI–Robot Curriculum Expansion

## Implementation
- stages/02_curriculum/ingest_college_and_med.py creates JSONL resource-candidate metadata from OpenFDA drug-label metadata, PubChem compound metadata, O*NET task CSV exports, and a local course metadata catalog.
- stages/02_curriculum/capability_matrix.py validates the mandatory four-layer AI/robot/human/triad collaboration matrix.
- stages/02_curriculum/capability_collaboration_matrix.schema.json defines the JSON Schema contract.

## Usage
    python stages/02_curriculum/ingest_college_and_med.py --openfda-query 'openfda.generic_name:ibuprofen' --pubchem-query caffeine --onet-csv data/onet/Task_Statements.txt --course-catalog-json data/course_catalog_metadata.json --output data/resource_candidates/science-college.jsonl

Course catalog input is a JSON array of metadata objects with source_id, HTTPS source_url, title, provider, academic_level, subjects, and optional license_claim. Claims remain unverified.

## Rights controls
The ingestor fetches bounded metadata only. It does not download full textbooks, lecture notes, research papers, videos, transcripts, or complete drug labels. It does not infer that a public URL or public-domain-looking API response grants model-training or redistribution rights. Every item is emitted as UNKNOWN_UNVERIFIED and pending item-level review; commercial-training and redistribution permissions are false.

Before any source is used for fact extraction, derivatives, redistribution, or model-weight training, review exact item evidence through contracts/license_policy.yaml and the Stage 01 policy gate. OpenStax, MIT OCW, Yale, Stanford, LibreTexts, PMC, arXiv, DailyMed, FDA, PubChem, ChEMBL, and other providers do not share one universal license. Verify each item, edition, contributor, and applicable terms.

## Clinical and physical safety
- Drug-label and compound metadata are educational references, not personalized treatment recommendations.
- No generated lesson may provide autonomous prescribing, diagnosis, dosing decisions, medication dispensing, surgery, or clinical actuation.
- Clinical decisions and patient-specific recommendations require qualified professional review and current jurisdiction-specific sources.
- Robot actuation and lab automation require device-specific validation, access controls, physical safety systems, and authorized human supervision.
- Human overrides are audit evidence, not automatically approved training examples. Reuse requires separate privacy, rights, quality, and training authorization.

## Evidence states
catalogued -> rights_review_pending -> policy_reviewed -> lesson_authored -> safety_reviewed -> sandbox_tested -> human_reviewed -> capability_assessed -> approved_for_specific_use

Metadata is not a lesson, trained model, certified capability, or commercial release.
