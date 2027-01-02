# Buddy + Xbox One X + Cross-Game Companion

**Status:** Initial cross-game adapter contracts and Fortnite aggregate-metrics validation are implemented. Xbox hardware execution, live Epic API connectivity, microphone/voice integration, and authenticated Actions dispatch remain unverified/not implemented.

## Architecture
- **Xbox One X:** runs the selected retail game. Do not assume a third-party overlay can be injected into Fortnite or another retail game.
- **Companion display:** open the Buddy Game Companion page on a phone, tablet, PC, or supported browser while the Xbox runs the game. A second display is the practical simultaneous-use path.
- **Buddy backend:** owns identity, session persistence, consent, model routing, adapter services, and approved actions. Keep provider credentials server-side.
- **Game adapters:** normalize supported observations and metrics. Each adapter declares its data scope and capabilities.
- **GitHub Actions:** GitHub-hosted or explicitly configured self-hosted runners execute repository workflows. The Xbox is a client/monitor, not a runner host.

## Fortnite support boundaries
1. Companion coaching, session notes, practice goals, and manually entered match outcomes use the generic session contract.
2. Epic's public Fortnite Data API supplies aggregate island engagement metrics such as plays, minutes played, peak concurrent players, unique players, and retention. It is creator/island analytics, not private player match stats.
3. Creator-island instrumentation can use Fortnite Creative Analytics devices and Creator Portal reporting.
4. No claim of per-player live match telemetry, controller control, game-memory access, or automated gameplay. No code injection, private account scraping, or anti-cheat bypass.

## Universal adapter contract
Implement the GameAdapter protocol in buddy/games/contracts.py. Each adapter must use a stable lowercase game_id; expose a display name and explicit capability set; validate provider/user observations before storage; state whether data is manual, public aggregate, user-exported, or official account-authorized; honor consent, deletion, retention, and export policy. Unknown games can still use generic user-entered session notes. They must not be labeled as having live telemetry until a verified adapter exists.

## Xbox One X setup and test procedure
1. Keep the console in **Retail Mode** to play Fortnite. Developer Mode is separate; switching into it is for app development/testing and retail games do not run there.
2. On a phone/tablet/PC connected to the same account, open https://dreamco-technologies.github.io/Dreamcobots/website/game-companion.html.
3. Select Fortnite, start a session, and record a practice goal or post-match note. The first static companion build stores notes only in that browser's local storage.
4. Use the Buddy page/Command Center separately for assistant conversations and project controls. The static GitHub Pages chat is a UI preview, not a live LLM endpoint.
5. In a development checkout, run: python -m unittest discover -s tests -p 'test_buddy_game_adapters.py' -v
6. For physical Xbox validation, verify page readability at TV distance, navigation, reconnect behavior, and that Fortnite remains in Retail Mode. No physical console test is claimed.

## Run control and evidence

The repository already has a governed web run console: open the Actions Control Room, choose **Run Buddy jobs from this authorized device**, then select a registered job in Buddy Control Panel. Each **Run with Buddy** link opens a prefilled GitHub issue; the user submits it, and the default-branch router checks the GitHub login against the Buddy operator/owner registry and live repository write permission before dispatch. Only registered workflows and declared inputs are accepted. The caller cannot choose a branch. Money-tier and destructive jobs are blocked; owner-only jobs require an owner. The browser page stores no GitHub token.

This works from a phone, tablet, PC, or supported app browser that can sign in to GitHub. It does not make the device a runner: GitHub-hosted or approved self-hosted runners execute the workflow. The current Buddy in-app chat is not yet wired to invoke this same router directly; that requires an authenticated server-side endpoint and a durable action receipt.

The companion dashboard reads recent GitHub Actions run summaries from the public Dreamcobots repository and links to the Actions control room. It does not store a GitHub token in browser code and does not dispatch workflows. Authenticated workflow dispatch/re-run must be added behind Buddy's authenticated backend with owner authorization, CSRF protection, an allowlist of workflow IDs, input validation, approval for expensive/destructive jobs, and a durable action receipt. Never place a PAT in Xbox/browser local storage.

The dashboard can monitor runs from any device with a browser. Actual jobs execute on GitHub-hosted or approved self-hosted runners. A self-hosted runner must be a separate supported host, not the Xbox One X.

## Next production gates
- Connect the dashboard to an authenticated backend run-list endpoint for private repositories and pagination beyond the public preview.
- Implement allowlisted, owner-authenticated workflow dispatch and rerun endpoints; do not expose GitHub credentials to clients.
- Add server-backed session storage, account export/deletion, retention controls, and consent.
- Add a documented Epic Data API client after pinning its current Swagger contract and rate limits.
- Add game-specific adapters only with official or user-authorized data sources.
- Run exact-branch CI and the unit test command above; then validate on actual Xbox One X hardware.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [website/game-companion.html](website/game-companion.html)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
