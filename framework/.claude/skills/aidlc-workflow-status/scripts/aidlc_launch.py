#!/usr/bin/env python3
"""Shared readers for the Phase 4 (Launch) checkers: the release range, its tickets, and release evidence.

Not a command. Imported by release_manifest.py, assurance_run.py, assurance_check.py, migration_check.py,
rollback_rehearse.py, smoke.py and delivery_metrics.py. Standard library only.

The framework's reading of a release: the release candidate (RC) is a git ref, normally the feature branch with
every ticket merged into it; the base is the last `v*` tag, else the default branch. The release is the
merge or deploy the owner asks for (G5), then optionally a `v*` tag. Evidence for
one release lives in `<feature>/operations/release/`, keyed by the RC's commit so a stale result shows.
"""
import json, os, re

import aidlc_develop as D

TRAILER = re.compile(r"(?im)^Tasks?:\s*(.+)$")
FIXES = re.compile(r"(?im)^Fixes:\s*(DEF-\d+)")


def release_dir(feature, *parts):
    return os.path.join(feature, "operations", "release", *parts)


def last_tag(repo):
    tags = [t for t in D.git(repo, "tag", "--list", "v*", "--sort=-v:refname").split() if t]
    return tags[0] if tags else None


def default_base(repo, cfg):
    return last_tag(repo) or (cfg or {}).get("project", {}).get("default_branch", "main")


def sha(repo, ref):
    return D.git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()


def range_commits(repo, base, rc):
    """[{sha, author, date, subject, body, tasks: [T-nnn], feature: 'NNN' or '', refs: [('NNN' or '', T-nnn)], defects: [DEF-n]}] in base..rc, oldest first."""
    raw = D.git(repo, "log", "--reverse", "--format=%H%x1f%an%x1f%aI%x1f%s%x1f%b%x1e", f"{base}..{rc}")
    out = []
    for rec in raw.split("\x1e"):
        f = rec.strip("\n").split("\x1f")
        if len(f) != 5:
            continue
        msg = f[3] + "\n" + f[4]
        tasks, feats, refs = [], [], []
        for line in TRAILER.findall(msg):
            for m in re.finditer(r"(?:(\d{3})/)?(T-\d+)", line):
                tasks.append(m.group(2))
                refs.append((m.group(1) or "", m.group(2)))
                if m.group(1):
                    feats.append(m.group(1))
        out.append({"sha": f[0][:9], "full": f[0], "author": f[1], "date": f[2][:10], "subject": f[3], "body": f[4],
                    "tasks": tasks, "features": feats, "refs": refs, "defects": FIXES.findall(msg)})
    return out


def own_tasks(commit, feature):
    """The tasks of this feature that a commit names. Task numbers start again in each feature: 007/T-002 is not our T-002."""
    num = os.path.basename(os.path.normpath(feature))[:3]
    return [t for nnn, t in commit["refs"] if nnn in ("", num)]


def changed_files(repo, base, rc):
    return [p for p in D.git(repo, "diff", "--name-only", f"{base}...{rc}").splitlines() if p]


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None
