# Buddy Website Build Sync

The static website build now has a generated Buddy status file. Future Buddy audits can refresh the go-live site data without redesigning the pages.

## Synced Metrics

- Product bot files: 1470
- Native runnable candidates: 1236
- Partial product bots: 222
- Product bots needing core runtime: 12
- Completion queue: 232
- Free model/resources: 100
- Professional API routes: 52
- Creative Studio production tracks: 3

## Website Files

- `website/data/buddy-site-status.json`
- `website/buddy-site-sync.js`

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
