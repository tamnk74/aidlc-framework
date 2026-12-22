# T-nnn: <what the user can do when this ticket is merged>
Status: Draft
Unit: UOW-n · Spec: `construction/UOW-n/spec.md` · Task row: `construction/tasks.md`

<!-- One ticket = one thin slice of the spec that can be merged and reverted on its own.
     It is the contract the plan, the tests and the review are checked against. Fill every section;
     write `None: <reason>` instead of leaving one empty. ticket_check.py checks it. -->

## Acceptance criteria

<!-- Copied from inception/user-stories.md, never reworded: a criterion that looks wrong goes back to the
     PO as a change request (R3, R8). Level = where the test that proves it lives:
     unit (next to the code), int (against a real or disposable dependency), contract (route request/response shape),
     e2e (browser or full-stack scenarios). A criterion that crosses a module boundary or an external system
     (an external API, a database, a state file) needs int, contract or e2e, not only unit. -->

| ID | Given / When / Then | Level | Test cases |
|---|---|---|---|
| US-001.1 | Given ... When ... Then ... | unit | TC-001 |

## Data touched

<!-- Class is one of: none, local-state (a state file), platform-read, platform-write, secret-metadata,
     secret-values, cloud-read, cloud-write (platform = what the product itself runs on or manages, such as its
     database or queue; cloud = an external cloud service). Access is read or write.
     secret-values: the values are never shown (Forbidden); the ticket is Tier 3.
     cloud-write: only the writes listed in `[develop] allowed_cloud_writes` exist; anything else needs the
     owner's decision first. -->

| Data | Access | Class |
|---|---|---|
| Orders in the selected environment | write | platform-write |

## Files

<!-- From the unit's spec. create or change (delete only with a reason). -->

| File | Action | Why |
|---|---|---|
| `src/orders/refund.ts` | change | ... |
| `src/orders/refund.test.ts` | change | US-001.1 |

## Risk tier

Tier: 2 · <the highest tier of the files above (docs/aidlc/risk-tiers.md), and why>

## Flag

<!-- What turns the behaviour off without a revert. If the project has no feature-flag service, name an existing
     CLI flag or setting (`--dry-run`, ...), a new flag the spec adds, or `none: <reason>`.
     Kind: `permanent` (a product option users keep) or `rollout` (exists only to ship this safely).
     A rollout flag needs an owner and a removal date when it is created; removing it is a ticket of
     its own once it is fully on (release_manifest.py checks this at Launch). Examples:
       Flag: `--dry-run` · permanent
       Flag: `--new-orders-view` · rollout · owner Sam · remove by 2027-03-01 -->

Flag: none: read-only view, ships whole; `git revert` removes it

## Rollback

<!-- How to undo it after merge. Default `git revert <sha>` on main. Say what else is needed: a
     state file whose format changed, a README line, a running instance to restart. -->

`git revert <sha>` on main. No state file changes.

## Out of scope

- ...
