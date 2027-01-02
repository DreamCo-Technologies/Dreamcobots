# Voice and image cloning: what is real

Checked 2026-12-29 by running the code. All 170 `media_studio` tests pass. They prove the plumbing and safety checks work, not that the output sounds or looks real.

## Short answer

DreamCo has the building around a voice service: consent, permissions, audio checks, labels, and an engine slot. It does not yet have its own trained voice or picture model. Nothing in the repository can clone a voice at ElevenLabs quality today.

## Part by part

| Part | What it does now | State |
|---|---|---|
| Consent, authorization, watermarks, audio checks | Refuses cloning without permission and labels the result | Working and tested |
| `buddy/speech/` (Buddy's own voice) | Plays a tone for each letter at the pitch of the sample | Runs, but is not speech. In a test, a 110 Hz sample gave a 112 Hz tone and 220 Hz gave 218 Hz. |
| `media_studio/engines/voice_synth.py` (own voice model) | Real design with 4.1 million parameters, plus a 0.8 million vocoder | Never trained, and has the design gaps below |
| `media_studio/engines/moss_tts_nano.py` | Connects to MOSS-TTS-Nano, an outside model that can run on a normal processor | Adapter tested; model not installed or tried here |
| `buddy/media/voice.py` | Connects to Chatterbox, an outside model | Adapter only; `VOICE_STUDIO.md` says that project was retired |
| `buddy/picture/` (own pictures) | Draws colored blocks on a 96 by 64 image | Runs, but does not copy a person or style |
| `media_studio/engines/image_diffusion.py` (own picture model) | Real design with 20 million parameters | Never trained |
| `buddy/media/image.py` | Connects to Stable Diffusion 1.5 with IP-Adapter | Adapter only; needs the model and enough memory |
| Lip sync and video | Small designs with 2.0 and 0.6 million parameters | Never trained |

## Why the own voice model cannot speak yet

1. **It ignores order.** Shuffling the input shuffled the output in exactly the same way. The model needs positions.
2. **It has no timing.** Letters are stretched evenly across the sound. Real speech needs a duration or alignment step.
3. **Its pitch is a rough stand-in.** The training file says so.
4. **Its vocoder has no training script.** This is the part that turns the model's output into sound.
5. **It has no approved training recordings.**

Fix the first four before spending any free GPU time.

## Compared with ElevenLabs

| Feature | ElevenLabs | DreamCo |
|---|---|---|
| Quick clone | About 1 to 5 minutes of audio | No working model |
| Professional clone | At least 30 minutes; 3 hours is best | No working model |
| Checks it is your voice | Yes, for professional clones | Consent and authorization code is tested |
| Ready to use | Yes | No |
| Runs on your own computer | Not checked | That is the design |

The ElevenLabs facts come from [its cloning page](https://start.elevenlabs.io/voice-cloning/v5) and [a pricing guide](https://magichour.ai/blog/elevenlabs-pricing).

## The $0 route

1. **A service you run.** Put an openly licensed model behind DreamCo's consent, screens, and labels. You own the service; the model stays credited to its makers. Try MOSS-TTS-Nano first because the adapter exists. Its license was reported inconsistently, so confirm the official file. Qwen3-TTS is reported as Apache-2.0 and is the backup.
2. **Your own model.** Fix the gaps above, then train on [LibriTTS-R](https://openslr.org/141/): 585 hours, 2,456 speakers, CC BY 4.0, credit required. Start with a small part on a free GPU.
3. **Buddy learns the workflow.** Save the settings, listening scores, and mistakes from both routes as lessons.

Do not train on another service's output unless its terms allow it. Do not use the released F5-TTS weights in a paid product, because they are reported as non-commercial.

A free model trained on free hardware can become clear and useful. Matching ElevenLabs with a $0 budget is not a realistic promise.

## How to judge it

Use 20 sentences the model has never seen, and only voices with written permission. Record word errors, speaker similarity, seconds of work per second of audio, and scores from at least five listeners who don't know which clip is which.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_image_distillation.py](tests/test_buddy_image_distillation.py)
- [tests/test_image_training_corpus.py](tests/test_image_training_corpus.py)
- [tests/vision-image-route.test.mjs](tests/vision-image-route.test.mjs)
