# Handover: <feature>
Status: Draft
Built: <date>, branch `<branch>`, commit `<sha>`. Written by: <agent or person>

## Start it
```bash
<the commands, tried from a clean checkout on <date>>
```
Needs: <what must be installed, downloaded or plugged in, with sizes>. Stop it: <how>.

## Try this first
Ten minutes, the riskiest things first. For each: what to do, and what you should see.
1. <...>

## Decided for you
What the spec left open and the build had to settle. Say "keep" or what to change; a change is small now.
| Question | What was built | The other choice | Where it is written (A-n, D-n, OQ-n) |
|---|---|---|---|

## Known to be wrong or missing
Open defects, checks that were not run (device, browser, data), and test cases with no result. "None" only when `qa/results.csv` shows it.

## Waiting for a decision
From `aidlc_gate.py all --root NNN`: each open gate, who decides it, and the FAIL rows they would have to accept by name.
After the first use, ask for the retrospective (`aidlc-retrospective`): it turns what went wrong into rules and tests for the next build.
