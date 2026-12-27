#!/usr/bin/env python3
"""Measure delivery from git and the AI-DLC records: deployment frequency, change failure rate, mutation score, cycle time.

Usage: delivery_metrics.py [--weeks 12] [--branch main] [--fail-window 14] [--format md|json]

Default reading: a deploy is a commit that reaches the default branch with a code change (subject
feat/fix/perf/refactor, Conventional Commits) plus each v* tag. A project that deploys differently says
so in its deployment plan and reads the numbers with that in mind.
- Deployment frequency: deploys per week in the window, and the weekly series (flat frequency with rising
  output means a queue).
- Change failure rate: deploys followed within --fail-window days by a revert of them or by a fix that
  names a defect (`Fixes: DEF-nnnn`) = strict; plus a `fix:` within the window that changes the same code
  files = loose. Both are shown, labelled; the loose one over-counts (a fix may serve another feature).
- Mutation score: the latest recorded score per critical module, from construction/evidence/*-mutation.json
  and operations/release/mutation.json in every feature.
- Cycle time, ticket to production: from the first commit that adds construction/tickets/T-nnn.md to the
  first commit on the default branch whose `Task:` trailer names it. Median and 90th percentile, in days.
Curate adds:
- Bug escape rate: defects found after release (`Escaped: yes`, or found on the default branch or in production) per 10 deploys, and
  their share of all defects in the window (defects carry a date).
- Defect fix time: from a defect's date to the first commit on the default branch with `Fixes: DEF-nnnn`.
  The slow tail of cycle time; compare its median with the ticket median.
- Agent share: the share of deploys and of failed (loose) deploys whose commit says `Co-Authored-By: Claude`.
  A failed share well above the overall share points at what review misses in agent-written code.
Read-only. Never fails on missing data: it says what it could not measure.
"""
import argparse, datetime, glob, json, os, re, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L, aidlc_curate as C  # shared readers

DEPLOY = re.compile(r"^(feat|fix|perf|refactor)(\(.+\))?!?:")


def day(s):
    return datetime.date.fromisoformat(s[:10])


def pct(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weeks", type=int, default=12)
    ap.add_argument("--branch", default=None)
    ap.add_argument("--fail-window", type=int, default=14)
    ap.add_argument("--format", default="md", choices=["md", "json"])
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    br = a.branch or cfg.get("project", {}).get("default_branch", "main")
    if not D.is_git(repo):
        sys.exit(f"{repo} is not a git repository")
    if not D.base_ref(repo, br):
        sys.exit(f"cannot measure '{br}': no branch named {br} or origin/{br} here. Fetch it, or pass --branch")
    since = datetime.date.today() - datetime.timedelta(weeks=a.weeks)
    raw = D.git(repo, "log", "--first-parent", "--format=%H%x1f%aI%x1f%s%x1f%b%x1e", D.base_ref(repo, br))
    commits = []
    for rec in raw.split("\x1e"):
        f = rec.strip("\n").split("\x1f")
        if len(f) == 4:
            commits.append({"sha": f[0], "date": day(f[1]), "subject": f[2], "body": f[3]})
    commits.reverse()
    deploys = [c for c in commits if DEPLOY.match(c["subject"]) and c["date"] >= since]
    tags = [t for t in D.git(repo, "tag", "--list", "v*", "--format=%(refname:short)%09%(creatordate:short)").splitlines() if t]
    tags_in = [t for t in tags if t.split("\t")[-1] >= since.isoformat()]
    weeks = {}
    for c in deploys:
        wk = c["date"] - datetime.timedelta(days=c["date"].weekday())
        weeks[wk.isoformat()] = weeks.get(wk.isoformat(), 0) + 1
    # change failure
    strict, loose = set(), set()
    touched = {}

    def files(sha):
        if sha not in touched:
            touched[sha] = {f for f in D.git(repo, "show", "--name-only", "--format=", sha).split()
                            if D.is_code(f) and not f.endswith(".md") and not D.is_test(f)}
        return touched[sha]

    for i, c in enumerate(deploys):
        later = [x for x in commits if c["date"] <= x["date"] <= c["date"] + datetime.timedelta(days=a.fail_window) and x["sha"] != c["sha"]
                 and commits.index(x) > commits.index(c)]
        for x in later:
            if x["subject"].lower().startswith("revert") and (c["sha"][:7] in x["body"] or c["subject"] in x["subject"]):
                strict.add(c["sha"])
            if x["subject"].startswith("fix") and c["subject"].startswith("feat") and files(c["sha"]) & files(x["sha"]):
                loose.add(c["sha"])
                if re.search(r"(?im)^Fixes:\s*DEF-\d+", x["body"]):
                    strict.add(c["sha"])
    loose |= strict
    # mutation
    root = aidlc_config.specs_root(cfg)
    scores = {}
    for path in glob.glob(os.path.join(root, "*", "construction", "evidence", "*-mutation.json")) + \
            glob.glob(os.path.join(root, "*", "operations", "release", "mutation.json")):
        ev = L.read_json(path) or {}
        for f, r in ev.get("files", {}).items():
            if f not in scores or ev.get("at", "") > scores[f][1]:
                scores[f] = (r.get("score"), ev.get("at", ""), len(r.get("survived", [])))
    # cycle time
    on_main = {}
    for c in commits:
        for line in re.findall(r"(?im)^Tasks?:\s*(.+)$", c["body"]):
            for m in re.finditer(r"(\d{3})/(T-\d+)", line):
                on_main.setdefault(f"{m.group(1)}/{m.group(2)}", c["date"])
    cycle = []
    pages = [(p, f"{os.path.basename(os.path.dirname(p))[:3]}/{D.FAST_TASK}") for p in glob.glob(os.path.join(root, "*", "change.md"))]
    tickets = [(p, f"{os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))[:3]}/{os.path.basename(p)[:-3]}")
               for p in glob.glob(os.path.join(root, "*", "construction", "tickets", "T-*.md"))]
    for path, key in tickets + pages:               # a fast-lane page is a ticket too
        added = D.git(repo, "log", "--diff-filter=A", "--format=%aI", "--", os.path.relpath(path, repo)).split()
        if added and key in on_main:
            cycle.append((on_main[key] - day(added[-1])).days)
    # curate: escapes, defect fix time, agent share
    defects = [d for d in C.all_defects(cfg) if d["date"] and day(d["date"]) >= since]
    escaped = [d for d in defects if d["escaped"]]
    fixed_on = {}
    for c in commits:
        for m in re.finditer(r"(?im)^Fixes:\s*(DEF-\d+)", c["body"]):
            fixed_on.setdefault(m.group(1), c["date"])
    fix_days = [(fixed_on[d["id"]] - day(d["date"])).days for d in defects if d["id"] in fixed_on]
    agent = lambda c: bool(re.search(r"(?im)^Co-Authored-By:\s*Claude", c["body"]))
    failed = [c for c in deploys if c["sha"] in loose]
    out = {
        "window": {"weeks": a.weeks, "since": since.isoformat(), "branch": br},
        "deployment_frequency": {"deploys": len(deploys), "per_week": round(len(deploys) / a.weeks, 2), "tags": len(tags_in), "by_week": weeks},
        "change_failure_rate": {"strict": round(100 * len(strict) / len(deploys), 1) if deploys else None,
                                "loose": round(100 * len(loose) / len(deploys), 1) if deploys else None,
                                "window_days": a.fail_window},
        "mutation": {f: {"score": s, "at": at, "survivors": n} for f, (s, at, n) in sorted(scores.items())},
        "cycle_time_days": {"tickets": len(cycle), "median": statistics.median(cycle) if cycle else None, "p90": pct(cycle, 90)},
        "bug_escape": {"defects": len(defects), "escaped": len(escaped),
                       "per_10_deploys": round(10 * len(escaped) / len(deploys), 2) if deploys else None,
                       "share": round(100 * len(escaped) / len(defects), 1) if defects else None},
        "defect_fix_days": {"fixed": len(fix_days), "median": statistics.median(fix_days) if fix_days else None, "p90": pct(fix_days, 90)},
        "agent_share": {"deploys": round(100 * sum(map(agent, deploys)) / len(deploys), 1) if deploys else None,
                        "failed": round(100 * sum(map(agent, failed)) / len(failed), 1) if failed else None},
    }
    if a.format == "json":
        print(json.dumps(out, indent=2))
        return
    df, cf, ct = out["deployment_frequency"], out["change_failure_rate"], out["cycle_time_days"]
    print(f"# Delivery metrics: last {a.weeks} weeks on {br} (since {since})\n")
    print("| Metric | Value | How it is counted |\n|---|---|---|")
    print(f"| Deployment frequency | {df['per_week']} per week ({df['deploys']} deploys, {df['tags']} v* tags) | feat/fix/perf/refactor commits reaching {br} |")
    none = "no deploy in the window"
    print(f"| Change failure rate | {none if cf['strict'] is None else str(cf['strict']) + '% strict, ' + str(cf['loose']) + '% loose'} |"
          f" strict: reverted, or a `Fixes: DEF` within {a.fail_window} days; loose: a fix touching the same code files |")
    ms = out["mutation"]
    mtext = ", ".join(f"{os.path.basename(f)} {v['score']}%" for f, v in ms.items()) or "not measured yet"
    print(f"| Mutation score | {mtext} | latest recorded per critical module |")
    print(f"| Cycle time, ticket to production | {('median ' + str(ct['median']) + ' d, p90 ' + str(ct['p90']) + ' d') if ct['tickets'] else 'not measured yet'} |"
          f" ticket file added → first commit on {br} naming it ({ct['tickets']} tickets) |")
    be, fx, ag = out["bug_escape"], out["defect_fix_days"], out["agent_share"]
    print(f"| Bug escape rate | {('no defects recorded' if not be['defects'] else (str(be['per_10_deploys']) + ' per 10 deploys, ' if df['deploys'] else none + ', ') + str(be['share']) + '% of defects')} |"
          f" defects with `Escaped: yes` or found on {br} or in production ({be['escaped']} of {be['defects']}) |")
    print(f"| Defect fix time | {('median ' + str(fx['median']) + ' d, p90 ' + str(fx['p90']) + ' d') if fx['fixed'] else 'not measured yet'} |"
          f" defect date → first `Fixes: DEF` on {br} ({fx['fixed']} fixed) |")
    print(f"| Agent share | {none if ag['deploys'] is None else str(ag['deploys']) + '% of deploys' + ('' if ag['failed'] is None else ', ' + str(ag['failed']) + '% of failed deploys')} |"
          f" commits with `Co-Authored-By: Claude` |")
    if weeks:
        print("\nDeploys per week: " + ", ".join(f"{k} {v}" for k, v in sorted(weeks.items())))
    missing = [n for n, v in (("mutation", ms), ("cycle time", ct["tickets"])) if not v]
    if missing:
        print(f"\nNot measured yet: {', '.join(missing)} (no tickets or mutation evidence recorded on {br}).")


if __name__ == "__main__":
    main()
