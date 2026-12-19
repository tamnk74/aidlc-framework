# Templates for extraction and synthesis

Every file lives in `aidlc/specs/NNN-slug/inception/`. Keep the column headers: the scripts read
them. IDs are local to the feature: `SRC-nn`, `EX-nnn`, `TH-n`, `CON-n`.

## sources.md

```markdown
# Sources
Status: Draft

| ID | Source | Type | From / when | Access | Classification | Notes |
|---|---|---|---|---|---|---|
| SRC-01 | Call about draining nodes | conversation | Tam (owner), 2026-12-16 | inception/sources/2026-12-16-call.md | internal | redacted copy |
| SRC-02 | README, section "Node pools" | readme | repo, main@8e3260f | README.md | public | today's promise |
| SRC-03 | Drain hangs on a PDB | defect | Curate, DEF-0004 | aidlc/specs/002-x/qa/defects/DEF-0004-drain.md | internal | escaped defect |
| SRC-04 | payment provider API documentation | research | docs.example.com, read 2026-12-16 | https://docs.example.com/... | public | |
```

Types: `conversation`, `email`, `notes`, `chat`, `document`, `ticket`, `support`, `readme`, `code`,
`knowledge-hub`, `incident`, `defect`, `feedback`, `monitoring`, `constraint`, `research`,
`competitor`, `market`, `other`.
Classification: `public`, `internal`, `confidential`, `restricted` (restricted material is never read
by a tool; register the redacted version or the owner's summary).
Access: a repo path (including a knowledge hub page under `aidlc/knowledge/`), `connector:<name> <reference>`, a URL, or
`pasted <date>`.

## extracted.md

```markdown
# Extracted statements
Status: Draft

| ID | Kind | Stated | Priority | Statement | Source | Speaker | Quote | Confidence | Used by |
|---|---|---|---|---|---|---|---|---|---|
| EX-001 | pain | explicit | Must | The owner cannot tell which pods block a node drain. | SRC-01 L12-18; SRC-03 | Tam (owner) | "I never know what it is waiting for" | high | FR-002 |
| EX-002 | requirement | implicit (from EX-001) | ? | The drain check works while a node is unhealthy. | SRC-01 L12-18 | Tam (owner) | "usually it's already on fire" | medium | NFR-003 |
| EX-003 | question | explicit | ? | conflict: EX-005 vs EX-009 on DaemonSet pods | SRC-01 L41; SRC-02 | - | - | high | OQ-2 |
```

Kinds: `need`, `requirement`, `constraint`, `pain`, `decision`, `metric`, `risk`, `question`,
`out-of-scope`, `assumption`. Stated: `explicit`, or `implicit (from EX-nnn)`.
Priority (as heard): `Must`, `Should`, `Could`, `?`. Confidence: `high`, `medium`, `low`.
Used by: `pending`, IDs (`FR-nnn`, `NFR-nnn`, `OQ-n`, `RK-nn`, `A-n`), `out of scope`,
`duplicate of EX-nnn`, `rejected: unsupported`, `rejected: <reason>`.

## research-synthesis.md (written by aidlc-research-synthesis)

```markdown
# Research synthesis
Status: Draft

## Research questions
1. <what the sources had to tell us>

## Themes
| ID | Theme | Evidence | Sources | Strength | Implication |
|---|---|---|---|---|---|
| TH-1 | Drains stall on PodDisruptionBudgets and nobody sees why | EX-001, EX-004, EX-009 | SRC-01, SRC-03, SRC-04 | strong | candidate FR: show blocking pods |

## Contradictions
| ID | Topic | Side A | Side B | Owner to decide | Status |
|---|---|---|---|---|---|
| CON-1 | DaemonSet pods | EX-005 (include) | EX-009 (exclude) | Tam (PO) | open |

## Comparison of approaches
Question: <e.g. which of three authentication approaches fits NFR-002 and NFR-004?>

| Criterion (from) | Approach A | Approach B | Approach C |
|---|---|---|---|
| NFR-002: no credential leaves the machine | meets (SRC-05 §3) | fails (SRC-06) | meets, with a proxy (SRC-07) |

Recommendation (proposal for Ideate, not a decision): <approach, why, and what would change it>.

## Insights
- <a conclusion that only shows when themes are read together; say which>

## Evidence gaps
| Gap | Why it matters | Route |
|---|---|---|
| No source says how often drains happen | sizes the NFR | question for the PO |

## Source coverage
| Source | TH-1 | TH-2 |
|---|---|---|
| SRC-01 | x | x |
```

Strength: `strong` (3+ independent sources), `moderate` (2), `weak` (1), `hypothesis` (inferred).
Contradiction status: `open`, `decided (DEC-n)`, `accepted (<name>, <date>)`.
