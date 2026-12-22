# Business page shapes

Every page starts with the hub's front matter. Written by the AI:

```yaml
---
title: Business rules
audience: [po, designer, qa]
summary: Every rule the system enforces, why, and where the code shows it.
owner: po
status: draft
sources:
  - src/orders/
  - db/migrations/
---
```

`sources` are the folders whose change can make the page wrong (`kb_build.py stale` uses them once
the page has a `reviewed:` date). Tables below are parsed by `biz_check.py`: keep their first column
and header words.

## overview.md

Three short sections: **What it is for** (one paragraph, the problem it solves and for whom),
**Who uses it** (one line per actor, link `actors.md`), **What it lets them do** (five to ten
capabilities, link `capabilities.md`). Nothing technical.

## capabilities.md

| Capability | What the user can do | Screens | Behind it |
|---|---|---|---|
| Cancel an order | A customer cancels an order that has not shipped | Order details | `POST /orders/:id/cancel` (see [API map](../generated/api.md)) |

## glossary.md

| Term | Meaning | In the system |
|---|---|---|
| Order | Everything a customer buys in one checkout | `Order`, `orders` |

"In the system" lists entity, table or value-set names, or paths; the check verifies each exists.

## business-rules.md

| ID | Rule | Why | Evidence | Confidence |
|---|---|---|---|---|
| BR-01 | An order cannot be cancelled once it has shipped. | The parcel is already with the carrier. | `src/orders/cancel.ts:14`, `e2e/orders.feature:22` | confirmed |
| BR-02 | An order holds at most 20 items. | unknown | `src/orders/limits.ts:3` | inferred |

- Rule: one sentence, the customer's or operator's point of view, a number when there is one.
- Why: from a doc, comment or the owner, else `unknown`.
- Evidence: `path:line` (several allowed); `owner (2026-12-22)` for something only the owner said.
- Confidence: `confirmed` | `inferred` | `from docs` | `owner`.

Group rules under H2 headings by area (Ordering, Payments, Accounts). IDs are never reused.

## lifecycles.md

One section per status set (the `lifecycles` candidates and `data.md` value sets):

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid: payment succeeds
    Paid --> Shipped: warehouse dispatches
    Pending --> Cancelled: customer cancels (BR-01)
```

Then a table: **State | What it means for the customer | What moves it on | Evidence**. Draw only
transitions the code shows; mark a guessed one "(inferred)".

## journeys.md

One section per journey: actor, goal, numbered steps in user terms, the screen for each step, the
rules that apply (`BR-nn`), what can go wrong (the refusal messages, in the user's words).

## actors.md

| Actor | Who they are | May | May not | Evidence |
|---|---|---|---|---|

## data-dictionary.md

One section per main business record (not every table): what one record is, who or what creates
it, its important fields in plain words, its lifecycle (link), how long it is kept if known. Link
[Data model](../generated/data.md) for the columns. Never include a real value from a row.
