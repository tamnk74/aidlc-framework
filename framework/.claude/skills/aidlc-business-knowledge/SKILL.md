---
name: aidlc-business-knowledge
description: Product Owner and Designer skill with the Analyst, AI-DLC any phase, mainly Phase 1 Analyze on an existing system and Phase 5 Curate. Build the non-technical half of a knowledge hub from a repository and its databases. It mines the code for business evidence (status lifecycles, limits and constants, validations, refusal messages, roles and permissions, schedules, test titles and Gherkin scenarios, database comments, domain terms). It then writes plain-language product pages (overview, capabilities, glossary, business rules BR-nn, lifecycles, journeys, actors, data dictionary) where every claim cites its evidence and carries a confidence level, and checks them. Use whenever someone asks what a system does in business terms, the business rules behind the code, a domain glossary, a data dictionary for non-technical people, reverse-engineering requirements from code, documenting a legacy system for a PO or designer, or "explain this product to someone who doesn't code", even if they only say "what are the rules here?".
---

# Business knowledge from code and data

Code holds the evidence of business decisions but not their reasons. This skill turns the evidence
into pages a product owner or designer can read, and keeps a clear line between what the code
**shows**, what the AI **infers**, and what only the **owner** can say. It builds on the facts from
`aidlc-repo-knowledge` and writes into the hub that `aidlc-knowledge-hub` serves.

Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. R10 (no plausible guess
in place of a source) and R4 (no approval or review recorded that a person did not give) govern
everything here.

```
MINE=.claude/skills/aidlc-business-knowledge/scripts/biz_mine.py
CHECK=.claude/skills/aidlc-business-knowledge/scripts/biz_check.py
```

## 1. Gather the evidence

1. Make sure the technical half exists: `generated/` pages and, if the person gave one, a database
   snapshot (`aidlc-repo-knowledge`, steps 1-3).
2. `python3 $MINE --repo <path> --limit 60` (narrow with `--category lifecycles,refusals`). Read it
   with the README, `docs/`, the generated `data.md`, `screens.md` and `api.md`, and the existing
   product pages. Gherkin scenarios and test titles are the best source: they are behaviour already
   written as sentences.
3. Open the code behind each candidate you use: a candidate is a place to look, not a rule.

## 2. Write the pages

Shapes and front matter: `references/business-pages.md`. In short, under `<hub>/product/`:

| Page | Answers |
|---|---|
| `overview.md` | What the system is for, who uses it, the main things it lets them do |
| `capabilities.md` | Each capability in user terms, with the screens and routes that deliver it |
| `glossary.md` | Each domain term, its meaning, and where it lives (entity, table, value set) |
| `business-rules.md` | `BR-nn`: the rule, why, evidence, confidence |
| `lifecycles.md` | Each status set as a state diagram: what each state means, what moves a thing on |
| `journeys.md` | The main journeys, step by step, per actor |
| `actors.md` | Who uses the system and what each may and may not do |
| `data-dictionary.md` | The main business records in plain words: what one row is, key fields, who creates it |

How to write them:

- **Plain language.** No class, function or file names in the prose; they go in the Evidence and
  "In the system" columns only. Explain a status by what it means for the customer.
- **Every rule cites evidence** as `path:line` (code, test, migration or snapshot) or a doc path.
- **Confidence on every rule:** `confirmed` (the code enforces it, line cited), `inferred` (your
  reading of the code, for the owner to confirm), `from docs` (a doc says so), `owner` (the owner said
  it in this conversation; add the date in Evidence).
- **"Why" is the owner's.** Fill it only from a doc, a comment or the owner's words; otherwise write
  `unknown`. The check lists those as questions for the PO. Never invent a reason.
- **Draft until read.** Pages you write carry `status: draft`, `owner: po` (or `designer`), no
  `reviewed:`. When the owner has read a page and says so, remove `status: draft` and set `reviewed:`
  to that date: their words, not yours.
- **One home per fact.** If the project keeps a glossary elsewhere (e.g. `aidlc/specs/system/glossary.md`),
  add terms there and link to it; don't keep two. Don't copy generated tables; link to them.
- **Existing curated pages:** propose a diff to their owner; don't overwrite (R2).

## 3. Check, then hand over

```bash
python3 $CHECK --repo <path> [--glossary aidlc/specs/system/glossary.md]
python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py build && python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py check
```

`biz_check.py` fails on rules without evidence, evidence that points nowhere, repeated IDs, unknown
confidence, glossary entries pointing at nothing, drafts claiming a review, and credential-like text.
It reports coverage (lifecycles explained, entities named) and the questions for the PO.

Hand the PO: the pages written, the coverage numbers, the "why?" questions, and the inferred rules to
confirm, grouped so they can answer in one sitting. Their answers update the pages (confidence `owner`).

## Keeping it true

Evidence lines drift as code changes: `biz_check.py` catches a `path:line` past the end of its file,
and `kb_build.py stale` lists pages whose `sources` changed after `reviewed`. After a feature passes
G5, the PO updates the rules it changed (the hub's fold-in step in `aidlc-knowledge-hub`).

Tests: `python3 .claude/skills/aidlc-business-knowledge/tests/test_business_knowledge.py`.
