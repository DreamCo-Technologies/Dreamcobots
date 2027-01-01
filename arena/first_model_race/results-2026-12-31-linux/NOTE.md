# Superseded by results-2027-01-01-linux

Kept for the record. These numbers came from the first version of the judge, which had two faults that a review found:

- **Memory is too high for small programs.** The judge measured each run straight from its own Python process, and on Linux that counts about 13 MB of the judge's memory as the contender's. C showed 17.3 MB here; measured through `tools/memwrap.c` it uses 3.0 MB. Python and JavaScript are affected much less.
- **"Same every run" for Blood was not measured.** Blood ran once, so repeatability is unknown, not "yes".

Speed, correctness and code size are unaffected. Use `results-2027-01-01-linux` for every number.
