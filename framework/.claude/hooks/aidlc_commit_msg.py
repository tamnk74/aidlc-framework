#!/usr/bin/env python3
"""AI-DLC commit check: a git commit-msg hook that says so when product code is about to be committed in no lane (R1, R12).

git runs it for every commit in this repository and its worktrees, whatever folder or tool the session was started
from. That is where it differs from the guard and CLAUDE.md, which Claude Code loads only for a session started here.

It reads the staged files and the message, and asks what lane_check.py asks of commits already made: is there product
code, and does a `Task: NNN/T-nnn` or `Fixes: DEF-nnnn` line name approved, open work? Without one it prints why. The
commit goes on, or is refused with `[develop] lane = "fail"` or strict mode in aidlc/config.toml. Merge commits are left alone.
One case is let through: a `Built-ahead:` line, on a work branch, when the only thing missing is a G2 nobody has decided.

`install.py install|upgrade --commit-hook` puts it in .git/hooks/commit-msg. Hooks are not cloned: each clone needs it
once, and CI's doctor step stays the check that nobody can skip (`git commit --no-verify` skips this one).
A setup it cannot read never blocks a commit. It judges what is staged against HEAD, so `git commit --amend` with a new
message and no new code passes here; lane_check.py reads the commit itself.
"""
import os, subprocess, sys

REFUSED = 3     # the hook in .git refuses on this code only, so a python3 that is missing or broken blocks nobody


def main(path):
    here = os.path.dirname(os.path.abspath(__file__))
    top = os.path.dirname(os.path.dirname(here))        # the project, which may be a folder inside the repository
    merging = subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], capture_output=True).returncode == 0
    if merging:
        return 0
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.join(os.path.dirname(here), "skills", "aidlc-workflow-status", "scripts"))
    import aidlc_config, aidlc_develop as D
    with open(path, encoding="utf-8", errors="replace") as f:
        message = "\n".join(ln for ln in f.read().split("\n# ------------------------ >8")[0].splitlines() if not ln.startswith("#"))
    os.chdir(top)                                       # the shared readers look for the configuration from here
    cfg = aidlc_config.load(top)
    why, tier = D.lane_of_staged(top, cfg, message)
    if not why:
        return 0
    if D.built_ahead(top, cfg, message):
        print("AI-DLC: built ahead of G2: committed on this work branch. It stays in no lane, and cannot be merged in strict mode,\n"
              "  until a named person approves G2.", file=sys.stderr)
        return 0
    refuse = D.lane_blocks(cfg)
    print(f"AI-DLC: this commit has product code (Tier {tier}) in no lane: {why}.\n"
          "  Name approved, open work in the message (`Task: NNN/T-nnn` or `Fixes: DEF-nnnn`). There is none yet? Name the lane first:\n"
          "  /aidlc-fast for a small change, /aidlc-new for a feature, /aidlc-fix for a bug.\n"
          + (f"  Refused: {refuse}." if refuse else "  Committed all the same: [develop] lane = \"warn\"."), file=sys.stderr)
    return REFUSED if refuse else 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[1])
    except (Exception, SystemExit) as e:  # a hook that breaks must not stop people from committing
        print(f"AI-DLC: the lane of this commit was not checked ({type(e).__name__}: {str(e)[:200]})", file=sys.stderr)
        code = 0
    sys.exit(code)
