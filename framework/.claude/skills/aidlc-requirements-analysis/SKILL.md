---
name: aidlc-requirements-analysis
description: Analyst skill, AI-DLC Phase 1 (Analyze). Turn a short business intent or idea into validated requirements, user stories, and units of work using the AI-DLC (AI-Driven Development Life Cycle) Inception phase. Asks clarifying questions first, waits for answers, then drafts. Use whenever the user mentions AIDLC or AI-DLC, Inception phase, mob elaboration, requirements analysis, "analyze this requirement", user stories, units of work, bolts, or hands over a rough product idea or feature request they want turned into a build-ready spec, even if they never say "AIDLC".
---

# AI-DLC Requirements Analysis (Phase 1: Analyze)

In AI-DLC the AI proposes and the humans decide. Inception exists to convert a vague business intent into a validated, traceable spec before any design or code happens. The cost of a wrong assumption here multiplies through every later phase, so the AI's job is to surface what it doesn't know, not to fill gaps with plausible guesses.

The workflow has four stages. Do them in order and stop at each gate.

```
Intent -> 1. Intake -> 2. Clarify (GATE: user answers) -> 3. Draft requirements (GATE: user validates) -> 4. Stories + units of work
```

## Stage 1: Intake

Restate the intent in 2-4 sentences, then record what you can infer and what you cannot. Check what the user already gave you (pasted text, uploaded files, earlier messages) before asking about it. Scan for:

- **Intent**: the business outcome wanted, not the feature requested
- **Users/actors** mentioned or implied
- **Constraints** already stated (deadline, budget, tech stack, compliance)
- **Greenfield vs. existing system** (matters for scope and NFRs)

Do not write requirements yet.

**When the feature comes from an epic** (`aidlc/product/<initiative>/epics.md`), start `intent.md` from its outcome, its `Done when` and the
objectives it serves, with a line `From: <initiative>/EP-n`. Without a PRD there is no objective, so ask for the success metric. Read the constraints,
assumptions and open questions of `prd.md` and `epics.md`: do not ask again what they settle, and cite the ones this feature rests on
(`<initiative>/A-2`) instead of copying them. In stage 4 each story line becomes one or more `US-nnn` that cite `<initiative>/EP-n.m` under
`**Traces to:**`, the epic's `Done when` becomes a criterion of a Must story, and a story that is dropped goes to Out of scope with its reason.

**When the intent comes with material** (conversations, notes, documents, tickets), run
`aidlc-requirements-extraction` first, and `aidlc-research-synthesis` when there are two or more sources
or outside research to compare. Then
start stage 2 from their contradictions, evidence gaps and low-confidence statements, and skip
whatever the sources already settle.

## Stage 2: Clarify (questions before drafting)

Read `references/question-bank.md` for the categories and good question patterns. Then ask the user questions, with these rules:

1. **Ask only what the intent leaves open.** Skip categories the user already answered. Typically 6-12 questions in the first round; fewer if the intent is detailed.
2. **Make each question easy to answer.** Offer 2-4 concrete options plus "Other" and, where you have a sensible default, mark it as `(suggested)` so the user can accept with one word. Open-ended questions are fine when options would be guesses.
3. **Group by theme** (Users & goals, Scope, Functional behavior, Non-functional, Constraints & risks), numbered so the user can reply "1 a, 2 c, 3 skip".
4. **Prioritize.** Put the questions that could change the shape of the solution first. If something is a detail you could safely default, don't ask; list it later as an assumption.
5. **Offer a fast path.** End with: "Reply 'use defaults' and I'll proceed with my suggested answers and mark them as assumptions."
6. **If the user answers partially or vaguely**, ask a short follow-up round (max 2 rounds total) rather than guessing silently. Contradictory answers must be pointed out and resolved.

When the environment provides a tappable-choice tool, use it for 1-3 of the highest-impact questions and put the rest in text. Otherwise use a numbered text list.

After the first round of answers, run `aidlc-question-sweep` to find what the round missed (other
roles' perspectives and a fresh-context analyst), and ask its blocking questions before drafting.

**Stop after asking.** Do not draft anything until the user responds. This pause is the central discipline of AI-DLC: the human validation is what makes the later artifacts trustworthy.

In a run (`/aidlc-run`), this is the `questions` round, merged with the question sweep; the validation of stage 3 waits for the `review` round, and stories are drafted before it (framework section 3, Runs).

## Stage 3: Draft requirements, then validate

Once answers arrive, write the requirements using the template in `references/templates.md`. Key points:

- **Functional requirements** get stable IDs (`FR-001`), are phrased as testable statements ("The system shall..."), and each traces to the business intent.
- **Non-functional requirements** (`NFR-001`) are first-class, not an afterthought. AI-DLC treats them as persistent guardrails that every later phase and agent reads. Cover performance, security, privacy/compliance, availability, scalability, accessibility, observability, and cost, with measurable targets where the user gave them, and `TBD` where they didn't.
- **Assumptions, open questions, out-of-scope, and risks** each get their own section. Anything you defaulted goes under Assumptions with the question it came from, so nothing is silently decided.
- Flag any requirements that conflict, overlap, or are not testable.
- The `Source` of each FR cites where it came from: the intent, a question (`Q3`), and the extracted
  statements (`EX-002`) when there are sources; set those statements' `Used by` to the FR.
- IDs: `OQ-n` for open questions (with an owner), `A-n` for assumptions, `RK-nn` for risks (with
  likelihood, impact, mitigation, owner, status). Formats in `references/templates.md`.

Then run `aidlc-risk-identification` and `aidlc-gap-analysis` on the draft: risks, dependencies and
blockers against the stack, and what the draft leaves out; high gaps come back as questions before
you present the draft. Present it through `aidlc-stakeholder-validation`: a human review that strikes
what the sources do not support, read-backs to stakeholders, and conflicts settled as decisions.

Present the draft and ask for validation: "Anything wrong, missing, or out of scope? Confirm and I'll move on to user stories and units of work." Do not proceed to stage 4 until the user confirms or corrects. If they correct, revise and show only what changed.

## Stage 4: User stories and units of work

After requirements are validated:

**User stories** (`references/templates.md` has the format): one per distinct user-visible capability, written as "As a <persona>, I want <capability> so that <outcome>", each with 2-5 Given/When/Then acceptance criteria and the FR/NFR IDs it traces to. Stories should be small enough for one person to explain in a minute and independently testable. Add a priority (Must/Should/Could) and rough size (S/M/L).

**Units of work** (they group the stories *inside* one feature; an epic `EP-n` is the level above and becomes a feature): cohesive groupings of stories that can be built, tested, and delivered together in a *bolt*, a short cycle of hours to days rather than a sprint of weeks. A good unit has a clear purpose, a bounded set of stories, few dependencies on other units, and its own definition of done. For each, list the stories included, the dependencies, a suggested build order, and the NFRs that apply. Include a short dependency view (a simple list or a Mermaid diagram) so sequencing is obvious.

Before G1, run `aidlc-question-sweep` once more and `aidlc-gap-analysis` again on the stories, then
`aidlc-requirements-brief`: the one document the Product Owner signs at G1, and where Ideate starts.

Finish with a **traceability check**: every FR is covered by at least one story, every story belongs to exactly one unit, and every NFR is attached to the units it constrains. Report any gaps instead of papering over them. An FR that is a constraint on the work (a build order, say) rather than something a user does may have no story: the Product Owner records "FR-010: no story (reason)" in `inception/trace-notes.md`, and the trace shows it as n/a.

## Output

Write the artifacts as files so they persist across sessions (AI-DLC keeps context in the project repository). Each feature gets its own folder `aidlc/specs/NNN-slug/` (next free number, never reused; see `aidlc/specs/README.md`). Default layout:

```
aidlc/specs/NNN-slug/inception/
  intent.md            # project charter: restated intent, success metric, scope, stakeholders
  sources.md           # registered, classified sources SRC-nn (aidlc-requirements-extraction)
  extracted.md         # cited statements EX-nnn
  research-synthesis.md  # themes, contradictions, evidence gaps (aidlc-research-synthesis)
  questions.md         # the questions asked and the user's answers (rounds, incl. question sweeps)
  requirements.md      # FRs, NFRs, constraints, assumptions, open questions, risk register
  glossary.md          # terms this feature adds or changes, data classification (PII, payment)
  user-stories.md
  units-of-work.md
  gap-analysis.md      # gaps GAP-nn and their routes (aidlc-gap-analysis); risks RK-nn live in requirements.md
  validation.md        # human review, read-backs, decisions DEC-n (aidlc-stakeholder-validation)
  requirements-brief.md  # the Requirements Brief the PO signs at G1 (aidlc-requirements-brief)
```

`requirements.md` starts with `Status: Draft`. Only the product owner moves it to `Status: Validated on <date>`, at Gate G1; record that sign-off in `aidlc/specs/NNN-slug/gates.md` (see the framework in `.claude/skills/aidlc-workflow-status/references/framework.md`). The glossary is part of the context store every later phase reads, so keep terms in the business's own words. Read `aidlc/specs/system/glossary.md` first and reuse its terms; at G1, merge this feature's new terms into it (with the feature number).

**Security at intake:** classify the data the system touches (PII, payment, credentials), and turn compliance needs and audit-logging needs into NFRs.

Use markdown. If the user wants a single document, or only wants part of the flow (e.g. just requirements), do that. In a chat-only environment with no file tools, put the content in the reply with the same headings. Keep the closing message short: what was produced, the biggest open risks or assumptions, and the suggested next step: Gate G1 (Requirements Signoff by the product owner), then Phase 2 Ideate (aidlc-design-brief if there is a UI, aidlc-architecture-design, aidlc-test-strategy).

## Judgment calls

- **The intent is already detailed**: shorten stage 2 to the few real gaps; don't ask for the sake of ritual.
- **The user says "just draft it"**: comply, but mark every inferred item as an assumption and list the top open questions at the top of the document.
- **The intent is actually a solution** ("build a dashboard with React"): ask what outcome it serves, since the underlying need often shapes different requirements.
- **Scope is too big for one pass** (several outcomes, or over about eight stories): propose `aidlc-epic-breakdown`, then analyze the first epic fully.
- **Brownfield (a repo like this one already exists)**: read the README and the code that the intent touches before asking; ask only about behaviour the code doesn't settle.
- Stay in Analyze. Don't select architectures, schemas, or frameworks here beyond constraints the user stated; record those as constraints.