# Ways to split a hard problem

Pick by what makes the problem hard. Try two and compare them: the better cut has fewer seams, and each seam says less.

## Where to cut

| Cut by | Fits when | Watch for |
|---|---|---|
| **Who owns the data** | Several features write the same tables | A report or job that reads the table directly |
| **Business capability** (ordering, billing, refunds) | The words change meaning between areas ("order" to sales, "order" to the warehouse) | Copying the org chart instead of the domain |
| **Rate of change** | One part changes weekly and another yearly | Splitting two parts that always change in the same commit |
| **What fails together** | One slow or fragile dependency takes everything down | Adding a network call where a queue or a timeout was enough |
| **Load or cost** | One path needs ten times the capacity of the rest | Splitting for load nobody has measured. Make it a spike |
| **Trust** | One part touches secrets, money or personal data | Leaving the check on the wrong side of the line |
| **Stages of a flow** (receive, check, enrich, store) | Data moves one way, and each stage can be rerun | Stages that call back to earlier ones: that is not a flow |
| **Policy and mechanism** | Rules change, and the machinery that applies them does not | A "rules engine" for three rules |

Default to modules inside one deployable. A separate service is worth its cost only when the parts must be released, scaled or
secured separately, and that is a `D-n`, not a side effect of a table.

## Splitting something that already exists

1. List every reader and writer of the thing. Include jobs, reports, scripts and other teams.
2. Put one interface in front of it, in the same process, and move every caller behind the interface. Nothing else changes yet.
3. Give the data one writer.
4. Only then move the code, the data or the process.

Steps 1 to 3 give most of the benefit. Stopping there is a valid result.

## Splitting a task that is still too large

For `aidlc-task-breakdown`, when a task is estimated above L. Take the first that applies:

| The task is large because | Split into |
|---|---|
| Nobody knows how to do part of it | A spike (`aidlc-spike`), then the rest, estimated after the answer |
| It covers several cases | The simplest real case end to end, then one task per further case |
| It prepares and changes in one go | A refactor that changes no behaviour, merged alone, then the change |
| It changes a contract with many callers | Add the new one, move callers in groups, remove the old one |
| It moves data | Write both, backfill, switch reads, remove the old (`aidlc-state-migration`) |
| It has to be right and fast | Right first with a measured baseline, then fast against that number |
| It repeats one edit in many places | One place by hand to set the pattern, a task for the rest, a check that finds leftovers |

Do not split into "write the code" and "write the tests", or into "backend" and "frontend" with nothing usable between them.

## Signs of a wrong cut

- Every task touches two components.
- One seam needs several calls to do one thing, or passes a whole record so the other side can pick.
- Two components must be deployed at the same moment.
- A component's name is "common", "core", "utils" or "manager".
- What a component does is two jobs joined by "and", and each could go wrong without the other noticing.
- A component cannot be tested unless the others are running.
