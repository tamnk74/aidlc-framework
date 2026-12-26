# Ways to change a running system

| Pattern | Use when | How it goes | Undo |
|---|---|---|---|
| **Walking skeleton** | Building something new from several parts | The thinnest path through every part first, doing one trivial thing for real. Then widen it | Flag off |
| **Branch by abstraction** | Replacing something inside one codebase | Interface in front of the old one → callers use the interface → new one behind it → switch → remove the old | Switch back |
| **Strangler** | Replacing a whole system or service | A router in front → one route or capability at a time goes to the new system → the old one shrinks until it is empty | Route back |
| **Expand and contract** | Changing a schema, message or API that others use | Add the new shape → write both → backfill → switch reads → remove the old, in a later release (`aidlc-state-migration`) | Until the contract step: stop using the new shape |
| **Parallel run** | A wrong answer is expensive: money, permissions, reports | Run old and new on the same input, use the old answer, record differences until there are none for an agreed time | Turn the new one off |
| **Dark launch** | The risk is load, not correctness | Send real traffic to the new path and throw the answer away | Turn it off |
| **Flag or ring** | The risk is what users do with it | Off → test accounts → a few → everyone. Give the flag a removal date | Flag off |
| **Tidy first** | The change is hard only because of how the code is today | A refactor that changes no behaviour, merged alone, then the now easy change | Revert either one |

## Choosing

- New and separate: walking skeleton.
- Old code, same process: tidy first, then branch by abstraction.
- Old system, new system: strangler, with parallel run for the parts where a mistake costs money.
- Anything others read or write: expand and contract, whatever else you use.

## Mistakes that keep coming back

| Mistake | Instead |
|---|---|
| "Phase 1: database. Phase 2: API. Phase 3: UI." Nothing works until phase 3 | A thin path through all three first |
| Writing to two places with no comparison | Name the check that finds a difference, and who looks at it |
| No owner for the last 10%, so the old system runs for years | Removal is a step, with a date and a task |
| The backfill and the switch in one release | Separate steps. The backfill is checked before anything reads it |
| An undo that forgets what was written since | Say what happens to records created after the step |
| The easy parts first, to show progress | The part most likely to change the plan first |
| A one-way step in the middle | Move it to the end, or find the version that goes both ways |
