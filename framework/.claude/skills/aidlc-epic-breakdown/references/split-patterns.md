# Ways to split

A good split leaves pieces that each do something a user would notice. Try these in order and stop at the first that fits.

| Pattern | Ask | "Manage refunds" becomes |
|---|---|---|
| Steps of the work | What does the person do first, next, last? | ask for a refund; approve it; see it paid |
| Happy path, then the rest | What is the simplest case that works from start to end? | refund a whole order; then part of one; then one paid in two ways |
| Rules | Which rules could be added later? | refund within 30 days; then exceptions by a manager |
| Kinds of data | Which kind comes first? | card payments; then bank transfers |
| Who | Which user needs it first? | the shop's staff do it for the buyer; then buyers do it themselves |
| Operations | Does "manage" hide create, see, change, cancel? | see refunds; cancel a refund |
| By hand first | What can a person do behind the scenes for now? | staff get an email and refund by hand; then it is automatic |
| Quality later | Does it have to be fast or handle many at once on day one? | works for one shop; then for a thousand |
| Find out first | Is it big only because nobody knows how? | a time-boxed spike that answers one question; then the story |

**Splits that do not work**

| Split | Why not |
|---|---|
| Screen, then API, then database | None of them does anything alone, and nothing can be shown until the last one is done |
| Build, then test, then document | These are parts of finishing each story |
| "Part 1" and "Part 2" | If nobody can name what each part gives the user, it was not split |
| By team | The user waits for the slowest team, and nobody owns the whole |

**Is a story small enough?** Someone can explain it in a minute, it has at most five criteria, it can be shown on its
own, and it would still be worth shipping if the next one never came. "And" between two outcomes means two stories.

**Is an epic the right size?** Two to eight stories, one outcome, one sentence that says it is done. It becomes one feature
folder. An epic with one story may be a fast-lane change. An epic that needs two "done" sentences is two epics.

**Work with no user in it** (a migration, a licence renewal, a new hosting contract): fold it into the first epic that needs it. If it
truly stands alone, name who is better off when it is done and what they will notice.
