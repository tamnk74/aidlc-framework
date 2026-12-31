---
name: aidlc-business-alignment
description: Product Owner skill, AI-DLC Phase 1 (Analyze), product level. Prepare and record the agreement with the business owner on one initiative after its technical assessment - the solution option, MVP and overall scope capability by capability, key business rules with who decided them, technical constraints and the alternatives offered, priority, timeline, what each quarter delivers, and the decisions still open with an owner and a default - checked by a script, and skipped with a reference when both sides agreed already. Use whenever the user asks to align with the business, a sponsor or a product manager, to agree or confirm scope, MVP or quarterly deliverables, for an alignment meeting agenda or its minutes, or to list outstanding business decisions of an initiative, even if they only say "get the business to confirm". For the requirements of one feature use aidlc-stakeholder-validation, for the PRD aidlc-product-requirements, and for a change after Spec Freeze aidlc-change-request.
---

# AI-DLC business alignment (Phase 1: Analyze, product level)

The PRD said what the business wants. The assessment said what it takes. This step puts the two side by side in front of the person who can choose, and
writes down what they chose. Its worst result is a polite meeting after which each side remembers another scope.

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`). The business owner decides. Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `prd.md` and `assessment.md` of the initiative. **Output:** `aidlc/product/<initiative>/alignment.md`, in the format of
`references/alignment-template.md`.

## Is it needed?

Ask whether the business owner has already agreed to the solution, the MVP and the timeline **after** seeing the assessment, or saw
the same facts in the first review. If so, write the short form: `Already aligned: <where and what>`, with their name and the date. If
the assessment changed the option, the date or the scope since, it is needed.

## Steps

1. **Find what changed.** Compare the assessment with the PRD: a Must that costs more than expected, a date that does not fit, a constraint that removes an
   option. These are the meeting; the rest is confirmed in one go.

2. **Draft the proposal** in the template: the recommended option in business words, and each capability as `MVP`, `later` or `out` with its reason. The MVP is the smallest set
   that moves an objective of the PRD, not all the Musts by default. A Must left out of it needs the business owner's yes.

3. **Write each question so that it can be answered**: the options, what each costs in time or scope, your recommendation. Five questions at most;
   the rest get a default.

4. **Business rules**: only those that change the scope or the effort (who may do it, limits, what happens to existing data). Details belong to the
   feature's requirements.

5. **Say what each quarter delivers** as something people can use, and how anyone will see that it is there. "Backend done" is not a deliverable.

6. **Stop for the meeting.** Show the agenda: what changed, the questions, the proposal. After it, record the answers as they were given, with who gave
   them. Something nobody decided goes to `## Decisions still open` with an owner, a date and what happens if nobody decides.

7. **Carry it back.** Scope, priorities and dates that changed are changed in `prd.md` too, or the two will disagree. Then check:

   ```bash
   python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --item <initiative> --step alignment
   python3 .claude/skills/aidlc-product-requirements/scripts/product_check.py --root <initiative>
   ```

## Present it

Show the MVP, what was left out, the quarterly deliverables and the open decisions. `Status: Approved by <business owner> on <date>` is
written only when that person's agreement was given in this conversation, or the Product Owner reports it with where and when (R4).
Next: `/aidlc-capacity <round>` in a planning round, else `/aidlc-epics <initiative>`.

## Judgment calls

- **The business owner wants all of it by the date:** show what fits by the date and what the rest would take. Do not agree to both.
- **Two business owners disagree:** record both positions and name who decides. Do not write the average.
- **The agreed date is before the assessment's:** write down who accepted the risk, or it will be read as a promise.
