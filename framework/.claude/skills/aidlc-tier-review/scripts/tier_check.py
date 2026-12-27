#!/usr/bin/env python3
"""Find a change's risk tier and the review standard it needs; with --review, check the human review record.

Usage:
  tier_check.py [--base main] [--repo .]                                       the tier of the change
  tier_check.py --root NNN --ticket T-003 [--base main] --review [construction/reviews/T-003.md]

Each changed code file gets the highest tier whose glob matches in docs/aidlc/risk-tiers.md (Tier 2 when
none does); the change takes the highest. With --root and --ticket it is that ticket's own change: its commits, when the
branch holds several tickets or the ticket is already merged. The standard is in references/reviewer-checklist.md.

FAIL: --ticket, and nothing that belongs to it was found.
--review FAIL: no record; its `Tier:` lower than the change's; an item of the checklist up to that tier
      missing or not ticked; no `Reviewed by: <name> on <YYYY-MM-DD>` line, or an AI name (R4); the
      reviewer wrote a commit of the change by hand (`Model: none`, or code with no model named; an agent's commit is
      the agent's) (R6); Tier 3 and a changed Tier 3 file not listed
      under Line by line; Verified by hand empty.
--review WARN: no `AI pre-review:` line; the ticket declares a lower tier than the change has.
Exit 1 on any FAIL. Evidence for Gate G3; the approval is the reviewer's own words (R4).
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

CHECKLIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "reviewer-checklist.md")
STANDARD = {1: "an AI pre-review and a person's read of the intent",
            2: "a person reads every changed line of non-test code and its tests",
            3: "a person who did not write it reviews every Tier 3 line, line by line (threat model at G2)"}


def items(upto):
    text = S.read(CHECKLIST)
    out = []
    for n in range(1, upto + 1):
        body = D.h2(text, f"Tier {n}") or ""
        out += [re.sub(r"^- \[ \]\s*", "", l.strip()) for l in body.splitlines() if l.strip().startswith("- [ ]")]
    return out


def key(item):
    """First eight words, lower-cased and stripped of punctuation: enough to find a ticked copy."""
    return " ".join(re.sub(r"[^\w\s/-]", " ", item.lower()).split()[:8])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=None)
    ap.add_argument("--ticket", default=None)
    ap.add_argument("--base", default=None)
    ap.add_argument("--review", nargs="?", const="", default=None, help="the review record (default construction/reviews/T-nnn.md)")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    base = a.base or cfg.get("project", {}).get("default_branch", "main")
    if not D.is_git(repo):
        sys.exit(f"{repo} is not a git repository")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
    if a.root and not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    own = D.ticket_change(repo, base, F, a.ticket, cfg) if F and a.ticket else None
    if own and not own["how"]:
        print("FAIL:", D.nothing_to_review(F, a.ticket, base))
        print("Result: FAIL")
        sys.exit(1)
    rows = D.tier_rows(repo)
    found = own["files"] if own else D.changed(repo, base)
    if not found:
        print(f"Nothing changed against {base}, so there is no tier to give. For work that is already merged, pass --root and --ticket")
    ch = [p for p in found if D.is_code(p)]
    tiers = {p: D.tier_of(p, rows) for p in ch}
    tier = max(tiers.values()) if tiers else 1
    t3 = sorted(p for p, t in tiers.items() if t >= 3)
    fails, warns = [], []
    print(f"Change {'of ' + a.ticket + ', ' + own['how'] if own else 'vs ' + base}: {len(ch)} file(s), Tier {tier}: {STANDARD[tier]}")
    for p in sorted(ch, key=lambda x: (-tiers[x], x)):
        print(f"  Tier {tiers[p]}  {p}  ({D.tier_reason(p, rows)})")
    if F and a.ticket:
        t = D.ticket(F, a.ticket)
        if t and t["tier"] and t["tier"] < tier:
            warns.append(f"the ticket says Tier {t['tier']}, the change is Tier {tier}: update the ticket")
    if a.review is not None:
        if not (F and a.ticket) and not a.review:
            sys.exit("--review needs --root and --ticket, or a path")
        path = a.review or os.path.join(F, "construction", "reviews", f"{a.ticket}.md")
        if not os.path.isabs(path) and not os.path.isfile(path) and F:
            path = os.path.join(F, path)
        text = S.read(path)
        if not text:
            fails.append(f"no review record at {os.path.relpath(path)} (template: aidlc-tier-review/references/review-record-template.md)")
        else:
            m = re.search(r"(?im)^\s*Tier:\s*([123])\b", text)
            if not m:
                fails.append("the record has no `Tier:` line")
            elif int(m.group(1)) < tier:
                fails.append(f"reviewed as Tier {m.group(1)}, but the change is Tier {tier}")
            ticked = {key(re.sub(r"^\s*- \[[xX]\]\s*", "", l)) for l in text.splitlines() if re.match(r"^\s*- \[[xX]\]", l)}
            for it in items(tier):
                if key(it) not in ticked:
                    fails.append(f"checklist item not ticked: {it[:90]}")
            name = re.search(r"(?m)^\s*Reviewed by:\s*(?P<n>[^,\n]+?)\s+on\s+\d{4}-\d{2}-\d{2}", text)
            if not name:
                fails.append("no `Reviewed by: <name> on <YYYY-MM-DD>` line: the reviewer writes or says it (R4)")
            else:
                who = name.group("n").strip()
                if D.is_ai(who):
                    fails.append(f"reviewed by '{who}': an AI never approves a change (R4, R6)")
                # The author of a commit is who wrote the code: the git identity, unless the commit names the model that
                # wrote it. A commit that names none counts as written by hand when it changes code.
                human = [c for c in (own["commits"] if own else D.commits(repo, base)) if re.search(r"(?im)^Model:\s*none\b", c["body"]) or
                         (not D.by_agent(c) and any(D.is_code(p) for p in D.git(repo, "show", "--name-only", "--format=", c["sha"]).splitlines() if p))]
                authors = {c["author"].lower() for c in human} | {c["email"].lower() for c in human}
                if who.lower() in authors or any(who.lower() == x.split("@")[0] for x in authors):
                    fails.append(f"{who} wrote part of this change by hand (`Model: none`, or no model named); the reviewer must not be its author (R6)")
            if tier >= 3:
                lbl = D.h2(text, "Line by line") or ""
                for p in t3:
                    if p not in lbl:
                        fails.append(f"Tier 3 file {p} is not listed under Line by line")
            hand = re.sub(r"(?s)<!--.*?-->", "", D.h2(text, "Verified by hand") or "").strip()
            if not hand:
                fails.append("Verified by hand is empty: say what a person checked beyond the tests")
            if not re.search(r"(?im)^\s*AI pre-review:\s*\S", text):
                warns.append("no `AI pre-review:` line (run aidlc-code-review first)")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
