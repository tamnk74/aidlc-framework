# roadmap.md template

Path: `aidlc/product/roadmap.md`, one for the whole product. Keep the column names: `product_check.py` reads them.

```markdown
# Roadmap
Status: Draft
Reach: orders per quarter
Effort: bolts

| Rank | Item | Reach | Impact | Confidence | Effort | Score | Horizon | Evidence | Why this place |
|---|---|---|---|---|---|---|---|---|---|
| 1 | shop-checkout/EP-1 | 4000 | 2 | 80% | 4 | 1600 | now | MF-2, SRC-05 | |
| 2 | backlog: Show why a payment failed | 600 | 1 | 80% | 1 | 480 | now | 001/DEF-0004 | the refunds epic needs it |
| 3 | shop-checkout/EP-2 | 900 | 2 | 50% | 1 | 900 | next | A-2 | |

## What the order hangs on
- <the least certain number among the top three, and whether the order changes if it is half as big>

## Not planned
- <item>: <why not, and what would change that>

## Changed since last time
- <date>: <what moved, and why>
```

| Column | What to write |
|---|---|
| Item | `<initiative>/EP-n`, or `backlog: <item>` exactly as the Item column of `docs/aidlc/improvement-backlog.md` has it |
| Reach | How many it touches in a quarter: people, orders or shops. A count, not a share, and **the same unit in every row** (the `Reach:` line names it), or the scores cannot be compared |
| Impact | How much it changes the objective for each of them: `3` massive, `2` high, `1` medium, `0.5` low, `0.25` minimal |
| Confidence | `100%` measured here; `80%` good evidence from outside or from a few users; `50%` a guess |
| Effort | Bolts, all roles together. Until someone knows better, count an `S` story as 1, `M` as 2 and `L` as 4 |
| Score | Reach x Impact x Confidence / Effort. The checker corrects a wrong one |
| Horizon | `now` being worked on, three at most; `next`; `later` |
| Why this place | Needed when an item stands above one with a better score |
