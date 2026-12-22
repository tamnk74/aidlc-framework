---
name: aidlc-repo-knowledge
description: Shared skill for every AI-DLC role, any phase, and the first step when AI-DLC meets an existing codebase. Turn any repository, in any stack, and optionally its databases, into the technical half of an AI-DLC knowledge hub. A deterministic scan reads languages, frameworks, components, HTTP routes, screens, entities and tables, value sets, topics and queues, external services, environment variable names, containers, orchestration manifests, Terraform, CI and tests. A read-only database snapshot (PostgreSQL, MySQL, SQLite or a schema dump) adds tables, keys, CHECK rules, enums and comments, never rows. Both become generated hub pages that CI keeps true. Use whenever someone wants to understand, document, onboard onto, reverse-engineer or build a knowledge base, knowledge graph or system map of a repository or database, adopt AI-DLC on a brownfield codebase, get a data model or ER diagram from a schema, or asks "what is this repo made of?", even if they never say "knowledge hub".
---

# Repository and database into knowledge

The technical half of turning a repository into knowledge: facts read from code and schema, never
guessed. The business half (what those facts mean to the business) is `aidlc-business-knowledge`,
which builds on these facts. The hub they both write to is the one `aidlc-knowledge-hub` serves and
checks. Entry point for a person: `/aidlc-repo-knowledge`.

Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.

```
SCAN=.claude/skills/aidlc-repo-knowledge/scripts/repo_scan.py
DB=.claude/skills/aidlc-repo-knowledge/scripts/db_schema.py
KB=.claude/skills/aidlc-knowledge-hub/scripts/kb_build.py
```

## 1. Scan (read-only, any repository)

```bash
python3 $SCAN summary --repo <path>            # what the repo is made of, in one screen
python3 $SCAN scan --repo <path> --out f.json  # every fact, as data
```

Show the summary to the person. If a count is zero but the code clearly has that thing (routes in an
unusual framework, a custom ORM), say so: its reader is missing (`references/readers.md` says how to
add one). Don't fill the gap by hand in a generated page.

## 2. Databases (optional, the person decides)

A database adds what code often hides: the real tables, the CHECK rules, the enum types and the
comments a DBA wrote. Prefer, in order:

1. A schema dump already in the repo or made by the person (`pg_dump --schema-only`, `mysqldump --no-data`):
   `python3 $DB from-dump schema.sql --name main --hub <hub>`
2. A SQLite file: `python3 $DB from-sqlite app.db --name main --hub <hub>`
3. A live database, **only after the person names the environment variable and confirms the target**
   (a replica or local copy, not production, unless they say so):
   `python3 $DB introspect --env DATABASE_URL --name main --hub <hub> [--schema public --schema billing] [--row-estimates]`

Never ask the person to paste a URL or password into the conversation: they export it in a variable
and give you its name. The script runs only catalog queries in a read-only session and writes
`<hub>/sources/db/<name>.json`, which holds no host, user, database name or row value. Check it with
`python3 $DB show --name main --hub <hub>` before it is committed; it is committed like code.

## 3. Generate the technical pages

The pages come from the `generic` knowledge profile. In the target repo's `aidlc/config.toml`
(create it with just this when the repo has no AI-DLC yet):

```toml
[knowledge]
root = "aidlc/knowledge"
profile = "generic"          # unless the project already has a tailored profile (a kb_<name>.py): keep that
exclude = [".claude", "aidlc"]
```

Then, from the target repo's root: `python3 $KB build` writes `generated/system.md`, `api.md`,
`screens.md`, `data.md` (snapshots + code entities, Mermaid ER, CHECK rules, value sets),
`integrations.md`, `runtime.md`, `facts.json`, and `features.md` when `aidlc/specs/` exists, plus the
index. `python3 $KB check` is what CI runs: it fails when a page no longer matches the code. A project
with its own profile can still preview these pages: `repo_pages.py preview --repo <path> [--page data.md]`.

If the hub is new, also write `README.md` and one `roles/<role>.md` per role (copy this project's
`aidlc/knowledge/` as the template, retargeted), and the engineering pages (`engineering/architecture.md`:
components and how a request flows, citing `generated/` pages rather than copying them). Curated pages
follow the hub's front matter rules (`aidlc-knowledge-hub`); written by the AI, they carry
`status: draft` and no `reviewed:` until their owner has read them (R4).

## 4. Hand over

Report: what was scanned, which databases (by snapshot name, never connection details), which pages
were written, what had no reader, and what the business half still needs (`aidlc-business-knowledge`).

## Guardrails

- Read-only on the code and the database. The scan never opens a real `.env` (only `*.example` and
  similar, and only the names); every recorded string is checked for credential shapes.
- Generated pages and snapshots hold no dates, so the same code gives the same pages (CI can check them).
- Never hand-edit `generated/`. A wrong fact means a wrong reader: fix `repo_scan.py` and add a test case.
- A live database connection is an outward-facing action: ask first, every time, and name the target.
- Never put row data, real customer data or credentials in the hub (`aidlc-knowledge-hub` guardrails).

Tests: `python3 .claude/skills/aidlc-repo-knowledge/tests/test_repo_knowledge.py`.
