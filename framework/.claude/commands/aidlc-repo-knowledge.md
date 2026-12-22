---
description: AI-DLC any phase, first step on an existing codebase. Turn a repository (any stack), and optionally its databases, into a knowledge hub for every role - technical facts generated from code and schema, plus plain-language business pages with evidence - for the owners to review
argument-hint: "[repo path, default .] [--db <ENV_VAR>[:name] | --dump <schema.sql> | --sqlite <file>]... [scan|db|tech|business|check]"
disable-model-invocation: true
---

Build the knowledge hub for `$ARGUMENTS` (default: this repository, all steps) with the `aidlc-repo-knowledge`
skill (technical half) and the `aidlc-business-knowledge` skill (business half). The hub is `aidlc/knowledge/` in
the target repository, served by `aidlc-knowledge-hub`. A step name runs only that step.

1. **scan.** `python3 .claude/skills/aidlc-repo-knowledge/scripts/repo_scan.py summary --repo <path>`. Show the
   summary. Name anything the code clearly has that the scan found none of (a missing reader). Stop here with `scan`.
2. **db** (only with `--db`, `--dump` or `--sqlite`). For `--db`, confirm with the person which database the
   variable points at, and that it is not production unless they say so, before connecting. Never ask for the URL
   itself. Run `db_schema.py introspect --env <VAR> --name <name>`, `from-dump` or `from-sqlite` with
   `--hub <path>/aidlc/knowledge`, then `db_schema.py show` and let them look at the snapshot.
3. **tech.** If the target has no `aidlc/config.toml`, show the minimal one (`[knowledge] root`, `profile = "generic"`,
   `exclude`) and write it when they agree. Keep an existing tailored profile. From the target root run
   `python3 <this repo>/.claude/skills/aidlc-knowledge-hub/scripts/kb_build.py build`. A new hub also gets `README.md`,
   `roles/*.md` and `engineering/architecture.md` as drafts (`status: draft`, no `reviewed:`).
4. **business.** `python3 .claude/skills/aidlc-business-knowledge/scripts/biz_mine.py --repo <path> --limit 60`, read the
   evidence with the README and docs, and write the product pages in `references/business-pages.md` shapes: every
   rule with `path:line` evidence and a confidence level, "why" left `unknown` unless a doc or the owner says it.
   Existing curated pages: show a diff to their owner instead of overwriting.
5. **check.** `kb_build.py check` and `biz_check.py --repo <path>` (add `--glossary` when the project keeps one in
   `aidlc/specs/`). Fix every error. Two failed repair attempts at the same check: stop and show the log.
6. Report: pages written (generated and draft), databases by snapshot name, coverage (lifecycles explained,
   entities named), the questions for the PO, the inferred rules to confirm, and missing readers. Commit nothing
   unless asked. A page leaves draft only when its owner says they have read it.
