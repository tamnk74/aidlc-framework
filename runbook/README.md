# AI-DLC runbook

A local [Astro Starlight](https://starlight.astro.build/) site that says how to install the AI-DLC framework in a
project and run it: each phase, gate and lane as a procedure, the checks, and what to do when something fails.
It is the framework's public docs site.

```sh
pnpm install          # once, in this folder
pnpm dev              # serve on http://127.0.0.1:4321
pnpm build            # static site in dist, with search
```

- **Written by hand:** the procedures in `src/content/docs/` (install, start, phases, gates, lanes, roles, operate).
- **Generated:** `src/generated/catalog.json` and `src/content/docs/reference/*.md`, read by
  `scripts/sync.mjs` from `../framework/.claude/commands`, `../framework/.claude/skills/*/SKILL.md` and their
  checker scripts, `framework.md` (gates, phase criteria, lanes, rules) and `../templates/config.toml` (people).
  Both are rebuilt on every `dev`, `build` and `check`, so the tables never drift from the framework.

When a phase's steps change, update its page in `src/content/docs/phases/`. When the installer changes, update
`src/content/docs/install/`. `pnpm check` type-checks the site. It is a separate package with its own lockfile.
