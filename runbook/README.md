# Kestrel AI-DLC runbook

A local [Astro Starlight](https://starlight.astro.build/) site that says how to run AI-DLC in Kestrel:
each phase, gate and lane as a procedure, the checks, and what to do when something fails.

```sh
pnpm runbook          # from the repo root: install, then serve on http://127.0.0.1:4321
pnpm runbook:build    # static site in runbook/dist, with search
```

- **Written by hand:** the procedures in `src/content/docs/` (start, phases, gates, lanes, operate).
- **Generated:** `src/generated/catalog.json` and `src/content/docs/reference/*.md`, read by
  `scripts/sync.mjs` from `.claude/commands`, `.claude/skills/*/SKILL.md` and their checker scripts,
  `framework.md` (gates, phase criteria, lanes, rules) and `aidlc/config.toml` (people). Both are
  git-ignored and rebuilt on every `dev`, `build` and `check`, so the tables never drift from the framework.

When a phase's steps change, update its page in `src/content/docs/phases/`. `pnpm --dir runbook check`
type-checks the site. It is a separate package with its own lockfile; Kestrel's own build, lint and tests
do not include it.
