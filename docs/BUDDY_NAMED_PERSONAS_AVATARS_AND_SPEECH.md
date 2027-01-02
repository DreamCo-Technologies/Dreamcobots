# Named Buddy Personas, Custom Avatars & Speech

## User experience

Users may create multiple independently named Buddy characters. Each character has its own:
- display name and personality trait profile;
- optional self-described race, ethnicity, heritage, culture, community, religion, or worldview;
- avatar appearance selections (visual style, skin tone, hair, clothing, cultural attire, accessories, and background);
- speaking language/locale, user-authored regional pronunciation notes, rate, pitch, expressiveness, and pronunciation dictionary.

The user may leave any identity field blank, use their own wording, select multiple affiliations, change settings, or delete a local profile. There is no closed identity taxonomy.

## Separation and dignity requirements

- Race, ethnicity, religion, or community labels never automatically set avatar appearance, personality, dialect, accent, ability, or values.
- Appearance is chosen independently by the user. A text identity label is not a visual-generation prompt unless the user explicitly asks to use it that way.
- Regional speech settings are pronunciation and delivery preferences, not permission to caricature a group or imitate a real person's voice.
- Custom names are character display names; the assistant remains transparent that it is AI.
- Professional, safety, privacy, consent, and truthfulness controls cannot be overridden by personality settings.

## Speech adapter contract

PersonaRegistry.speak(persona, text, adapter) validates the persona and delegates to a real SpeechAdapter.synthesize implementation with the selected voice settings. It does not generate fake audio or claim that a provider is connected. Provider credentials and provider-specific voice IDs belong in a secure integration layer, not public profile exports.

Voice cloning or use of a real person's voice requires a separate provider workflow with verified identity, adult status where applicable, explicit voice-use consent, documented rights, revocation handling, and synthetic-media disclosure. The persona engine does not grant such permission.

## Persistence and integration status

The Python registry can write owner-scoped JSON files in its configured local directory. The Pages studio saves multiple profiles in browser local storage and exports JSON. Neither behavior is account sync, encrypted server persistence, or a production multi-tenant service.

Before server persistence, add authenticated owner scoping, encryption at rest and in transit, authorization tests, audit trails, retention/deletion controls, backup deletion, consent receipts, and recovery tests.

## Acceptance tests

- Multiple named personas remain independent and owner-scoped.
- User-selected appearance is not derived from race, ethnicity, religion, or culture.
- Speech settings are passed unchanged to a real adapter and adapter errors propagate.
- Invalid rate/pitch/expressiveness values fail closed.
- No voice-cloning authorization is implied by selecting a preset or regional voice style.
- Local Pages storage is clearly disclosed as browser-only.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_custom_rewards.py](tools/buddy_custom_rewards.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_custom_rewards.py](tests/test_buddy_custom_rewards.py)
