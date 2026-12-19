---
name: aidlc-threat-model
description: Architect skill, AI-DLC Phase 2 (Ideate), architecture track, evidence for Gate G2 and G5. Turn the short STRIDE table of the architecture into a traceable threat model for one feature, with assets, data flows and trust boundaries in Mermaid, one row per threat with an ID (TM-nnn), risk, mitigation, the test case or task that proves the mitigation, an owner and a status, then check it with a script. Use whenever the user asks for a threat model, security review of a design, STRIDE, attack surface, trust boundaries, abuse cases, "what could go wrong security-wise", security sign-off before spec freeze, or when a feature adds an endpoint, a trust boundary, money movement, personal data, a new dependency or an AI tool call, even if they only say "is this design safe?".
---

# AI-DLC threat model

The architecture document carries a short STRIDE table. That is enough for a change with no new
attack surface. This skill is for the features where it is not: the threats get IDs, so a test case
can prove each mitigation and the release gates can see what is still open. A threat with no check
behind it is an opinion; a threat with a passing test case is evidence.

Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. You act as the
Architect (`aidlc-architect-agent`). QA owns the test cases; you ask QA for them, you don't write them (R2).

## When it is needed

Run it when the feature does any of these. Otherwise say "architecture section 9 is enough" and stop.

- adds or changes a public endpoint, an internal port, or who may call what
- moves money, or touches credentials, tokens or personal data
- lets a model call a tool, or passes model output into code that acts
- adds a third-party dependency, a queue, a store or a new trust boundary
- has a security or compliance NFR

## Workflow

1. **Load context.** `inception/requirements.md` (security, privacy and audit NFRs, data classification
   in `aidlc/specs/system/glossary.md`), `construction/architecture.md` (containers, section 9),
   the unit contracts (`openapi.yaml`, `.proto`: which role may call each operation), and the ADRs the
   feature cites. Read `CLAUDE.md` for invariants the project already protects (for example a
   money-safety list). An invariant is an asset: write it down as one.
2. **Draw the data flow.** One Mermaid flowchart: actors, processes, stores, and a dashed box per
   trust boundary (browser, public edge, internal network, each database, each third party, the model).
   Only what this feature adds or touches.
3. **List the threats.** Walk each boundary crossing with STRIDE (Spoofing, Tampering, Repudiation,
   Information disclosure, Denial of service, Elevation of privilege). For AI features add: prompt
   injection through data, tool arguments from the model, and actions taken without a person confirming.
   Write abuse cases the way a tester would: "user B sends user A's order id".
   Use `references/threat-model-template.md`. Each row:

   | Column | Content |
   |---|---|
   | ID | `TM-001`, numbered per feature |
   | Threat | one sentence: who does what to which asset |
   | STRIDE | one or more of S, T, R, I, D, E |
   | Component | the service or boundary, named as in `aidlc/config.toml` |
   | Risk | High, Medium or Low (likelihood and impact, with the reason in Notes) |
   | Mitigation | the control, citing the NFR, ADR or contract rule that requires it |
   | Verified by | the `TC-nnn` that proves it, or the `T-nnn` that will build it |
   | Owner | the person who accepted the risk, for `accepted` rows only |
   | Status | `open`, `mitigated`, `accepted` or `transferred` |

4. **Close the loop with the other tracks.**
   - A mitigation that no requirement asks for is a missing NFR: raise it with the Product Owner (R10).
   - A mitigation with no test case: ask QA to add one (`aidlc-test-case-design`, type `security`).
   - A mitigation nobody builds: add a task in `aidlc-task-breakdown`.
   - A significant control (auth model, key handling) is an ADR: `aidlc-adr-records`.
5. **Check it.**
   ```bash
   python3 .claude/skills/aidlc-threat-model/scripts/threat_check.py --root aidlc/specs/NNN-slug
   ```
   FAIL: duplicate IDs, a `mitigated` row with nothing in Verified by, a Verified by ID that does not
   exist, an `accepted` row with no owner, a High risk still `open`. WARN: a STRIDE category nobody
   considered, a Medium risk still `open`, a mitigation whose test case failed.
6. **Present for validation.** Show the High and Medium rows, what is still open, and what you
   propose to accept. Only a named person accepts a risk (R4); never fill in the Owner yourself.
   The file starts with `Status: Draft`; the Architect sets `Validated on <date>` at Gate G2.

## After Spec Freeze

- The threat model is part of the frozen spec. A change to it follows `aidlc-change-request` (R3).
- At G5 the gate pack fails on a High risk that is still `open`. Mitigate it, or have the release
  approver accept it by name.
- A security incident or a vulnerability report (`aidlc-incident-response`) adds a row here and a
  regression test case, so the same hole cannot reopen unnoticed.

## Quality bar

- Every row names a concrete asset and a concrete actor. "Data could leak" is not a threat.
- No security by assumption: "internal network" is a boundary, not a control.
- Local-only shortcuts the project accepts on purpose are listed once under "Accepted by design",
  with where the production answer is described, not repeated as threats.
- Never paste real secrets, tokens or personal data into the document as examples.
