# GameTitan local graphics workshop

The existing game builder at `website/game-builder.html#game-graphics` is the game-graphics entry point; the GameTitan scene editor and vibe-game builder link to it. It does not replace the universal genre engine. It is a deterministic first-party procedural graphics compiler, not a trained image model.

## Create, inspect, apply and export

1. Describe a visual direction (space, forest, ocean, desert or arcade), optionally pixel, rounded or angular sprite styling, and explicit role colors (for example, wall red or sky #204060). Unsupported style requests return an explicit error rather than inventing a graphic.
2. Optionally select a PNG or JPEG that you own or are authorized to study. Confirm rights first. The browser validates the file signature and bounded dimensions before decoding; maximum 16 MiB, 4096 × 4096 pixels. It analyzes a local sample at most 128 × 128 pixels, returning quantized color frequencies, transparency, average luminance, visible sample bounds and a sampled luminance-edge density, not inferred source code or authorship. If the dimensions divide evenly by a user-specified square tile size, the report includes arithmetic grid dimensions; it does not purport to discover sprite boundaries.
3. Choose whether to blend aggregate inspected colors into the original theme. No source pixel arrays, logos, paths, shapes, or sprites are copied into output. This does not certify copyright clearance.
4. Generate an original 7-cell atlas (floor, wall, coin, goal, hazard, player and sky, each 64 × 64). Download a PNG or SVG atlas and a JSON manifest declaring coordinates, transparency, colors and the procedural recipe. Exported graphics contain no source image or external dependencies.
5. Apply to the game. The existing 2D board draws original tile and sprite primitives; the existing 3D projection receives the palette. The game saves the validated graphics recipe and palette and reloads them locally. Gameplay rules are unchanged. Download 4K scene PNG redraws the current playable 2D board at 3840 × 2160 with its aspect ratio preserved and sky-colored margins; the live editor size and game state do not change. It does not enlarge the small atlas or claim 4K real-time device performance.

## Verification

Run `node --test tests/game-graphics.test.mjs tests/buddy-game-and-4d.test.mjs tests/gametitan-studio-page.test.mjs` for the offline contracts. The existing GameTitan core workflow runs the graphics regression tests. The existing Pages read-only browser workflow runs `node --test tests/game-graphics.browser.test.mjs` with Playwright Chromium for real local file upload, authorization, image analysis, preview, rendering, downloads and game-save restoration. All evidence concerns only those tested scopes.

Current limitations: no GPU shader decompilation, arbitrary third-party SVG/engine asset execution, PBR/normal maps, animation extraction, 3D texture mapping, material reconstruction, trained model inference, or evidence of console/mobile-native deployment. The 3D view changes colors, not actual material maps. Any future import of shaders, vector source, meshes or externally provided assets requires bounded static parsing, authorized inputs and measured rendering checks; never run untrusted shaders or code merely to inspect them.
