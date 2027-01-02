# GitHub Pages copy-paste

The published site is https://dreamco-technologies.github.io/Dreamcobots/
It still builds from the main branch, folder /, not from GitHub Actions.
The buttons are in website/, so the root page now links to them.

Paste this into the other chat:

The Dreamcobots Pages site is https://dreamco-technologies.github.io/Dreamcobots/
Open https://dreamco-technologies.github.io/Dreamcobots/website/actions.html for the Actions buttons and scan block.
Open https://dreamco-technologies.github.io/Dreamcobots/website/index.html for the Buddy site.
The root page links both. Do not look for a second Pages site. Dreamco and DreamCo-Command-Center have no Pages site.
To publish from Actions instead of the branch root: Settings, Pages, Build and deployment, Source, GitHub Actions.
The workflow is deploy-buddy-pages.yml. The token here cannot change that setting.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/preview_github_pages_local.mjs](tools/preview_github_pages_local.mjs)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
