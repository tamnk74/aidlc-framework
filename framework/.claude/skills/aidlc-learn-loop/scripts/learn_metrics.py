#!/usr/bin/env python3
"""Measure whether the learn loop works: recurrence of each defect class before and after its rule, and the
classes that keep coming back with no rule.

Usage: learn_metrics.py [--format md|json] [--out aidlc/curate/learn-metrics.md]

Defects come from every feature's defects/ folder (their `Defect class:` line, written by
results_tool.py defect --class). For each learned rule, it counts that class's defects per 30 days before
and after the rule's Added date, and how many of them escaped (Escaped: yes, or found on the default branch or in production).
It also checks that every skill the loop created (a SKILL.md with a `Learned from:` line) has evals.
WARN: an active rule whose class recurred after it was added (the rule does not catch it: sharpen it or add a
      test); a class with 2 or more defects and no rule (a candidate); defects with no class (they cannot be
      measured); a learned skill without an evals/ folder.
Never FAILs: these are signals for the person to review at the Curate review, not a gate.
"""
import argparse, datetime, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_curate as C  # shared readers


def rate(n, days):
    return round(n * 30 / days, 2) if days > 0 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    today = datetime.date.today()
    defects = C.all_defects(cfg)
    rules = [r for r in C.learned_rules(repo) if r["status"] != "retired"]
    dated = [datetime.date.fromisoformat(d["date"]) for d in defects if d["date"]]
    first = min(dated, default=today)
    rows, warns = [], []
    for r in rules:
        try:
            added = datetime.date.fromisoformat(r["added"])
        except ValueError:
            warns.append(f"{r['id']}: Added '{r['added']}' is not a date")
            continue
        same = [d for d in defects if d["class"] == r["class"] and d["date"]]
        before = [d for d in same if datetime.date.fromisoformat(d["date"]) < added]
        after = [d for d in same if datetime.date.fromisoformat(d["date"]) >= added]
        rows.append({"rule": r["id"], "class": r["class"], "status": r["status"], "added": r["added"],
                     "before": len(before), "after": len(after),
                     "before_per_30d": rate(len(before), (added - first).days),
                     "after_per_30d": rate(len(after), (today - added).days),
                     "escaped_after": sum(1 for d in after if d["escaped"]),
                     "recurred": [d["id"] for d in after]})
        if after and r["status"] == "active":
            warns.append(f"{r['id']} ({r['class']}) is active and the class recurred after it: {', '.join(d['id'] for d in after)}")
    ruled = {r["class"] for r in rules}
    classes = {}
    for d in defects:
        classes.setdefault(d["class"] or "(none)", []).append(d)
    for k, ds in sorted(classes.items()):
        if k == "(none)":
            warns.append(f"{len(ds)} defect(s) without a `Defect class:` line: {', '.join(d['id'] for d in ds[:8])}")
        elif len(ds) >= 2 and k not in ruled:
            warns.append(f"class '{k}' has {len(ds)} defects and no learned rule (a candidate for /aidlc-learn)")
    skills = []
    for p in glob.glob(os.path.join(repo, ".claude", "skills", "*", "SKILL.md")):
        m = re.search(r"(?m)^Learned from:\s*(.+)$", open(p, encoding="utf-8").read())
        if m:
            has = os.path.isdir(os.path.join(os.path.dirname(p), "evals"))
            skills.append({"skill": os.path.basename(os.path.dirname(p)), "from": m.group(1).strip(), "evals": has})
            if not has:
                warns.append(f"skill {skills[-1]['skill']} was learned from {skills[-1]['from']} and has no evals/")
    esc = [d for d in defects if d["escaped"]]
    data = {"date": str(today), "defects": len(defects), "escaped": len(esc),
            "classes": {k: len(v) for k, v in classes.items()}, "rules": rows, "learned_skills": skills, "warnings": warns}
    if a.format == "json":
        text = json.dumps(data, indent=2)
    else:
        L = [f"# Learn loop metrics ({today})", "",
             f"Defects: {len(defects)}, escaped: {len(esc)}. Rules: {len(rules)} ({sum(r['status'] == 'active' for r in rules)} active).", "",
             "| Rule | Class | Status | Added | Before | After | Per 30 days before → after | Escaped after |",
             "|---|---|---|---|---|---|---|---|"]
        for r in rows:
            L.append(f"| {r['rule']} | {r['class']} | {r['status']} | {r['added']} | {r['before']} | {r['after']} | "
                     f"{r['before_per_30d'] if r['before_per_30d'] is not None else 'n/a'} → "
                     f"{r['after_per_30d'] if r['after_per_30d'] is not None else 'n/a'} | {r['escaped_after']} |")
        L += ["", "Defects by class: " + (", ".join(f"{k} {len(v)}" for k, v in sorted(classes.items())) or "none recorded")]
        if skills:
            L += ["", "Learned skills: " + ", ".join(f"{s['skill']} (from {s['from']}, evals {'yes' if s['evals'] else 'NO'})" for s in skills)]
        L += [""] + [f"- WARN: {w}" for w in warns]
        text = "\n".join(L) + "\n"
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    main()
