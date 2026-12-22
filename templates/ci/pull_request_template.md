## What changes for the user

<!-- One or two sentences in the user's terms. -->

## AI-DLC record

- Feature: `aidlc/specs/NNN-slug/` <!-- or the lane: small change (its `change.md`), bug fix (DEF-nnnn), spike -->
- Tasks and criteria: <!-- e.g. 001/T-003 → 001/US-002.1, 001/US-002.2 -->
- Ticket and plan: <!-- construction/tickets/T-003.md, construction/plans/T-003.md (Approved by: <name> on <date>) -->
- Risk tier: <!-- from tier_check.py: 1, 2 or 3; Tier 3 lists its files and the mutation score -->
- Gate log: `aidlc/specs/NNN-slug/gates.md` <!-- G1 and G2 approved before this code (R1) -->
- Model and command: <!-- e.g. claude-opus-5-5, /aidlc-develop 001 T-003 -->

## Human gates (AI-DLC G1-G5)

- [ ] G1 Requirements signoff and G2 Spec freeze are in the gate log (or: light lane, scope agreed in the issue)
- [ ] G3 Code review: a person who did not write this read every changed line; Tier 3 paths line by line, and approves this pull request (R6)
- [ ] G5 Deployment approval: the owner asked for this merge (R9)

## Code review checklist

**Safety contract** (instruction file → Forbidden / Mandated)
- [ ] Nothing this change adds breaks a Forbidden rule; every Mandated rule still holds

**Secure coding**
- [ ] Every new input is validated at the boundary
- [ ] No command, path or query built from unvalidated input
- [ ] No secret, token or credential in code, tests or fixtures

**Quality**
- [ ] Tests added or extended for every requirement; none weakened, skipped or deleted
- [ ] The project's checks pass; coverage thresholds hold
- [ ] Docs updated for any user-visible change

## What a person verified

<!-- Beyond the tests: what the reviewer ran or read by hand (construction/reviews/T-nnn.md → Verified by hand). -->

## Rollback

<!-- How to undo this: `git revert <sha>`, a flag, a previous release. -->
