# Ten principles for judging a screen

Walk the journey first, as the persona, with their goal. Then ask these. Each question is about what a person meets.

| ID | Principle | Ask | Typical trouble |
|---|---|---|---|
| C1 | Purpose | In five seconds: what is this screen for, and what do I do next? | two primary buttons; the main action below the fold on a phone |
| C2 | Hierarchy | Does the eye land in the order of importance? Does size match weight in the task? | everything bold; metadata louder than the title; equal gaps, so no groups |
| C3 | Reduction | What can go without losing meaning? | a label that repeats its heading; a card around one line; help text for something that should be obvious |
| C4 | Words | Would the persona say it this way? Does the button say what will happen? | "Submit"; system words; the same thing under two names; "Are you sure?" with Yes and No |
| C5 | Feedback | After each action, is it clear that it worked, is working, or did not? | silent save; spinner with no end; success shown where nobody looks |
| C6 | Recovery | Can a mistake be prevented, undone or fixed without starting again? | delete with no undo; an error that clears the form; a dead end on 0 results |
| C7 | Consistency | Same thing, same look, same place, same name, here and in the rest of the product? | three button styles; dates in two formats; a pattern that exists already, drawn again |
| C8 | Effort | Count the steps, the fields, and what must be remembered from another screen. Which can go? | asking for what the product knows; a form where picking from a list would do; no sensible default |
| C9 | Access | Keyboard only, 200% zoom, no colour, a screen reader, one hand on a phone: does the journey still finish? | hover-only actions; status by colour; focus lost when a dialog closes |
| C10 | Character | Does it look like this product, or like any product? Is the memorable thing in its one place? | the defaults listed in `.claude/skills/aidlc-visual-direction/references/direction-guide.md`; decoration competing with the task |

## Basis and severity

| Basis | Means |
|---|---|
| `measured` | a number, a missing element, a count of steps: anyone who looks gets the same answer |
| `seen` | visible in the picture you name |
| `opinion` | a good designer could disagree. Never a blocker |

When unsure, use the weaker one.

| Severity | Means |
|---|---|
| `blocker` | a person cannot finish the journey, or loses something they cannot get back |
| `major` | they will hesitate, make a mistake or have to ask |
| `minor` | polish |

## Every state counts

First use with nothing in it, one item, very many, the longest real name, slow, failed, not allowed, offline when it
matters. Most products are judged on these, and most designs are drawn without them.

## Traps for the critic

- Asking for more. The usual improvement is less: try removing before adding.
- Taste as fact. "I would use blue" is not a finding. "The link and the text next to it look the same" is.
- Judging a tool used all day by the standards of a landing page. Density can be the kindest choice.
- Being thorough instead of useful. Say what matters most and stop.
