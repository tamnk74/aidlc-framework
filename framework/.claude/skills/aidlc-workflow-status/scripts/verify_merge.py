#!/usr/bin/env python3
"""Run the project's tests on the committed work branch and record that they passed, so the guard lets the agent merge it.

Usage: verify_merge.py            in the checkout of the work branch

For solo projects with `[guard] agent_merge = true` in aidlc/config.local.toml. It runs `[commands] baseline`, or `test`, as the
default branch's aidlc/config.toml has it, so a branch cannot loosen the command that judges it. Nothing is recorded unless the
command passes, everything is committed and the branch holds the whole default branch: then what was tested is what lands.
A record names one commit. A new commit needs a new run. It says the tests passed, not that a person reviewed the change.
"""
import argparse, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aidlc_config, aidlc_develop as D  # shared readers


def stop(why):
    print(f"FAIL: {why}\nResult: FAIL. Nothing recorded.")
    sys.exit(1)


def command_of(text):
    import tomllib
    try:
        commands = tomllib.loads(text).get("commands") or {}
    except ValueError:
        return ""
    return str(commands.get("baseline") or commands.get("test") or "")


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    cfg = aidlc_config.load()
    repo = cfg.get("_repo_root", ".")
    base = cfg.get("project", {}).get("default_branch", "main")
    if aidlc_config.strict(cfg):
        stop("strict or team mode is on: a person merges here")
    branch = D.branch(repo)
    if branch == base or not D.WORK_BRANCH.fullmatch(branch):
        stop(f"on {branch or 'no branch'}: run this on a work branch such as feat/x or fix/y")
    sha = D.git(repo, "rev-parse", "HEAD").strip()
    if D.git(repo, "status", "--porcelain").strip():
        stop("there is work that is not committed, and the tests would see it")
    if D.git(repo, "rev-list", "--count", f"HEAD..refs/heads/{base}").strip() != "0":
        stop(f"{branch} is behind {base}: merge {base} into it first, then run this again")
    command = command_of(D.git(repo, "show", f"{base}:./aidlc/config.toml"))
    if not command:
        stop(f"aidlc/config.toml on {base} names no [commands] baseline or test")
    print(f"running on {branch} at {sha[:9]}: {command}", flush=True)
    code = subprocess.run(["sh", "-c", command], cwd=repo, stdin=subprocess.DEVNULL).returncode
    if code != 0:
        stop(f"the command exited {code}")
    if D.git(repo, "rev-parse", "HEAD").strip() != sha or D.git(repo, "status", "--porcelain").strip():
        stop("the run changed the checkout: commit or ignore what it wrote, and run this again")
    common = os.path.realpath(os.path.join(repo, D.git(repo, "rev-parse", "--git-common-dir").strip()))
    folder = os.path.join(common, "aidlc", "verified")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, sha), "w", encoding="utf-8") as f:
        json.dump({"branch": branch, "command": command}, f)
    print(f"Result: PASS: recorded. Merge with `git checkout {base} && git merge --no-ff {branch}`.")


if __name__ == "__main__":
    main()
