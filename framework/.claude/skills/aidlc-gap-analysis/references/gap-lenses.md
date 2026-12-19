# Gap lenses and formats

Walk the lenses in order. Each asks one question of the requirements as written. "Always" lenses
run in every lane, including small changes; the others run for features. The same lenses drive
`aidlc-question-sweep`, so a question raised there and a gap raised here use the same name. Risks
found on the way go to `aidlc-risk-identification` (`references/risk-catalog.md` there).

## Contents
1. Lenses
2. gap-analysis.md format
3. Open questions and assumptions (requirements.md)
4. Words the lint calls vague

## 1. Lenses

| # | Lens | Ask | Always |
|---|---|---|---|
| 1 | **Outcome and success** | Is there a measurable success metric, and does every FR serve the intent? An FR no theme or need asks for is scope creep. | yes |
| 2 | **Actors and permissions** | Who else touches this: other roles, an admin, an automated job, a read-only user? What may each one not do? | yes |
| 3 | **Data lifecycle** | For each thing the feature creates or shows: how it is created, read, changed, deleted, kept, exported, and how long it lives. Which step has no requirement? | |
| 4 | **States** | Empty, first use, loading, partial, many (limits, paging), stale, offline. What does the user see in each? | yes |
| 5 | **Errors and recovery** | Each dependency failing, timing out, denying access, returning bad data; the user cancelling or retrying; two people doing it at once. What happens, and what does the user see and do next? | yes |
| 6 | **Limits and volume** | How many, how big, how often, how fast? A number nobody gave is a gap, and so is an NFR without one. | |
| 7 | **Non-functional categories** | Performance, security, privacy, availability, accessibility, observability, compatibility, cost. Which apply, and which have no NFR? | |
| 8 | **Integrations** | Each external system or API: contract, quota, credentials, versioning, what happens when it changes. | |
| 9 | **Security and privacy** | Data classification, who may see it, what must never be shown or logged, audit needs, abuse by a legitimate user. | yes |
| 10 | **Existing behaviour** | (Brownfield) What does the product do today in this area (README, code)? Which promise would change, and does the request say so? What regression would hurt? | yes |
| 11 | **Project rules** | Does any requirement touch a Forbidden or Mandated rule of the project (in Kestrel: `.claude/CLAUDE.md`, and the safety contract in the README)? A request that needs one broken is a `high` gap for the PO, never a silent requirement. | yes |
| 12 | **Operations and release** | How it is released, rolled back, supported and observed; any migration of existing data or settings; a feature flag. | |
| 13 | **Testability** | Could QA write a failing test for each FR and NFR from its text alone? Which ones could pass on a broken product? | yes |
| 14 | **Out of scope** | What will people assume is included? Write it down as excluded if it is. | |

Kestrel reading of lens 11: a read-only start (`--read-only`), production contexts (`prod`, `prd`),
Secret values, deletes, Google Cloud writes, the bind address and the session token are the usual
places a request collides with the safety contract. A change there is Tier 3
(`docs/aidlc/risk-tiers.md`) and needs a threat model at G2.

## 2. gap-analysis.md

```markdown
# Gap analysis
Status: Draft

Ambiguity: 2 open questions / 14 requirements = 14% (target under 10%)
Gaps: 1 high, 3 medium, 2 low. Routed: 3 to questions, 1 requirement proposed, 1 assumption, 1 risk.
Questions that block design: OQ-3, OQ-4. Assumptions to validate: A-2.

## Gaps
| ID | Lens | Gap | Evidence | Severity | Route | Status |
|---|---|---|---|---|---|---|
| GAP-01 | Errors and recovery | Nothing says what the user sees when the cluster is unreachable during the check | FR-002 | high | OQ-3 | routed |
| GAP-02 | Limits and volume | No node size given for the 2 s target | NFR-001 | medium | A-2 | routed |
| GAP-03 | Project rules | Draining a node is a write; on a prod context it is not in the README's allowed list | FR-004 | high | OQ-4 | routed |
```

Severity: `high`, `medium`, `low`. Route: `OQ-n`, `FR-nnn`, `NFR-nnn`, `A-n`, `RK-nn`,
`out of scope`, `none: <reason>`. Status: `open`, `routed`, `closed`, `accepted (<name>, <date>)`.

## 3. Open questions and assumptions (requirements.md, sections 7 and 8)

```markdown
## 7. Assumptions
| ID | Assumption | Why (question it defaulted) | Risk if wrong | Owner | Validated |
|---|---|---|---|---|---|
| A-2 | Nodes have at most 250 pods | GAP-02 | the 2 s target is wrong | Tam (PO) | no |

## 8. Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-3 | What should the user see when the cluster is unreachable during the check? | Tam (PO) | FR-002, design |
```

`Validated`: `no`, or `yes (<name>, <date>)` once the owner confirms. A question is closed by writing
`answered (<name>, <date>): <answer>` in its row, or `accepted open (<name>)`.

## 4. Words the lint calls vague

An FR or NFR containing one of these, without a number in the same row, is reported:
fast, quick, quickly, slow, easy, easily, simple, intuitive, user-friendly, friendly, seamless,
robust, scalable, efficient, flexible, secure, reliable, appropriate, appropriately, adequate,
reasonable, as needed, as appropriate, if possible, etc., and/or, minimal, optimal, modern, better,
improved, enhanced, some, several, many, few, large, small, real-time, instant, TBD.
Rewrite with the number or the observable behaviour the word stands for.
