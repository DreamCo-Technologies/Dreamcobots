# Buddy 100-Interface Studio

**Status:** Implemented visual preset catalog and client-side switcher; adapter-backed features remain gated.  
**Canonical UI:** `website/buddy.html`  
**Manifest:** `website/data/buddy-ui-interface-manifest.json`  
**Schema:** `ui_interface_manifest.schema.json`

## Architecture

Buddy uses one renderer and four independent slots rather than 100 separate applications:

1. **Grid shell** — pane arrangement, docking, focus, terminal, HUD, board, and dashboard layouts.
2. **Theme tokens** — background, surface, text, muted text, accent, border, and font.
3. **Persona/media** — text/symbolic avatar, connected voice, or consent-verified likeness.
4. **Input/output** — Markdown text, voice/push-to-talk, terminal-style input, or code-and-chat.

The manifest contains exactly 100 uniquely identified presets, grouped into the ten categories supplied in the product brief. The five anchor experiences are Clean Thread, IDE Co-Pilot, JARVIS HUD, FaceTime Video Call, and Unified Omnichannel Inbox.

## GitHub Pages testing

1. Open `website/buddy.html` on the published GitHub Pages site.
2. Select **View mode** in the Buddy header.
3. Search or filter by category, sensory mode, persona support, or work context.
4. Choose **Use this view**. The selection is saved in browser local storage and does not clear the current conversation DOM.
5. Reload the page to verify that the chosen interface is restored.
6. Reset to Clean Thread to restore the default.

The gallery, filters, theme changes, and local selection are client-side and can be tested on GitHub Pages without provider credentials.

## Runtime truth and limitations

All 100 entries currently have `availability: layout_preview` and `previewOnly: true`. The gallery changes shared presentation tokens and selected layout styling; it does not claim that all specialized modules exist. An IDE terminal, browser automation, omnichannel provider inbox, 3D avatar, AR overlay, biometric sensor, or live hardware telemetry requires its own connected and tested module.

GitHub Pages is static hosting. It cannot safely host provider secrets, private model inference, persistent workers, or authenticated server-side execution. On `github.io`, Buddy explicitly labels its local specialist match and task packet as a preview. It does not claim that an LLM answered, a provider was called, code ran, or a repository task started.

## Consent and media

Any preset marked `consentRequired: true` remains preview-only. Before likeness or voice cloning is enabled, the runtime must verify a signed consent record (or documented estate/next-of-kin authorization where applicable), the approved media profile, provenance badge, and the connected media adapter. Camera and microphone access must be explicitly requested by the user. The UI must disclose AI-generated voice/likeness to call participants. No preset can bypass these gates.

If a media adapter is unavailable or exceeds its latency budget, the UI may offer a text or non-identifying waveform fallback; it must not silently switch to an unapproved likeness.

## Evidence and next integration gates

- Repository test: `tests/buddy-interface-studio.test.mjs`.
- Required governed test: included in `npm run test:governed`.
- The manifest is data; source-of-truth updates must edit the manifest and schema, not create one-off interface pages.
- Adapter-backed interfaces remain at `catalogued` or `implemented` until their own integration, permission, accessibility, and regression evidence exists.
- Do not promote the gallery or Buddy runtime to production-ready based on the visual preview test alone.
