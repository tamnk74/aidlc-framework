#!/usr/bin/env python3
"""Is every commit with product code inside a lane? (rules R1 and R12, framework section 9)

Usage: lane_check.py [--base main] [--head HEAD] [--repo .]
       lane_check.py --merged [--repo .]      # what is already on the default branch, since the framework came in

A commit is in a lane when its trailer names work that was approved and still open when the change began:
  Task: NNN/T-nnn     a task of a feature (or of a fast-lane page) with an approved G2, not already done at the base
  Fixes: DEF-nnnn     a logged defect, not already closed then (NNN/DEF-nnnn when two features use the number)
  a plain `git revert` that takes back exactly what one commit changed

Product code is any changed file at Tier 2 or above in docs/aidlc/risk-tiers.md that is not a test, a record or an
npm or pnpm lockfile, so documents, tests and the framework itself need no lane. Merge commits are skipped.
Commits already in <base> or origin/<base> are left out. On the base branch itself it checks what origin does not have yet.

batch_check.py asks the same of one ticket at G3. This asks it of a whole branch, with no ticket named, because work that
never had a ticket never reaches G3. aidlc_doctor.py and aidlc_status.py report it too: as a warning, or as an error with
`[develop] lane = "fail"` or strict mode (`[gates] strict = true`) in aidlc/config.toml.
Exit 1 when a commit is in no lane, or when it cannot be checked (no base, a shallow clone). It reads the trailers, not the truth of them: a person still reviews at G3.
"""
import argparse, sys

import aidlc_config, aidlc_develop as D


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=None, help="default: [project] default_branch")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--merged", action="store_true", help="the default branch's own history, from `[develop] lane_since` or the commit that brought the framework")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    if not D.is_git(repo):
        sys.exit(f"{repo} is not a git repository")
    wanted = a.base or cfg.get("project", {}).get("default_branch", "main")
    if a.merged:
        a.head, start = wanted, D.adopted(repo, cfg)
        refs, problem = [start[:9]], "" if start and D.sha_of(repo, wanted) else "no commit brought aidlc/config.toml: set [develop] lane_since"
    else:
        refs, problem = D.lane_range(repo, wanted, a.head)
    if problem:
        sys.exit(f"not checked: {problem}. Fetch it, or pass --base")
    rows = D.lanes(repo, wanted, cfg, a.head, history=a.merged)
    out = [r for r in rows if r["why"]]
    print(f"{len(rows)} commit(s) with product code since {' and '.join(refs)}, {sum(r['lines'] for r in rows)} changed lines; "
          f"{len(out)} in no lane ({sum(r['lines'] for r in out)} lines, {sum(r['tier'] >= 3 for r in out)} touching Tier 3)")
    for r in out:
        print(f"FAIL: {r['sha']} '{r['subject'][:60]}' (Tier {r['tier']}): {r['why']}")
    late = [r for r in rows if r["late"]]
    if late:
        print(f"{len(late)} name a task that was already done: follow-ups, or new work under an old name. A person can tell which:")
        for r in late:
            print(f"LOOK: {r['sha']} '{r['subject'][:60]}' (Tier {r['tier']}, {r['lines']} lines): {r['late']}")
    if out:
        print("Next: a person says what to do with them. New work: name the lane and create the folder before the code (/aidlc-new, "
              "/aidlc-fast, /aidlc-fix). Work already written: scope and G3 are still theirs to give, on what was built.")
    print("Result:", "FAIL" if out else "PASS")
    sys.exit(1 if out else 0)


if __name__ == "__main__":
    main()
