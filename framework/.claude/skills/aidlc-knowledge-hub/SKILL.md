---
name: aidlc-knowledge-hub
description: Shared skill for every AI-DLC role, any phase. Use the project's knowledge hub (aidlc/knowledge) to give people and AI agents the system context they need, and keep it true. Answers questions about how the system works for technical readers (architect, developer, QA, operations) and non-technical readers (product owner, designer) from role guides, product pages, engineering pages and facts generated from the code (services, API routes, events, databases, screens, features); prints a reading path for a role; regenerates the fact pages and checks links and staleness; folds a released feature into the hub. Use whenever someone asks how the system works, where something is, who calls what, what a rule is, what to read first, onboarding, "explain this to a PO or designer", system context for an AI agent, a knowledge base, documentation hub, or after a change that makes a page wrong, even if they only say "how does checkout work?".
---

# AI-DLC knowledge hub

AI-DLC keeps context in the repository so a new person, a new session or a fresh sub-agent can pick
up the work (framework pillar "Context"). The specs hold what each feature changes; the hub holds
how the whole system works today, written for each role. Its root is `knowledge.root` in
`aidlc/config.toml` (default `aidlc/knowledge`); start at its `README.md`.

Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.

## The hub

| Part | What | Kept true by |
|---|---|---|
| `README.md` | Start here; the rules for AI agents | Architect |
| `roles/<role>.md` | One guide per role: what to read in what order, where their work lives, what to ask the AI | each role |
| `product/` | Overview, journeys, business rules (`BR-nn`), in plain language | Product Owner |
| `design/` | Design system, zones, required states, accessibility, hand-over | Designer |
| `engineering/` | Architecture and patterns, conventions, local environment, testing, operations | Architect, Developer, QA, Operations |
| `generated/` | Services, API map, event map, data ownership, screen map, features: read from the code | `kb_build.py`, never by hand |
| `INDEX.md`, `index.json` | Every page with its audience and the question it answers | `kb_build.py` |

Curated pages start with front matter: `title`, `audience` (po, designer, architect, developer, qa,
ops or all), `summary`, `owner`, `sources` (files whose change can make the page wrong), `reviewed`.

## A. Answer a question from the hub

1. Find who is asking and why. Read the hub `README.md` once, then the role guide
   (`roles/<role>.md`), then only the pages the question needs. For a list:
   ```bash
   python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py context --role po --topic payment
   python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py context --role developer --full   # the pages themselves
   ```
2. Trust the code first, then `generated/`, then curated pages, then `docs/`, then memory. If they
   disagree, say so and name both; for a curated page, tell its owner or fix it (section C).
3. Answer for the reader. PO and Designer: what the customer sees, the rule and why, no class names.
   Technical roles: file paths, endpoints, events, commands. Cite the page or file for each claim.
4. If nothing answers it, say what is missing and whose it is (the page `owner`, or the feature's
   open questions). Don't fill the gap with a plausible guess (R10).

## B. Give an agent or a new person system context

For a sub-agent or a new session, pass the reading path from `context --role <role>` (or `--full`
when it can't read files) and the hub's "For AI agents" rules. For onboarding a person, walk their
role guide in order and end with "what to ask the AI".

## C. Keep the hub true

| Trigger | Do |
|---|---|
| Code changed (endpoint, event, service, database, page, port) | `kb_build.py build`, commit the regenerated pages with the change |
| A curated page's sources changed | `kb_build.py stale` lists it; its owner reviews, updates and sets `reviewed:` to today |
| A feature passed Gate G5 | Architect folds its changes into `engineering/architecture.md`; PO updates `product/overview.md` and the business rules (planned → live); Designer the design guide; then `build` |
| A new rule, journey or screen state | Add it to the product or design page that owns it, with its `BR-nn` if it is a rule |
| A new role or audience | A new `roles/<role>.md`, and the role in `kb_build.py` |

Then check, which is what CI runs:
```bash
python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py check
```
It fails when a generated page is out of date, a page has no front matter, an audience is unknown,
a link or a source path points nowhere. It warns about stale pages and missing role guides.

## D. Start a hub in another project

For any repository, `/aidlc-repo-knowledge` does this: the `aidlc-repo-knowledge` skill scans the code (any
stack) and database snapshots and sets `[knowledge] profile = "generic"` (`kb_generic.py`), so `build` writes
the technical pages; `aidlc-business-knowledge` writes the product pages from the evidence. By hand:

Create `aidlc/knowledge/` with `README.md` and one `roles/` page per role (copy this project's as a
template), add `[knowledge] root = "aidlc/knowledge"` to `aidlc/config.toml`, then run `build`. The
generators read `aidlc/config.toml` services, `docker-compose.yml`, NestJS controllers, plain Node
`pathname ===` routes, the gateway's `routes.ts`, `*_TOPIC` constants with `<service>.<topic>`
subscriptions, Kafka producers and consumers, `proto/**/*.proto` and Next.js `app/**/page.tsx`. For a
different stack, adapt the readers at the top of `kb_build.py`; keep the output free of dates.

## Guardrails

- Never hand-edit `generated/`; the next build overwrites it and CI fails until it matches.
- Don't copy what has one home: glossary terms, ADRs, feature specs. Link to them.
- A hub page describes the system; it doesn't decide. A rule change is the PO's call, through a
  change request when the feature is frozen (R3). Edit only pages your role owns (R2), or propose the
  change to the owner.
- Never put secrets, real customer data or production credentials in the hub.
