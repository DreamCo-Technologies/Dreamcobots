# Biomedical 45M specialist division categories

This registry records the owner-authorized biomedical domain-division IDs in a namespace separate from the 65 MasterBot IDs.

| Domain division ID | Division | Existing MasterBot identity |
|---:|---|---|
| 23 | DreamBiotech | MasterBot 23 remains DreamLegal |
| 47 | DreamScience | MasterBot 47 remains DreamBenchmark |
| 48 | DreamHealth | MasterBot 48 remains DreamKnowledge |

DreamHealth and DreamScience already have 45,038,208-parameter domain-model specifications in `config/domain-55-training-registry.json`. This registry assigns their approved domain-division IDs without changing their existing MasterBot mappings. DreamBiotech is added as a 45M specialist model category target; it is not represented as a trained or independently verified model.

The numeric ID collision is intentional only across the two explicitly separate namespaces. No MasterBot package, routing owner, or shared-platform service is silently renamed or overwritten.

All three targets remain `SPECIFIED_NOT_TRAINED`. Production training remains blocked until rights-cleared datasets, per-division tokenizer and holdout artifacts, scientific review, signed run authorization, independent evaluation, and release evidence exist. Biomedical use is educational and synthetic/reference-data only; no clinical decisions or identifiable human genomic data are allowed.
