# DreamCo Markdown and Agent Instruction Standards

## Purpose

Keep the repository's growing documentation system readable by humans, discoverable by agents, and verifiable by automation. This standard applies incrementally across the 65 divisions and shared platform services; it does not authorize a disruptive bulk rename or document migration.

## Markdown compatibility

- Use CommonMark as the portable baseline.
- Use GitHub Flavored Markdown where it materially helps repository work: tables, task lists, strikethrough, autolinks, and fenced code.
- Use ATX headings with a consistent hierarchy; do not skip heading levels for visual styling.
- Put a language identifier on fenced code blocks.
- Use relative links for repository files and descriptive link text.
- Use tables for compact comparisons, not as a substitute for long-form explanation.
- Keep examples executable or label them as illustrative; never present pseudocode as tested code.
- Avoid non-portable extensions unless the document identifies the renderer dependency.

## Documentation structure

Use the existing repository taxonomy rather than creating a second documentation tree. For new or substantially expanded capabilities, prefer:

- README.md: short entry point, scope, quick start, and links.
- docs/: architecture, decisions, operating procedures, security, and integration guides.
- docs/reference/ or a nearby domain-specific folder: stable API, schema, and configuration reference.
- examples/: runnable minimal examples with their dependencies and expected output.
- tests/: executable acceptance and regression evidence; do not put test claims only in Markdown.
- CHANGELOG.md or the repository's existing release-note location: user-visible changes.

For large documentation areas, add a local index README and group by audience or purpose (getting started, how-to guides, reference, architecture, troubleshooting). Keep filenames descriptive and stable. Do not create a README for every tiny folder unless it materially improves navigation.

## Agent instruction files

Use the narrowest instruction mechanism that matches the purpose:

- AGENTS.md: repository-wide or directory-scoped instructions for coding agents.
- .github/skills/<skill-name>/SKILL.md: a reusable, task-specific agent skill with YAML frontmatter (name, description) and procedural instructions.
- references/, scripts/, and assets/: optional skill resources; keep large reference material outside the core skill file and load it only when needed.

A skill's description should say when it should activate. Instructions should be concrete, ordered, bounded, and testable. Do not duplicate the entire root AGENTS.md in every skill. Do not put credentials, personal data, private datasets, or unapproved external service instructions in agent files.

## Capability and evidence language

Markdown is a specification, not proof of implementation. For every actionable requirement, link to:

1. the owning implementation,
2. focused tests,
3. relevant CI workflow,
4. benchmark or integration evidence when applicable,
5. production/live evidence only when the claim actually reaches that lifecycle stage.

Use the repository Markdown-to-implementation gap policy and generated audit. Preserve historical documents; supersede stale guidance with a dated decision and explicit links instead of silently deleting history.

## Validation checklist

- [ ] CommonMark/GFM rendering is readable on GitHub.
- [ ] Headings, lists, tables, and code fences are valid and consistent.
- [ ] Internal links resolve on the target branch.
- [ ] Referenced code, tests, and workflows exist.
- [ ] Claims distinguish planned, implemented, tested, integrated, live, and production-verified states.
- [ ] Agent skill frontmatter parses and required fields are present.
- [ ] Long instructions are split into referenced material where progressive disclosure helps.
- [ ] No secrets, private user data, or unapproved source material are included.

## Source basis

This guidance uses the supplied Markdown syntax and organization references as practical authoring aids, while treating the formal CommonMark, GitHub Flavored Markdown, and Agent Skills specifications as the compatibility authorities:

- [Markdific Markdown cheat sheet](https://markdific.com/resources/markdown-cheat-sheet/)
- [Markdown Tools: file organization and project structure](https://www.markdowntools.com/blog/markdown-file-organization-project-structure-complete-guide)
- [CommonMark specification](https://spec.commonmark.org/spec/)
- [GitHub Flavored Markdown specification](https://github.github.io/gfm/)
- [Agent Skills overview and specification](https://agentskills.io/specification)
- [ExplainX: agent Markdown files and instruction formats](https://explainx.ai/blog/agent-markdown-files-complete-guide-2026)
- [Builder.io: writing concise, maintainable project agent instructions](https://www.builder.io/blog/claude-md-guide)
- [LinkedIn: Markdown documentation categories and architecture records](https://www.linkedin.com/pulse/complete-guide-all-md-files-claude-rajarajacholan-krishnamurthy-nkzec)
- [Skillable: creating and editing Markdown instructions](https://docs.skillable.com/)
- [EDTR.md: Markdown editing and preview capabilities](https://edtr.md/)

Apply only transferable practices: concise project context and commands, scoped instructions, modular references, ADRs for durable decisions, and clear documentation indexes. Tool-specific filenames and loading behavior are not universal. Third-party cheat sheets and editorial guides are useful examples, not normative standards. Recheck renderer support before relying on an extension.
