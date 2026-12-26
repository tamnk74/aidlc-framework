# Interaction patterns

For the Interactions table of a screen spec. Take what the screen needs. `design-hub/rules.md` and the way the product
already behaves come first: a pattern people know beats a better one they don't. A behaviour that no criterion states
is a question for the Product Owner (R2), not a line to slip into the spec.

## Every action answers three questions
Did it hear me (at once), did it work (when it is done), and how do I go back? A row in the table with an empty cell is a
state nobody designed.

| Wait | Show |
|---|---|
| under 0.1 s | the result itself |
| 0.1 to 1 s | the control changes: pressed, busy |
| 1 to 10 s | progress where the result will appear; the rest stays usable |
| over 10 s | what is happening, how far, a way to leave and be told later |

Show the result before the server confirms it only when failure is rare and putting it back is easy.

## Forms
- Ask only for what this step needs. Never ask for what the product knows. Order by how people think about it.
- One column. A visible label above each field; help before the mistake; optional fields marked, when most are required.
- Check a field when the person leaves it, not while they type. Clear the error as soon as it is right.
- On submit, list what is wrong, go to the first one, and keep everything that was typed.
- Good defaults beat more options. Long forms: steps with names, saved as they go.

## Destructive or costly actions
| The action | Do |
|---|---|
| can be undone | do it, and offer Undo in the message |
| cannot be undone, small | confirm with the name of the thing and the verb: "Delete invoice 1042" / "Keep it" |
| cannot be undone, large, or touches others | say what will be lost and for whom, and have them type its name |

Never "Are you sure?" with Yes and No. Never put it next to the action people use all the time. The project's own safety
rules may ask for more.

## Lists and search
- First time: what will be here, and the action that starts it. No results: what was searched, and how to widen it. These are two states.
- Filters show what is on and how to clear it, and live in the URL. Selecting many shows how many, and what applies to all.
- Going back returns to the same place in the list.

## Choosing the container
A new page for a task of its own; a side panel to look at one while keeping the list; a dialog for one short decision
that blocks everything else. A dialog that opens a dialog is a page.

## Showing the right amount
Summary first, detail on request, rare settings behind a named link. Hide what is rare, never what is needed. Don't hide a
disabled action without saying why: show the reason beside it.

## Words
- Buttons are a verb and its object: "Send invitation". The same verb in the title and the message: "Invitation sent".
- An error says what happened, then what to do: "The file is over 20 MB. Split it, or upload a link." No codes alone, no
  blame, no apology as filler.
- The person's words, not the system's. One name per thing: use `glossary.md`.
- Sentence case or title case: whatever `rules.md` says, everywhere.

## Sources
Restated in our own words from the Bencium UX designer, the Vercel Web Interface Guidelines, Anthropic
`frontend-design` and `ui-ux-pro-max`.
