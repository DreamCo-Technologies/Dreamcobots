# Attribution: DreamCo Occupation Synthesis Pack (built with O*NET® 31.0 data)

Internal SKU id: `DP-ONET-OCC-SYN` (internal identifier only; a buyer-facing id will be decided before any listing).

Copy this text, unchanged, into any copy or derivative of O*NET®-derived content from this package.
Sources: https://www.onetcenter.org/license_db.html and https://creativecommons.org/licenses/by/4.0/legalcode (both read 2026-10-05 CT).

## Required attribution (O*NET® 31.0 Database, modified by DreamCo)

This dataset includes information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license (https://creativecommons.org/licenses/by/4.0/). O*NET® is a trademark of USDOL/ETA. DreamCo has modified all or some of this information. USDOL/ETA has not approved, endorsed, or tested these modifications. The O*NET® Database is sponsored by USDOL/ETA and developed by the National Center for O*NET Development (source: https://www.onetcenter.org/database.html). DreamCo's changes are listed in MODIFICATIONS.md. The O*NET® material is provided as-is under CC BY 4.0, including its disclaimer of warranties (Section 5).

## Crosswalk (only when crosswalk content is included)

Crosswalk Files by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA) are licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). The CIP crosswalk is based on data from the National Center for Education Statistics. Source: https://www.onetcenter.org/crosswalks.html.

## Courtesy citations (public domain)

- Occupational codes follow O*NET-SOC 2019, which is based on the 2018 Standard Occupational Classification, U.S. Bureau of Labor Statistics (https://www.bls.gov/soc/). BLS asks that it be cited as the source (https://www.bls.gov/opub/copyright-information.htm).

## Rules that travel with the data

- Keep the version number in the O*NET® credit ("O*NET 31.0 Database", not "O*NET Database").
- Keep the modification and non-endorsement sentences whenever O*NET® values have been edited, filtered, ranked or combined.
- Use "O*NET" only as an adjective followed by a generic noun ("built with O*NET® data"), with the ® symbol, never possessive or plural, and never in a way that implies USDOL/ETA sponsorship or endorsement.
- Do not add terms or technical measures that restrict a recipient's CC BY 4.0 rights in the O*NET®-derived values.

Package 0.0.2 ships a 44-occupation sample. Per-field license split: `license.onet_derived_fields` in each row of `sample/occupations.jsonl` are O*NET® content (CC BY 4.0); `license.dreamco_fields` are DreamCo-derived.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_bootcamp_seed_data.py](tools/build_dreamco_bootcamp_seed_data.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
