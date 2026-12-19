---
name: aidlc-adopt
description: Any-phase skill for a project that has just installed the AI-DLC framework from the aidlc-framework package. The framework was written in a project called Kestrel and still carries its examples, ports, guards and file names. This skill scans for them and retargets the wording, the risk tiers, the commands and the Kestrel-shaped checkers to the host project, with the owner approving each change. Use right after installing the framework, when the skills mention things the project does not have (Kestrel, KESTREL_*_FILE, guardWrite, Kubernetes, ports 7420 and 7421), when the doctor or a checker complains about a missing routes file or USAGE block, or when the user says adapt, adopt, retarget, tailor or customize AI-DLC for this project.
---

# AI-DLC adopt: make the framework this project's own

The framework installs the same files everywhere, so a project that installs it reads its generic rules with Kestrel's examples in them. Retargeting is a small, reviewed edit, not a rewrite. The rules (R1-R12), the phases, the gates and the checkers stay as they are. What changes is what they point at.

## 1. Scan

```bash
python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py
```

It lists, per file, the lines that still describe Kestrel: `prose` files first, then `code`. Add terms of your own with `--terms`. Use the project's stack, not a guess: read `README.md`, the package or build file, the CI workflow and the existing instruction file first.

## 2. Project facts first

Ask the owner for what only they know, then write it down before editing anything:

- the **safety contract**: what the product must never do (the Forbidden and Mandated rules), which becomes the instruction file's Forbidden and Mandated sections and the Tier 3 rows;
- the **risk tiers** (`docs/aidlc/risk-tiers.md`): which paths a person must line-review (auth, secrets, money, migrations, deployment, CI);
- the **commands** in `aidlc/config.toml` `[commands]` (build, test, lint, coverage, e2e) and the **environments** (what "release" means here: a merge, a deploy, an app-store build);
- **who approves** each gate (`[people]`).

## 3. Retarget, in this order

1. **Prose, per file**, from the scan. For each hit decide:
   - *Reword* the example to the project's equivalent. "A write that escapes `guardWrite`" becomes the project's own guard, or the sentence is dropped if it has none.
   - *Delete* a "Kestrel reading" paragraph when the generic text above it already says enough.
   - *Keep* a line that is a general rule that happens to use Kestrel as its example, and say so in the adoption record.
   Change only the words. Never change a rule, a gate, a checker's pass/fail meaning or a script's behaviour here (R8).
2. **Code**, only where a checker reads Kestrel-shaped input (`log_scan.py`: Kestrel's JSON log lines; `doc_drift.py` and `aidlc_curate.py`: `src/server/main.ts` USAGE and `src/server/http/routes.ts`; `smoke.py`: Kestrel's token and Host guards). Each skips when its input is absent. Either point it at the project's equivalents through the file's constants, or leave it unused and delete the command that runs it. Do the second when in doubt.
3. **Knowledge hub**: the role guides under `aidlc/knowledge/roles/` are generic. Link them to the project's own pages as they appear (`aidlc-knowledge-hub`).

Work file by file and show the owner the diff of each; they approve. Editing an installed file is allowed: the package's installer (its `upgrade` command) keeps the edit and writes the new upstream version beside it as `<file>.new`, so nothing is lost.

## 4. Record and check

Write `docs/aidlc/adoption.md`: the date, the owner, and one line per adapted file (its path in backticks) with what changed. The scan reads it to mark files `adapted`. Then:

```bash
python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_doctor.py   # names and paths still resolve
python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py               # what is left
```

The doctor fails when you remove a skill or script that another file still names: remove the reference too.

## Rules

- Never remove a rule, a gate or a check to make adoption easier; the owner can tighten or relax numbers in `aidlc/config.toml`, never by editing a checker (R8).
- Never invent the project's safety contract or tiers: ask.
- The owner's approval of an adapted file is theirs to give (R4); do not write it in `adoption.md` for them.
