# Breakdown template

Write `construction/breakdown.md` in this shape. The checker reads the three tables by their column names. `-` means none.

```markdown
# Breakdown: NNN-slug
Status: Draft

## Outcome
Customers see an order's refund state within 5 seconds of a change (US-003, NFR-002). Refunds keep working while the payment
provider is down (NFR-004).

## Why it needs a breakdown
Three components change, and refund data has to move while customers use it.

## Today
- Refund state is written in two places: `src/orders/refund.ts:41` and the nightly job `src/jobs/settle.ts:18`.
- `src/reports/daily.ts:77` reads the `orders.refund_state` column directly. Nothing documents it.

## Components
| ID | Component | Responsibility | Owns | Files | Serves | Depends on | Unknowns |
|---|---|---|---|---|---|---|---|
| CMP-1 | Refund ledger | Knows the state of every refund | `refunds` table | `src/refunds/ledger.ts` (new), `src/orders/refund.ts`, `src/jobs/settle.ts` | US-003, NFR-004 | - | - |
| CMP-2 | Provider link | Gets a refund paid by the provider | `refund_outbox` table | `src/refunds/provider.ts` (new) | NFR-004 | CMP-1 | SPK-1 |
| CMP-3 | Order view | Shows the refund state of an order | - | `src/orders/view.ts` | US-003, NFR-002 | CMP-1 | - |
| CMP-4 | Daily report | Tells finance what was refunded yesterday | - | `src/reports/daily.ts` | keeps: finance's 06:00 mail | CMP-1 | - |

(a Mermaid diagram of the components and seams)

## Seams
| ID | Between | Contract | When it fails | Proved by |
|---|---|---|---|---|
| SEAM-1 | CMP-2 -> CMP-1 | `ledger.settle(refundId, result)`, safe to repeat | The outbox keeps the row and retries | Contract test on `settle`, called twice |
| SEAM-2 | CMP-3 -> CMP-1 | `ledger.stateOf(orderId)` | Shows "Refund in progress", never an error | Unit test with a stub ledger that throws |
| SEAM-3 | CMP-4 -> CMP-1 | `ledger.settledOn(date)` | No mail with wrong numbers: the job fails and is run again | Unit test with a stub ledger; same total as today's query |

## Cuts not made
- By team (orders, payments): the refund state would have two writers again, which is today's fault.
- Ledger and refund rules stay together: the state change and the rule that allows it are one transaction.

## Open questions
| Question | Who decides | Assumed until then |
|---|---|---|
| Does anything outside this repository read `orders.refund_state`? | Head of data | No |

## Steps
Written by `aidlc-build-sequence`.
```

**Between** is `CMP-a -> CMP-b`, where `CMP-a` depends on `CMP-b`. An outside system is not a component: name it in the seam's contract
of the component that talks to it, or in `## Today`.

**Owns** lists data, not code: tables, files, topics, caches, external records. Separate several with commas. When two components each own part of one
table, name the columns: `products` (sku, title, price).

**Files** may be a file or a folder. Put `(new)` after each one that does not exist yet. A file several components need to change (a schema, a shared
type) goes to the one whose rules are in it. If it holds nobody's rules, say so in a line below the table.

**Serves** names requirement IDs, or `keeps: <what>` for something no requirement mentions that has to go on working.

**Owner**: add this column when more than one team or person will build it. Who can work without waiting for whom is often the reason for the split.
