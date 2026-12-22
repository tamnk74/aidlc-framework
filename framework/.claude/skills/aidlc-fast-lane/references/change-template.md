# T-001: <what the user can do when this is merged>
Status: Draft

<!-- The fast lane's only document: story, spec, ticket and plan on one page. One approval covers G1 and G2.
     Fill every section; write `None: <reason>` instead of leaving one empty. change_check.py checks it. -->

## Story

As a <who>, I want <what>, so that <outcome>.

## Acceptance criteria

<!-- At most five. Level: unit, int, contract or e2e. One of them says what happens when it goes wrong. -->

| ID | Given / When / Then | Level |
|---|---|---|
| US-001.1 | Given ... When ... Then ... | unit |

## Files

<!-- Every file it touches, tests too. create or change. Tier from docs/aidlc/risk-tiers.md: 1 or 2 only. -->

| File | Action | Tier | Why |
|---|---|---|---|
| `src/orders/list.ts` | change | 2 | ... |
| `src/orders/list.test.ts` | change | 1 | US-001.1 |

## Approach

<!-- Two to five sentences: what changes, the existing pattern it follows (name the file), what else could break, and what
     is deliberately not touched. -->

## Fits the fast lane

<!-- Tick only what is true. One that is not means the feature lane. -->

- [ ] No new component or dependency
- [ ] No API, event or schema contract changes for anyone else
- [ ] No migration, and no new access to personal, payment or secret data
- [ ] `git revert` undoes it completely

## Risk tier

Tier: <the highest tier of the files above>

## Flag

Flag: none: <why it ships whole>

## Rollback

`git revert <sha>`.

## Assumptions

<!-- What you took for granted, one per line, for the approver to correct. `None.` when there is nothing. -->

## Agent

Agent: <model id> in Claude Code, attended
