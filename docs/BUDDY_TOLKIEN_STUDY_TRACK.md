# Buddy Tolkien Studies — Expanded Course and Study Guide

**Canonical track ID:** `tolkien`  
**Existing curriculum:** Eight lessons in `config/buddy-study-resources-1101-1200-expansion.json`  
**Extended study path:** Twelve additional units in `config/buddy-tolkien-study-track.json`  
**Status:** Study path defined; exact external course URL pending user input; no lessons are claimed completed.

This guide extends the existing Tolkien study track. It does not replace it, create a competing scheduler, or claim that Buddy has already studied the resources. The canonical resource IDs 1176–1189 remain the discovery set. The scheduler must use the existing track ID and retain lesson evidence.

## Course integration status

The user has asked to add a specific course to Buddy's Tolkien training and all Tolkien study guides. The exact course title, URL, provider and materials were not present in the retrieved project conversation context. The course slot is therefore explicitly marked `NEEDS_USER_SUPPLIED_COURSE_REFERENCE`. Do not guess a course or silently substitute a different one. When the user supplies the URL or course file, attach its metadata to the canonical track, inspect its terms and item-level rights, map each module to the units below, and update the cross-guide links.

## Existing resource set

- 1176 — Tolkien Estate: official biographical, bibliographic and rights reference
- 1177 — Tolkien Society: scholarly events, publications and research
- 1178 — Digital Tolkien Project: digital humanities, corpus methods and metadata
- 1179 — Journal of Tolkien Research: peer-reviewed scholarship
- 1180 — Tolkien Studies: peer-reviewed research
- 1181 — Elvish Linguistic Fellowship: scholarship about Tolkien's constructed languages
- 1182 — Tengwestië: linguistic scholarship and analysis
- 1183 — Mythopoeic Society: comparative literature and mythology
- 1184 — Mythlore: peer-reviewed mythopoeic scholarship
- 1185 — University of Maryland Tolkien bibliography: research discovery
- 1186 — University of Leeds Tolkien-Gordon Collection: archival catalog
- 1187 — Bodleian Libraries Tolkien resources: archival context
- 1188 — LotR Project: unofficial secondary data visualization; verify claims
- 1189 — Tolkien Gateway: community-edited research lead; verify claims

Catalog presence is not proof of access, reading, license, ingestion, or mastery.

## Extended twelve-unit study path

1. **Tolkien's scholarly formation and intellectual context** — construct a dated, cited biography from authorized catalog records and licensed scholarship; separate established facts from interpretation.
2. **Philology as a method** — explain comparative philology, historical linguistics, textual transmission, manuscript variation and evidence standards.
3. **Historical language families** — compare independently sourced Old English, Old Norse, Finnish and other relevant language-family histories using rights-cleared linguistic data.
4. **Phonology and sound change** — explain phonemes, allophones, sound laws, sound change and reconstruction using original examples unrelated to Tolkien's protected languages.
5. **Morphology and syntax** — analyze agglutination, inflection, case, number, tense, derivation and syntax with independent language datasets.
6. **Tolkien's language invention as a scholarly subject** — summarize published scholarly analysis of language evolution, internal consistency and authorial process; do not reproduce protected lexicons, scripts or generate language content.
7. **Writing systems and manuscript studies** — compare public-domain writing systems and scholarly manuscript description; discuss Tengwar only at a high level through authorized commentary, without reproducing its characters or charts.
8. **Comparative mythology and source criticism** — compare public-domain myth traditions and independently licensed scholarship; cite variants, provenance and uncertainty.
9. **Mythopoeia and literary architecture** — evaluate how language, history, myth, narrative and culture interact as abstract literary systems; use independent public-domain works for examples.
10. **Archives, bibliography and digital humanities** — create a source graph from public catalog metadata with stable IDs, dates, editions, rights state and uncertainty.
11. **Reception, adaptation and scholarly debate** — compare peer-reviewed interpretations and adaptation criticism without copying protected dialogue, scripts, art or audiovisual materials.
12. **Research capstone and oral defense** — submit an original, cited research brief, annotated bibliography, provenance ledger, rights review and recorded rubric; defend claims and uncertainty.

## Practical assignments and evidence

- Build a source chronology with citations and distinguish fact, inference and disputed interpretation.
- Create a comparative language-family diagram using independent, rights-cleared linguistic datasets.
- Produce original phonology/morphology exercises that do not imitate or extend Tolkien's invented languages.
- Write a comparative mythology paper using public-domain source editions whose translation/edition rights have been checked.
- Build a knowledge graph from bibliographic and archival metadata, preserving source IDs and uncertainty.
- Produce a literature review that compares at least two scholarly interpretations and notes disagreements.
- Complete a capstone with citations, rights ledger, originality review and independent scoring.

Each assignment must record: lesson ID, exact resource IDs, source URLs, access date, edition/revision, item-level rights status, learner artifact hash, rubric version, evaluator version, score, reviewer, timestamp, remediation and completion state. A source being listed or opened is not a completed lesson.

## Rights and content boundaries

The Tolkien Estate's public guidance and archival repositories impose restrictions on Tolkien texts, artwork, maps, invented languages and scripts, readings and derivative materials. DreamCo must not treat public visibility, search indexing, open access, library catalog access or a course enrollment as permission to copy or train on protected materials.

- Tolkien novels, appendices, letters, scans, audio, audiobooks and transcripts are not approved training data by default.
- No verbatim reproduction or bulk ingestion of Tolkien text.
- Do not reproduce protected invented-language lexicons, scripts, charts, maps, artwork, characters, settings or distinctive story expression.
- Study Tolkien's linguistic work through licensed scholarly commentary and high-level analysis; use independent examples and public-domain linguistic corpora for hands-on language exercises.
- Every article, course module, dataset, translation, image and recording needs its own rights/terms review for the intended activity.
- Unknown or conflicting rights are BLOCKED. Course access is not a training license.
- Keep benchmark holdouts separate from study material and training.
- No model-weight training is authorized by this curriculum.

Official references:
- [Tolkien Estate — Frequently Asked Questions and Links](https://www.tolkienestate.com/frequently-asked-questions-and-links/)
- [Marquette University — J.R.R. Tolkien Collection: Use of the Manuscripts](https://www.db.mu.edu/library/archives/Mss/JRRT/about.php)
- [Tolkien Society](https://www.tolkiensociety.org/)
- [Journal of Tolkien Research](https://scholar.valpo.edu/journaloftolkienresearch/)
- [Digital Tolkien Project](https://digitaltolkien.com/)

## Mastery standard

Buddy may mark a unit mastered only after completing its original assignment, passing the unit rubric, satisfying provenance and rights checks, and passing a separate unseen assessment. Reading a summary, indexing metadata, or generating a study plan does not count. Mastery must be versioned and independently auditable.

## Current truthful state

- Existing eight-unit Tolkien curriculum: defined and registered.
- Extended twelve-unit study path: defined in this PR.
- Exact external course requested by the user: awaiting its URL/title; not guessed.
- Resource ingestion/transcripts: not performed.
- Buddy lesson evaluations: not run.
- Model weights trained on Tolkien material: none; not authorized.

## Division and scheduler integration

The existing eight foundational Tolkien curriculum areas and twelve advanced units are registered in `config/buddy-course-track-registry.json` and exposed through `buddy.learning.course_track_registry`. The study path is available as a shared elective to all 55 canonical domains and 65 MasterBot lanes; it is not a mandatory specialization for unrelated work. The 55-domain and 65-lane distinction is preserved, and unresolved specialist ownership remains review-required.

The scheduler creates queued lesson plans only. It does not mark Buddy as having studied a unit. Completion still requires an original artifact, citations, item-level rights review, rubric result, independent unseen assessment and reviewer evidence. The exact additional Tolkien course slot remains pending a specific course URL; no unrelated course has been substituted.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_study_dataset.py](tools/buddy_study_dataset.py)
- [tools/build_buddy_benchmark_guide_queue.py](tools/build_buddy_benchmark_guide_queue.py)
- [tools/build_buddy_source_study_queue.py](tools/build_buddy_source_study_queue.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
