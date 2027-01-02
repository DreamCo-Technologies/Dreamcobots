# Local backend

Local, cloud, and hybrid are modes. This file does not start a server.

## Local

Pros: files stay on the Mac. Cons: no shared adapter, and a laptop sleep stops the process.

## Cloud

Pros: the Pages site stays up. Cons: secrets must be set in GitHub, not in a file.

## Hybrid

Pros: local notes plus the public Pages site. Cons: the two copies can disagree.

## Start, stop, status

Do not run a hidden always-on process from this page. Status is the daily Actions job. Start and stop for a local process belong to the owner terminal, not a committed script with a secret.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [website/local-backend.html](website/local-backend.html)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
