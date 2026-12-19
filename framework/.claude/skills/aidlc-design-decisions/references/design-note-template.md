# Design note: NNN-slug
Status: Draft

What this feature has to decide, the options weighed, and who chose what. Written by the Architect
with `aidlc-design-decisions`. Brief: `inception/requirements.md` (G1 approved on <date>).

## Decisions

| ID | Decision | Drives | Tier 3 | ADR needed | Status | Choice | ADR |
|---|---|---|---|---|---|---|---|
| D-1 | How node pool sizes reach the view | FR-002, NFR-001 | no | yes | chosen | B | ADR-0010 |
| D-2 | Where the resize form lives | US-003 | yes | no | proposed | A | - |

Status is one of `open`, `proposed`, `chosen`, `deferred`. Tier 3 and ADR needed are `yes` or `no`.

## Already decided

- Reads use the read-only Google scope: ADR-0002.

## D-1: How node pool sizes reach the view

Context: <2-4 sentences: the forces, the driving IDs, what the current code does (cite files)>.

### Options

| Option | Approach | Pros | Cons | Failure modes | Complexity | Verdict |
|---|---|---|---|---|---|---|
| A | Poll `GET /api/orders/...` every 30 s | simple; same as other views | stale for up to 30 s | quota use with many tabs | Low | rejected: NFR-001 needs 5 s freshness |
| B | Server-sent events from one shared poller | one poller per account | new stream route | stream drops behind a proxy | Medium | recommended |
| C | Read on demand only | no background calls | user must refresh | user acts on stale status | Low | rejected: US-002.2 needs live status |

### Against the favourite

aidlc-design-critic-agent, 2026-12-16: verdict `weak`. <strongest point, with its evidence>.
<what would have to be true for the recommendation to be wrong>.

### Choice

Chosen by: <name> on <date>. Option B. Reason: <their reason>.

## D-2: ...
