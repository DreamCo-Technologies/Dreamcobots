# How Buddy finishes and cares for this project

This is the working method for fixing failures, merging old work, and publishing. Buddy, ChatGPT, Grok, Claude, or a person can follow it. Buddy explains each step in plain words when asked. Following the playbook does not give Buddy permission to merge, publish, spend, or delete.

See [the finish plan](PROJECT_FINISH_PLAN.md) for what is done and what comes next.

## The nine steps

1. **Look first.** Read the newest state of the branch, pull request, and checks. Do not trust an old summary.
2. **Read the real error.** Open the failing check's log and find the first error, not the last line.
3. **Decide whose failure it is.** See if the same check fails on `main`. If it does, say so and look for an existing fix.
4. **Fix the cause.** Never delete, skip, or weaken a test to make a check pass. If a test is out of date, explain why before changing it.
5. **Rebuild generated files.** Change the source, then run its generator. Do not edit generated files by hand.
6. **Test everything the change touches.** Run the same test groups GitHub runs, not only the new test.
7. **Scan for secrets, then read the result.** Only push after reading a clean result. Never put the scan and the push in the same command.
8. **Ask before anything that cannot be undone.** That covers merging, publishing, closing someone's work, spending money, and changing account settings.
9. **Report honestly.** Say what passed, what still fails, what was not tested, and what only the owner can do.

## Merging old pull requests without losing work

1. Check whether `main` already has the work.
2. If it does not, merge the old branch and keep both sides where they conflict.
3. If the old branch no longer fits, copy over only the missing parts and test them.
4. Combine a small group into one pull request, and use a merge commit so the originals are credited.
5. Close an old pull request only after its work is in `main`, with a note saying where each part went.

## Words to use for status

| Word | Meaning |
|---|---|
| Planned | It is written down. |
| Built | The code exists. |
| Tested | Automatic tests pass. |
| Live | It was checked on the running service. |
| Production ready | Every item in the [readiness contract](PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md) has proof. |

## Mistakes already made here

- A push went out in the same command as the secret scan, before the result was read. The hits were false alarms, but step 7 exists because of it.
- A local test run missed a group that GitHub runs. Step 6 now says to run the same groups.
- The website build passed while the live site used a different publishing route, so most listed addresses did not exist. Check the live route, not only the build.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_local_repository.py](tools/buddy_local_repository.py)
- [tools/build_buddy_revenue_playbook_queue.py](tools/build_buddy_revenue_playbook_queue.py)
- [website/grok-buddy-playbook.html](website/grok-buddy-playbook.html)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
