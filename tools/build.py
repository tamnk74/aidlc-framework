#!/usr/bin/env python3
"""Build framework/ and profiles/ from a project that has the AI-DLC framework installed in .claude/.

Usage: tools/build.py [--source ~/workspace/kestrel] [--check]

The framework is authored in a real project (Kestrel), so it is exercised by real work. This script is the only
way files enter the package, so the package is always something that project ran:

  framework/   every installed file: .claude/skills/{aidlc,design-hub}-*, .claude/agents/aidlc-*,
               .claude/commands/aidlc-*, docs/aidlc/{COMMANDS,README}.md
  profiles/kestrel/  what only makes sense for Kestrel: the kestrel-verify skill (Kestrel's Definition of Done)

Project data is never copied: Kestrel's learned rules and their eval fixtures, risk tiers, backlog, specs, config.
The empty learned-rules library comes from templates/. With --check, nothing is written and the exit code says
whether framework/ and profiles/ already match the source (what CI runs).
"""
import argparse, filecmp, hashlib, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
CORE = ("aidlc-", "design-hub-", "kestrel-route-contract")  # the core docs cite its checker; /aidlc-adopt retargets it
PROFILE_SKILLS = ("kestrel-",)  # what is left: kestrel-verify
PROFILE_FILES = set()  # kb_kestrel.py stays in core: it runs only for `[knowledge] profile = "kestrel"`, and its tests ship
PROJECT_FILES = {"aidlc-code-review/references/learned-rules.md"}  # scaffolded from templates/, never shipped as-is
SKIP_DIRS = {"__pycache__", ".pytest_cache", "node_modules"}


def keep(rel):
    parts = rel.split("/")
    if any(p in SKIP_DIRS for p in parts) or rel.endswith((".pyc", ".DS_Store")):
        return False
    return not (len(parts) >= 3 and parts[1] == "evals" and parts[2].startswith("LR-"))  # Kestrel's rule fixtures


def collect(src):
    """{'core': {dest: abs}, 'kestrel': {dest: abs}} with dest relative to the project root."""
    out = {"core": {}, "kestrel": {}}
    skills = os.path.join(src, ".claude", "skills")
    for name in sorted(os.listdir(skills)):
        base = os.path.join(skills, name)
        if not os.path.isdir(base):
            continue
        bucket = "core" if name.startswith(CORE) else "kestrel" if name.startswith(PROFILE_SKILLS) else None
        for d, dirs, files in os.walk(base):
            for f in files:
                p = os.path.join(d, f)
                inner = os.path.relpath(p, skills)
                dest = ".claude/skills/" + inner.replace(os.sep, "/")
                if not keep(inner.replace(os.sep, "/")) or inner.replace(os.sep, "/") in PROJECT_FILES:
                    continue
                b = "kestrel" if inner.replace(os.sep, "/") in PROFILE_FILES else bucket
                if b:
                    out[b][dest] = p
    for kind in ("agents", "commands"):
        d = os.path.join(src, ".claude", kind)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.startswith("aidlc-") and f.endswith(".md"):
                out["core"][f".claude/{kind}/{f}"] = os.path.join(d, f)
    for f in ("COMMANDS.md", "README.md"):
        p = os.path.join(src, "docs", "aidlc", f)
        if os.path.isfile(p):
            out["core"][f"docs/aidlc/{f}"] = p
    return out


def tree(root):
    return {os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/"): os.path.join(d, f)
            for d, _, fs in os.walk(root) for f in fs} if os.path.isdir(root) else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=os.environ.get("AIDLC_SOURCE", "~/workspace/kestrel"),
                    help="the Kestrel checkout to copy from (default: $AIDLC_SOURCE or ~/workspace/kestrel)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    src = os.path.abspath(os.path.expanduser(a.source))
    if not os.path.isdir(os.path.join(src, ".claude", "skills", "aidlc-workflow-status")):
        sys.exit(f"{src} has no AI-DLC framework in .claude/skills")
    found = collect(src)
    targets = {"framework": found["core"], "profiles/kestrel": found["kestrel"]}
    problems = []
    for outdir, files in targets.items():
        dest_root = os.path.join(PKG, outdir)
        have = tree(dest_root)
        want = {k: v for k, v in files.items()}
        for k in sorted(set(have) | set(want)):
            if k not in want:
                problems.append(f"stale: {outdir}/{k}")
            elif k not in have or not filecmp.cmp(want[k], have[k], shallow=False):
                problems.append(f"{'new' if k not in have else 'changed'}: {outdir}/{k}")
        if not a.check:
            shutil.rmtree(dest_root, ignore_errors=True)
            for k, p in want.items():
                os.makedirs(os.path.dirname(os.path.join(dest_root, k)), exist_ok=True)
                shutil.copy2(p, os.path.join(dest_root, k))
    rev = subprocess.run(["git", "-C", src, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", src, "status", "--porcelain", "--", ".claude", "docs/aidlc"],
                           capture_output=True, text=True).stdout.strip()
    meta = {"source_commit": rev, "source_dirty": bool(dirty), "files": {k: len(v) for k, v in targets.items()}}
    if a.check:
        print("\n".join(problems) or "framework/ and profiles/ match the source")
        sys.exit(1 if problems else 0)
    with open(os.path.join(PKG, "SOURCE.json"), "w") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    print(f"built from {src} @ {rev}{' (with uncommitted changes)' if dirty else ''}: {len(found['core'])} framework files, {len(found['kestrel'])} in profiles/kestrel "
          f"({len(problems)} changed)")


if __name__ == "__main__":
    main()
