#!/usr/bin/env python3
"""Check the release's data migrations: each one labelled, ordered expand -> contract, and safe to undo or decided by a person.

Usage: migration_check.py --root NNN [--base v1.2.0|main] [--rc HEAD]

A migration is any change to what the project's stored data holds (a schema, a local state file, a
volume) or to a flag or option name users rely on. The state-file code that is watched for undeclared
changes is named by the regex `[develop] state_file_pattern` in aidlc/config.toml (for example
`MYAPP_\\w+_FILE`); without it that one check is skipped and says so. Plans declare them under `## Migrations`; the
release lists them in operations/release/migrations.md:

| ID | Ticket | What | Step | Reversible | Down | Backup | Rehearsal | Decided by |
| MIG-1 | T-004 | pins file: add `group` | expand | yes | old readers ignore `group` | - | - | - |

FAIL: a plan of a ticket in the release declares a migration and migrations.md has no row for that ticket;
      a Step other than expand, backfill, switch or contract; Reversible other than yes or no; a reversible
      row with no Down; an irreversible row without Backup, Rehearsal and `Decided by: <name> on <date>`
      from a person; a contract step in the same release as the expand of the same thing (contract ships
      later, once nothing reads the old shape); a changed reader or writer of a state file (`state_file_pattern`) in the range with
      no migration row and no plan saying `None.`
WARN: a row whose ticket is not in the release.
Exit 1 on any FAIL. Evidence for Gate G5.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers

STEPS = ("expand", "backfill", "switch", "contract")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    base = a.base or L.default_base(repo, cfg, a.rc)
    pat = (cfg.get("develop", {}) or {}).get("state_file_pattern", "")
    STATE = re.compile(pat) if pat else None
    fails, warns = [], []
    tids = []
    if D.is_git(repo):
        empty = L.empty_release(repo, base, a.rc) or ("" if L.sha(repo, base) else f"cannot compare with '{base}': no such commit here. Fetch it, or pass --base")
        fails += [empty] if empty else []
    for c in L.range_commits(repo, base, a.rc) if D.is_git(repo) else []:
        tids += [t for t in dict.fromkeys(L.own_tasks(c, F)) if t not in tids]
    rows = S.table_rows(S.read(L.release_dir(F, "migrations.md")), r"^MIG-\d+$")
    by_ticket = {}
    for r in rows:
        by_ticket.setdefault(r.get("ticket", "").strip(), []).append(r)
    declared = {}
    for t in tids:
        plan = S.read(D.plan_path(F, t))
        body = re.sub(r"(?s)<!--.*?-->", "", D.h2(plan, "Migrations") or "").strip()
        declared[t] = body
        if body and not re.fullmatch(r"(?i)none\.?", body) and t not in by_ticket:
            fails.append(f"{t}: its plan declares a migration, but operations/release/migrations.md has no row for it")
    for r in rows:
        mid, t = r.get("id", ""), r.get("ticket", "").strip()
        step, rev = r.get("step", "").strip().lower(), r.get("reversible", "").strip().lower()
        if t and tids and t not in tids:
            warns.append(f"{mid}: {t} is not in this release")
        if step not in STEPS:
            fails.append(f"{mid}: step '{step}' is not expand, backfill, switch or contract")
        if rev not in ("yes", "no"):
            fails.append(f"{mid}: Reversible must be yes or no")
        elif rev == "yes" and r.get("down", "").strip() in ("", "-"):
            fails.append(f"{mid}: reversible, but no Down step says how")
        elif rev == "no":
            for col in ("backup", "rehearsal"):
                if r.get(col, "").strip() in ("", "-"):
                    fails.append(f"{mid}: irreversible, and no {col.title()}")
            who = re.match(r"\s*(.+?)\s+on\s+\d{4}-\d{2}-\d{2}", r.get("decided by", ""))
            if not who or D.is_ai(who.group(1)):
                fails.append(f"{mid}: irreversible: needs `Decided by: <name> on <date>` from a person (R4)")
    what = {}
    for r in rows:
        what.setdefault(r.get("what", "").split(":")[0].strip().lower(), set()).add(r.get("step", "").strip().lower())
    for thing, steps in what.items():
        if "expand" in steps and "contract" in steps:
            fails.append(f"'{thing}': expand and contract in the same release; contract ships in a later one, once nothing reads the old shape")
    if D.is_git(repo):
        for f in L.changed_files(repo, base, a.rc):
            if f.startswith("src/") and not D.is_test(f) and STATE and STATE.search(S.read(os.path.join(repo, f))):
                undeclared = [t for t in tids if not declared.get(t)]
                if not rows and (undeclared or not tids):
                    fails.append(f"{f} reads or writes a state file and changed; add a migration row, or write `None.` "
                                 "under Migrations in its ticket's plan")
    if not STATE:
        print("skipped: undeclared state-file change check, no [develop] state_file_pattern in aidlc/config.toml")
    print(f"{len(rows)} migration row(s) for {len(tids)} ticket(s) in the release")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
