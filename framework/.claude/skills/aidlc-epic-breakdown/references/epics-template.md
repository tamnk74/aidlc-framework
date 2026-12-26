# epics.md template

Path: `aidlc/product/<initiative>/epics.md`. Keep the headings, the bold field names and the column names: `product_check.py`
reads them. Replace every `<...>`.

```markdown
# Epics: <initiative>
Status: Draft
From: prd.md

## The path
1. <what the user does first>
2. <then>

## EP-1: Guest checkout
**Outcome:** a first-time buyer pays without creating an account
**Serves:** CAP-1, CAP-3
**Priority:** Must
**Depends on:** none
**Done when:** a new buyer pays for one item on a phone, and the order reaches the shop
**Not in this epic:** saved cards, paying by instalments
**Feature:** not started

| ID | Story | Priority | Size | Serves | Shown by |
|---|---|---|---|---|---|
| EP-1.1 | As a buyer, I want to pay with only my email so that I can order quickly | Must | S | CAP-1 | an order paid with no account |
| EP-1.2 | As a buyer, I want to see why a payment failed so that I can try again | Must | M | CAP-1 | a declined card shows its reason and keeps the basket |

## EP-2: <name>
...

## Order
1. EP-1: <why it comes first: what it proves, what the others need from it>
2. EP-2: <why>

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-5 | <a default you took because nobody answered> | <which epic or story changes> | <smallest way to find out> | <person> |

## Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-2 | <a question, or a step of the path that no story covers> | <person> | EP-2 |
```

`## Assumptions` and `## Open questions` may be left out when they would be empty. Their numbers run on from `market-research.md` and `prd.md`.

| Field | Rule |
|---|---|
| `From` | `prd.md`, or the request itself in one or two sentences when there is no PRD |
| `Serves` | Capabilities of the PRD. Without a PRD leave it out, of the stories too |
| `Depends on` | `none`, or `EP-n` with the reason: "EP-1 (needs an order to exist)" |
| `Feature` | `not started`, then the feature folder once it exists: `003-guest-checkout`. Filling it in does not undo an approval |
| `Order` | A numbered list with every epic. The status reads the next epic from it until there is a roadmap |
| `Size` | `S` up to one bolt (hours to a day), `M` two or three, `L` more: split it |
| `Shown by` | One line on how anyone could see that it works. The full Given/When/Then criteria are written in the feature |
