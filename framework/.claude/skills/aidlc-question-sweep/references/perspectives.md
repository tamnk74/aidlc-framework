# Perspectives for the question sweep

Read the intent and the draft requirements as each role below. Each one will build or check
something from this spec in a later phase; the questions are what they would come back with.

| Perspective | Reads the spec to... | Typical questions it raises |
|---|---|---|
| **End user** | do their job with the feature | What do I see first? How do I know it worked? What if I make a mistake, can I undo it? What do I do when it fails? How often will I use it, and in what situation (in a hurry, during an incident)? |
| **The person who asked** | get the outcome they wanted | How will we know it succeeded (the metric)? What would make this a failure even if it works? What is the deadline, and why? |
| **Designer** | draw every screen and state | Where does it live in the product? What is shown when there is nothing, too much, or an error? Which words does the user know for these things (glossary)? Keyboard and screen-reader use? |
| **Architect** | choose the approach and contracts | Where does the data come from, how fresh must it be, how much of it is there? Does it write anything, and under which rule? What must keep working if a dependency is down? |
| **Developer** | build each story test-first | Is each criterion observable and specific enough to test? What are the exact limits, units, defaults and orderings? |
| **QA** | write a failing test for each criterion | What is the expected result in numbers or exact text? Which inputs are invalid, and what happens? Which permissions or contexts behave differently? |
| **Operations** | release, support and roll back | How is it rolled back? What will users report when it breaks, and what does support need to see? Any long-running operation, migration or setting that changes? |
| **Security** | find the abuse case | Who must not see or do this? What could a legitimate user do with it that they should not? Which data is sensitive, and could it leak into logs, errors or the UI? |
| **The product's own contract** | keep existing promises | Which line of the README changes? Which existing behaviour could regress? Does it touch a Forbidden or Mandated rule? |

Kestrel reading: the end user is one engineer on their own machine, often during an incident, with
production contexts open. Ask about `--read-only`, production contexts (`prod`, `prd`), Secret
values, and which Google Cloud project and credentials the feature uses, whenever the intent goes
near them.
