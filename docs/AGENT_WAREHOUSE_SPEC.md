# DreamCo Agent Warehouse — Build Specification

Status: IMPLEMENTED. Page: `website/agent-warehouse.html`.
Built: 2026-12-30 by Grok, at the repository owner's request, on this pull request.
Owner: Irean Jordan (DreamCo-Technologies/Dreamcobots).
Spec author: Meta Muse. The specification below is unchanged in requirements.

## 1. Purpose

Build a visual multi-agent command center — the "Agent Warehouse" — for
Dreamcobots. It is a simulated warehouse/lab floor where each coding AI the
owner pays for has its own station/computer and a clearly defined job, so:

- every agent knows what its job is, and
- the owner can see, at a glance, who owns what in the repository right now,
  and switch an agent's task when priorities change.

This is an understanding/coordination surface, not decoration: every status
shown must trace to real GitHub state or be explicitly labeled as a seed /
sample assignment.

## 2. Agents and stations

One station per agent, rendered on a warehouse floor (bays/desks with a
computer, agent name, role badge, and a status light):

| Agent | Default role |
|---|---|
| Muse | Integrator / reviewer: triage, PR review, merge order, failing-gate fixes in its own PRs |
| ChatGPT / Codex | Builder: feature and fix PRs in its assigned lane |
| Claude | Builder / merger: implementation, fixing and merging PRs (current activity) |
| Google Antigravity | Builder: implementation in its assigned lane |
| Grok | Builder / research: implementation and investigation in its assigned lane |

Roles are defaults, not hard limits; the current assignment (section 5) is
the source of truth for what an agent is doing now.

## 3. Station detail panel

Clicking (or keyboard-focusing + Enter on) a station opens a detail panel
showing, for that agent:

- role (from the table above, editable assignment overrides it),
- current task (issue/PR number + title, linked),
- branch name and PR link, when one exists,
- CI status for the PR's exact head commit (passing / failing / pending /
  unknown — never guessed),
- blockers, if recorded on the assignment,
- last-updated timestamp of the data being shown.

## 4. Live data, with honest fallback

- Fetch live data from the public GitHub API for
  `DreamCo-Technologies/Dreamcobots`: open pull requests and open issues
  (unauthenticated GETs are sufficient; the repo is public). Show counts and
  lists from that data. Context: on the evening of 2026-12-30 there were
  52 open PRs (31 draft, 21 ready) — the page must compute this live, not
  hard-code it.
- If the API is unreachable or rate-limited, fall back to clearly labeled
  seed assignments ("Sample assignment — live GitHub data unavailable").
  Never fabricate live status, CI results, or merge readiness.
- Show a visible "data as of <time>" / stale indicator, and a refresh button.
- No tokens, secrets, or credentials in the page. Public API only.

## 5. Task switching

The owner can reassign any agent to a different open issue or PR:

1. In the agent's detail panel, pick a target from the live list of open
   issues/PRs (searchable by number/title).
2. The page generates:
   - a copy-ready prompt for that external tool, containing: repo, issue/PR
     link, the team rules (section 6), branch naming, and the instruction to
     work only on that assignment and report back via its PR; and
   - a prefilled GitHub link (new issue or issue comment URL with title/body
     query parameters) that records the assignment in GitHub.
3. Assignments persist in `localStorage` so the floor reflects the owner's
   last decisions on reload, and can be cleared/reset to seed assignments.
4. The UI must state plainly: external tools (ChatGPT/Codex, Claude,
   Antigravity, Grok) are assigned via GitHub + the copy-ready prompt — the
   page does not control them directly and cannot press their buttons.
   Muse assignments are the exception: Muse executes its assigned task
   directly when the owner gives it to Muse.

## 6. Team rules (display in the page and embed in generated prompts)

1. One issue / one owner / one branch / one PR. No two agents on the same
   branch; no two agents owning the same issue.
2. No overlapping batch merges. Anti-pattern: #21172 (23 PRs), #21174
   (17 PRs), and #21175 (15 PRs) all batch-merging overlapping work into
   `main` at the same time. One batch at a time, with a stated merge order,
   or none.
3. Reviewer is not the author. A PR is reviewed by an agent (or the owner)
   who did not write it.
4. Merge only when Code Trust Gate **and** Full System Certification pass on
   the PR's exact head commit. "Passed locally" or "passed on an older
   commit" does not count.
5. Draft PRs do not finish themselves. The owning agent either finishes the
   draft (marks it ready with passing exact-head CI) or hands it off
   explicitly in a PR comment naming the new owner. Never merge a draft
   as-is.

## 7. Draft PR lifecycle (note for the owner)

A draft PR is a work-in-progress signal, not a finished deliverable: it
cannot be merged until it is marked ready, and marking it ready is the
owning agent's declaration that exact-head CI passes and the work is
complete. If a draft sits untouched, its owner must either resume it, hand
it off explicitly, or close it — stale drafts are how overlapping work and
merge tangles start. This spec PR itself follows that rule: it stays draft
until Claude builds the page on it (or a successor PR) and the gates pass.

## 8. Suggested implementation shape

- Single self-contained HTML file with inline CSS/JS, placed following the
  repo's static-site conventions: `website/agent-warehouse.html` (the repo
  already has many standalone pages under `website/`, e.g.
  `website/buddy-command-center.html`; do not duplicate that page — this is
  the multi-agent warehouse, distinct from the Buddy command center).
- No build step, no external CDN dependencies, no secrets.
- Accessible: stations are real buttons, detail panel is keyboard reachable,
  status is conveyed by text as well as color.
- If repo tests/catalogs require registering a new page, use the repo's own
  generator/registration process; never hand-edit generated catalogs,
  registries, or inventory files.

## 9. Acceptance criteria

- [x] Warehouse floor renders with all five agent stations, each showing
      name, role, current assignment summary, and status.
- [x] Clicking a station opens its detail panel with role, current task,
      branch/PR, CI status, and blockers (section 3).
- [x] Open PR/issue counts and lists come from the live public GitHub API;
      with the network blocked, the page shows labeled seed data and a
      visible stale/unavailable notice instead of invented status.
- [x] Task switching works end to end: pick an open issue/PR, get a
      copy-ready prompt and a prefilled GitHub assignment link; assignment
      persists across reload via `localStorage` and can be reset.
- [x] Team rules (section 6) are visible in the page and included in every
      generated assignment prompt.
- [x] UI states that external tools are assigned via GitHub, not controlled
      directly; Muse assignments are executed by Muse directly.
- [x] No secrets, no broken relative links introduced by the page.

## 10. Validation steps for the builder

1. Render check: open the page locally (file:// or a static server) and
   confirm the floor, panels, and task-switch flow work; check the browser
   console for errors.
2. JS syntax check (e.g. `node --check` on extracted JS, or equivalent).
3. Test both data paths: live API success, and API failure/rate-limit
   fallback with labeled seed data.
4. Run the repo tests that validate website pages / markdown catalogs /
   file registries that apply to the files you touched; register the page
   only via repo generators if required (section 8).
5. Push on your own branch, open/update the PR, and merge only when Code
   Trust Gate + Full System Certification pass on the exact head commit,
   after review by someone who is not the author.

## 11. Out of scope

- Direct control of ChatGPT/Codex, Claude, Antigravity, or Grok accounts.
- Authenticated GitHub writes from the page (assignment is recorded via the
  prefilled GitHub link the owner confirms).
- Changes to generated catalogs/registries by hand.

## 12. Build notes

- Tests: `python3 -m unittest tests.test_nav_agent_warehouse`.
- The repository has more than 2,000 open issues, and anonymous GitHub API
  access is limited to 60 requests an hour. The page loads every open pull
  request, the exact open-issue count, and the 100 most recently updated
  issues. "Search all of GitHub" finds any other open item.
- A live snapshot is reused for up to five minutes within one browser tab.
  Refresh always fetches again. Data older than ten minutes is marked stale.
- Seed assignments follow the suggested owners in the production-readiness
  plan (pull request #21185). They stay labeled as suggestions until the
  owner assigns a task.
- CI is read from the check runs and commit statuses of the exact head
  commit. Cancelled, missing, or unread checks give `unknown`, never
  `passing`. The two required gates are listed separately.
- The page enforces rule 1 by refusing a second owner for the same item or
  branch. GitHub cannot prefill a comment, so the prefilled link opens a new
  issue. A second link opens the task so the prompt can be pasted there.
- When GitHub is unavailable, assignments the owner saved stay visible and
  are labeled as saved without live status.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_nav_agent_warehouse.py](tests/test_nav_agent_warehouse.py)
