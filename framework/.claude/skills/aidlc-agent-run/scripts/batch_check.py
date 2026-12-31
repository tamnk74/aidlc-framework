#!/usr/bin/env python3
"""Check that a change is a small, traceable batch: under the size cap, off main, every commit naming its task and model.

Usage: batch_check.py [--root NNN --ticket T-003] [--base main] [--cap 400] [--total-cap 800] [--repo .]

Counts added + removed lines since the merge base with --base (default: [project] default_branch), plus
uncommitted and untracked files. With --ticket on a branch that holds several tickets, or once the ticket is merged, it counts the
commits that name the ticket and no others. Records and generated files do not count (aidlc/, lockfiles, snapshots).
Caps come from [develop] max_code_lines / max_diff_lines in aidlc/config.toml; a fast-lane page has its own, fast_max_code_lines.

FAIL: on the default branch; non-test code over the cap; everything over the total cap; a commit
      without a `Task: NNN/T-nnn` trailer (or `Fixes: DEF-nnnn` in the bug-fix lane), unless it changes records alone;
      a commit whose code is filed under a task that does not exist or was already done at the base;
      with --ticket, nothing found that belongs to it.
WARN: with --ticket, commits on the branch that belong to other tickets (each needs its own review); the branch is behind the base (branched from an older commit, or not rebased); a commit that states no model (`Co-Authored-By: Claude <model>` or `Model:` trailer: say "none"
      when a person wrote it); uncommitted changes; the plan says unattended but this is not a worktree.
Exit 1 on any FAIL. Evidence for Gate G3.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

TASK = re.compile(r"(?im)^(Task|Tasks):\s*(\d{3}/)?T-\d+|^Fixes:\s*DEF-\d+")
MODEL = re.compile(r"(?im)^Co-Authored-By:\s*Claude\b.*|^Model:\s*\S+")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=None, help="feature folder, number (003) or name")
    ap.add_argument("--ticket", default=None, help="T-nnn")
    ap.add_argument("--base", default=None)
    ap.add_argument("--cap", type=int, default=None, help="max changed lines of non-test code")
    ap.add_argument("--total-cap", type=int, default=None, help="max changed lines in all")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    st = D.settings(cfg)
    repo = a.repo or cfg.get("_repo_root", ".")
    base = a.base or cfg.get("project", {}).get("default_branch", "main")
    lane = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
    fast = bool(lane) and D.is_fast(lane)
    cap, total_cap = a.cap or st["fast_max_code_lines" if fast else "max_code_lines"], a.total_cap or st["max_diff_lines"]
    if not D.is_git(repo):
        sys.exit(f"{repo} is not a git repository")
    fails, warns = [], []
    br = D.branch(repo)
    own = D.ticket_change(repo, base, lane, a.ticket, cfg) if lane and a.ticket else None
    merged = bool(own) and own["merged"]
    if (br == base or br == cfg.get("project", {}).get("default_branch", "main")) and not merged:
        fails.append(f"on {br}: work on a branch of its own (feat/NNN-slug, fix/slug) or a worktree")
    behind = D.git(repo, "rev-list", "--count", f"HEAD..{base}").strip()
    if behind.isdigit() and int(behind) > 0 and not merged:
        warns.append(f"{br} is {behind} commit(s) behind {base}: it was branched from, or has not been rebased onto,"
                     f" the current {base}; rebase before review and re-run the checks")
    ch = own["files"] if own else D.changed(repo, base)
    code = {p: v for p, v in ch.items() if D.is_code(p)}
    src = {p: v for p, v in code.items() if not D.is_test(p)}
    n_src, n_all = sum(x + y for x, y in src.values()), sum(x + y for x, y in code.values())
    if n_src > cap:
        big = sorted(src.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:3]
        fails.append(f"{n_src} changed lines of non-test code, over the cap of {cap}; biggest: "
                     + ", ".join(f"{p} ({x + y})" for p, (x, y) in big) + (". It belongs in the feature lane." if fast else ". Slice the ticket thinner."))
    if n_all > total_cap:
        fails.append(f"{n_all} changed lines in all, over the total cap of {total_cap}")
    cs = own["commits"] if merged else D.commits(repo, base)
    if own and not own["how"]:
        fails.append(D.nothing_to_review(lane, a.ticket, base))
    for r in [] if merged else D.lanes(repo, base, cfg):
        if re.search("already done|is not a task|there is no feature", r["why"]):
            fails.append(f"commit {r['sha']} '{r['subject'][:50]}' is filed under the wrong task: {r['why']} (R12)")
    if own and own["others"] and own["how"]:
        n = sum(own["others"].values())
        warns.append(f"{n} commit(s) of this branch belong to other work ({', '.join(list(own['others'])[:6])}{', ...' if len(own['others']) > 6 else ''}) and were "
                     f"not counted: each needs a review of its own. When this branch is built on another that is not merged yet, pass --base <its branch>")
    for c in cs:
        files = D.git(repo, "show", "--format=", "--name-only", "--no-renames", c["sha"]).splitlines()
        if not any(D.is_code(p) for p in files if p):
            continue                                  # records alone: there is no task for it to name
        msg = c["subject"] + "\n" + c["body"]
        if not TASK.search(msg):
            fails.append(f"commit {c['sha']} '{c['subject'][:50]}' has no `Task: NNN/T-nnn` trailer (R12)")
        if not MODEL.search(msg) and (not own or not D.named(c) or c["sha"] in {x["sha"] for x in own["commits"]}):
            warns.append(f"commit {c['sha']} states no model (`Co-Authored-By: Claude <model>` or `Model: none`)")
    dirty = D.git(repo, "status", "--porcelain").strip()
    if dirty and not merged:
        warns.append(f"{len(dirty.splitlines())} uncommitted or untracked path(s) counted in the size")
    if a.root and a.ticket:
        plan = S.read(D.plan_path(lane, a.ticket)) if lane else ""
        if re.search(r"(?i)Agent:.*unattended", plan) and not D.in_worktree(repo) and not merged:
            warns.append("the plan says unattended, but this checkout is not a git worktree")
    where = "worktree" if D.in_worktree(repo) else "checkout"
    print(f"{br} ({where}) vs {base}: {len(code)} file(s), {n_src} lines of code (cap {cap}), {n_all} in all (cap {total_cap}), "
          f"{len(cs)} commit(s)" + (f"; counted for {a.ticket}: {own['how']}" if own and own["how"] else ""))
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
