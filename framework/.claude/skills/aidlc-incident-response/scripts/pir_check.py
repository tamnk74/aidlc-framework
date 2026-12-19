#!/usr/bin/env python3
"""Check post-incident reviews: the AI checklist when an agent was involved, a person-accepted root cause, and
actions that close the learn loop.

Usage: pir_check.py [--pm aidlc/specs/NNN-slug/operations/postmortems/PM-0001-x.md] [--repo .]
       (default: every PM-*.md of every feature)

AI involvement is assumed when the review names a commit (7-40 hex chars in backticks) whose message says
`Co-Authored-By: Claude`, or when its `## AI involvement` section names an agent.
FAIL: no `## Root cause` or `## Action items` section; a status past draft without `Root cause accepted by:
      <name> on <date>` from a person (R4); AI involved and `## AI involvement` missing or a field (Agent, Model,
      Task source, Review, What review missed, What a human verified) empty or a placeholder; AI involved and no
      action of type rule, skill, instruction or eval; an action without owner or due date, or with an unknown
      type; a `rule` action naming an LR-n that is not in the learned-rules library (status done); an `eval`
      action naming a fixture path that does not exist (status done).
WARN: a `rule` action with no LR-n yet (draft); a review still draft more than 14 days after the incident.
Exit 1 on any FAIL.
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_curate as C  # shared readers

TYPES = ("prevent", "detect", "mitigate", "process", "rule", "skill", "instruction", "eval", "doc", "backlog")
FIELDS = ("Agent", "Model", "Task source", "Review", "What review missed", "What a human verified")
LEARN = ("rule", "skill", "instruction", "eval")


def check(path, repo, rules, fails, warns):
    name = os.path.basename(path)[:7]
    t = S.read(path)
    status = (re.search(r"(?m)^Status:\s*(\S+)", t) or [None, "draft"])[1].lower()
    date = re.search(r"(?m)^Incident date:\s*(\d{4}-\d{2}-\d{2})", t)
    for sec in ("Root cause and contributing factors", "Action items"):
        if D.h2(t, sec) is None:
            fails.append(f"{name}: no `## {sec}` section")
    acc = re.search(r"(?m)^Root cause accepted by:\s*([^<\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})", t)
    if status != "draft" and (not acc or D.is_ai(acc.group(1))):
        fails.append(f"{name}: status {status}, but no `Root cause accepted by: <name> on <date>` from a person (R4)")
    if status == "draft" and date:
        age = (datetime.date.today() - datetime.date.fromisoformat(date.group(1))).days
        if age > 14:
            warns.append(f"{name}: still draft {age} days after the incident")
    # AI involvement
    ai_sec = D.h2(t, "AI involvement")
    ai_body = re.sub(r"(?s)<!--.*?-->", "", ai_sec or "").strip()
    agent_commits = []
    if D.is_git(repo):
        for sha in dict.fromkeys(re.findall(r"`([0-9a-f]{7,40})`", t)):
            body = D.git(repo, "show", "-s", "--format=%B", sha)
            if re.search(r"(?im)^Co-Authored-By:\s*Claude", body):
                agent_commits.append(sha)
    ag = re.search(r"(?im)^\s*-\s*Agent:\s*(.*)$", ai_body)
    named_agent = bool(ag and ag.group(1).strip() and not ag.group(1).strip().startswith("<"))
    involved = bool(agent_commits) or named_agent
    if agent_commits and (ai_sec is None or re.fullmatch(r"(?i)none\.?", ai_body)):
        fails.append(f"{name}: agent-written commit(s) {', '.join(agent_commits)} named, but `## AI involvement` is missing or says None")
    elif involved:
        for fld in FIELDS:
            m = re.search(rf"(?im)^\s*-\s*{re.escape(fld)}:\s*(.*)$", ai_body)
            if not m or not m.group(1).strip() or m.group(1).strip().startswith("<"):
                fails.append(f"{name}: AI involvement: `{fld}` is empty")
    # actions
    acts = S.table_rows(D.h2(t, "Action items") or "", r"^A-\d+$")
    known = {r["id"] for r in rules}
    for r in acts:
        aid, typ = r.get("id", ""), r.get("type", "").strip().lower()
        if typ not in TYPES:
            fails.append(f"{name} {aid}: type '{typ}' is not one of {', '.join(TYPES)}")
        if r.get("owner", "").strip() in ("", "-") or r.get("owner", "").startswith("<"):
            fails.append(f"{name} {aid}: no owner")
        if r.get("due", "").strip() in ("", "-") or r.get("due", "").startswith("<"):
            fails.append(f"{name} {aid}: no due date")
        text = " ".join(r.values())
        if typ == "rule":
            lrs = re.findall(r"LR-\d+", text)
            if not lrs:
                (fails if status == "done" else warns).append(f"{name} {aid}: a rule action names no LR-n yet")
            for lr in lrs:
                if lr not in known and status == "done":
                    fails.append(f"{name} {aid}: {lr} is not in the learned-rules library")
        if typ == "eval":
            for p in re.findall(r"`([\w./-]+)`", text):
                if "/" in p and not os.path.exists(os.path.join(repo, p)) and status == "done":
                    fails.append(f"{name} {aid}: eval fixture {p} does not exist")
    if involved and not any(r.get("type", "").strip().lower() in LEARN for r in acts):
        fails.append(f"{name}: AI was involved, but no action adds a rule, skill, instruction change or eval")
    return involved


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pm", nargs="*", default=None)
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    paths = a.pm if a.pm else [p for _, p in C.postmortems(cfg)]
    rules = C.learned_rules(repo)
    fails, warns, ai = [], [], 0
    for p in paths:
        if not os.path.isfile(p):
            fails.append(f"{p} not found")
            continue
        ai += check(p, repo, rules, fails, warns)
    print(f"{len(paths)} post-incident review(s), {ai} with AI involvement")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
