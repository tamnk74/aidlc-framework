# Spike template

Write `construction/spikes.md` in this shape. The checker reads the table by its column names, and the sections by their headings.

```markdown
# Spikes: NNN-slug
Status: Draft

## Spikes
| ID | Question | Blocks | Pass mark | Method | Time box | Owner | Status | Result |
|---|---|---|---|---|---|---|---|---|
| SPK-1 | Does the provider accept the same refund twice without paying twice? | CMP-2, D-3 | Second call returns the first refund's ID | Two identical calls to the provider's sandbox | 3h | Minh | answered | Yes, for 24 hours |
| SPK-2 | Can the ledger answer in 50 ms with 20 million rows? | NFR-002 | p95 under 50 ms | Generated rows in a local database, 1,000 reads | 6h | Lan | planned | - |

## SPK-1: Same refund twice

**If yes:** the outbox may retry freely. **If no:** the outbox must ask for the refund's state before every retry.

### Evidence
Provider sandbox, API version 2026-10, 2026-12-20.

    $ ./twice.sh R-1001
    201 {"id":"rf_88","state":"pending"}
    200 {"id":"rf_88","state":"pending"}

After 24 h 10 min the same call returned `201 {"id":"rf_91"}`: a second refund.
Not measured: two calls at the same moment.

### Answer
Yes, within 24 hours. Trust: high for the sandbox. The provider's documentation says production behaves the same.

### What it changes
- D-3: option B (retry freely) stands, with a limit of 20 hours. Options table updated.
- CMP-2: unknown removed.
- New risk RK-07: two calls at the same moment.

## SPK-2: Ledger speed

**If yes:** no cache. **If no:** a read model, and D-4 is reopened.
```

The question, the pass mark and both "if" lines are written before the run. If one of them has to change afterwards, say so in the answer and why.
