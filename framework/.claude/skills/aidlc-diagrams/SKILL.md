---
name: aidlc-diagrams
description: Architect skill, AI-DLC Phase 2 (Ideate), architecture track, usable any time. Generate Mermaid diagrams of the system and of one feature's design, meaning C4 context and container views, sequence diagrams of a request or a guarded change, data flow with trust boundaries, state machines and entity relationships, drawn from the real code and the design note rather than from memory, with every new element marked and traced to a decision or requirement, then check with a script that every file, route and ID a diagram names exists. Use whenever the user asks for a diagram, architecture diagram, sequence diagram, data flow, flowchart, C4, state diagram, ER diagram, "draw how X works" or "show the flow of Y", even if they only say "picture this".
---

# AI-DLC diagrams (Phase 2: Ideate)

A diagram that shows a component the system does not have is worse than no diagram: people trust
pictures. So every box here comes from the code, the knowledge hub, or a decision in this feature's
design note, and what the feature adds is visibly marked as new. Get from concept to diagram in
minutes, but never from imagination.

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

## Kinds

| Kind | Mermaid | Use it for |
|---|---|---|
| `context` | `flowchart` (C4 level 1) | the system, its users, the external systems it calls, local state files |
| `container` | `flowchart` (C4 level 2) | the UI, the server, its clients of external systems, background workers, data stores |
| `sequence` | `sequenceDiagram` | one request end to end: UI → route → input validation → guard → client → external API, with the error paths |
| `dataflow` | `flowchart` with dashed subgraphs | what data crosses which trust boundary (input to `aidlc-threat-model`) |
| `state` | `stateDiagram-v2` | anything with a lifecycle: a rollout, a confirmation dialog, a stream connection |
| `er` | `erDiagram` | the shape of a stored record, a local state file or a shared response type |

## Workflow

1. **Ground it.** Read what the diagram is about before drawing it:
   - today's system: `aidlc/knowledge/engineering/architecture.md` and the generated pages of the
     knowledge hub (routes, modules, views, runtime)
   - the code the diagram passes through: the routes file, the modules and views it reaches, the shared types
   - this feature: `construction/design-note.md` (the chosen options), `construction/<unit>/openapi.yaml`
   If the subject is unclear ("the flow"), ask which request, which user action, which decision.
2. **Draw only what is asked**, at one level of detail. A sequence diagram shows one scenario and its
   error branches (`alt`), not every route. Name participants as the code names them
   (the route file, the guard function, the client class), with the file in the first mention.
3. **Mark the new.** Anything this feature adds gets `(new)` in its label and a `%% D-n` or `%% US-nnn`
   comment on the line before it, so a reviewer sees what changes and why. Changed elements get `(changed)`.
4. **Show the safety contract where it applies.** A write passes through its guard and the typed
   confirmation step the project requires; a read uses the narrowest access; the project's safety switches
   (read-only mode, production targets) appear as the `alt` branches they are. A diagram of a write that skips the guard is a design bug: raise it.
5. **Write** to `aidlc/specs/NNN-slug/construction/diagrams.md`, one `## <kind>: <subject>` section
   per diagram, each with a one-line caption saying what it shows and what it leaves out. System-wide
   diagrams (no feature) go to the knowledge hub page that owns the topic, through `aidlc-knowledge-hub`.
6. **Check it.**
   ```bash
   python3 .claude/skills/aidlc-diagrams/scripts/diagram_check.py aidlc/specs/NNN-slug/construction/diagrams.md
   ```
   FAIL: a block with no known Mermaid diagram type; a `src/...` path that does not exist; an `/api/...`
   route that is not in the routes file (`[diagrams] routes_file` in `aidlc/config.toml` or `--routes`; without
   one the route check is skipped with a note) and not marked `(new)`; a `D-n`, `US-nnn`, `FR-nnn`
   or `NFR-nnn` that the feature does not have. WARN: a `(new)` element with no `%%` trace comment;
   a diagram with more than 25 nodes (split it).
7. **Present** each diagram rendered (in an artifact page or the editor preview when available), with
   its caption, and the elements marked new. Diagrams are part of the spec at G2; after that, a
   changed diagram follows the change it illustrates.

## Quality bar

- One idea per diagram. If the caption needs "and", draw two.
- Every arrow says what moves (`GET /api/pods`, `SSE: node pool size`), not just that something moves.
- No colour that carries meaning on its own: say it in the label too.
- Never put a Secret value, token or real project ID into a diagram; use placeholders like `<project>`.
