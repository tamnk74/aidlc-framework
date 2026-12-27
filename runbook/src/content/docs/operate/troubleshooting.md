---
title: Troubleshooting
description: Symptoms, causes and fixes for the problems that come up when running AI-DLC.
---

| Symptom | Cause | Fix |
|---|---|---|
| A gate pack shows FAIL | A checker found a real gap | Read the detail column; each phase page has a "If something fails" table. Fix the artifact, or have the approver accept it by name as a condition. |
| "AI-DLC guard: ..." and the call is refused | Claude tried to push, tag, merge a pull request, or write the gate log another way | Do that step yourself in your terminal, or see [The guard](/aidlc-framework/operate/guard/) to make it ask instead |
| G3 says "no approval counts" | Nobody else has approved the pull request, or code changed after they did | The message says why for each reviewer. Ask for a new review. Working alone: set `[review] source = "record"` on the default branch |
| A check says "nothing to check for 003/T-004" | No commit names the ticket, or the base is the branch itself | End the commit with `Task: 003/T-004`, or pass `--base` with the ref the work started from. |
| "cannot compare with 'main'" | This clone does not have the branch | `git fetch origin main`, or pass `--base`. |
| "no commits in main..HEAD: there is nothing in this release to check" | The release is already merged, or `--base` names the release itself | Leave `--base` out: the last tag, or everything since the framework came in, is used. |
| Commands such as `/aidlc` are unknown, or the guard never asks | The session was started in another folder | Start Claude Code in the project's folder. |
| `/aidlc-develop` refuses to start | G2 is not approved for the task's unit (R1) | Finish Ideate and run `/aidlc-gate G2 003 UOW-n`. |
| Claude wrote a gate row you never approved | A rule was broken (R4) | Say so; the row is removed. Approvals are your words, by name, in the conversation. |
| `aidlc_doctor.py` says a skill or script "does not exist" | A command or doc names a skill or script that was renamed or not installed | Fix the reference, or install the skill; re-run the doctor. |
| `aidlc_doctor.py` warns a skill is "not in skill-map.md" | A new skill was added without its map and framework rows | Add it to `skill-map.md` and `framework.md` section 2 or 6. |
| `kb_build.py check` fails in CI | A generated knowledge-hub page is out of date | `python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py build`, then commit the result. |
| `openapi_check.py` says PyYAML is required | Python lacks PyYAML | `python3 -m pip install --user pyyaml`. |
| A running instance returns an error that makes no sense | It was started from an older build | Check which build it runs before diagnosing; restart only an instance you started. |
| `install.py status` lists `.new` files | An upgrade found a file you edited | Merge the `.new` file into yours and delete it; see [Upgrade](/aidlc-framework/install/upgrade/). |
| A status says an artifact is stale | Something it depends on changed after it was validated | Re-run the owning skill's step, or a change request if G2 is passed. |
| Two Claude sessions edit the same files | Both work in one working tree | Give each session its own phase or files; make edits small and re-read before writing; commit from one session. |
| A check fails twice after repair attempts | Claude stops by rule | Read the failure log it shows you, and decide: fix by hand, change the spec, or drop the task. |
| `doc_drift.py` fails | A doc names an option, script, route or variable the code no longer has, or a user-visible change has no README change | Update the doc from the code (`/aidlc-docs`); you check the diff. Never change code just to match a stale doc. |
| `instruction_check.py` fails | The instruction file or a rule file cites something renamed or removed, or the two copies of the safety contract differ | `/aidlc-instructions review`: fix the line with the owner; a Forbidden or Mandated change is Tier 3. |
| `rule_eval.py` fails on a branch | The diff adds a line an active learned rule forbids | Change the code. If the rule is wrong, retire it with a reason you accept; never edit its fixtures to pass (R8). |
| `pir_check.py` fails | A post-incident review lacks its AI section, a person's acceptance of the root cause, an owner or due date, or a learn action | `/aidlc-pir`: fill what is missing from the evidence; ask, never invent. |
| `log_scan.py` reports everything as new | No baseline is saved | On a normal day, `log_scan.py ~/app.log --since 24h --save-baseline`. |
| The triage ranks the wrong commit first | The failing route's handler imports little, or the cause is outside the code it reads | Treat the ranking as a lead, not a verdict; `/aidlc-rca` confirms with a failing test. |
| A test looks wrong | The test or the criterion may be wrong | It goes back to its owner (the criterion to the PO, the case to QA). Never weaken it to go green (R8). |
