---
name: aidlc-mutation-gate
description: Developer and QA skill, AI-DLC Phase 3 (Develop), evidence for Gate G3 on critical modules. Check that the tests of a critical module (Tier 3 modules such as the write guard, production detection or the permission check) actually fail when its logic is broken on purpose, by running small mutants against them in a temporary copy of the repo, and record the score and the surviving mutants. Use whenever the user asks for mutation testing, are these tests any good, would the tests catch it, test strength, mutation score, or a change touches a Tier 3 guard, even if they only say "do the tests really check this?".
---

# AI-DLC mutation gate

Coverage says a line ran during the tests. It does not say a test would fail if that line were wrong. For most code that difference is tolerable; for the code that keeps the product from writing where it must not it is not. The mutation gate breaks the guard logic on purpose, one small change at a time, and asks whether some test notices.

## When it applies

A change that touches a **critical module**: a non-test source file, in any language, at `[develop] critical_tier` (Tier 3) or above in `docs/aidlc/risk-tiers.md`. Which modules those are is the project's call, recorded in `docs/aidlc/risk-tiers.md`: typically the write and delete guards, production detection, authentication and the like. A change that touches none: the gate does not apply and passes. Tier 3 files that are not program source, and migrations and infrastructure, are listed as not mutated.

**Which tool.** The built-in one covers `.ts`/`.tsx` files under `src/` tested with Vitest. For any other stack, set `[develop] mutation_command` in `aidlc/config.toml` to a script that takes `{file}`, works on a copy, exits 0 and prints `score: <percent>` (it can wrap mutmut, PIT, cargo-mutants, Stryker and the like). A critical module that no tool covers **fails** the gate: tell the person, who sets up a tool or accepts it by name (R4).

## Workflow

1. **Run it** on the change (about one second per mutant):
   ```bash
   python3 .claude/skills/aidlc-mutation-gate/scripts/mutation_check.py --root NNN --ticket T-003 --base main
   ```
   or on a file: `--files src/orders/guard.ts`. When integration tests are what proves the module, add them with `--tests test/orders.int.test.ts`; a test file
   that no Vitest project includes fails the run, because the score would not count it. The built-in tool works in a temporary copy (`src/`, `test/`, `scripts/`, configs, `node_modules` linked, or copied when `--tests` is used), never the working tree, so the user's running instance never loads a mutant.
2. **Read the survivors.** Each is a line where the logic could be wrong and every test would still pass:
   - a missing test: write it (named with the criterion or `TM-nnn` it proves), run again;
   - an equivalent mutant (the change does not alter behaviour, such as `<` to `<=` on a value that is never equal): name it in the review record under Findings, with why.
3. **Pass**: score at or above `[develop] mutation_min` (70%) on every critical module. The result is kept in `construction/evidence/T-nnn-mutation.json` with each file's hash; Gate G3 reads it with `--verify` and fails it when the file changed after the run.

## Rules

- Never lower `mutation_min` or exclude a module to pass; raise the tests (R8). The floor, like the project's coverage floors, only goes up.
- Survivors that are not fixed are written down, not hidden: the reviewer sees them at G3.
- The built-in tool never edits `src/`; if a run is interrupted, the temporary copy is the only thing left behind.
