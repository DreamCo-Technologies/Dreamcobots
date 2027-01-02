# Buddy Capabilities Catalog

## Purpose

The catalog is Buddy's canonical capability map. It turns sources, tasks, tools and human goals into a compact learning graph so Buddy learns efficiently instead of repeatedly ingesting the same material.

## Capability lifecycle

`discovered -> sourced -> packaged -> practiced -> validated -> mastered -> production_proven -> continuously_improved`

A capability is not considered mastered from text exposure alone. It needs evidence from practical execution, transfer and regression testing.

## Capability record

Each capability should contain:

- stable capability ID
- human-readable name
- category
- prerequisites
- source IDs
- source provenance
- knowledge package IDs
- tools required
- free/local alternatives
- task families
- benchmark IDs
- sandbox profile
- validation rules
- failure modes
- remediation strategy
- regression tests
- estimated learning time
- estimated operating cost
- confidence
- mastery state
- last verified version/date
- real-world productivity value

## Learning efficiency engine

Buddy should prioritize capabilities using:

`capability_gap × user_value × transfer_value × evidence_quality × source_authority × learning_speed / cost`

Prefer capabilities that unlock many downstream capabilities. Build prerequisites first and reuse mastered components rather than relearning them.

## Capability families

### Knowledge and learning
- reading comprehension
- research
- source discovery
- fact verification
- summarization
- synthesis
- tutoring
- curriculum design
- spaced repetition
- retrieval practice
- multimodal learning

### Software engineering
- HTML/CSS/JavaScript
- Python
- Java
- Kotlin
- TypeScript
- APIs
- databases/SQL
- Git/GitHub
- testing
- debugging
- code review
- architecture
- CI/CD
- cloud
- containers
- observability
- security
- performance
- dependency management
- repository modernization

### AI/ML
- prompt design
- evaluation
- model routing
- embeddings
- RAG
- agents
- tool use
- multimodal AI
- computer vision
- speech
- video understanding
- model fine-tuning where authorized
- synthetic data
- simulation
- reinforcement learning concepts

### Business and productivity
- market research
- customer discovery
- sales research
- lead qualification
- CRM workflows
- proposals
- quoting
- bookkeeping assistance
- reporting
- scheduling
- document automation
- customer support
- operations
- process improvement
- business-plan development
- competitive analysis

### Money-making assistance
- freelance services
- productized services
- software tools
- digital products
- education products
- content businesses
- affiliate marketing
- lead generation
- local-business automation
- ecommerce assistance
- marketplace research
- resale/flipping research
- job/freelance opportunity discovery
- automation consulting
- data products
- templates
- micro-SaaS ideas
- simulation/training products

### Creative production
- books
- scripts
- music
- video
- games
- 3D
- graphic design
- web design
- interior design
- construction/blueprint workflows
- educational simulations

### Human services and government
- government-service navigation
- benefits/resource discovery
- forms assistance
- public-data research
- nonprofit workflows
- grant research
- procurement research
- accessibility
- education support
- workforce planning

## Universal capability rule

When a user asks Buddy to do something new:

`goal -> capability graph -> identify gaps -> find sources -> learn -> sandbox -> benchmark -> remediate -> retest -> execute -> explain -> save reusable capability`

The resulting capability becomes available to future users only after evidence-backed validation.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_opportunity_catalog.py](tools/buddy_opportunity_catalog.py)
- [tools/build_buddy_bootcamp_resource_catalog.py](tools/build_buddy_bootcamp_resource_catalog.py)
- [tools/build_buddy_library_seed_catalog.py](tools/build_buddy_library_seed_catalog.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_opportunity_catalog.py](tests/test_buddy_opportunity_catalog.py)
