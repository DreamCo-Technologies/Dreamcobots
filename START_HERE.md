# Start here

[What the repository has and what needs setup](docs/REPOSITORY_OWNER_GUIDE.md) · [All website pages](https://dreamco-technologies.github.io/Dreamcobots/repository-guide.html)

**Buddy is the easy way to use this GitHub project.**

You can talk in normal words. Buddy translates.

## Go next

**[Finish plan: what is done, what is next, and who does it](docs/PROJECT_FINISH_PLAN.md)** · [Find your study path](https://dreamco-technologies.github.io/Dreamcobots/dreamco-institute.html)

1. [Easy words](buddy/easy_github/WORDS.md) — issue, pull request, CI → ticket, change request, robot check
2. [Say this](buddy/easy_github/SAY_THIS.md) — copy-paste sentences
3. [Map](buddy/easy_github/MAP.md) — rooms of the house
4. [Easy GitHub tool](buddy/easy_github/buddy_easy_github.py)

```bash
python3 buddy/easy_github/buddy_easy_github.py say "what's broken"
```

## What this project is

DreamCo is a large helper-bot project. There is a long official list of specialists (`App_bots/`) and a website. A name on the list is **not** the same as "this helper is fully live." Buddy will tell you the difference when you ask.

## What we already built in recent work

- Intelligent ticket cleaner (noisy robot tickets)
- Bot production-profile completeness tool
- Big lists: what Grok can do + suggestions
- Reasoning techniques + learning strategies catalogs
- This Easy GitHub layer

Details: [reports/GROK_CHAT_SESSION_SNAPSHOT.md](reports/GROK_CHAT_SESSION_SNAPSHOT.md)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
