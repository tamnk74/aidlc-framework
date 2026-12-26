# market-research.md template

Path: `aidlc/product/<initiative>/market-research.md`. Keep the `##` headings and the column names: `product_check.py`
reads them. Replace every `<...>`. A section with nothing to say keeps its heading and one line saying why.

```markdown
# Market research: <initiative>
Status: Draft

**Decision this informs:** <what the Product Owner will decide with it, and by when>
**Scope:** <who, where, which segment>. **Researched:** <date>

## Research questions
1. <a question whose answer would change the decision>

## Sources
| ID | Source | Kind | Published | Read | Link |
|---|---|---|---|---|---|
| SRC-01 | <title, publisher> | official | 2026-03 | 2026-12-10 | https://... |

## Findings
| ID | Finding | Basis | Sources | Confidence | So what |
|---|---|---|---|---|---|
| MF-1 | <one claim, with its number and its year> | fact | SRC-01, SRC-04 | high | <what it means for this product> |

## Market size
| Figure | Value | How it is worked out | Based on |
|---|---|---|---|
| Reachable shops | 42,000 | 120,000 shops x 35% that sell online | SRC-01, A-1 |

## Segments
| Segment | How many | What they need | What they do today | Based on |
|---|---|---|---|---|

## Competitors and alternatives
| Name | Used for | Good at | Weak at | Price | Based on |
|---|---|---|---|---|---|
| A shared spreadsheet | <...> | <...> | <...> | free | SRC-06 |

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-1 | <what you had to suppose> | <what falls over> | <the smallest way to find out> | <person> |

## What we did not find
- <the question, where you looked, and who might know>

## Recommendation
Proposal: <go | no-go | learn more>. <Why, citing MF-n. What would change it. For "learn more": the one test to run first (A-n).>
```

**Kind**

| Kind | Examples |
|---|---|
| `official` | statistics office, regulator, company filing |
| `research` | academic paper, analyst report with a method |
| `press` | news, trade press |
| `vendor` | a company on itself: its site, pricing page, press release |
| `listing` | marketplace, app store page, classified ad, directory |
| `review` | what users write: app store reviews, forums, review sites |
| `interview` | a conversation with a user or buyer |
| `internal` | own analytics, sales notes, support tickets |

**Basis**

| Basis | Means |
|---|---|
| `fact` | Someone with no stake in it measured or observed it |
| `claim` | Someone with a stake in it says so. A company's price list, its customer count and its feature page are all claims, also when a newspaper repeats them |
| `estimate` | A number worked out here or by a source; show the working |
| `inference` | Your conclusion from other findings; name them (`from MF-2, MF-5`) |

**Confidence:** `high` takes a `fact` from two or more sources that do not quote each other. `medium` is one good source, or a
company on something only it can say, such as its own price. `low` is a weak or old source, or a claim nobody else backs up.

`Published` matters for `official`, `research` and `press`. For a live page or a conversation leave it empty: the date read counts.
