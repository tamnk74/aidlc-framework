# Commit message
```
feat(bookings): reject booking of an already taken slot

Implements conflict detection with a 409 SLOT_UNAVAILABLE response.

Refs: US-001 (US-001.1, US-001.2), NFR-001
Task: 001/T-003
Co-Authored-By: Claude <model> <noreply@anthropic.com>
```

One task per commit. The checks find a ticket's change by its `Task: NNN/T-nnn` trailer, also after the merge; a defect's fix says
`Fixes: DEF-nnnn`. A commit a person wrote says `Model: none` instead of the last line.

# PR description
**Task:** T-003 Implement POST /bookings with conflict check (UOW-1)
**Stories / criteria delivered:** US-001: US-001.1, US-001.2

## What and why
<2-4 sentences, the behavior added and the reason>

## How it was tested
- `pytest tests/bookings` -> 14 passed
- Criterion coverage: 2/2 for US-001 (ac_test_coverage.py)
- Lint/type/build: pass
- Not run: <anything not verified and why>

## Contract and design
- OpenAPI operation `createBooking` implemented as specified
- Deviations: <none | list with reason and proposed ADR/requirement change>

## Risks and rollback
<migration, flags, how to revert>

## Follow-ups
- Proposed new tasks: <title, stories, estimate>
